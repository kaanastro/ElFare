#!/bin/sh
# Debian 13, GNOME / X11
set -eu
cd "$(dirname "$(readlink -f "$0")")"
if [ -x .venv/bin/python ]; then
    runtime="$PWD/.venv"
else
    message="ElFare ortamı bulunamadı. Bu klasörde terminal açıp sh Kur.sh komutunu çalıştır."
    printf '%s\n' "$message" >&2
    if command -v zenity >/dev/null 2>&1; then
        zenity --error --title=ElFare --text="$message"
    fi
    exit 1
fi
unset PYTHONHOME PYTHONPATH
# MediaPipe's generated graph identifiers require ASCII case folding for "I".
# Isolate this process from the desktop's Turkish LC_CTYPE. UI text stays Turkish.
export LC_ALL=C.UTF-8
export MPLCONFIGDIR="$runtime/.mplconfig" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONNOUSERSITE=1
exec "$runtime/bin/python" -B "$PWD/app.py" "$@"
