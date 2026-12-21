# Glossaire de Mission Data

Vocabulaire du domaine, tiré de `CONCEPTION.md`, du code et des spécifications. Le terme de la colonne « À éviter » ne s'emploie ni dans l'interface ni dans les documents.

## Partie et fichier

| Terme | Définition | À éviter |
|---|---|---|
| Dossier client | Le CSV sur lequel le joueur mène sa mission : un exemple du jeu ou un fichier importé. | dataset (dans l'interface) |
| Partie | Une mission complète sur un dossier client et une cible ; un dossier `sauvegardes/<id>/`. | session, sauvegarde |
| Cible | La colonne à prédire, choisie au cadrage. | label, target |
| Cadrage | Écran où le joueur choisit la cible ; le jeu en déduit la tâche, la tâche annexe et les pièges. | configuration |
| Tâche | Le problème de la partie : régression (cible numérique) ou classification (cible catégorielle). | — |
| Tâche annexe | Tâche de l'autre type, dérivée par le jeu (ex. « charges au-dessus de la médiane »), pour que toutes les compétences soient jouables. | tâche secondaire |
| Piège | Colonne à écarter du modèle, repérée par le jeu : identifiant, texte libre, date, constante, forte cardinalité, fuite de la cible. | — |
| Version abîmée | Copie du dossier client salie avec une graine fixe (doublons, trous, nombres en texte, catégories mal saisies) ; c'est elle que le joueur nettoie. | export sale (dans l'interface), fichier corrompu |
| Version nettoyée de référence | Version abîmée nettoyée par le jeu (`ctx.propre`) ; elle sert aux vérifications et à l'entraînement. | — |

## Missions et progression

| Terme | Définition | À éviter |
|---|---|---|
| Chapitre | Groupe de missions sur la carte : Semaine 1, 2, 3, Approfondissement, Atelier, Non supervisé, En production, Séries temporelles, Recommandation. | niveau |
| Mission | Demande concrète calculée sur le dossier client. Trois formes : **code**, **décision**, **constats**. | exercice, question |
| Demandeur | Qui formule la mission : la cheffe de projet, le client ou le jury. | — |
| Soutenance | Mission du jury en fin de semaine, construite à partir des résultats du joueur. | examen |
| Mission indisponible | Mission injouable sur ce fichier (pas de date, pas de catégorie…), affichée avec sa raison. | mission bloquée |
| Carnet | Suite de cellules de code d'une mission ou d'un exercice. | notebook (réservé aux sources de cours) |
| Noyau | Processus Python qui exécute les cellules et garde les variables ; un par partie. | kernel (dans l'interface) |
| Noyau d'entraînement | Noyau à part, unique pour tout le jeu, réservé aux exercices (ADR-0001). | — |
| Variables fournies | Variables placées par le jeu dans le noyau à l'ouverture (`df`, `df_brut`, `X`, `y`…). | — |
| Bac à sable | Confinement Windows de tout noyau : faible intégrité, Job Object, écriture limitée au dossier de travail (ADR-0003, `docs/specs/noyau.md`). | « isolé du système » sans réserve (`R-SEC-26`) |
| Dossier de travail | Seul dossier où un noyau écrit : `sauvegardes/<pid>/travail/` (partie) ou `sauvegardes/<pid>/entrainement/` (exercices) (R-NO-05). | — |
| Format d'échange | Forme des valeurs que le noyau renvoie au jeu : liste fermée de types, sans pickle (R-NO-10). | — |
| `reponse` | Variable où le joueur range sa réponse à une mission de code ou à un exercice. | — |
| Indice | Aide graduée ; coûte 20 points en mission. | astuce |
| Essai | Une soumission ; chaque essai raté après le premier coûte 10 points. | tentative |
| Solution vue | Statut d'une mission dont le joueur a affiché la solution avant de la réussir ; elle rapporte 0. | — |
| Score | Points d'une mission (100 au plus, plancher 30 si réussie, 0 si vue). | note |
| XP | Somme des scores des missions de la partie. | points totaux |
| Bilan | « Ce qu'il faut retenir », affiché après réussite ou solution. | correction |
| Compétence | Savoir-faire du brief ou d'un cours (93), rangé dans un domaine (13). | skill |
| Maîtrise | Niveau d'une compétence : moyenne des scores des missions qui la travaillent ; **maîtrise effective** = maximum avec le niveau d'entraînement (R-EL-30). | — |

## Entraînement et cours

| Terme | Définition | À éviter |
|---|---|---|
| Entraînement libre | Espace d'exercices courts par compétence, hors campagne (EF-14). | mode pratique |
| Séance | Suite de 5 exercices, en mode « Mes points faibles » ou « Une compétence ». | partie, session |
| Gabarit | Modèle d'exercice d'une compétence (G01 à G29), paramétré par un tirage. | template |
| Tirage | Paramètres d'un exercice (colonnes, seuils, graines) choisis sur le fichier ; reproductible. | — |
| Exercice | Instance d'un gabarit sur un tirage. Ne s'emploie pas pour une mission. | mission, question |
| Point faible | Compétence travaillée en mission dont la maîtrise effective est < 60 % et qui a un gabarit disponible. | — |
| Résultat d'exercice | `net`, `aide`, `vu` ou `passe` (R-EL-15). | — |
| Cours | Texte du jeu, adapté d'un notebook ou du brief (14 cours). | notebook |
| Section de cours | Partie d'un cours consacrée à une compétence, d'ancre égale à son identifiant. | chapitre |
| Bibliothèque | Écran qui liste et cherche dans les cours. | — |

## Outils de vérification

| Terme | Définition |
|---|---|
| Banc | `tests/banc.py` : sur chaque CSV de test, la solution officielle de chaque mission (ou gabarit) passe et une réponse fausse plausible échoue. |
| Réponse fausse plausible | Réponse proche de l'erreur typique, que la vérification doit refuser. |
