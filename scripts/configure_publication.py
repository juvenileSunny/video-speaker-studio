"""Replace placeholder GitHub links and choose the copyright attribution before publishing.

Example: python scripts/configure_publication.py --username octocat --author "Octocat"
Run once on the source before your first commit. You can manually edit later.
"""
from __future__ import annotations
import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--username', required=True, help='Your GitHub account or organization name')
    parser.add_argument('--repository', default='video-speaker-studio', help='GitHub repository name')
    parser.add_argument('--author', help='Copyright holder name (optional)')
    args = parser.parse_args()
    if not re.fullmatch(r'[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,37}[a-zA-Z0-9])?', args.username):
        parser.error('Invalid GitHub username/organization')
    if not re.fullmatch(r'[A-Za-z0-9._-]{1,100}', args.repository):
        parser.error('Invalid GitHub repository name')
    page = ROOT / 'docs' / 'index.html'
    content = page.read_text(encoding='utf-8')
    placeholder = 'https://github.com/YOUR_GITHUB_USERNAME/video-speaker-studio'
    if placeholder not in content:
        parser.error('Placeholder not found in docs/index.html. Already configured? Edit links manually.')
    content = content.replace(placeholder, f'https://github.com/{args.username}/{args.repository}')
    page.write_text(content, encoding='utf-8')
    print('Updated GitHub links in docs/index.html')
    if args.author:
        license_file = ROOT / 'LICENSE'
        data = license_file.read_text(encoding='utf-8')
        data = data.replace('Copyright (c) 2026 Video Speaker Studio contributors',
                            'Copyright (c) 2026 ' + args.author)
        license_file.write_text(data, encoding='utf-8')
        print('Updated LICENSE copyright holder')
    else:
        print('Tip: edit LICENSE copyright line to your preferred name before publishing.')
    print('Next: review git status, then create and push a public GitHub repository.')


if __name__ == '__main__':
    main()
