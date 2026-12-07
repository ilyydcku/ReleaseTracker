"""Run each collected Tk test in a fresh process, without retries."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMMAND = [sys.executable, '-m', 'pytest']

def main():
    result = subprocess.run(
        COMMAND + ['--collect-only', '-q', 'tests/test_ui.py'],
        cwd=ROOT, capture_output=True, text=True, encoding='utf-8',
        errors='replace', env={**os.environ, 'PYTHONIOENCODING': 'utf-8'},
        check=True,
    )
    nodes = [
        line.strip() for line in result.stdout.splitlines()
        if line.strip().replace('\\', '/').startswith('tests/test_ui.py::')
    ]
    if not nodes:
        raise RuntimeError('No GUI tests collected')
    for node in nodes:
        subprocess.run(COMMAND + ['-q', node], cwd=ROOT, check=True)
    print(f'Completed {len(nodes)} isolated GUI test invocations.')

if __name__ == '__main__':
    main()
