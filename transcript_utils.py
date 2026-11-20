"""Audio timestamp alignment and transcript export helpers.
All offsets are in seconds relative to media time zero.
"""
from __future__ import annotations

import csv
import io
import json
import math
import re
from datetime import datetime, timezone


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
              "text": joined, "source_ids": provenance}
    updated = segments[:indices[0]] + [merged] + segments[indices[-1]+1:]
    return updated, merged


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
