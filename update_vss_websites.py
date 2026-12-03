"""Update the two Video Speaker Studio public sites. No Git or network actions.
Run from each repository root; default is a dry run. Add --apply to save.
"""
from pathlib import Path
import argparse
import json
import re
import difflib

DESCRIPTION = ('Local video transcription and subtitle creation for communication research. '
               'Review and correct speaker labels, split dialogue at individual words using audio-aligned '
               'timestamps, merge fragments, and export selected ranges. Embedded video metadata can '
               'help establish recording start time for Unix timestamp exports.')
SPLIT = 'Click a word to split a dialogue at its original speech timestamp. Preview the audio or use the video playhead to adjust the boundary.'
META = 'Review embedded recording-time candidates, populate editable ISO 8601 and Unix millisecond fields, and verify the recording start before exporting.'

def sub_once(s, pattern, replacement, name):
    out, n = re.subn(pattern, lambda m: replacement(m) if callable(replacement) else replacement, s, flags=re.S)
    if n != 1:
        raise ValueError(f'{name}: expected one match, found {n}. No changes saved.')
    return out

def feature(symbol, title, text):
    return f'\n      <article class="feature">\n        <div class="symbol">{symbol}</div>\n        <b>{title}</b>\n        <p>{text}</p>\n      </article>'

def trial_card(key, title, number, body):
    return f'\n      <article class="trial-test" data-feature="{key}">\n        <div class="trial-test-top"><label><input type="checkbox" class="trial-done"> <strong>{title}</strong></label><span>{number}</span></div>\n        <p>{body}</p>\n      </article>'

def add_tests(s):
    if 'data-feature="split"' not in s:
        s = sub_once(s, r'<article\b[^>]*data-feature="subtitles"[^>]*>.*?</article>', lambda m: m[0] + trial_card('split','Split dialogue at a word','07','Click a word within a transcript line and choose the split option. Check both new lines against the original audio. Use the video playhead to correct the boundary if needed.'), 'subtitle test')
    if 'data-feature="metadata"' not in s:
        s = sub_once(s, r'<article\b[^>]*data-feature="split"[^>]*>.*?</article>', lambda m: m[0] + trial_card('metadata','Use embedded video metadata','08','Expand the Video metadata panel above the recording start fields. Select a timestamp candidate, inspect its source, and click Use video metadata. Check both editable timestamp fields and verify the actual recording start. If no reliable time is available, use video-relative time.'), 'split test')
    return s

def project_site(s):
    if '<b>Split dialogue at a word</b>' not in s:
        s = sub_once(s, r'<article class="feature">\s*<div class="symbol">[^<]*</div>\s*<b>Merge short dialogue</b>\s*<p>[^<]*</p>\s*</article>', lambda m: m[0]+feature('✂','Split dialogue at a word', SPLIT), 'merge feature')
    if '<b>Metadata-assisted synchronization</b>' not in s:
        s = sub_once(s, r'<article class="feature">\s*<div class="symbol">[^<]*</div>\s*<b>Two clocks, your choice</b>\s*<p>[^<]*</p>\s*</article>', lambda m: m[0]+feature('◷','Metadata-assisted synchronization', META+' Embedded creation time is not always capture time.'), 'timestamp feature')
    s = s.replace('Watch, fix mistakes, assign names, and merge lines.', 'Watch, correct speaker labels, and split or merge dialogue.').replace('Choose format, range, timestamps, and captions.', 'Verify recording metadata when needed, then choose format, range, timestamps, and captions.')
    s = re.sub(r'correct speaker labels,\s*and merge related dialogue\.', 'correct speaker labels, and split or merge dialogue while preserving the video timeline.', s)
    s = s.replace('MIT License · v0.1.0','MIT License · v0.2.0')
    if 'New in v0.2.0:' not in s:
        s = sub_once(s,r'<p class="lead">.*?</p>',lambda m:m[0]+'\n        <p class="micro"><strong>New in v0.2.0:</strong> word-click splitting and metadata-assisted recording timestamps.</p>','hero lead')
    return add_tests(s)

def portfolio(s):
    return sub_once(s, r'(title:\s*"Video Speaker Studio"\s*,(?:(?!\btitle:).)*?description:)\s*.*?(,\s*technologies\s*:)', lambda m:m[1]+'\n      '+json.dumps(DESCRIPTION, ensure_ascii=False)+m[2], 'portfolio project description')

def trial_page(s):
    s = sub_once(s,r'<p class="trial-lede">.*?</p>', '<p class="trial-lede">Transcribe a recording, review and rename speakers, split dialogue at a word, merge fragments, and export subtitles or research data. Version 0.2.0 also supports metadata-assisted recording timestamps.</p>', 'trial lead')
    s = re.sub(r'(<meta name="description" content=")[^"]*(">)',lambda m:m[1]+'Try Video Speaker Studio: local transcription, audio-aligned dialogue splitting, speaker editing, metadata-assisted timestamps and subtitle exports.'+m[2],s,count=1)
    s = s.replace('You can also choose the features to include in a new link.', '')
    return add_tests(s)

def trial_js(s):
    if '"split"' not in s:
        s = sub_once(s, r'(const known\s*=\s*\[)([^\]]*)(\];)',lambda m:m[1]+m[2]+', "split", "metadata"'+m[3], 'focus filter')
    # Older guide removed sharing HTML, but retained JS that accesses missing nodes.
    if 'if (!shareUrl || !status' not in s and 'function selectedFeatures()' in s:
        s = s.replace('function selectedFeatures()', 'if (!shareUrl || !status || !document.getElementById("copyUrl") || !document.getElementById("copyInvite") || !document.getElementById("copyFeedback")) return;\n  function selectedFeatures()', 1)
    return s

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--apply',action='store_true',help='save after all checks pass')
    p.add_argument('--root',type=Path,default=Path.cwd())
    args=p.parse_args(); root=args.root
    targets={}
    if (root/'docs/index.html').is_file() and (root/'app.py').is_file():
        targets['docs/index.html']=project_site
    elif (root/'scripts/projects.js').is_file():
        targets['scripts/projects.js']=portfolio
        if (root/'try-video-speaker-studio.html').is_file():
            targets['try-video-speaker-studio.html']=trial_page
            if (root/'scripts/project-trial.js').is_file():
                targets['scripts/project-trial.js']=trial_js
    else: p.exit(1,'Run from the root of either repository.\n')
    changes=[]
    try:
        for rel,fn in targets.items():
            path=root/rel; raw=path.read_bytes(); old=raw.decode('utf-8-sig'); new=fn(old)
            if new!=old: changes.append((path,raw,old,new))
    except (ValueError,OSError) as e: p.exit(1,str(e)+'\n')
    for path,raw,old,new in changes:
        print(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile=str(path),tofile=str(path)+' (updated)',n=2)))
        if args.apply:
            payload=new.encode('utf-8'); payload=(b'\xef\xbb\xbf'+payload) if raw.startswith(b'\xef\xbb\xbf') else payload
            path.write_bytes(payload)
    print(f'{len(changes)} file(s) '+('updated.' if args.apply else 'would change. Dry run only; add --apply to save.'))
    if not changes: print('No changes needed.')

if __name__=='__main__': main()
