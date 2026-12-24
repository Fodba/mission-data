# Mission Data

Un jeu pour s'entraîner au machine learning **sur n'importe quel fichier CSV**. Il couvre les compétences du brief *Prédiction des charges d'assurance* (3 semaines : exploration, préparation et premier modèle, pipeline et optimisation) et celles de 20 cours livrés avec le jeu (lisibles dans l'application, adaptés pour Mission Data) : apprentissage supervisé, non supervisé, mise en production, séries temporelles et recommandation.

Le joueur est consultant junior dans un cabinet. Il ouvre un « dossier client » (un CSV), choisit la cible, puis mène la mission : chaque demande est calculée sur **son** fichier, il y répond en écrivant du vrai Python (pandas, NumPy, matplotlib, scikit-learn) ou en prenant une décision, et le jeu recalcule la bonne réponse pour lui expliquer l'écart.

## Lancer sans installation

Double-cliquez sur `lancer.bat` (la première fois, il crée l'environnement Python et installe les dépendances), ou :

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m mission_data            # ouvre http://127.0.0.1:8765/?jeton=<secret>
```

Options : `--port 9000`, `--sans-navigateur`. Python 3.10 ou plus récent.

Chaque lancement crée une **adresse secrète**, affichée dans la fenêtre de lancement et ouverte d'office dans le navigateur : elle relie la page au jeu (aucune autre page web, aucun autre compte de l'ordinateur ne peut piloter le jeu). Un favori ou un onglet d'un lancement précédent ne fonctionne plus : la page le dit, et il suffit de relancer `lancer.bat`. Avec `--sans-navigateur`, ouvrez l'adresse complète affichée dans la console.

Le code des missions s'exécute dans un **bac à sable** (section suivante), sous Windows 10 ou 11, édition Famille comprise, sans droits d'administrateur. Le dossier du jeu doit être sur le disque de l'ordinateur : sur une clé USB ou une carte mémoire, qui ne gardent pas les droits d'accès, le jeu le dit et n'exécute aucun code. Au premier lancement après l'installation, le jeu prépare le bac à sable dès son démarrage, en arrière-plan, pendant que vous choisissez votre fichier (une seule fois ; plus long sur un ordinateur chargé) : il copie l'interpréteur Python réservé au code des missions dans `noyau-python/`, ouvre en lecture les bibliothèques du `.venv` à ce seul code, et construit dans `noyau-polices/` le cache des polices des graphiques. Ces deux dossiers sont refaits d'eux-mêmes s'ils manquent ou ont changé. Ensuite, le Python d'une partie démarre dès que vous ouvrez la partie (création, carte) : le temps de lire la lettre ou la carte, il est prêt pour la première mission ; si vous l'ouvrez plus tôt, l'écran « Préparation du bac à sable… » patiente jusqu'à ce qu'il le soit. Un seul Python attend ainsi d'avance, celui de la dernière partie ouverte : passer à une autre partie arrête celui de la précédente s'il n'a pas encore servi (aucune mission ouverte), et garde celui qui contient votre travail.

## Ce que le bac à sable protège

Le code que vous exécutez dans les missions, l'entraînement et les cours tourne à part du jeu, avec des droits réduits.

**Il ne peut pas :**

- modifier ni effacer vos fichiers, ceux du jeu ni ceux de Windows : il n'écrit que dans le dossier de travail de la partie ;
- lire votre dossier personnel (Documents, Bureau, Images, Téléchargements…), vos autres parties ni les réglages de votre compte ;
- lancer d'autres programmes (les calculs `n_jobs` passent par des fils, à l'intérieur du noyau) ;
- agir sur le jeu ni sur vos autres programmes, ni rester actif après la fermeture du jeu ;
- voir vos autres fenêtres ni ce que vous tapez au clavier.

**Il peut encore :**

- lire ce que Windows laisse lire à tous les comptes de l'ordinateur : les fichiers de Windows et des programmes installés, et des informations générales sur l'ordinateur (programmes installés, nom de l'ordinateur, réseaux Wi-Fi connus) ;
- lire les fichiers rangés hors de votre dossier personnel : sur un autre disque, dans un dossier créé directement à la racine de C: (par exemple C:\Projets), ou dans les données que certains programmes gardent dans C:\ProgramData.

Selon le pare-feu du noyau :

**Réseau : connexions directes bloquées.** Le code ne peut pas ouvrir de connexion vers Internet. Certains services de Windows restent joignables : la résolution de noms (DNS), les dossiers partagés (`\\serveur\partage`) et les services qui tournent sur cet ordinateur.

**Réseau : ouvert.** La règle de pare-feu du noyau n'est pas en service : le code peut se connecter à Internet. Pour la poser (une fois, en administrateur), suivez la section « Pare-feu du noyau » du fichier `README.md` du jeu.

Exécutez seulement du code que vous comprenez ou dont vous connaissez l'origine : le bac à sable limite les dégâts possibles, il ne les rend pas impossibles.

**Sans bac à sable.** Le bac à sable n'existe que sous Windows. Sur un autre système, le jeu n'exécute aucun code, sans exception : vous pouvez parcourir les missions, les cours et vos parties, mais pas exécuter de cellule.

## Pare-feu du noyau

Sans règle de pare-feu, le code exécuté dans les missions peut se connecter à Internet : le jeu fonctionne, et l'indicateur du noyau (en haut des cellules d'une mission) porte la mention « réseau ouvert ». Le script `outils/pare-feu-noyau.ps1` pose deux règles du pare-feu Windows, connexions sortantes et connexions entrantes bloquées, pour tous les profils, sur un seul programme : `noyau-python\python.exe`, l'interpréteur que le jeu réserve au code des missions. Le jeu lui-même, votre navigateur et vos autres programmes Python ne sont pas concernés. Le script ne change aucune autre règle, ni les profils, ni l'état du pare-feu, et n'exécute aucun autre programme ; ses règles sont rangées dans le groupe « Mission Data - noyau ».

Modifier le pare-feu demande les droits d'administrateur. À faire une fois :

1. Ouvrez le menu Démarrer, tapez « PowerShell », cliquez du bouton droit sur « Windows PowerShell » et choisissez « Exécuter en tant qu'administrateur ».
2. Lancez le script, en remplaçant le chemin par celui de votre dossier du jeu :

   ```
   powershell -ExecutionPolicy Bypass -File "C:\chemin\du\jeu\outils\pare-feu-noyau.ps1"
   ```

   `-ExecutionPolicy Bypass` ne vaut que pour cette commande et ne change aucun réglage de Windows. Le script affiche le programme visé, puis les règles sortante et entrante posées. Sans droits d'administrateur, il s'arrête sans rien modifier et le dit.
3. Dans le jeu, redémarrez le noyau d'une mission (« ↻ Redémarrer »), ou relancez le jeu.

**Vérifier.** Le jeu ne lit pas les règles : à chaque démarrage du noyau, il tente une connexion et affiche ce qu'il constate. Règles en service, la mention « réseau ouvert » disparaît, l'infobulle de l'indicateur annonce « Connexions directes bloquées », et la page d'aide « Ce que le bac à sable protège » (lien de l'indicateur) dit ce qui reste joignable. Si la mention reste, les règles ne sont pas en service (pare-feu Windows désactivé, autre pare-feu, dossier du jeu déplacé) et le code peut encore se connecter à Internet.

**Dossier déplacé ou renommé.** Les règles visent un chemin précis : relancez le script depuis le nouvel emplacement, il remplace ses propres règles (les nouvelles sont posées avant que les anciennes soient retirées).

**Retirer les règles.** Même commande, suivie de `-Retirer` : le script retire les règles de son groupe, et elles seules.

```
powershell -ExecutionPolicy Bypass -File "C:\chemin\du\jeu\outils\pare-feu-noyau.ps1" -Retirer
```

## Jouer

1. **Premier jour au cabinet** : au premier lancement, une introduction en trois volets présente le cabinet Clairval Conseil, Inès Garnier (votre cheffe de projet), le déroulé d'une mission et vos outils. Elle ne s'ouvre qu'une fois (préférence dans `sauvegardes/preferences.json`) ; « Revoir l'introduction », dans la barre de l'accueil, la rouvre.
2. **Accueil** : choisissez un dossier client (Mutuelle Horizon Santé sur `exemples/assurance.csv`, Fondation Mémoire de l'Atlantique sur `exemples/titanic.csv`, Fournil Saint-Martin sur `exemples/ventes.csv` : ventes quotidiennes sur trois ans, le seul exemple avec une date, pour le chapitre Séries temporelles), ou « Apportez votre propre dossier » : un CSV de 100 Mo au plus, dont séparateur, décimale et encodage sont détectés (le jeu le range dans `sauvegardes/_imports/` sous un nom à lui, préfixé de 8 caractères : deux fichiers du même nom ne s'écrasent pas), puis une fiche facultative (nom du client, secteur, ce que représente une ligne, décision à éclairer).
3. **Lettre du client** : le client expose sa question et sa décision ; Inès annonce le fichier brut. Pour un fichier importé, la lettre est construite d'après la fiche, sans rien inventer sur le sujet.
4. **Cadrage** : cliquez sur la colonne à prédire (pour un exemple, celle du dossier est suggérée, et le sens de chaque colonne s'affiche en infobulle). Le jeu en déduit le type de problème (régression ou classification), repère les colonnes pièges (identifiant, texte libre, date, constante, fuite) et prépare une tâche annexe de l'autre type. L'**ordre de mission** récapitule le tout avant la semaine 1.
5. **Missions** : la carte présente le dossier et neuf chapitres, chacun avec sa phrase de récit ; Inès ouvre chaque chapitre d'une courte bulle. Lettre et ordre de mission restent relisibles depuis la carte. Dans une mission, le brief est à gauche, les cellules de code au centre (`Maj+Entrée` exécute), les variables à droite. **Soumettre** vérifie ; un indice coûte 20 points, un essai raté 10 ; la solution reste consultable mais ne rapporte rien.
6. **Soutenances** : en fin de semaine, le jury (Inès Garnier, Nadia Dumont, data scientist senior, et le client) pose des questions construites à partir des résultats réels du fichier, puis donne son retour. Après la soutenance finale, le client écrit sa lettre de livraison.
7. **Erreurs expliquées** : une erreur Python n'est jamais affichée comme une trace brute. Sous la cellule, un bloc donne un titre en langage courant, ce qui s'est passé, pourquoi, comment avancer, la ligne en cause (surlignée dans l'éditeur), des noms proches (« Vouliez-vous dire `age` ? ») et un lien vers la section du cours (en panneau, sans quitter la mission) ; les termes du lexique y portent leur définition en infobulle ; le message d'origine de Python reste replié. Les avertissements (cellule réussie) ont leur bloc ambre « ce n'est pas une erreur », regroupés quand ils se répètent. Les erreurs du jeu (fichier illisible, partie introuvable, jeu injoignable, onglet d'un ancien lancement) ont trois phrases et, quand l'action est dans le jeu, un bouton. Le **Guide des erreurs** (barre de l'accueil, et lien de chaque bloc) montre chaque cas avec un exemple de code qui échoue. Une soumission impossible à évaluer (variable `reponse` absente, dernière exécution en erreur) ne coûte pas d'essai.
8. **Compétences** : la maîtrise de chaque compétence, avec un lien qui ouvre la section de cours correspondante.

Le jeu travaille sur une **version abîmée** de votre fichier (doublons, trous, nombres écrits en texte, catégories mal saisies), produite avec une graine fixe : le nettoyage fait partie de la mission. Votre fichier d'origine n'est jamais modifié.

## Chapitres

| Chapitre | Contenu | Cours |
|---|---|---|
| Semaine 1 : comprendre les données | lecture d'un CSV quelconque, types, manquants, doublons, nettoyage, statistiques, NumPy (standardisation, masques), IQR, groupby, corrélations, tableau croisé, graphiques, constats chiffrés, soutenance | brief S1, 001, 002, 003, 004 |
| Semaine 2 : préparer et premier modèle | rôles des colonnes, découpage, métriques codées à la main, imputation sans fuite, one-hot, standardisation, modèle naïf, baseline, coefficients, surapprentissage, analyse d'erreurs, résidus ou matrice de confusion, Ridge/Lasso, création de variables, VIF, cible en log, soutenance | brief S2, 004, 005, 006 |
| Semaine 3 : pipeline et optimisation | Pipeline + ColumnTransformer robuste, preuve chiffrée d'une fuite, validation croisée, GridSearchCV, RandomizedSearchCV, gain réel ou bruit, forêt / XGBoost / LightGBM, importance par permutation, Breusch-Pagan, tableau comparatif, recommandation, joblib + métadonnées, fonction de prédiction, suivi des expériences, soutenance finale | brief S3, 007, 008 |
| Approfondissement | cible dérivée, régression logistique, arbre et forêt, classes déséquilibrées (pondération, SMOTE), ROC et choix du seuil, régression simple, polynomiale, chemin du Lasso | 005, 006, 007 §4 |
| Atelier | loc et masques, cut, merge, dates, export à la française, agrégations nommées, moindres carrés en NumPy, bootstrap vectorisé | 001, 002 |
| Non supervisé | standardisation et coude de K-Means, silhouette, CAH et indice de Rand ajusté, DBSCAN et courbe des k-distances, ACP et variance expliquée, t-SNE contre ACP (fidélité des voisinages), Isolation Forest et LOF, présentation des segments au client | 010 |
| En production | le jeu fabrique un « lot du mois » qui a dérivé (variable décalée, variable étalée, trous, modalité inconnue) : qualité du lot, test de Kolmogorov-Smirnov, PSI codé à la main, dérive des prédictions et dégradation, suite de tests à seuils, réentraînement et décision de promotion, boucle MLOps (registre, DVC, dérive de concept) | 009, 011 |
| Séries temporelles | (si le fichier a une date) série régulière par resample et interpolation, forces de tendance et de saison, test ADF et différenciation, prévisions naïves, ARIMA / SARIMA, variables de retard avec TimeSeriesSplit contre plis mélangés, choix devant le client | 012 |
| Recommandation | le jeu fait de 60 lignes du fichier un catalogue noté par 200 utilisateurs simulés (leurs goûts portent sur les vraies variables) : matrice et centrage, precision@k / recall@k / NDCG@k codés à la main, popularité, filtrage collaboratif par éléments, filtrage par contenu, SVD et choix du nombre de facteurs, choix du système et démarrage à froid | 013 |

Certaines missions ne sont pas jouables sur tous les fichiers (pas de date, pas de variable catégorielle…) : la carte l'indique, avec la raison.

## Organisation

```
mission_data/
  __main__.py        lancement (secret du lancement, serveur, navigateur)
  serveur.py         API FastAPI et interface
  securite.py        garde de l'API locale : hôte, session, requêtes intersites (R-SEC-01 à 03)
  reception.py       réception d'un fichier envoyé, par blocs, sous plafond, sans fichier temporaire (R-SEC-06)
  partie.py          parties, score, maîtrise, sauvegarde (sauvegardes/<id>/)
  recit.py           récit : dossier du client, fiche, lettre, ordre de mission, bulles, jury, épilogue
  preferences.py     préférences de l'installation (introduction vue)
  dossiers/          dossiers rédigés des exemples (client, question, sens des colonnes, lettre)
  contexte.py        cadrage d'un fichier et objets de référence (découpage, pipelines…)
  donnees.py         lecture de CSV quelconques, profil, pièges, version abîmée
  noyau.py           processus Python du joueur (variables gardées, délai, redémarrage) ; lit ses réponses
                     comme des données non fiables : ligne bornée, figures vérifiées, HTML des tableaux construit ici
  noyau_worker.py    exécution des cellules, figures, transmission des variables
  bac_a_sable.py     mise en place du bac à sable d'un noyau : préalables, droits, jeton, lancement, contrôle
  confinement.py     primitives Windows du bac à sable (jeton restreint, Job Object, droits d'accès), par ctypes
  preambule_noyau.py premières instructions du noyau confiné : sonde réseau, tubes, refus des programmes, joblib
                     par fils, polices
  aide_bac.py        textes de l'aide « Ce que le bac à sable protège » et leur composition selon l'état mesuré
  echange.py         format d'échange noyau → serveur sans pickle (liste fermée de types), vérification des PNG
  rendu.py           description des sorties (dans le noyau) et HTML des tableaux (dans le serveur)
  erreurs.py         catalogue des erreurs et avertissements expliqués (titres, textes, cours, guide des erreurs)
  messages.py        messages d'erreur du jeu en trois phrases (M-ER), renvoyés par l'API
  verif.py           comparaisons tolérantes et messages d'écart
  competences.py     catalogue des compétences, reliées aux notebooks
  missions/          semaine1, semaine2, semaine3, annexe, atelier, nonsup, production, temps, reco
  web/               interface (HTML, CSS, JS ; éditeur CodeMirror embarqué)
tests/
  banc.py            pour chaque fichier de test et chaque mission : la solution officielle
                     doit passer, une réponse fausse plausible doit échouer
  test_noyau.py, test_partie.py
  jeux/              7 CSV de test (dont un en point-virgule, virgule décimale, cp1252, et une série quotidienne)
outils/
  captures.py        parcours de l'application dans un navigateur, avec captures
  editeur/           reconstruction de l'éditeur embarqué (npm run build)
  pare-feu-noyau.ps1 règles de pare-feu du noyau, à lancer une fois en administrateur (section « Pare-feu du noyau »)
noyau-python/        copie de l'interpréteur réservée au code des missions (faite par le jeu, ignorée par git)
noyau-polices/       cache des polices des graphiques, construit par le jeu pour les noyaux (ignoré par git)
```

## Vérifier

Les outils de test (pytest, httpx, Playwright) ne sont pas installés chez le joueur ; ils s'ajoutent à l'environnement du jeu par `requirements-dev.txt`. Les parcours utilisent le navigateur Edge du système.

```bash
.venv\Scripts\python -m pip install -r requirements-dev.txt   # une fois : le jeu et ses outils de test
.venv\Scripts\python -m pytest -q tests                      # noyau, parties
.venv\Scripts\python -X utf8 -m tests.banc tous              # toutes les missions, 7 fichiers (long)
.venv\Scripts\python -X utf8 -m tests.banc titanic s2.baseline s3.cv   # missions ciblées
.venv\Scripts\python -X utf8 outils/captures.py              # parcours navigateur (Edge) : introduction, accueil, lettre, ordre de mission, missions, jury, épilogue ; captures numérotées, récit en 1280 et 900 px
.venv\Scripts\python -X utf8 outils/captures_code.py         # espace de code : sorties, erreurs, cellule périmée ou en cours
```

Les tests et le parcours utilisent un dossier de sauvegarde temporaire (`MISSION_DATA_SAUVEGARDES`) : ils ne touchent pas aux vraies parties.

Les tests du bac à sable (`tests/test_bac_*.py`) lancent de vrais noyaux confinés. Deux d'entre eux touchent la session Windows (ils posent puis vident le presse-papiers, ouvrent une fenêtre témoin) : ils ne tournent qu'avec `MISSION_DATA_TESTS_SESSION=1`. Le test `test_rsec20d_station_de_service_saine` vérifie que la station de service de la session Windows a gardé ses droits d'origine : une version antérieure du jeu a pu les réécrire jusqu'à la fermeture de la session, il ne tourne donc qu'avec `MISSION_DATA_TESTS_STATION_SAINE=1`, sur une session ouverte après l'installation de cette version.

## Les cours

Vingt cours, un par notion, sont livrés avec le jeu (`mission_data/cours/*.md`, avec leur lexique `lexique.md`, leurs schémas `figures/` et leurs résultats pré-calculés `sorties/`). Le lien « Cours » de la barre ouvre la bibliothèque (six étapes, recherche, lexique) ; depuis une mission, « Cours » ouvre la section utile dans un panneau à côté du carnet, sans quitter la mission. Les cellules de code se copient, et se rangent dans le carnet de la mission (« Copier dans mon carnet ») : le fichier d'exemple du cours y est remplacé par `CHEMIN`, le fichier de la mission, et il ne reste qu'à adapter les noms de colonnes. Le jeu n'exécute rien à la lecture d'un cours : tout est lu dans des fichiers.

Outils de fabrication (à relancer après toute modification d'un cours) :

```bash
.venv\Scripts\python -X utf8 outils/cours/marquer.py            # marque les termes du lexique ([[terme]]) dans les cours
.venv\Scripts\python -X utf8 outils/cours/generer.py [id ...]   # exécute les cellules dans un noyau confiné et écrit sorties/
.venv\Scripts\python -X utf8 outils/cours/figures.py            # redessine les schémas de figures/
```
