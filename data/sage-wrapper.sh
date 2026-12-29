#!/bin/sh
# Keep Sage/Jupyter state inside the flatpak's own data dir so it cannot clash
# with a natively installed Sage (different version, compiled Cython caches).
: "${DOT_SAGE:=${XDG_DATA_HOME:-$HOME/.local/share}/sage}"
: "${JUPYTER_CONFIG_DIR:=${XDG_CONFIG_HOME:-$HOME/.config}/jupyter}"
export DOT_SAGE JUPYTER_CONFIG_DIR
exec /app/sage/sage "$@"
