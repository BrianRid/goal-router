#!/usr/bin/env bash
# Désinstalle Goal Router. Rien n'est supprimé définitivement :
# les fichiers sont déplacés dans ~/.claude/goal-router-removed-<date>/.
set -euo pipefail

CL="$HOME/.claude"
TS="$(date +%Y%m%d-%H%M%S)"
BK="$CL/goal-router-removed-$TS"

say() { printf '%s\n' "$*"; }
command -v python3 >/dev/null || { echo "❌ python3 est introuvable." >&2; exit 1; }

mkdir -p "$BK"
move() {
  if [ -e "$CL/$1" ]; then
    mkdir -p "$BK/$(dirname "$1")"
    mv "$CL/$1" "$BK/$1"
    say "  - $1"
  fi
}

say "Fichiers déplacés dans $BK :"
move agents/goal-router.md
move GOAL-ROUTER.md
move skills/model-monitor
move goal-router            # contient aussi ta config, ton journal et l'adresse de ton tableau de bord

# CLAUDE.md : retirer la ligne d'import
if [ -f "$CL/CLAUDE.md" ] && grep -qxF '@GOAL-ROUTER.md' "$CL/CLAUDE.md"; then
  cp "$CL/CLAUDE.md" "$BK/CLAUDE.md"
  grep -vxF '@GOAL-ROUTER.md' "$BK/CLAUDE.md" > "$CL/CLAUDE.md" || true
  say "CLAUDE.md : ligne @GOAL-ROUTER.md retirée."
fi

# settings.json : retirer le hook
python3 - "$CL/settings.json" "$BK" <<'PY'
import json, os, shutil, sys
path, bk = sys.argv[1], sys.argv[2]
if not os.path.exists(path):
    sys.exit(0)
try:
    data = json.load(open(path))
except json.JSONDecodeError as e:
    sys.exit(f"⚠️  {path} n'est pas un JSON valide ({e}) : retire le hook goal-router à la main.")
pre = data.get("hooks", {}).get("PreToolUse", [])
kept = []
for e in pre:
    hs = [h for h in e.get("hooks", []) if "goal-router/guard.py" not in (h.get("command") or "")]
    if hs: kept.append({**e, "hooks": hs})
if kept == pre:
    sys.exit(0)
shutil.copy(path, os.path.join(bk, "settings.json"))
if kept: data["hooks"]["PreToolUse"] = kept
else:
    data["hooks"].pop("PreToolUse")
    if not data["hooks"]: data.pop("hooks")
tmp = path + ".tmp"
json.dump(data, open(tmp, "w"), indent=2, ensure_ascii=False)
os.replace(tmp, path)
print("settings.json : hook goal-router retiré (les autres réglages sont intacts).")
PY

say ""
say "✅ Goal Router est désinstallé. Redémarre Claude Code."
say "Pour tout effacer définitivement : supprime le dossier $BK"
say "Le tableau de bord claude.ai, s'il existe, reste en place : supprime-le depuis claude.ai si tu n'en veux plus."
