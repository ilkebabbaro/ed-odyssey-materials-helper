#!/bin/sh
# Materials HUD launcher (installed as /app/bin/materials-hud).
#
# Runs the official, unmodified EDOMH release that build.sh copied to
# /app/edomh, with an optional HUD theme and lighter JVM settings:
#   materials-hud [--theme=cockpit|odyssey|galmap|silent|original] [edomh://link]
# The theme choice is remembered. Environment switches:
#   MATERIALS_HUD_LIGHT=0   start the JVM exactly as the official launcher does
#   MATERIALS_HUD_DRY_RUN=1 print what would be started, then exit
set -u

APP_DIR=/app/edomh
SHARE=/app/share/materials-hud
LAUNCHER="$APP_DIR/bin/Elite Dangerous Odyssey Materials Helper"
VERSION=$(cat "$SHARE/edomh-version")

# EDOMH keeps its settings in ~/.config/odyssey-materials-helper (Flatpak
# persists that folder); this launcher keeps its own state under XDG paths.
CFG="$HOME/.config/odyssey-materials-helper"
STATE="${XDG_CONFIG_HOME:-$HOME/.config}/materials-hud"
CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/materials-hud"
mkdir -p "$CFG" "$STATE" "$CACHE"

# 1. Theme. Only a style.css written by this launcher is replaced: a
#    hand-written one (without the marker line) is left alone.
theme=""
case "${1:-}" in
    --theme=*) theme=${1#--theme=}; shift; printf '%s\n' "$theme" > "$STATE/theme" ;;
esac
[ -n "$theme" ] || theme=$(cat "$STATE/theme" 2>/dev/null || true)
[ -n "$theme" ] || theme=cockpit
css="$CFG/style.css"
if [ ! -e "$css" ] || head -c 200 "$css" | grep -q 'managed-by: edomh-hud-themes'; then
    if [ -f "$SHARE/themes/$theme.css" ]; then
        sed "s#@FONTDIR@#file:$SHARE/fonts#g" "$SHARE/themes/$theme.css" > "$css.tmp" && mv -f "$css.tmp" "$css"
    else
        rm -f "$css" # "original" or an unknown name: the stock look
    fi
fi

# 2. First run: point EDOMH at the journal folder found at build time
#    (Heroic or Steam). The app's own setting wins once it exists.
prefs="$CFG/pref.properties"
if ! grep -q '^journal\.folder=' "$prefs" 2>/dev/null; then
    while IFS= read -r dir; do
        if [ -n "$dir" ] && [ -d "$dir" ]; then
            printf 'journal.folder=%s\n' "$dir" >> "$prefs"
            break
        fi
    done < "$SHARE/journal-dirs"
fi

# 3. Lighter JVM: compact object headers and string deduplication shrink the
#    heap; an AOT cache (JDK 25) speeds up later starts. The cache is trained
#    by the first session that lasts at least a minute, then reused.
aot="$CACHE/edomh-$VERSION.aot"
tmp="$aot.$(date +%s%N).tmp" # unique: every Flatpak instance has the same PID
training=no
if [ "${MATERIALS_HUD_LIGHT:-1}" != 0 ]; then
    for old in "$CACHE"/edomh-*.aot; do
        [ "$old" = "$aot" ] || rm -f "$old" # cache of an older EDOMH version
    done
    find "$CACHE" -name 'edomh-*.tmp*' -mmin +1440 -delete 2>/dev/null
    opts="-XX:+UseCompactObjectHeaders -XX:+UseStringDeduplication"
    case "$CACHE" in
        *" "*) ;; # JAVA_TOOL_OPTIONS splits on spaces: no AOT cache then
        *) if [ -s "$aot" ]; then
               opts="$opts -XX:AOTCache=$aot"
           else
               opts="$opts -XX:AOTCacheOutput=$tmp"
               training=yes
           fi ;;
    esac
    JAVA_TOOL_OPTIONS="$opts${JAVA_TOOL_OPTIONS:+ $JAVA_TOOL_OPTIONS}"
    export JAVA_TOOL_OPTIONS
fi

if [ "${MATERIALS_HUD_DRY_RUN:-0}" = 1 ]; then
    printf 'theme=%s\nstyle.css=%s\njournal=%s\nJAVA_TOOL_OPTIONS=%s\nexec=%s %s\n' \
        "$theme" "$( [ -e "$css" ] && head -c 60 "$css" | head -n 1 || echo none)" \
        "$(grep '^journal\.folder=' "$prefs" 2>/dev/null | cut -d= -f2-)" \
        "${JAVA_TOOL_OPTIONS:-}" "$LAUNCHER" "$*"
    exit 0
fi

if [ "$training" = no ]; then
    exec "$LAUNCHER" "$@"
fi
start=$(date +%s)
"$LAUNCHER" "$@"
rc=$?
if [ $(( $(date +%s) - start )) -ge 60 ] && [ -s "$tmp" ]; then
    mv -f "$tmp" "$aot"
else
    rm -f "$tmp" "$tmp.config"
fi
exit "$rc"
