"""Compare sealed prediction files with a pinned evaluation plan, never modify weights."""
import argparse
import json
import os
from pathlib import Path

from perception_validation import digest, read_json, score


def required_scope():
    """Known production families cannot be silently omitted from a release."""
    from perception_objects import LABELS
    from clip_evidence import OBJECTS
    from perception_scenarios import TITLES
    from gnd_taxonomy import catalog
    signs=("speed_limit","prohibition","warning","mandatory","guide","signal","crosswalk")
    return ({"box/"+k for k in (*signs,*OBJECTS)} |
            {"frame/"+k for k in (*LABELS,"叉车","摩托车","自行车","实线分叉虚线")} |
            {"frame/"+k for k,v in catalog().items() if v.get("trial")} |
            {"event/"+k for k in TITLES})


def evaluate(plan, directory, baseline_build, candidate_build):
    if (not baseline_build or not candidate_build or baseline_build==candidate_build or
            baseline_build!=plan["baseline_build"]):
        raise ValueError("invalid baseline identity")
    if not plan["suites"] or not plan["protected"]:
        raise ValueError("empty acceptance plan")
    covered=set()
    results={}
    blocked=[]
    used={}
    for suite in plan["suites"]:
        name=suite["name"]
        if not name.isidentifier() or name in results:
            raise ValueError("invalid suite name")
        folder=directory/name
        rows=read_json(folder/"truth.json")
        if digest(rows)!=suite["truth_sha256"]:
            raise ValueError("ground truth changed")
        for row in rows:
            if len(row["sha256"])!=64 or not all(c in "0123456789abcdef" for c in row["sha256"]):
                raise ValueError("invalid source digest")
            for field in ("sha256","route","event","near_duplicate","video","group"):
                if row.get(field):
                    key=(field,row[field])
                    if used.setdefault(key,row["split"])!=row["split"]:
                        raise ValueError("cross-suite leakage")
        outputs=[]
        for role,build in (("baseline",baseline_build),("candidate",candidate_build)):
            record=read_json(folder/(role+".json"))
            if (record["build"]!=build or record["contract"]!=suite["contract"] or
                    digest(record["predictions"])!=record["sha256"]):
                raise ValueError("unsealed or mismatched predictions")
            if role=="baseline" and record["sha256"]!=suite["baseline_sha256"]:
                raise ValueError("changed reference predictions")
            outputs.append(record["predictions"])
        policy=suite["policy"]
        result=score(rows,*outputs,policy)
        results[name]=result
        covered.update(policy["unit"]+"/"+label for label in policy["classes"])
        if not result["eligible"]:
            blocked.append(name)
    missing=sorted(set(plan["protected"])-covered)
    return dict(eligible=not blocked and not missing,blocked=blocked,missing=missing,
                plan_sha256=digest(plan),baseline_build=baseline_build,
                candidate_build=candidate_build,suites=results)


def production_check(build):
    """Only an operator-pinned baseline, plan and prediction bundle can be admitted."""
    channel=os.getenv("PERCEPTION_CHANNEL","candidate")
    if channel=="candidate":
        return
    if channel!="production":
        raise ValueError("unknown perception channel")
    kind=os.getenv("PERCEPTION_RELEASE_KIND","model")
    if kind=="engine-only":
        from perception_engine_release import check
        return check(build)
    if kind!="model":
        raise ValueError("unknown perception release kind")
    root=Path(os.environ["PERCEPTION_ACCEPTANCE_DIR"])
    plan=read_json(root/"plan.json")
    if digest(plan)!=os.environ["PERCEPTION_PLAN_SHA256"]:
        raise ValueError("evaluation plan mismatch")
    if not required_scope().issubset(plan["protected"]):
        raise ValueError("incomplete production scope")
    report=evaluate(plan,root,os.environ["PERCEPTION_BASELINE_BUILD"],build)
    if digest(report)!=os.environ["PERCEPTION_REPORT_SHA256"] or not report["eligible"]:
        raise RuntimeError("perception acceptance blocked")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("directory",type=Path)
    parser.add_argument("--baseline",required=True)
    parser.add_argument("--candidate",required=True)
    args=parser.parse_args()
    report=evaluate(read_json(args.directory/"plan.json"),args.directory,args.baseline,args.candidate)
    print(json.dumps(dict(report,report_sha256=digest(report)),ensure_ascii=False))
    raise SystemExit(0 if report["eligible"] else 2)
