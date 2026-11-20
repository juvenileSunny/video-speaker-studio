# Portfolio project description

## Short card

**Video Speaker Studio** — A local-first video transcription and review application that pairs a synchronized video player with multi-speaker diarization, editable speaker labels, dialogue merging, and exports with video-relative or Unix timestamps. Built with Python, Flask, faster-whisper, and a browser interface.

**Suggested tags:** Python · Flask · Speech Recognition · Speaker Diarization · JavaScript · FFmpeg · Local AI

**Buttons:** `View GitHub` → repository home; `Download` → GitHub Releases; `Project page` → GitHub Pages showcase.

## Longer summary

Built a local video analysis interface that synchronizes playback and speech transcription while detecting speaker turns. The editor lets users name detected speakers, correct dialogue, merge fragmented speech into full sentences, transcribe and export chosen video ranges, and download transcripts in structured data and subtitle formats. Supports dual timestamp references (video clock and absolute Unix milliseconds), with explicit recording-time metadata for reproducible analysis. The pipeline uses open-source local inference without requiring a hosted speech API.

**Important claim boundary:** Don't claim validated speaker accuracy, speed benchmarks, GPU throughput, or a production SaaS deployment unless you measure and document them. GitHub Pages is a static showcase and download gateway; the transcription application is run locally.
