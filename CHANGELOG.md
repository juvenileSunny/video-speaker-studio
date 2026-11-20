# Changelog

All notable changes are documented here. Version numbers follow [Semantic Versioning](https://semver.org/). During the `0.x` stage, interfaces may change between minor releases.

## [0.1.0] — 2026-11-19

Initial public-ready source package, based on the working local Video Speaker Studio prototype.

### Features
- Local browser video player with synchronized, editable multi-speaker transcript.
- `faster-whisper` speech recognition plus token-free `diarize` speaker detection.
- Manual speaker naming and per-line speaker corrections.
- Transcription time ranges, export time ranges, and dual (video/Unix) timestamp choices.
- Multi-line, same-speaker dialogue merging.
- TXT/CSV/TSV/JSON/JSONL/SRT/VTT transcript export and optional subtitle MP4.
- Windows install scripts, release packaging, versioned patch updater, CI tests, and static project page.

### Known limitations
- Only model-free Python tests have been run for the packaged application. No full end-to-end multi-speaker test on a user's hardware was performed during packaging.
- Source-only releases; Python, FFmpeg, and initial model downloads must be set up separately.
- No undo for merges; preserve `workspace/` backups.
