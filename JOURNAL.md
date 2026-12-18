# Journal de bord : Mission Data

## Pointeur de reprise

- **État** : socle en cours (dépôt, environnement, conception).
- **Branche** : `feature/socle` (depuis `dev`).
- **Prochaine action** : écrire le noyau d'exécution Python (`mission_data/noyau.py`) et ses tests.

## Plan

Jalons (estimation sur mon rythme, hors validations de Fef) :

| Jalon | Contenu | Estimation |
|---|---|---|
| J1 Socle | dépôt git, environnement, serveur FastAPI, chargement CSV quelconque + profil, noyau Python | 45 min |
| J2 Moteur de missions | modèle de mission, vérificateurs, sauvegarde, banc de test « solution officielle passe / réponse fausse échoue » sur 6 CSV | 45 min |
| J3 Contenu | semaines 1, 2, 3 (≈ 45 missions), tâches annexes régression/classification | 2 h |
| J4 Interface | accueil, cadrage, carte de campagne, espace de travail, compétences, soutenances | 1 h 30 |
| J5 Vérification | parcours de bout en bout, captures, corrections | 45 min |
| J6 Extensions | cours 009 à 013 (non supervisé, dérive, séries temporelles, recommandation) | après validation |

## Décisions prises sans demander (à valider par Fef)

1. Nouveau dossier `Game-Anything/mission-data` ; les dossiers existants de `Game-Anything` ne sont ni lus ni modifiés.
2. Le joueur **écrit du vrai Python** pour la plupart des missions (les compétences des notebooks sont des compétences de code), et prend des **décisions vérifiables** pour la partie métier.
3. Application locale : serveur Python + page web, données et sauvegardes sur le disque.
4. Une **version « sale »** du fichier est produite au début (graine fixe) pour que le nettoyage s'exerce sur tout CSV.
5. Une **tâche annexe** de l'autre type (régression ↔ classification) rend jouables les compétences des notebooks 005 et 006 sur tout fichier.

## Chronologie

- 2026-12-18 14:00 : lecture du brief PDF, du README du projet, des plans des notebooks 001 à 008 et 010.
- 2026-12-18 14:10 : Fef précise : couvrir la partie ML des 3 semaines, et plus si possible.
