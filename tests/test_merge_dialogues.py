"""Tests for user-selected transcript line merging and final exports."""
import csv
import io
import json
import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from transcript_utils import merge_segment_rows, export_transcript


class MergeDialoguesTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            {"id": 1, "start": 120.5, "end": 121.2, "speaker_id": "S1", "text": "The immune"},
            {"id": 2, "start": 121.4, "end": 122.3, "speaker_id": "S1", "text": "system protects"},
            {"id": 3, "start": 122.4, "end": 123.8, "speaker_id": "S1", "text": "the body."},
            {"id": 4, "start": 124.1, "end": 126.3, "speaker_id": "S2", "text": "Exactly."},
        ]

    def test_merge_three_with_original_times(self):
        updated, merged = merge_segment_rows(self.rows, [2, 0, 1])
        self.assertEqual(len(updated), 2)
        self.assertEqual(merged['text'], 'The immune system protects the body.')
        self.assertEqual((merged['start'], merged['end']), (120.5, 123.8))
        self.assertEqual(merged['speaker_id'], 'S1')
        self.assertEqual(merged['source_ids'], [1, 2, 3])
        self.assertEqual(updated[1], self.rows[3])
        self.assertEqual(len(self.rows), 4)  # no accidental mutation of prior list

    def test_merge_twice_keeps_original_source_ids(self):
        first, merged = merge_segment_rows(self.rows, [0, 1])
        second, merged2 = merge_segment_rows(first, [0, 1])
        self.assertEqual(merged2['source_ids'], [1, 2, 3])
        self.assertEqual(merged2['text'], 'The immune system protects the body.')
        self.assertEqual(len(second), 2)

    def test_merge_prevents_different_speakers(self):
        with self.assertRaisesRegex(ValueError, 'different speakers'):
            merge_segment_rows(self.rows, [2, 3])

    def test_merge_requires_consecutive(self):
        with self.assertRaisesRegex(ValueError, 'consecutive'):
            merge_segment_rows(self.rows, [0, 2])

    def test_merge_requires_two_lines(self):
        with self.assertRaises(ValueError):
            merge_segment_rows(self.rows, [0])

    def test_merge_rejects_duplicate_and_out_of_range(self):
        for choice in ([1, 1], [0, 99], [False, 1], [0, 1.5]):
            with self.subTest(choice=choice), self.assertRaises(ValueError):
                merge_segment_rows(self.rows, choice)

    def test_punctuation_kept_and_extra_spaces_collapsed_before_punctuation(self):
        rows = [{**self.rows[0], 'text': 'Hello '}, {**self.rows[1], 'text': ' , world!'}]
        _, merged = merge_segment_rows(rows, [0, 1])
        self.assertEqual(merged['text'], 'Hello, world!')

    def test_existing_export_formats_use_merged_segment(self):
        result, _ = merge_segment_rows(self.rows, [0, 1, 2])
        project = {
            'original_filename':'meeting.mp4', 'video_start_utc':'2026-11-18T17:00:00-05:00',
            'duration_seconds':600, 'speakers':{'S1':'Researcher','S2':'Participant'},
            'segments':result, 'words':[]
        }
        csv_text, _, _ = export_transcript(project,'csv','both')
        entries = list(csv.DictReader(io.StringIO(csv_text)))
        self.assertEqual(len(entries),2)
        self.assertEqual(entries[0]['speaker_name'],'Researcher')
        self.assertEqual(entries[0]['video_start'],'00:02:00.500')
        self.assertEqual(entries[0]['video_end'],'00:02:03.800')
        self.assertEqual(int(entries[0]['unix_start_ms']),1795039200000+120500)
        self.assertEqual(int(entries[0]['unix_end_ms']),1795039200000+123800)
        self.assertEqual(entries[0]['text'],'The immune system protects the body.')
        data, _, _ = export_transcript(project,'json','video')
        self.assertEqual(len(json.loads(data)['entries']),2)
        srt, _, _ = export_transcript(project,'srt','video')
        self.assertIn('00:02:00,500 --> 00:02:03,800',srt)
        self.assertIn('Researcher: The immune system protects the body.',srt)

if __name__ == '__main__':
    unittest.main()
