"""Local, single-user video + speaker transcription studio.
No remote server or hosted processing: user runs this app on their machine.
Models may download checkpoints when first used.
"""
from __future__ import annotations

import gc
import json
import os
import shutil
import subprocess
import threading
import traceback
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from flask import Flask, Response, jsonify, request, send_file, send_from_directory
from werkzeug.utils import secure_filename

from transcript_utils import (extract_recording_metadata, export_transcript, make_segments, parse_video_origin,
                              normalize_media_range, add_time_offset, format_clock, merge_segment_rows,
                              suggest_split_time, split_segment_row)

ROOT = Path(__file__).resolve().parent
VERSION_FILE = ROOT / "VERSION"
VERSION = VERSION_FILE.read_text(encoding="utf-8").strip() if VERSION_FILE.is_file() else "unknown"
WORKSPACE = ROOT / "workspace"
WORKSPACE.mkdir(parents=True, exist_ok=True)
ALLOWED = {".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi"}
MAX_UPLOAD_BYTES = 12 * 1024 ** 3

app = Flask(__name__, static_folder="static")
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
STATUS = {}
STATUS_LOCK = threading.Lock()
AI_LOCK = threading.Lock()  # Avoid concurrent GPU model loads on one workstation.


def project_dir(pid):
    if not isinstance(pid, str) or len(pid) != 32 or not all(c in "0123456789abcdef" for c in pid):
        raise ValueError("Invalid project ID")
    folder = WORKSPACE / pid
    if not folder.is_dir():
        raise FileNotFoundError("Project not found")
    return folder


def read_project(pid):
    with (project_dir(pid) / "project.json").open(encoding="utf-8") as file:
        return json.load(file)


def write_project(pid, data):
    folder = project_dir(pid)
    temporary = folder / "project.tmp"
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    temporary.replace(folder / "project.json")


def status_update(pid, state, message, **extra):
    with STATUS_LOCK:
        STATUS[pid] = {"state": state, "message": message, **extra}


def ffmpeg_binary():
    candidate = shutil.which("ffmpeg")
    if not candidate:
        raise RuntimeError("FFmpeg is not installed or is not on PATH. Install it and restart the app.")
    return candidate


