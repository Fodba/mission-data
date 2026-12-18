# Journal de bord : Mission Data

## Pointeur de reprise

- **État** : v0.1 exploitable sur `dev`, en attente de validation de Fef pour merge sur `main` + tag `v0.1.0`.
- **Contenu** : 66 missions (S1 16, S2 18, S3 15, Approfondissement 9, Atelier 8), interface complète.
- **Vérifié** : banc complet 357 parties de mission sur 6 CSV, 0 échec ; pytest 14/14 ; parcours navigateur vert (14 captures).
- **Prochaine action** : attendre Fef ; ensuite, chapitres d'extension 009-013 (non supervisé, dérive, séries temporelles, recommandation).
- **Mémoire** : banc ≈ 0,55 Go mesuré (2 processus) ; la machine a peu de mémoire libre : banc seul, ou fichier par fichier.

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
- 2026-12-18 14:35 : socle (noyau, données, contexte, vérificateurs) et 16 missions de semaine 1. Banc : solution officielle acceptée et réponse fausse refusée sur 6 CSV (assurance, titanic, diabète, vins, tumeurs, logements_fr en `;`/cp1252). Le banc a trouvé 2 défauts (qcut sur une variable à 3 valeurs, division par zéro), corrigés.
- Note : le tout premier commit (conception) est sur `main` : il fallait une racine pour créer `dev`. Rien d'autre n'ira sur `main` sans validation.
- 2026-12-18 15:00 : semaine 2 (18 missions) et semaine 3 (14 missions) ; banc vert sur 6 CSV (seules alertes : durées des missions lourdes, précalculées en arrière-plan en jeu).
- 2026-12-18 15:40 : interface (FastAPI + page web, CodeMirror local). Le parcours navigateur a trouvé 2 vrais bogues : types MIME .js sous Windows ; écriture concurrente de partie.json (test écrit, vu rouge, corrigé).
- 2026-12-18 16:20 : chapitres Approfondissement et Atelier ; contrôle automatique de couverture : `pipe.aleatoire` sans mission → mission RandomizedSearchCV ajoutée. Premier banc complet tué par manque de mémoire système (pas un défaut) ; relancé seul : 0 échec.
