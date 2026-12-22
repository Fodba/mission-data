# Ouvrir et parcourir un tableau

## Ouverture {#intro}
### De quoi parle ce cours
Les données du client arrivent presque toujours dans un fichier [[CSV]] : du texte, une ligne par observation, des valeurs séparées par des virgules. Avant toute analyse, il faut l'ouvrir, savoir ce qu'il contient et en extraire les lignes et les colonnes qui comptent. C'est le geste le plus fréquent du métier, et celui sur lequel tout le reste repose.

### Ce que vous saurez faire
- Charger un fichier CSV dans un tableau [[pandas]] et en connaître la taille.
- Obtenir un aperçu : premières lignes, types, résumé chiffré.
- Sélectionner des colonnes, des lignes par position et des lignes qui répondent à une condition.

### À lire avant
- [Comprendre la demande du client](#/cours/mission)

## Charger un fichier CSV {#pd.lecture}
### L'essentiel
Un fichier [[CSV]] est un tableau écrit en texte brut : chaque ligne du fichier est une ligne du tableau, et une virgule sépare les colonnes. Pour travailler dessus, on le fait lire par une bibliothèque nommée [[pandas]], qui le range dans un objet appelé [[DataFrame]]. C'est l'équivalent d'une feuille de calcul que l'on manipule par le code : les colonnes ont un nom, les lignes un numéro. Lire le fichier ne le modifie pas, et on peut le relire autant de fois qu'on veut. La première chose à faire est de vérifier la taille obtenue.

### En pratique
```python
# pandas porte le raccourci habituel « pd »
import pandas as pd

# on lit le fichier d'exemple ; le résultat est rangé dans « df »
df = pd.read_csv("assurance.csv")

# lignes puis colonnes : la forme du tableau
print(df.shape)
```
Comment lire ce résultat : le couple affiché donne d'abord le nombre de lignes, ici 1 338 assurés, puis le nombre de colonnes, ici 7. Si ces nombres ne correspondent pas à ce que le client annonçait, mieux vaut le savoir tout de suite.

### Le piège
Se contenter de voir que « ça s'ouvre » sans contrôler la forme. Un mauvais séparateur ou un fichier tronqué donne un tableau d'une seule colonne ou de trop peu de lignes, et tout le travail suivant repose sur du sable.

### À retenir
- On lit le fichier une fois, on le range dans une variable, on vérifie sa forme.
- Lignes d'abord, colonnes ensuite.

## Obtenir un aperçu {#pd.apercu}
### L'essentiel
Un tableau de plus de mille lignes ne se lit pas en entier : on en prend un aperçu. On regarde d'abord les toutes premières lignes pour voir à quoi ressemblent les données. Puis on demande le type de chaque colonne, nombre ou texte, et le nombre de cases remplies. Enfin, on obtient un résumé chiffré des colonnes numériques : moyenne, valeurs extrêmes, [[quartile|quartiles]]. Ces trois regards prennent une minute et évitent la plupart des mauvaises surprises : une colonne lue comme du texte alors qu'elle contient des nombres, ou une valeur impossible.

### En pratique
```python
# les trois premières lignes
print(df.head(3))

# types des colonnes et cases remplies
df.info()
```
```python
# résumé chiffré des colonnes numériques, arrondi à deux décimales
df.describe().round(2)
```
Comment lire ce résultat : `info` montre que les 7 colonnes ont 1 338 valeurs remplies, donc aucune case vide ici. `describe` indique un âge qui va de 18 à 64 ans, et des frais moyens autour de 13 270, très au-dessus de la valeur [[médiane]] de 9 382 : quelques assurés très coûteux tirent la moyenne.

### Le piège
Regarder seulement les premières lignes. Un fichier est souvent trié, et ses premières lignes ne ressemblent pas au reste : les chiffres du résumé, eux, portent sur tout le tableau.

### À retenir
- Aperçu, types, résumé chiffré : trois regards avant toute analyse.
- Une moyenne bien plus grande que la médiane signale des valeurs très élevées.

## Choisir des colonnes et des lignes {#pd.selection}
### L'essentiel
Un tableau se découpe de deux façons. Pour une colonne, on donne son nom entre crochets ; pour plusieurs, on donne une liste de noms. Pour des lignes, on peut donner leur position, ou poser une condition : tous les assurés fumeurs, par exemple. La condition fabrique d'abord une série de réponses vrai ou faux, une par ligne, puis on ne garde que les lignes vraies. Le tableau d'origine n'est pas modifié : on obtient un nouveau tableau, plus petit, que l'on range dans une autre variable si l'on veut le garder.

### En pratique
```python
# deux colonnes seulement
age_frais = df[["age", "charges"]]

# les lignes où la colonne « smoker » vaut « yes »
fumeurs = df[df["smoker"] == "yes"]

# taille de chaque morceau
print(age_frais.shape, fumeurs.shape)
```
```python
# les 3 premières lignes par position, trois colonnes
df.iloc[:3, :3]
```
Comment lire ce résultat : le premier tableau garde les 1 338 lignes mais deux colonnes ; le second garde les 7 colonnes mais seulement 274 lignes, les assurés fumeurs. `iloc` désigne les cases par leur position, en commençant à zéro.

### Le piège
Écrire une condition avec un seul signe égal, qui affecte une valeur au lieu de comparer. Pour comparer, il en faut deux : `==`. Autre erreur fréquente : oublier les doubles crochets quand on veut plusieurs colonnes.

### À retenir
- Un nom pour une colonne, une liste de noms pour plusieurs.
- Une condition produit un filtre ; le tableau d'origine reste intact.

## Sources {#sources}
- Notebook de cours 002 (pandas), `01_exploration_structure.ipynb` : adapté pour Mission Data.
