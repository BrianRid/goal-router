# Goal Router — kit d'installation pour Claude Code

Un routeur qui, au début de chaque session, découpe la demande en étapes et choisit pour chacune le modèle (Haiku, Sonnet, Opus, Fable) et l'effort les moins chers qui ne dégradent pas la qualité. Un hook garde-fou journalise chaque sous-agent et applique des limites. Un tableau de bord optionnel montre la répartition des coûts.

## Contenu

| Fichier | Rôle | À copier dans |
|---|---|---|
| `agents/goal-router.md` | Le sous-agent qui planifie (lecture seule) | `~/.claude/agents/` |
| `GOAL-ROUTER.md` | Consigne au fil principal : lancer le routeur, suivre son plan | `~/.claude/` |
| `goal-router/guard.py` | Hook : journalise chaque sous-agent, bloque l'effort trop haut, demande validation avant Opus/Fable | `~/.claude/goal-router/` |
| `goal-router/config.json` | Garde-fous et grille de prix par modèle | `~/.claude/goal-router/` |
| `goal-router/aggregate.py` | Calcule l'usage et le coût depuis les transcripts locaux | `~/.claude/goal-router/` |
| `goal-router/dashboard/index.html` | Page du tableau de bord | `~/.claude/goal-router/dashboard/` |
| `skills/model-monitor/SKILL.md` | Commande `/model-monitor` pour créer ou rafraîchir le tableau de bord | `~/.claude/skills/model-monitor/` |
| `settings-hook.json` | Extrait à fusionner dans `~/.claude/settings.json` | — |

## Installation

1. Copier les fichiers (depuis le dossier du kit) :

   ```bash
   mkdir -p ~/.claude/agents ~/.claude/goal-router/dashboard ~/.claude/skills/model-monitor
   cp agents/goal-router.md ~/.claude/agents/
   cp GOAL-ROUTER.md ~/.claude/
   cp goal-router/*.py goal-router/config.json ~/.claude/goal-router/
   cp goal-router/dashboard/index.html ~/.claude/goal-router/dashboard/
   cp skills/model-monitor/SKILL.md ~/.claude/skills/model-monitor/
   ```

   Si un fichier du même nom existe déjà chez toi, sauvegarde-le avant.

2. Activer la consigne : ajouter cette ligne dans `~/.claude/CLAUDE.md` :

   ```
   @GOAL-ROUTER.md
   ```

3. Activer le hook : fusionner le bloc `PreToolUse` de `settings-hook.json` dans `~/.claude/settings.json`. Si tu as déjà des hooks `PreToolUse`, ajoute l'entrée à la liste existante au lieu de la remplacer.

4. Dans `~/.claude/goal-router/config.json`, remplacer `installed_at` par la date du jour (`AAAA-MM-JJ`). Elle sert à séparer « avant » et « avec » le routeur dans le tableau de bord.

5. Redémarrer Claude Code.

## Réglages (`config.json`)

- `max_effort` : effort maximum autorisé pour un sous-agent (`high` par défaut).
- `ask_before_models` : modèles qui demandent une validation avant de lancer un sous-agent.
- `block_models` : modèles interdits pour les sous-agents.
- `warn_if_no_model` : prévient quand un sous-agent est lancé sans modèle explicite.
- `prices_per_mtok` : prix API en $ par million de tokens `[entrée, sortie, lecture de cache]`, par préfixe d'id de modèle. Tarifs de novembre 2026 ; quelques prix de lecture de cache sont estimés à 10 % de l'entrée. À mettre à jour quand les tarifs changent.
- `baseline_model` : modèle de référence pour calculer l'économie réalisée.

## Tableau de bord (optionnel)

Taper `/model-monitor` dans Claude Code. La première fois, il crée un tableau de bord privé sur claude.ai et enregistre son adresse dans `~/.claude/goal-router/dashboard-url`. Les fois suivantes, il le rafraîchit.

Les coûts sont en dollars équivalent API. Sur un abonnement, ce n'est pas un montant facturé, mais une bonne mesure de la consommation relative.

## Prérequis

- Claude Code avec les sous-agents (Agent tool) et les hooks.
- `python3` dans le PATH.
