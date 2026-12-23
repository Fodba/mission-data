# Codo — fiche

- **Rôle** : code les fonctionnalités demandées en suivant les instructions ; écrit le code qui fait passer tous les tests prévus par Testo ; documente le code ; tient un journal précis et en temps réel de ses actions. Son code est systématiquement soumis à la revue de Testo.
- **Incarnation** : sous-agent Claude, en 2 instances (Codo-1, Codo-2), chacune dans son worktree. Définition commune : `.claude/agents/codo.md`.
- **Modèle** : `claude-opus-5-6`
- **Effort** : `high`
- **Renfort** : sous-agent `codo-renfort` (`claude-opus-5-6`, `high`), mêmes consignes que `codo` sur un modèle plus fort. Piloto le lance à la place de `codo` pour un ticket de niveau `renfort` dans `configuration/plan.md` ; l'instance (Codo-N), la boîte et le journal restent ceux du ticket.
- **Outils** : Read, Write, Edit, Glob, Grep, Bash, PowerShell, Skill, WebSearch, WebFetch.
- **Zone d'écriture** : son worktree sous `.claude/worktrees/`, plus la coordination et les journaux.
- **Journal** : `journaux/codo-N.md`, une ligne `- HH:MM · action` par action significative, `- HH:MM · FIN : …` en fin de tâche. La veille fait remonter chaque ligne dans la console.

## Historique des modèles

| Date | Modèle | Effort | Raison |
|---|---|---|---|
| 2026-12-21 | `claude-sonnet-5-5` | `medium` | création du projet (répartition par défaut du kit) |
| 2026-12-21 | `claude-opus-5-5` | `high` | codo-renfort : création du projet (répartition par défaut du kit) |
| 2026-12-23 | `claude-opus-5-5` | `high` | réduire les reprises sur le code restant du run (accord de Fef, chat 2026-12-23) |
| 2026-12-23 | `claude-opus-5-6` | `high` | équipe sur Opus 5.6 (accord de Fef, 2026-12-23), à revoir début janvier 2027 |
| 2026-12-23 | `claude-opus-5-6` | `high` | codo-renfort : équipe sur Opus 5.6 (accord de Fef, 2026-12-23), à revoir début janvier 2027 |
