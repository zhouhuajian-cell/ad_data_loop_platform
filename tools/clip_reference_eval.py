"""Score visible reference targets only. Omitted classes are unassessed."""
import json
import sys
from collections import Counter
from clip_ten_rules import decide


def evaluate(records, references):
    scores = {}
    by_id = {row['id']: row for row in records}
    for ref in references:
        row = by_id[ref['id']]
        if row['frames'] != ref['frames']:
            raise ValueError('frame mismatch')
        new, _ = decide(row['summary'], row['ctx'], row['old'])
        for dim, expected in ref['targets'].items():
            for version, prediction in [('old',row['old']),('new',new)]:
                counts = scores.setdefault(dim,{}).setdefault(version,Counter())
                values = prediction.get(dim,[])
                if dim=='static_obstacles' and '隔离设施' in expected and '隔离墩' in values:
                    values = values + ['隔离设施']
                counts['clips'] += 1
                counts['covered'] += bool(values)
                for label,present in expected.items():
                    hit = label in values
                    counts[('tp' if hit else 'fn') if present else ('fp' if hit else 'tn')] += 1
    return scores


if __name__ == '__main__':
    records, refs = [json.load(open(p,encoding='utf8')) for p in sys.argv[1:]]
    print(json.dumps(evaluate(records,refs),ensure_ascii=False))
