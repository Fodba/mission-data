# Changements en cours avant la greffe — Mission Data

Statut : traité

**Décision (Piloto, 2026-12-21)** : les deux fichiers `sessions/*.md` sont déjà couverts par la ligne `sessions/` du `.gitignore` (donc « ignorés », aucun commit). Rien à décider avec Fef.

**2 changements en cours** (2 non suivis), trouvés le 2026-12-21 sur `dev` (commit 493d59d). Les fichiers ignorés par `.gitignore` n'en font pas partie.

La greffe les a mis de côté (remise git 030a4c7, « greffe du kit agentique », voir `git stash list`), a posé le kit sur un dépôt propre, puis les a remis tels quels sur `feature/adoption-kit`, **non commités**. Ce qui était indexé ne l'est plus ; le contenu est intact. La remise reste comme copie de sûreté : seul Fef la supprime (`git stash drop`), le garde-fou le refuse aux agents.

## À traiter par Piloto (phase d'adoption)

Pour chaque groupe ci-dessous, demande à Fef (AskUserQuestion, plusieurs groupes par appel) :
- **commiter** : un commit à part sur `feature/adoption-kit`, « Changements en cours du projet, repris à l'adoption » ;
- **ignorer** (fichiers non suivis seulement) : leur chemin ajouté au `.gitignore`, les fichiers restent sur le disque ;
- **laisser** : ils restent tels quels, non commités.

Applique ses décisions, note-les sous chaque groupe, puis passe le statut à « traité ».

## Changements

- `sessions/2026-12-18_21-27_session.md` · non suivi
- `sessions/2026-12-21_16-54_session.md` · non suivi
