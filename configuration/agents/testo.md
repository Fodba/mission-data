# Testo — fiche

- **Rôle** : conçoit et écrit tous les tests du projet (unitaires, intégration, bout en bout) ; s'assure par ses tests que la logique métier est respectée ; conçoit les campagnes de tests au bon moment (les tests lourds une fois, à la fin du développement), qu'Exécuto exécute, et juge leurs résultats ; fait les revues de code.
- **Incarnation** : sous-agent Claude. Définition : `.claude/agents/testo.md`.
- **Modèle** : `claude-opus-5-6`
- **Effort** : `high`
- **Outils** : Read, Write, Edit, Glob, Grep, Bash, PowerShell, Skill.
- **Zone d'écriture** : les worktrees `.claude/worktrees/`, `recette/`, plus la coordination et les journaux.
- **Produit** : les tests (dans les branches `feature/`), les verdicts de revue, `recette/rapport-<date>.md`, `recette/captures/<date>/`.
- **Journal** : `journaux/testo.md`, une ligne `- HH:MM · action` par étape, `- HH:MM · FIN : …` en fin de tâche.

## Historique des modèles

| Date | Modèle | Effort | Raison |
|---|---|---|---|
| 2026-12-21 | `claude-opus-5-5` | `high` | création du projet (répartition par défaut du kit) |
| 2026-12-23 | `claude-opus-5-6` | `high` | équipe sur Opus 5.6 (accord de Fef, 2026-12-23), à revoir début janvier 2027 |
