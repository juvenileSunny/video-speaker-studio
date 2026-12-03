"""Audio timestamp alignment and transcript export helpers.
All offsets are in seconds relative to media time zero.
"""
from __future__ import annotations

import csv
import io
import json
import math
import re
import shutil
import subprocess
import unicodedata
from difflib import SequenceMatcher
from datetime import datetime, timezone, timedelta


def format_clock(seconds: float, srt: bool = False) -> str:
    milliseconds = max(0, round(float(seconds) * 1000))
    hours, rem = divmod(milliseconds, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    whole_seconds, milli = divmod(rem, 1000)
    sep = "," if srt else "."
    return f"{hours:02}:{minutes:02}:{whole_seconds:02}{sep}{milli:03}"


def parse_video_origin(iso_timestamp: str | None) -> int | None:
    """UTC unix milliseconds of the first video frame, if supplied."""
    if not iso_timestamp or not iso_timestamp.strip():
        return None
    try:
        dt = datetime.fromisoformat(iso_timestamp.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("Use ISO 8601, e.g. 2026-11-18T17:00:00-05:00") from exc
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("The recording start must include a timezone offset or Z (UTC).")
    return round(dt.timestamp() * 1000)





def recording_metadata_candidates(probe: dict) -> list[dict]:
    """Extract embedded date tags; never infer a timezone or use filesystem dates."""
    tags_by_source = [("Container", (probe.get("format") or {}).get("tags") or {})]
    for stream in probe.get("streams") or []:
        tags_by_source.append((f"{stream.get('codec_type', 'media').title()} stream {stream.get('index', '?')}", stream.get("tags") or {}))
    priorities = {"datetimeoriginal": 0, "date_time_original": 0,
                  "com.apple.quicktime.creationdate": 1, "creationdate": 1,
                  "recording_time": 1, "recording_date": 1, "date_recorded": 1,
                  "creation_time": 2, "mediacreatedate": 3, "trackcreatedate": 3,
                  "date": 4, "encoded_date": 5, "encoding_time": 5}
    candidates = []
    for source, tags in tags_by_source:
        for key, value in tags.items():
            priority = priorities.get(key.lower())
            if priority is None or not isinstance(value, str) or not value.strip():
                continue
            raw = value.strip()
            # Require an actual clock time, not merely a date or year.
            iso = None
            milliseconds = None
            if re.search(r"[T ]\d{2}:\d{2}", raw):
                try:
                    dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
                    if dt.utcoffset() is not None and dt.year > 1:
                        milliseconds = parse_video_origin(raw)
                        iso = (datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(milliseconds=milliseconds)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
                except (ValueError, OverflowError, OSError):
                    iso = milliseconds = None
            candidates.append({"source": f"{source} · {key}", "raw": raw,
                               "iso": iso, "unix_ms": milliseconds, "priority": priority})
    return sorted(candidates, key=lambda c: (c["priority"], c["iso"] is None))


def extract_recording_metadata(media_file) -> dict:
    """Read original embedded tags with FFprobe. Failure never blocks upload."""
    probe = shutil.which("ffprobe")
    if not probe:
        return {"candidates": [], "error": "FFprobe is not available on PATH."}
    try:
        result = subprocess.run([probe, "-v", "error", "-show_format", "-show_streams",
                                 "-of", "json", str(media_file)], capture_output=True,
                                text=True, encoding="utf-8", errors="replace", check=True, timeout=30)
        return {"candidates": recording_metadata_candidates(json.loads(result.stdout))}
    except (OSError, ValueError, subprocess.SubprocessError):
        return {"candidates": [], "error": "Could not read embedded video metadata."}

def parse_media_time(value, label="Time") -> float | None:
    """Parse seconds, MM:SS[.mmm], or HH:MM:SS[.mmm] without timezone."""
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValueError(f"{label} must be a video time such as 00:02:30.")
    try:
        if isinstance(value, (int, float)):
            seconds = float(value)
        else:
            string = str(value).strip()
            if not string:
                return None
            if ":" not in string:
                if not re.fullmatch(r"\d+(?:\.\d{1,3})?", string):
                    raise ValueError()
                seconds = float(string)
            else:
                fields = string.split(":")
                if len(fields) not in (2, 3) or not all(re.fullmatch(r"\d+", x) for x in fields[:-1]) or not re.fullmatch(r"\d{1,2}(?:\.\d{1,3})?", fields[-1]):
                    raise ValueError()
                secs = float(fields[-1])
                minutes = int(fields[-2])
                if secs >= 60 or (len(fields) == 3 and minutes >= 60):
                    raise ValueError()
                seconds = 60 * minutes + secs
                if len(fields) == 3:
                    seconds += 3600 * int(fields[0])
    except (TypeError, ValueError):
        raise ValueError(f"{label} must use seconds, MM:SS, or HH:MM:SS.mmm (e.g. 00:02:30).") from None
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError(f"{label} must be a nonnegative, finite time.")
    return round(seconds, 3)


def normalize_media_range(start=None, end=None, duration=None) -> tuple[float, float | None]:
    """Validate a media-time window, end exclusive; blank means video end."""
    start_s = parse_media_time(start, "Start time")
    end_s = parse_media_time(end, "End time")
    start_s = 0.0 if start_s is None else start_s
    if end_s is not None and end_s <= start_s:
        raise ValueError("End time must be after start time.")
    if duration is not None:
        d = float(duration)
        if math.isfinite(d) and d > 0:
            if start_s >= d:
                raise ValueError(f"Start time must be before the video ends ({format_clock(d)}).")
            if end_s is not None and end_s > d + 0.15:
                raise ValueError(f"End time exceeds the video duration ({format_clock(d)}).")
            if end_s is not None:
                end_s = min(end_s, d)
    return start_s, end_s


def add_time_offset(records: list[dict], offset: float) -> None:
    """Shift model-relative start/end coordinates into original video time."""
    for record in records:
        record["start"] = round(float(record["start"]) + offset, 3)
        record["end"] = round(float(record["end"]) + offset, 3)


def filter_rows_by_range(rows: list[dict], start: float, end: float | None) -> list[dict]:
    """Include transcript rows overlapping the requested export interval.

    A whole phrase is retained when it crosses a boundary: splitting the text
    of an edited phrase without re-aligning words would misrepresent the audio.
    """
    return [row for row in rows
            if float(row["end"]) > start and (end is None or float(row["start"]) < end)]


def overlap(a: float, b: float, c: float, d: float) -> float:
    return max(0.0, min(b, d) - max(a, c))


def match_speaker(start: float, end: float, turns: list[dict]) -> str | None:
    """Assign a word to the speaker whose turn overlaps the word most.
    For rounding gaps up to 300 ms, fall back to the nearest diarized turn.
    """
    best = None
    best_overlap = 0.0
    for turn in turns:
        score = overlap(start, end, turn["start"], turn["end"])
        if score > best_overlap:
            best_overlap = score
            best = turn["speaker_id"]
    if best_overlap > 0:
        return best
    if not turns:
        return None
    midpoint = (start + end) / 2
    closest = min(turns, key=lambda t: min(abs(midpoint - t["start"]), abs(midpoint - t["end"])))
    dist = min(abs(midpoint - closest["start"]), abs(midpoint - closest["end"]))
    return closest["speaker_id"] if dist <= 0.3 else None


def make_segments(raw_asr_segments: list[dict], turns: list[dict]) -> tuple[list[dict], list[dict]]:
    """Assign words to speakers; split transcript on speaker changes and pauses.

    When no diarization turns exist, use None (unassigned), not a fake speaker.
    """
    words: list[dict] = []
    for seg in raw_asr_segments:
        tokens = seg.get("words") or []
        if tokens:
            for tok in tokens:
                start, end = tok.get("start"), tok.get("end")
                if start is None or end is None:
                    continue
                words.append({"start": round(float(start), 3), "end": round(float(end), 3),
                              "text": str(tok.get("word", "")),
                              "speaker_id": match_speaker(float(start), float(end), turns)})
        else:
            start, end = float(seg["start"]), float(seg["end"])
            words.append({"start": round(start, 3), "end": round(end, 3),
                          "text": str(seg.get("text", "")),
                          "speaker_id": match_speaker(start, end, turns)})
    words.sort(key=lambda w: (w["start"], w["end"]))
    chunks: list[dict] = []
    buffer: list[dict] = []

    def flush() -> None:
        if not buffer:
            return
        text = "".join(w["text"] for w in buffer).strip()
        if text:
            chunks.append({"id": len(chunks) + 1,
                           "start": buffer[0]["start"], "end": buffer[-1]["end"],
                           "speaker_id": buffer[0]["speaker_id"], "text": text})
        buffer.clear()

    for w in words:
        if buffer and (w["speaker_id"] != buffer[0]["speaker_id"]
                       or w["start"] - buffer[-1]["end"] > 1.4
                       or w["end"] - buffer[0]["start"] > 13.0
                       or len(buffer) >= 42):
            flush()
        buffer.append(w)
    flush()
    return chunks, words



def merge_segment_rows(segments: list[dict], selected_indices: list[int]) -> tuple[list[dict], dict]:
    """Combine 2+ consecutive transcript rows without changing the original timeline.

    Speaker ID must match across rows; otherwise a merge would conceal a speaker
    transition. Text is concatenated, not re-transcribed or grammatically rewritten.
    """
    if not isinstance(segments, list) or not isinstance(selected_indices, list):
        raise ValueError("Invalid merge selection.")
    if (len(selected_indices) < 2 or len(selected_indices) > 200
            or any(type(i) is not int for i in selected_indices)
            or len(set(selected_indices)) != len(selected_indices)):
        raise ValueError("Select at least 2 distinct dialogue lines (maximum 200).")
    indices = sorted(selected_indices)
    if indices[0] < 0 or indices[-1] >= len(segments):
        raise ValueError("A selected dialogue line no longer exists. Reload the transcript.")
    if indices != list(range(indices[0], indices[-1] + 1)):
        raise ValueError("Select consecutive dialogue lines to merge (no gaps).")
    lines = [segments[i] for i in indices]
    speaker_ids = {row.get("speaker_id") for row in lines}
    if len(speaker_ids) != 1:
        raise ValueError("Selected lines have different speakers. Correct their speaker assignments before merging.")
    start = min(float(row["start"]) for row in lines)
    end = max(float(row["end"]) for row in lines)
    if not (math.isfinite(start) and math.isfinite(end) and end > start):
        raise ValueError("Selected dialogue lines have invalid timestamps.")
    # Preserve capitalization and punctuation. The user can clean up the final sentence.
    joined = " ".join(str(row.get("text", "")).strip() for row in lines if str(row.get("text", "")).strip())
    joined = re.sub(r"\s+([,.;:!?])", r"\1", joined).strip()
    if not joined:
        raise ValueError("Selected dialogue lines do not contain any text.")
    if len(joined) > 20000:
        raise ValueError("Merged text exceeds the 20,000-character limit. Merge fewer lines.")
    provenance = []
    for row in lines:
        provenance.extend(row.get("source_ids") or [row.get("id")])
    merged = {**lines[0], "start": round(start, 3), "end": round(end, 3),
              "text": joined, "source_ids": list(dict.fromkeys(provenance))}
    updated = segments[:indices[0]] + [merged] + segments[indices[-1]+1:]
    return updated, merged



def _split_parts(text: str, cursor: int) -> tuple[str, str]:
    """Cursor is a Unicode code-point offset, not a JavaScript UTF-16 offset."""
    if not isinstance(text, str) or len(text) > 20000:
        raise ValueError("Invalid transcript text.")
    if type(cursor) is not int or not 0 < cursor < len(text):
        raise ValueError("Place the text cursor inside the dialogue.")
    left, right = text[:cursor].strip(), text[cursor:].strip()
    if not left or not right:
        raise ValueError("Both new dialogue lines must contain text.")
    return left, right


def _alignment_tokens(text):
    # Ignore punctuation/case corrections, without treating new words as timed.
    return [key for token in text.split()
            if (key := "".join(c for c in unicodedata.normalize("NFC", token.casefold()) if unicodedata.category(c)[0] in "LMN"))]


def _segment_bounds(segment):
    start, end = float(segment["start"]), float(segment["end"])
    if not (math.isfinite(start) and math.isfinite(end) and end > start):
        raise ValueError("Dialogue has invalid timestamps.")
    return start, end


def suggest_split_time(segment: dict, words: list[dict], text: str, cursor: int) -> dict:
    """Use original word onsets; never estimate time from text length.

    Exact token alignment is preferred. After edits, accept only a unique
    adjacent pair of matching tokens supported by sequence alignment.
    Otherwise require a manually verified video time.
    """
    left, right = _split_parts(text, cursor)
    start, end = _segment_bounds(segment)
    before, after = _alignment_tokens(left), _alignment_tokens(right)
    current = before + after
    source, records = [], []
    for w in sorted(words, key=lambda w: (float(w["start"]), float(w["end"]))):
        ws, we = float(w["start"]), float(w["end"])
        # Include words whose midpoint lies within this dialogue's timeline.
        if not start <= (ws + we) / 2 < end:
            continue
        for token in _alignment_tokens(str(w.get("text", ""))):
            source.append(token)
            records.append(w)
    result = {"left": left, "right": right, "split_time": None,
              "method": "manual", "message": "No reliable word boundary found. Listen to the original audio and set the split time using the video playhead."}
    if not (text[cursor-1].isspace() or text[cursor].isspace()):
        return result  # An intra-word or unspaced-script split needs manual timing.
    if not before or not after or len(source) < 2:
        return result
    k = len(before)
    j = None
    method = "word_timestamp"
    if current == source:
        j = k
    else:
        pair = current[k-1:k+1]
        hits = [i for i in range(1, len(source)) if source[i-1:i+1] == pair]
        current_hits = [i for i in range(1, len(current)) if current[i-1:i+1] == pair]
        mapping = {}
        for block in SequenceMatcher(None, current, source, autojunk=False).get_matching_blocks():
            mapping.update((block.a+i, block.b+i) for i in range(block.size))
        if len(hits) == len(current_hits) == 1 and mapping.get(k-1) == hits[0]-1 and mapping.get(k) == hits[0]:
            j = hits[0]
            method = "edited_word_alignment"
    if j is None or records[j-1] is records[j]:
        return result  # No separate timed word on either side.
    boundary = round(float(records[j]["start"]), 3)
    if not start < boundary < end:
        return result
    result.update(split_time=boundary, method=method,
                  message=("Suggested from the original word onset. Listen and adjust if needed." if method == "word_timestamp"
                           else "Suggested from matching original words in edited text. Verify against the audio."))
    return result


def split_segment_row(segments: list[dict], index: int, cursor: int, split_time) -> tuple[list[dict], list[dict]]:
    """Split a dialogue at a confirmed original-media timestamp; preserve outer bounds."""
    if type(index) is not int or not 0 <= index < len(segments):
        raise ValueError("Dialogue no longer exists. Reload the transcript.")
    row = segments[index]
    left, right = _split_parts(row["text"], cursor)
    start, end = _segment_bounds(row)
    boundary = parse_media_time(split_time, "Split time")
    if boundary is None or not start < boundary < end:
        raise ValueError("Split time must be strictly inside the original dialogue.")
    # IDs are stable and unique even if earlier rows were merged or split.
    used_ids = [i for r in segments for i in [r.get("id"), *(r.get("source_ids") or [])] if type(i) is int]
    new_id = max(used_ids, default=0) + 1
    provenance = list(row.get("source_ids") or [row["id"]])
    first = {**row, "end": boundary, "text": left, "source_ids": provenance.copy()}
    second = {**row, "id": new_id, "start": boundary, "text": right, "source_ids": provenance.copy()}
    return segments[:index] + [first, second] + segments[index+1:], [first, second]


def speaker_name(record: dict, names: dict) -> str:
    sid = record.get("speaker_id")
    return names.get(sid) or sid or "Unassigned"


def export_transcript(project: dict, fmt: str, timestamp_mode: str = "video", granularity: str = "segments",
                      export_start=None, export_end=None) -> tuple[str, str, str]:
    """Return (text, mime_type, suggested filename)."""
    if fmt not in {"txt", "csv", "tsv", "json", "jsonl", "srt", "vtt"}:
        raise ValueError("Unsupported export format")
    if timestamp_mode not in {"video", "unix", "both"}:
        raise ValueError("Unsupported timestamp mode")
    if granularity not in {"segments", "words"}:
        raise ValueError("Unsupported transcript granularity")
    # Subtitle specifications require timestamps relative to the video, not absolute Unix time.
    if fmt in {"srt", "vtt"}:
        timestamp_mode = "video"
    origin = parse_video_origin(project.get("video_start_utc"))
    if timestamp_mode in {"unix", "both"} and origin is None:
        raise ValueError("Enter recording start time with a timezone before exporting Unix timestamps.")
    # Subtitle formats must always use relative media timestamps.
    if fmt in {"srt", "vtt"} and granularity == "words":
        raise ValueError("SRT and VTT currently use transcript segments (not words).")
    rows = project.get("words", []) if granularity == "words" else project.get("segments", [])
    export_start_s, export_end_s = normalize_media_range(export_start, export_end, project.get("duration_seconds"))
    rows = filter_rows_by_range(rows, export_start_s, export_end_s)
    names = project.get("speakers", {})
    base = "transcript_" + ("words" if granularity == "words" else "segments")

    if export_start_s > 0 or export_end_s is not None:
        stamp = lambda seconds: (f"{seconds:.3f}".rstrip("0").rstrip(".")).replace(".", "p")
        base += "_" + stamp(export_start_s) + "s-to-" + (stamp(export_end_s) + "s" if export_end_s is not None else "end")

    def enriched(item: dict) -> dict:
        s, e = float(item["start"]), float(item["end"])
        result = {"speaker_id": item.get("speaker_id"),
                  "speaker_name": speaker_name(item, names), "text": item.get("text", "")}
        if timestamp_mode in {"video", "both"} or fmt in {"srt", "vtt"}:
            result.update(start_seconds=s, end_seconds=e,
                          video_start=format_clock(s), video_end=format_clock(e))
        if timestamp_mode in {"unix", "both"}:
            result.update(unix_start_ms=origin + round(s * 1000),
                          unix_end_ms=origin + round(e * 1000))
        return result

    if fmt in {"srt", "vtt"}:
        cue_lines = ["WEBVTT", ""] if fmt == "vtt" else []
        for index, item in enumerate(rows, 1):
            s, e = format_clock(item["start"], fmt == "srt"), format_clock(item["end"], fmt == "srt")
            if fmt == "srt":
                cue_lines.append(str(index))
            cue_lines += [f"{s} --> {e}", f"{speaker_name(item, names)}: {item['text']}", ""]
        return "\n".join(cue_lines), "text/plain; charset=utf-8", base + "." + fmt
    data = [enriched(item) for item in rows]
    if fmt == "json":
        obj = {"source_video": project.get("original_filename"),
               "timestamp_mode": timestamp_mode,
               "video_start_utc": project.get("video_start_utc") or None,
               "speakers": names, "granularity": granularity,
               "export_range_seconds": {"start": export_start_s, "end": export_end_s},
               "entries": data}
        return json.dumps(obj, indent=2, ensure_ascii=False), "application/json", base + ".json"
    if fmt == "jsonl":
        return "\n".join(json.dumps(x, ensure_ascii=False) for x in data) + "\n", "application/x-ndjson", base + ".jsonl"
    if fmt in {"csv", "tsv"}:
        columns = ["speaker_id", "speaker_name", "text"]
        if timestamp_mode in {"video", "both"}:
            columns = ["start_seconds", "end_seconds", "video_start", "video_end"] + columns
        if timestamp_mode in {"unix", "both"}:
            columns = ["unix_start_ms", "unix_end_ms"] + columns
        buffer = io.StringIO(newline="")
        writer = csv.DictWriter(buffer, fieldnames=columns, delimiter="," if fmt == "csv" else "\t")
        writer.writeheader()
        writer.writerows(data)
        return buffer.getvalue(), "text/csv; charset=utf-8" if fmt == "csv" else "text/tab-separated-values; charset=utf-8", base + "." + fmt
    lines = []
    for item in data:
        parts = []
        if "video_start" in item:
            parts.append(f"[{item['video_start']} – {item['video_end']}]")
        if "unix_start_ms" in item:
            parts.append(f"[unix ms {item['unix_start_ms']} – {item['unix_end_ms']}]")
        lines.append(" ".join(parts + [item["speaker_name"] + ":", item["text"]]).strip())
    return "\n".join(lines) + "\n", "text/plain; charset=utf-8", base + ".txt"
