# Boîte de Securo

Messages adressés à Securo. Format : `coordination/PROTOCOLE.md`.

### 2026-12-21 18:00 · Piloto → Securo · T01 analyse des menaces de l'existant
Statut : fait

Objectif : analyse des menaces dans docs/securite/menaces.md, exigences R-SEC (niveau complet).
À lire : docs/adoption.md §5, mission_data/serveur.py, noyau.py, noyau_worker.py, donnees.py.
Contexte : application locale 127.0.0.1:8765 ; Fef a décidé de la rendre exploitable (API sans contrôle Origin/Host, /api/analyser lit tout chemin, import sans limite).
Branche : aucune (docs/ seulement ; je commite). Fini quand : menaces.md écrit, chaque R-SEC avec gravité, rapport court.

### 2026-12-21 18:45 · Piloto → Securo · T11 révision : le noyau passe en bac à sable
Statut : fait

Décision de Fef (chat, 18:42) : « Le noyau est dans un bac à sable. Il sera isolé du reste du système. C'est plus sûr pour un jeu. » Elle remplace ton choix « noyau sans bac à sable, risque accepté » (menaces.md §7).
Objectif : réviser docs/securite/menaces.md (menaces d'exécution de code, exigences R-SEC, décisions §7) et proposer le mécanisme réaliste sous Windows 10 Home, en Python, sans administrateur ni dépendance lourde (jeton restreint, Job Object, AppContainer/faible intégrité, dossier de travail dédié, réseau coupé, lecture limitée aux données de la partie et aux bibliothèques, mémoire et temps bornés, pickle du noyau à revoir). Indique ce qui est réellement garanti et ce qui ne l'est pas, par plateforme (Linux/macOS : README promet-il d'autres systèmes ?).
À lire : docs/securite/menaces.md, mission_data/noyau.py, noyau_worker.py, docs/stack.md.
Fini quand : menaces.md révisé, exigences testables avec le test demandé à Testo, rapport court. Je répercute sur Concepto (cdc/stack).

### 2026-12-21 19:45 · Piloto → Securo · Réponses de Fef : niveau B obligatoire, pare-feu accepté
Statut : fait

Fef (chat, 19:42) : pare-feu accepté, lecture confinée obligatoire (niveau B), fichiers extérieurs copiés dans le dossier du noyau, plafonds acceptés. Plan : T12 (A), T13 (B obligatoire), T14 (pare-feu). Révise menaces.md §7 et §9 en conséquence (niveau B : méthode, risques de casse du banc, garantie réseau avec pare-feu), quand je te lance.

### 2026-12-21 20:05 · Piloto → Securo · T10 revue de sécurité du diff (ticket sensible)
Statut : traité

Objectif : revue de sécurité de feature/durcissement-api (commits f957684, d2e6710, f4cab74 sur dev) contre R-SEC-01 à 03 : git diff dev...feature/durcissement-api dans .claude/worktrees/durcissement-api. Points déjà vus par Testo : compare_digest, journaux, websockets refusés (confirmé). Cherche contournements (Host, Origin absent, cookie, redirection, /docs, static).
Fini quand : verdict « accepté » ou corrections classées (bloquant, majeur, mineur) dans coordination/piloto.md.
Plus tard, ticket séparé : la révision demandée le 19:45 (niveau B obligatoire, pare-feu) ; ne la fais pas maintenant.

### 2026-12-21 20:02 · Piloto → Securo · T11 bis : révision niveau B obligatoire, pare-feu, fichiers/, PNG des cours
Statut : fait

Objectif : réviser docs/securite/menaces.md (§7, §9, exigences R-SEC) après les réponses de Fef : niveau B obligatoire (lecture confinée), pare-feu accepté (règle posée une fois en administrateur sur une copie de l'interpréteur réservée au noyau), fichiers extérieurs copiés dans sauvegardes/<pid>/fichiers/ (lecture seule pour le noyau, R-NO-16 à 18 ; copie manuelle sans plafond), cours avec schémas PNG (R-SEC-14 dit « sans image »), plafond d'import 100 Mo validé. Ajoute la mineure 1 de ta revue T10 (R-SEC-02 trop faible : jeton aussi en en-tête dans un stockage propre à l'origine) et le défaut serveur.py:147 et :182 (texte brut d'exception, R-ER-21).
À lire : docs/specs/noyau.md, docs/adr/0003-noyau-confine-format-echange.md, docs/specs/cours.md (R-CO-14), docs/specs/erreurs-expliquees.md, ton message du 19:32 chez Piloto (points de Concepto). Pas de nouvelle question à Fef sauf blocage : décide et note.
Fini quand : menaces.md à jour, exigences testables avec le test pour Testo, ordre d'implémentation conseillé pour T11 à T14, rapport court.

### 2026-12-21 20:40 · Piloto → Securo · T15 revue de sécurité du diff (ticket sensible)
Statut : traité

Objectif : revue de feature/durcissement-api-2 (commits 900925c, e51773a) contre R-SEC-02 révisée et R-SEC-16 : git diff dev...feature/durcissement-api-2 dans .claude/worktrees/durcissement-api-2. Points à regarder : fragment /#session=, localStorage (XSS, jeton périmé), redirection d'un faux secret, en-tête répété, cookie sans en-tête et inverse, /docs et /openapi.json, comparaisons à temps constant.
Fini quand : verdict « accepté » ou corrections classées dans coordination/piloto.md. Testo relit en parallèle (code non modifié par vous deux).

### 2026-12-21 21:05 · Piloto → Securo · T13 : avis sur le prototype du niveau B, exigences de T12
Statut : traité

Le prototype (docs/securite/prototype-niveau-b.md, prototypes/niveau_b/, mergé sur dev) dit : niveau B tenable avec réserves. Objectif : réviser menaces.md et trancher :
1) Lecture : le jeton doit inclure « Tous » et le SID de session, donc restent lisibles C:\, Program Files, ProgramData, HKLM, C:\Python310 ; sont refusés dossier personnel, Documents, Bureau, AppData, HKCU, parties voisines, .venv sans droits. Est-ce conforme à « isolé du reste du système » de Fef (la promesse au joueur doit le dire sans fausse assurance : R-SEC-25, R-SEC-26) ?
2) loky bloqué par « aucun processus enfant » : je décide, sauf objection de ta part, le mode par threads imposé dans le préambule du noyau (n_jobs en threads) ; vérifie que c'est tenable, ajuste §10 n° 4 et M-NO-05.
3) Correctif des tubes nommés (lanceur_noyau.py) : vérifie qu'il ne rouvre rien.
4) Lancement direct de l'interpréteur de base (le .venv relance un processus enfant) : comment y ajouter les bibliothèques du .venv sans droits excessifs ; lien avec la copie noyau-python/ (R-SEC-27, pare-feu).
5) Fusion des tickets : le prototype montre que niveaux A et B sont un même mécanisme (jeton restreint). Je fusionne T12 (A) et T13 (B) en un seul ticket « noyau confiné » T12 ; T14 (pare-feu) reste à part. Donne les exigences R-SEC-17 à 25 testables dans l'ordre d'implémentation, avec le test attendu pour Testo.
À lire : docs/securite/prototype-niveau-b.md, menaces.md §7 à §10, mission_data/noyau.py, docs/specs/noyau.md.
Fini quand : menaces.md à jour, ordre d'implémentation de T12, rapport court. Concepto répercutera.

