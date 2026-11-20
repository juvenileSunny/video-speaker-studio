# Contributing

Thanks for helping improve Video Speaker Studio. Contributions should be narrowly scoped, reproducible, and respectful of user privacy.

1. Search existing Issues, then open a focused issue describing the change or bug.
2. Fork the repository and create a feature branch from `main`.
3. Use 64-bit Python 3.11. Run `python -m unittest discover -s tests -v` and `python -m compileall -q app.py transcript_utils.py scripts`.
4. Add tests for transcript/timestamp/merge/export behavior when you modify it. Never attach real private recordings: use synthetic data or a recording you own and are authorized to share.
5. Open a pull request explaining the user-visible behavior, tests, and migration or dependency impact.

**Release versioning:** Maintainers update `VERSION` and `CHANGELOG.md`. Use a patch bump for compatible fixes (`0.1.1`), a minor bump for new features (`0.2.0`), and note any incompatible data migration before release.

**Security:** Do not commit credentials, uploads, `workspace/`, `.venv`, downloaded models, or personal transcripts. The app is a localhost-only tool, not a hosted multi-user platform. See [SECURITY.md](SECURITY.md).
