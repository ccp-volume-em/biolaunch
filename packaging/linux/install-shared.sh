#!/bin/sh
# Install or update one copy of biolaunch for a group of people on a shared Linux
# computer or cluster. The guides explain each step:
#   docs/shared-workstation.md   a workstation, run by a system administrator
#   docs/hpc-group.md            a group's space on a cluster, no administrator rights
#
#   sh install-shared.sh --prefix DIR --group GROUP --version X.Y.Z [options]
#
#   --site DIR       where the group's settings live (default: PREFIX/site)
#   --personal DIR   parent of each person's own large folders, with $USER in it, e.g.
#                    '/scratch/$USER' in single quotes (default: their home folder)
#   --no-gui         command line only, without the desktop app
#
# Run it again with a newer --version to update, or an older one to go back. Settings
# that already exist are never changed.
set -eu

die() { echo "✗ $*" >&2; exit 1; }

prefix="" group="" version="" site="" personal="" extras="[gui]"
while [ $# -gt 0 ]; do
    case "$1" in
        --no-gui) extras=""; shift; continue ;;
        --prefix | --group | --version | --site | --personal) ;;
        *) die "Unknown option: $1" ;;
    esac
    [ $# -ge 2 ] || die "$1 needs a value"
    case "$1" in
        --prefix) prefix=$2 ;;
        --group) group=$2 ;;
        --version) version=${2#v} ;;
        --site) site=$2 ;;
        --personal) personal=$2 ;;
    esac
    shift 2
done
[ -n "$prefix" ] && [ -n "$group" ] && [ -n "$version" ] ||
    die "--prefix, --group and --version are all needed (see the top of this file)"
case "$prefix" in /*) ;; *) die "--prefix must be a full path, starting with /" ;; esac
site=${site:-$prefix/site}
case "$site" in /*) ;; *) die "--site must be a full path, starting with /" ;; esac
case "$personal" in
    "" | *'$USER'*) ;;
    *) die "--personal must contain \$USER, or everyone would share one folder. Use single quotes." ;;
esac
# sudo leaves /usr/local/bin out of the search path on Red Hat systems.
PATH="$PATH:/usr/local/bin:$HOME/.local/bin"
command -v uv >/dev/null 2>&1 ||
    die "uv isn't installed (it installs Python programs): https://docs.astral.sh/uv/getting-started/installation/"

# The group can read and run everything; only whoever runs this script can change it.
umask 027
if [ ! -d "$prefix/app" ] && [ -n "$(ls -A "$prefix" 2>/dev/null)" ]; then
    die "$prefix already has other files in it, and this would change who can open them. Use a new folder, e.g. $prefix/biolaunch"
fi
mkdir -p "$prefix"
chgrp "$group" "$prefix" || die "You aren't in the group '$group', or it doesn't exist"
chmod 2750 "$prefix" # 2: new files inside belong to the group too
mkdir -p "$prefix/app" "$prefix/bin" "$prefix/sif" "$prefix/addons"

app="$prefix/app/$version"
if [ -e "$app/.complete" ]; then
    echo "» biolaunch $version is already installed: switching to it"
else
    echo "» Installing biolaunch $version"
    source="${BIOLAUNCH_SOURCE:-https://github.com/ccp-volume-em/biolaunch/releases/download/v$version/biolaunch-$version-py3-none-any.whl}"
    # uv's own Python goes beside the app: by default it lands in the installer's home
    # folder, which nobody else can read.
    UV_TOOL_DIR="$app/tools" UV_TOOL_BIN_DIR="$app/bin" \
        UV_PYTHON_INSTALL_DIR="$app/python" UV_PYTHON_PREFERENCE=only-managed \
        UV_LINK_MODE=copy \
        uv tool install --force --python 3.12 "biolaunch${extras} @ $source"
    touch "$app/.complete"
fi
# Files moved or unpacked from elsewhere can keep another group or tighter permissions.
chgrp -R "$group" "$app"
chmod -R g+rX,g-w,o-rwx "$app"

# People start these, so an update never changes what they type.
for cmd in biolaunch biolaunch-gui; do
    cat > "$prefix/bin/.$cmd.new" <<WRAPPER
#!/bin/sh
export BIOLAUNCH_SITE_DIR="$site"
exec "$prefix/app/current/bin/$cmd" "\$@"
WRAPPER
    chmod 0750 "$prefix/bin/.$cmd.new"
    mv -f "$prefix/bin/.$cmd.new" "$prefix/bin/$cmd"
done
ln -sfn "$version" "$prefix/app/current"

mkdir -p "$site"
if [ ! -e "$site/site.yaml" ]; then
    {
        cat <<SITE
# Settings for everyone who uses this copy of biolaunch. People can change them for
# themselves in their own config.yaml, except those under 'locked'.
runtime: apptainer
sif_store: $prefix/sif          # one copy of each tool, filled by: biolaunch fetch
display_sif: $prefix/sif/biolaunch-display.sif
addons_dir: $prefix/addons      # JupyterLab add-ons, if you prepare them
blocked_paths: [$prefix]        # tools can't be given this folder
locked: [sif_store, display_sif, addons_dir, blocked_paths, allow_public]
SITE
        if [ -n "$personal" ]; then
            cat <<SITE

# Each person's own large folders. \$USER becomes their user name.
apptainer_cachedir: $personal/biolaunch/apptainer-cache
user_sif_store: $personal/biolaunch/sif
user_addons_dir: $personal/biolaunch/addons
homes_dir: $personal/biolaunch/homes
SITE
        fi
    } > "$site/site.yaml"
    echo "» Wrote starter settings: $site/site.yaml"
fi
if [ ! -e "$site/catalog.yaml" ]; then
    cat > "$site/catalog.yaml" <<'CATALOG'
# The tools this group is offered. Remove the # to offer only these built-in ones:
# builtin_tools: [napari-clemreg-empanada, fiji-mobie]

# The group's own tools (the format is in the administrator guide):
tools: {}
CATALOG
    echo "» Wrote a starter tool list: $site/catalog.yaml"
fi
if [ "$site" = "$prefix/site" ]; then
    chmod g+rX,o-rwx "$site" "$site/site.yaml" "$site/catalog.yaml"
else # e.g. /etc/biolaunch, which isn't owned by the group and holds no secrets
    chmod a+rX "$site" "$site/site.yaml" "$site/catalog.yaml"
fi

echo
"$prefix/bin/biolaunch" --version
echo "Done. Next, download the tools for everyone:  $prefix/bin/biolaunch fetch"