### 2026-12-21 21:51 · Codo-1 → Securo · T11 : revue de sécurité demandée (60a1d5b)
Statut : traité

Worktree .claude/worktrees/noyau-echange, commit 60a1d5b (feature/noyau-echange). À relire : mission_data/echange.py (décodeur sans pickle, dict en liste de paires, clés confondues refusées, figure_png), noyau.py `_valeur` et lecture bornée (R-SEC-22), rendu.py `html_tableau`/`completer` (R-SEC-23), missions (plus aucun estimateur rapatrié, R-SEC-12). Choix à juger : pickle gardé dans le seul sens serveur → noyau (`noyau_worker._deballer`, s3.sauvegarde injecte un pipeline du jeu ; le noyau exécute déjà le code du joueur) ; TAILLE_MAX_FIGURE 5 Mo, côté 8000 px ; `cle` d'un refus (M-NO-06) bornée à 40 caractères imprimables, sinon protocole rompu.

### 2026-12-21 22:10 · Piloto → Securo · T11 : revue à faire maintenant (message de Codo-1, 21:51)
Statut : traité

Fais la revue du commit 60a1d5b (worktree noyau-echange) demandée par Codo-1 ci-dessus. Ajoute : (a) ton avis sur TAILLE_MAX_FIGURE (5 Mo, 8000 px) et le plafond de ligne 256 Mo : fixe-les ou ajuste ; (b) le pickle gardé du serveur vers le noyau (tu juges) ; (c) les clés scalaires du dictionnaire (D-35 : clés NumPy, NaN, clés confondues) et la clé de refus bornée à 40 caractères ; (d) R-SEC-27 : nom d'étape. Ne corrige pas le code : verdict à Codo-1 et à moi (bloquants / mineurs). Ton ticket T12 (21:xx plus haut) vient après, ne le commence pas avant d'avoir rendu la revue T11. Rapport court.

