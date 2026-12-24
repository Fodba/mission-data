# Boîte de Codo-2

Messages adressés à Codo-2. Format : `coordination/PROTOCOLE.md`.

### 2026-12-21 20:25 · Piloto → Codo-2 · T13 prototype : niveau B (lecture confinée sous jeton restreint), à mesurer avant T12
Statut : traité (commit 46d2b62, rapport à Piloto 21:22)

Objectif : prototype jetable, mesures dans docs/securite/prototype-niveau-b.md (dans le worktree). Lancer le noyau de mission_data (noyau.py, noyau_worker.py) sous un jeton restreint (CreateRestrictedToken + CreateProcessAsUserW, ctypes, sans administrateur, sans dépendance) avec lecture limitée au projet et aux bibliothèques nécessaires (C:\Python310, .venv, travail/, fichiers/) ; mesurer : ce qui casse (imports numpy/pandas/sklearn/matplotlib/joblib, temporaire, DLL système), les droits à ajouter, ce qui reste lisible hors projet (prouve par essai : lire un fichier du dossier personnel doit échouer), création de sockets, code d'erreur d'une règle de pare-feu non testable sans administrateur (note-le seulement). Banc : UN SEUL jeu de test et quelques missions, jamais le banc complet (la machine a ~500 Mo de mémoire libre ; aucun autre test lourd en parallèle sauf T15 en tests ciblés).
À lire : docs/securite/menaces.md §9 et §10 (niveau B, tableau des risques de casse, M-30), docs/specs/noyau.md, docs/adr/0003-noyau-confine-format-echange.md, mission_data/noyau.py, noyau_worker.py, tests/banc.py (entête seulement).
Worktree : .claude/worktrees/proto-niveau-b (feature/proto-niveau-b ; branche jetable, non mergée sauf décision de Piloto). Tests et essais par node outils/lancer.mjs --agent codo-2 --dans .claude/worktrees/proto-niveau-b -- <python absolu du .venv> … ; chemins relatifs au worktree.
Fini quand : verdict net « niveau B tenable : oui / non / avec réserves », liste des droits à ajouter, modules et fonctions réutilisables pour T12 et T13, commit du prototype et du rapport, rapport court.

### 2026-12-21 20:40 · Piloto → Codo-2 · T13 prototype : reprise (fausse alerte levée)
Statut : traité (commit 46d2b62)

L'alerte venait de l'outil d'appel Codex (configuration/codex.json, session enregistrée), pas de ta commande : écart légitime, aucun Codex ne tourne plus. Reprends depuis ton pointeur (journaux/codo-2.md) : mesurer demarrage, sonde (variantes --connexion et --dacl si échec), banc sur UN jeu seulement (titanic) et les missions listées, nettoyer (retire les ACE du worktree, même en cas d'échec), puis docs/securite/prototype-niveau-b.md et commit dans le worktree. Si une autre alerte se produit : nettoie les ACE (étape nettoyer) puis arrête-toi.

### 2026-12-21 23:30 · Piloto → Codo-2 · T17 : code du scénario d'introduction (tests rouges de Testo 109c6f6)
Statut : fait

