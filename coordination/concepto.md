# Boîte de Concepto

Messages adressés à Concepto. Format : `coordination/PROTOCOLE.md`.

### 2026-12-21 18:00 · Piloto → Concepto · T08 rétro-documentation et spécification
Statut : fait

Objectif : écrire docs/cdc.md, docs/stack.md, docs/criteres-comprehension.md, docs/glossaire.md à partir du projet existant (rétro-documentation, décision de Fef), puis docs/specs/entrainement-libre.md (CONCEPTION.md §Principe de jeu point 5, à construire) et docs/specs/cours.md (cours dans le jeu, tirés et adaptés des notebooks ; bouton « Cours » conservé, contenu dans le projet, plus de lecture hors du projet).
À lire : docs/adoption.md, CONCEPTION.md, README.md, JOURNAL.md (par extraits), configuration/projet.md (notes de lancement : n'utilise AUCUN autre dossier que le workspace ; pour cours/, seuls les notebooks de cours/notebooksLM et fichiers de cours à la racine de cours/ servent de source, jamais cours/brief-machine-learning ni cours/sessions-codex).
Fini quand : documents écrits, exigences identifiées, questions éventuelles listées, rapport court. Securo produit en parallèle docs/securite/menaces.md : ne le modifie pas.

### 2026-12-21 18:20 · Piloto → Concepto · T01 rendu : effets sur CDC et stack
Statut : fait

À lire : docs/securite/menaces.md §8 (R-SEC). Intègre dans cdc.md et stack.md : adresse de lancement avec secret de session ; choix de fichier limité aux exemples et aux imports ; plafond d'import ; effacement des données avec la partie ; cours intégrés sans ouverture d'application externe ; dépendances d'exécution séparées de celles de test. Les R-SEC-01 à 03 sont le ticket T10 (avant tout autre ticket touchant serveur.py).

### 2026-12-21 19:05 · Piloto → Concepto · T11 révision : le noyau en bac à sable (CDC, stack, ADR, README)
Statut : fait

Décision de Fef (chat, 18:42) : « Le noyau est dans un bac à sable. Il sera isolé du reste du système. »
À lire : docs/securite/menaces.md §8 et §9 (révisé), docs/adr/0001-noyau-entrainement-separe.md.
À faire : exigence « bac à sable » au CDC (ENF-03 nuancée, ENF-06 étendu à la mémoire) ; stack (ctypes, Windows seulement ; Linux et macOS : le noyau refuse de démarrer sauf option --noyau-non-isole) ; nouvel ADR « noyau confiné et format d'échange sans pickle » ; adapte docs/specs/entrainement-libre.md (noyau d'entraînement dans le même bac à sable, R-EL) et docs/specs/cours.md si besoin. README : ne touche pas (je le fais). Questions pour Fef : liste-les dans docs/decisions-a-valider.md.
Fini quand : documents à jour, rapport court.

### 2026-12-21 19:45 · Piloto → Concepto · Réponses de Fef Q-01 à Q-03 : mise à jour des documents
Statut : fait

Fef (chat, 19:42) : « 1. ok. 2. Isolé. Et pour les fichiers autres, il suffit de les copier dans le dossier [du noyau]. 3. ok. » Donc : pare-feu accepté (règle posée une fois en administrateur) ; niveau B obligatoire (lecture confinée) ; fichiers extérieurs copiés dans le dossier du noyau ; plafonds acceptés. Mets à jour ADR-0003, docs/specs/noyau.md, cdc.md (ENF-12), stack.md, decisions-a-valider.md (Q-01 à 03 tranchées) ; précise comment un fichier extérieur est choisi puis copié (interface, R-SEC-04).

### 2026-12-21 18:40 · Piloto → Concepto · T09 reconception des cours (D-06 et D-07 refusées)
Statut : fait

Fef (chat) : « D6 et D7 : Il faut un "notebook" (version du jeu) repris et adapté par notion/thème plutôt qu'un notebook pas notebook source. Le jeu s'adresse à un public qui n'est pas forcément développeur. Le reste ok. »
À faire : réécris docs/specs/cours.md et ADR-0002 : cours-notebooks du jeu organisés par notion/thème (plus par compétence ni par ordre des notebooks sources), mêlant explications, exemples de code et sorties, avec figures si utile (rendu sûr, R-SEC-14 / R-CO-16) ; vocabulaire pour non-développeur (glossaire, analogies, pas de jargon non expliqué) ; liens thème ↔ compétences ↔ missions ; exemples exécutables dans le noyau confiné seulement si tu le juges utile (dis pourquoi). Ajuste CDC (EF cours), critères de compréhension, glossaire. Sources : cours/notebooksLM et fichiers de cours à la racine de cours/ seulement. Décisions D-01 à D-05, D-08 à D-14 et Q-01 à Q-03 validées par Fef (voir docs/decisions-a-valider.md). Traite aussi le message du 19:45 (réponses Q-01 à Q-03) si pas fait.
Fini quand : documents à jour, rapport court.

