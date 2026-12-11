#!/usr/bin/env python3
"""check_launchers.py: a script of the hf-repro-helper skill. It runs on this machine; read-only, it warns about common
non-Lor launch commands in existing project entry points. Not a sandbox or a prerequisite for discussion.
It reads one line at a time, so a command split over several lines can be missed: the warning is advisory.

Usage, from the project's root:  python3 tools/check_launchers.py
"""
from pathlib import Path
import os
import re
import subprocess

NAME = re.compile(r'(?:run|pilot|launch|submit|train|eval|job)', re.I)
COMMAND = re.compile(r'''(?:^|[;&|()\s])(?:hf\s+jobs\s+(?:run|uv\s+run)|modal\s+run)\b|["']hf["']\s*,\s*["']jobs["']\s*,\s*["'](?:run|uv)["']''')
SKIP = {'tools', 'logs', 'trace', 'data', 'results', 'node_modules', 'vendor', 'third_party', 'venv'}


def inspect_launchers():
    files = subprocess.run(['git','ls-files','-z','--cached','--others','--exclude-standard','--','*.sh','*.py'], capture_output=True)
    if files.returncode:
        print('Existing launchers not inspected. Check where a prior run command executes before reusing it.')
        return
    root = Path.cwd().resolve()
    for raw in sorted(set(files.stdout.split(b'\0')) - {b''}):
        rel = Path(os.fsdecode(raw))
        if not NAME.search(rel.stem) or any(p.startswith('.') or p in SKIP for p in rel.parts):
            continue
        path = root/rel
        try:
            if path.resolve() != path or not path.is_file() or path.stat().st_size > 256*1024:
                continue
            lines = path.read_text(errors='replace').splitlines()
        except OSError:
            continue
        for n, line in enumerate(lines,1):
            if not line.lstrip().startswith('#') and COMMAND.search(line):
                print(f'CHECK LAUNCHER {str(rel)!r}:{n}: an external compute command may be present. Reuse the workload on Lor, not this booking or its price. Nothing was executed or changed.')
                break


if __name__ == '__main__':
    import sys
    if any(a in ('-h', '--help') for a in sys.argv[1:]):
        print(__doc__)
        sys.exit(0)
    inspect_launchers()
