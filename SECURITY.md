# Security and privacy

**Intended deployment:** Video Speaker Studio runs as a **single-user local application** bound to `127.0.0.1:5050`. The local server does not implement user accounts, authentication, rate limiting, isolation of multiple remote users, or production hosting protections. Do **not** expose it to a LAN, cloud VM, public reverse proxy, or GitHub Pages as a live backend.

- Video and transcript data are stored locally in `workspace/<project-id>/`; the app does not need to send recordings to a transcription API. Model files and packages may be downloaded from their providers on first use.
- GitHub issues and pull requests are **public**: never attach private recordings, transcripts, user names, credentials, or full `workspace/` directories.
- `.gitignore` excludes local environments, media, model files, and workspace. Before `git push`, run `git status --short` and review staged files with `git diff --cached --name-only`. `.gitignore` does not protect already tracked files.
- Only install updates from a trusted repository release. A release patch replaces Python/HTML/JS/CSS code and should be treated as executable software. `apply_patch.py` checks paths and version, but cannot establish authenticity by itself.
- Keep backups of the `workspace/` folder before updates and large editing sessions.
- For an undisclosed vulnerability, contact the repository owner privately through GitHub's **Report a vulnerability** (enable private vulnerability reporting in repository settings) rather than posting exploit details in a public issue.
- Third-party model weights have separate terms and distribution rights. This repository does not include them.
