# Plan de développement — Mission Data

> **Ce fichier est la source de vérité pour la reprise.** Si la session s'arrête sans prévenir, la suivante repart d'ici, pas de la mémoire de quiconque. Piloto met à jour la ligne d'un ticket **à chaque changement d'état, avant de lancer l'agent suivant**, et commite ce fichier sur `dev` à chaque ticket terminé.
>
> À la reprise : `node outils/etat-run.mjs` confronte ce plan à l'état réel (worktrees, commits, modifications non commitées, journaux des agents, appel Codex interrompu) et dit quoi relancer.

## Phases

| Phase | Intitulé | État | Début | Fin |
|---|---|---|---|---|
| 0 | Cadrage | faite | 2026-12-18 | 2026-12-18 |
| 1 | Conception (partielle : rétro-documentation à décider (adoption §6)) | en cours | 2026-12-18 |  |
| 2 | Charte et maquettes (partielle : carnet seulement) | en cours | 2026-12-18 |  |
| 3 | Plan et tickets | faite | 2026-12-18 | 2026-12-18 |
| 4 | Développement | faite | 2026-12-18 | 2026-12-18 |
| 5 | Recette (partielle : tests verts, pas de rapport, pas d'audit Securo) | en cours | 2026-12-18 | |
| 6 | Livraison | à faire | | |
| 7 | Rétrospective | à faire | | |

États d'une phase : `à faire`, `en cours`, `faite`.

## Tickets

| Id | Titre | Phase | Exigences | Dépend de | Niveau | Sécurité | Agent | Branche | État | Dernier commit | Mis à jour |
|---|---|---|---|---|---|---|---|---|---|---|---|
| T01 | Analyse des menaces de l'existant (R-SEC) — docs/securite/menaces.md | 5 | R-SEC | — |  |  | Securo |  | fait |  |  |
| T02 | Retours de Fef sur son test de l'ensemble. Retours du 2026-12-22 : (1) les cours ouvrent le notebook dans une autre application, ils doivent s'ouvrir dans le jeu (couvert par T09, R-CO-23 / EF-15, à vérifier sur dev après merge) ; (2) page des missions : le panneau gauche n'a pas de navigation, et les dernières compétences ainsi que la carte « Comment jouer » sont inaccessibles (à diagnostiquer, ticket à créer ; à traiter avec la charte T05) | 5 |  | — |  |  | Fef |  | en cours |  |  |
| T03 | Mission indisponible : cellule de code vide | 4 |  | — | courant |  |  | feature/mission-indisponible | fait (mergé sur dev, 2026-12-22) |  |  |
| T26 | Import de fichier durci (relevé par Securo, revue T16) : plafond de 100 Mo (R-SEC-06, validé par Fef, majeur : `serveur.py:238` copie sans plafond) ; nom côté client (R-SEC-07 : écrasement d un import du même nom, noms réservés Windows `CON.csv`) ; mineurs de Securo : `verif.py:54` texte d exception, test d identifiants forgés (`import-..\x.csv`, `exemple-../x`, `import-C:x.csv`). Test d abord (Testo), puis Codo, revue de Securo | 4 | R-SEC-06, R-SEC-07 | T16 | renfort | sensible | | feature/import-durci | fait : mergé sur dev (84ea6ce, 2 tours, Securo + Testo) | | 2026-12-23 |
| T27 | Barre du haut : 2 tests rouges sur dev depuis les merges de T14 et T09 (`test_t20_nom_de_client_long[900]`, `test_t24_quitter_une_mission`) ; test `test_rco22` instable (accueil tardif) | 4 | | T09, T14 | courant | | Codo-2 | feature/barre-haut-regressions | fait : mergé sur dev (6e893d2, 2 tours, Testo + Securo + Concepto) | | 2026-12-23 |
| T25 | Page des missions (retour de Fef 2026-12-22, majeur) : le panneau latéral `.lateral` (`campagne.js:94`, `style.css:219`) est collant (`sticky`) mais plus haut que l'écran : les cartes « Compétences » et « Comment jouer » ne sont pas atteignables ; le panneau de droite (confirmé par Fef) n'a pas de navigation. **Périmètre élargi (Fef) : vérifier tous les écrans** : audit des contenus inatteignables, y compris les autres panneaux collants (`.panneau-cible` style.css:183, `.cote` :645) à toutes les hauteurs de fenêtre (900×600 à 1080) ; Testo écrit un test de hauteur par écran (tout bloc latéral atteignable par défilement), puis Codo corrige ; captures par Exécuto | 4 | | T19 | courant | | | feature/page-missions | fait : mergé sur dev (4dbf5df, 2 tours, Securo + Testo) ; captures d'Exécuto à faire | | 2026-12-23 |
| T04 | Entraînement libre (CONCEPTION.md §Principe de jeu, point 5) : spécification puis construction | 4 | | T08, T12 | renfort | | | feature/entrainement-libre | à faire (version suivante, décision de Fef 2026-12-23) | | |
| T05 | Charte globale et maquettes de tous les écrans (Grapho), puis jugement sur captures | 2 | | T08 | | | Grapho | | à faire (version suivante, décision de Fef 2026-12-23) | | |
| T06 | Audit de sécurité avant livraison (API locale, Origin/Host, /api/analyser) | 5 | R-SEC | T01, T10 |  | sensible | Securo |  | à faire |  |  |
| T07 | Livraison : merge dev → main, tag v0.1.0, accord de Fef | 6 |  | T02, T06 |  |  | Piloto |  | bloqué |  |  |
| T08 | Rétro-documentation : docs/cdc.md, docs/stack.md, docs/criteres-comprehension.md, glossaire ; spécification de l'entraînement libre | 1 | | — | | | Concepto | | fait | | |
| T09 | Cours dans le jeu : cours tirés et adaptés des notebooks ; bouton « Cours » conservé, sans lire hors du projet | 4 | | T08 | courant | | | feature/cours | fait (mergé sur dev a80e316, 2026-12-23) | 36ce274 | | 2026-12-22 |
| T10 | Durcissement de l'API locale : contrôle Host, secret de session, anti-intersites (R-SEC-01 à 03), avant tout autre ticket touchant serveur.py | 4 | R-SEC-01, R-SEC-02, R-SEC-03 | T01 | renfort | sensible | Testo | feature/durcissement-api | fait | | |
| T11 | Noyau : format d'échange sans pickle côté serveur, sorties HTML assainies, lecture bornée (R-SEC-12, 22, 23) + mineurs T15 | 4 | R-SEC-12, R-SEC-22, R-SEC-23 | T10 | renfort | sensible | Codo-1 | feature/noyau-echange | fait (mergé sur dev c32d2cb, 2026-12-22 00:40) | | |
| T12 | Noyau confiné (niveaux A et B fusionnés, prototype de T13 réutilisé) : jeton restreint, Job Object, travail/ seul inscriptible, lecture confinée, environnement fermé, vérification avant cellule ; R-SEC-17 à 21, 24, 25 | 4 | R-SEC-17 à 21, R-SEC-24, R-SEC-25 | T11 | renfort | sensible | Securo | feature/noyau-confine | fait (mergé sur dev, 2026-12-22 ; reste : captures de l écran de préparation, tests à froid, ADR-0003) | | |
| T13 | Prototype du niveau B (mesures, module réutilisable) : mergé sur dev | 4 | R-SEC-25 | T01 | renfort | sensible | | feature/proto-niveau-b | fait | | |
| T14 | Pare-feu : règle posée une fois en administrateur pour couper le réseau du noyau, avec assistant et message au joueur (Q-01 acceptée) | 4 | R-SEC | T12 | renfort | sensible | | feature/noyau-pare-feu | accepté par Testo et Securo (a0337bd) ; mergé sur dev le 2026-12-22 (T22 absorbé) | | |
| T15 | Mineurs de la revue T10 : jeton aussi en en-tête (cookie lisible par un autre port local, R-SEC-02 à réviser), pages /docs /redoc /openapi.json désactivées (R-SEC-16) | 4 | R-SEC-02, R-SEC-16 | T10 | courant | sensible | | feature/durcissement-api-2 | fait | | |
| T16 | Messages d erreur expliqués au joueur (inclure POST /api/lettre : lit n importe quel chemin, texte brut d exception, serveur.py:211 ; R-SEC-05, R-SEC-11) (erreurs Python, erreurs du jeu) : spécification puis construction | 4 | à créer (T08 bis) | T08 bis | courant | sensible | | feature/erreurs-expliquees | fait : mergé sur dev (79aec9a, 2026-12-23), accepté par Testo et Securo ; reste : merge après T09 (liens de cours, WinError 10013 à unifier avec T14) | | |
| T17 | Scénario d'introduction : le joueur arrive par un contexte métier bien explicité (cabinet, client, mission) ; spécification, maquettes, construction | 4 | à créer (T08 bis) | T08 bis | renfort | | | feature/scenario-intro | fait (mergé sur dev 7a89529, 2026-12-22) | | |
| T18 | Performance : le premier `GET /api/parties` d'une partie neuve prend 12,5 s (calcul des missions jouables dans `Partie.resume`, aussi le premier affichage de l'accueil) ; mesurer, mettre en cache ou calculer en tâche de fond | 4 | à créer (revue T11) | T17 | courant | | | feature/accueil-rapide | fait (mergé sur dev, 2026-12-22) | | |
| T19 | Outils de captures (`outils/captures.py`, `captures_code.py`) mis à jour pour l'introduction, la lettre et l'ordre de mission du nouvel accueil | 4 | à créer (T17) | T17 | courant | | | feature/captures-recit | fait (mergé sur dev, 2026-12-22) | | |
| T20 | Barre du haut à 900 px : « Mission Data » et « 70 XP » passent sur deux lignes, fil d'Ariane tronqué (capture 26_epilogue_900) ; la barre se replie proprement | 4 | | T19 | courant | | | feature/barre-haut | fait (mergé sur dev, 2026-12-22 ; barre d avant-partie non couverte par le test) | | |
| T21 | Performance (suite de T18) : création d'une partie 6-10 s (au lieu de 0,3 s), carte 0,7-2,7 s à chaque affichage, première carte d'une partie rouverte ≈ 9 s (`s2.variables` à froid) ; indicateur de progression ou calcul plus léger | 4 | | T18 | courant | | | feature/accueil-rapide-2 | à faire (version suivante, décision de Fef 2026-12-23) | | |
| T22 | Page d'aide « Ce que le bac à sable protège » (R-NO-13, textes T-1 à T-C de docs/specs/noyau.md, composés selon l'état mesuré) et liens depuis l'indicateur du noyau, l'écran de préparation et les refus M-NO-01 à 03, 11, 14 (maquette `bac-a-sable.html`) | 4 | R-NO-13, R-SEC-26 | T12, T14 | courant | | | feature/aide-bac-a-sable | à faire | | |
| T23 | Démarrage du noyau confiné trop long : 1re mission d'un serveur 12-13 s à chaud (noyau prêt ensuite 1,5 s), ~130 s à froid (1er démarrage, disque froid), 2e serveur ~48 s, 3e ~35 s (mesures Testo 11:25) ; profiler les phases (copie de l'interpréteur et de Lib, propagation des droits, préambule, polices matplotlib, imports) et réduire sans affaiblir R-SEC-17 à 25 ; cible : 1re mission < 5 s à chaud, premier lancement annoncé et borné | 4 | R-NO-14, R-SEC | T12 | renfort | sensible | | feature/demarrage-noyau | fait (mergé sur dev, 2026-12-22) | a8f1ff2 | 2026-12-22 |
| T24 | Rechargement (F5) d'une page mission : la barre affichée est celle de l'accueil pendant 12 s et plus de 2 min au 1er démarrage ; `majBarre` dès la réponse de `GET /api/parties/{pid}` (qui ne prend pas le verrou) | 4 | | T23 | courant | | | feature/barre-rechargement | fait (mergé sur dev, 2026-12-22) | cb13f9f | | 2026-12-22 |
| T28 | Mineurs groupés, reportés à la version suivante (décision de Fef 2026-12-23, après avoir été proposés en v1) : M1 (`mission.js:424/452` : appeler `gardeDePage`), M-T26a (lien « Choisir un autre fichier » inactif sur l'accueil), M-T27 (titre de la page entre 761 et 780 px), M-T14 (`aide.js:32-33` : l'aide s'affiche par-dessus l'accueil si le joueur la quitte avant la réponse), M2 (`verif.py:59` : chemins hors Windows, R-SEC-11), M3 (`serveur.py:250` : extension en minuscules), M4 (`PLAFOND_IMPORT` écrit deux fois : test d'égalité + test du contrôle avant envoi), M5 (`reception.py:62` : limiter les en-têtes de partie), M6 (nom montré au joueur testé dans la lettre et la partie créée). Hors ticket, reportés à la version suivante : M-T09 (cours), M-T16. Test d'abord (Testo), puis Codo | 4 | R-SEC-11 | T25, T26, T27 | courant | sensible | | feature/mineurs-v1 | à faire (version suivante, décision de Fef 2026-12-23) | | |
| T29 | Correctifs de rendu, page des missions et guide des erreurs (jugement de Grapho, graphisme/jugements/2026-12-23-panneaux-et-cours.md, majeurs 1 à 3 ; Fef 2026-12-23) : (1) à 900×600 « Comment jouer » et le barème n'arrivent qu'à ~6520 px : les rendre visibles près du premier appel à jouer ; (2) mission indisponible : titre et raison lisibles (contraste, C-03), indisponibilité signalée autrement que par un texte blanchi ; (3) guide des erreurs : plus de seconde barre de défilement dans la liste (`.liste-guide`, style.css:902), navigation des fiches explicite. Test d'abord (Testo : mesure aussi les éléments contenus dans les panneaux), puis Codo ; captures de contrôle par Exécuto | 4 | C-03 | T25 | courant | | | feature/rendu-missions-guide | fait (mergé 431d7ea) | | |
| T30 | Correctifs de rendu, cours (jugement de Grapho, mêmes références, majeurs 4 à 6 ; Fef 2026-12-23) : (4) cours hors partie à 900 px : sommaire et « Tous les cours » restent à portée pendant la lecture d'une section ; (5) cours ouvert depuis une mission à 900 px : le panneau de 560 px ne coupe plus l'énoncé ni ne masque le carnet (vue distincte avec retour visible, ou largeur bornée) ; (6) figure du cours : largeur de lecture utile (~760 px) et graduations d'au moins 10 px. Mineurs de Grapho à reprendre si le fichier est touché (M-G1, M-G2). Test d'abord (Testo), puis Codo ; captures par Exécuto | 4 | R-CO-23 | T09, T25 | courant | | | feature/rendu-cours-900px | fait (mergé 9eb7fd4) | | |
| T31 | Correctif, copie d'un exemple du cours dans le carnet (jugement de Grapho, majeur 7 ; Fef 2026-12-23) : la cellule copiée lit `assurance.csv` alors que la mission fournit `CHEMIN` ; rendre visible, dans la cellule et dans le message de confirmation, que le fichier est à remplacer (ou substituer `CHEMIN` quand une mission est ouverte). Test d'abord (Testo), puis Codo | 4 | R-CO-23 | T09 | courant | | | feature/carnet-copie-exemple | fait (mergé 5ddbe48) | | fait : mergé sur dev (5ddbe48, 2 tours, Testo + Concepto) |
| T32 | Barre du haut qui disparaît sur les pages longues (relevé par Codo-2 à la revue de T30, majeur ; Fef 2026-12-23) : `html, body { height: 100% }` (`style.css:37`) fait sortir la barre de l'écran dès qu'on a défilé d'une hauteur de fenêtre ; correction probable `body { min-height: 100% }`. Test d'abord (Testo : barre visible après défilement sur chaque écran long, aux 4 tailles ; relire `test_barre_haut`, `test_panneaux_lateraux`), puis Codo ; retirer le contournement posé par T30 sur la bande du sommaire si la correction le rend inutile. **Ajout (Piloto, 2026-12-23, relevé par Codo-1)** : régression de T29 sur dev, `test_barre_haut` (`carte-1280`, `epilogue-1280`) rouge : la page déborde de 11 px à droite au-delà de 1050 px, car les jauges de la colonne latérale (`div.domaines`, T29) prennent la grille globale `.domaines` de la page Compétences (`style.css:592`, colonnes ≥ 360 px) dans une colonne de 282 px ; correction probable en une ligne, à faire en tour 2 de T32. Dépend du merge de T30 (même fichier `style.css`) | 4 | | T30 | courant | | | feature/barre-haut-pages-longues | fait (mergé 2b73c6f) | | fait : mergé sur dev (2b73c6f, 3 tours, Testo ; régression de T29 corrigée au passage) |

États d'un ticket :

| État | Signification | Agent attendu |
|---|---|---|
| `à faire` | pas commencé | — |
| `tests` | Testo écrit les tests dans le worktree | Testo |
| `code` | Codo implémente | Codo-N |
| `revue` | les relecteurs relisent le même commit figé (`node outils/revue.mjs etat`) | Testo, et selon le ticket Securo, Concepto |
| `corrections` | Codo applique la liste unique des corrections | Codo-N |
| `sécurité` | Securo seul relit les corrections de sécurité d'un ticket `sensible` | Securo |
| `fait` | mergé dans `dev` | — |
| `bloqué` | en attente d'une décision ou d'un autre ticket ; la raison est dans le journal de run | — |

Colonne **Niveau** : `courant` ou `renfort` ; elle décide du sous-agent qui code le ticket (`codo` ou `codo-renfort`, voir les consignes de Piloto). Les tickets sans code laissent la colonne vide.

Colonne **Sécurité** : `sensible` pour un ticket qui touche une surface d'entrée, l'authentification ou les droits, les fichiers, le réseau, les secrets, les dépendances, la communication entre processus ou les données personnelles ; `attention` (ou `sensible, attention`) s'il crée ou change un point d'attention du projet ; vide sinon. La sévérité de sécurité (`configuration/phases.md`) dit lesquels Securo relit en plus de Testo : `attention` à `essentielle`, les deux à `équilibrée`, tous les tickets à `stricte`.

Colonne **Agent** : l'agent qui a la main maintenant (`Testo`, `Codo-1`…) ; pendant les revues, tous les relecteurs qui n'ont pas rendu leur verdict (`Testo, Securo`). Colonne **Branche** : `feature/<sujet>`, dont le worktree est `.claude/worktrees/<sujet>/`. Les tickets de conception ou de graphisme sans branche laissent la colonne vide.

## Version suivante

Demandes et idées arrivées pendant le développement, gardées pour après (consignes de Piloto, « Estimations et version suivante »). Elles ne comptent pas dans les tickets de la version en cours.

| Demande | Origine | Raison du report |
|---|---|---|
