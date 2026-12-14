"""Run inside the running container. No AI downloads; uses synthetic video."""
import json
import subprocess
import tempfile
import urllib.request
import uuid
from pathlib import Path

BASE = 'http://127.0.0.1:5050'


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=20) as response:
        return response.read()


def main():
    assert b'Video Speaker Studio' in get('/')
    assert get('/static/app.js')
    with tempfile.TemporaryDirectory() as tmp:
        clip = Path(tmp) / 'smoke.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
                        'color=size=64x64:rate=10', '-f', 'lavfi', '-i',
                        'anullsrc=r=16000:cl=mono', '-t', '1', '-c:v', 'mpeg4',
                        '-c:a', 'aac', '-metadata', 'creation_time=2026-11-18T22:00:00Z',
                        str(clip)], check=True)
        boundary = uuid.uuid4().hex
        body = (f'--{boundary}\r\nContent-Disposition: form-data; name="video"; '
                'filename="smoke.mp4"\r\nContent-Type: video/mp4\r\n\r\n').encode()
        body += clip.read_bytes() + f'\r\n--{boundary}--\r\n'.encode()
        request = urllib.request.Request(BASE + '/api/upload', data=body,
            headers={'Content-Type': f'multipart/form-data; boundary={boundary}'})
        with urllib.request.urlopen(request, timeout=30) as response:
            project = json.load(response)
        pid = project['project_id']
        assert project['duration_seconds'] > 0
        assert get(f'/api/project/{pid}/video') == clip.read_bytes()
        metadata = json.loads(get(f'/api/project/{pid}/recording-metadata'))
        assert any(c.get('unix_ms') == 1795039200000 for c in metadata['candidates']), metadata
        assert json.loads(get(f'/api/project/{pid}'))['project_id'] == pid
        assert b'speaker_name' in get(f'/api/project/{pid}/export?format=csv')
        print('PASS: HTTP, static assets, upload, persistence, metadata, media and CSV export')


if __name__ == '__main__':
    main()
