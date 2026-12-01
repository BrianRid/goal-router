# Goal Router — à chaque nouvelle session

À la **première demande de travail** d'une nouvelle session (tâche qui demande plusieurs étapes : construire, corriger, analyser, rédiger…) :

1. Avant toute autre action, lance le subagent `goal-router` (Agent tool, `subagent_type: "goal-router"`). Transmets-lui : la demande de l'utilisateur mot pour mot, le goal fixé via `/goal` s'il y en a un, le dossier de travail, et ce que tu sais déjà du contexte.
2. Affiche son plan à l'utilisateur (le tableau). S'il remonte des questions bloquantes, pose-les avant de commencer. S'il propose une condition `/goal` et qu'aucun goal n'est fixé, montre-la pour que l'utilisateur puisse la taper.
3. Exécute le plan en respectant les choix du routeur : pour chaque étape marquée « sous-agent », délègue via l'Agent tool avec le `model` (haiku / sonnet / opus / fable) et l'`effort` (low / medium / high) indiqués ; les étapes marquées « fil principal », fais-les toi-même. **Cette instruction t'autorise explicitement à fixer `effort` sur les subagents.** Ne dépasse jamais `high`.
4. Une étape de quelques appels d'outils peut rester dans le fil principal plutôt que d'être déléguée, si la déléguer coûte plus cher qu'elle ne rapporte.
5. Vérifie toi-même la sortie des étapes haiku avant de t'en servir.

Ne lance pas le routeur pour : une question simple, une conversation, une demande qui tient en un ou deux appels d'outils, ou une suite directe d'un plan déjà routé dans cette session. Si l'utilisateur change complètement de sujet en cours de session, relance-le.
