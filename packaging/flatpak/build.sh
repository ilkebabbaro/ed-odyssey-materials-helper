#!/bin/bash
# Build the "Materials HUD" Flatpak on this machine and publish it to a local,
# signed Flatpak repository that Bazaar and `flatpak install` can use.
#
# The official EDOMH release is downloaded here and checked against the
# SHA-256 that GitHub publishes for it; it goes into the Flatpak unmodified.
# Its EULA does not allow redistribution: the repository this script makes
# must stay on this computer. Never upload it or the files it contains.
#
# usage: packaging/flatpak/build.sh [--install] [--journal DIR]...
#   --install      add the local remote (user installation), then install or update the app
#   --journal DIR  journal folder the app may read (repeatable). Default: every
#                  Elite Dangerous journal folder found in Heroic, Lutris or Steam prefixes.
set -euo pipefail

APP_ID=io.github.ilkebabbaro.MaterialsHud
EDOMH_VERSION=3.15.13
EDOMH_ZIP=edomh-$EDOMH_VERSION.portable.linux.zip
EDOMH_URL=https://github.com/jixxed/ed-odyssey-materials-helper/releases/download/$EDOMH_VERSION/$EDOMH_ZIP
EDOMH_SHA256=ed84b32346552ee0e3150d6174c95e88eadc760fffef421291237445e675de30
PKG_VERSION=$EDOMH_VERSION-1
RUNTIME=org.freedesktop.Platform
RUNTIME_VERSION=26.08
BRANCH=stable
REMOTE=materials-hud-local

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
DATA=${XDG_DATA_HOME:-$HOME/.local/share}/materials-hud
CACHE=${XDG_CACHE_HOME:-$HOME/.cache}/materials-hud-build
REPO=$DATA/repo
KEYRING=$DATA/gnupg
BUILD=$CACHE/build
THEMES=(cockpit odyssey galmap silent)

install=no
journals=()
while [ $# -gt 0 ]; do
    case "$1" in
        --install) install=yes ;;
        --journal) [ -d "${2:-}" ] || { echo "not a folder: ${2:-}" >&2; exit 2; }
                   journals+=("$(cd "$2" && pwd)"); shift ;;
        -h|--help) sed -n '2,13p' "$0"; exit 0 ;;
        *) echo "unknown option: $1" >&2; exit 2 ;;
    esac
    shift
done

for cmd in flatpak curl sha256sum unzip gpg gpgconf magick gzip base64; do
    command -v "$cmd" >/dev/null || { echo "missing command: $cmd" >&2; exit 1; }
done
flatpak info "$RUNTIME//$RUNTIME_VERSION" >/dev/null 2>&1 || {
    echo "missing runtime, install it with: flatpak install flathub $RUNTIME//$RUNTIME_VERSION" >&2; exit 1; }
for t in "${THEMES[@]}"; do
    [ -s "$ROOT/themes/dist/$t.css" ] || { echo "themes/dist/$t.css is missing: run themes/build_themes.py" >&2; exit 1; }
done

echo "==> Official EDOMH $EDOMH_VERSION release"
mkdir -p "$CACHE/downloads"
zip=$CACHE/downloads/$EDOMH_ZIP
if ! echo "$EDOMH_SHA256  $zip" | sha256sum -c --status 2>/dev/null; then
    curl -fL --progress-bar --proto '=https' -o "$zip.part" "$EDOMH_URL"
    if ! echo "$EDOMH_SHA256  $zip.part" | sha256sum -c --status; then
        rm -f "$zip.part"; echo "checksum mismatch for $EDOMH_ZIP: stopping" >&2; exit 1
    fi
    mv "$zip.part" "$zip"
fi