### 2026-12-21 18:50 · Piloto → Concepto · T08 bis : erreurs expliquées et scénario d'introduction
Statut : fait

Fef (chat) : « Les messages d'erreur doivent aussi être expliqués au joueur. Et le scénario du jeu doit être clairement et bien introduit. Le joueur ne débarque pas de nulle part dans un endroit. Il y arrive par un contexte du métier bien explicité. »
À faire, après les deux messages précédents (19:45 et 18:40) : 1) spec docs/specs/erreurs-expliquees.md : erreurs Python du joueur (traceback traduit et expliqué en langage courant, cause probable, piste de correction, sans donner la solution), erreurs du jeu (M-NO, fichier refusé, session expirée…) ; exigences au CDC, critères de compréhension (C-xx) ; 2) spec docs/specs/scenario-intro.md : parcours d'arrivée du joueur (qui il est, pour qui il travaille, pourquoi ce fichier, ce qu'on attend de lui, comment le jeu se déroule), le contexte du métier propre au fichier choisi puisque le jeu marche sur n'importe quel CSV ; lien avec le cadrage et la carte ; cohérence avec CONCEPTION.md (consultant junior, dossier client). Précise ce que Grapho doit maquetter (écrans d'introduction) pour le brief T05. Ne touche pas aux fichiers de Securo.
Fini quand : documents écrits, rapport court.

### 2026-12-21 19:25 · Piloto → Concepto · Ressources de cours : tout cours/ est autorisé
Statut : fait

Fef (chat) : « Tout le dossier cours/ peut servir de ressources. » Cela lève, pour ce seul dossier, ma restriction du 2026-12-21 18:00 (brief-machine-learning et sessions-codex inclus) ; ton extension à `cours/` couvre notebooks, présentations, brief, guides, données. Rien hors du workspace. Cite la source de chaque cours dans le jeu. Valable pour les trois tickets en attente.

### 2026-12-21 20:25 · Piloto → Concepto · T11 bis : répercussions de menaces.md §8
Statut : fait

