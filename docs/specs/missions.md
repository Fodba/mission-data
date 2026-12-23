# Spécification : les missions

Seules les règles arbitrées depuis la greffe du kit sont ici. Pour le reste, le code des missions et le banc font foi (`docs/adoption.md`, correspondance).

## Règles

| Id | Règle |
|---|---|
| R-MI-01 | **Une mission ne demande que ce que le jeu sait relire.** Le code de la solution officielle, celui des indices et celui de la réponse fausse ne rangent dans les variables vérifiées que des types de R-NO-10. Un découpage en tranches (`pd.cut`, `pd.qcut`) dont le résultat sert d'index ou de colonnes porte donc toujours des étiquettes texte (`labels=[…]`), et l'énoncé les donne au joueur. |
| R-MI-02 | **`s1.groupby` « Quel groupe se démarque ? », fichier sans variable catégorielle exploitable** : les quatre groupes de même effectif s'appellent `Q1` (valeurs les plus basses de la variable) à `Q4` (les plus hautes). Énoncé, consigne, indices, solution, réponse fausse et vérification emploient ces quatre noms ; textes ci-dessous. Avec variable catégorielle : rien ne change. |

## Textes de R-MI-02

`{v}` : variable découpée ; `{stat}` : `nom_statistique(ctx)` ; `{y}` : `code_y(ctx)`.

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

## Acceptation

| Id | Critère |
|---|---|
| A-MI-01 | R-MI-02 : sur `diabete`, `vins` et `tumeurs`, dans le vrai noyau : solution acceptée, code de l'indice 2 (tel qu'affiché) accepté, réponse fausse refusée pour ses valeurs et non pour ses étiquettes ; énoncé et consigne citent `Q1` et `Q4`. |
| A-MI-02 | R-MI-01, ENF-05 (D-48) : avant le merge, sur le commit à merger, une seule fois et par un seul agent, 0 échec au banc des 7 jeux. Ticket limité au code propre d'une ou plusieurs missions : `python -X utf8 -m tests.banc tous <ids des missions touchées>`. Ticket qui touche un fichier commun (`echange.py`, `noyau.py`, `verif.py`, `missions/outils.py`) : `python -X utf8 -m tests.banc tous`. |
