# Journal de Concepto

Tenu en temps réel par Concepto : une ligne « - HH:MM · action » par étape, « - HH:MM · FIN : … » en fin de tâche (voir `coordination/PROTOCOLE.md`).

- 17:03 · FIN : session de Piloto relancée, agent arrêté avec elle (marque posée par le garde-fou)
- 17:03 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 17:10 · lecture : historique, README, CONCEPTION, JOURNAL, configuration, serveur (surfaces)
- 17:20 · écrit docs/adoption.md ; message à Piloto
- 17:20 · FIN : état des lieux d'adoption rendu (docs/adoption.md), 6 questions pour Fef
- 17:28 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 18:05 · T08 : lecture du ticket, adoption.md, CONCEPTION, README, JOURNAL (extraits), partie.py, competences.py, base.py, serveur (routes)
- 18:25 · écrit cdc.md, specs/entrainement-libre.md, specs/cours.md, stack.md, adr 0001 et 0002
- 18:35 · message de Piloto (effets de T01) : cdc, stack, specs mis à jour avec les R-SEC
- 18:42 · écrit GLOSSAIRE.md, criteres-comprehension.md, uml/etats-mission.md, decisions-a-valider.md ; message à Piloto
- 18:45 · FIN : T08 rendu, 11 documents dans docs/, 9 décisions à valider, aucune question bloquante
- 17:53 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 19:10 · T11 révision : lecture du ticket, menaces.md §5 et §7 à §9, ADR-0001, cdc, stack, specs (extraits), session.py
- 19:20 · écrit specs/noyau.md, adr/0003 ; mis à jour cdc, stack, entrainement-libre, cours, critères (C-14), glossaire, ADR-0001, decisions-a-valider
- 19:30 · FIN : T11 révision rendue, message à Piloto ; D-10 à D-14 et Q-01 à Q-03 pour Fef
- 19:16 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 19:30 · lecture : boîte (19:45, 18:40, 18:50), decisions-a-valider, cdc, noyau.md, ADR-0003, stack, menaces.md §5/§7/§9, cours.md, ADR-0002, competences.py (93 compétences), liste de cours/
- 19:31 · ARRÊT : jauge 5 h à 95 % (remise 20:00). Aucun document modifié. Pointeur de reprise ci-dessous.

## Pointeur de reprise (19:31)

Fait : lectures seulement. Rien d'écrit dans docs/. Les trois tickets restent ouverts, à traiter dans l'ordre.

