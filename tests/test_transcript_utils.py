import unittest
from datetime import datetime, timezone
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from transcript_utils import format_clock, parse_video_origin, match_speaker, make_segments, export_transcript


class TranscriptUtilsTest(unittest.TestCase):
    def sample_project(self):
        return {
            'original_filename':'meeting.mp4',
            'video_start_utc': '2026-11-18T17:00:00-05:00',
            'speakers': {'SPEAKER_00': 'Researcher', 'SPEAKER_01': 'Participant'},
            'segments':[{'id':1,'speaker_id':'SPEAKER_00','start':0,'end':2.15,'text':'Hello.'},
                        {'id':2,'speaker_id':'SPEAKER_01','start':2.3,'end':4.7,'text':'Hi there.'}],
            'words':[{'speaker_id':'SPEAKER_00','start':0,'end':.8,'text':' Hello.'}]
        }

    def test_clock(self):
        self.assertEqual(format_clock(3661.567), '01:01:01.567')
        self.assertEqual(format_clock(80.5, True), '00:01:20,500')

    def test_origin(self):
        self.assertEqual(parse_video_origin('2026-11-18T17:00:00-05:00'),
                         round(datetime(2026,11,18,22,tzinfo=timezone.utc).timestamp()*1000))
        with self.assertRaises(ValueError):parse_video_origin('2026-11-18T17:00:00')

    def test_match_speaker(self):
        turns=[{'start':0,'end':1,'speaker_id':'a'},{'start':1,'end':2,'speaker_id':'b'}]
        self.assertEqual(match_speaker(.1,.7,turns),'a')
        self.assertEqual(match_speaker(1.1,1.8,turns),'b')
        self.assertIsNone(match_speaker(10,11,turns))

    def test_make_segments(self):
        raw=[{'start':0,'end':3,'text':' Hello there again', 'words':[
             {'start':0,'end':.5,'word':' Hello'},
             {'start':.6,'end':1,'word':' there'},
             {'start':1.2,'end':1.7,'word':' again'}]}]
        turns=[{'start':0,'end':.7,'speaker_id':'a'}, {'start':.7,'end':2.0,'speaker_id':'b'}]
        chunks,words=make_segments(raw,turns)
        self.assertEqual(len(chunks),2)
        self.assertEqual(chunks[0]['text'],'Hello')
        self.assertEqual(chunks[1]['text'],'there again')
        self.assertEqual([c['speaker_id'] for c in chunks],['a','b'])

    def test_export_csv_both(self):
        data=self.sample_project()
        text,mime,name=export_transcript(data,'csv','both')
        self.assertTrue(text.startswith('unix_start_ms,unix_end_ms,start_seconds'))
        self.assertIn('Researcher',text)
        self.assertIn('00:00:02.150',text)
        self.assertEqual(name,'transcript_segments.csv')

    def test_export_srt_is_relative_even_when_unix_selected(self):
        data=self.sample_project()
        data['video_start_utc']=''
        text,_,_=export_transcript(data,'srt','unix')
        self.assertIn('00:00:00,000 --> 00:00:02,150',text)
        self.assertIn('Researcher: Hello.',text)

    def test_unix_requires_start(self):
        data=self.sample_project()
        data['video_start_utc']=''
        with self.assertRaises(ValueError):export_transcript(data,'csv','unix')

    def test_word_json(self):
        data=self.sample_project()
        output,_,_=export_transcript(data,'json','video','words')
        import json
        result=json.loads(output)
        self.assertEqual(result['granularity'],'words')
        self.assertEqual(len(result['entries']),1)


if __name__=='__main__':unittest.main()
