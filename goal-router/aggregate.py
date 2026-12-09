#!/usr/bin/env python3
"""Agrège l'usage des modèles depuis ~/.claude/projects (transcripts) + agent-log.jsonl.
Usage: python3 aggregate.py <dossier_sortie>   -> écrit usage.csv, subagents.csv, spawns.csv, summary.json"""
import json, os, sys, glob, csv, collections, datetime

ROOT = os.path.expanduser("~/.claude/projects")
HOME = os.path.expanduser("~/.claude/goal-router")
out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HOME, "out")
os.makedirs(out_dir, exist_ok=True)
cfg = json.load(open(os.path.join(HOME, "config.json")))
PRICES = cfg.get("prices_per_mtok", {})
FALLBACK = cfg.get("family_fallback", {})
BASELINE = cfg.get("baseline_model", "claude-opus-5-5")

def family(m):
    m = (m or "").lower()
    for f in ("haiku", "sonnet", "opus", "fable"):
        if f in m: return f
    return "other"

def price(model):
    """[entrée, sortie, lecture cache] en $/MTok : préfixe le plus long, sinon modèle de repli de la famille, sinon gratuit."""
    m = (model or "").lower()
    keys = [k for k in PRICES if m.startswith(k)]
    if keys: return PRICES[max(keys, key=len)]
    fb = FALLBACK.get(family(m))
    return PRICES.get(fb, [0, 0, 0]) if fb else [0, 0, 0]

def cost(model, u):
    # coût en $ équivalent API : entrée + 1,25 × écriture de cache + lecture de cache + sortie
    pin, pout, pcache = price(model)
    return (pin * (u.get("input_tokens", 0) + 1.25 * u.get("cache_creation_input_tokens", 0))
            + pcache * u.get("cache_read_input_tokens", 0) + pout * u.get("output_tokens", 0)) / 1e6

def agent_model(atype):
    """model déclaré dans ~/.claude/agents/<type>.md, sinon None."""
    f = os.path.expanduser(f"~/.claude/agents/{atype.split(':')[-1]}.md")
    if not os.path.isfile(f): return None
    lines = open(f, errors="ignore").read().split("\n")
    if not lines or lines[0].strip() != "---": return None
    for l in lines[1:]:
        if l.strip() == "---": break
        k, _, v = l.partition(":")
        if k.strip() == "model" and v.strip() not in ("", "inherit"): return v.strip()
    return None

spawn_req = {}            # tool_use_id -> requested input
usage = collections.defaultdict(lambda: [0, 0, 0, 0.0, 0])  # key -> in, out, cacheread, cost, msgs
subagents = []

def scan(path, thread, meta=None):
    seen, project, agg = set(), None, collections.defaultdict(lambda: [0, 0, 0, 0.0, 0, 0.0])
    first_ts = None
    for line in open(path, errors="ignore"):
        try: d = json.loads(line)
        except Exception: continue
        if not project and d.get("cwd"): project = os.path.basename(d["cwd"].rstrip("/"))
        m = d.get("message")
        if not isinstance(m, dict): continue
        if isinstance(m.get("content"), list):
            for c in m["content"]:
                if isinstance(c, dict) and c.get("type") == "tool_use" and c.get("name") in ("Agent", "Task"):
                    spawn_req[c.get("id")] = c.get("input", {})
        if d.get("type") != "assistant" or not m.get("usage") or m.get("model") in (None, "<synthetic>"): continue
        mid = m.get("id") or d.get("uuid")
        if mid in seen: continue
        seen.add(mid)
        ts = (d.get("timestamp") or "")[:10]
        first_ts = first_ts or ts
        u, fam = m["usage"], family(m.get("model"))
        a = agg[(ts, fam, m.get("model"))]
        a[0] += u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
        a[1] += u.get("output_tokens", 0); a[2] += u.get("cache_read_input_tokens", 0)
        a[3] += cost(m.get("model"), u); a[4] += 1; a[5] += cost(BASELINE, u)
    return project, agg, first_ts