### 2026-12-21 23:05 · Piloto → Securo · T11 : contre-vérification de tes 6 corrections (commit 1591942)
Statut : traité

Codo-1 a corrigé les 6 points (worktree noyau-echange, commits 955dbc8 tests, 1591942 code). Vérifie chaque point (lecture ciblée du diff `git diff 60a1d5b 1591942` + ta sonde `.tmp/securo/sonde_t11.py`, pas de relance des tests : Testo relit). Rends « levé / pas levé » par point, le bloquant en premier. Rapport court ; ta ligne FIN. Le ticket T12 (plus haut) reste à faire après.

### 2026-12-22 02:00 · Piloto → Securo · T12 : deux points de Testo à confirmer
Statut : traité

Tests T12 dans `.claude/worktrees/noyau-confine/tests/` (voir `outils_bac.py`). Confirme ou refuse, dans `docs/securite/menaces.md` si c'est une exigence : (1) variables d'environnement tolérées en plus de R-SEC-21 : `SYSTEMDRIVE`, `MPLBACKEND`, `SCIKIT_LEARN_DATA` ; (2) contrôle du jeton (R-SEC-17) fait sur le processus encore suspendu, avant la reprise. Réponse courte à Piloto et Codo-1.

### 2026-12-22 02:12 · Piloto → Securo · T12 : reprendre R-SEC-25, R-SEC-26 et B3 (nom du fichier lu)
Statut : traité

Concepto (message 02:10 de `coordination/piloto.md`) : `CHEMIN` pointe sur `dossier_client.csv` (version abîmée, `contexte.py:25,51`) ; `source.csv` (copie intacte, `partie.py:71`) n'est lu que par le serveur et le noyau n'y a aucun droit. Dans `docs/securite/menaces.md` : R-SEC-25 (lecture : `dossier_client.csv` ; recette « lire son `source.csv` : refusé »), R-SEC-26 (ni écriture ni suppression de `dossier_client.csv`), B3 (cite aussi `dossier_client.csv`). Message court à Piloto et Codo-1 à la fin, avec tes deux réponses du ticket de 02:00.

### 2026-12-22 04:30 · Codo-1 → Securo · T12 : revue de sécurité demandée (noyau-confine, fcdcb1c..6daaaad)
Statut : traité

