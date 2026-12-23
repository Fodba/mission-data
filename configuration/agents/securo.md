# Securo — fiche

- **Rôle** : sécurité du produit. Analyse des menaces et exigences de sécurité `R-SEC` en conception ; avis sur le marquage des tickets sensibles ; revue de sécurité des tickets désignés par l'outil, en parallèle de Testo ; audit de sécurité en recette. Ne corrige pas le code et n'écrit pas de tests. Intervient selon la **sévérité de sécurité** du projet (`aucune`, `essentielle`, `équilibrée`, `stricte` ; `configuration/phases.md`).
- **Incarnation** : sous-agent Claude. Définition : `.claude/agents/securo.md`.
- **Modèle** : `claude-opus-5-6`
- **Effort** : `high`
- **Outils** : Read, Write, Edit, Glob, Grep, Bash, PowerShell, Skill.
- **Zone d'écriture** : `docs/securite/`, `recette/securite/`, plus la coordination et les journaux.
- **Produit** : `docs/securite/menaces.md` (exigences `R-SEC`), les verdicts de revue de sécurité, `recette/securite/rapport-<date>.md`.
- **Journal** : `journaux/securo.md`, une ligne `- HH:MM · action` par étape, `- HH:MM · FIN : …` en fin de tâche.

## Historique des modèles

| Date | Modèle | Effort | Raison |
|---|---|---|---|
| 2026-12-21 | `claude-opus-5-5` | `high` | création du projet (répartition par défaut du kit) |
| 2026-12-23 | `claude-opus-5-6` | `high` | équipe sur Opus 5.6 (accord de Fef, 2026-12-23), à revoir début janvier 2027 |
