"""Split dialogue at original speech timing, not a character-length ratio."""
import csv
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from transcript_utils import suggest_split_time, split_segment_row, merge_segment_rows, export_transcript


class SplitDialoguesTests(unittest.TestCase):
    def setUp(self):
        self.row = {'id': 1, 'start': 120.2, 'end': 128.8, 'speaker_id': 'S1', 'text': 'We need to review this result.'}
        self.words = [dict(start=s, end=e, text=t, speaker_id='S1') for s,e,t in [
            (120.2,120.5,' We'), (120.6,121.0,' need'), (121.1,121.2,' to'),
            (125.4,126.1,' review'), (126.2,126.5,' this'), (127.8,128.8,' result.')]]
        self.rows = [self.row, {'id': 2, 'start': 130, 'end': 131, 'speaker_id':'S2','text':'Yes.'}]
        self.cursor = self.row['text'].index('review')

    def test_uneven_timing_uses_next_word_onset(self):
        result = suggest_split_time(self.row,self.words,self.row['text'],self.cursor)
        self.assertEqual(result['split_time'],125.4)
        self.assertEqual(result['method'],'word_timestamp')
        self.assertEqual((result['left'],result['right']),('We need to','review this result.'))

    def test_split_preserves_bounds_and_other_rows(self):
        updated, parts = split_segment_row(self.rows,0,self.cursor,125.4)
        self.assertEqual([(r['start'],r['end']) for r in parts],[(120.2,125.4),(125.4,128.8)])
        self.assertEqual([r['id'] for r in updated],[1,3,2])
        self.assertEqual([r['speaker_id'] for r in parts],['S1','S1'])
        self.assertEqual(updated[-1],self.rows[-1]); self.assertEqual(len(self.rows),2)
        self.assertEqual(parts[1]['source_ids'],[1])

    def test_edited_punctuation_and_case(self):
        text = 'WE need to, review this result!'
        self.assertEqual(suggest_split_time(self.row,self.words,text,text.index('review'))['split_time'],125.4)

    def test_edited_text_with_original_adjacent_words(self):
        text = 'Now we need to review this result.'
        result = suggest_split_time(self.row,self.words,text,text.index('review'))
        self.assertEqual(result['split_time'],125.4)
        self.assertEqual(result['method'],'edited_word_alignment')

    def test_missing_or_changed_boundary_requires_manual_time(self):
        text = 'We need to inspect this result.'
        self.assertIsNone(suggest_split_time(self.row,self.words,text,text.index('inspect'))['split_time'])
        self.assertIsNone(suggest_split_time(self.row,[],self.row['text'],self.cursor)['split_time'])
        self.assertIsNone(suggest_split_time(self.row,[{**self.row}],self.row['text'],self.cursor)['split_time'])

    def test_repeated_edited_boundary_is_not_guessed(self):
        text = 'go now go now'
        row = dict(self.row,text=text)
        words = [dict(start=121+i,end=121.5+i,text=t) for i,t in enumerate(text.split())]
        result = suggest_split_time(row,words,'please '+text,10)
        self.assertIsNone(result['split_time'])

    def test_manual_split_validates_cursor_and_time(self):
        for cursor in (0,len(self.row['text']),True):
            with self.subTest(cursor=cursor),self.assertRaises(ValueError):
                split_segment_row(self.rows,0,cursor,125.4)
        for time in (120.2,128.8,130,None,'nan',True):
            with self.subTest(time=time),self.assertRaises(ValueError):
                split_segment_row(self.rows,0,self.cursor,time)
        _,parts = split_segment_row(self.rows,0,self.cursor,'00:02:05.325')
        self.assertEqual(parts[1]['start'],125.325)

    def test_inside_word_requires_manual_time(self):
        self.assertIsNone(suggest_split_time(self.row,self.words,self.row["text"],1)["split_time"])
        _,parts=split_segment_row(self.rows,0,1,120.3)
        self.assertEqual(parts[0]["text"],"W")
        self.assertEqual(parts[1]["start"],120.3)

    def test_split_again_and_merge_retains_provenance(self):
        updated, parts = split_segment_row(self.rows,0,self.cursor,125.4)
        right = parts[1]
        result = suggest_split_time(right,self.words,right['text'],right['text'].index('this'))
        self.assertEqual(result['split_time'],126.2)
        updated, _ = split_segment_row(updated,1,right['text'].index('this'),126.2)
        self.assertEqual(len(set(r['id'] for r in updated)),4)
        merged, row = merge_segment_rows(updated,[0,1,2])
        self.assertEqual(row['source_ids'],[1]); self.assertEqual(row['text'],self.row['text'])
        self.assertEqual((row['start'],row['end']),(120.2,128.8))

    def test_split_merged_dialogue(self):
        first,second = split_segment_row(self.rows,0,self.cursor,125.4)[1]
        updated,merged = merge_segment_rows([first,second],[0,1])
        result = suggest_split_time(merged,self.words,merged['text'],self.cursor)
        self.assertEqual(result['split_time'],125.4)

    def test_exports_and_original_words(self):
        updated,_ = split_segment_row(self.rows,0,self.cursor,125.4)
        project = dict(segments=updated,words=self.words,speakers={'S1':'Researcher','S2':'Participant'},
                       video_start_utc='2026-11-18T17:00:00-05:00',duration_seconds=600)
        body,_,_ = export_transcript(project,'csv','both')
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(rows[0]['video_end'],'00:02:05.400')
        self.assertEqual(rows[1]['video_start'],'00:02:05.400')
        self.assertEqual(int(rows[1]['unix_start_ms']),1795039200000+125400)
        body,_,_ = export_transcript(project,'srt','video')
        self.assertIn('00:02:00,200 --> 00:02:05,400',body)
        self.assertIn('00:02:05,400 --> 00:02:08,800',body)
        self.assertEqual(len(project['words']),6)

    def test_api_preview_commit_persistence_and_stale_text(self):
        try:
            import app as server
        except ImportError:
            self.skipTest('Flask not installed')
        with tempfile.TemporaryDirectory() as tmp, patch.object(server,'WORKSPACE',Path(tmp)):
            pid='a'*32; (Path(tmp)/pid).mkdir()
            server.write_project(pid,dict(segments=self.rows,words=self.words))
            client=server.app.test_client()
            url=f'/api/project/{pid}/split-segment'
            payload=dict(index=0,segment_id=1,text=self.row['text'],cursor=self.cursor)
            response=client.post(url,json=dict(payload,preview=True))
            self.assertEqual(response.status_code,200); self.assertEqual(response.json['split_time'],125.4)
            self.assertEqual(len(server.read_project(pid)['segments']),2)
            response=client.post(url,json=dict(payload,text='stale',split_time=125.4))
            self.assertEqual(response.status_code,409)
            response=client.post(url,json=dict(payload,split_time=125.4))
            self.assertEqual(response.status_code,200)
            saved=server.read_project(pid)
            self.assertEqual(len(saved['segments']),3); self.assertEqual(saved['words'],self.words)
            self.assertEqual(saved['segments'][1]['start'],125.4)

if __name__ == '__main__': unittest.main()