def ffprobe_duration(media_file: Path):
    probe = shutil.which("ffprobe")
    if probe is None:
        return None
    try:
        result = subprocess.run([probe, "-v", "error", "-show_entries", "format=duration",
                                 "-of", "default=noprint_wrappers=1:nokey=1", str(media_file)],
                                capture_output=True, text=True, check=True, timeout=60)
        return round(float(result.stdout.strip()), 3)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def run_command(args, cwd=None):
    proc = subprocess.run(args, cwd=cwd, text=True, capture_output=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg failed ({proc.returncode}):\n{proc.stderr[-2400:]}")


def detect_local_speakers(wav_file: Path, min_speakers=None, max_speakers=None):
    """Convert token-free FoxNose diarize output into the app's speaker-turn format.

    The open-source `diarize` package runs locally on CPU. It automatically
    estimates speaker count when not constrained. It cannot resolve overlap.
    """
    try:
        from diarize import diarize
    except ImportError as exc:
        raise RuntimeError("Speaker detector is not installed. Run: python -m pip install diarize") from exc
    kwargs = {}
    minimum = int(min_speakers) if min_speakers not in (None, "") else None
    maximum = int(max_speakers) if max_speakers not in (None, "") else None
    if minimum is not None and maximum is not None and minimum == maximum:
        kwargs["num_speakers"] = minimum
    else:
        if minimum is not None:
            kwargs["min_speakers"] = minimum
        if maximum is not None:
            kwargs["max_speakers"] = maximum
    if os.environ.get("VSS_DOCKER_MODEL_RECOVERY") == "1":
        from onnxruntime.capi.onnxruntime_pybind11_state import InvalidProtobuf
        from speaker_model_recovery import run_with_model_recovery
        output = run_with_model_recovery(
            lambda: diarize(str(wav_file), **kwargs),
            Path.home() / ".wespeaker" / "en" / "model.onnx",
            (InvalidProtobuf,),
        )
    else:
        output = diarize(str(wav_file), **kwargs)
    turns = []
    for segment in output.segments:
        start, end = float(segment.start), float(segment.end)
        if end > start:
            turns.append({"start": start, "end": end, "speaker_id": str(segment.speaker)})
    return sorted(turns, key=lambda item: item["start"])


def transcription_job(pid, options):
    try:
        with AI_LOCK:
            folder = project_dir(pid)
            data = read_project(pid)
            input_video = folder / data["video_file"]
            wav_file = folder / "audio_16khz.wav"
            start_seconds = float(options.get("start_seconds", 0))
            end_seconds = options.get("end_seconds")
            range_text = (f"{format_clock(start_seconds)} to " +
                          (format_clock(end_seconds) if end_seconds is not None else "video end"))
            status_update(pid, "processing", f"Extracting audio ({range_text})…")
            command = [ffmpeg_binary(), "-nostdin", "-y", "-v", "error", "-i", str(input_video)]
            if start_seconds > 0:
                command += ["-ss", f"{start_seconds:.3f}"]
            if end_seconds is not None:
                command += ["-t", f"{end_seconds - start_seconds:.3f}"]
            command += ["-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav_file)]
            run_command(command)
            status_update(pid, "processing", "Transcribing speech with faster-whisper…")
            from faster_whisper import WhisperModel
            desired_device = options.get("device", "auto")
            model_size = options.get("model", "small")
            if model_size not in {"tiny", "base", "small", "medium", "large-v3"}:
                raise ValueError("Unsupported model size")
            if desired_device not in {"auto", "cuda", "cpu"}:
                raise ValueError("Invalid compute device")
            if desired_device == "auto":
                try:
                    import ctranslate2
                    desired_device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
                except Exception:
                    desired_device = "cpu"
            compute_type = "int8_float16" if desired_device == "cuda" else "int8"
            try:
                model = WhisperModel(model_size, device=desired_device, compute_type=compute_type)
            except Exception as gpu_error:
                if desired_device != "cuda" or options.get("device") == "cuda":
                    raise
                status_update(pid, "processing", f"GPU unavailable ({gpu_error}). Switching to CPU transcription…")
                desired_device = "cpu"
                model = WhisperModel(model_size, device="cpu", compute_type="int8")
            transcribe_kwargs = {"beam_size": 5, "word_timestamps": True, "vad_filter": True}
            lang = options.get("language", "auto")
            if lang and lang != "auto":
                transcribe_kwargs["language"] = lang
            asr_generator, info = model.transcribe(str(wav_file), **transcribe_kwargs)
            raw = []
            for segment in asr_generator:
                raw.append({"start": segment.start, "end": segment.end, "text": segment.text,
                            "words": [{"start": w.start, "end": w.end, "word": w.word}
                                      for w in (segment.words or [])]})
            del model
            gc.collect()
            if desired_device == "cuda":
                try:
                    import torch
                    torch.cuda.empty_cache()
                except ImportError:
                    pass
            turns = []
            use_diarization = bool(options.get("diarize", True))
            if use_diarization:
                status_update(pid, "processing", "Detecting speakers locally with diarize (no API token)…")
                turns = detect_local_speakers(wav_file,
                                              options.get("min_speakers"),
                                              options.get("max_speakers"))
                gc.collect()
            turns.sort(key=lambda row: row["start"])
            segments, words = make_segments(raw, turns)
            # Both models see a trimmed audio clip; restore original video times.
            for records in (segments, words, turns):
                add_time_offset(records, start_seconds)
            all_speakers = sorted({t["speaker_id"] for t in turns})
            # Speaker IDs are assigned anew when a different clip is diarized.
            # Do not accidentally carry old names over to unrelated voices.
            prior_range = data.get("transcription_range", {"start": 0, "end": None})
            same_range = (prior_range.get("start") == start_seconds and
                          prior_range.get("end") == end_seconds)
            existing = data.get("speakers", {}) if same_range else {}
            data.update(segments=segments, words=words, turns=turns,
                        transcription_range={"start": start_seconds, "end": end_seconds},
                        speakers={speaker: existing.get(speaker, f"Speaker {idx + 1}")
                                  for idx, speaker in enumerate(all_speakers)},
                        processing={"model": model_size,
                                    "language": info.language,
                                    "diarization": use_diarization,
                                    "diarization_backend": "diarize" if use_diarization else None,
                                    "device": desired_device})
            write_project(pid, data)
            try:
                wav_file.unlink(missing_ok=True)
            except OSError:
                pass
            status_update(pid, "ready", f"Complete: {len(segments)} transcript turns, {len(all_speakers)} detected speakers.")
    except Exception as exc:
        traceback.print_exc()
        status_update(pid, "error", str(exc))


def video_job(pid, style):
    try:
        data = read_project(pid)
        folder = project_dir(pid)
        subtitle, _, _ = export_transcript(data, "srt", "video", "segments")
        (folder / "captions.srt").write_text(subtitle, encoding="utf-8")
        source = folder / data["video_file"]
        output = folder / f"subtitled_{style}.mp4"
        status_update(pid, "processing", "Rendering video with subtitles…")
        if style == "burn":
            args = [ffmpeg_binary(), "-nostdin", "-y", "-i", str(source),
                    "-map", "0:v:0", "-map", "0:a?", "-vf", "subtitles=captions.srt",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                    "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(output)]
        elif style == "selectable":
            args = [ffmpeg_binary(), "-nostdin", "-y", "-i", str(source),
                    "-i", "captions.srt", "-map", "0:v:0", "-map", "0:a?", "-map", "1:0",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                    "-c:a", "aac", "-b:a", "160k", "-c:s", "mov_text",
                    "-movflags", "+faststart", str(output)]
        else:
            raise ValueError("Invalid subtitle style")
        run_command(args, cwd=folder)
        status_update(pid, "ready", "Subtitled MP4 is ready to download.",
                      download=f"/api/project/{pid}/video-export/{style}")
    except Exception as exc:
        traceback.print_exc()
        status_update(pid, "error", str(exc))


@app.get("/")
def index():
    return send_from_directory(ROOT / "static", "index.html")


@app.post("/api/upload")
def upload():
    video = request.files.get("video")
    if video is None or not video.filename:
        return jsonify(error="Choose a video file."), 400
    extension = Path(video.filename).suffix.lower()
    if extension not in ALLOWED:
        return jsonify(error="Unsupported file type. Use MP4, MOV, MKV, WebM, M4V, or AVI."), 400
    pid = uuid4().hex
    folder = WORKSPACE / pid
    folder.mkdir(parents=True, exist_ok=False)
    original_name = secure_filename(video.filename) or "recording" + extension
    filename = "source" + extension
    path = folder / filename
    video.save(path)
    metadata = {"project_id": pid, "original_filename": original_name,
                "video_file": filename, "created_at": datetime.now(timezone.utc).isoformat(),
                "duration_seconds": ffprobe_duration(path), "video_start_utc": "",
                "recording_metadata": extract_recording_metadata(path),
                "speakers": {}, "turns": [], "segments": [], "words": [],
                "transcription_range": {"start": 0, "end": None}}
    write_project(pid, metadata)
    status_update(pid, "idle", "Video uploaded. Choose settings and start transcription.")
    return jsonify(metadata)


@app.get("/api/project/<pid>")
def get_project(pid):
    try:
        return jsonify(read_project(pid))
    except (ValueError, FileNotFoundError):
        return jsonify(error="Project not found"), 404


@app.get("/api/project/<pid>/recording-metadata")
def recording_metadata(pid):
    """Also supports projects created before metadata extraction was added."""
    try:
        data = read_project(pid)
        media_file = project_dir(pid) / data["video_file"]
        if not media_file.is_file():
            return jsonify(error="Original video not found."), 404
        cached = data.get("recording_metadata")
        if isinstance(cached, dict) and not cached.get("error"):
            return jsonify(cached)
        return jsonify(extract_recording_metadata(media_file))
    except (ValueError, FileNotFoundError):
        return jsonify(error="Project not found."), 404


@app.post("/api/project/<pid>/save")
def save_project(pid):
    try:
        data = read_project(pid)
    except (ValueError, FileNotFoundError):
        return jsonify(error="Project not found"), 404
    content = request.get_json(silent=True) or {}
    if "video_start_utc" in content:
        origin = str(content["video_start_utc"]).strip()
        try:
            parse_video_origin(origin)
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
        data["video_start_utc"] = origin
    if "speakers" in content:
        if not isinstance(content["speakers"], dict) or len(content["speakers"]) > 500:
            return jsonify(error="Invalid speaker mapping"), 400
        data["speakers"] = {str(k)[:100]: str(v)[:120] for k, v in content["speakers"].items()}
    if "segments" in content:
        current = data.get("segments", [])
        update = content["segments"]
        if not isinstance(update, list) or len(update) != len(current):
            return jsonify(error="Invalid transcript rows"), 400
        for old, new in zip(current, update):
            if old.get("id") != new.get("id"):
                return jsonify(error="Transcript ordering changed"), 400
            old["text"] = str(new.get("text", ""))[:20000]
            sid = new.get("speaker_id")
            if sid is not None and sid not in data["speakers"]:
                return jsonify(error=f"Unknown speaker ID: {sid}"), 400
            old["speaker_id"] = sid
    write_project(pid, data)
    return jsonify(ok=True)


@app.post("/api/project/<pid>/merge-segments")
def merge_segments(pid):
    """Persist a manual merge; keep speaker identity and original video timestamps."""
    try:
        data = read_project(pid)
    except (ValueError, FileNotFoundError):
        return jsonify(error="Project not found"), 404
    with STATUS_LOCK:
        if STATUS.get(pid, {}).get("state") == "processing":
            return jsonify(error="Cannot merge while transcription or video rendering is running."), 409
    content = request.get_json(silent=True) or {}
    try:
        updated, merged = merge_segment_rows(data.get("segments", []), content.get("indices"))
    except (ValueError, TypeError, OverflowError) as exc:
        return jsonify(error=str(exc)), 400
    data["segments"] = updated
    write_project(pid, data)
    return jsonify(ok=True, segments=updated, merged=merged)


@app.post("/api/project/<pid>/split-segment")
def split_segment(pid):
    """Preview an audio-aligned split or persist the user's confirmed boundary."""
    try:
        data = read_project(pid)
    except (ValueError, FileNotFoundError):
        return jsonify(error="Project not found"), 404
    with STATUS_LOCK:
        if STATUS.get(pid, {}).get("state") == "processing":
            return jsonify(error="Cannot split while transcription or video rendering is running."), 409
    content = request.get_json(silent=True) or {}
    rows = data.get("segments", [])
    index = content.get("index")
    if type(index) is not int or not 0 <= index < len(rows) or rows[index].get("id") != content.get("segment_id"):
        return jsonify(error="Dialogue changed. Reload the transcript and try again."), 409
    row = rows[index]
    text, cursor = content.get("text"), content.get("cursor")
    try:
        if content.get("preview") is True:
            return jsonify(suggest_split_time(row, data.get("words", []), text, cursor))
        if row.get("text") != text:
            return jsonify(error="Dialogue text changed. Save edits and reopen the split control."), 409
        updated, parts = split_segment_row(rows, index, cursor, content.get("split_time"))
    except (ValueError, TypeError, OverflowError) as exc:
        return jsonify(error=str(exc)), 400
    data["segments"] = updated
    write_project(pid, data)
    return jsonify(ok=True, segments=updated, parts=parts)


@app.get("/api/project/<pid>/video")
def media(pid):
    try:
        data = read_project(pid)
        return send_file(project_dir(pid) / data["video_file"], conditional=True)
    except (ValueError, FileNotFoundError):
        return jsonify(error="Project not found"), 404


@app.get("/api/project/<pid>/status")
def get_status(pid):
    try:
        project_dir(pid)
    except (ValueError, FileNotFoundError):
        return jsonify(error="Project not found"), 404
    with STATUS_LOCK:
        return jsonify(STATUS.get(pid, {"state": "idle", "message": "Ready"}))


@app.post("/api/project/<pid>/transcribe")
def transcribe(pid):
    try:
        project_dir(pid)
    except (ValueError, FileNotFoundError):
        return jsonify(error="Project not found"), 404
    options = request.get_json(silent=True) or {}
    lo, hi = options.get("min_speakers"), options.get("max_speakers")
    try:
        if lo not in (None, "") and not 1 <= int(lo) <= 50:
            raise ValueError("Minimum speakers must be between 1 and 50")
        if hi not in (None, "") and not 1 <= int(hi) <= 50:
            raise ValueError("Maximum speakers must be between 1 and 50")
        if lo not in (None, "") and hi not in (None, "") and int(lo) > int(hi):
            raise ValueError("Minimum speakers cannot exceed maximum speakers")
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    try:
        existing_project = read_project(pid)
        start_seconds, end_seconds = normalize_media_range(
            options.get("start_time"), options.get("end_time"), existing_project.get("duration_seconds"))
        options["start_seconds"] = start_seconds
        options["end_seconds"] = end_seconds
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    with STATUS_LOCK:
        state = STATUS.get(pid, {}).get("state")
        if state == "processing":
            return jsonify(error="This project already has a running job."), 409
    status_update(pid, "processing", "Starting transcription…")
    worker = threading.Thread(target=transcription_job, args=(pid, options), daemon=True)
    worker.start()
    return jsonify(ok=True)


@app.get("/api/project/<pid>/export")
def export(pid):
    try:
        data = read_project(pid)
        fmt = request.args.get("format", "csv").lower()
        mode = request.args.get("timestamp", "video")
        gran = request.args.get("granularity", "segments")
        body, mime, filename = export_transcript(
            data, fmt, mode, gran, request.args.get("start_time"), request.args.get("end_time"))
        return Response(body, mimetype=mime,
                        headers={"Content-Disposition": f'attachment; filename="{filename}"'})
    except (ValueError, FileNotFoundError) as exc:
        return jsonify(error=str(exc)), 400


@app.post("/api/project/<pid>/render-video")
def render_video(pid):
    try:
        project_dir(pid)
    except (ValueError, FileNotFoundError):
        return jsonify(error="Project not found"), 404
    style = (request.get_json(silent=True) or {}).get("style", "selectable")
    if style not in {"burn", "selectable"}:
        return jsonify(error="Invalid subtitle style"), 400
    with STATUS_LOCK:
        if STATUS.get(pid, {}).get("state") == "processing":
            return jsonify(error="A job is already running."), 409
    status_update(pid, "processing", "Preparing subtitle export…")
    threading.Thread(target=video_job, args=(pid, style), daemon=True).start()
    return jsonify(ok=True)


@app.get("/api/project/<pid>/video-export/<style>")
def video_export(pid, style):
    if style not in {"burn", "selectable"}:
        return jsonify(error="Unsupported export style"), 400
    try:
        return send_file(project_dir(pid) / f"subtitled_{style}.mp4", as_attachment=True,
                         download_name=f"video_with_{style}_subtitles.mp4")
    except (ValueError, FileNotFoundError):
        return jsonify(error="Rendered video not found"), 404


@app.errorhandler(413)
def too_large(_):
    return jsonify(error="Video is larger than the 12 GB upload limit."), 413


if __name__ == "__main__":
    print("\nVideo Speaker Studio — open http://127.0.0.1:5050\n")
    app.run(host="127.0.0.1", port=5050, threaded=True, debug=False)
