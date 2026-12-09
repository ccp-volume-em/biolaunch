#!/bin/sh
# Install biolaunch for the current user on Linux (workstation or HPC login node).
# No administrator rights needed. Uses uv (https://docs.astral.sh/uv/), which
# also provides a recent Python if the system one is too old.
#
#   curl -LsSf https://raw.githubusercontent.com/ccp-volume-em/biolaunch/main/packaging/linux/install.sh | sh
#   sh install.sh --no-gui        # command line only (HPC)
set -eu
extras="[gui]"
[ "${1:-}" = "--no-gui" ] && extras=""
source="${BIOLAUNCH_SOURCE:-git+https://github.com/ccp-volume-em/biolaunch}"

if ! command -v uv >/dev/null 2>&1; then
    echo "Installing uv (a Python installer) into ~/.local/bin …"
    curl -LsSf https://astral.sh/uv/install.sh | sh
    PATH="$HOME/.local/bin:$PATH"
fi
uv tool install --force --python 3.12 "biolaunch${extras} @ ${source}"

if [ -n "$extras" ]; then
    apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
    mkdir -p "$apps"
    cat > "$apps/biolaunch.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=biolaunch
Comment=Open curated bioimage-analysis containers (napari, Fiji, ilastik…)
Exec=$HOME/.local/bin/biolaunch-gui
Terminal=false
Categories=Science;Biology;Graphics;
EOF
fi
echo
echo "Done. Open 'biolaunch' from your applications menu, or run:  biolaunch doctor"
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *)
    echo "Note: add ~/.local/bin to your PATH (log out and in again usually does it)." ;;
esac
