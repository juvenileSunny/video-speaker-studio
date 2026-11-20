# Video Speaker Studio

**Turn videos into searchable, speaker-labeled transcripts and subtitles — on your own computer.**

Upload a video, transcribe its speech, identify different speakers, review the words alongside playback, and export the result in the format you need. The app starts with neutral labels such as **Speaker 1** and **Speaker 2**. Keep those labels, rename them, or correct them line by line.

**Local-first · Open source · No paid speech API required · Windows-friendly**

[Get started](#quick-start) · [Use the app](#how-to-use-it) · [Subtitle options](#create-subtitles) · [Export formats](#export-formats-and-timestamps) · [Updates](#update-the-app) · [Troubleshooting](#troubleshooting)

> **Release status:** `v0.1.0` is an early release. Automated tests cover the app's editing and export logic, but speech accuracy, speaker detection, and hardware compatibility vary. The AI pipeline has not been validated end to end on every supported system.

## What you can do

- **Transcribe videos:** Generate text from spoken audio in a video.
- **Detect multiple speakers:** Automatically assign generic labels (`Speaker 1`, `Speaker 2`, …) when speaker detection is enabled. The estimated number of speakers can be constrained.
- **Choose speaker names:** Leave the automatically assigned labels, rename them to any name or identifier, or change a particular line's speaker assignment.
- **Review as you watch:** Play the video beside the transcript, click a line to jump to its timestamp, and edit mistakes.
- **Combine broken phrases:** Merge adjacent lines from the same speaker into a complete sentence, then edit the wording.
- **Work with selected time ranges:** Transcribe or export just a section of a video while keeping times aligned with the original recording.
- **Create subtitles:** Export `.srt` or `.vtt` caption files, or produce an MP4 with selectable or burned-in subtitles.
- **Export transcript data:** Choose TXT, CSV, TSV, JSON, or JSONL with video-relative time, Unix milliseconds, or both.

Use it for interviews, conversations, meetings, lessons, tutorials, podcasts, recordings, or any other video with spoken audio. **It does not require a particular topic, role, or predefined speaker name.**

## Quick start

### Requirements

- **Python 3.11 (64-bit)** — recommended for the included dependencies. A Python 3.15 virtual environment is not compatible with the current setup.
- **FFmpeg and FFprobe** available on your system `PATH`.
- A web browser (Chrome or Edge recommended).
- An internet connection for initial package and model downloads. After setup, transcription and diarization run locally.

Install FFmpeg on Windows using PowerShell or Command Prompt:

```powershell
winget install --id Gyan.FFmpeg -e
```

Close and reopen the terminal after installation. Confirm both tools are available:

```powershell
ffmpeg -version
ffprobe -version
```

### Windows: easiest installation

1. Download a full project ZIP from [GitHub Releases](../../releases/latest) and extract it.
2. Open the extracted folder and run **`setup_windows.bat`**. It creates a dedicated Python 3.11 `.venv` and installs dependencies.
3. Run **`run_windows.bat`** to start the application.
4. Open **http://127.0.0.1:5050** in your browser.

If you already use a working Python 3.11 virtual environment, you **do not** need to create another one:

```powershell
# Activate your own environment first (replace the path)
C:\path\to\your-venv\Scripts\activate

# Open the app folder
cd C:\path\to\video-speaker-studio
python -m pip install -r requirements.txt
python app.py
```

### Linux or macOS

Python 3.11 and FFmpeg must already be installed; dependency compatibility can vary by operating system.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:5050**. You can run speech recognition on CPU; an NVIDIA GPU may accelerate compatible configurations. If GPU setup fails, choose **CPU** in the app. The default speaker detector runs on CPU.

**First run:** The speech and speaker models may download weights before processing the first video. There is no Hugging Face API-token field in the default setup, and the software does not send videos to a hosted speech-recognition API.

## How to use it

### 1. Upload and transcribe

1. Open the app in your browser and upload a video. MP4 and WebM usually work best for browser playback; other supported video formats may be processed even if your browser cannot play them directly.
2. Select the transcription model, language, and CPU/GPU mode.
3. Enable **Detect multiple speakers** if the video has more than one voice. Set optional minimum or maximum speaker counts only if useful.
4. Optionally choose **From** and **To** video times. Leave both blank to transcribe the entire video.
5. Click **Start transcription + speaker detection**, then review the result when processing finishes.

### 2. Review and name speakers

The app initially shows labels like these:

```text
[00:00:04.200 – 00:00:06.100] Speaker 1: Can everyone hear me?
[00:00:06.400 – 00:00:07.800] Speaker 2: Yes, loud and clear.
[00:00:08.000 – 00:00:09.600] Speaker 1: Great. Let's get started.
```

This is **illustrative example text**, not a bundled transcript. Speaker numbers indicate different voices estimated by the model; they are **not verified identities**.

In the **Speakers** panel, edit a speaker's label once to change it throughout the transcript and subsequent exports. You can enter a real name, initials, a role, a number, or leave `Speaker 1` and `Speaker 2` unchanged. For a wrongly attributed line, change its speaker using the line's speaker dropdown. Edit transcription text directly in the line editor.

Click a transcript line to seek to that moment in the video. Enable the caption preview to follow the edited transcript while watching.

### 3. Merge lines into complete sentences

Select the **Merge** checkboxes beside **two or more consecutive lines from the same speaker**, then click **Merge selected lines**. The combined line uses the earliest selected start time and latest end time, and its text remains editable.

Merging does not automatically rewrite the words or correct punctuation. There is currently **no Undo Merge** feature, so back up the `workspace/` folder before doing extensive editing.

### 4. Download the result

In the **Export** section, choose:

- **Format:** Text, data, or subtitle file.
- **Detail level:** Speaker turns/phrases (includes edited and merged dialogue) or original word-level alignment.
- **Timestamps:** Check **Video time**, **Unix milliseconds**, or **both** for text/data exports.
- **Range:** Optionally export only a selected interval from the existing transcript.

Click **Download transcript**. To create an MP4 video with captions, use the **MP4 + selectable subtitles** or **MP4 + burned-in captions** controls.

## Create subtitles

| Output | When to use it |
| --- | --- |
| **SRT (`.srt`)** | Common subtitle format for video players and video editors. |
| **WebVTT (`.vtt`)** | Captions for HTML5 video and many web platforms. |
| **MP4 with selectable subtitles** | Caption track can be turned on or off in players that support it. |
| **MP4 with burned-in captions** | Caption text is rendered into the picture and cannot be turned off. |

Subtitle cues use **video-relative timestamps**, so they stay synchronized with playback. For subtitles based on your corrections, export **Speaker turns / phrases** rather than original word alignment. Text transcripts and subtitles are generated from your edited speaker labels and transcript lines.

## Export formats and timestamps

| Format | Video time | Unix milliseconds | Both | Typical use |
| --- | :---: | :---: | :---: | --- |
| TXT | ✓ | ✓ | ✓ | Readable transcript |
| CSV / TSV | ✓ | ✓ | ✓ | Spreadsheets and data analysis |
| JSON / JSONL | ✓ | ✓ | ✓ | Applications, scripts, and pipelines |
| SRT / VTT | ✓ | — | — | Subtitles synchronized to video |
| Subtitled MP4 | ✓ | — | — | Video with captions |

**Video time** is measured from the start of the uploaded video, such as `00:01:25.750`. **Unix time** is an absolute timestamp: to calculate it, enter the **real recording start time**, with a timezone, or supply the recording-start Unix milliseconds.

```text
unix_timestamp_ms = recording_start_unix_ms + round(video_time_seconds * 1000)
```

You may select **both timestamp checkboxes** for a CSV, JSON, TSV, TXT, or JSONL export. Unix timestamps cannot be inferred reliably from the date you uploaded the file. If you transcribe from `00:02:00` to `00:05:30`, transcript timestamps still refer to that portion of the **original video**, not a new 0-second timeline. If a phrase overlaps an export boundary, the app retains the complete phrase.

**Note:** Original word-level alignment is preserved separately. It might not reflect later phrase editing or merging; use the phrase-level output for the reviewed transcript.

## Update the app

Close the application and **back up `workspace/`** before updating.

**If you installed from a Git clone:**

```bash
git pull --ff-only
python -m pip install -r requirements.txt
python app.py
```

**If you downloaded a ZIP:** Go to [GitHub Releases](../../releases/latest). You can install the newest full ZIP into a fresh folder and copy your existing `workspace/` there, or apply a patch that **exactly matches** the `VERSION` file of your installed app:

```powershell
python scripts\apply_patch.py "C:\path\to\patch-v0.1.0-to-v0.1.1.zip"
python -m pip install -r requirements.txt
python app.py
```

The patch updater checks your installed version, backs up replaced files under `.update_backups/`, and leaves `workspace/` and virtual environments untouched. There is no patch for the first release, `v0.1.0`; later tagged releases can include patches to upgrade from the preceding version. Older installations without a `VERSION` file should use the full ZIP update method.

## Troubleshooting

| Issue | What to try |
| --- | --- |
| `No matching distribution found for onnxruntime` | Confirm you're running **64-bit Python 3.11**, not Python 3.15, inside the active environment. |
| `FFmpeg is not installed or is not on PATH` | Install FFmpeg and FFprobe; restart your terminal and check `ffmpeg -version` and `ffprobe -version`. |
| `No module named ...` | Activate the environment used for this app, then run `python -m pip install -r requirements.txt`. |
| Uploaded video won't play | Convert it to a browser-friendly MP4 with `ffmpeg -i input.mkv -c:v libx264 -c:a aac output.mp4`. |
| Speaker labels are wrong | Rename labels or correct individual lines; automatic speaker detection is not perfect. |
| GPU fails to initialize | Switch to **CPU**, or check compatible CUDA/cuDNN dependencies for your system. |
| No Unix timestamp in export | Provide the actual recording start time including a timezone, then select the Unix option. |
| The interface looks outdated | Restart the Python app and refresh the browser with `Ctrl+F5`. |

On Windows, you can also run `diagnose_windows.bat`. When reporting problems, share the error message **without uploading private recordings or transcripts**.

## Privacy and limitations

Video processing and local project storage happen on the computer running the Flask app. Uploaded videos, transcripts, and speaker edits are saved in **`workspace/`**, which is excluded from Git. The default models may download weights initially. This is a **single-user local application**, not a hosted service or a secure multi-user web deployment. Do not expose its development server directly to the public internet.

Diarization estimates which voice spoke when, not a person's legal identity. Overlapping voices, noise, music, and poor audio quality can reduce accuracy. The app cannot guarantee perfect timing or captions. Review exported subtitles before publishing them.

## Development and releases

The project is built with **Python, Flask, faster-whisper, diarize, JavaScript, and FFmpeg**.

```text
video-speaker-studio/
├── app.py                  Local backend and video processing
├── transcript_utils.py     Transcript editing, timestamps, and exports
├── static/                 Browser interface
├── tests/                  Automated tests
├── scripts/                Release and patch tools
├── docs/                   GitHub Pages project page
├── .github/workflows/      CI and release automation
├── requirements.txt
├── VERSION
└── README.md
```

To run tests without downloading speech models:

```bash
python -m unittest discover -s tests -v
```

To publish your own copy on GitHub, first customize the attribution and repository links:

```bash
python scripts/configure_publication.py --username YOUR_GITHUB_USERNAME --author "YOUR NAME"
git init
git branch -M main
git add .
git status --short
git commit -m "Initial release v0.1.0"
```

After checking that **no videos, local transcripts, `workspace/`, or `.venv/` were staged**, create an empty GitHub repository and push it. For example, using [GitHub CLI](https://cli.github.com/):

```bash
gh auth login
gh repo create video-speaker-studio --public --source=. --remote=origin --push
git tag v0.1.0
git push origin v0.1.0
```

Tagged releases run GitHub Actions and can generate full and incremental patch ZIPs. Future releases follow the usual pattern: update `VERSION` and `CHANGELOG.md`, commit, then push the next `vX.Y.Z` tag. See [CONTRIBUTING.md](CONTRIBUTING.md), [CHANGELOG.md](CHANGELOG.md), and [SECURITY.md](SECURITY.md).

For a public project page, enable **GitHub Pages → Deploy from main /docs** after publishing the repository. The `docs/` folder contains a general-purpose project showcase that can be linked from any portfolio or website. GitHub Pages displays information and download links; the transcription application itself runs locally.

## License

The project code is provided under the [MIT License](LICENSE). Dependencies and model weights have their own licenses or terms: [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [diarize](https://github.com/FoxNoseTech/diarize), [Flask](https://flask.palletsprojects.com/), and [FFmpeg](https://ffmpeg.org/). Model weights and FFmpeg executables are not bundled with releases. Update the copyright holder in `LICENSE` before publishing.
