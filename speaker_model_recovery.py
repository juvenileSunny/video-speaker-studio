"""Retry interrupted WeSpeaker downloads in the optional Docker edition."""
from pathlib import Path
from http.client import IncompleteRead
from urllib.error import URLError
import logging
import time

LOG = logging.getLogger(__name__)


def _signature(path):
    try:
        s = path.stat()
        return (s.st_size, s.st_mtime_ns, s.st_ino)
    except FileNotFoundError:
        return None


def run_with_model_recovery(operation, model_path, invalid_model_errors, *,
                            attempts=3, sleep=time.sleep):
    """Retry known network/model-parse errors, not arbitrary inference failures.

    The caller serializes AI jobs. Only the known English WeSpeaker cache
    file can be removed; no project data or other models are touched.
    """
    if attempts < 1:
        raise ValueError('attempts must be positive')
    path = Path(model_path)
    network_errors = (URLError, IncompleteRead, TimeoutError, ConnectionError)
    for attempt in range(1, attempts + 1):
        before = _signature(path)
        try:
            return operation()
        except (*network_errors, *invalid_model_errors) as exc:
            invalid = isinstance(exc, invalid_model_errors)
            if invalid and str(path) not in str(exc):
                # Do not remove another model or retry unrelated parser errors.
                raise
            after = _signature(path)
            if after is not None and (invalid or after != before):
                path.unlink(missing_ok=True)
                LOG.warning('Removed incomplete or invalid WeSpeaker cache: %s', path)
            LOG.warning('Speaker model attempt %d/%d failed: %s', attempt, attempts, exc)
            if attempt == attempts:
                raise RuntimeError(
                    'Speaker model could not be downloaded or loaded after '
                    f'{attempts} attempts. Check your internet connection and '
                    'retry, or disable multiple speaker detection.'
                ) from exc
            sleep(2 ** attempt)
