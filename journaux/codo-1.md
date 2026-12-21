# Journal de Codo-1

Tenu en temps réel par Codo-1 : une ligne « - HH:MM · action » par étape, « - HH:MM · FIN : … » en fin de tâche (voir `coordination/PROTOCOLE.md`).

- 17:03 · FIN : session de Piloto relancée, agent arrêté avec elle (marque posée par le garde-fou)
- 17:46 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 17:46 · ticket T10 lu (durcissement API, R-SEC-01 à 03), worktree .claude/worktrees/durcissement-api
- 17:48 · tests ciblés lancés avant code (test_securite_api + test_serveur) : 15 échecs, 35 erreurs (configurer absent) — rouge attendu ; basetemp .tmp/codo-1 créé dans le worktree (ignoré par git)
- 17:58 · code écrit : mission_data/securite.py (Garde + middleware ASGI), serveur.configurer et échange /?jeton, __main__ (secret, access_log coupé), api() avec X-Mission-Data et écran 401 (C-13)
- 17:56 · tests ciblés : 49 verts, 1 rouge (test_rsec02_chaque_lancement… : caplog capte le journal httpx du client de test, pas du serveur) ; message à Testo
- 17:56 · parcours navigateur réel vérifié (.tmp/codo-1/voir_flux.py : création, exécution, suppression OK) ; capture C-13 jugée (.tmp/codo-1/captures/session_expiree.png) ; outils/captures.py et captures_code.py adaptés à l'adresse à secret ; README mis à jour
- 17:56 · FIN : T10 codé, 49/50 tests ciblés verts, rouge restant dû au test (message Testo) ; non commité en attendant ; Piloto prévenu
- 18:03 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 18:04 · reprise : ticket 19:55 lu, worktree vérifié (code T10 non commité, tests Testo f957684 et d2e6710 présents)
- 18:05 · corrections écrites : websocket refusé (1008) + docstring MiddlewareGarde, docstring _session_valide, outils/captures.py ServeurLance (consoles lues en fils, attente bornée 60 s), captures_code.py aligné
- 18:08 · tests ciblés test_securite_api + test_serveur : 52 verts (dont websocket x2) ; essais manuels .tmp/codo-1/essai_lancer_serveur.py (adresse lue, arrêt, fils terminés) et essai_serveur_mort.py (mort : 0,1 s, silence : délai respecté) OK
- 18:09 · commit f4cab74 (code T10 complet) ; relecture demandée à Testo, Piloto prévenu ; statuts de ma boîte passés à fait
- 18:09 · FIN : T10 commité (f4cab74), 52/52 tests ciblés verts, en attente de la relecture de Testo puis de Securo
- 20:09 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 20:10 · T15 : code écrit (securite.py jeton+cookie distincts, serveur.py redirection fragment + docs coupées, app.js/outils.js stockage) ; lancement des tests ciblés
- 20:12 · 73 tests ciblés verts ; vérification des captures par la page
- 20:17 · commit e51773a (T15) ; captures.py passé (23 captures, sans erreur) ; revue Testo demandée
- 20:17 · FIN : T15 commité, 73/73 tests ciblés verts, en attente de la revue puis de Securo
- 20:59 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 20:59 · ticket T11 lu (échange sans pickle, HTML tableaux, lecture bornée, figures, mineurs T15), worktree .claude/worktrees/noyau-echange
- 21:05 · contrat lu (tests echange, noyau_echange, figures, page_jeton, securite_api ; specs noyau, menaces) ; lancement des tests ciblés avant code
- 21:09 · tests ciblés avant code : rouges attendus (module echange absent, ObjetNonTransmis absent, figures, page) ; décision : pickle gardé dans le sens serveur → noyau seulement (s3.sauvegarde injecte un pipeline entraîné ; le noyau exécute déjà le code du joueur), jamais dans le sens noyau → serveur
- 21:14 · mission_data/echange.py écrit (encoder, decoder, RefusEchange, figure_png) : test_echange 76/76 verts ; suite : rendu (grille + HTML côté serveur), noyau (ligne bornée, ObjetNonTransmis, figures), worker, missions
- 21:19 · code écrit : rendu (grille + html_tableau/completer côté serveur), noyau (ligne bornée, ObjetNonTransmis, figures vérifiées, M-NO-08), worker (echange.encoder), missions s2.baseline/s3.pipeline/s3.sauvegarde interrogées dans le noyau, 6 sites evaluer relancent ObjetNonTransmis, Partie.soumettre (M-NO-06 sans essai), redirection /#/, page (jeton après contrôle, figure écartée) ; lancement des tests ciblés
- 21:20 · test_echange + test_noyau_echange + test_rendu + test_noyau : 137 verts
- 21:25 · figures+page_jeton+securite_api+serveur+partie : 126 verts, 1 rouge (test_rsec22_api_aucune_figure_forgee : polyglotte[:40] = préfixe PNG commun avec la bonne figure, test contradictoire → Testo) ; repéré : ns.coude/ns.silhouette rangent des dict à clés entières, refusés par la liste fermée → banc ns sur titanic pour confirmer
- 21:27 · banc titanic complet (82 missions, 88 s) : 3 échecs, tous des dict à clés entières (ns.coude inerties, ns.silhouette silhouettes, rc.factorisation rmse) refusés par R-NO-10 → décision à demander ; type_objet d'une clé refusée précisé (« dict (clé int) ») ; captures lancées
- 21:30 · captures jugées (tableaux construits par le serveur identiques, figure écartée : note discrète à sa place) ; messages à Testo (test faux test_figures:294, contrat clés entières) et à Piloto (décision R-NO-10, points ouverts) ; pas de commit en attendant
- 21:30 · FIN : T11 codé dans noyau-echange, non commité ; 263/264 ciblés verts (rouge = test faux, Testo prévenu) ; banc titanic complet : 3 échecs dict à clés entières, décision R-NO-10 demandée à Piloto ; reprise : selon décision, élargir echange aux clés scalaires (liste de paires) ou rien, relancer test_figures + test_echange + banc ns/rc titanic, puis commit et demande de revue (Securo puis Testo)
- 21:37 · DÉBUT : tâche lancée ou reprise (marque posée par le garde-fou)
- 21:37 · reprise : ticket 21:50 lu (clés scalaires, M-NO-08, fin de T11) et message Testo 21:40 (feaaa11) ; travail T11 non commité présent dans noyau-echange
