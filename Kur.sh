#!/bin/sh
# Install into a project-local Python environment.
set -eu
cd "$(dirname "$(readlink -f "$0")")"
unset PYTHONHOME PYTHONPATH
/usr/bin/python3 -c 'import gi, cairo; gi.require_version("Gtk", "3.0"); gi.require_foreign("cairo"); from gi.repository import Gtk'
mkdir -p model
if ! sha256sum --check --status SHA256SUMS 2>/dev/null; then
    tmp=$(mktemp model/hand_landmarker.XXXXXX)
    trap 'rm -f "$tmp"' EXIT
    curl --fail --show-error --location --proto '=https' --retry 3 \
        -o "$tmp" https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task
    printf '%s  %s\n' "$(cut -d ' ' -f 1 SHA256SUMS)" "$tmp" | sha256sum --check -
    mv "$tmp" model/hand_landmarker.task
fi
sha256sum --check SHA256SUMS
/usr/bin/python3 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
site=$(.venv/bin/python -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
printf '%s\n' /usr/lib/python3/dist-packages > "$site/debian-gtk.pth"
MPLCONFIGDIR="$PWD/.venv/.mplconfig" .venv/bin/python -B -c 'import gi, cv2, mediapipe, cairo; print("Kurulum tamamlandı. sh Baslat.sh ile çalıştırabilirsin.")'
