# Portfolio project description

## Short card

**Video Speaker Studio** — A local, open-source video transcription and review tool for speaker-attributed conversation analysis. It combines synchronized video playback, editable speech and speaker labels, word-click dialogue splitting, merging, recording metadata inspection, and timestamped data exports.

**Suggested tags:** Python · Flask · Faster-Whisper · Speaker Diarization · JavaScript · FFmpeg · Local AI

**Links:** [Repository](https://github.com/juvenileSunny/video-speaker-studio) · [Downloads](https://github.com/juvenileSunny/video-speaker-studio/releases/latest) · [Project showcase](https://juvenilesunny.github.io/video-speaker-studio/)

## Longer summary

Built a human-in-the-loop transcription interface to help communication researchers inspect and correct AI-generated speech data against source video. The system combines local automatic speech recognition with voice diarization, supports speaker renaming and reassignment, and lets reviewers merge fragmented speech or split dialogue at a selected word using original model timing with manual playback-based adjustment. A collapsible recording metadata panel allows researchers to inspect candidate creation dates and populate editable ISO 8601 and Unix timestamps. Reviewed transcripts can be exported as data, subtitle files, or captioned video, allowing integration with independently synchronized behavioral telemetry.

The interface runs locally rather than relying on a paid remote speech service. It does not claim validated recognition accuracy or measured throughput, and metadata candidates must be independently verified for absolute-time analysis. GitHub Pages is a static information site, not the running inference application.
