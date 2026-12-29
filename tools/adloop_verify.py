"""Offline project checks for changes to TSR reports, mining and simulation."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(full):
    py = [sys.executable, '-B']
    suites = ['test_rc11*.py', 'test_tsr_rc10m_loop.py'] if full else [
        'test_rc11_report.py', 'test_rc11_effects.py', 'test_rc11_gallery.py']
    suites += ['test_adloop_evidence.py']
    commands = [py+['tools/project_memory.py','--check'],
                py+['tools/project_context_usage.py','--warn-only'],
                ['git','diff','--check'],['git','diff','--cached','--check']]
    commands += [py+['-m','unittest','discover','-s','tests','-p',pattern] for pattern in suites]
    if full:
        commands += [['node', 'tests/'+name+'.mjs'] for name in
                     ['tsr_priority_ui','tsr_priority_contract','tsr_square_ui']]
    if not shutil.which('node'):
        print('Node.js unavailable. Browser regressions cannot be verified.', file=sys.stderr)
        return 2
    for cmd in commands:
        print('>',*cmd,flush=True)
        result = subprocess.run(cmd,cwd=ROOT)
        if result.returncode:
            return result.returncode
    print('Completed',len(commands),'checks. Inspect the real output before delivery.')
    return 0


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full',action='store_true',help='include RC11, detector and UI regressions')
    sys.exit(run(parser.parse_args().full))