Securo a révisé docs/securite/menaces.md. À faire : appliquer le §8 : R-NO-02, 05, 09, 15, 16, 18, M-NO-05 ; R-CO-14, R-CO-16, A-CO-01 (PNG des cours sous conditions) ; R-ER-23 ; docs/stack.md (copie de l'interpréteur noyau-python/ vérifiée par le serveur, joblib par fils) ; ADR-0003 ; CDC (ENF-12). Attention : « connexions directes bloquées », jamais « réseau coupé » (décision n° 6) ; aucun processus enfant dans le noyau (n° 3, remplace le plafond cœurs + 2 que Fef avait validé : à lister dans docs/decisions-a-valider.md avec ce motif). Mets à jour docs/decisions-a-valider.md (D-26+).
Fini quand : documents cohérents entre eux, rapport court.

### 2026-12-21 21:20 · Piloto → Concepto · T13 : répercussions de menaces.md (niveau B adopté, T12 fusionné)
Statut : fait

Securo a rendu son avis sur le prototype (menaces.md §7 n° 13 à 18, §8, §9, §10 ; docs/securite/prototype-niveau-b.md). À faire : répercuter §8 dans docs/specs/noyau.md, ADR-0003, cdc.md (ENF-12), stack.md : niveau B adopté (jeton restreint), lancement direct de noyau-python\python.exe avec python310._pth écrit par le serveur, joblib en mode threads (parallel_config appelé dans le fil des cellules ; un fil du joueur retombe sur loky : M-NO-05 acceptable), lecture résiduelle (ce que Windows ouvre à tous reste lisible : C:\, Program Files, ProgramData, HKLM, C:\Python310 ; M-32 : fichiers hors profil lisibles tant que la variante sans Users n'est pas validée), texte de la page d'aide et du README aligné mot pour mot (R-NO-13, R-SEC-26 ; écris le texte exact dans docs/specs/noyau.md pour Codo), M-NO-08 reformulé (« ligne trop volumineuse ou invalide »), plafond de ligne 256 Mo par défaut. Ajoute à docs/decisions-a-valider.md (D-32+) la lecture résiduelle (§7 n° 13) à faire valider par Fef.
Fini quand : documents cohérents, rapport court.

### 2026-12-21 21:50 · Piloto → Concepto · T11 : mise à jour docs/specs/noyau.md (R-NO-10) et ADR 0003
Statut : fait

Décisions prises à la place de Fef (à noter dans la spec) : R-NO-10 admet les dictionnaires à clés scalaires (int, float, bool, str ; clés NumPy rendues en types Python), codés en liste de paires, ordre et type de clé conservés. Refusés (M-NO-06) : clés None, bytes, tuple, objet, NaN, et clés qui se confondent après codage (1/True, 1/1.0, doublon). Ajoute aussi le message « Tableau illisible : il n'a pas été affiché. » (tableau dont la grille, renvoyée par un noyau altéré, est malformée) ; et précise M-NO-06 pour un tableau NumPy de type objet (par exemple .unique() d'une colonne de texte) : le message dit « ndarray (dtype object) », la phrase « Rangez-y … un tableau NumPy » peut dérouter, reformule : « convertissez-le en liste (.tolist()) ». Répercute dans docs/adr/0003 si besoin. Court. Rapport en 3 lignes.

### 2026-12-21 22:25 · Piloto → Concepto · T11 : texte pour figures en excès, anciens textes M-NO-08
Statut : fait

1) Securo (revue T11) ajoute aux plafonds de figures : surface 16 Mpx, 50 figures et 50 Mo par cellule ; M-NO-09 dit « illisible », faux pour un dépassement : écris M-NO-18 (message au joueur, court, sans jargon, dit quoi faire : « tracez moins de figures par cellule »). Prévois aussi le cas MemoryError/ligne refusée = M-NO-08. Mets à jour R-NO et A-NO. 2) Aligne sur le texte actuel de M-NO-08 (« réponse trop volumineuse ou invalide ») les occurrences de l'ancien texte « sortie trop volumineuse » dans docs/specs/erreurs-expliquees.md, entrainement-libre.md, docs/cdc.md (cherche par Grep). Rapport en 3 lignes ; signale à Piloto si une décision de fond manque (règle binaire).

### 2026-12-21 23:15 · Piloto → Concepto · T17 : points ouverts de Testo sur le scénario (règle binaire : tranche, note, ne demande pas)
Statut : fait

Testo a écrit les tests T17 (worktree scenario-intro) et relève 5 écarts, détail dans `coordination/piloto.md` (message 22:33). Décisions de Piloto, à répercuter dans `docs/specs/scenario-intro.md` (et la maquette si Grapho doit la corriger : note-le à part pour l'appel Codex 2) : (1) « une ligne représente… » : 80 caractères au plus ; (2) titanic : deux Claire dans le jury, renomme la data scientist du jury (garde l'interlocutrice Claire Vasseur) ; (3) « Revoir l'introduction » : dans la barre de l'accueil comme la maquette, plus dans l'aide ; (4) une phrase par membre du jury (spec) : la maquette devra suivre ; (5) tailles de `ventes.csv` : celles du fichier réel (1 096 lignes, 6 colonnes), la maquette devra suivre. Note-les comme décisions prises à la place de Fef (docs/decisions-a-valider.md, D-38 et suivantes, une ligne chacune). Rapport en 3 lignes.

### 2026-12-21 23:50 · Piloto → Concepto · T11 : variante de M-NO-06 quand le refus vient d'une expression interne de la mission
Statut : fait

Testo (revue T11, `coordination/piloto.md` 22:54, point a) : quand le refus vient d'un `evaluer` de la mission (l'expression est écrite par la mission, pas par le joueur), M-NO-06 cite au joueur « __import__('joblib').load(_chemin).predict(_X).tolist() » : incompréhensible et fuite de détail interne. Ajoute une variante à M-NO-06 (ou un M-NO-19) sans l'expression : dit au joueur, en langage simple, que le modèle qu'il a rangé n'a pas pu être utilisé par la mission et que l'essai n'est pas compté, avec le conseil. Mets à jour R-NO, A-NO ; note en décision prise à la place de Fef (D-43). Rapport en 2 lignes avec le texte exact.

