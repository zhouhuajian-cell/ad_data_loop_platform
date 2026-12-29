"""Bundle a single verified non-destructive priority layer. No automatic deployment."""
import argparse
import json
from pathlib import Path
import shutil
from rc11_common import check, digest, save, WEIGHTS_SHA, POLICY_SHA
from rc11_live_inventory import LIVE, VERSION

PROJECT=Path(__file__).resolve().parents[1]
PINS = {
    'challenge':'dffdeceea60412a9cd6ace0e78946761faba85de2401bd8a02a65bcc3b7e7dd2',
    'ratings':'2fa6e40d2ef21339696989b8831edb7b38e369d022833e2e3ac7bb04ddf667d8'
}
UI='dashboard/static/tsr-loop/'
FROM_CODE=['tools/rc11_priority.py','tools/tsr_precision_index.py',UI+'priority.js','tools/rc10m_loop.py',UI+'index.html']
OVERLAY=['tools/rc10m_loop.py',UI+'index.html']


def read(p):
    return json.loads(p.read_bytes())


def approve(spec,challenge,validation,replay):
    check(spec['arm']=='M' and spec['weights']['M']==WEIGHTS_SHA and spec['seed']==20261229,
          'a different model needs an independently versioned execution path')
    check(spec['challenge_used'] is False and spec['rule']==spec['eligible_ranking'][0]['rule'] and
          spec['eligible_ranking'][0]['arm']==spec['arm'], 'nominee selection')
    check(challenge['rule']==spec['rule'] and challenge['arm']==spec['arm'] and
          challenge['ratings']==PINS['ratings'] and challenge['approved_truth'] is False,
          'independent reference type')
    check(replay['basis']==VERSION and replay['scope']=='isolated-cache-only' and replay['provisional']==spec['rule']
          and replay['totals']['n']==572 and replay['totals']['hits']==replay['totals']['priority']+
          replay['totals']['reserve'], 'isolated replay needed')
    check(validation['models']==spec['weights'] and validation['seed']==spec['seed'] and
          validation['source']==spec['gate_sha'],'reference drift')
    pilot = challenge['assessments']['2']
    for group in pilot['RC10M']:
        check(pilot['RC10M'][group]==pilot['raw'][group], 'full detection changed')
    baseline=pilot['RC10M']['all']
    candidate=pilot['priority']['all']
    check(baseline['n']==candidate['n'] and baseline['n']+baseline['unsure']==192 and baseline['empty']>0
          and baseline['positive']>0 and baseline['hit']['p'] is not None and candidate['hit']['p'] is not None
          and candidate['hit']['p']>=baseline['hit']['p'],'unseen frame precision was lower')
    ref=validation['panels']['native']
    a=ref['M-preserve']['micro']
    b=ref['M-'+spec['rule']]['micro']
    check(b['image']['p']>=.95 and b['image']['p']>a['image']['p']
          and b['image']['fp']<a['image']['fp'] and b['box']['p']>=a['box']['p'],
          'no verified priority gain')
    check(b['n']==a['n']==572 and replay['totals']['eligible']>=1, 'missing simulation regression')
    return dict(schema='tsr-approval-1', accepted=True, scope='ranking_only', full_preserved=True,
                version=VERSION,weight=WEIGHTS_SHA,policy=POLICY_SHA,rule=spec['rule'],gate_sha=spec['gate_sha'],
                native=dict(paired=a['n'],base_p=a['image']['p'],priority_p=b['image']['p'],
                            base_r=a['image']['r'],priority_r=b['image']['r']),
                challenge=dict(paired=baseline['n'],reference='blind_ai_frame_presence',
                    human_approved=False,base_p=baseline['hit']['p'],priority_p=candidate['hit']['p'],
                    base_r=baseline['hit']['r'],priority_r=candidate['hit']['r']),
                original_model_replaced=False,training_approval=False)


def assemble(proposal,challenge,validation,replay,out):
    require_dir=Path.home()/'ADLoop/rc11-private'
    check(not out.exists() and out.resolve().is_relative_to(require_dir.resolve()) and
          out.resolve().drive.upper()=='C:', 'private local bundle only')
    spec=read(proposal)
    result=read(challenge)
    check(digest(proposal)==result['proposal'],'nominee changed')
    check(spec['gate_sha']==digest(PROJECT/'tools/rc11_priority.py'),'gate code changed')
    receipt=approve(spec,result,read(validation),read(replay))
    receipt['evidence']={label:digest(p) for label,p in (
        ('proposal',proposal),('blind_score',challenge),('validation',validation),('replay',replay))}
    stage=out/'stage'
    for name in FROM_CODE:
        src,dst=PROJECT/name,stage/name
        dst.parent.mkdir(parents=True,exist_ok=True)
        # HTTP templates are UTF-8. Normalize newlines once before pinning.
        with dst.open('xb') as stream:
            stream.write(src.read_bytes().replace(b'\r\n',b'\n'))
    evidence=stage/'tools/tsr_priority_receipt.json'
    save(evidence,receipt)
    save(stage/'tools/tsr_precision_profile.json',dict(schema='tsr-priority-1',validation='accepted',
        version=VERSION,weight=WEIGHTS_SHA,policy=POLICY_SHA,rule=spec['rule'],
        gate_sha=receipt['gate_sha'],receipt=digest(evidence)))
    for name in ('rc11_publish','rc11_live_inventory'):
        shutil.copyfile(PROJECT/'tools'/(name+'.py'),out/(name+'.py'))
    after={f.relative_to(stage).as_posix():digest(f) for f in stage.rglob('*') if f.is_file()}
    manifest=dict(format='tsr-priority-release-1',before={k:LIVE[k] for k in OVERLAY},
                  after=after,publication={p.name:digest(p) for p in out.glob('*.py')})
    save(out/'manifest.json',manifest)
    print(digest(out/'manifest.json'))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('proposal',type=Path)
    p.add_argument('challenge',type=Path)
    p.add_argument('validation',type=Path)
    p.add_argument('replay',type=Path)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    assemble(**vars(args))
