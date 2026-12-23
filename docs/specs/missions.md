# Spécification : les missions

Seules les règles arbitrées depuis la greffe du kit sont ici. Pour le reste, le code des missions et le banc font foi (`docs/adoption.md`, correspondance).

## Règles

| Id | Règle |
|---|---|
| R-MI-01 | **Une mission ne demande que ce que le jeu sait relire.** Le code de la solution officielle, celui des indices et celui de la réponse fausse ne rangent dans les variables vérifiées que des types de R-NO-10. Un découpage en tranches (`pd.cut`, `pd.qcut`) dont le résultat sert d'index ou de colonnes porte donc toujours des étiquettes texte (`labels=[…]`), et l'énoncé les donne au joueur. |
| R-MI-02 | **`s1.groupby` « Quel groupe se démarque ? », fichier sans variable catégorielle exploitable** : les quatre groupes de même effectif s'appellent `Q1` (valeurs les plus basses de la variable) à `Q4` (les plus hautes). Énoncé, consigne, indices, solution, réponse fausse et vérification emploient ces quatre noms ; textes ci-dessous. Avec variable catégorielle : rien ne change. |
| R-MI-03 | **Groupes de même effectif : seulement sur une variable qui s'y prête** (D-49). Une variable est *découpable en n* si elle est continue au sens actuel (`variable_continue` : au moins 10 valeurs différentes) et si ses n + 1 limites (minimum, quantiles 1/n à (n − 1)/n, maximum), calculées sur les données nettoyées, sont **toutes différentes**. `s1.groupby` sans variable catégorielle (n = 4) et `s1.pivot` (n = 3, avec ou sans variable catégorielle) prennent la variable découpable en n **la plus liée à la cible** (ordre actuel) ; énoncé, indices, solution, réponse fausse et vérification emploient la même. S'il n'y en a aucune, la mission est indisponible, avec sa raison (textes ci-dessous). Jamais de tranches fusionnées (`duplicates='drop'`) ni de valeurs égales réparties dans des groupes différents (rang). |
| R-MI-04 | **`at.tranches`** (tranches de même largeur, `pd.cut`) garde sa variable, son énoncé, sa solution et sa disponibilité, même si la variable n'est pas découpable en 4. Seule sa réponse fausse s'adapte : `pd.qcut` si la variable est découpable en 4 (comme aujourd'hui), sinon la solution avec `.sum()` à la place de `.mean()`. `at.selection` ne change pas. |

## Textes de R-MI-02

`{v}` : variable découpée (choisie selon R-MI-03) ; `{stat}` : `nom_statistique(ctx)` ; `{y}` : `code_y(ctx)`.

| Élément | Texte ou code |
|---|---|
| Énoncé | Ce fichier n'a pas de variable catégorielle. Découpez `{v}` en quatre groupes de même effectif (quartiles) avec `pd.qcut`, et nommez-les `Q1` (valeurs les plus basses) à `Q4` (valeurs les plus hautes). Puis calculez {stat} dans chaque groupe.<br><br>Donnez l'écart entre le plus grand et le plus petit de ces quatre résultats. |
| Consigne | `tableau` : la Series groupe (`Q1` à `Q4`) → valeur ; `reponse` : max − min de ce tableau. |
| Indice 1 | `pd.qcut(série, 4, labels=[...])` découpe en quartiles et leur donne un nom. |
| Indice 2 | `tableau = {y}.groupby(pd.qcut(df['{v}'], 4, labels=['Q1', 'Q2', 'Q3', 'Q4']), observed=True).mean()` ; `reponse = tableau.max() - tableau.min()` |
| Solution | le code de l'indice 2, en deux lignes |
| Réponse fausse | la solution avec `.sum()` à la place de `.mean()` |

Le nom de la variable reste inséré par `repr()` (`R-SEC-08`).

## Cas limites de R-MI-02

| Réponse du joueur | Résultat |
|---|---|
| `tableau` à index `Q1`…`Q4`, bonnes valeurs, bon écart | acceptée ; l'ordre des lignes et la casse des étiquettes ne comptent pas |
| Étiquettes attribuées à l'envers (`Q4` = valeurs les plus basses) | refusée : valeurs fausses |
| Autres étiquettes (`T1`…, `0` à `3`, intervalles convertis en texte) | refusée : étiquettes absentes et en trop citées (message actuel de `comparer_series`) |
| `pd.qcut(…, 4)` sans `labels` (index d'intervalles) | M-NO-06, essai non compté (R-NO-10 inchangée) |

## Raisons d'indisponibilité de R-MI-03

Affichées après « Indisponible : » (C-03) : minuscule initiale, pas de point final.

| Mission | Situation | Raison |
|---|---|---|
| `s1.groupby` | ni variable catégorielle ni variable continue | texte actuel, inchangé |
| `s1.groupby` | pas de variable catégorielle ; des variables continues, aucune découpable en 4 | aucune variable catégorielle, et aucune variable numérique ne se découpe en quatre groupes de même effectif (trop de valeurs identiques) |
| `s1.pivot` | aucune variable continue | texte actuel, inchangé |
| `s1.pivot` | des variables continues, aucune découpable en 3 | aucune variable numérique ne se découpe en trois groupes de même effectif (trop de valeurs identiques) |

## Cas limites de R-MI-03

Valeur répétée dans la variable la plus liée à la cible ; « autre » : la mission passe à la variable découpable suivante, ou devient indisponible s'il n'y en a pas.

| Valeur répétée | `s1.groupby` (n = 4) | `s1.pivot` (n = 3) |
|---|---|---|
| 30 % des lignes, au minimum ou au maximum | autre | même variable |
| 40 % des lignes, au minimum ou au maximum | autre | autre |
| 40 % des lignes, au milieu (30 % au-dessous, 30 % au-dessus) | même variable | autre |
| 60 % des lignes, au milieu (20 % au-dessous, 20 % au-dessus) | autre | autre |

- Les deux missions peuvent donc employer deux variables différentes sur un même fichier : chaque énoncé nomme la sienne.
- Limites toutes différentes mais groupes inégaux (valeurs répétées sans confondre deux limites) : la variable est retenue, comme aujourd'hui.
- Partie déjà commencée : là où une mission fonctionne aujourd'hui, sa variable ne change pas.

## Acceptation

| Id | Critère |
|---|---|
| A-MI-01 | R-MI-02 : sur `diabete`, `vins` et `tumeurs`, dans le vrai noyau : solution acceptée, code de l'indice 2 (tel qu'affiché) accepté, réponse fausse refusée pour ses valeurs et non pour ses étiquettes ; énoncé et consigne citent `Q1` et `Q4`. |
| A-MI-02 | R-MI-01, ENF-05 (D-48) : avant le merge, sur le commit à merger, une seule fois et par un seul agent, 0 échec au banc des 7 jeux. Ticket limité au code propre d'une ou plusieurs missions : `python -X utf8 -m tests.banc tous <ids des missions touchées>`. Ticket qui touche un fichier commun (`echange.py`, `noyau.py`, `verif.py`, `missions/outils.py`) : `python -X utf8 -m tests.banc tous`. |
| A-MI-03 | R-MI-03, choix de la variable (sans noyau) : sur des CSV fabriqués couvrant les quatre lignes des cas limites, minimum **et** maximum compris, avec une seconde variable numérique sans répétition et moins liée à la cible, chaque mission emploie la variable attendue, nommée dans l'énoncé, l'indice 2, la solution et la réponse fausse. |
| A-MI-04 | R-MI-03, dans le vrai noyau : sur les CSV à 30 % et 40 % de zéros de A-MI-03, solution et code de l'indice 2 acceptés, réponse fausse exécutée sans erreur puis refusée pour ses valeurs, pour `s1.groupby` et `s1.pivot`. `s1.pivot` aussi avec une variable catégorielle, à 40 %. |
| A-MI-05 | R-MI-03 : si toutes les variables numériques ont 40 % de zéros et qu'il n'y a pas de variable catégorielle, `s1.groupby` et `s1.pivot` sont indisponibles avec les raisons exactes ci-dessus ; `at.selection` et `at.tranches` restent jouables. |
| A-MI-06 | R-MI-04, dans le vrai noyau, à 30 % et 40 % de zéros : solution de `at.tranches` acceptée ; réponse fausse exécutée sans erreur, puis refusée. À écrire hors du banc, qui ne signale pas une réponse fausse qui lève une exception (`tests/banc.py:64-66`). |
| A-MI-07 | R-MI-03, non-régression : sur les 7 jeux, `s1.pivot`, et `s1.groupby` sur les 3 jeux sans variable catégorielle, gardent la variable donnée par `variable_continue` ; puis banc complet (A-MI-02, `missions/outils.py` est commun). |