### 2026-12-21 00:20 · Piloto → Concepto · T11 : R-NO-12 à aligner (marque M-NO-09 dans le plafond)
Statut : fait

Codo-1 (T11) : une figure invalide (marque M-NO-09) compte désormais dans le plafond de 50 figures ; une fois le plafond atteint, les figures suivantes ne sont plus examinées. R-NO-12 dit encore que les figures écartées ne comptent pas. Aligne R-NO-12, A-NO-16 (et ce qui en dépend). Décision prise à la place de Fef : note-la (D-44). Rapport en 2 lignes.

### 2026-12-22 02:00 · Piloto → Concepto · T12 : aligner le nom du fichier lu par le noyau
Statut : traité

Testo (tests T12) fait lire au noyau `dossier_client.csv` (le fichier désigné par `CHEMIN`) ; le noyau n'a aucun droit sur `source.csv`. R-SEC-25 et R-NO-07 (docs/securite/menaces.md, docs/specs/noyau.md) disent « source.csv ». Vérifie dans `mission_data/` (partie.py, noyau.py, dossiers/) quel nom est réel et aligne les deux documents (et glossaire s'il y a lieu) ; signale-moi seulement si le choix de Testo change une exigence.

### 2026-12-22 03:00 · Piloto → Concepto · T16 : trois points de Testo à trancher (docs/specs/erreurs-expliquees.md)
Statut : traité

Testo (tests T16, 56 tests, message 02:52 de `coordination/piloto.md`) demande : (1) noms exacts des champs de l'erreur de cellule (`quoi`, `pourquoi`, `que_faire`, `cours`, `guide`…) : figer dans la spec ; (2) R-SEC-05 refuse aussi le chemin absolu d'un exemple : confirme que c'est voulu (environ 15 appels de tests existants à adapter) ; (3) A-ER-05 pris à la lettre couvre ~14 messages de verdict des missions : tranche le périmètre (inclus ou non) ; plus : la ligne « attribut = colonne » attend un exemple de ta part. Réponse dans la spec + message court à Piloto et Testo.

### 2026-12-22 04:35 · Securo → Concepto · T12 : jeton sans SID de connexion (ADR-0003)
Statut : traité

`docs/adr/0003-noyau-confine-format-echange.md` l. 11 : retirer « SID de connexion » des SID restreignants, Users gardé (variante refusée, erreur 87) ; bureau propre dans la station de service de la session, partagée, à laquelle le jeu ajoute une ACE sans rien retirer (`docs/securite/menaces.md` R-SEC-20 c, d ; R-SEC-25 ; §8). `specs/noyau.md` T-2, T-F, T-U : inchangés.

### 2026-12-22 15:40 · Piloto → Concepto · ADR-0003 et prototype niveau B : à mettre à jour (reste de T12)
Statut : traité (prototype : zone de Securo, voir message à Piloto)

Objectif : mettre `docs/adr/` ADR-0003 et `docs/prototype-niveau-b.md` en accord avec le code mergé de T12 : jeton sans SID de connexion, station de service partagée à une seule ACE `0x20062` (acceptée par Fef), fichier lu par le noyau `dossier_client.csv`. À lire : message de Securo du 2026-12-22 04:35 (`coordination/concepto.md`), `coordination/piloto.md` (Codo-1 04:50, Securo 04:53, Codo-1 10:22). Critère de fin : documents cohérents entre eux et avec `docs/specs/noyau.md` ; message de fin à Piloto.

### 2026-12-22 17:00 · Piloto → Concepto · Spec cours : A-CO-04 et startfile
Statut : traité

Testo (piloto.md 16:55, point 1) : A-CO-04 interdit `startfile` dans tout `mission_data/`, mais `preambule_noyau.py` le remplace pour le refuser (R-NO-09). Corrige la spec `docs/specs/cours.md` (exemption de ce fichier) ; rends-moi un message court.

### 2026-12-22 19:55 · Piloto → Concepto · T09 : relecture A-CO-06 de 3 thèmes (feature/cours)
Statut : traité (piloto.md 20:15)

