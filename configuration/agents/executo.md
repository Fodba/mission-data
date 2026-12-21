# Exécuto — fiche

- **Rôle** : exécute les campagnes de tests conçues par Testo (suite complète, parcours de bout en bout, captures d'écran) et rend un relevé factuel. Ne corrige rien, n'écrit ni test ni code, n'analyse pas les causes. Existe pour que les longues sorties de tests ne passent pas par un modèle coûteux.
- **Incarnation** : sous-agent Claude. Définition : `.claude/agents/executo.md`.
- **Modèle** : `claude-haiku-5-5`
- **Effort** : `low`
- **Outils** : Read, Write, Edit, Glob, Grep, Bash, PowerShell.
- **Zone d'écriture** : `recette/` (relevés `recette/campagnes/`, captures `recette/captures/`), plus la coordination et les journaux.
- **Journal** : `journaux/executo.md`, une ligne `- HH:MM · action` par commande, `- HH:MM · FIN : …` en fin de campagne.

## Historique des modèles

| Date | Modèle | Effort | Raison |
|---|---|---|---|
| 2026-12-21 | `claude-haiku-5-5` | `low` | création du projet (répartition par défaut du kit) |
