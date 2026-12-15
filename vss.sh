#!/bin/bash
set -eu
cd -- "$(dirname -- "$0")"
IMAGE=ghcr.io/juvenilesunny/video-speaker-studio:cpu-latest
URL=http://127.0.0.1:5051/
export PATH="/usr/local/bin:/opt/homebrew/bin:$HOME/.docker/bin:$PATH"
fail() { echo "Error: $*" >&2; exit 1; }
command -v docker >/dev/null || fail 'Install Docker Desktop (Mac) or Docker Engine with Compose (Linux).'
docker info >/dev/null 2>&1 || fail 'Start Docker Desktop or the Docker Engine first.'
[ -f compose.public.yaml ] || fail 'Extract the entire ZIP before launching.'
docker compose version >/dev/null || fail 'Docker Compose v2 is required.'
compose() { docker compose -f compose.public.yaml "$@"; }
open_browser() { if [ "$(uname -s)" = Darwin ]; then open "$URL" || true; elif command -v xdg-open >/dev/null; then xdg-open "$URL" >/dev/null 2>&1 || true; fi; echo "Open $URL"; }
wait_direct() {
  local status i
  for ((i=0;i<120;i++)); do
    status=$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' vss 2>/dev/null) || return 1
    case "$status" in healthy|running) return 0;; exited|dead|unhealthy) docker logs --tail 40 vss >&2 || true; return 1;; esac
    sleep 2
  done
  docker logs --tail 40 vss >&2 || true; return 1
}
legacy=false
if docker container inspect vss >/dev/null 2>&1; then
  current=$(docker inspect -f '{{.Config.Image}}' vss)
  [ "$current" = "$IMAGE" ] || fail 'A different container named vss exists. Nothing changed.'
  legacy=true
fi
case "${1:-start}" in
  start)
    if $legacy; then docker start vss; wait_direct || fail 'Existing vss did not become ready.'; else compose up -d --wait --wait-timeout 240; fi
    open_browser;;
  stop)
    if $legacy; then docker stop vss; else compose stop; fi
    echo 'Stopped. Data and model volumes were kept.';;
  update)
    if $legacy; then
      # Do not recreate arbitrary containers or migrate data silently.
      work=$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/app/workspace"}}{{.Name}}{{end}}{{end}}' vss)
      models=$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/model-cache"}}{{.Name}}{{end}}{{end}}' vss)
      [ "$work" = vss-workspace ] && [ "$models" = vss-model-cache ] || fail 'Existing vss has custom storage. Update manually after backup.'
      docker container inspect vss-before-update >/dev/null 2>&1 && fail 'vss-before-update exists. Review it before retrying.'
      case "$(uname -m)" in arm64|aarch64) arch=arm64;; x86_64|amd64) arch=amd64;; *) fail "Unsupported architecture";; esac
      docker pull --platform "linux/$arch" "$IMAGE"
      docker stop vss
      docker rename vss vss-before-update
      if docker run -d --name vss --platform "linux/$arch" --init -p 127.0.0.1:5051:5050 -v vss-workspace:/app/workspace -v vss-model-cache:/model-cache "$IMAGE" && wait_direct; then
        docker rm vss-before-update
      else
        docker rm -f vss >/dev/null 2>&1 || true
        docker rename vss-before-update vss
        docker start vss
        fail 'Update failed; previous container restored. Volumes retained.'
      fi
    else
      compose pull
      compose up -d --wait --wait-timeout 240
    fi
    open_browser;;
  logs) if $legacy; then docker logs -f vss; else compose logs -f vss; fi;;
  *) fail 'Use start, stop, update or logs.';;
esac
