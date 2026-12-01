---
name: model-monitor
description: Crée ou rafraîchit le tableau de bord « Répartition des modèles » (monitoring goal-router) avec les dernières données d'usage des modèles et des sous-agents, par projet. À utiliser quand l'utilisateur demande de créer, ouvrir, mettre à jour ou rafraîchir le monitoring des modèles, ou tape /model-monitor.
---

# Monitoring des modèles

L'URL du tableau de bord est stockée dans `~/.claude/goal-router/dashboard-url` (vide tant qu'il n'existe pas).

## 1. Agréger
`python3 ~/.claude/goal-router/aggregate.py <scratchpad>/model-monitor` → usage.csv, subagents.csv, spawns.csv, summary.json.

## 2a. Première fois (pas d'URL enregistrée) : créer le tableau de bord
1. Artifact `quickstart` (`intent: "other"`), puis créer depuis le type **Data** (`type_url` donné par le quickstart), `title: "Répartition des modèles"`, `auto_open: "after_first_write"`. Suivre les instructions du type.
2. Uploader les 3 CSV (Artifact `publish`, `url`, `asset: true`, un appel par fichier).
3. Un `batch` ArtifactData : `dash/meta` `{title: "Répartition des modèles", lang: "fr-FR"}` ; `datasets/usage`, `datasets/subagents`, `datasets/spawns` en `source: {kind: "file", url: <blob>, name, format: "csv"}` avec `updated: {at, by: "aggregate.py"}` ; `files/index.html` = `{text: <contenu de ~/.claude/goal-router/dashboard/index.html>}` (passer par un fichier JSON et `file_path`).
4. Écrire l'URL dans `~/.claude/goal-router/dashboard-url`.

## 2b. Les fois suivantes : rafraîchir
1. Uploader les 3 nouveaux CSV sur l'URL enregistrée.
2. `get` des trois datasets pour leur `version`, puis un `batch` d'`update` (`source.url` = nouveau blob, `updated.at` = maintenant) avec `if_version`.
3. Ensuite seulement, supprimer les anciens blobs (Artifact `delete`, `url` + `path` = ancien id).
Ne pas réécrire la page.

## 3. Vérifier et résumer
Lire `data/users/me/check` et `runs` ; corriger seulement ce qui est en erreur. Répondre en 2-3 lignes : coût estimé, part Opus+Fable, nombre de sous-agents, part sans modèle explicite.

Garde-fous : `~/.claude/goal-router/config.json`. Journal : `~/.claude/goal-router/agent-log.jsonl`.