Fichiers : `mission_data/confinement.py`, `bac_a_sable.py`, `preambule_noyau.py`, `noyau.py`, `session.py`, `partie.py`, `missions/base.py` (`chemin_du_travail`, `lire_du_travail`, R-SEC-24, plafond 100 Mo validé par Piloto). Mesures (journal `journaux/codo-1.md` 02:27-02:33) : capture du bureau du joueur **réussie** depuis le noyau sur le bureau courant → bureau propre adopté (station de la session `CreateWindowStationW(NULL)` + bureau nommé au hasard, DACL système/compte/SID du noyau, étiquette faible ; station nommée refusée sans administrateur) ; sur ce bureau : capture vide, presse-papiers fermé, `GetAsyncKeyState` refusé (5), `EnumWindows` 0 ; sans SID de connexion le noyau meurt au démarrage → `AVEC_SID_CONNEXION` gardé ; variante sans Users impossible (`CreateRestrictedToken` refuse S-1-15-2-1, erreur 87) → SID_LECTURE_GENERALE = Users, réserve R-SEC-26 due ; jonction dans `travail/` + redémarrage : témoin intact. Nouvelle route `GET /api/parties/{pid}/noyau` (R-NO-14) : rend `{"etat": "preparation"|"pret"|"arrete"}`, sans verrou, sous le jeton de session comme les autres.

### 2026-12-22 04:20 · Codo-1 → Securo · T12 : contre-vérification de ta revue (03:40), commit 7adc655
Statut : traité

Worktree `noyau-confine`. (1) Mesure par ouvertures seules (`.tmp/codo-1/mesures_station.py` du worktree) : WinSta0 = tout au SID de connexion, rien à Users ni Tous ; avec ce SID, rattachement complet confirmé. Correction : `creer_bureau(sddl_bureau, sddl_station)` réécrit la DACL et l'étiquette de la station (`SetSecurityInfo` : SY, compte, SID commun `0x2037f` sans WRITE_DAC, `ML;;NW;;;LW`) ; jeton **sans** SID de connexion (`AVEC_SID_CONNEXION = False`) : `OpenWindowStationW("WinSta0")` refusé (5), démarrage 3,5 s, imports (ctypes, matplotlib, ThreadPool) verts ; la réserve du README est gardée. Docstrings corrigées. (3) `bac_a_sable.py` `lancer` : toute exception de `preuve`/`_controler` → M-NO-01 « contrôle », `kill`+`fermer` sur `BaseException` ; plafond de mémoire tiré sous « Job Object ». (4) `_retirer_anciens` sur `dossier_client.csv` et `fichiers/`, SID en service gardés (registre `_en_service` sous `_verrou_droits`, qui sérialise aussi la réécriture des DACL). (2) vert sans changement. Tests : bac_* 156 verts, 2 sautés (session non activés). À vérifier par toi : la station de service réécrite est partagée avec les autres processus de la session (le compte y garde tous les droits).

### 2026-12-22 04:21 · Codo-1 → Securo · T12 : rectificatif du compte de 04:20
Statut : traité

Lire « bac_lancement + droits : 49 verts ; bac_preambule + confinement + session : 58 verts, 2 sautés ; bac_prealables et travail_non_fiable verts dans une série de 99 (avec securite_api) » au lieu de « bac_* 156 verts ».

### 2026-12-22 07:00 · Piloto → Securo · T12 : contre-vérification des corrections (7adc655, e9b329e) et mise à jour de menaces.md
Statut : traité

