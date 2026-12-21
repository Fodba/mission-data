# Journal de Securo

Tenu en temps réel par Securo : une ligne « - HH:MM · action » par étape, « - HH:MM · FIN : … » en fin de tâche (voir `coordination/PROTOCOLE.md`).

- 17:28 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 17:29 · Lecture du ticket T01 (analyse des menaces de l'existant)
- 17:32 · Code lu (serveur, noyau, worker, donnees, partie, rendu, web/js) ; rédaction de docs/securite/menaces.md
- 17:34 · docs/securite/menaces.md écrit (16 R-SEC) ; message à Piloto
- 17:34 · FIN : T01 fait. menaces.md à commiter par Piloto ; attente phase 3 (relecture du marquage sensible)
- 17:44 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 17:44 · Lecture du ticket T11 révision (noyau en bac à sable)
- 17:50 · Code lu (noyau.py, noyau_worker.py, session.py, base.py, semaine3/atelier : lectures du dossier de travail, sorties.js:100) ; rédaction de la révision
- 17:52 · docs/securite/menaces.md révisé (R-SEC-12 révisée, R-SEC-17 à 26, §9 mécanisme) ; message à Piloto
- 17:52 · FIN : T11 révision faite. menaces.md à commiter par Piloto ; décisions §7 à faire valider ; prototype du confinement à planifier
- 18:09 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 18:10 · T10 : diff lu (securite.py, serveur.py, __main__.py, outils.js, conftest, captures) ; StaticFiles vérifié (commonpath) ; tests sécurité relancés dans le worktree : 49 verts (lancer.mjs : interpréteur à donner en chemin absolu, `.venv` relatif non résolu avec --dans)
- 18:12 · Verdict accepté, 2 mineurs (cookie partagé entre ports locaux ; /docs + CDN) ; message à Piloto. Skill security-review non lancé (revue manuelle)
- 18:12 · FIN : revue T10 faite. À reprendre au ticket de révision : R-SEC-02 à renforcer (jeton aussi en en-tête, stockage lié à l'origine)
- 20:01 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 20:01 · Lecture du ticket T11 bis (niveau B obligatoire, pare-feu, fichiers/, PNG)
- 20:06 · Specs lues (noyau, ADR-0003, cours R-CO-13/14/31, erreurs R-ER-21), serveur.py:147/182/263 vérifiés ; rédaction de la révision
- 20:11 · menaces.md révisé (R-SEC-02, 11, 14, 17-19, 21, 25, 26 révisées ; R-SEC-27, 28 nouvelles ; §7, §9, §10) ; message à Piloto ; statuts 19:45 et 20:02 passés à fait
- 20:11 · FIN : T11 bis fait. menaces.md à commiter par Piloto ; décisions §7 n° 2-7 à valider ; prototype du niveau B conseillé avant T12
- 20:17 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 20:18 · T15 : diff dev...feature/durcissement-api-2 relu (securite.py, serveur.py, app.js, outils.js, tests) ; aucun autre appel au serveur hors api()
- 20:20 · tests/test_securite_api.py relancé dans le worktree : 70 verts
- 20:55 · Verdict accepté, 2 mineurs (fragment rangé sans contrôle, app.js:38-43 ; test « jeton absent des réponses » manquant) ; message à Piloto ; statut 20:40 passé à traité. Skill security-review non lancé (revue manuelle)
- 20:55 · FIN : T15 revue faite. À commiter par Piloto : coordination/, journaux/securo.md ; menaces.md : préciser « ni fichier » de R-SEC-02 à la prochaine révision
- 20:44 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 20:45 · Lecture du ticket T13 (avis sur le prototype du niveau B, exigences de T12) ; rapport du prototype lu
- 20:49 · Prototype relu (confinement.py, lanceur_noyau.py, sonde_tube.py) ; joblib 1.6.0 vérifié : parallel_config par fil (parallel.py:69,398), imbriqués en threading, JOBLIB_MULTIPROCESSING=0 met n_jobs à 1 ; loky compte les cœurs par ctypes d'abord
- 20:50 · Constats : lecture par Users (autres disques, dossiers racine) ; écran/clavier non mesurés (SID de connexion) ; tube ouvert à la session (mineur) ; rédaction de la révision de menaces.md par script (.tmp/securo/)
- 20:55 · Message à Piloto (avis T13) ; statut du ticket passé à traité. Skill security-review non lancé (pas de diff à revoir : avis de conception)
- 20:55 · FIN : T13 fait. À commiter par Piloto : docs/securite/menaces.md, coordination/, journaux/securo.md ; à faire valider par Fef : §7 n° 13 (lecture résiduelle) ; mesures à faire au début de T12 (§10 étape 1)