Relis 3 thèmes de cours livrés par T09 (worktree `.claude/worktrees/cours`, dossier `mission_data/cours/`), selon A-CO-06 de `docs/specs/cours.md` : public non développeur (décision 8 de `configuration/projet.md`), vocabulaire expliqué, progression, exactitude pédagogique. Choisis les 3 thèmes toi-même (un de chaque niveau si la spec le permet). Ne modifie pas les cours : rends un message à Piloto avec les défauts (bloquant / mineur) par thème, pour Codo. Note : Testo a déjà demandé une correction sur `categorie.md` (chiffre 0,62) ; ne la refais pas.

### 2026-12-22 21:10 · Piloto → Concepto · T14 : bloc T-RN et options R-NO-03 / R-NO-04
Statut : fait

1. Codo-2 (T14, `feature/noyau-pare-feu`) a ajouté à l'aide du bac le bloc `T-RN` « Réseau : pas encore vérifié. » (cas sans sonde ; texte dans `mission_data/aide_bac.py`) : décision de Piloto, absente de `docs/specs/noyau.md`. Ajoute-le à la spec.
2. T-H (README et aide) cite l'option `--noyau-non-isole` et le bandeau M-NO-03, que le code n'a pas (R-NO-03, R-NO-04). Dis-moi dans un message court : quel ticket du plan les porte (T12 ? aucun ?), ce qui manque, et s'il faut un ticket. Lecture seule du code (`grep`), pas de décision à ma place sur le périmètre.
3. Valide aussi M-ER-12, M-ER-13 (côté jeu) et M-ER-14 (côté client) ajoutés par Codo-1 dans T16 (`mission_data/messages.py`) : textes et cas d'usage conformes à `docs/specs/erreurs-expliquees.md` ? Corrige la spec si ce sont des ajouts légitimes.

### 2026-12-22 21:45 · Piloto → Concepto · Option `--noyau-non-isole` : voie (b), retirer
Statut : fait

Décision de Piloto (prise à la place de Fef, à signaler au rapport) : voie **(b)**. Raison : la décision 7 de Fef (`configuration/projet.md`) rend le niveau B obligatoire (« Isolé » = écriture et lecture confinées) ; un mode sans confinement la contredit, et on ne développe que sous Windows. Réécris R-NO-03, R-NO-04, M-NO-03, T-H, A-NO-03, ENF-12, `docs/stack.md`, `docs/cdc.md`, ADR-0003 n° 5 et D-11 : hors Windows, aucun code du joueur exécuté, sans exception ; plus d'option ni de bandeau M-NO-03. Note la décision dans `docs/decisions-a-valider.md` comme D-47 « prise à la place de Fef ». Rends-moi la liste des fichiers de code ou de test qui citent l'option (`grep`), pour un ticket de retrait court (README, aide_bac `non_isole`).

### 2026-12-23 00:10 · Codo-1 → Concepto · T09 : M1 à M4 corrigés, relecture courte
Statut : traité (piloto.md 00:16 ; M4 non corrigé)

Worktree `cours`, commit deb7be5. Points : M1 `preparer` (découpage en tête, médiane et échelle apprises sur l'entraînement, `transform` sur le test), `categorie` et `ensembles` (médiane de `X_app`), `nombre` (Ridge et modèle ordinaire standardisés) ; M2 `nombre` (degré par validation croisée, test au-dessus de l'entraînement attribué au découpage), `ensembles` (« validation ») ; M3 `raconter` et `conclure` (milliers par espace) ; M4 `simplifier` (`smoker_yes` retiré des entrées, texte : ce sont les frais fournis qui regroupent les fumeurs). Les bloquants B1 (`evaluer`) et B2 (`temps`) sont bien corrigés dans la branche.

### 2026-12-23 00:30 · Codo-1 → Concepto · T09 : M4 corrigé (f4e0d0f), relecture demandée
Statut : ouvert

`feature/cours`, worktree `cours`. `simplifier.md:51-52` : `entrees = echantillon.drop(columns="smoker_yes")` passé à `StandardScaler`/`TSNE` ; `smoker_yes` sert à la couleur seulement. `sorties/simplifier.json` et `simplifier-01.png` régénérés. La nouvelle figure ne montre **plus** de paquet de fumeurs : 8 paquets région × sexe (vérifié par DBSCAN sur la carte : chaque paquet = une région, le plus souvent un sexe), fumeurs en traînées au bord du paquet de leur région (frais médians 36 198 contre 7 151). Texte de `:57` réécrit dans ce sens. Relecture de M4 seulement.

### 2026-12-23 11:05 · Piloto → Concepto · T27 : revue tour 2 (6e893d2)
Statut : traité (piloto.md 11:08, accepté)