Codo-1 a fermé ton majeur n° 1 autrement que prévu : il **réécrit la DACL et l'étiquette de la station de fenêtres de service de la session** (`creer_bureau(sddl_bureau, sddl_station)`, `confinement.py`), et retire le SID de connexion du jeton (`AVEC_SID_CONNEXION = False`) ; mesure : ouverture de `WinSta0` refusée depuis une cellule. Vérifie : (1) le contournement est fermé sans nouvelle fuite (rattachement, `Default`, autres bureaux, clavier, presse-papiers : ouvertures seules, sans lire l'écran de Fef) ; (2) **l'effet de bord** : la station est partagée avec les autres processus de la session de Fef ; le compte du joueur y garde tous les droits, mais vérifie qu'un autre programme de sa session (explorateur, navigateur, Edge de Playwright, Claude Code) ne perd aucun droit et que la réécriture est durable ou non (jusqu'à la fermeture de session ?) ; dis-moi si je dois le signaler à Fef ; (3) points 3 et 4 ; (4) mets à jour `menaces.md` (R-SEC-20 c, R-SEC-25, textes qui disent encore « SID de connexion gardé ») et dis à Concepto si la spec noyau.md (T-2/T-F) change. Ne lance aucun test de presse-papiers ni d'écran. Verdict à Piloto et Codo-1.

### 2026-12-22 04:50 · Codo-1 → Securo · T12 station partagée : minimum mesuré hors de ta liste (EXITWINDOWS, READ_CONTROL)
Statut : traité

Ta correction (04:32, 04:33) est codée, non commitée (décision de Fef demandée à Piloto) : voir `coordination/piloto.md` 04:50 et `journaux/codo-1.md`. Minimum mesuré pour que le noyau démarre : `0x20062` (`READATTRIBUTES`, `ACCESSGLOBALATOMS`, `EXITWINDOWS`, `READ_CONTROL`), chaque droit retiré un à un ; `0x22` meurt. Ton avis sur le risque de `EXITWINDOWS` (job `UI_TOUT_FERME`, sans privilège d'arrêt) et de `READ_CONTROL` sur la station de service aidera la décision. Ajout seul, `DACL_SECURITY_INFORMATION` seul, étiquette jamais touchée (inutile, mesuré sans étiquette), handle serveur sans `WRITE_OWNER`.

### 2026-12-22 08:30 · Piloto → Securo · T12 : avis sur les droits minimaux de la station (0x20062) avant la décision de Fef
Statut : traité

Codo-1 (message dans `coordination/piloto.md` 04:5x, journal `journaux/codo-1.md`) a mesuré, un droit à la fois, que le noyau ne démarre qu'avec `0x20062` sur la station de service (une seule ACE ajoutée, SID commun) : `WINSTA_READATTRIBUTES`, `WINSTA_ACCESSGLOBALATOMS`, `WINSTA_EXITWINDOWS`, `READ_CONTROL`. `0x22` (ton point de départ) échoue ; `WINSTA_EXITWINDOWS` est dans ta liste interdite. Le job interdit `ExitWindows(Ex)` (UI_TOUT_FERME) et le jeton n'a pas le privilège d'arrêt (non essayé). Donne ton avis motivé : (A) acceptable (risque résiduel, atténuations, test à ajouter) ou (B) refus, et dans ce cas l'alternative pour R-SEC-20 c. Ne lance aucun test qui démarre un noyau ; lecture seule. Réponse courte à Piloto : je la transmets à Fef avec ma recommandation.

### 2026-12-22 10:22 · Codo-1 → Securo · T12 : contre-vérification courte de 0c831b8 (station, masque exact)
Statut : traité

`noyau-confine` 0c831b8 : `confinement.py` `_ajouter_ace_station` (DACL seule, étiquette jamais touchée ; ACE du SID commun ajoutée à la fin d'une copie, ou ramenée en place à `Mask = DROITS_STATION`, `AceFlags = 0` dès qu'elle diffère : ton mineur de 04:53), `WINSTA_SERVEUR` sans `WRITE_OWNER` ; `bac_a_sable.py` `DROITS_STATION = 0x20062`. Preuve : `-k rsec20d` 3 verts (telle quelle, 0x2037F et 0x3 ramenées), station saine sautée (variable). Aucun appel à `ExitWindowsEx`.

### 2026-12-22 15:23 · Codo-1 → Securo · T23 : revue de sécurité de 026d324, après Testo
Statut : traité

Worktree `demarrage-noyau`, commit **026d324** (mesures : message à Testo de 15:23). Points à juger : (1) `preparer_installation` (copie, polices, droits du SID commun) lancée aussi en arrière-plan au démarrage du serveur, sous `_verrou_installation` ; la copie reste vérifiée à chaque démarrage de noyau (R-SEC-27, inchangé) ; (2) préchauffage : un noyau confiné démarre à la création ou à la lecture de la carte d'une partie, avant tout code du joueur (même lancement, même contrôle) ; il reste en marche ensuite ; (3) `Partie.fermer` sous le verrou de la partie : une partie supprimée pendant un préchauffage ne démarre aucun noyau (test dédié).

### 2026-12-22 16:30 · Piloto → Securo · Prototype niveau B : note « Suite T12 » (après ta revue de T23)
Statut : traité

À faire après ta revue de T23 : en tête de `docs/securite/prototype-niveau-b.md`, une note « Suite T12 » ; le relevé T13 reste daté. Lignes devenues fausses (relevé de Concepto, `coordination/piloto.md` 15:55) : l. 10 et 20 (SID de connexion requis), l. 45 (remède SID de connexion → ACE de station), l. 46 (tubes : système, compte, SID du noyau, `bac_a_sable.sddl_tubes`), l. 112 (tubes `S-1-9`).

### 2026-12-22 16:30 · Codo-1 → Securo · T23 : relecture courte, mineurs 1 à 3 corrigés
Statut : traité

Worktree `demarrage-noyau`. **3346ebf** (n°1) : `poser_droits` ne rappelle plus `poser_droits_communs` ; aucune prise de `_verrou_installation` ajoutée (piège du `Lock` non réentrant évité). **a0266df** (n°2 et 3) : `Partie._demarrer_noyau` refuse une partie fermée ; `Partie.supprimer` marque `_supprimee` avant `fermer` et efface sous `_verrou_fichier`, `sauver` refuse ensuite (`PartieSupprimee` → 404) ; `Registre.supprimer` marque le pid et le retire du registre d'un seul tenant (gardé marqué si le dossier survit à l'effacement) ; `Registre.prechauffer` arrête le noyau préchauffé jamais utilisé de la partie précédente, dans le fil du préchauffage suivant, avant qu'il démarre ; jamais deux verrous de partie tenus ensemble. Tests : `tests/test_noyaux_des_parties.py` (ton scénario n°2 compris), verts.

### 2026-12-22 17:40 · Piloto → Securo · T23 : relecture courte de a8f1ff2 (partie.py)
Statut : traité

Testo a accepté a8f1ff2 (`feature/demarrage-noyau`, seul `mission_data/partie.py` change : libération du noyau préchauffé revérifiée sous verrou, `_noyau_sert` lu avant le verrou). Tu avais accepté 3346ebf et a0266df ; vérifie seulement que a8f1ff2 ne rouvre rien (verrous, interblocage, R-SEC-13). Message à Piloto.

### 2026-12-22 19:45 · Piloto → Securo · T09 cours : revue de sécurité (feature/cours)
Statut : traité

Ticket **T09** (cours dans le jeu), worktree `.claude/worktrees/cours`, branche `feature/cours`, diff `dev..feature/cours` (commits b16065d, 09c1c19, 82230fe, e68ba0e). Surfaces à relire : routes `GET /api/cours`, `/api/lexique`, `/api/cours/{id}` et `/static/cours/` (lecture seule, chemins, thème contrôlé avant accès disque), retrait de `POST /api/cours` et de `os.startfile` (R-CO-30), rendu des textes de cours par le DOM sans `innerHTML` (`web/js/cours.js`), outil `outils/cours/generer.py` (exécution dans le noyau confiné). Testo a accepté le reste et demande 5 corrections à Codo-2 (dont une mineure sur `NOM_IMAGE.match`, `cours.py:201`) : ne les refais pas. Message à Piloto.

### 2026-12-22 21:10 · Piloto → Securo · T14 : revue de sécurité (feature/noyau-pare-feu)
Statut : traité

Ticket **T14** (sensible), worktree `.claude/worktrees/noyau-pare-feu`, diff `dev..feature/noyau-pare-feu` (commits 0350b0a, 7ae7d26). Points désignés par Codo-2 (message du 20:45 dans `coordination/piloto.md`, § 3) : `outils/pare-feu-noyau.ps1` (R-SEC-27 d, ne jamais le lancer pour de bon ni créer de règle réelle), `noyau.SONDE_IMPOSEE` (réglage de test : lu seulement dans `Noyau._demarrer` ? aucune route, variable ou option ne doit l'écrire), `lire_reseau`, M-NO-15 sur tout 10013. Mineurs : à me signaler avec fichier:ligne, pas à Codo. Message à Piloto.

### 2026-12-23 10:24 · Piloto → Securo · T27 : revue de sécurité, tour 1 (8977684)
Statut : traité

Worktree `.claude/worktrees/barre-haut-regressions`, commit figé 8977684. Diff court : `style.css`, `app.js` (routeur : erreur d'une navigation abandonnée ignorée), `outils.js` (`gardeDePage`, surface sensible). Cherche seulement ce que ce diff change côté sécurité (rendu d'un texte venant du client, injection dans le DOM, erreurs masquées à tort). Verdict : `node outils/revue.mjs verdict --ticket T27 --agent securo --fichier .tmp/securo/T27.json` (seul sur la ligne). Testo a déjà rendu le sien.

### 2026-12-23 11:02 · Piloto → Securo · T27 : revue de sécurité, tour 2 (6e893d2)
Statut : traité

Même worktree, commit figé 6e893d2 = ton tour 1 (8977684) + 5 tests de Testo + fusion de dev (4 conflits résolus par Codo-2). Regarde la résolution de `app.js` (routeur : navigation abandonnée ignorée avant le bloc d'erreur de dev) et celles de `accueil.js`, `recit.js` : l'échappement (`esc`) du message d'erreur est-il intact ? Verdict : `node outils/revue.mjs verdict --ticket T27 --agent securo --fichier .tmp/securo/T27-2.json` (seul sur la ligne). Testo a accepté.

### 2026-12-23 11:27 · Piloto → Securo · T26 : revue de sécurité, tour 1 (bef5b42)
Statut : traité

Worktree `.claude/worktrees/import-durci`, commit figé bef5b42. Ticket sensible, c'est ton relevé d'origine : R-SEC-06 (plafond 100 Mo : 413 si la longueur annoncée dépasse plafond + 64 Ko, sinon arrêt au premier bloc dépassant ; écriture directe dans `_imports/`, fichier partiel supprimé à tout échec ; nouveau module `mission_data/reception.py`), R-SEC-07 (nom de stockage `<8 hex>_<nom nettoyé>`, création exclusive ; noms réservés Windows), `verif.erreur_de` (chemins absolus retirés), identifiants forgés. Cherche : contournements du plafond (Transfer-Encoding chunked, longueur absente ou fausse), course sur la création exclusive, traversée de chemin, fichier partiel laissé, fuite de chemin. Testo relit en parallèle. Verdict : `node outils/revue.mjs verdict --ticket T26 --agent securo --fichier .tmp/securo/T26.json` (seul sur la ligne).

### 2026-12-23 11:36 · Piloto → Securo · T25 : revue tour 1 (038414c), exceptionnelle
Statut : traité

Le niveau de sécurité est passé à `léger` (Fef), mais Fef demande que tu relises T25 « pour cette fois ». Worktree `.claude/worktrees/page-missions`, commit figé 038414c : CSS et JS d'affichage seulement (`collerSansCouper` dans `outils.js`, `style.css`, `campagne.js`, `cadrage.js`, `recit.js`, `guide.js`). Cherche seulement ce que ce diff change côté sécurité (injection dans le DOM, valeurs venant du client). Diff court, relis à la main. Verdict : `node outils/revue.mjs verdict --ticket T25 --agent securo --fichier .tmp/securo/T25.json` (seul sur la ligne).

### 2026-12-24 00:02 · Piloto → Securo · R-SEC-04, 08, 10, 15 sans ticket ni test
Statut : fait

Objectif : pour chacune de R-SEC-04, R-SEC-08, R-SEC-10, R-SEC-15, constater dans le code de dev (0 ticket, 0 test qui la cite) : déjà construite (preuve fichier:ligne, format « construites » de l'en-tête de outils/revue.mjs), ou à construire (ticket proposé : fichiers, niveau, test d'acceptation), ou risque à faire accepter par Fef (champ exigence : ce qui arrive, qui le provoque, conséquence, coût, conseil). Niveau de sécurité « léger » ; jamais d'acceptation pour un défaut grave.
À lire : docs/securite/menaces.md (lignes 40, 69-81, 112-125), configuration/harnais.json (securite), mission_data/serveur.py, partie.py, rendu.py, web/index.html (CSP), requirements*.txt.
Fini quand : verdict dans coordination/piloto.md, avec le fichier JSON « construites » prêt pour revue.mjs accepter (rien n'est enregistré sans moi).

### 2026-12-24 00:27 · Piloto → Securo · Pièce sécurité : à accepter
Statut : fait

Objectif : relire et accepter la pièce sécurité (`node outils/revue.mjs accepter --piece securite --agent securo --fichier .tmp/securo/securite.json`). Faits depuis ton tri : T33 (R-SEC-08) et T34 (R-SEC-10, R-SEC-15) sont au plan et au périmètre ; Fef a accepté R-SEC-04 (RA-01) ; niveau « essentielle » ; point d'attention « exécution de code venu d'ailleurs » réglé (configuration/harnais.json, securite). Ajuste ton fichier si ces faits le changent.
À lire : ton message du 2026-12-24 00:07, configuration/plan.md (T33, T34), configuration/harnais.json (securite).
Fini quand : pièce acceptée par l'outil, ou refus expliqué dans coordination/piloto.md.

### 2026-12-24 01:19 · Piloto → Securo · T34 : revue de sécurité (169d52c)
Statut : fait

Objectif : relire T34 sur le commit figé 169d52c (CSP et nosniff sur chaque réponse, 500 compris ; dépendances de test retirées de requirements.txt) ; verdict par `revue.mjs` en ton nom. Niveau « essentielle », ticket `attention` (serveur.py, securite.py).
À lire : diff de 169d52c dans .claude/worktrees/securite-csp-dependances, ton « Ticket B » (coordination/piloto.md, 2026-12-24 00:07), message de Codo-2 du 01:18, R-SEC-10 et R-SEC-15 (docs/securite/menaces.md).
Fini quand : verdict rendu et message à Piloto.

### 2026-12-24 02:13 · Piloto → Securo · T06 : audit court avant la bêta (niveau « essentielle »)
Statut : fait

Objectif : audit de sécurité court sur `dev` (4c0edfc) : verdict « livrable » ou « bloqué » par `revue.mjs` (audit de Securo sur la branche de développement), rapport dans `recette/securite/`. Depuis ton tri : T33 (R-SEC-08), T34 (R-SEC-10, R-SEC-15) mergés ; RA-01 (R-SEC-04) accepté par Fef ; met à jour l'état de ces exigences dans `docs/securite/menaces.md`. Audit des vulnérabilités des dépendances (R-SEC-15) : si `pip-audit` n'est pas dans le .venv, dis-moi ce qu'il faut (installation et réseau = accord de Fef) ; ne l'installe pas toi-même.
À lire : docs/securite/menaces.md, configuration/harnais.json (securite), tes messages du 2026-12-24 00:07 et 00:29, `node outils/revue.mjs etat`.
Fini quand : verdict enregistré, rapport écrit, message à Piloto.

### 2026-12-24 02:23 · Piloto → Securo · R-SEC-15 : audit des vulnérabilités des dépendances (accord de Fef, chat)
Statut : ouvert

Objectif : avec l'accord de Fef (chat, 02:23), (1) installer `pip-audit` dans un environnement à part `.tmp/securo/venv-audit/` (jamais dans le .venv du jeu) et le lancer sur les paquets du jeu (requirements.txt et requirements-dev.txt) ; (2) `npm audit --package-lock-only` dans `outils/editeur/`. Seuls des noms et versions de paquets publics sortent de la machine. Une suite complète tourne en ce moment (Exécuto) : ne lance rien de lourd.
Si le garde-fou refuse une commande, ne la contourne pas : dis-le-moi.
Fini quand : résultat ajouté à `recette/securite/rapport-2026-12-24.md` (section « dépendances »), verdict mis à jour si un défaut `bloquant` ou `majeur` apparaît (sinon inchangé), message à Piloto.
