#!/bin/bash
# GRUNDREGEL: Die Erkennung der weggewischten Live-Aktivität (sie kommt nicht wieder) ist immer in der Testversion und nie in der Version für HACS.
# Aufruf: bash tests/check_release.sh <Stand> ohne|mit
#   offiziell:    origin/main ohne   (oder ein Tag)
#   Testversion:  origin/main mit    (oder ein Tag)
set -u
name=${1:?Stand fehlt} want=${2:?ohne oder mit}
[[ $want == ohne || $want == mit ]] || { echo "ohne oder mit"; exit 2; }
ref=$(git rev-parse --verify --quiet "$name^{commit}") || { echo "Stand nicht gefunden: $name"; exit 2; }
code=custom_components/vzug_panel
git cat-file -e "$ref:$code/notifier.py" || exit 2  # sonst wäre "nichts gefunden" kein Beweis
version=$(git show "$ref:$code/manifest.json" | sed -n 's/.*"version": "\(.*\)".*/\1/p')
bad=0
if [ "$want" = ohne ]; then
  git ls-tree -r --name-only "$ref" | grep "live_tokens" && bad=1
  git grep -nE "live_tokens|live_activity_tokens|webhook_id|_swiped|vz-devmark|vz-devname|Panel Dev" "$ref" -- "$code" hacs.json && bad=1
  [[ $version == *dev* ]] && bad=1
else
  has() { git show "$ref:$code/$1" 2>/dev/null | grep -qF -- "$2" || { echo "fehlt in $1: $2"; bad=1; }; }
  has live_tokens.py '["live_activity_tokens"]'                      # liest, ob sie noch da ist
  has notifier.py 'from .live_tokens import live_tokens'
  has notifier.py 'gone.update(self._swiped(tag, targets))'          # vor jedem Senden geprüft
  has notifier.py 'for target in targets if target not in gone]'     # wer wegwischt, bekommt nichts mehr
  [[ $version == *dev* ]] || { echo "Version ohne dev"; bad=1; }
fi
[ $bad = 0 ] && echo "OK: $name ($version, $(git rev-parse --short "$ref")) ist $want Erkennung des Wegwischens" || echo "NICHT FREIGEBEN: $name ($version) sollte $want Erkennung sein"
exit $bad
