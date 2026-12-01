#!/usr/bin/env python3
"""PreToolUse hook on Agent/Task: logs every subagent spawn and enforces model/effort guardrails.
Config: ~/.claude/goal-router/config.json  Log: ~/.claude/goal-router/agent-log.jsonl
Never crashes the session: any internal error -> allow silently."""
import json, os, sys, datetime

HOME = os.path.expanduser("~/.claude/goal-router")
EFFORT_RANK = {"low": 0, "medium": 1, "high": 2, "xhigh": 3, "max": 4}

def agent_defaults(sub, cwd):
    """model/effort déclarés dans le frontmatter de l'agent (~/.claude/agents ou <projet>/.claude/agents)."""
    name = sub.split(":")[-1]
    for d in (os.path.join(cwd or "", ".claude", "agents"), os.path.expanduser("~/.claude/agents")):
        f = os.path.join(d, name + ".md")
        if not os.path.isfile(f):
            continue
        out, lines = {}, open(f, errors="ignore").read().split("\n")
        if lines and lines[0].strip() == "---":
            for l in lines[1:]:
                if l.strip() == "---": break
                k, _, v = l.partition(":")
                if k.strip() in ("model", "effort"): out[k.strip()] = v.strip().strip("'\"").lower()
        if out.get("model") == "inherit": out.pop("model")
        return out
    return {}

def main():
    data = json.load(sys.stdin)
    if data.get("tool_name") not in ("Agent", "Task"):
        return
    try:
        cfg = json.load(open(os.path.join(HOME, "config.json")))
    except Exception:
        cfg = {"max_effort": "high", "ask_before_models": [], "block_models": []}
    ti = data.get("tool_input") or {}
    sub = ti.get("subagent_type") or "general-purpose"
    defaults = {} if sub == "fork" else agent_defaults(sub, data.get("cwd"))
    model = (ti.get("model") or "").lower() or defaults.get("model") or None
    effort = (ti.get("effort") or "").lower() or defaults.get("effort") or None
    model_src = "appel" if ti.get("model") else ("agent" if defaults.get("model") else "hérité")
    max_effort = cfg.get("max_effort", "high")

    decision, reason = "allow", ""
    if sub == "fork":
        pass  # a fork always inherits the parent model
    elif model and model in cfg.get("block_models", []):
        decision, reason = "deny", f"Modèle '{model}' bloqué par goal-router/config.json (block_models). Relance avec un autre modèle."
    elif effort and EFFORT_RANK.get(effort, 0) > EFFORT_RANK.get(max_effort, 2):
        decision, reason = "deny", f"Effort '{effort}' au-dessus du plafond '{max_effort}' (goal-router/config.json). Relance avec effort <= {max_effort}."
    elif model and model in cfg.get("ask_before_models", []):
        decision, reason = "ask", f"Goal-router : sous-agent '{sub}' sur {model.upper()} (effort {effort or 'par défaut'}) — « {ti.get('description','')} ». Valider ?"

    entry = {
        "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "session": data.get("session_id"), "cwd": data.get("cwd"),
        "project": os.path.basename((data.get("cwd") or "").rstrip("/")) or "?",
        "subagent_type": sub, "model": model or "inherit", "model_source": model_src, "effort": effort or "default",
        "description": ti.get("description", ""), "background": bool(ti.get("run_in_background")),
        "decision": decision,
    }
    if not os.environ.get("GOAL_ROUTER_DRY_RUN"):  # test d'installation : ne rien journaliser
        with open(os.path.join(HOME, "agent-log.jsonl"), "a") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    out = {"hookSpecificOutput": {"hookEventName": "PreToolUse"}}
    if decision != "allow":
        out["hookSpecificOutput"]["permissionDecision"] = decision
        out["hookSpecificOutput"]["permissionDecisionReason"] = reason
    elif not model and sub != "fork" and cfg.get("warn_if_no_model", True):
        out["hookSpecificOutput"]["additionalContext"] = (
            "goal-router: ce sous-agent n'a pas de `model` explicite et hérite du modèle de la session "
            "(souvent Opus). Si l'étape a été routée, précise `model` et `effort`.")
    if len(out["hookSpecificOutput"]) == 1:
        return  # rien à dire : laisser le flux normal de permissions
    print(json.dumps(out, ensure_ascii=False))

if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
