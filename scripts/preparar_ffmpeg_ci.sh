#!/usr/bin/env bash
# E406: FFmpeg/FFprobe for CI without depending on the apt mirror (it hung
# for 22 min in run 48127877449 and expired in 48091807538). Uses the runner's
# binaries when present; otherwise pinned static binaries, verified by SHA256
# before execution. No sudo, no apt, bounded time.
set -euo pipefail
if command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null; then
  ffmpeg -version | sed -n '1p'; exit 0
fi
test "$(uname -m)" = x86_64
dir="${RUNNER_TEMP:-/tmp}/e406-video-bin"
mkdir -p "$dir"
base=https://github.com/eugeneware/ffmpeg-static/releases/download/b6.1.1
for f in ffmpeg ffprobe; do
  curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' --connect-timeout 15 --max-time 120 --retry 1 --retry-max-time 150 -o "$dir/$f.gz" "$base/$f-linux-x64.gz"
done
cd "$dir"
printf '%s  %s\n' bfe8a8fc511530457b528c48d77b5737527b504a3797a9bc4866aeca69c2dffa ffmpeg.gz 25d9b6ccb05e3d9de9e04e31e2506d8dd7f9f0418981965ac6df12e8d3afd067 ffprobe.gz | sha256sum -c -
gzip -dc ffmpeg.gz > ffmpeg; gzip -dc ffprobe.gz > ffprobe; chmod 0755 ffmpeg ffprobe; rm ffmpeg.gz ffprobe.gz
./ffmpeg -version | sed -n '1p'
if [[ -n "${GITHUB_PATH:-}" ]]; then echo "$dir" >> "$GITHUB_PATH"; fi
