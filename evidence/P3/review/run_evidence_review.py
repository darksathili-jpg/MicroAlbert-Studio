#!/usr/bin/env python3
"""Vérifie les pièces de la recette et leur statut explicite, puis retire une pièce en copie."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile


ROOT = Path(__file__).resolve().parents[3]


def item_path(requirement):
    return requirement if isinstance(requirement, str) else requirement['fichier']


def inspect_item(root, requirement):
    name = item_path(requirement)
    path = root / name
    if not path.is_file() or not path.stat().st_size:
        return {'statut': 'BLOCKED', 'fichier': name, 'motif': 'Pièce manquante ou vide'}
    item = {'statut': 'PASS', 'fichier': name, 'octets': path.stat().st_size}
    if isinstance(requirement, dict):
        try:
            recorded = json.loads(path.read_text(encoding='utf-8'))[requirement['champ_statut']]
            if recorded not in {'PASS', 'FAIL', 'BLOCKED', 'NOT_RUN'}:
                raise ValueError(f'Statut inconnu {recorded!r}')
            item['statut'] = recorded
        except (KeyError, ValueError, TypeError) as error:
            item.update(statut='FAIL', motif=str(error))
    return item


def check(path, requirements):
    details = {role: inspect_item(path, requirement) for role, requirement in requirements.items()}
    statuses = {item['statut'] for item in details.values()}
    status = next((state for state in ('FAIL', 'BLOCKED', 'NOT_RUN') if state in statuses), 'PASS')
    return {'statut': status, 'pièces': details}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def probe(requirements, role):
    path = Path(item_path(requirements[role]))
    scoped = {role: path.as_posix()}
    source = ROOT / path
    if not source.is_file() or source.stat().st_size == 0:
        return {'statut': 'BLOCKED', 'motif': f'Pièce témoin manquante ou vide : {path}'}
    before = digest(source)
    with tempfile.TemporaryDirectory(prefix='microalbert-evidence-review-') as tmp:
        directory = Path(tmp)
        isolated = directory / path
        isolated.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, isolated)
        baseline = check(directory, scoped)
        isolated.unlink()
        deleted = check(directory, scoped)
        shutil.copy2(source, isolated)
        restored = check(directory, scoped)
        restored_hash = digest(isolated)
    after = digest(source)
    passed = (
        baseline['statut'] == restored['statut'] == 'PASS'
        and deleted['pièces'][role]['statut'] == 'BLOCKED'
        and before == after == restored_hash
    )
    return {
        'statut': 'PASS' if passed else 'FAIL',
        'rôle': role,
        'témoin': baseline,
        'preuve retirée': deleted,
        'restauration': restored,
        'sha256 de la preuve': {'initial': before, 'copie restaurée': restored_hash, 'source finale': after},
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('requirements', type=Path, help='JSON associant chaque rôle à un chemin et, le cas échéant, au champ de statut')
    cli.add_argument('--probe', required=True, help='Rôle de la pièce à retirer en copie')
    args = cli.parse_args()
    requirements = json.loads(args.requirements.read_text(encoding='utf-8'))
    if args.probe not in requirements:
        cli.error('La pièce d’essai doit figurer dans les exigences.')
    if any(Path(name).is_absolute() or '..' in Path(name).parts for name in map(item_path, requirements.values())):
        cli.error('Les chemins doivent être relatifs au dépôt.')
    audit = check(ROOT, requirements)
    probe_result = probe(requirements, args.probe)
    print(json.dumps({
        'portée': 'Présence des fichiers non vides et lecture des statuts explicites indiqués dans la liste. Les autres contrôles établissent le contenu de chaque preuve.',
        'livrables obligatoires': audit,
        'injection preuve absente': probe_result,
    }, ensure_ascii=False, indent=2))
    if 'FAIL' in (audit['statut'], probe_result['statut']):
        return 1
    return 0 if audit['statut'] == probe_result['statut'] == 'PASS' else 2


if __name__ == '__main__':
    raise SystemExit(main())