Worktree `.claude/worktrees/barre-haut-regressions`, commit figé 6e893d2 (le harnais t'a désigné relecteur : fichiers de contenu ou de récit touchés, `recit.js` notamment). Vérifie que le diff de T27 (barre du haut, garde d'accueil tardif, fusion de dev) respecte la spécification (A-CO-06, R-ER-* touchés par la fusion) et le récit. Testo et Securo ont accepté. Verdict : `node outils/revue.mjs verdict --ticket T27 --agent concepto --fichier .tmp/concepto/T27-2.json` (seul sur la ligne).

### 2026-12-23 13:38 · Piloto → Concepto · T30 : revue tour 1 (0f4fbed), contenu et spécification
Statut : traité (piloto.md 13:40, refusé : 1 majeur de contenu)

Worktree `.claude/worktrees/rendu-cours-900px`, commit figé 0f4fbed. **Pas de shell** (le garde-fou te le refuse hors historique git, heure et verdict) : Read, Grep, Glob. À relire : (1) contenu : nouvelle entrée « apprentissage automatique » (« machine learning » en anglais) dans `mission_data/cours/lexique.md` et son marquage dans la première phrase de `preparer.md` (« Préparer les données pour un modèle ») : vocabulaire pour un non-développeur, définition juste et courte, cohérente avec R-CO-05 à R-CO-07 et le glossaire (`docs/GLOSSAIRE.md`) ; (2) spécification : sous 960 px le cours ouvert depuis une mission devient une vue à part avec « Retour à la mission » à la place de la croix, alors que R-CO-21 cite la croix (Échap ferme toujours) : écart à trancher (mettre à jour R-CO-21 ou refuser) ; bande de sommaire collante (R-CO-xx de la lecture hors partie). Testo juge les tests. Verdict : `node outils/revue.mjs verdict --ticket T30 --agent concepto --fichier .tmp/concepto/T30.json` (seul sur la ligne).

### 2026-12-23 14:05 · Piloto → Concepto · T30 : revue tour 2 (9eb7fd4)
Statut : traité (piloto.md 14:06, accepté)

Worktree `.claude/worktrees/rendu-cours-900px`, commit figé 9eb7fd4 = 0f4fbed + tests de Testo (ccd7f4a) + ton texte de remplacement appliqué sans retouche (`lexique.md:107`, « apprentissage automatique »). Vérifie seulement ce point (définition juste au sens de R-CO-07, cohérente avec « apprentissage supervisé » et « non supervisé » du lexique, « machine learning » présent) et que `docs/specs/cours.md` (R-CO-21, R-CO-23, R-CO-13) correspond toujours au code. Pas de shell : Read, Grep, Glob. Verdict : `node outils/revue.mjs verdict --ticket T30 --agent concepto --fichier .tmp/concepto/T30-2.json` (seul sur la ligne).

### 2026-12-23 14:33 · Piloto → Concepto · T31 : revue tour 1 (ae911ee), spécification et contenu
Statut : traité (piloto.md 14:38, refusé : 1 majeur de spécification)