proj_of_dir = {}
for proj_dir in sorted(glob.glob(os.path.join(ROOT, "*"))):
    for f in glob.glob(os.path.join(proj_dir, "*.jsonl")):
        project, agg, _ = scan(f, "main")
        project = project or os.path.basename(proj_dir).split("-")[-1]
        proj_of_dir[proj_dir] = project
        for (day, fam, model), a in agg.items():
            k = (day, project, "main", "session principale", fam, model)
            for i in range(5): usage[k][i] += a[i]
    for f in glob.glob(os.path.join(proj_dir, "*", "subagents", "agent-*.jsonl")):
        meta = {}
        try: meta = json.load(open(f[:-6] + ".meta.json"))
        except Exception: pass
        project, agg, first = scan(f, "sub")
        project = project or proj_of_dir.get(proj_dir) or os.path.basename(proj_dir).split("-")[-1]
        atype = meta.get("agentType") or "general-purpose"
        tot = [0, 0, 0, 0.0, 0, 0.0]; models = collections.Counter()
        for (day, fam, model), a in agg.items():
            k = (day, project, "subagent", atype, fam, model)
            for i in range(5): usage[k][i] += a[i]
            for i in range(6): tot[i] += a[i]
            models[fam] += a[4]
        req = spawn_req.get(meta.get("toolUseId"), {})
        fam_used = models.most_common(1)[0][0] if models else "?"
        # économie = coût des mêmes tokens au tarif du modèle de référence (Opus 5.5) - coût réel
        counterfactual = tot[5]
        req_model = req.get("model") or agent_model(atype)
        routed = bool(req_model)
        subagents.append({
            "date": first or "", "project": project, "agent_type": atype,
            "description": meta.get("description", "")[:120],
            "model_used": fam_used,
            "model_requested": (req_model or "inherit"), "effort_requested": (req.get("effort") or "default"),
            "tokens_in": tot[0], "tokens_out": tot[1], "cost_index": round(tot[3], 3), "messages": tot[4],
            "counterfactual": round(counterfactual, 3), "savings": round(max(0.0, counterfactual - tot[3]), 3),
            "routed": "oui" if routed else "non",
            "era": "avec goal-router" if (first or "") >= cfg.get("installed_at", "9999") else "avant goal-router",
        })

with open(os.path.join(out_dir, "usage.csv"), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["date", "project", "thread", "agent_type", "family", "model", "tokens_in", "tokens_out", "cache_read", "cost_index", "messages"])
    for k, a in sorted(usage.items()):
        w.writerow(list(k) + [a[0], a[1], a[2], round(a[3], 4), a[4]])

subagents.sort(key=lambda r: r["date"], reverse=True)
with open(os.path.join(out_dir, "subagents.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(subagents[0].keys()) if subagents else ["date"]); w.writeheader(); w.writerows(subagents)

START = cfg.get("start_model", "haiku")
HAIKU_FIRST_AT = cfg.get("haiku_first_at", "9999")

def spawn_step(e):
    """Place du lancement dans l'échelle haiku -> sonnet -> opus -> fable."""
    if e.get("escalation") or "escalade" in (e.get("description") or "").lower(): return "escalade"
    if e.get("subagent_type") == "fork": return "fork"
    if e.get("model_source") == "agent": return "modèle de l'agent"
    m = e.get("model") or "inherit"
    if m == "inherit": return "sans modèle"
    return "départ haiku" if m == START else "départ au-dessus"

spawns = []
lp = os.path.join(HOME, "agent-log.jsonl")
if os.path.exists(lp):
    for l in open(lp):
        try: e = json.loads(l)
        except Exception: continue
        r = {k: e.get(k) for k in ("ts", "project", "subagent_type", "model", "effort", "decision", "description")}
        r["step"] = spawn_step(e)
        r["rule"] = "haiku d'abord" if (e.get("ts") or "") >= HAIKU_FIRST_AT else "avant"
        spawns.append(r)
with open(os.path.join(out_dir, "spawns.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["ts", "project", "subagent_type", "model", "effort", "decision", "step", "rule", "description"]); w.writeheader(); w.writerows(spawns[::-1])

json.dump({"generated_at": datetime.datetime.now().isoformat(timespec="minutes"),
           "usage_rows": len(usage), "subagents": len(subagents), "spawns_logged": len(spawns),
           "prices_per_mtok": PRICES, "installed_at": cfg.get("installed_at"), "baseline_model": BASELINE, "guardrails": {k: cfg.get(k) for k in ("max_effort", "ask_before_models", "block_models")}},
          open(os.path.join(out_dir, "summary.json"), "w"), indent=1, ensure_ascii=False)
print(f"ok: {len(usage)} lignes d'usage, {len(subagents)} sous-agents, {len(spawns)} spawns journalisés -> {out_dir}")
