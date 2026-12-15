# Changelog

This project uses [Semantic Versioning](https://semver.org/). Minor releases during initial 0.x development may change interfaces.

## [0.4.0] — 2026-12-15

### Added
- Unified AMD64 and ARM64 CPU image with native build and test jobs, a candidate manifest and explicit promotion to `cpu-latest`.
- Windows, macOS and Linux launch, stop and update scripts with native architecture selection.
- Updated installation instructions and illustrated guides.

### Compatibility
- Standard Windows installation remains unchanged. Existing Compose and direct-run Docker volume names are preserved; back up projects before updating.
- CPU only in Docker. Native ARM64 has automated Linux tests; physical Mac and full speaker diarization validation remain pending.

## [0.3.0] — 2026-12-14

### Added
- Optional prebuilt CPU Docker image and launch/stop/update scripts, with persistent workspace and model cache.
- Docker CI build, application tests, HTTP smoke test, and GHCR publishing workflow.
- Docker-only recovery from interrupted or corrupted WeSpeaker model downloads, with bounded retries.

### Changed
- Video time and Unix milliseconds are initially selected for transcript exports. Unix time requires a verified recording start; uncheck it if unknown. Subtitles remain video-relative.
- Restored application version metadata from `VERSION`.
- Updated website, README and illustrated user guide for both installation methods.

### Compatibility
- Native Windows installation remains supported, with its existing scripts, dependencies and workspace.
- Docker uses port 5051, independently of native port 5050. CPU/amd64 only; GPU and native ARM images are not validated.

## [0.2.0] — 2026-12-02 (planned release)

### Added
- Contextual word-click dialogue splitting with a single floating menu.
- Split boundaries suggested from original speech recognition word timestamps.
- Manual split-time entry, nearby playback, and video playhead timing controls when reviewing alignment.
- Embedded recording timestamp extraction using FFprobe, including existing saved projects.
- A collapsed metadata panel with selectable timestamp candidates and their sources.
- User-approved metadata autofill and synchronized, editable ISO 8601 / Unix millisecond fields.
- Regression tests for splitting, timestamp alignment, exports, and recording metadata.

### Changed
- Reviewed phrase exports and subtitles reflect saved split boundaries; original word alignment remains separate.
- Frontend version indicator and versioned static asset URLs assist with troubleshooting stale server/browser versions.
- Recording origin can be supplied without manually formatting a timestamp when a usable embedded candidate exists.

### Compatibility and limitations
- No new Python dependencies are required for these features. Existing projects can be reused without retranscription.
- Detected metadata is a candidate, not proof of capture time. User approval is required.
- Word alignment is estimated; manual verification is needed when a precise boundary matters.
- Development checks: 43 Python tests passed, one Flask integration test skipped; browser interaction tests used mocked API responses. Full live inference across target environments is not validated.

## [0.1.0] — 2026-11-19

First public source distribution of the local application.

### Features
- Synchronized browser playback and editable speaker-attributed speech transcripts.
- Local speech recognition through faster-whisper and diarization without an API token.
- Speaker renaming, individual row corrections, adjacent same-speaker merges.
- Selected transcription/export intervals and relative or absolute timestamps.
- Text and structured transcript downloads, subtitle files, and captioned MP4 output.
- Windows setup, CI, release packaging, patch tools, and a project showcase.

### Limitations at release
- Packaged checks did not cover a full live multi-speaker inference run on user hardware.
- Source distribution requires separate Python, FFmpeg, and initial model setup.
- Merges had no undo control; backing up saved projects was recommended.
