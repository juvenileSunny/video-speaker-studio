"""Apply a trusted Video Speaker Studio release patch with version and checksum checks.

Stop the local app first. Back up workspace/ separately; this updater never touches it.
Example: python scripts/apply_patch.py path/to/patch-v0.1.0-to-v0.1.1.zip
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]


def safe_path(name: str) -> bool:
    """No traversal, drive paths, ambiguous separators, or private state paths."""
    parts = name.split('/')
    if (not name or name.startswith('/') or '\\' in name
            or ':' in name or any(p in ('', '.', '..') for p in parts)):
        return False
    if parts[0] in {'workspace', '.venv', '.update_backups', 'venv', 'dist', 'models'}:
        return False
    return True


def replace_bytes(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix='.vss-update-', dir=str(target.parent))
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, target)
    finally:
        Path(tmp_name).unlink(missing_ok=True)


def apply_patch(patch_zip: Path, root: Path = ROOT) -> Path:
    root = root.resolve()
    current_file = root / 'VERSION'
    if not current_file.is_file():
        raise ValueError('VERSION not found; install a full release first')
    with ZipFile(patch_zip) as z:
        manifest = json.loads(z.read('patch_manifest.json').decode('utf-8'))
        files = manifest.get('files')
        removals = manifest.get('delete')
        if (manifest.get('format') != 1 or not isinstance(files, dict)
                or not isinstance(removals, list) or not files or 'VERSION' not in files):
            raise ValueError('Invalid patch manifest')
        old_version = current_file.read_text(encoding='utf-8').strip()
        if old_version != manifest.get('from_version'):
            raise ValueError(f'Installed version {old_version!r} is not patch base '
                             f'{manifest.get("from_version")!r}; download the matching patch or full release')
        new_version = manifest.get('to_version')
        if not isinstance(new_version, str) or not new_version:
            raise ValueError('Invalid target version')
        changed: dict[str, bytes] = {}
        for name, expected_hash in files.items():
            if not isinstance(name, str) or not safe_path(name):
                raise ValueError(f'Unsafe patch path: {name!r}')
            if not isinstance(expected_hash, str) or len(expected_hash) != 64:
                raise ValueError(f'Invalid hash for {name}')
            data = z.read('files/' + name)
            if hashlib.sha256(data).hexdigest() != expected_hash:
                raise ValueError(f'Checksum mismatch for {name}')
            changed[name] = data
        if changed['VERSION'].decode('utf-8').strip() != new_version:
            raise ValueError('VERSION content does not match patch target')
        if any(not isinstance(p, str) or not safe_path(p) for p in removals):
            raise ValueError('Unsafe file deletion in patch')
        if len(removals) != len(set(removals)) or set(removals) & set(changed):
            raise ValueError('Ambiguous duplicate patch paths')
        expected_members = {'patch_manifest.json'} | {'files/' + p for p in files}
        if set(z.namelist()) != expected_members:
            raise ValueError('Unexpected files in patch archive')

    touched = set(changed) | set(removals)
    for rel in touched:
        target = root / rel
        # Forbid edits through existing directory symlinks to outside the app.
        if not target.resolve().is_relative_to(root):
            raise ValueError(f'Patch path escapes installation: {rel}')
        if target.exists() and not target.is_file():
            raise ValueError(f'Patch path is not a regular file: {rel}')

    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup_dir = root / '.update_backups' / f'{old_version}-to-{new_version}-{stamp}'
    # If applied twice within the same second, never overwrite an earlier backup.
    suffix = 0
    while backup_dir.exists():
        suffix += 1
        backup_dir = root / '.update_backups' / f'{old_version}-to-{new_version}-{stamp}-{suffix}'
    backup_dir.mkdir(parents=True)
    originals: dict[str, bytes | None] = {}
    for rel in sorted(touched):
        target = root / rel
        prior = target.read_bytes() if target.exists() else None
        originals[rel] = prior
        if prior is not None:
            backup = backup_dir / rel
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
    (backup_dir / 'backup_manifest.json').write_text(json.dumps({
        'from_version': old_version, 'to_version': new_version,
        'previously_missing': sorted(name for name, content in originals.items() if content is None),
    }, indent=2), encoding='utf-8')
    try:
        # VERSION last so an interrupted update does not falsely advertise success.
        for rel in sorted(changed, key=lambda x: (x == 'VERSION', x)):
            replace_bytes(root / rel, changed[rel])
        for rel in removals:
            (root / rel).unlink(missing_ok=True)
    except Exception:
        for rel, prior in originals.items():
            if prior is None:
                (root / rel).unlink(missing_ok=True)
            else:
                replace_bytes(root / rel, prior)
        raise
    return backup_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('patch_zip', type=Path, help='Patch ZIP downloaded from a trusted GitHub Release')
    args = parser.parse_args()
    try:
        backup = apply_patch(args.patch_zip)
    except (ValueError, KeyError, OSError, BadZipFile) as error:
        parser.exit(1, f'Update failed: {error}\n')
    print(f'Update complete. Backups: {backup}')
    print('Re-install dependencies if needed: python -m pip install -r requirements.txt')
    print('Restart the app: python app.py')


if __name__ == '__main__':
    main()