**Ticket 1 (19:45, Q-01 à Q-03)** : décisions de conception déjà arrêtées, à écrire :
- ADR-0003 : niveau B obligatoire (si le prototype échoue sur une bibliothèque : droits de lecture ajoutés dans le projet, sinon retour à Fef ; jamais d'exécution au niveau A seul) ; pare-feu accepté : règle sortante posée une fois par Fef en administrateur (script fourni, ex. `outils/pare-feu-noyau.ps1`), sur un interpréteur **réservé au noyau** (attention : le lanceur de `.venv\Scripts\python.exe` relance `C:\Python310\python.exe`, le même que le serveur ; il faut une vraie copie de l'interpréteur dans le projet, à trancher par Securo) ; sans la règle, le jeu marche et dit « réseau non coupé » ; méthode de détection de la règle : Securo. Plafonds acceptés.
- Fichiers extérieurs : **pas** dans `travail/` (R-SEC-24 interdit au serveur d'y écrire) → `sauvegardes/<pid>/fichiers/`, écrit par le serveur, lisible et non inscriptible par le noyau (niveau B), variable `FICHIERS` du préambule. Interface : panneau « Fichiers de la partie » (écran mission, sous les variables) + bouton « Ajouter un fichier… » (sélecteur du navigateur, envoi `POST` multipart, R-SEC-03/04), plafond 100 Mo (R-SEC-06), extensions csv, tsv, txt, json ; nom d'origine nettoyé et gardé (le code s'y réfère), collision → suffixe `-2` ; extrait copiable `pd.read_csv(FICHIERS / "x.csv")` ; suppression par le panneau ; effacé avec la partie (R-SEC-13). Lecture refusée ailleurs → explication M-NO-10 qui renvoie au bouton. Nouvelle règle R-NO-15/16 ; D-15 (emplacement, extensions) dans decisions-a-valider.
- À mettre à jour : noyau.md (R-NO-02 niveau B, R-NO-13 sans réserve de lecture, réseau selon règle), cdc.md (ENF-03, ENF-12, EF-16 fichiers de la partie), stack.md, decisions-a-valider.md (Q-01 à 03 tranchées), signaler à Securo (via Piloto) l'écart R-SEC-24/fichiers.

**Ticket 2 (18:40, cours)** : conception arrêtée :
- ~20 cours-notebooks par thème, chaque compétence dans un seul thème (section d'ancre = id) : métier et cadrage (brief) ; lire un tableau (pd.lecture, apercu, selection) ; calculer sur des colonnes (np.*) ; nettoyer un fichier abîmé (manquants, doublons, types, textes) ; résumer et croiser (groupby, pivot, fusion, export) ; décrire une variable (descriptif, aberrants, graph_univarie) ; relations (correlations, graph_bivarie) ; raconter (storytelling, constats, vulgarisation) ; préparer pour un modèle (prep.*) ; évaluer honnêtement (decoupage, baseline, surapprentissage, cv, fuite) ; prédire un nombre (reg.*) ; prédire une catégorie (clf.*) ; assembler et régler (pipeline, grille, aleatoire, selection, importance) ; ensembles (ens.*) ; conclure pour le client (significatif, recommandation, limites) ; groupes (kmeans, silhouette, cah, dbscan, segmentation) ; simplifier et repérer l'inhabituel (acp, tsne, anomalies) ; mettre en service et surveiller (sauvegarde, api, suivi, prod.*) ; prévoir dans le temps (ts.*) ; recommander (rc.*). Vérifier le compte = 93.
- Format : source Markdown restreint + blocs de code ; sorties **pré-calculées** par un outil de génération exécuté dans le noyau confiné (texte, tableau en données, figure PNG vérifiée), stockées à part et liées par empreinte du code (sortie périmée = test rouge). Pas d'exécution à la lecture (D-17 : raison = mémoire ENF-08, données du cours ≠ données du joueur ; bouton « Copier dans mon carnet » depuis une mission). Figures et schémas locaux en `<img>` (nouveauté pour R-SEC-14 : avis Securo).
- Section type : L'essentiel (sans code, analogie) → En pratique (code commenté ligne à ligne, sortie, « Comment lire ce résultat ») → Le piège → À retenir. Lexique du joueur (`mission_data/cours/lexique`) : tout terme technique d'un cours ou d'un message y est défini ; infobulle à la première occurrence.
- Réécrire cours.md et ADR-0002 ; ajuster cdc EF-15, critères (C-10), glossaire.

**Ticket 3 (18:50)** : rien de commencé. `rendu.py:376-508` contient déjà `expliquer_erreur`, `expliquer_syntaxe` (à lire par extraits avant d'écrire erreurs-expliquees.md). Scénario : CONCEPTION.md l.14-28 (consultant junior, cabinet, dossier client, demandes du client ou du chef de projet).

Prochaine action : écrire ADR-0003, noyau.md, cdc.md, stack.md, decisions-a-valider.md (ticket 1) d'après ce pointeur, sans relire les sources déjà lues ci-dessus sauf extrait précis.
- 19:32 · FIN : arrêt à 95 % de la fenêtre de 5 h (remise 20:00) ; aucun document modifié ; pointeur de reprise écrit
- 19:21 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 20:05 · Ticket 1 (Q-01 à 03) FAIT : ADR-0003 réécrit ; noyau.md (R-NO-02, 07, 13, + R-NO-15 à 18, M-NO-10 à 13, A-NO-08 à 10) ; cdc (ENF-03, ENF-12, EF-16, CA-08) ; stack ; decisions (D-15, D-16, Q tranchées). Reste pour le glossaire : « fichiers de la partie », « interpréteur du noyau » (à faire avec le ticket 2). Prochaine action : ticket 2 (cours), lire cours.md, ADR-0002, liste de cours/.
- 20:20 · Ticket 2 (cours) FAIT : specs/cours.md réécrit (R-CO-01 à 31, 20 thèmes = 93 compétences, M-CO-01 à 06, A-CO-01 à 07) ; ADR-0002 réécrit ; cdc EF-15 ; C-10 ; glossaire (cours, thème, lexique, sortie pré-calculée, fichiers de la partie, interpréteur du noyau) ; decisions D-17 à D-19 ; renvois R-CO corrigés (entrainement-libre R-EL-16, noyau R-NO-01). Prochaine action : ticket 3, lire rendu.py:376-508 et CONCEPTION.md:14-28, écrire specs/erreurs-expliquees.md et specs/scenario-intro.md, puis cdc (EF-17, EF-18), critères C-15, C-16, message à Piloto.
- 20:35 · Ticket 3 : specs/erreurs-expliquees.md ÉCRIT (R-ER-01 à 23, catalogue, M-ER-01 à 10, A-ER-01 à 07 ; décisions D-20 = message Python d'origine replié, D-21 = frontière « pas de solution » ; à porter dans decisions). Prochaine action : specs/scenario-intro.md (cabinet fictif D-22, dossiers des exemples D-23, fiche du dossier importé D-24, ordre de mission), puis cdc EF-17/18, C-15/C-16, decisions D-20 à D-24, message à Piloto.
- 20:50 · Ticket 3 FAIT : specs/scenario-intro.md écrit ; cdc EF-17, EF-18, CA-09, CA-10 ; C-15, C-16 ; decisions D-20 à D-25 ; glossaire ; stack (cours) ; statuts de ma boîte à « fait » ; message à Piloto.
- 20:50 · FIN : les trois tickets et le message 19:25 sont traités ; D-15 à D-25 à valider par Fef ; points pour Securo transmis à Piloto. Pointeur : rien en cours.
- 20:12 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 20:30 · T11 bis : lecture du ticket, menaces.md §5 et §7 à §9, noyau.md, cours.md (R-CO-14/16, A-CO-01), erreurs-expliquees (extraits), stack, ADR-0003, cdc (ENF-10/12), decisions-a-valider, glossaire. Prochaine action : réécrire noyau.md, puis ADR-0003, stack, cours, erreurs, cdc, glossaire, D-26+.
- 20:45 · écrit noyau.md, ADR-0003, stack.md ; mis à jour cours, erreurs-expliquees, entrainement-libre, cdc, glossaire, critères C-14, decisions (D-26 à D-31) ; message à Piloto (dont l'écart garde-fou 20:18 sur GLOSSAIRE probablement dû à mon édition).
- 20:45 · FIN : T11 bis rendu ; D-26 à D-31 à valider ; README et .gitignore pour Piloto ; question D-31 pour Securo.
- 20:56 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 21:25 · T13 : lecture du ticket, menaces.md §5 (R-SEC-17 à 28), §7 à §10, prototype-niveau-b.md (extraits), noyau.md, ADR-0003, stack, cdc ENF-12, decisions, erreurs-expliquees (extraits)
- 21:40 · écrit noyau.md (textes T-1 à T-H), ADR-0003 ; mis à jour cdc ENF-12, stack, erreurs-expliquees, entrainement-libre, glossaire, C-14, decisions D-32 à D-34 ; message à Piloto
- 21:40 · FIN : T13 rendu ; D-32 (lecture résiduelle) à faire valider par Fef ; README et alignement de libellé pour Securo signalés à Piloto
- 21:37 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 21:55 · T11 (ticket 21:50) : lu ticket, noyau.md (extraits), ADR-0003, messages Codo-1 et Testo dans piloto.md
- 22:00 · écrit noyau.md (R-NO-10, R-NO-12, M-NO-06 variantes, M-NO-17, A-NO-14, A-NO-15), ADR-0003 n° 6, D-35 et D-36 ; message à Piloto
- 22:00 · FIN : T11 rendu ; D-35, D-36 à valider par Fef ; texte de M-NO-06 à aligner dans le code et les tests
- 21:58 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 22:30 · T11 ter (ticket 22:25) : lu ticket, revue Securo T11 (piloto.md), noyau.md ; Grep de l'ancien texte M-NO-08 : cdc.md ENF-06 et erreurs-expliquees.md R-ER-08 (entrainement-libre.md R-EL-44 déjà aligné)
- 22:40 · écrit noyau.md (R-NO-12, R-NO-18, M-NO-09, M-NO-18, A-NO-12, A-NO-16), erreurs-expliquees.md (R-ER-08, Pourquoi M-NO-18), cdc.md (ENF-06), D-37 ; message à Piloto
- 22:40 · FIN : T11 ter rendu ; D-37 à valider par Fef ; question Python ≥ 3.10.7 posée à Piloto (hypothèse prudente : 3.10+ inchangé)
- 22:31 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 23:17 · T17 : lu ticket, message Testo 22:33, scenario-intro.md, decisions (format), Grep Claire/Dumont/365 ; vérifié exemples/ventes.csv = 1 096 lignes, 6 colonnes
- 23:20 · écrit scenario-intro.md (R-SC-04/05/06/07/12, A-SC-01, corrections de maquette), D-38 à D-42 ; message à Piloto
- 23:20 · FIN : T17 rendu ; D-38 à D-42 à valider par Fef ; outils.js (Nadia Dumont) pour Codo, maquette pour Grapho
- 22:52 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 23:55 · ticket 23:50 (T11, M-NO-06 expression interne) : lu R-NO-10/11, M-NO-06, point (a) de Testo ; vérifié les `evaluer` (production.py:358, 575 ; semaine2.py:1402) : fonctions du joueur aussi, d'où deux sous-variantes
- 23:58 · écrit R-NO-11, M-NO-06, A-NO-17 (noyau.md), D-43 ; message à Piloto
- 23:58 · FIN : T11 rendu ; D-43 à valider par Fef ; Testo (A-NO-17) et Codo-1 à prévenir par Piloto
- 23:27 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 00:25 · ticket 00:20 (T11, R-NO-12) : lu R-NO-12, R-NO-18, M-NO-18, A-NO-16, `_figures_verifiees` (worktree noyau-echange) ; aucun autre document ne reprend la règle
- 00:28 · écrit R-NO-12 (ordre de décision 0 à 4, places/total), A-NO-16 (deux cas ajoutés), D-44 ; message à Piloto
- 00:28 · FIN : T11 rendu ; D-44 à valider par Fef ; Testo (A-NO-16) à prévenir par Piloto
- 01:37 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 02:10 · ticket 02:00 (T12) : code vérifié (`contexte.py` : CHEMIN = `dossier_client.csv`, `source.csv` = copie intacte) ; R-NO-05, R-NO-07, glossaire (Version abîmée), stack (Sauvegardes) alignés ; R-SEC-25, R-SEC-26, B3 signalés à Piloto pour Securo
- 02:10 · FIN : T12 alignement rendu ; reste la reprise de menaces.md par Securo
- 02:51 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 03:35 · ticket 03:00 (T16) : contrat de données figé (R-ER-11, 12, 24), R-SEC-05 confirmé (R-ER-25, M-ER-11), verdicts des missions inclus (R-ER-17, A-ER-05 révisé), exemple attribut = colonne (R-ER-13) ; D-45, D-46 ; messages à Piloto et Testo
- 03:35 · FIN : T16 tranché ; D-45, D-46 à valider par Fef ; à commiter par Piloto (docs/specs/erreurs-expliquees.md, docs/decisions-a-valider.md)
- 15:37 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 15:50 · ticket 15:40 : lu Securo 04:35, piloto.md (04:34 à 10:45), menaces.md R-SEC-20/25, bac_a_sable.py ; ADR-0003 réécrit ; R-NO-02 et stack alignés ; prototype (docs/securite/) laissé à Securo, lignes signalées
- 15:55 · FIN : ADR-0003 cohérent avec T12 ; message à Piloto ; prototype à confier à Securo
- 16:43 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 17:05 · ticket 17:00 (A-CO-04) : Grep startfile (docs, mission_data) ; A-CO-04 (cours.md) et CA-05 (cdc.md) exemptent `preambule_noyau.py` (remplacement par un refus, R-NO-09) ; message à Piloto
- 17:05 · FIN : correction rendue ; à commiter par Piloto (docs/specs/cours.md, docs/cdc.md) ; Testo et Codo-2 à prévenir
- 19:18 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 20:15 · ticket 19:55 (A-CO-06) : relu nettoyer, evaluer, temps (worktree cours) ; chiffres confrontés aux sorties JSON ; ventes.json (temperature relevée) et erreurs-expliquees consultés ; message à Piloto
- 20:15 · FIN : relecture rendue, 2 bloquants (B1 evaluer médiane avant découpage, B2 temps fuite température et horizon inéquitable), mineurs C1-C5 probablement systématiques ; rien dans docs/
- 20:44 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 21:25 · ticket 21:10 (T14) : lu noyau.md (textes T-*), aide_bac.py (worktree noyau-pare-feu), __main__.py, bac_a_sable.py (est_windows, demarrer), plan.md, messages.py et outils.js (worktree erreurs-expliquees), erreurs-expliquees.md (messages)
- 21:30 · écrit noyau.md (T-RN, Composition), erreurs-expliquees.md (M-ER-12 à 15, R-ER-23) ; message à Piloto
- 21:30 · FIN : T-RN porté ; R-NO-03/04 sans ticket (option et bandeau absents du code, décision (a) ticket ou (b) retrait à Piloto/Fef) ; M-ER-12/13 acceptés, M-ER-14 retouché, M-ER-15 créé (extension refusée, serveur.py:234 à corriger dans T16)
- 20:58 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 20:58 · FIN : l'agent a rendu la main (marque posée par le garde-fou)
- 21:50 · ticket 21:45 (retrait de `--noyau-non-isole`, voie b) : Grep de l'option dans docs, code et worktrees ; décision 7 de Fef vérifiée dans configuration/projet.md
- 22:00 · écrit noyau.md (R-NO-03, 04, 13, M-NO-03 retiré, T-H, composition, A-NO-03), cdc.md (§2, ENF-12), stack.md, ADR-0003 n° 5, C-14, D-11 barrée, D-47 ; message à Piloto
- 22:00 · FIN : retrait documenté ; D-47 (prise à la place de Fef, modifie D-11 validée) ; liste du ticket de retrait (worktree noyau-pare-feu) et restes hors zone (menaces.md, charte, maquette) transmis à Piloto
- 23:23 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 23:33 · ticket A-CO-06 (17 thèmes restants, donné par Piloto à la reprise) : 17 cours lus en entier (worktree cours) ; chiffres confrontés à 6 sorties JSON ; catalogue erreurs-expliquees consulté ; heure lue sur timeapi.io (pas de shell dans cette session) ; message à Piloto
- 23:33 · FIN : relecture rendue, 4 majeurs (M1 préparation sur tout le fichier : preparer, categorie, ensembles, nombre Ridge ; M2 réglage sur le test : nombre, ensembles ; M3 nombres « 9,382 euros » : raconter, conclure ; M4 t-SNE nourri de smoker_yes : simplifier), mineurs C1-C5 confirmés et propres par thème ; rien dans docs/
- 00:11 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 00:16 · ticket Codo-1 00:10 (T09, deb7be5) : relu M1 à M4 dans le worktree cours (HEAD vérifié = deb7be5), chiffres confrontés aux sorties JSON ; heure lue sur timeapi.io (pas de shell) ; message à Piloto
- 00:16 · FIN : M1, M2, M3 levés ; M4 non corrigé (simplifier.md:51, t-SNE reçoit encore smoker_yes, texte :56 désormais faux) ; 1 mineur (lien vers regler) ; rien dans docs/
- 00:30 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 00:31 · FIN : l'agent a rendu la main (marque posée par le garde-fou)
- 11:05 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 11:08 · ticket T27 tour 2 : diff dev...6e893d2 lu (accueil.js, app.js, outils.js, recit.js, style.css), confronté à R-SC-05, R-SC-06, R-ER-22 ; verdict accepté sans défaut ; message à Piloto
- 11:08 · FIN : T27 tour 2 accepté, merge ouvert ; rien dans docs/
- 13:38 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 13:40 · ticket T30 tour 1 : diff dev...0f4fbed lu (lexique, preparer, cours.js, style.css), confronté à R-CO-07, R-CO-13, R-CO-21, R-CO-23, lexique (non supervisé), glossaire ; cours.md mis à jour (R-CO-13, 21, 23) ; verdict refusé (1 majeur contenu) ; message à Piloto
- 13:40 · FIN : T30 tour 1 rendu ; définition « apprentissage automatique » à corriger ; à commiter par Piloto : docs/specs/cours.md
- 14:05 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 14:06 · ticket T30 tour 2 : lexique.md:107 conforme au texte du tour 1 (R-CO-07, cohérent avec « apprentissage non supervisé » l. 286, « machine learning » présent) ; diff 0f4fbed..9eb7fd4 = lexique + tests seuls, code inchangé, cours.md (R-CO-13, 21, 23) toujours conforme ; verdict accepté sans défaut ; message à Piloto
- 14:06 · FIN : T30 tour 2 accepté ; rien de neuf dans docs/ (cours.md du tour 1 reste à commiter par Piloto s'il ne l'est pas)
- 14:33 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 14:39 · ticket T31 tour 1 : diff dev...ae911ee lu (cours.js, lire.md, mission.md, README) ; R-CO-15 réécrite (forme A + point 3 « Attention ») et M-CO-05 divisée en a/b dans docs/specs/cours.md ; verdict refusé (1 majeur spec : `df` écrasé par la lecture de CHEMIN, 1 mineur libellé « dossier client ») ; message à Piloto
- 14:39 · FIN : T31 tour 1 rendu ; à commiter par Piloto : docs/specs/cours.md ; correction attendue de Codo-1 (point 3 de R-CO-15)
- 15:43 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 15:44 · ticket T31 tour 2 : diff ae911ee..5ddbe48 lu (cours.js) ; ligne « Attention » conforme à R-CO-15 (3) ; décision de Piloto confirmée (une seule ligne, ordre d'apparition, sans doublon) et écrite dans R-CO-15 (3) ; aucun cours ne lit CHEMIN directement (Grep) ; verdict accepté, 1 mineur (« remplace « charges » par le fichier » alors que la variable reçoit une colonne) ; message à Piloto
- 15:44 · FIN : T31 tour 2 accepté ; à commiter par Piloto : docs/specs/cours.md (R-CO-15)
- 00:15 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 00:18 · T35 arbitré : option B (quartiles Q1 à Q4, R-NO-10 inchangée) ; docs/specs/missions.md créé (R-MI-01, R-MI-02, A-MI-01, A-MI-02), D-48 ajoutée ; règle du banc réduite aux missions touchées sauf fichier commun ; risque `pd.qcut` à limites confondues signalé, non reproduit
- 00:18 · FIN : T35 rendu à Piloto ; à commiter par Piloto : docs/specs/missions.md, docs/decisions-a-valider.md
- 00:36 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 00:39 · ticket T35 tour 1 : diff dev...411aa7e lu, textes conformes à R-MI-02 ; verdict accepté sans défaut
- 00:39 · ticket T36 : R-MI-03, R-MI-04, A-MI-03 à A-MI-07 et raisons d'indisponibilité dans docs/specs/missions.md, D-49 ; rien exécuté (raisonnement sur le code et les mesures de Testo) ; 3 commandes refusées par le garde-fou (grep à motif complexe, `cut`, `sed`), remplacées par Grep, Read et les commandes permises
- 00:39 · FIN : T35 accepté, T36 spécifié ; à commiter par Piloto : docs/specs/missions.md, docs/decisions-a-valider.md
- 01:00 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 01:02 · ticket T36 tour 1 : diff dev...5f4818c et tests lus, conformes à R-MI-03 et R-MI-04 ; verdict accepté, 1 mineur (seuil de 10 valeurs répété, outils.py:83 et :96, production.py:34) ; rien exécuté ; 1 commande composée refusée par le garde-fou, remplacée par Read, Grep et git log
- 01:02 · FIN : T36 accepté ; docs/ inchangé ; verdict de Testo et banc complet encore attendus
- 02:06 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 02:07 · ticket T33 tour 1 : diff dev...c6f3148 lu (6 endroits, tests) ; titres identiques, repr() conforme à R-SEC-08 ; verdict accepté, 0 défaut ; rien exécuté ; 1 commande refusée par le garde-fou (`cut`)
- 02:07 · FIN : T33 accepté ; docs/ inchangé ; verdict de Testo et banc complet encore attendus
