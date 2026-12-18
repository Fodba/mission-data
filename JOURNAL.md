# Journal de bord : Mission Data

## Pointeur de reprise

- **Session du 2026-12-18 (17:25)** : Fef teste la v0.1 dans `mission-data` (serveur lancé, partie en cours). Pour ne rien toucher, je travaille dans un **worktree** : `Game-Anything/mission-data-cours`, branche `feature/cours-009-013` (créée depuis `dev`). Lancer avec le Python de `../mission-data/.venv`.
- **Plan** : 4 chapitres, un module chacun dans `mission_data/missions/` : `nonsup.py` (010), `production.py` (009 + 011), `temps.py` (012), `reco.py` (013). Nouveau jeu de test `ventes.csv` (date quotidienne, tendance, saisonnalité) aussi livré dans `exemples/`, sinon aucun exemple n'a de date.
- **Fait** : 4 chapitres, 29 missions (nonsup 8, prod 7, temps 7, reco 7), 29 compétences, 4 domaines, `ventes.csv`, précalcul (`missions.prechauffer`), README, parcours navigateur étendu (captures 15 à 22).
- **Vérifié** : banc des 29 nouvelles missions sur les 7 CSV : 161 parties, 0 échec (indisponibilités attendues : séries sans date ; production sur `vins`, test trop petit). Couverture : 95 missions, 93 compétences, aucune orpheline. pytest 14/14. Parcours navigateur vert, captures relues (2 défauts de rendu corrigés : sous-listes affichées en étapes numérotées, tableau des segments trop large).
- **Non fait** : merge `feature/cours-009-013` → `dev`, parce que `dev` est la copie que Fef teste (serveur lancé). À faire quand Fef a fini : dans `mission-data`, `git merge --no-ff feature/cours-009-013`, supprimer le worktree (`git worktree remove ../mission-data-cours`) et la branche, puis banc complet des 95 missions (une fois) avant de demander la validation `dev` → `main` + tag `v0.1.0`.
- **Connu, hors périmètre** : une mission indisponible affiche quand même une cellule de code vide (déjà le cas avant).
- **Commandes** : voir plus bas ; banc depuis le worktree : `../mission-data/.venv/Scripts/python -X utf8 -W ignore -u -m tests.banc <jeu|tous> [ids]`.

### Pointeur précédent (fin de la session v0.1)

- **Décision de Fef (2026-12-18)** : pas de merge sur `main` ni de tag maintenant. La v0.1 passera sur `main` **après l'ajout des cours 009 à 013**, lors d'une prochaine session.
- **État** : tout est sur `dev` (66 missions : S1 16, S2 18, S3 15, Approfondissement 9, Atelier 8 ; interface complète). Aucune branche de fonctionnalité ouverte. `main` ne contient que le commit de conception.
- **Vérifié sur `dev`** : banc complet 357 parties de mission sur 6 CSV, 0 échec ; pytest 14/14 ; parcours navigateur vert (14 captures dans `captures/`).
- **Prochaine action** : depuis `dev`, créer `feature/cours-009-013` ; lire les plans des notebooks `DevIA/ML/notebooksLM/009` à `013` (script de plan : extraire les titres markdown et les imports, sortie UTF-8) ; ajouter leurs compétences à `competences.py` (domaines nouveaux) et un module de missions par cours dans `mission_data/missions/` (chapitres à déclarer dans `base.CHAPITRES`, registre dans `missions/__init__.py`) :
  - 010 non supervisé : KMeans + coude, silhouette, CAH, DBSCAN, PCA (variance expliquée), anomalies (IsolationForest) sur les variables numériques du fichier ;
  - 009 / 011 dérive et monitoring : comparer le train à un « nouveau lot » produit par le jeu avec un décalage contrôlé (test KS, PSI), dégradation du modèle ;
  - 012 séries temporelles : seulement si le fichier a une date (sinon mission indisponible, raison affichée) ;
  - 013 recommandation : à concevoir (fichier utilisateurs × articles rarement présent : prévoir l'indisponibilité ou une matrice construite par le jeu).
- **Ensuite** : banc ciblé des nouvelles missions sur les 6 CSV, couverture des compétences (contrôle automatique), captures, puis demander à Fef la validation pour merge `dev` → `main` et tag `v0.1.0`.
- **Commandes** : lancer `.venv/Scripts/python -m mission_data` ; tests `pytest -q tests` ; banc `python -X utf8 -W ignore -u -m tests.banc <jeu|tous> [ids]` ; parcours `python -X utf8 outils/captures.py`.
- **Mémoire** : banc ≈ 0,55 Go mesuré ; la machine a peu de mémoire libre : lancer le banc seul (aucune autre commande en parallèle), ou fichier par fichier.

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
- 2026-12-18 16:55 : v0.1 présentée à Fef. Décision : merge sur `main` et tag après l'ajout des cours 009 à 013, dans une prochaine session.
- 2026-12-18 17:25 : Fef teste la v0.1 et demande les chapitres 009-013. Travail dans un worktree pour ne pas toucher sa copie.
- 2026-12-18 19:00 : 4 chapitres écrits. Le banc a révélé une lenteur de K-Means (OpenMP multi-fils 2× plus lent sur petites données) : limité à un fil côté jeu, missions marquées lourdes. Captures : 2 défauts de rendu corrigés.
