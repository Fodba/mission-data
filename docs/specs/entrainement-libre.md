# Spécification : entraînement libre (EF-14, T04)

Statut : proposition (cadrage autonome). Source : `CONCEPTION.md` §Principe de jeu point 5 ; décision de Fef n° 3 (« à construire »). Vocabulaire : `docs/GLOSSAIRE.md`. Décisions prises à la place de Fef : `docs/decisions-a-valider.md` (D-02 à D-05), ADR-0001.

## Résultat attendu

Le joueur repère une compétence faible sur sa carte, clique « S'entraîner », enchaîne cinq exercices courts calculés sur son fichier, et voit sa maîtrise remonter. Il ne touche ni au score de campagne ni aux variables de ses missions.

## Règles

### Séance et choix des exercices

| Id | Règle |
|---|---|
| R-EL-01 | Un **exercice** est produit par un **gabarit** (tableau §Gabarits) et un **tirage** : paramètres (colonnes, seuils, graines) choisis sur le fichier de la partie. Un gabarit travaille une seule compétence. |
| R-EL-02 | Une **séance** compte 5 exercices. Deux modes : « Mes points faibles » (R-EL-04) et « Une compétence » (5 exercices de cette compétence). |
| R-EL-03 | **Point faible** : compétence qui a au moins un gabarit disponible, au moins une mission touchée (statut ≠ `a_faire`) et une maîtrise effective (R-EL-30) < 60 %. Tri par maîtrise croissante. |
| R-EL-04 | Mode « Mes points faibles » : les 3 compétences les plus faibles (ou moins s'il y en a moins), servies à tour de rôle jusqu'à 5 exercices. |
| R-EL-05 | Sans point faible : le mode est désactivé avec le message M-EL-01 ; le mode « Une compétence » reste ouvert. |
| R-EL-06 | Graine du tirage = fonction déterministe de (identifiant de la partie, compteur d'exercices de la partie). Les paramètres tirés sont enregistrés : un exercice rouvert est identique. |
| R-EL-07 | Dans une même séance, deux exercices du même gabarit ont au moins un paramètre différent quand le fichier le permet ; sinon le gabarit n'est servi qu'une fois et la séance se complète avec un autre gabarit de la même compétence, puis d'une autre compétence faible. |
| R-EL-08 | Un gabarit indisponible sur ce fichier (condition non remplie, tableau §Gabarits) n'est jamais servi. Dans la liste des compétences, il apparaît grisé avec sa raison (M-EL-02). Jamais d'exercice vide. |
| R-EL-09 | Compétence sans gabarit (domaine « Communication métier » notamment) : pas de bouton « S'entraîner », mais un renvoi vers la mission qui la travaille et vers son cours (M-EL-03). |

### Déroulé d'un exercice

| Id | Règle |
|---|---|
| R-EL-10 | Écran : énoncé et consigne à gauche, carnet au centre (même composant que les missions, `Maj+Entrée`), variables fournies à droite. Le joueur range sa réponse dans `reponse`. |
| R-EL-11 | Variables fournies : `df` = copie de la version nettoyée de référence (`ctx.propre`) ; `df_brut` = version abîmée, seulement pour les gabarits marqués « brut » ; plus les variables propres au gabarit. Chacune est décrite dans le panneau. |
| R-EL-12 | Les exercices s'exécutent dans le **noyau d'entraînement** (ADR-0001), jamais dans le noyau de la partie : les variables du carnet de mission restent intactes. Ce noyau est confiné comme celui de la partie (même lanceur, ADR-0003, R-NO-01, R-NO-02) ; son dossier de travail est `sauvegardes/<pid>/entrainement/`, vidé à chaque démarrage, distinct de `travail/` (R-NO-05). |
| R-EL-18 | `reponse` et les variables relues par une vérification d'exercice sont d'un type du format d'échange (R-NO-10) ; les 29 gabarits (§Gabarits, relu le 2026-12-21) n'attendent que des nombres, textes, tableaux NumPy, dictionnaires à clés texte, `Series` ou `DataFrame`. Autre type : M-NO-06, l'essai n'est pas compté (R-EL-15 inchangé). |
| R-EL-13 | Soumettre : le jeu recalcule la réponse attendue sur les données fournies et compare avec tolérance (relative 1e-3 sauf mention ; `verif.py`). En cas d'écart, il explique l'écart (attendu, obtenu, piste) comme pour les missions. |
| R-EL-14 | Au plus 2 indices par gabarit. Solution consultable à tout moment. « Passer » mène à l'exercice suivant. |
| R-EL-15 | **Résultat** d'un exercice : `net` (réussi au premier essai sans indice), `aide` (réussi après indice ou essai raté), `vu` (solution affichée avant réussite), `passe`. Un exercice réussi après avoir vu la solution reste `vu`. |
| R-EL-16 | Après réussite ou solution : bilan court (1 à 3 lignes) et lien « Revoir le cours » vers la section de la compétence (`docs/specs/cours.md`, R-CO-20). |
| R-EL-17 | Fin de séance : récapitulatif (exercices `net` / `aide` / `vu` / `passe`, maîtrise avant → après par compétence travaillée), boutons « Nouvelle séance » et « Retour aux missions ». |

### Effet sur la progression

| Id | Règle |
|---|---|
| R-EL-30 | Maîtrise effective d'une compétence = max(niveau missions, niveau entraînement). Niveau entraînement = 0,8 × (somme des poids des 5 derniers exercices de la compétence) / 5, poids `net` = 1, `aide` = 0,5, `vu` et `passe` = 0. Moins de 5 exercices : le dénominateur reste 5. |
| R-EL-31 | L'entraînement ne change ni l'XP ni le score des missions. Il ne peut pas porter une compétence au-delà de 80 % : seules les missions la portent à 100 %. L'écran Compétences le dit (M-EL-06). |
| R-EL-32 | Le niveau d'un domaine se calcule sur la maîtrise effective. Une compétence sans mission disponible sur ce fichier mais entraînée prend son niveau entraînement. |

### Persistance, arrêt et reprise

| Id | Règle |
|---|---|
| R-EL-40 | État dans `partie.json`, clé `entrainement` : compteur d'exercices, séance en cours (exercices tirés, rang courant, cellules, essais, indices), historique (gabarit, compétence, paramètres, résultat, date), borné aux 300 derniers. |
| R-EL-41 | Rechargement de la page ou relance du jeu : la séance en cours reprend au même exercice, cellules comprises ; les variables fournies sont réinjectées dans un noyau d'entraînement neuf (M-EL-05). |
| R-EL-42 | Une seule séance en cours par partie. En commencer une autre abandonne la précédente après confirmation (M-EL-07) ; les exercices non faits ne sont pas comptés. |
| R-EL-43 | Une partie créée avant cette fonctionnalité (sans clé `entrainement`) s'ouvre sans erreur. |
| R-EL-44 | Délai d'exécution, boucle infinie, noyau mort : même traitement que les missions (ENF-06), message M-EL-04. Mémoire, programme ou connexion refusés, réponse trop volumineuse ou invalide, confinement impossible : messages M-NO-01 à M-NO-08, M-NO-15, M-NO-16 (`docs/specs/noyau.md`) ; l'exercice reste ouvert, cellules gardées. |

### Performances et banc

| Id | Règle |
|---|---|
| R-EL-50 | Sur les 7 CSV de `tests/jeux/`, la solution officielle d'un exercice s'exécute en moins de 5 s et la vérification en moins de 5 s, démarrage du noyau exclu. Les gabarits de modèles (G23 à G26) travaillent sur un échantillon d'au plus 2 000 lignes tiré avec la graine. |
| R-EL-51 | Chaque gabarit fournit une solution officielle et une réponse fausse plausible. Banc : pour chaque CSV de test et 3 tirages, la solution passe et la fausse échoue ; un gabarit indisponible donne sa raison. |
| R-EL-52 | Sécurité : noms de colonnes et modalités insérés dans un énoncé, une solution ou une cellule passent par `repr()` (`R-SEC-08`) et par `esc()` à l'affichage (`R-SEC-09`) ; les routes d'entraînement qui modifient l'état ou exécutent du code sont des `POST` soumis à `R-SEC-01` à `R-SEC-03`, aucune `GET` ne modifie l'état (`R-SEC-04`). Le banc d'entraînement tourne aussi sur le CSV hostile de `R-SEC-08`. |

## Gabarits

`X`, `Y` : colonnes numériques retenues pour le modèle (`ctx.num`) ; `C` : colonne catégorielle (`ctx.cat`) ; cible : tâche principale. Une condition non remplie rend le gabarit indisponible (raison affichée).

| N° | Compétence | Fournies (en plus de `df`) | Tirage | `reponse` attendue | Condition |
|---|---|---|---|---|---|
| G01 | np.masques | `x` (NumPy, sans manquant) | X, seuil = quantile q ∈ {0,25 ; 0,5 ; 0,75 ; 0,9}, arrondi à 2 décimales | proportion de `x` strictement supérieure au seuil (float) | 1 num |
| G02 | np.vectorisation | `x` | X | z-scores de `x`, écart-type ddof = 0 (tableau) | 1 num |
| G03 | np.axes | `M` (2 à 4 colonnes num, lignes complètes) | colonnes ; statistique ∈ {moyenne, écart-type ddof = 0} | statistique par colonne (tableau) | 2 num |
| G04 | np.broadcasting | `M` | colonnes | `M` centrée colonne par colonne, sans boucle (tableau) | 2 num |
| G05 | pd.selection | — | C, modalité m parmi les 5 plus fréquentes, X | nombre de lignes où C == m et X > médiane de X sur `df` (int) | 1 cat, 1 num |
| G06 | pd.manquants (brut) | `df_brut` | question ∈ {nombre de manquants d'une colonne tirée, colonne la plus incomplète} | int ou nom de colonne | manquants dans `df_brut` |
| G07 | pd.doublons (brut) | `df_brut` | — | nombre de lignes en double, première occurrence conservée (int) | doublons dans `df_brut` |
| G08 | pd.types (brut) | `df_brut` | colonne numérique stockée en texte dans `df_brut` | moyenne de la colonne après conversion (float) | une telle colonne |
| G09 | pd.textes (brut) | `df_brut` | colonne catégorielle mal saisie | nombre de modalités distinctes après `strip` et `lower` (int) | une telle colonne |
| G10 | pd.groupby | — | C, X, agrégat ∈ {moyenne, médiane, max} | série indexée par modalité | 1 cat, 1 num |
| G11 | pd.pivot | — | C1, C2 (≤ 10 modalités chacune), X | `pivot_table` moyenne de X, C1 en lignes, C2 en colonnes (DataFrame) | 2 cat |
| G12 | eda.descriptif | — | X | `{"mediane": …, "asymetrie": …}` (asymétrie = `skew()` de pandas) | 1 num |
| G13 | eda.correlations | — | X | nom de la colonne num (hors X) la plus corrélée à X en valeur absolue (Pearson) | 3 num |
| G14 | eda.aberrants | — | X | nombre de valeurs hors [Q1 − 1,5 IQR ; Q3 + 1,5 IQR], quantiles pandas par défaut (int) | 1 num |
| G15 | prep.decoupage | — | X, `test_size` ∈ {0,2 ; 0,25 ; 0,3}, `random_state` | moyenne de X dans le train de `train_test_split(df, …)` (float) | 1 num, ≥ 20 lignes |
| G16 | prep.imputation | `train`, `test` (X troué par le jeu) | X, taux de trous | moyenne de X dans `test` après imputation par la médiane du **train** (float) | 1 num |
| G17 | prep.encodage | — | 1 ou 2 cat, `drop_first` ∈ {vrai, faux} | nombre de colonnes de `pd.get_dummies(df[cols], drop_first=…)` (int) | 1 cat |
| G18 | prep.echelle | `train`, `test` | X | moyenne de X du `test` standardisé par un `StandardScaler` ajusté sur le train (float) | 1 num |
| G19 | reg.metriques | `y_vrai`, `y_pred` | métrique(s) ∈ {MAE, RMSE, R², les trois} | nombre ou `{"mae", "rmse", "r2"}` | cible num ou tâche annexe num |
| G20 | reg.simple | — | X, Y (Y = cible si régression) | `{"pente": …, "ordonnee": …}` de la régression de Y sur X, lignes complètes | 2 num |
| G21 | clf.metriques | `y_vrai`, `y_pred`, `positive` | métrique(s) ∈ {précision, rappel, F1} | nombre ou dict | tâche binaire (principale ou annexe) |
| G22 | clf.confusion | `y_vrai`, `y_pred`, `classes` | — | matrice de confusion dans l'ordre de `classes` (tableau) | idem |
| G23 | pipe.cv | `X`, `y` (num, complets, ≤ 2 000 lignes) | k ∈ {3, 5}, `random_state` | moyenne des scores `KFold(k, shuffle=True)` : `LinearRegression` en R² ou `LogisticRegression(max_iter=1000)` en exactitude (float) | 1 num |
| G24 | ens.foret | `X`, `y` | `random_state` | variable de plus forte `feature_importances_` d'une forêt (`n_estimators=50`, `n_jobs=1`) (nom) | 2 num |
| G25 | ns.kmeans | `M` standardisée (≤ 2 000 lignes) | k ∈ {2, …, 5} | taille du plus grand groupe, `KMeans(k, n_init=10, random_state=0)` (int) | 2 num |
| G26 | ns.acp | `M` standardisée | c ∈ {1, 2} | part de variance expliquée cumulée des c premières composantes (float) | 3 num |
| G27 | ts.serie | — | X | somme mensuelle de X par `resample` ; seules les valeurs dans l'ordre chronologique sont comparées, pas l'index | une date |
| G28 | prod.psi | `reference`, `lot` (lot décalé par le jeu) | décalage | PSI sur 10 classes de quantiles de `reference` (classes extrêmes ouvertes, proportion vide remplacée par 1e-4), PSI = Σ (p_lot − p_ref) × ln(p_lot / p_ref) ; tolérance relative 1e-2 | 1 num |
| G29 | rc.metriques | `recommandes` (liste ordonnée), `pertinents` (ensemble), `k` | métrique ∈ {precision@k, recall@k} | float | toujours |

La méthode n'est pas vérifiée, seulement le résultat (« à la main », « sans boucle » sont des consignes, pas des contrôles) : le bilan montre la façon attendue.

## Messages

| Id | Texte |
|---|---|
| M-EL-01 | « Aucun point faible repéré pour l'instant. Jouez quelques missions, ou choisissez une compétence à travailler. » |
| M-EL-02 | « Pas d'exercice sur ce fichier : {raison}. » (ex. « il n'a pas de date ») |
| M-EL-03 | « Cette compétence se travaille dans la mission « {titre} ». Le cours est ici : {lien}. » |
| M-EL-04 | « Le calcul a dépassé {délai} s : le noyau d'entraînement a été redémarré. Vos cellules sont conservées ; relancez-les. » |
| M-EL-05 | « Séance reprise. Les données de l'exercice ont été rechargées : relancez vos cellules avant de soumettre. » |
| M-EL-06 | « L'entraînement peut porter une compétence jusqu'à 80 %. Au-delà, ce sont les missions qui comptent. » |
| M-EL-07 | « Une séance est en cours ({n}/5). La remplacer ? Les exercices non faits ne seront pas comptés. » |

## Écrans et accès

- Onglet « Entraînement » dans la barre de la partie (`#/p/<id>/entrainement`) : points faibles en tête, puis compétences par domaine avec leur maîtrise (missions, entraînement) et le bouton « S'entraîner ».
- Bouton « S'entraîner » aussi sur chaque compétence de l'écran Compétences et dans le bilan d'une mission réussie avec un score < 60.
- Rendu : charte et maquette de Grapho (T05).

## Acceptation

| Id | Critère |
|---|---|
| A-EL-01 | Banc d'entraînement (R-EL-51) sans échec sur les 7 CSV ; chaque gabarit est disponible sur au moins un CSV de test. |
| A-EL-02 | Tests de R-EL-03, R-EL-06, R-EL-07, R-EL-15, R-EL-30 à R-EL-32, R-EL-41 à R-EL-43 (unitaires, sur `Partie`). |
| A-EL-03 | Test : une variable définie dans le carnet de mission existe toujours, inchangée, après une séance (R-EL-12). |
| A-EL-04 | Parcours navigateur : partie `titanic.csv`, une mission ratée puis solution vue, onglet Entraînement, séance « Mes points faibles » de 5 exercices, récapitulatif, maîtrise affichée plus haute ; captures de chaque état. |
| A-EL-05 | Critères C-08 et C-09 de `docs/criteres-comprehension.md` jugés sur captures. |
| A-EL-06 | Noyau d'entraînement : tests de confinement A-NO-01 et A-NO-04 ; banc d'entraînement (A-EL-01) vert avec le noyau confiné. |

## Interfaces de test proposées

- `Gabarit` (même forme que `Mission` : `disponible`, `tirer`, `fournies`, `enonce`, `consigne`, `indices`, `solution`, `fausse`, `verifier`, `bilan`) : le banc prouve la justesse des corrections, pas la clarté des énoncés (captures).
- Méthodes de `Partie` (séance, soumission, maîtrise) : prouvent R-EL-03 à R-EL-43 sans navigateur.
- API HTTP sous `/api/parties/{pid}/entrainement/…` (noms laissés à Codo) : couverte par le parcours A-EL-04.