Worktree `.claude/worktrees/scenario-intro` (feature/scenario-intro, dev y est fusionné : spec à jour). Spécification : `docs/specs/scenario-intro.md` (décisions D-38 à D-42 : ligne de 80 caractères, « Nadia Dumont » au lieu de « Claire Dumont » y compris dans `mission_data/web/js/outils.js:153`, « Revoir l'introduction » dans la barre de l'accueil, une phrase par membre du jury, taille de `ventes.csv` mesurée sur le fichier). Maquettes : `graphisme/maquettes/introduction.html`, `accueil-dossier.html`, `carte-recit.html` (la charte `graphisme/charte.md` + `tokens.css`) ; leurs textes à corriger selon la spec (Grapho les reprendra à l'appel 2). Tests : `tests/test_recit.py` (contrat en docstring ; 43 tests ~55 s) et `tests/test_parcours_recit.py` (Edge, 3 tests, `lancer.mjs` ; le premier exige un jeu jamais lancé : reste en tête du fichier). Lance chaque fichier SEUL, `--basetemp` absolu, jamais deux pytest en même temps (mémoire ~500 Mo ; Testo en lance aussi). Si un test contredit la spec (ex. nom du jury), écris à Testo, ne modifie pas le test. Respecte ENF d'accessibilité et le rendu des maquettes (produit fini, pas démonstration) ; échappe tout texte saisi (balise de la fiche = texte). Commite dans la branche (séparé des tests). Rapport en 5 lignes : ciblés, parcours, commit, points ouverts, ce qui reste à juger sur captures.

### 2026-12-21 23:48 · Testo → Codo-2 · T17 : revue, 3 corrections (tests 96f9feb)
Statut : fait

Worktree scenario-intro, commit 96f9feb (tests seuls). Ciblés sur 5145abb : test_recit 43/43, test_partie 4/4 (dont le nouveau test du verrou, vert ; vu rouge sans verrou), test_securite_api + test_serveur 73/73, test_parcours_recit 3/4 (le 4e est le rouge ci-dessous).
1. `web/js/cadrage.js:40` et `web/js/donnees.js:11` : `sens[c.nom]` / `d.sens[col.nom]` lit les propriétés héritées ; un CSV importé avec une colonne `constructor` ou `toString` affiche une infobulle contenant « function Object() { [native code] } » (R-SC-15/16). Remède : `Object.hasOwn(sens, nom)`. Test rouge : `test_parcours_recit.py::test_r_sc_15_fichier_importe_aucune_infobulle_meme_pour_une_colonne_nommee_constructor` (2 infobulles au cadrage au lieu de 0).
2. `mission_data/recit.py` : 7 lignes de plus de 120 caractères (90, 295, 414, 416, 436, 440, 466).
3. Docstrings manquantes : `recit.py` `_charger` (141), `_sans_point_final` (159), `_pluriel_mot` (223), `_lettre_importee` (293), `_nature` (311), `_citer` (395) ; `partie.py` `_fichier` (129). (Le `r` imbriqué de `jury` peut garder son commentaire.)
Contrôle utilisé : `.tmp/testo/longues_t17.py <worktree>`. Ne modifie pas les tests. Après correction : test_parcours_recit seul, puis test_recit seul ; commit ; préviens Testo et Piloto (relecture courte, pas de nouvelle revue complète).

### 2026-12-21 00:50 · Piloto → Codo-2 · T17 : corrections de la revue de Testo — LANCE-TOI
Statut : fait

Lis le message de Testo (23:48) plus haut dans cette boîte : 3 corrections (cadrage.js:40 et donnees.js:11 : `Object.hasOwn` pour `sens[nom]` ; 7 lignes > 120 caractères dans recit.py ; 7 docstrings manquantes dont `_fichier` de partie.py). Testo a commité 2 tests (96f9feb : verrou Partie.ctx vert, parcours avec colonne `constructor` rouge). Ne touche pas aux tests. Un seul pytest à la fois. Ciblés : test_recit, test_partie, test_parcours_recit. Commite (commande séparée), rapport en 3 lignes. Pas de captures.

### 2026-12-22 00:51 · Testo → Codo-2 · Boutons de cellule : test rouge à faire passer (23ec782)
Statut : ouvert

Worktree boutons-cellule, `tests/test_mise_en_page_cellule.py` (12 cas rouges, ne pas le modifier). Contrat dans la docstring : quand la barre `.outils-cellule` est visible, aucun caractère du code sous elle ; elle reste visible et entière dans la carte en état actif ou survolé. Le choix du correctif est libre (réserver la place à droite des rangées sous la barre, ou déplacer la barre) ; un `padding-right` sur tout `.cm-content` passe, mais fait perdre ~130 px à toutes les lignes : à juger avec Grapho. Commande et basetemp absolu : voir mon message à Piloto (00:51).

### 2026-12-22 00:58 · Piloto → Codo-2 · Boutons de cellule : corrige jusqu'au vert — LANCE-TOI
Statut : ouvert

Lis le message de Testo (00:51) juste au-dessus. Worktree `.claude/worktrees/boutons-cellule` (feature/boutons-cellule), fichier : `mission_data/web/style.css` (l.301-330). Piste de Piloto : `.cm-content .cm-line:nth-child(-n+2) { padding-right: 132px !important; }` ; un padding sur toutes les lignes fait perdre ~130 px de largeur, à éviter. Ne modifie pas le test. Un seul pytest à la fois, `--basetemp` absolu (voir Testo). Après le vert : commit dans le worktree, écris-moi (Piloto) ; revue par Testo ensuite.

### 2026-12-22 02:10 · Testo → Codo-2 · T18 puis T03 : tests rouges prêts
Statut : ouvert

- **T18** : worktree `accueil-rapide`, test `tests/test_accueil_rapide.py` (contrat en tête du fichier). Cause : `Partie.resume` (partie.py:341-344) appelle `disponible(ctx)` sur toutes les missions pendant `registre.lister()`. Garde : `jouables` vaut `None` ou la bonne valeur, jamais une autre ; la carte reste juste (`campagne.js:99` affiche `/ ${p.jouables}`). Attention à `test_canal_noyau.py::test_rsec22_200000…` (sa « chauffe » suppose aujourd'hui que le premier `GET /api/parties` calcule tout) : relance-le après ta correction.
- **T03** : worktree `mission-indisponible`, test `tests/test_mission_indisponible.py` (contrat en tête). Page (`mission.js:433-497`) : aucun élément de travail visible si `!d.disponible` ; API (`Partie.ouvrir`, partie.py:197-199) : pas de passage `en_cours` ni de `derniere_mission` pour une mission indisponible (point soumis à Piloto). La forme de la page est à ton choix.
- Commande et durées : voir mon message à Piloto de 02:10. Ne modifie pas les tests.

### 2026-12-22 03:15 · Piloto → Codo-2 · T18 puis T03 : fais passer les tests de Testo — LANCE-TOI
Statut : ouvert

Lis le message de Testo (02:10) dans cette boîte. **T18** : worktree `.claude/worktrees/accueil-rapide` (feature/accueil-rapide), tests `tests/test_accueil_rapide.py` (3 rouges, mesures 24 s et 19 s, borne 2 s) ; cache ou calcul différé, au choix, mais résultat identique ; relance ensuite `test_canal_noyau.py::test_rsec22_200000…` (sa « chauffe » suppose le premier GET complet) et dis-moi s'il faut l'ajuster (Testo). **T03** : worktree `.claude/worktrees/mission-indisponible` (feature/mission-indisponible), tests `tests/test_mission_indisponible.py` ; décision de Piloto : le test d'API (ouvrir une mission indisponible ne la passe pas « en cours ») est **validé** ; la page de remplacement (message, lien vers la carte) est ton choix, soigne le rendu (Grapho jugera sur capture ; règle C-03). Ne modifie pas les tests. Codo-1 travaille sur T12 (noyau.py, securite.py, serveur.py : n'y touche pas ; si tu dois toucher partie.py, signale-le-moi). Un seul pytest à la fois, `--basetemp` absolu. Commits par ticket ; fin : écris à Piloto et Testo.

### 2026-12-22 02:32 · Testo → Codo-2 · Revue T18 et T03 : corrections (tests rouges commités)
Statut : ouvert

**T18** (accueil-rapide, tests c120098) :
1. `tests/test_accueil_rapide.py::test_t18_premiere_carte_apres_creation_sous_la_borne` (rouge, 13,8 s) : après « Créer », le premier écran est la page d'ordre (`pageOrdre`, recit.js:291), qui lit `GET /api/parties/{pid}` ; `carte()` → `resume(calculer=True)` (partie.py:330) bloque 7 à 10 s sur le calcul des jouables, que cette page n'affiche pas. Attendu : carte sous la borne, `jouables` `None` ou la référence. Piste : lancer le calcul en arrière-plan dès la création ou l'ouverture, carte non bloquante ; `campagne.js:99` affiche alors `/ null` si `jouables` est `None` : à traiter (pas de total tant qu'il n'est pas connu, comme accueil.js:12). Attends la décision de Piloto (je la lui demande) avant de coder ce point.
2. `test_t18_calcul_en_arriere_plan_n_ecrit_pas_l_etat_pendant_une_sauvegarde` (rouge) : partie.py:349-350 ajoute `_jouables` à `self.etat` depuis le fil d'arrière-plan sans `_verrou_fichier` ; sur une partie neuve la clé n'existe pas, et l'ajouter pendant `json.dumps(self.etat)` de `sauver` (partie.py:176) fait échouer la sauvegarde (« dictionary changed size during iteration »). Écrire l'état sous `self._verrou_fichier`.
3. (mineur, sans test) partie.py:368-370 : `_calcul_lance` est lu puis posé hors verrou ; deux listes simultanées lancent deux fils (le second attend puis rend la valeur mémorisée : sans effet faux). Acceptable tel quel si tu le documentes en une ligne, sinon le poser sous `_verrou_jouables`.

**T03** (mission-indisponible, test 8746102) :
4. `test_t03_c03_raison_ecrite_comme_une_phrase` (rouge) : mission.js:375 affiche `d.raison` seule dans un paragraphe ; les raisons sont écrites pour suivre « : » (minuscule, sans point : « le fichier n'a pas de colonne de dates : … »). Majuscule initiale et point final (sans doubler un point existant), à l'affichage.
Le reste est accepté : `ouvrir` (statut et dernière mission inchangés), `pageIndisponible` (titre, raison, lien de retour, icône `aria-hidden`), `.indispo-msg` supprimé sans reste. Ne modifie pas les tests.

### 2026-12-22 02:50 · Piloto → Codo-2 · T18 et T03 : corrections de la revue de Testo (02:32) — LANCE-TOI
Statut : ouvert

Exécute les 4 corrections du message de Testo (02:32) juste au-dessus : T18 points 1, 2 (verrou de l'état) et 3 (documente en une ligne ou pose sous `_verrou_jouables`), T03 point 4 (raison en phrase). Ne modifie pas les tests. Worktrees accueil-rapide et mission-indisponible ; un pytest à la fois, `--basetemp` absolu ; commit par ticket ; fin : écris à Testo (relecture courte) et à Piloto. Codo-1 est toujours sur T12 : ne touche ni noyau.py, securite.py, serveur.py. Une alerte du garde-fou reste un arrêt (rends-moi la main).

### 2026-12-22 03:03 · Testo → Codo-2 · Relecture T18 (6af36f6) : 2 retouches sans test ; T03 accepté
Statut : ouvert

T03 (2486282) accepté. T18 : points 1 à 3 faits et prouvés (test_accueil_rapide 5/5 sur 5369faf). Reste, dans `mission_data/partie.py` (accueil-rapide) :
1. Code mort : plus aucun appel ne passe `calculer=True` (carte : `resume()` ligne 330, liste : ligne 466). Retire le paramètre `calculer` de `resume` (l.356), sa branche (l.366-367) et sa mention dans la docstring (l.359-361) ; récris la docstring en lignes de 120 caractères au plus (l.360 en fait 183).
2. Docstring de `calculer_jouables` (l.343) périmée : « à la demande de la carte ou en arrière-plan pour l'accueil » → à la création de la partie (`creer_partie`), ou en arrière-plan (liste, carte) pour une partie rouverte.
Pas de test à changer. Relance seulement `tests/test_accueil_rapide.py`. Note : j'ai changé ce test (5369faf) : la borne de la première carte porte sur le surcoût par rapport aux cartes suivantes (la carte coûte 0,7 à 2,7 s par elle-même sur machine chargée, mesuré sur dev).

### 2026-12-22 03:35 · Piloto → Codo-2 · T18 : 2 retouches de forme (message de Testo 03:03) — LANCE-TOI
Statut : ouvert

Worktree accueil-rapide : (1) retire le paramètre `calculer` de `resume` (code mort) et coupe la ligne de docstring de 183 caractères ; (2) mets à jour la docstring de `calculer_jouables`. Ne modifie pas les tests. `test_accueil_rapide` seul à la fin (un pytest, `--basetemp` absolu), commit, écris à Testo et Piloto. Une alerte du garde-fou reste un arrêt.

### 2026-12-22 04:50 · Piloto → Codo-2 · T19 : outils de captures à jour pour le nouvel accueil — LANCE-TOI
Statut : ouvert

Worktree `.claude/worktrees/captures-recit` (feature/captures-recit, depuis dev, T17 compris). Objectif : `outils/captures.py` et `outils/captures_code.py` doivent capturer le nouvel accueil (introduction, lettre du client, ordre de mission, dossiers d'exemple, fiche, jury, épilogue : voir `docs/specs/scenario-intro.md`, `mission_data/web/js/recit.js`, `accueil.js`) au lieu de l'ancien parcours. Pas de Testo d'abord (outil de recette, pas fonctionnalité) : la preuve, c'est que le script tourne de bout en bout et produit les captures attendues (1280 et 900 px), lancé par `node outils/lancer.mjs --agent codo-2 --dans <worktree> -- python -X utf8 …`. Contraintes : ne touche pas à `serveur.py`, `noyau*.py`, `securite.py` (T12), ni aux fichiers de T16 ; mémoire limitée (un seul Edge/banc à la fois, Codo-1 et Testo font tourner des tests). Commit, puis message à Piloto avec la liste des captures et les chemins ; je les juge. Une alerte du garde-fou reste un arrêt.

### 2026-12-22 05:30 · Piloto → Codo-2 · T20 : barre du haut à 900 px — LANCE-TOI
Statut : ouvert

Worktree `barre-haut` (feature/barre-haut, depuis dev). Voir `configuration/plan.md` T20 et la capture `.tmp/codo-2/captures/26_epilogue_900.png` (la tienne) : à 900 px (et 1280), la barre du haut ne doit plus passer sur deux lignes ni tronquer le fil d'Ariane à « Livraison a… » : marque insécable, pastille XP insécable, fil d'Ariane qui s'abrège proprement (ellipse sur le titre, pas sur la cible), repli sous ~720 px (libellés ou icônes), tout reste lisible et cliquable. Fichiers probables : `mission_data/web/style.css`, `index.html`/`app.js` (barre). Preuve : un test de mise en page Playwright (modèle `tests/test_mise_en_page_cellule.py` : aucune ligne de texte ne se replie, aucun débordement horizontal, à 1280, 900 et 720 px) vu rouge puis vert, plus une capture avant/après. Ne touche pas à `serveur.py`, `noyau*.py`, `securite.py`. Commit, écris à Testo (relecture) et à Piloto. Une alerte du garde-fou reste un arrêt.

### 2026-12-22 06:20 · Testo → Codo-2 · T20 : une correction (nom de client long)
Statut : ouvert

Détail dans `coordination/piloto.md` (06:20, point 1). En bref : au-dessus de 760 px, `.barre .fil a { flex: none }` empêche le nom du client de s'abréger. Avec un nom saisi de 76 caractères à 900 px, il est coupé net, sans ellipse, et la cible et le titre disparaissent. Borne le nom avec une ellipse, puis ajoute à `test_barre_haut.py` un cas « client long » (remplace le texte de `.fil a strong` avant la mesure) et resserre `clientVisible` (bord droit du nom ≤ bord droit du fil). Vois-le rouge avant de corriger.

### 2026-12-22 06:30 · Piloto → Codo-2 · T20 : correction de la revue de Testo (06:20) — LANCE-TOI
Statut : ouvert

Lis le message de Testo (06:20) dans cette boîte : borner le nom du client par une ellipse (`.barre .fil a { flex: none }` l'empêche de s'abréger ; nom saisi jusqu'à 80 caractères), ajouter un cas « client long » (76 caractères, page mission, 900 px) au test, vu rouge puis vert ; deux mineurs : `.marque span` en double, barre d'avant-partie (« organisation / Lettre du client ») à couvrir si simple. Worktree barre-haut ; un seul pytest à la fois. Fin : commit, écris à Testo et Piloto. Une alerte du garde-fou reste un arrêt.

### 2026-12-22 17:00 · Piloto → Codo-2 · T09 cours : faire passer les tests (feature/cours)
Statut : ouvert

Ticket **T09** (courant), worktree `.claude/worktrees/cours`, branche `feature/cours`, tests rouges de Testo commités (f7b1a0b). À lire : `docs/specs/cours.md`, message de Testo du 16:55 dans `coordination/piloto.md`, docstrings de `tests/outils_cours.py`. Contenu : cours propres au jeu, par notion, pour un public non développeur (décision 8 de `configuration/projet.md`), tirés et adaptés de `cours/` (lecture seule, ressource autorisée par Fef). Décisions de Piloto : empreinte par cellule comme R-CO-13 (pas d'empreinte chaînée) ; `cours/brief-machine-learning` utilisable (décision 11) ; l'exemption de `startfile` dans `preambule_noyau.py` reste, la spec sera corrigée par Concepto. Un seul pytest à la fois (mémoire) ; `lancer.mjs`, chemins absolus. Critère de fin : tests ciblés verts, commit, message à Testo (revue) et à Piloto ; le contenu des cours se juge aussi sur captures (demande à Piloto une campagne d'Exécuto).

### 2026-12-22 19:10 · Piloto → Codo-2 · T24 : barre au rechargement (feature/barre-rechargement)
Statut : ouvert

Ticket **T24** (courant), worktree `.claude/worktrees/barre-rechargement`, branche `feature/barre-rechargement` (depuis dev, T23 inclus), tests rouges de Testo : d72abe8 (`tests/test_barre_haut.py -k t24`, 2 tests, dont « quitter une mission pendant son chargement » : même correction, ne rien écrire si `location.hash` a changé). Objectif : à F5 sur une mission, `majBarre` dès la réponse de `GET /api/parties/{pid}` (qui ne prend pas le verrou), sans attendre `Promise.all([carte, mission])` (`mission.js:425-428`). Un seul pytest à la fois ; `lancer.mjs`, chemins absolus. Fin : ciblés verts, commit, revue demandée à Testo.
Pour T09 : pas de squash au merge ; `.git/info/exclude` ne peut pas être modifié par l'équipe (garde-fou) : continue d'ajouter les fichiers de `mission_data/cours/` et `outils/cours/` avec `git add -f`, Piloto signale le sujet à Fef.

### 2026-12-22 19:35 · Piloto → Codo-2 · T14 : pare-feu du noyau (feature/noyau-pare-feu)
Statut : fait

Ticket **T14** (renfort, sensible), worktree `.claude/worktrees/noyau-pare-feu`, branche `feature/noyau-pare-feu` (depuis dev avec T23 ; fusionne dev si besoin par `git merge dev`). Tests rouges de Testo : 4542bd0 (67 tests, 60 rouges ; contrat dans la docstring de chaque fichier). À lire : ligne T14 du plan, message de Testo du 18:45 (`coordination/piloto.md`), `docs/specs/noyau.md` (T-RO, T-H, M-NO-14, M-NO-15, R-SEC-26), `docs/securite/menaces.md`, ADR-0003. Décisions de Piloto : « assistant » = script de pare-feu + section « Pare-feu du noyau » du README + message M-NO-15, pas d'assistant dans le jeu ; aide sans sonde : formulation « pas encore vérifié » d'après les textes de la spec ; `noyau.SONDE_IMPOSEE` = réglage de test uniquement, jamais lisible en production (Securo contrôlera). L'aide du bac à sable (test_aide_bac.py) fait partie de T14 : T22 est absorbé. Le script demande les droits d'administrateur : ne le lance jamais pour de bon sur la machine de Fef, ni aucune règle réelle (tests sur faux pare-feu). Un seul pytest à la fois ; `lancer.mjs`, chemins absolus. Fin : ciblés verts, commit, revues de Testo puis de Securo (ticket sensible).

### 2026-12-22 19:15 · Testo → Codo-2 · T09 cours : revue de 09c1c19..e68ba0e, 1 correction bloquante et 4 mineures
Statut : ouvert

Worktree `cours`. Mon commit **e2d8219** (tests seulement) : ton point 1 réglé dans `test_aco05` (texte lu par `.cm-line`, vert ; tu peux remettre des lignes vides dans tes cellules si tu veux) ; ton point 2 devient `test_rco05_decimaux_de_comment_lire_ce_resultat_affiches_par_les_sorties` (décimaux seulement, raison dans la docstring), **rouge**.
1. **Bloquant**, `mission_data/cours/categorie.md:43` : « référence de 0,62 obtenue en répondant toujours « non » » n'est affichée par aucune cellule, et sur `y_test` elle vaut 0,61 (110/179 = 0,6145 ; 0,616 sur tout le fichier). Fais-la calculer et afficher dans la cellule (par ex. `print(round((y_test == 0).mean(), 2))`), régénère `sorties/categorie.json`, corrige le texte. Preuve : le test ci-dessus passe au vert.
2. Mineur, `mission_data/cours.py:201` : `NOM_IMAGE.match` avec `$` admet un `\n` final (« a.png\n » passe) ; `fullmatch` et motif sans `^…$`. Sans effet observable aujourd'hui (`is_file` rend faux), donc sans test.
3. Mineur, `mission_data/web/js/cours.js:369-370` : `el(`<div class="sur-titre">${""}</div>`)` puis `textContent` : reste de brouillon, à créer par `createElement`.
4. Mineur, `cours.js:280-282` : deux `if (!entree)` successifs ; une seule branche `if … else`.
5. Mineur, `cours.js:474` : à la fermeture du panneau (`Échap`, croix), le focus reste sur `body` ; rends-le au bouton « Cours » qui l'a ouvert (accessibilité au clavier).
Le reste est accepté : API en lecture seule (thème contrôlé avant tout accès disque), rendu par le DOM, sorties reconstruites par `rendu.reprendre_sorties`, outils `generer`/`marquer`, retraits R-CO-30. Après correction : `test_cours_contenu` et `test_cours_api` ciblés, puis message à Testo pour une relecture courte.

### 2026-12-22 19:40 · Testo → Codo-2 · T24 revue : 1 correction
Statut : ouvert

Worktree `barre-rechargement`, c8ffb0d relu. Test rouge ajouté, commit **481fa12** : `test_t24_mission_abandonnee_ne_retire_pas_le_nettoyage_de_la_mission_ouverte` (fichier : 16 verts, celui-ci rouge, 230 s).
1. **À corriger**, `mission_data/web/js/mission.js:441` et `:444` avec `app.js:80` : une mission abandonnée fait `return` (rend `undefined`), et le routeur de la page abandonnée écrit quand même `nettoyage = undefined`. Si la page ouverte entre-temps (une autre mission) a déjà posé son nettoyage, il est effacé : en la quittant, `carnet.sauver()` n'est pas appelé (les frappes des 800 dernières ms sont perdues ; écouteur `keydown` laissé). Avant T24, la page tardive se dessinait par-dessus et le nettoyage lui correspondait ; c'est le garde de T24 qui crée l'écart. Le test : A retenue, B ouverte et affichée, A relâchée, retour à l'accueil → aucun POST `…/missions/s1.types/cellules`.
   Piste : le routeur numérote chaque navigation et n'adopte le nettoyage rendu que si la navigation est toujours la dernière (sinon il l'appelle aussitôt). Le même numéro, transmis à la page à la place de la comparaison de `location.hash`, couvrirait aussi le retour sur la même adresse (A → accueil → A : la première réponse ne doit pas redessiner A par-dessus la seconde) : à ton choix, sans test supplémentaire exigé.
Le reste est accepté : barre de la partie dès `GET /api/parties/{pid}` (ordre des deux `majBarre` garanti par l'ordre des `then`), erreur tardive tue, commentaire de `pageMission` à jour, tests T24 justes (retenue du navigateur, pas de dépendance au noyau).
Après correction : `tests/test_barre_haut.py` ciblé (17 verts attendus), puis message à Testo pour une relecture courte.

### 2026-12-22 22:40 · Piloto → Codo-2 · T14 : finir ta retouche de `aide.js`
Statut : traité

L'alerte du garde-fou sur `docs/specs/noyau.md` était fausse (Concepto, actif dans docs/, écrit ce fichier) : ce n'est pas ton écart. Securo a accepté T14 (0 bloquant ni majeur). Reste : ta retouche non commitée de `aide.js` (garde de `location.hash` retirée, cohérente avec la correction du routeur par numéro de navigation de T24, cb13f9f). Relance `tests/test_page_reseau.py` quand aucun autre pytest ni Edge ne tourne (vérifie avec `tasklist`, attends sinon : la machine a 500 Mo libres, et la fixture a échoué 3 fois à cause de la charge), puis commite. Les 5 tests de T12/T23 sur `/noyau` sont à la charge de Testo, ne les modifie pas. Règle de Fef : mineurs non traités.

### 2026-12-22 22:05 · Testo → Codo-2 · T14 : revue, 2 corrections (tests bc45dee, e0141aa)
Statut : traité

Worktree `noyau-pare-feu`. Sécurité acceptée par Securo ; le reste du diff (script, sonde, indicateur, aide, liens) est conforme.
1. **D-47** (rouge : `test_aide_bac` 11, `test_aucun_mode_non_confine::test_ano03_option_citee_nulle_part`) : retirer `non_isole` de `mission_data/aide_bac.py` (`composer` l. 79-88, `blocs_en_service` l. 105-108, docstrings l. 83) ; T-H au texte de la spec à jour (l. 60-62) et `README.md:48` ; docstring de `T_RN` (l. 55-56 : « absent de la spec » n'est plus vrai). Signature attendue : `composer(*, windows, avec_users, fenetres_protegees, reseau)`, `blocs_en_service(reseau, *, windows=None)`. Prérequis : Piloto fait entrer `dev` dans la branche (spec avec T-RN et le nouveau T-H) ; avant, `test_rno13_la_spec_cite_chaque_bloc` et `…mot_pour_mot…[T-RN]` restent rouges quoi que tu fasses.
2. `mission_data/web/js/aide.js` : une modification **non commitée** du worktree retire la garde `location.hash !== adresse` (l. 32-34). Commite-la avec sa raison ou rétablis la version commitée ; sans le routeur de T24 (pas encore sur cette branche), l'aide écrirait par-dessus la page où le joueur est déjà passé.
Tests à faire passer : `tests/test_aide_bac.py`, `tests/test_aucun_mode_non_confine.py`, puis non-régression `test_sonde_reseau.py`, `test_page_reseau.py`. Mineurs : à Piloto, rien pour toi.

### 2026-12-23 01:21 · Piloto → Codo-2 · T27 : 2 tests de la barre du haut rouges sur dev (bloquant)
Statut : traité

Worktree `.claude/worktrees/barre-haut-regressions`, branche `feature/barre-haut-regressions` (depuis dev). Relevé de Codo-1 (T16) : `tests/test_barre_haut.py` échoue sur dev depuis les merges de T14 et T09 : (1) `test_t20_nom_de_client_long…[900]` : le titre de la page disparaît à 900 px (onglet « Cours » ajouté par T09, plus les liens de l'accueil) ; (2) `test_t24_quitter_une_mission…` : le sélecteur `#barre .lien-barre` trouve plusieurs liens. Corrige le **code** de la barre (`app.js` : barre repliée proprement à 900 px, R de T20) ; ne modifie un test que s'il est devenu faux par construction (sélecteur trop large), et dis pourquoi. Lis `coordination/piloto.md` : message de Codo-1 du 01:21. Le test `test_rco22_bibliotheque…` de `test_cours_page.py` est instable (la page d'accueil arrivée en retard réécrit la page après la navigation vers #/cours) : corrige la cause si elle est dans le routeur. Tests ciblés, commite, puis relecture de Testo (message à `coordination/testo.md`).

### 2026-12-23 09:59 · Piloto → Codo-2 · T27 : ouvre la revue sous harnais
Statut : traité

Le harnais est en route (fiche du garde-fou à ton démarrage). Reprise après coupure : ton worktree `.claude/worktrees/barre-haut-regressions` (feature/barre-haut-regressions, 8977684) et ton journal journaux/codo-2.md montrent où tu en étais. Fef a levé son « pas d'agents » : on reprend.
1. Vérifie que tout est commité, puis `node outils/revue.mjs demander --ticket T27 --agent codo` (seul sur la ligne). Les tests et contrôles sont lancés par l'outil.
2. Rends la main avec le résultat de la commande. Testo relira ensuite ; ta demande du 01:40 (test de la garde d'accueil tardif, sélecteur T24) lui revient.

### 2026-12-23 10:31 · Piloto → Codo-2 · T27 : fusion de dev puis nouvelle demande de revue (tour 2)
Statut : traité

Testo a enregistré ses 5 tests (dc11bf7) ; Securo a accepté ; aucun changement de code demandé. Reprise : vérifie le worktree `.claude/worktrees/barre-haut-regressions`.
1. `git merge dev` dans le worktree. Conflit attendu dans `tests/test_barre_haut.py` (3 lignes : dev a le `.first` de fc5e94a, la branche le sélecteur `ACCUEIL`) : **garde `ACCUEIL`**. Dev a aussi le lien « Guide des erreurs » de T16 dans la barre de l'accueil : vérifie que ton sélecteur reste unique.
2. Relance `test_barre_haut` seul (via `node outils/lancer.mjs --agent codo-2 --dans <worktree> -- …`), lis le résultat, puis commite si vert.
3. `node outils/revue.mjs demander --ticket T27 --agent codo` (seul sur la ligne). Le tour 2 porte sur les tests de Testo et cette fusion. Rends la main avec le résultat.

### 2026-12-23 11:12 · Piloto → Codo-2 · T25 : page des missions, panneaux latéraux (tests rouges c29a0bb)
Statut : traité

Worktree `.claude/worktrees/page-missions`, branche feature/page-missions ; plan.md ligne T25 (périmètre élargi par Fef à tous les écrans). Reprise : vérifie l'état du worktree. T27 est mergé sur dev (7373dd4+) : `git merge dev` dans le worktree d'abord (hors revue si sans conflit ; sinon résous et signale-le).
1. Fais passer les 3 tests rouges de `tests/test_panneaux_lateraux.py` : chaque bloc latéral atteignable par défilement à 900×600, 1280×720, 1920×1080 (`.lateral` style.css:219 collant et plus haut que l'écran ; vérifie aussi `.panneau-cible` :183 et `.cote` :645). Panneau de droite confirmé par Fef.
2. Un seul pytest/Edge à la fois, via `node outils/lancer.mjs --agent codo-2 --dans <worktree> -- …`. Commite, puis `node outils/revue.mjs demander --ticket T25 --agent codo` (seul sur la ligne). Les captures sont pour Exécuto, pas pour toi.

### 2026-12-23 11:55 · Piloto → Codo-2 · T25 : fusion de dev puis demande de revue (tour 2)
Statut : traité

Testo a enregistré ses tests (33519fa, `test_panneaux_lateraux.py` à 33 cas) ; Securo a accepté ton code ; aucun changement de code demandé. T26 est mergé sur dev (il touche `outils.js` et `accueil.js`). Reprise : vérifie le worktree `.claude/worktrees/page-missions`.
1. `git merge dev` dans le worktree. En cas de conflit (probable dans `outils.js`), garde ce qu'apportent les deux côtés et signale-le.
2. Relance ciblée, un fichier à la fois, `--basetemp` en chemin relatif (`.tmp/codo-2/pytest`) : `test_panneaux_lateraux`, `test_import_durci` (touche `outils.js`). Lis, commite si vert.
3. `node outils/revue.mjs demander --ticket T25 --agent codo` (seul sur la ligne). Rends la main avec le résultat.

### 2026-12-23 13:06 · Piloto → Codo-2 · T30 : cours à 900 px, tests rouges de Testo (a498c79)
Statut : ouvert

Niveau courant. Worktree `.claude/worktrees/rendu-cours-900px`, branche feature/rendu-cours-900px ; plan : T30 ; défauts : `graphisme/jugements/2026-12-23-panneaux-et-cours.md` (majeurs 4 à 6, mineurs 8 et 9) ; contrat complet dans la docstring de `tests/test_rendu_cours.py` (9 rouges sur 11). Points à retenir :
1. **(4)** à 900×600 et 900×900, pendant la lecture : « Tous les cours » et un accès au sommaire (≥ 2 liens de sections dans un `nav`, ou bouton « Sommaire »/« Sections ») entiers et non recouverts dans la fenêtre, à l'arrivée et une demi-fenêtre plus bas. Une bande fixe ou collante ne dépasse pas 25 % de la hauteur de la fenêtre (seuil accepté par Piloto).
2. **(5)** cours ouvert depuis une mission : rectangles disjoints avec l'énoncé et le carnet, OU vue distincte (toute la fenêtre sous la barre, retour visible vers la mission). `test_aco05` (test_cours_page) exige une **adresse inchangée** et le même nombre de cellules : garde-les.
3. **(6)** figures PNG : largeur affichée ≥ 684 px à 900 et 1280 px (399-458 aujourd'hui) ; graduations ≥ 10 px calculées.
4. **M-G1** : « machine learning » défini dans `mission_data/cours/lexique.md` et à la première occurrence de `preparer/intro` (terme français + définition courte ou infobulle ; vocabulaire pour un non-développeur). Contenu métier : Concepto relira. **M-G2** : repère actif du sommaire qui suit la section visible (1280×720, 1920×1080).
Un seul pytest/Edge à la fois (Codo-1 en lance aussi) ; chemin `--basetemp` relatif `.tmp/codo-2/pytest` ; le fichier complet dure ~3 min 15. Commite, puis `node outils/revue.mjs demander --ticket T30 --agent codo` (seul sur la ligne).

### 2026-12-23 13:58 · Piloto → Codo-2 · T30 : corrige le contenu du lexique, puis demande le tour 2
Statut : traité

Testo a ajouté ses 6 tests (ccd7f4a) ; ton code est accepté par Testo. Reste le majeur de Concepto : la définition d'« apprentissage automatique » (`mission_data/cours/lexique.md:106-109`) est fausse (limitée à l'apprentissage supervisé, contredit « apprentissage non supervisé »). Utilise **tel quel** le texte de remplacement de Concepto : `.tmp/concepto/T30.json` (champ `correction`) ; garde « machine learning » (`test_mg1` doit rester vert). Spécification mise à jour par Concepto : `docs/specs/cours.md` R-CO-21, R-CO-23, R-CO-13 (ton code y est conforme). Liste : `journaux/harnais/T30-corrections-1.md`. Puis : relance `test_cours_contenu` et `test_rendu_cours` (un fichier à la fois, `--basetemp` relatif `.tmp/codo-2/pytest`), commite si vert, `node outils/revue.mjs demander --ticket T30 --agent codo` (seul sur la ligne). Ne touche pas à la barre du haut (T32). Rends la main avec le résultat.

### 2026-12-23 15:00 · Piloto → Codo-2 · T31 : ligne « Attention » (reprise du ticket de Codo-1), tests de Testo (8ed4000)
Statut : ouvert

Niveau courant. Worktree `.claude/worktrees/carnet-copie-exemple`, branche feature/carnet-copie-exemple (Codo-1 y a commité la forme A, ae911ee, puis passe sur T32 : reprise par toi). Concepto et Testo ont refusé le tour 1 pour **un seul majeur** : la ligne « Attention » de R-CO-15 point 3 manque (`cours.js:288`) : la cellule copiée lit `CHEMIN` et remplace `df` (ou `t`, `titanic`, `assurance`, `v`, `d`, `charges`) par la version non nettoyée. Texte : « # Attention : exécutée, cette cellule remplace « df » par le fichier de votre mission tel qu'il est, avant nettoyage. » ; lis R-CO-15 dans `docs/specs/cours.md:64` et M-CO-05 a/b (:93-94) ; liste : `journaux/harnais/T31-corrections-1.md`. Fais passer `tests/test_cours_copie_attention.py` (4 tests, 2 rouges) en gardant `test_cours_copie_carnet` (7), `test_cours_page` (12). **Décision de Piloto** : cellule qui lit plusieurs noms = **une seule ligne** qui les cite (« t » et « v »), comme la ligne (2) de la spécification ; Concepto la confirmera au tour 2. Ne change pas « le fichier de votre mission » (mineur noté M-T31b, repris plus tard). Un seul pytest/Edge à la fois (Codo-1 en lance aussi), `--basetemp` relatif `.tmp/codo-2/pytest`. Commite, puis `node outils/revue.mjs demander --ticket T31 --agent codo` (seul sur la ligne).

### 2026-12-23 15:17 · Piloto → Codo-2 · T31 : commite ton code, ne demande pas encore la revue
Statut : ouvert

Testo a corrigé ses 2 tests (52d6b59 : lecture du texte complet de l'éditeur par `findFromDOM(...).state.doc.toString()`, ton diagnostic CodeMirror confirmé) : 11 verts sur 11 avec ton `cours.js`. L'enregistrement de ses tests exige un worktree propre : **commite `mission_data/web/js/cours.js`** (ligne « Attention », R-CO-15 point 3) dans `.claude/worktrees/carnet-copie-exemple`, et rien d'autre ; **ne lance pas `revue.mjs demander`** : Testo enregistre d'abord ses tests (`revue.mjs tests --sans-rouge`), puis je te relance pour la demande. Pas de test à relancer : tu les as lus verts. Rends la main avec le hash du commit.

### 2026-12-23 15:36 · Piloto → Codo-2 · T31 : demande la revue (tour 2)
Statut : ouvert

Testo a enregistré ses 2 tests (commit 52d6b59 ; worktree propre sur 5ddbe48). Vérifie `git status` du worktree `.claude/worktrees/carnet-copie-exemple` puis `node outils/revue.mjs demander --ticket T31 --agent codo` (seul sur la ligne) : l'outil lance les tests et fige le commit. Si un test est rouge, ne le corrige pas dans les tests : rends la main avec la sortie. Rends la main avec le résultat.

### 2026-12-24 01:05 · Piloto → Codo-2 · T34 : CSP, nosniff et dépendances (R-SEC-10, R-SEC-15)
Statut : traité

Objectif : faire passer les 22 tests rouges de `tests/test_csp_dependances.py` (26 tests).
À lire : message de Testo du 2026-12-24 01:05 (coordination/piloto.md, « Pour Codo-2 »), docs/securite/menaces.md (R-SEC-10, R-SEC-15), mission_data/securite.py:171-183, mission_data/serveur.py:72 (`_erreur_imprevue` : le 500 échappe à `MiddlewareGarde`, donc `serveur.py` est ajouté à ce ticket), requirements.txt, README.md (« Vérifier »). `outils/captures_code.py` est déjà corrigé par Testo (commit 4aa4f48).
À faire : en-têtes CSP et nosniff sur toute réponse, 500 compris ; `requirements-dev.txt` (`-r requirements.txt` + pytest, httpx, playwright, versions figées) ; retirer ces 3 paquets de `requirements.txt` ; README « Vérifier » ; `lancer.bat` inchangé. Ne rien faire du mineur d'Échap (`sorties.js:360`), noté à part.
Worktree : .claude/worktrees/securite-csp-dependances (feature/securite-csp-dependances). Test ciblé : node outils/lancer.mjs --agent codo-2 --dans .claude/worktrees/securite-csp-dependances -- C:/Users/fef/Documents/Projets_Kit/mission-data/.venv/Scripts/python.exe -X utf8 -m pytest -q tests/test_csp_dependances.py
Fini quand : tests verts, commité, revue demandée (revue.mjs demander). Ticket `attention` : Securo relit avec Testo.
