# Goal Router pour Claude Code

Au début de chaque session, Claude découpe ta demande en étapes et choisit pour chacune :
- **où** elle tourne : dans la conversation principale, ou dans un sous-agent ;
- **quel modèle** (Haiku, Sonnet, Opus, Fable) et **quel effort** (low, medium, high).

**Haiku d'abord, escalade sur échec.** Chaque étape démarre sur Haiku, 20 fois moins cher que Sonnet. Le plan fixe pour chacune un contrôle de sa sortie (tests, build, format, faits recoupés) : s'il échoue, l'étape est relancée un cran au-dessus (Sonnet, puis Opus ; Fable seulement après un échec d'Opus et avec ton accord). Une étape ne démarre plus haut que si une erreur de Haiku serait indétectable, irréversible, ou si elle demande trop de contexte à la fois. Le routeur lui-même tourne toujours sur Sonnet, puisque c'est lui qui écrit les contrôles.

Un hook garde-fou note chaque sous-agent lancé et s'il s'agit d'une escalade, bloque l'effort trop élevé, empêche de lancer le routeur sur un autre modèle que Sonnet, rappelle la règle quand une étape démarre au-dessus de Haiku, et peut demander ta validation avant les modèles les plus chers. Un tableau de bord optionnel montre où part ta consommation.

## Prérequis

- **macOS ou Linux.** Sous Windows, utilise WSL.
- **Claude Code**, dans une version récente : l'outil de sous-agents doit accepter les paramètres `model` (dont `fable`) et `effort`.
- **python3** et **git**.

## Installation

```bash
git clone https://github.com/BrianRid/goal-router.git
cd goal-router
./install.sh
```

Le script installe tout dans `~/.claude` :

| Ce qu'il fait | Détail |
|---|---|
| Copie l'agent, la consigne, le hook, les scripts et la commande `/model-monitor` | Un fichier déjà présent et différent est sauvegardé en `.bak-<date>` avant d'être remplacé. |
| Crée `~/.claude/goal-router/config.json` | Une config existante n'est jamais modifiée : la version du kit est posée à côté, en `config.json.new`. La date d'installation est remplie automatiquement. |
| Ajoute `@GOAL-ROUTER.md` dans `~/.claude/CLAUDE.md` | Crée le fichier s'il n'existe pas, n'ajoute jamais la ligne deux fois. |
| Ajoute le hook dans `~/.claude/settings.json` | Tes autres réglages et hooks restent intacts. Une sauvegarde `.bak-<date>` est faite avant. Si le fichier n'est pas un JSON valide, le script s'arrête avant d'avoir rien installé. |

Tu peux relancer `./install.sh` sans risque, par exemple pour mettre à jour après un `git pull`.

## Vérifier que ça marche

1. **Redémarre Claude Code** (ou ouvre une nouvelle session).
2. Fais une demande en plusieurs étapes, par exemple « ajoute une page de contact à mon site et teste-la ». Avant de commencer, Claude doit afficher le plan du routeur : un tableau avec, pour chaque étape, où elle tourne, le modèle de départ (Haiku sauf saut justifié), l'effort, le contrôle et ce qui déclenche une escalade.
3. Quand un sous-agent est lancé, une ligne s'ajoute dans `~/.claude/goal-router/agent-log.jsonl`.

Si aucun tableau n'apparaît, vérifie que `~/.claude/CLAUDE.md` contient bien la ligne `@GOAL-ROUTER.md`.

Le routeur ne se lance pas pour une simple question, une conversation ou une demande de un ou deux appels d'outils : c'est voulu.

## Réglages

Tout se règle dans `~/.claude/goal-router/config.json`. Les changements s'appliquent au prochain sous-agent, sans redémarrage.

| Clé | Par défaut | Effet |
|---|---|---|
| `max_effort` | `"high"` | Effort maximum autorisé pour un sous-agent. Au-dessus, le lancement est refusé. |
| `ask_before_models` | `["opus", "fable"]` | Modèles pour lesquels Claude Code te demande de valider chaque sous-agent. Si ces demandes te gênent, mets `[]`. |
| `block_models` | `[]` | Modèles interdits pour les sous-agents. |
| `start_model` | `"haiku"` | Modèle de départ des étapes. Un sous-agent lancé plus haut sans escalade reçoit un rappel de la règle. |
| `pinned_agents` | `{"goal-router": "sonnet"}` | Agents dont le modèle est imposé : un lancement qui en force un autre est refusé. |
| `haiku_first_at` | date d'installation | Début de la règle « Haiku d'abord », pour le suivi des départs et des escalades dans le tableau de bord. |
| `warn_if_no_model` | `true` | Rappelle à Claude de préciser le modèle quand il lance un sous-agent sans en indiquer. Sans modèle, un sous-agent prend celui de la session, souvent Opus. |
| `prices_per_mtok` | tarifs API de novembre 2026 | Prix en $ par million de tokens `[entrée, sortie, lecture de cache]`, par début d'identifiant de modèle. Sert au calcul des coûts. Quelques prix de lecture de cache sont estimés à 10 % de l'entrée. |
| `baseline_model` | `"claude-opus-5-5"` | Modèle de référence pour calculer l'économie réalisée. |

## Le tableau de bord (optionnel)

Tape `/model-monitor` dans Claude Code. La première fois, il crée un tableau de bord privé sur claude.ai et enregistre son adresse dans `~/.claude/goal-router/dashboard-url`. Les fois suivantes, il le met à jour.

- **Disponibilité :** il faut une session Claude Code qui peut publier des artifacts claude.ai, comme l'app desktop Claude. Ailleurs, tu peux quand même calculer les chiffres en CSV :

  ```bash
  python3 ~/.claude/goal-router/aggregate.py ~/goal-router-stats
  ```

- **Les coûts sont en dollars équivalent API.** Sur un abonnement Claude, ce n'est pas un montant facturé, mais une mesure fidèle de ta consommation relative.
- **Les données restent chez toi** jusqu'à ce que tu lances `/model-monitor` : elles viennent des historiques de sessions stockés dans `~/.claude/projects`. Le tableau de bord est privé par défaut.

## La commande `/goal`

La consigne mentionne `/goal`. Si ta version de Claude Code a cette commande, le routeur s'en sert comme objectif de référence. Sinon, il déduit l'objectif de ta demande, et tu peux ignorer la condition `/goal` qu'il propose.

## Contenu du dépôt

| Fichier | Rôle |
|---|---|
| `install.sh` / `uninstall.sh` | Installation et désinstallation |
| `agents/goal-router.md` | L'agent qui planifie (lecture seule, tourne sur Sonnet) |
| `GOAL-ROUTER.md` | La consigne qui dit à Claude de lancer le routeur et de suivre son plan |
| `goal-router/guard.py` | Le hook garde-fou |
| `goal-router/config.json` | Les réglages et la grille de prix |
| `goal-router/aggregate.py` | Le calcul de l'usage et des coûts |
| `goal-router/dashboard/index.html` | La page du tableau de bord |
| `skills/model-monitor/SKILL.md` | La commande `/model-monitor` |
| `settings-hook.json` | Le bloc de hook, pour qui préfère l'ajouter à la main |

## Désinstallation

```bash
./uninstall.sh
```

Le script retire la ligne de `CLAUDE.md` et le hook de `settings.json`, sans toucher au reste. Il déplace les fichiers du kit dans `~/.claude/goal-router-removed-<date>/` : rien n'est supprimé définitivement, y compris ta config et ton journal. Redémarre ensuite Claude Code.

Si tu as créé un tableau de bord, il reste sur claude.ai : supprime-le là-bas si tu n'en veux plus.
