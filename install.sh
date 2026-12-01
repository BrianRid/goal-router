#!/usr/bin/env bash
# Installe Goal Router dans ~/.claude sans rien écraser silencieusement.
# Relançable sans risque : ce qui est déjà en place est laissé tel quel.
set -euo pipefail

KIT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CL="$HOME/.claude"
TS="$(date +%Y%m%d-%H%M%S)"
TODAY="$(date +%Y-%m-%d)"

say()  { printf '%s\n' "$*"; }
warn() { printf '⚠️  %s\n' "$*"; }
fail() { printf '❌ %s\n' "$*" >&2; exit 1; }

# --- Prérequis ---------------------------------------------------------------
case "$(uname -s)" in
  Darwin|Linux) ;;
  *) fail "Système non pris en charge ($(uname -s)). Ce kit fonctionne sur macOS et Linux (sous Windows : utiliser WSL)." ;;
esac
command -v python3 >/dev/null || fail "python3 est introuvable. Installe Python 3 puis relance."
if command -v claude >/dev/null; then
  say "Claude Code détecté : $(claude --version 2>/dev/null | head -1)"
else
  warn "La commande 'claude' est introuvable. L'installation continue, mais il faut Claude Code pour l'utiliser."
fi

# settings.json doit être un JSON valide avant de toucher à quoi que ce soit.
if [ -f "$CL/settings.json" ]; then
  python3 -c 'import json,sys; json.load(open(sys.argv[1]))' "$CL/settings.json" 2>/dev/null \
    || fail "$CL/settings.json n'est pas un JSON valide. Corrige-le puis relance : rien n'a été installé."
fi

mkdir -p "$CL/agents" "$CL/goal-router/dashboard" "$CL/skills/model-monitor"

# --- Copie des fichiers --------------------------------------------------------
# Fichier identique : ignoré. Fichier différent : sauvegardé en .bak-<date>, puis remplacé.
install_file() {
  local src="$KIT/$1" dst="$CL/$2"
  if [ -f "$dst" ]; then
    if cmp -s "$src" "$dst"; then say "  = $2 (déjà à jour)"; return; fi
    cp "$dst" "$dst.bak-$TS"
    say "  ↻ $2 (ancienne version gardée dans $2.bak-$TS)"
  else
    say "  + $2"
  fi
  cp "$src" "$dst"
}

say "Copie des fichiers dans $CL :"
install_file agents/goal-router.md              agents/goal-router.md
install_file GOAL-ROUTER.md                     GOAL-ROUTER.md
install_file goal-router/guard.py               goal-router/guard.py
install_file goal-router/aggregate.py           goal-router/aggregate.py
install_file goal-router/dashboard/index.html   goal-router/dashboard/index.html
install_file skills/model-monitor/SKILL.md      skills/model-monitor/SKILL.md
chmod +x "$CL/goal-router/guard.py"

# config.json : on ne touche jamais à une config existante (elle contient tes réglages).
if [ -f "$CL/goal-router/config.json" ]; then
  cp "$KIT/goal-router/config.json" "$CL/goal-router/config.json.new"
  say "  = goal-router/config.json (ta config est conservée ; la version du kit est dans config.json.new pour comparer)"
else
  sed "s/AAAA-MM-JJ/$TODAY/" "$KIT/goal-router/config.json" > "$CL/goal-router/config.json"
  say "  + goal-router/config.json (date d'installation : $TODAY)"
fi

# --- CLAUDE.md : importer la consigne ------------------------------------------
LINE='@GOAL-ROUTER.md'
if [ -f "$CL/CLAUDE.md" ] && grep -qxF "$LINE" "$CL/CLAUDE.md"; then
  say "CLAUDE.md : la ligne $LINE est déjà présente."
else
  if [ -s "$CL/CLAUDE.md" ]; then
    cp "$CL/CLAUDE.md" "$CL/CLAUDE.md.bak-$TS"
    [ "$(tail -c1 "$CL/CLAUDE.md")" != "" ] && printf '\n' >> "$CL/CLAUDE.md"
    printf '\n%s\n' "$LINE" >> "$CL/CLAUDE.md"
  else
    printf '%s\n' "$LINE" > "$CL/CLAUDE.md"
  fi
  say "CLAUDE.md : ligne $LINE ajoutée."
fi

# --- settings.json : ajouter le hook -------------------------------------------
python3 - "$CL/settings.json" "$TS" <<'PY'
import json, os, shutil, sys
path, ts = sys.argv[1], sys.argv[2]
cmd = "python3 ~/.claude/goal-router/guard.py"
data = {}
if os.path.exists(path):
    try:
        data = json.load(open(path))
    except json.JSONDecodeError as e:
        sys.exit(f"❌ {path} n'est pas un JSON valide ({e}). Corrige-le puis relance : rien n'a été modifié dans ce fichier.")
hooks = data.setdefault("hooks", {}).setdefault("PreToolUse", [])
if any("goal-router/guard.py" in (h.get("command") or "") for e in hooks for h in e.get("hooks", [])):
    print("settings.json : le hook goal-router est déjà présent.")
    sys.exit(0)
if os.path.exists(path):
    shutil.copy(path, f"{path}.bak-{ts}")
hooks.append({"matcher": "Agent|Task", "hooks": [{"type": "command", "command": cmd, "timeout": 5}]})
tmp = path + ".tmp"
json.dump(data, open(tmp, "w"), indent=2, ensure_ascii=False)
os.replace(tmp, path)
print("settings.json : hook goal-router ajouté (les autres réglages sont intacts).")
PY

# --- Vérification ---------------------------------------------------------------
OUT="$(printf '%s' '{"tool_name":"Agent","tool_input":{"subagent_type":"goal-router","description":"test d installation"},"cwd":"/tmp"}' \
  | GOAL_ROUTER_DRY_RUN=1 python3 "$CL/goal-router/guard.py" 2>&1 || true)"
[ -z "$OUT" ] && say "Test du hook : OK." || warn "Le hook a répondu de façon inattendue : $OUT"

cat <<EOF

✅ Goal Router est installé.

Prochaines étapes :
  1. Redémarre Claude Code (ou ouvre une nouvelle session).
  2. Fais une demande en plusieurs étapes : Claude doit d'abord afficher le plan du routeur (un tableau).
  3. Vérifie le journal : $CL/goal-router/agent-log.jsonl se remplit à chaque sous-agent lancé.

Réglages : $CL/goal-router/config.json (voir le README).
Désinstaller : $KIT/uninstall.sh
EOF
