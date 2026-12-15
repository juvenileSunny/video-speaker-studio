# Video Speaker Studio

**Local video transcription, speaker diarization, and audio-aligned transcript editing.**

Video Speaker Studio converts recorded conversations into searchable, editable transcripts and subtitles. It combines speech recognition and speaker diarization with a synchronized video player so that users can inspect the original recording, correct speaker assignments, and export reviewed data for further analysis.

**Local-first · Open source · No paid speech API · Windows-friendly**

[Download](https://github.com/juvenileSunny/video-speaker-studio/releases/latest) · [Installation](#quick-start) · [User guide](#how-to-use-it) · [Timestamps](#export-formats-and-timestamps) · [Troubleshooting](#troubleshooting)

> Current documentation: v0.4.0. This is an early-stage application. Automated tests cover editing, timestamp conversion, and exports; recognition quality and hardware compatibility vary.

## Why this project exists

Communication researchers often need more than an automatically generated transcript. A spoken sentence may be fragmented into multiple lines, attributed to the wrong speaker, or combined with a different speaker's words. These errors need to be corrected against the source recording before the data can be analyzed. Video Speaker Studio provides that human review step and retains the timeline needed to connect speech with other observations, such as behavioral telemetry from virtual reality experiments.

The same workflow is useful for interviews, meetings, podcasts, classroom recordings, and other spoken media. No predefined speaker roles are required.

## What you can do

- Transcribe videos with faster-whisper (tiny, base, small, medium, or large-v3) using CPU or compatible NVIDIA GPU hardware.
- Detect distinct voices locally with diarize, with optional speaker-count constraints. Rename or manually assign speaker labels.
- Review text next to the video, seek to a dialogue, follow playback, search text, and filter by speaker.
- Correct transcript text and merge consecutive lines attributed to the same speaker.
- **Split a dialogue by clicking a word.** The contextual menu uses the stored word alignment to suggest an audio boundary, with manual timing and playback controls.
- Process or export a selected interval while retaining original video timestamps.
- **Inspect embedded video metadata** and select a candidate recording timestamp to populate editable ISO 8601 and Unix millisecond fields.
- Export reviewed phrases or original word alignment as structured data, subtitles, or subtitled video.

## Quick start

<!-- vss-docker-install -->
### Optional Docker CPU edition

1. Install and start [Docker Desktop](https://www.docker.com/products/docker-desktop/) in Linux container mode.
2. [Download the Docker launcher ZIP](https://juvenilesunny.github.io/video-speaker-studio/docker-launcher.zip) and extract all files into one folder.
<!-- vss-crossplatform-launcher -->
3. **Windows:** double-click `run_docker_public.bat`. **macOS:** double-click `start_mac.command`, or run `bash vss.sh start` from the extracted folder. **Linux:** run `bash vss.sh start` from that folder (Docker Engine with Compose v2 also works).
4. Open http://127.0.0.1:5051 and choose CPU and Tiny for the first test. On Windows use `stop_docker.bat` / `update_docker.bat`; on Mac use `stop_mac.command` / `update_mac.command`; on Linux use `bash vss.sh stop` / `bash vss.sh update`. After setup you can also start and stop from Docker Desktop.

No host Python or FFmpeg installation is required. The first launch pulls the published CPU image; the first transcription downloads AI models. The v0.4.0 CPU image includes Linux AMD64 and ARM64; Docker selects the native architecture. Native ARM64 has automated Linux validation; full speaker diarization and physical Mac validation remain pending. Docker GPU acceleration is not provided. The original Windows setup remains available at port 5050. Docker has separate persistent workspace and model-cache volumes: do not remove them or use `docker compose down -v`.

See [Docker documentation](DOCKER.md) and the [illustrated user guide](https://juvenilesunny.github.io/video-speaker-studio/user-guide.html).


### Requirements

- 64-bit Python 3.11 is recommended; the Windows installer specifically uses this version to avoid incompatible dependency wheels.
- FFmpeg and FFprobe on the system PATH.
- A modern browser (Chrome or Edge recommended).
- Internet access for the initial dependency and model downloads. Inference subsequently runs locally with the downloaded models.

Install FFmpeg on Windows, if needed:

```powershell
winget install --id Gyan.FFmpeg -e
```

Open a new terminal and verify:

```powershell
ffmpeg -version
ffprobe -version
```

### Standard Windows installation

1. Download the full source package from [GitHub Releases](https://github.com/juvenileSunny/video-speaker-studio/releases/latest) and extract it.
2. Run `setup_windows.bat` to create the Python 3.11 environment and install the dependencies.
3. Run `run_windows.bat` to launch the server.
4. Visit http://127.0.0.1:5050 in your browser.

If you already have a compatible environment, activate it and run the following from the project directory:

```powershell
python -m pip install -r requirements.txt
python app.py
```

### Linux or macOS

Install Python 3.11 and FFmpeg first. Dependency compatibility may differ across operating systems.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5050. Speech recognition supports CPU and compatible NVIDIA GPU configurations; the default speaker detector runs on CPU. Choose CPU if GPU initialization fails. The initial model downloads may take time. No hosted transcription API or Hugging Face token is required by the default workflow.

## How to use it

### 1. Upload and transcribe

Upload a recording. MP4 and WebM are recommended for browser playback; MOV, MKV, AVI, and M4V are also accepted, although browser codec support varies. Choose the recognition model, language, and compute device. Enable speaker detection for multi-speaker recordings and optionally specify the expected speaker count range. Set From/To times if only a section is needed. Start transcription and review the result.

### 2. Review the transcript

The application labels detected voices rather than identifying individuals. Rename a speaker in the speaker panel to update its display name throughout the transcript. Change the dropdown on an individual dialogue to correct its assignment. Edit text directly. Click the timestamp or row outside the text editor to seek to the corresponding audio. Caption preview uses the reviewed dialogue.

### 3. Merge or split dialogue

To merge, check two or more adjacent dialogue lines with the same speaker ID and select **Merge selected lines**. The merged line spans the selected lines' original times and combines their text without AI rewriting.

To split, click the word that should start the second line. A single floating menu offers **Split before** that word. The suggested boundary is derived from original word-level alignment, rather than the proportion of text on each side. For example, an illustrative dialogue spanning 2–8 seconds may split at 5.4 seconds if the second phrase starts there. The resulting ranges are 2–5.4 and 5.4–8 seconds.

Expand the timing controls if the suggested boundary needs correction. Listen near the boundary or pause the video at the intended position and choose **Use playhead**. The playhead is the current video playback time. You can also enter a timestamp manually. If the stored alignment is uncertain (for example, after substantial text editing), the app requires a valid manual boundary. The first word cannot be used to create an empty first dialogue. Click outside the menu or press Escape to dismiss it.

Review both new lines and change their speaker assignments if necessary. Splitting and merging do not modify the source video. Back up `workspace/` before extensive editing; do not assume edits have an undo history.

### 4. Inspect recording metadata (optional)

In the export section, expand **Video metadata**, immediately above the optional recording start time fields. FFprobe inspects new uploads; older projects can be inspected when the panel is opened. Choose an embedded timestamp candidate and review its source. Click **Use video metadata** to fill the ISO 8601 and Unix millisecond fields. Both fields can be edited, and valid edits update the corresponding representation.

The application does not automatically accept a timestamp. Embedded dates can refer to capture, encoding, conversion, or finalization, depending on the source device. A file downloaded from a cloud service may retain the original embedded metadata, but its local file creation time is not evidence of capture time. Dates without a usable timezone cannot be applied automatically. If no candidate is available, continue with video-relative timestamps or enter a verified recording start manually.

### 5. Export the reviewed data

Choose a format, timestamp mode, and detail level. Speaker turns/phrases contain edited, split, and merged dialogue; original word-level output retains model alignment and may not reflect later corrections. Choose a range if needed, then download the transcript. For captioned MP4s, choose selectable subtitles or burned-in captions.

## Create subtitles

| Output | Purpose |
| --- | --- |
| SRT | Caption file for compatible editors and players |
| WebVTT | Web video captions |
| MP4 + selectable subtitles | Separate caption track in a video container |
| MP4 + burned-in captions | Text rendered permanently into the video |

Caption times are relative to the original media, regardless of any recording start supplied for Unix exports. Review captions before publication.

## Export formats and timestamps

| Format | Video time | Unix milliseconds | Both |
| --- | :---: | :---: | :---: |
| TXT | Yes | Yes | Yes |
| CSV / TSV | Yes | Yes | Yes |
| JSON / JSONL | Yes | Yes | Yes |
| SRT / VTT | Yes | No | No |
| Subtitled MP4 | Yes | No | No |

Video time is elapsed time from the beginning of the uploaded recording. Both timestamp options are initially selected; uncheck Unix milliseconds if the recording start is unknown. Unix time represents an absolute date and time as milliseconds since the Unix epoch. For absolute exports, a trustworthy recording origin is required:

```text
unix_timestamp_ms = recording_start_unix_ms + round(video_time_seconds * 1000)
```

For example, with a verified recording origin of `2026-11-18T22:00:00Z` (`1795039200000`), a dialogue starting at 25 seconds has a Unix timestamp of `1795039225000`.

If the recording origin is unknown, leave the origin fields blank and select video time. A common event shared with timestamped external telemetry can help establish the origin by subtracting the video's elapsed event time from the external event timestamp. The app does not automatically correct clock drift between devices.

Partial transcription retains the original timeline. Range exports keep a complete phrase if it overlaps a selected boundary rather than inventing a text split.

## Update the app

Stop the server and back up `workspace/` before replacing application files. Keep the saved media, speaker labels, and transcripts separate from the source distribution.

For an existing Git checkout with a clean working tree:

```bash
git pull --ff-only
python -m pip install -r requirements.txt
python app.py
```

For ZIP installations, use the latest full source package or a version-matched patch from [Releases](https://github.com/juvenileSunny/video-speaker-studio/releases/latest). A full package can be installed in a new directory and the existing `workspace/` copied into it. If a patch from v0.1.0 to v0.2.0 is published, the included updater can apply it:

```powershell
python scripts\apply_patch.py "C:\path\to\patch-v0.1.0-to-v0.2.0.zip"
```

The updater checks the installed `VERSION` and backs up affected source files under `.update_backups/`. Installations without version information should use a full package. Check the actual release asset name before running the command.

For v0.2.0, existing working dependencies do not need reinstalling solely for splitting or metadata extraction. Stop **all** previous server processes, restart the application, and hard-refresh the browser (`Ctrl+F5`). No build step is needed. Existing transcripts do not need to be regenerated to use the new features.

## Troubleshooting

| Problem | Suggested action |
| --- | --- |
| ONNX Runtime has no compatible wheel | Check that the app's environment is 64-bit Python 3.11. Run `diagnose_windows.bat`. |
| Missing FFmpeg / FFprobe | Install the tools, reopen your terminal, and verify both version commands. |
| Python import error | Install `requirements.txt` using the interpreter that launches the app. |
| Video cannot play in browser | Try a compatible H.264/AAC MP4 (`ffmpeg -i input.mkv -c:v libx264 -c:a aac output.mp4`). |
| GPU setup error | Try CPU or verify CUDA/cuDNN compatibility. |
| Incorrect speaker labels | Correct the labels manually; automatic diarization is imperfect. |
| Split time seems wrong | Listen near the suggested time; adjust manually using the playback position. |
| Split option or new metadata panel is missing | Close all older servers, launch from the updated project folder, and refresh. The current V5-based frontend displays `V5 · JS loaded`. |
| No embedded recording date | Use a verified external time or video-relative export. |
| Unix export fails | Supply a valid recording origin with timezone or Unix milliseconds and select the Unix checkbox. |

On Windows, the installer and diagnostic script help identify the Python version and dependency problems. If setup fails, verify the environment and retry the installer before changing your other Python installations. Share diagnostic errors, not private media or transcript content, in public issue reports.

## Architecture, privacy and limitations

The Flask backend extracts audio through FFmpeg. Faster-whisper produces speech and word times; diarize produces estimated speaker intervals. The application associates words with the overlapping speaker intervals, creates editable dialogue rows, and stores local project JSON. FFprobe reads duration and embedded recording metadata. The browser interface uses HTML, CSS, and JavaScript to manage review and export.

```text
Video → FFmpeg → Speech recognition + diarization
                       ↓
                Word/speaker alignment
                       ↓
             Synchronized review editor
                       ↓
            Data exports / subtitles / MP4
Video → FFprobe → Optional recording origin
```

Processing occurs on the local host. The `workspace/` directory contains private media and project data and is excluded from Git. Initial model downloads require internet access. The app is intended for single-user local operation, not public deployment; do not expose the Flask server to the internet.

Diarization does not verify identities and cannot reliably resolve overlapping speakers. Noise and poor audio can reduce recognition quality. Word boundaries are model estimates, not verified acoustic measurements. Metadata does not prove the true capture time. Millisecond formatting is not a guarantee of millisecond accuracy. Use independently verified synchronization references for research requiring precise absolute timing.

## Development and releases

```text
video-speaker-studio/
├── app.py
├── transcript_utils.py
├── static/
├── tests/
├── scripts/
├── docs/
├── .github/
├── requirements.txt
├── VERSION
└── README.md
```

Run the model-free tests:

```bash
python -m unittest discover -s tests -v
```

The v0.2.0 development package passed 43 tests with one Flask integration test skipped in the packaging environment. Metadata extraction was tested using a generated MP4, and browser interactions were tested with simulated backend responses. Full live inference and audio synchronization have not been comprehensively benchmarked across hardware or recording devices.

For release maintenance, update `VERSION` and `CHANGELOG.md`, commit the changes, and push a matching version tag. The repository includes GitHub Actions for release packaging and patch generation. The `docs/` directory provides a static project showcase; GitHub Pages does not host the local transcription engine. For a fork, customize attribution and repository URLs using the publication tools as appropriate.

See [CHANGELOG.md](CHANGELOG.md), [CONTRIBUTING.md](CONTRIBUTING.md), and [SECURITY.md](SECURITY.md) for release history, contributions, and security reports.

## License

Project code is licensed under the [MIT License](LICENSE). External libraries and model weights retain their own terms: [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [diarize](https://github.com/FoxNoseTech/diarize), [Flask](https://flask.palletsprojects.com/), and [FFmpeg](https://ffmpeg.org/). Model weights and FFmpeg executables are not included in source releases.