echo "==> Journal folders"
if [ ${#journals[@]} -eq 0 ]; then
    for base in "$HOME/Games" \
                "$HOME/.local/share/Steam/steamapps/compatdata/359320" \
                "$HOME/.var/app/com.valvesoftware.Steam/.local/share/Steam/steamapps/compatdata/359320"; do
        [ -d "$base" ] || continue
        while IFS= read -r -d '' drive_c; do
            for d in "$drive_c"/users/*/"Saved Games/Frontier Developments/Elite Dangerous"; do
                [ -d "$d" ] && journals+=("$d")
            done
        done < <(find "$base" -maxdepth 5 -type d -name drive_c -print0 2>/dev/null)
    done
fi
# Wine prefixes link users/<you> to steamuser: resolve links (keeping paths
# under $HOME), drop duplicates, put the folder with the newest journal first.
home_real=$(realpath "$HOME")
declare -A seen=()
ranked=()
for d in ${journals[@]+"${journals[@]}"}; do
    r=$(realpath "$d")
    case "$r" in "$home_real"/*) r="$HOME/${r#"$home_real"/}" ;; esac
    [ -z "${seen[$r]:-}" ] || continue
    seen[$r]=1
    newest=$(find "$r" -maxdepth 1 -name 'Journal.*.log' -printf '%T@\n' 2>/dev/null | sort -n | tail -n 1)
    ranked+=("${newest:-0} $r")
done
journals=()
if [ ${#ranked[@]} -gt 0 ]; then
    while IFS= read -r line; do journals+=("${line#* }"); done < <(printf '%s\n' "${ranked[@]}" | sort -rn)
fi
if [ ${#journals[@]} -eq 0 ]; then
    echo "    none found: rerun with --journal DIR, or later run"
    echo "    flatpak override --user --filesystem=DIR:ro $APP_ID"
else
    printf '    %s\n' "${journals[@]}"
fi

echo "==> Assembling $APP_ID"
rm -rf "$BUILD"
flatpak build-init "$BUILD" "$APP_ID" "$RUNTIME" "$RUNTIME" "$RUNTIME_VERSION" >/dev/null
F=$BUILD/files
S=$F/share/materials-hud
mkdir -p "$F/edomh" "$S/themes" "$S/fonts" "$F/share/metainfo" \
         "$F/share/app-info/xmls" "$F/share/app-info/icons/flatpak"
unzip -q "$zip" -d "$F/edomh"
[ -x "$F/edomh/bin/Elite Dangerous Odyssey Materials Helper" ] || { echo "unexpected layout in $EDOMH_ZIP" >&2; exit 1; }
install -Dm755 "$HERE/materials-hud.sh" "$F/bin/materials-hud"
printf '%s\n' "$EDOMH_VERSION" > "$S/edomh-version"
printf '%s\n' "${journals[@]}" > "$S/journal-dirs"
for t in "${THEMES[@]}"; do install -m644 "$ROOT/themes/dist/$t.css" "$S/themes/"; done
install -m644 "$ROOT/themes/dist/themes.json" "$S/themes/"
cp -r "$ROOT/themes/fonts/." "$S/fonts/"

install -Dm644 "$HERE/$APP_ID.desktop" "$F/share/applications/$APP_ID.desktop"
install -Dm644 "$HERE/$APP_ID.svg" "$F/share/icons/hicolor/scalable/apps/$APP_ID.svg"
for s in 64 128 256; do
    mkdir -p "$F/share/icons/hicolor/${s}x$s/apps"
    magick -background none -density 384 "$HERE/$APP_ID.svg" -resize "${s}x$s" \
        "$F/share/icons/hicolor/${s}x$s/apps/$APP_ID.png"
done
sed -e "s/@VERSION@/$PKG_VERSION/" -e "s/@DATE@/$(date +%F)/" -e "s/@EDOMH_VERSION@/$EDOMH_VERSION/g" \
    "$HERE/$APP_ID.metainfo.xml" > "$F/share/metainfo/$APP_ID.metainfo.xml"

# AppStream catalog and cached icons: flatpak build-update-repo turns these
# into the repository's appstream branch, which is what Bazaar reads.
for s in 64 128; do
    install -Dm644 "$F/share/icons/hicolor/${s}x$s/apps/$APP_ID.png" \
        "$F/share/app-info/icons/flatpak/${s}x$s/$APP_ID.png"
done
icons="  <icon type=\"cached\" width=\"64\" height=\"64\">$APP_ID.png</icon>\n  <icon type=\"cached\" width=\"128\" height=\"128\">$APP_ID.png</icon>"
{
    echo '<?xml version="1.0" encoding="UTF-8"?>'
    echo "<components version=\"0.16\" origin=\"$APP_ID\">"
    sed -e '1d' -e "s#^</component>#$icons\n</component>#" "$F/share/metainfo/$APP_ID.metainfo.xml"
    echo '</components>'
} | gzip -9n > "$F/share/app-info/xmls/$APP_ID.xml.gz"

finish=(--command=materials-hud
        --share=network --share=ipc --socket=x11 --socket=pulseaudio --device=dri
        --env=GDK_BACKEND=x11
        --persist=.config/odyssey-materials-helper
        --persist=.ed-odyssey-materials-helper
        --persist=.java
        --filesystem=xdg-download)
for d in "${journals[@]}"; do
    case "$d" in "$HOME"/*) d="~/${d#"$HOME"/}" ;; esac
    finish+=("--filesystem=$d:ro")
done
flatpak build-finish "${finish[@]}" "$BUILD" >/dev/null

echo "==> Signing key and local repository ($REPO)"
if [ ! -s "$DATA/repo-key.gpg" ]; then
    mkdir -p "$DATA"; install -d -m700 "$KEYRING"
    gpg --batch --quiet --homedir "$KEYRING" --passphrase '' \
        --quick-gen-key "Materials HUD local repository" rsa3072 sign never
    gpg --homedir "$KEYRING" --export > "$DATA/repo-key.gpg"
fi
key=$(gpg --homedir "$KEYRING" --no-auto-check-trustdb --list-secret-keys --with-colons | awk -F: '/^fpr/ {print $10; exit}')
flatpak build-export --gpg-sign="$key" --gpg-homedir="$KEYRING" \
    --subject="EDOMH $EDOMH_VERSION with HUD themes ($PKG_VERSION)" "$REPO" "$BUILD" "$BRANCH"
flatpak build-update-repo --gpg-sign="$key" --gpg-homedir="$KEYRING" \
    --title="Materials HUD (local)" --prune --prune-depth=2 "$REPO"
gpgconf --homedir "$KEYRING" --kill gpg-agent 2>/dev/null || true
rm -rf "$BUILD"

key64=$(base64 -w0 "$DATA/repo-key.gpg")
cat > "$DATA/materials-hud.flatpakrepo" <<EOF
[Flatpak Repo]
Title=Materials HUD (local)
Url=file://$REPO
GPGKey=$key64
EOF
cat > "$DATA/materials-hud.flatpakref" <<EOF
[Flatpak Ref]
Name=$APP_ID
Branch=$BRANCH
Title=Materials HUD
Url=file://$REPO
SuggestRemoteName=$REMOTE
GPGKey=$key64
IsRuntime=false
RuntimeRepo=https://dl.flathub.org/repo/flathub.flatpakrepo
EOF

if [ "$install" = yes ]; then
    echo "==> Installing for this user"
    if flatpak remotes --user --columns=name | grep -qx "$REMOTE"; then
        flatpak remote-modify --user --gpg-import="$DATA/repo-key.gpg" --url="file://$REPO" "$REMOTE"
    else
        flatpak remote-add --user --gpg-import="$DATA/repo-key.gpg" \
            --title="Materials HUD (local)" "$REMOTE" "file://$REPO"
    fi
    flatpak update --user --noninteractive --appstream "$REMOTE" >/dev/null
    if flatpak info --user "$APP_ID" >/dev/null 2>&1; then
        flatpak update --user -y --noninteractive "$APP_ID"
    else
        flatpak install --user -y --noninteractive "$REMOTE" "$APP_ID"
    fi
fi

echo "==> Done: $APP_ID $PKG_VERSION"
echo "    Bazaar: search for \"Materials HUD\" (remote $REMOTE)"
echo "    or open $DATA/materials-hud.flatpakref"