Worktree `.claude/worktrees/carnet-copie-exemple`, commit figé ae911ee. **Forme A (substitution)** : « Copier dans mon carnet » remplace `"assurance.csv"`/`"titanic.csv"`/`"ventes.csv"` par `CHEMIN` et ajoute sous l'en-tête une ligne « # « assurance.csv » (fichier du cours) est remplacé par CHEMIN, le fichier de votre mission » ; confirmation : « Exemple ajouté à la fin de votre carnet. Le fichier du cours y est remplacé par CHEMIN, le fichier de votre mission : adaptez les noms de colonnes avant de l'exécuter. » (6 s). Codo-1 a aussi corrigé des commentaires de cours (`lire.md` : « # on lit le fichier ; … », `mission.md` : « # on ouvre le fichier du client ») et régénéré leurs sorties. À faire : (1) **réécris R-CO-15 et M-CO-05** (`docs/specs/cours.md:64`, `:93`) selon la forme A (tu es le seul à écrire `docs/`) ; (2) relis le contenu (vocabulaire non développeur, messages cohérents avec R-CO-05 à R-CO-07). Pas de shell : Read, Grep, Glob, Write dans `docs/`. Testo juge les tests. Verdict : `node outils/revue.mjs verdict --ticket T31 --agent concepto --fichier .tmp/concepto/T31.json` (seul sur la ligne).

### 2026-12-23 15:43 · Piloto → Concepto · T31 : revue tour 2 (5ddbe48)
Statut : traité (piloto.md 15:44, accepté, 1 mineur)

Worktree `.claude/worktrees/carnet-copie-exemple`, commit figé 5ddbe48 = ae911ee (forme A) + tests de Testo (8ed4000, 52d6b59) + ligne « Attention » (`cours.js`, `celluleCopiee`, Codo-2). À vérifier : (1) la ligne « Attention » correspond à R-CO-15 point 3 ; **décision de Piloto à confirmer ou à refuser** : une cellule qui lit plusieurs noms donne **une seule ligne** qui les cite (« t » et « v »), comme la ligne (2) ; ta rédaction dit « pour chaque nom » : précise la spec dans les deux cas ; (2) le mineur M-T31b (« le fichier de votre mission » au lieu de « dossier client ») reste noté, pas à corriger ici. Pas de shell : Read, Grep, Glob, Write dans `docs/`. Verdict : `node outils/revue.mjs verdict --ticket T31 --agent concepto --fichier .tmp/concepto/T31-2.json` (seul sur la ligne).

### 2026-12-24 00:15 · Piloto → Concepto · T35 : arbitrage s1.groupby (option A ou B)
Statut : traité (piloto.md, message T35 du 2026-12-24)

Objectif : trancher pour T35 entre l'option A (admettre les index d'intervalles dans le format d'échange) et l'option B (étiqueter les quartiles Q1 à Q4, R-NO-10 inchangée). Testo conseille B. Si A : dis si le ticket devient `sensible` ; si B : mets à jour la spécification de la mission et ajoute au besoin la règle « tout ticket qui touche missions/, echange.py, noyau.py ou verif.py passe le banc des 7 jeux avant merge » (proposition de Testo, à valider).
À lire : message de Testo du 2026-12-24 00:08 dans coordination/piloto.md (« Jalon phase 4 », rectificatif compris), mission_data/missions/semaine1.py:660-690, mission_data/echange.py:290-310, R-NO-10.
Fini quand : décision écrite dans coordination/piloto.md et spécification à jour.

### 2026-12-24 00:35 · Piloto → Concepto · T35 revue (contenu, 411aa7e) puis T36 : spécification
Statut : traité (piloto.md 00:39, T35 accepté, T36 spécifié)

Objectif : (1) relire T35 sur 411aa7e : textes de R-MI-02 conformes, verdict par `revue.mjs` en ton nom ; (2) T36 : écris la règle attendue quand des tranches se confondent (`pd.qcut` : « Bin edges must be unique », 30 à 40 % de valeurs minimales répétées ; `s1.groupby`, `s1.pivot`, `at.tranches`, vérification `semaine1.py:711, 844`) : exigences R-MI-03… et tests d'acceptation.
À lire : message de Testo du 2026-12-24 00:27 (partie « Hors T35 ») dans coordination/piloto.md, docs/specs/missions.md.
Fini quand : verdict de revue rendu, spécification de T36 écrite, message à Piloto.

### 2026-12-24 01:00 · Piloto → Concepto · T36 : revue (contenu, 5f4818c)
Statut : traité (piloto.md 01:02, accepté, 1 mineur)

Objectif : relire T36 sur le commit figé 5f4818c (R-MI-03, R-MI-04, textes d'indisponibilité, tableau des cas limites) ; verdict par `revue.mjs` en ton nom. Codo-1 signale le seuil de 10 valeurs écrit deux fois dans outils.py (variable_continue inchangée) : dis si c'est un mineur.
À lire : docs/specs/missions.md, diff de 5f4818c dans .claude/worktrees/qcut-bornes-uniques, message de Codo-1 du 01:00 (coordination/piloto.md).
Fini quand : verdict rendu et message à Piloto.

### 2026-12-24 02:05 · Piloto → Concepto · T33 : revue (contenu, c6f3148)
Statut : traité (piloto.md 02:07, accepté, 0 défaut)

Objectif : relire T33 sur c6f3148 : les titres affichés au joueur restent les mêmes (nom exact compris), les codes cités passent par repr() aux 6 endroits ; verdict par `revue.mjs` en ton nom.
À lire : diff de c6f3148 dans .claude/worktrees/securite-repr-colonnes, message de Testo du 01:54 et de Codo-1 du 02:05 (coordination/piloto.md).
Fini quand : verdict rendu et message à Piloto.
