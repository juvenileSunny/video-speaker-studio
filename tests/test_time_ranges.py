import csv
import io
import json
import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from transcript_utils import (parse_media_time, normalize_media_range,
                              add_time_offset, export_transcript)


class TimeRangeTest(unittest.TestCase):
    def example(self):
        return {
            'original_filename': 'meeting.mp4',
            'duration_seconds': 600,
            'video_start_utc': '2026-11-18T17:00:00-05:00',
            'speakers': {'a': 'Alice', 'b': 'Bob'},
            'segments': [
                {'id': 1, 'speaker_id': 'a', 'start': 110, 'end': 120.2, 'text': 'One'},
                {'id': 2, 'speaker_id': 'b', 'start': 130, 'end': 135.5, 'text': 'Two'},
                {'id': 3, 'speaker_id': 'a', 'start': 300, 'end': 305, 'text': 'Three'},
            ],
            'words': [{'speaker_id': 'a', 'start': 114, 'end': 114.5, 'text': ' One'}],
        }

    def test_parse_video_times(self):
        self.assertEqual(parse_media_time('00:02:30.500'), 150.5)
        self.assertEqual(parse_media_time('02:30'), 150)
        self.assertEqual(parse_media_time('90'), 90)
        self.assertEqual(parse_media_time('01:00:00.123'), 3600.123)
        self.assertIsNone(parse_media_time(''))

    def test_range_defaults(self):
        self.assertEqual(normalize_media_range('', '', 600), (0, None))
        self.assertEqual(normalize_media_range('02:00', '05:30', 600), (120, 330))

    def test_reject_invalid_times(self):
        for value in ('-1', '01:61', '01:00:61', 'not a time', '00:03.9999'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_media_time(value)
        with self.assertRaises(ValueError):
            normalize_media_range('05:00', '02:00', 600)
        with self.assertRaises(ValueError):
            normalize_media_range('00:00', '10:30', 600)
        with self.assertRaises(ValueError):
            normalize_media_range('10:00', '', 600)

    def test_offset_keeps_full_video_position(self):
        rows = [{'start': 0.325, 'end': 1.530, 'text': 'hi'}]
        add_time_offset(rows, 120)
        self.assertEqual(rows[0]['start'], 120.325)
        self.assertEqual(rows[0]['end'], 121.53)

    def test_export_filters_on_original_time(self):
        project = self.example()
        output, _, filename = export_transcript(project, 'json', 'both', 'segments', '02:00', '02:40')
        obj = json.loads(output)
        self.assertEqual(len(obj['entries']), 2)
        self.assertEqual(obj['entries'][0]['text'], 'One')  # 110-120.2 overlaps interval
        self.assertEqual(obj['entries'][0]['video_start'], '00:01:50.000')
        self.assertEqual(obj['entries'][1]['video_start'], '00:02:10.000')
        expected_origin = 1795039200000  # 2026-11-18 22:00:00 UTC
        self.assertEqual(obj['entries'][1]['unix_start_ms'], expected_origin + 130000)
        self.assertIn('120s-to-160s', filename)

    def test_export_video_only(self):
        output, _, _ = export_transcript(self.example(), 'csv', 'video')
        row = next(csv.DictReader(io.StringIO(output)))
        self.assertIn('video_start', row)
        self.assertNotIn('unix_start_ms', row)

    def test_export_unix_only(self):
        output, _, _ = export_transcript(self.example(), 'csv', 'unix')
        row = next(csv.DictReader(io.StringIO(output)))
        self.assertIn('unix_start_ms', row)
        self.assertNotIn('video_start', row)

    def test_both_checkbox_semantics(self):
        output, _, _ = export_transcript(self.example(), 'csv', 'both')
        row = next(csv.DictReader(io.StringIO(output)))
        self.assertIn('unix_end_ms', row)
        self.assertIn('video_end', row)

    def test_subtitles_are_relative_even_with_unix_mode(self):
        project = self.example()
        project['video_start_utc'] = ''
        output, _, _ = export_transcript(project, 'srt', 'unix', 'segments', '02:00', '02:40')
        self.assertIn('00:01:50,000 --> 00:02:00,200', output)
        self.assertNotIn('00:05:00', output)

    def test_origins_are_required_for_unix(self):
        project = self.example()
        project['video_start_utc'] = ''
        with self.assertRaises(ValueError):
            export_transcript(project, 'csv', 'both')

    def test_export_nonoverlapping_range_is_empty(self):
        output, _, _ = export_transcript(self.example(), 'json', 'video', 'segments', '09:00', '09:30')
        self.assertEqual(json.loads(output)['entries'], [])


if __name__ == '__main__':
    unittest.main()
