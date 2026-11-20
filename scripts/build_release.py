"""Build source and optional version-to-version patch ZIP assets.

The allowlist intentionally excludes workspace data, venvs, videos and model weights.
Run at a git tag for reproducible GitHub Releases.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
EXACT = {
    'VERSION', '.gitignore', 'README.md', 'LICENSE', 'CHANGELOG.md', 'SECURITY.md',
    'CONTRIBUTING.md', 'app.py', 'transcript_utils.py', 'requirements.txt',
    'setup_windows.bat', 'run_windows.bat', 'diagnose_windows.bat',
    'install_in_active_venv.bat',
}
PREFIXES = ('static/', 'scripts/', 'tests/', 'docs/', '.github/')


def allowed(path: str) -> bool:
    if not path or path.startswith('/') or '\\' in path:
        return False
    parts = path.split('/')
    if any(p in ('', '.', '..') for p in parts):
        return False
    if any(p in ('__pycache__', '.venv', 'venv', 'workspace', '.update_backups') for p in parts):
        return False
    if any(p.endswith(('.pyc', '.pyo', '.zip')) for p in parts):
        return False
    return path in EXACT or path.startswith(PREFIXES)


def version_of(ref: str | None = None) -> str:
    if ref is None:
        return (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
    return subprocess.check_output(['git', 'show', f'{ref}:VERSION'], cwd=ROOT, text=True).strip()


def git_paths(*args: str) -> set[str]:
    result = subprocess.check_output(['git', *args, '-z'], cwd=ROOT)
    return {p.decode('utf-8') for p in result.split(b'\x00') if p}


def write_zip(path: Path, entries: dict[str, bytes]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, 'w', compression=ZIP_DEFLATED, compresslevel=6) as z:
        for arcname, data in sorted(entries.items()):
            z.writestr(arcname, data)


def build_release(tag: str | None, base_ref: str | None, out: Path) -> list[Path]:
    current = version_of()
    if not re.fullmatch(r'\d+\.\d+\.\d+', current):
        raise ValueError('VERSION must be a semantic version such as 0.1.0')
    if tag and tag != f'v{current}':
        raise ValueError(f'Tag {tag} does not match VERSION={current}')

    # Use tracked files if this is a git repository. This prevents unreviewed
    # local files being accidentally included in published source archives.
    try:
        candidates = git_paths('ls-files')
    except (FileNotFoundError, subprocess.CalledProcessError):
        candidates = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file()}
    source = {p: (ROOT / p).read_bytes() for p in candidates if allowed(p) and (ROOT / p).is_file()}
    if 'VERSION' not in source or 'app.py' not in source:
        raise ValueError('Required project files are missing from git/source')

    out.mkdir(parents=True, exist_ok=True)
    full = out / f'video-speaker-studio-v{current}.zip'
    write_zip(full, {f'video-speaker-studio/{p}': data for p, data in source.items()})
    paths = [full]

    if base_ref:
        base = version_of(base_ref)
        if base == current:
            raise ValueError('Patch base and target versions must differ')
        subprocess.run(['git', 'merge-base', '--is-ancestor', base_ref, 'HEAD'], cwd=ROOT, check=True)
        changed = git_paths('diff', '--no-renames', '--name-only', '--diff-filter=ACMRTUXB', base_ref, 'HEAD')
        deleted = git_paths('diff', '--no-renames', '--name-only', '--diff-filter=D', base_ref, 'HEAD')
        changes = {p: source[p] for p in changed if p in source and allowed(p)}
        removed = sorted(p for p in deleted if allowed(p))
        # All patches must have a reliable version bump even when VERSION is unchanged in diff.
        changes['VERSION'] = (ROOT / 'VERSION').read_bytes()
        manifest = {
            'format': 1, 'from_version': base, 'to_version': current,
            'files': {p: hashlib.sha256(data).hexdigest() for p, data in sorted(changes.items())},
            'delete': removed,
        }
        archive = {'patch_manifest.json': json.dumps(manifest, indent=2).encode('utf-8')}
        archive.update({f'files/{p}': data for p, data in changes.items()})
        patch = out / f'patch-v{base}-to-v{current}.zip'
        write_zip(patch, archive)
        paths.append(patch)
    sums = '\n'.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}' for p in paths) + '\n'
    (out / 'SHA256SUMS.txt').write_text(sums, encoding='utf-8')
    paths.append(out / 'SHA256SUMS.txt')
    return paths


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag', help='Release tag (e.g., v0.1.0)')
    parser.add_argument('--base-ref', help='Previous version tag, for a patch archive')
    parser.add_argument('--out', type=Path, default=ROOT / 'dist')
    args = parser.parse_args()
    for path in build_release(args.tag, args.base_ref, args.out):
        print(path)


if __name__ == '__main__':
    main()
