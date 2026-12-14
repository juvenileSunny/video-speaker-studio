import tempfile
import unittest
from pathlib import Path
from urllib.error import ContentTooShortError, URLError
from unittest.mock import Mock

from speaker_model_recovery import run_with_model_recovery


class InvalidProtobuf(Exception):
    pass


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'model.onnx'
        self.sleep = Mock()

    def run_op(self, op):
        return run_with_model_recovery(op, self.path, (InvalidProtobuf,), sleep=self.sleep)

    def test_success_uses_cache_without_retry(self):
        self.path.write_bytes(b'good')
        op = Mock(return_value='turns')
        self.assertEqual(self.run_op(op), 'turns')
        op.assert_called_once()
        self.sleep.assert_not_called()
        self.assertEqual(self.path.read_bytes(), b'good')

    def test_partial_download_removed_and_retried(self):
        calls = []
        def op():
            calls.append(1)
            self.assertFalse(self.path.exists())
            if len(calls) == 1:
                self.path.write_bytes(b'partial')
                raise ContentTooShortError('interrupted', None)
            self.path.write_bytes(b'complete')
            return 'turns'
        self.assertEqual(self.run_op(op), 'turns')
        self.assertEqual(len(calls), 2)
        self.assertEqual(self.path.read_bytes(), b'complete')

    def test_corrupt_cache_removed(self):
        self.path.write_bytes(b'corrupt')
        def op():
            if self.path.exists():
                raise InvalidProtobuf(f'Load model from {self.path} failed')
            return 'turns'
        self.assertEqual(self.run_op(op), 'turns')
        self.assertFalse(self.path.exists())

    def test_unrelated_network_error_keeps_unchanged_cache(self):
        self.path.write_bytes(b'good')
        op = Mock(side_effect=URLError('offline'))
        with self.assertRaisesRegex(RuntimeError, '3 attempts'):
            self.run_op(op)
        self.assertEqual(op.call_count, 3)
        self.assertEqual(self.path.read_bytes(), b'good')

    def test_final_failed_download_cleans_partial(self):
        def op():
            self.assertFalse(self.path.exists())
            self.path.write_bytes(b'partial')
            raise ContentTooShortError('interrupted', None)
        with self.assertRaisesRegex(RuntimeError, '3 attempts'):
            self.run_op(op)
        self.assertFalse(self.path.exists())

    def test_unrelated_parse_error_is_not_retried(self):
        self.path.write_bytes(b'good')
        op = Mock(side_effect=InvalidProtobuf('other.onnx failed'))
        with self.assertRaises(InvalidProtobuf):
            self.run_op(op)
        op.assert_called_once()
        self.assertEqual(self.path.read_bytes(), b'good')

    def test_other_errors_pass_through(self):
        op = Mock(side_effect=ValueError('bad audio'))
        with self.assertRaises(ValueError):
            self.run_op(op)
        op.assert_called_once()


if __name__ == '__main__':
    unittest.main()
