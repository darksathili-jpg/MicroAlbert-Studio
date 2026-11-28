#!/usr/bin/env python3
"""Vérifie la référence contractuelle dans une copie jetable."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[3]
REFERENCE = Path('references/A01-validee.png')


def run_check(path):
    command = [sys.executable, 'tools/check.py']
    result = subprocess.run(command, cwd=path, text=True, capture_output=True, check=False)
    return {
        'commande': command,
        'code': result.returncode,
        'stdout': result.stdout,
        'stderr': result.stderr,
    }


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    before = fingerprint(ROOT / REFERENCE)
    with tempfile.TemporaryDirectory(prefix='microalbert-kit-review-') as tmp:
        copy = Path(tmp) / 'copie'
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns('.git', '__pycache__', 'node_modules', 'evidence', 'assets', 'studio'))
        control = run_check(copy)
        with (copy / REFERENCE).open('ab') as asset:
            asset.write(b'\nREVUE: reference alteree\n')
        changed = run_check(copy)
        shutil.copy2(ROOT / REFERENCE, copy / REFERENCE)
        restored = run_check(copy)
        restored_hash = fingerprint(copy / REFERENCE)
        (copy / 'contracts/REVIEW.md').unlink()
        missing = run_check(copy)
        shutil.copy2(ROOT / 'contracts/REVIEW.md', copy / 'contracts/REVIEW.md')
        final = run_check(copy)
    after = fingerprint(ROOT / REFERENCE)
    passed = (
        control['code'] == restored['code'] == final['code'] == 0
        and changed['code'] == missing['code'] == 1
        and REFERENCE.as_posix() in changed['stdout']
        and 'contracts/REVIEW.md' in missing['stdout']
        and before == restored_hash == after
    )
    print(json.dumps({
        'statut': 'PASS' if passed else 'FAIL',
        'portée': 'Intégrité du kit et présence du contrat de revue',
        'python': sys.version,
        'témoin': control,
        'référence altérée': changed,
        'contrat manquant': missing,
        'restauration référence': restored,
        'restauration finale': final,
        'sha256 référence': {'initial': before, 'copie restaurée': restored_hash, 'source finale': after},
    }, ensure_ascii=False, indent=2))
    return 0 if passed else 1


if __name__ == '__main__':
    sys.exit(main())
