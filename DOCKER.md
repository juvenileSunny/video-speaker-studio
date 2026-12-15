# Video Speaker Studio — optional Docker CPU edition

This is an optional CPU-only way to run the same application. The existing Windows setup, source code, requirements, releases and workspace remain unchanged. Docker runs local inference, not a hosted service. The v0.4.0 CPU image includes Linux AMD64 and ARM64; Docker selects the native architecture. Native ARM64 has automated Linux validation; full speaker diarization and physical Mac validation remain pending. Docker GPU acceleration is not provided.

<!-- vss-public-quickstart -->
### Optional Docker CPU edition

1. Install and start [Docker Desktop](https://www.docker.com/products/docker-desktop/) in Linux container mode.
2. [Download the Docker launcher ZIP](https://juvenilesunny.github.io/video-speaker-studio/docker-launcher.zip) and extract all files into one folder.
<!-- vss-crossplatform-launcher -->
3. **Windows:** double-click `run_docker_public.bat`. **macOS:** double-click `start_mac.command`, or run `bash vss.sh start` from the extracted folder. **Linux:** run `bash vss.sh start` from that folder (Docker Engine with Compose v2 also works).
4. Open http://127.0.0.1:5051 and choose CPU and Tiny for the first test. On Windows use `stop_docker.bat` / `update_docker.bat`; on Mac use `stop_mac.command` / `update_mac.command`; on Linux use `bash vss.sh stop` / `bash vss.sh update`. After setup you can also start and stop from Docker Desktop.

No host Python or FFmpeg installation is required. The first launch pulls the published CPU image; the first transcription downloads AI models. The v0.4.0 CPU image includes Linux AMD64 and ARM64; Docker selects the native architecture. Native ARM64 has automated Linux validation; full speaker diarization and physical Mac validation remain pending. Docker GPU acceleration is not provided. The original Windows setup remains available at port 5050. Docker has separate persistent workspace and model-cache volumes: do not remove them or use `docker compose down -v`.

See [Docker documentation](DOCKER.md) and the [illustrated user guide](https://juvenilesunny.github.io/video-speaker-studio/user-guide.html).

## 1. Maintainer: build and try locally

1. Back up your repository and existing `workspace`. Extract the Docker integration files into the repository root (next to `app.py`). Do not replace any existing native files. If you already added the previous experimental Docker starter, replace its Docker-specific files only. Merge any custom Docker settings rather than losing them.
2. Install/start Docker Desktop (Windows/macOS) or Docker Engine with Compose (Linux). On Windows choose Linux containers. Check:

   ```powershell
   docker version
   docker compose version
   ```

3. Double-click `run_docker.bat` or, from the repository root, run:

   ```powershell
   docker compose up -d --build --wait --wait-timeout 120
   docker compose ps
   ```

4. Open http://127.0.0.1:5051/. Choose **CPU** or **Auto** for the first test. The browser UI is unchanged. The native version still runs on http://127.0.0.1:5050/. They may run simultaneously because their data and ports are separate. The image includes Python, FFmpeg and the existing requirements; no host Python setup is needed for Docker. The first model use needs internet access, disk space, and time to download weights.
5. Check actual inference with a short, non-private clip. Select Tiny or Base for the first CPU trial; confirm the transcript, speaker detection, splitting, metadata, CSV/subtitles, and subtitled MP4. Then stop/restart and verify data survives. Also launch the native app using your usual `run_windows.bat` and check existing projects are still present.

   ```powershell
   docker compose logs -f vss
   docker compose down
   docker compose up -d --wait
   ```

   Ctrl+C exits the log viewer, not the container. Use `stop_docker.bat` or `docker compose down` to stop the service. Avoid stopping during transcription.

## 2. Data and model storage

- Native projects stay in your repository's `workspace/` and native model cache stays where it was.
- Docker projects use the named volume `vss-docker_workspace`; Docker models use `vss-docker_models`. They are not automatically shared with Windows. Docker's browser origin is different because the port is different, so the last-project selection is also independent.
- Neither volume is deleted by `docker compose down`. Do **not** use `down -v`, Docker Desktop factory reset, or manually remove volumes if you need these files. Do not run local-build and public-image variants concurrently: they intentionally use the same Docker project/volumes.
- Optional: to use a copy of native projects in Docker, stop both apps, make a backup first and copy only the desired project directories into the Docker volume. The safe default is to keep the workspaces separate. No automatic migration is performed.
- Existing GitHub Pages and Windows installer are not modified by the Docker package. The Docker build context is allowlisted: app source, dependency list and `static/` assets only (plus the Docker-specific constraint file). Do not store private files under `static/`.

## 3. Automated build and publishing

Run **Docker multi-architecture CPU release** in GitHub Actions with mode `candidate`. Both architectures are built and tested on native runners, then combined under a unique candidate tag. Test that image on real hardware. Run the workflow again with mode `promote` and the candidate tag from the summary, on the same main commit. This saves a rollback tag and publishes `cpu-latest` and `cpu-0.4.0` from the tested manifest without rebuilding.

Do not use an older AMD64-only publishing workflow to overwrite the unified tag.

## 4. End users (only after the public image is available)

Install and start Docker Desktop. Download `compose.public.yaml`, `run_docker_public.bat`, and `stop_docker.bat` into one folder. Double-click `run_docker_public.bat`, or use:

```powershell
docker compose -f compose.public.yaml up -d --wait
```

Open http://127.0.0.1:5051/. To update the prebuilt image:

```powershell
docker compose -f compose.public.yaml pull
docker compose -f compose.public.yaml up -d --wait
```

The same Docker volumes are retained. Back them up before updates. Stop via `stop_docker.bat`. The native installation remains available to users who do not want Docker.

## 5. Troubleshooting and limitations

- Port 5051 must be free. The standard Windows version uses 5050. If 5051 is occupied, stop the conflicting process or change the host-side port in both Compose files and both launchers.
- If build fails, copy the terminal output. If the app fails to start, use `docker compose logs vss` (or add `-f compose.public.yaml` before `logs` for the public variant).
- CPU edition only: do not choose NVIDIA GPU. The image uses the existing model dependencies plus Docker-only constraints for compatible CPU PyTorch/TorchAudio and diarize 0.1.2. The full transitive dependency set is not yet locked; after testing, record resolved versions before a production release.
- The container runs as an unprivileged user, with a loopback-only published port. The app is still single-user and has no multi-user authentication. Do not expose it to the Internet.
- Local CPU transcription with the Medium model was tested. Verify anonymous image pull and launcher operation before announcing a release.
