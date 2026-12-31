"""Deterministic, replayable RC8 exposure plan. Every eligible GT image is mandatory."""
from collections import Counter, defaultdict
import heapq
import math
import random

SEED = 20261227
PASSES = 3
STEPS = 32768
KINDS = {"full":1., "tile":1.1, "mixed":2., "boundary":1.1, "dim":1.7,
         "flat":1.7, "small":1.8, "tiny":1.8}


def allocations(counts, budget, cap=4):
    """Square-root country quotas, constrained to 1..cap visits per input."""
    if not counts or min(counts.values())<=0 or not sum(counts.values())<=budget<=cap*sum(counts.values()):
        raise ValueError("infeasible country budget")
    totals=Counter(counts)
    heap=[(n/math.sqrt(n),cc) for cc,n in counts.items() if cap>1]
    heapq.heapify(heap)
    for _ in range(budget-sum(counts.values())):
        _,cc=heapq.heappop(heap)
        totals[cc]+=1
        if totals[cc]<cap*counts[cc]:
            heapq.heappush(heap,(totals[cc]/math.sqrt(counts[cc]),cc))
    return totals


def schedule(rows, passes=PASSES, steps=STEPS, seed=SEED):
    """Return one frozen order for all passes, not three independent draws."""
    if passes<=0 or steps<=0:
        raise ValueError("invalid plan")
    groups=defaultdict(list)
    negative=[]
    records={}
    for row in rows:
        name=row["name"]
        if row["split"]!="train" or row["country"]=="RO" or name in records:
            raise ValueError("non-training or duplicate input")
        records[name]=row
        if row["kind"]=="negative":
            if row["boxes"] or row.get("reviewer")!="assistant_visual":
                raise ValueError("unreviewed empty frame")
            negative.append(name)
        elif row["boxes"]>0 and row["kind"] in KINDS:
            groups[row["country"]].append(name)
        else:
            raise ValueError("unknown exposure")
    if not negative or not groups:
        raise ValueError("missing positives or negatives")
    total=passes*steps
    if total<len(records):
        raise ValueError("cannot drop required samples")
    # Limit the contribution of weak negative scenes. The rest stay available for crop training.
    neg_budget=min(len(negative)*4, max(len(negative),round(total*.028)),
                   total-(len(records)-len(negative)))
    targets=allocations({cc:len(v) for cc,v in groups.items()}, total-neg_budget)
    rng=random.Random(seed)
    order=[[] for _ in range(passes)]
    cursor=0

    def distribute(items, budget, weights):
        nonlocal cursor
        items=sorted(items)
        while budget:
            selected=sorted(items,key=lambda k:-math.log(max(1e-14,rng.random()))/weights(k))[:budget]
            rng.shuffle(selected)
            for k in selected:
                order[cursor%passes].append(k)
                cursor+=1
            budget-=len(selected)

    for cc in sorted(groups):
        distribute(groups[cc],targets[cc],lambda k:KINDS[records[k]["kind"]])
    distribute(negative,neg_budget,lambda k:1. if records[k].get("full") else 1.5)
    for part in order:
        rng.shuffle(part)
    visits=Counter(name for part in order for name in part)
    if (set(visits)!=set(records) or max(visits.values())>4
            or any(len(part)!=steps for part in order)):
        raise RuntimeError("lost or excessive exposures")
    info=dict(seed=seed,steps=steps,passes=passes,unique=len(visits),max_visits=max(visits.values()),
              negative=neg_budget,positive_by_country=dict(targets),
              raw_by_country={cc:len(v) for cc,v in groups.items()},
              by_kind=Counter(records[n]["kind"] for part in order for n in part))
    return order,info


class PlannedSampler:
    """Works with the repeat sampler's prefetch across epoch boundaries."""

    def __init__(self, names, order, initial=0):
        index={n:i for i,n in enumerate(names)}
        if (len(index)!=len(names) or not order or not order[0] or not 0<=initial<len(order)
                or {n for part in order for n in part}!=set(names)
                or any(len(part)!=len(order[0]) for part in order)):
            raise ValueError("unregistered or missing images in loader")
        self.order=[[index[n] for n in part] for part in order]
        self.current=initial

    def __iter__(self):
        result=self.order[self.current]
        self.current=(self.current+1)%len(self.order)
        return iter(result)

    def __len__(self):
        return len(self.order[0])
