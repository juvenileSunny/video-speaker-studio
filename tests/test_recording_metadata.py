import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from transcript_utils import recording_metadata_candidates, extract_recording_metadata, parse_video_origin, export_transcript


class RecordingMetadataTests(unittest.TestCase):
    def test_candidates_keep_source_and_prefer_capture(self):
        data = {'format': {'tags': {'creation_time': '2026-11-19T00:00:00Z', 'filecreationdate': '2026-12-02T00:00:00Z', 'com.apple.quicktime.creationdate': '2026-11-18T17:00:00-05:00'}}, 'streams': [{'index': 0, 'codec_type': 'video', 'tags': {'creation_time': '2026-11-19T00:00:00Z'}}]}
        rows = recording_metadata_candidates(data)
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]['iso'], '2026-11-18T22:00:00.000Z')
        self.assertEqual(rows[0]['unix_ms'], 1795039200000)
        self.assertIn('Container', rows[0]['source'])
        self.assertIn('Video stream 0', rows[-1]['source'])

    def test_no_timezone_or_date_only_never_applied(self):
        rows = recording_metadata_candidates({'format': {'tags': {'date': '2026-11-18', 'creation_time': '2026-11-18T17:00:00', 'recording_date': 'bad'}}})
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(r['iso'] is None and r['unix_ms'] is None for r in rows))

    def test_missing_metadata(self):
        self.assertEqual(recording_metadata_candidates({'format': {'tags': {'encoder': 'example'}}}), [])
        with patch('transcript_utils.shutil.which', return_value=None):
            self.assertIn('error', extract_recording_metadata('unused.mp4'))

    def test_rounding_and_exports(self):
        row = recording_metadata_candidates({'format': {'tags': {'creation_time': '2026-11-18T22:00:00.999900Z'}}})[0]
        self.assertEqual(parse_video_origin(row['iso']), row['unix_ms'])
        self.assertEqual(row['iso'], '2026-11-18T22:00:01.000Z')
        import json
        body, _, _ = export_transcript({'video_start_utc': row['iso'], 'segments': [{'start': 2.5, 'end': 3.0, 'text': 'hello'}]}, 'json', 'both')
        self.assertEqual(json.loads(body)['entries'][0]['unix_start_ms'], row['unix_ms'] + 2500)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg/FFprobe unavailable')
    def test_real_mp4(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'sample.mp4'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=size=32x32:rate=1','-t','1','-c:v','mpeg4','-metadata','creation_time=2026-11-18T22:00:00Z',str(path)], check=True, capture_output=True)
            rows = extract_recording_metadata(path)['candidates']
            self.assertTrue(any(r['unix_ms']==1795039200000 for r in rows))

if __name__ == '__main__': unittest.main()
