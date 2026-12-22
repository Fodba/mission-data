# Calculer sur des colonnes entières

## Ouverture {#intro}
### De quoi parle ce cours
Une colonne de données contient des milliers de valeurs, et personne n'a envie de les traiter une par une. La bibliothèque [[NumPy]] permet d'écrire un calcul une seule fois et de l'appliquer à toutes les valeurs d'un coup, très vite. Ce cours présente les tableaux de nombres, les filtres, les calculs groupés et la simulation, c'est-à-dire tout le socle numérique sur lequel s'appuient les modèles.

### Ce que vous saurez faire
- Créer un tableau de nombres et connaître son type.
- Filtrer des valeurs avec une condition.
- Calculer sur tout un tableau sans écrire de boucle.
- Calculer une statistique par ligne ou par colonne.
- Combiner deux tableaux de formes différentes.
- Résoudre un petit système d'équations avec des matrices.
- Simuler un hasard reproductible.

### À lire avant
- [Ouvrir et parcourir un tableau](#/cours/lire)

## Créer un tableau de nombres {#np.tableaux}
### L'essentiel
Un tableau [[NumPy]] est une grille de nombres tous du même type, rangés côte à côte en mémoire. C'est ce qui le rend rapide, bien plus qu'une simple liste. On peut le créer à partir d'une liste, ou demander des suites de nombres déjà prêtes. Chaque tableau connaît sa forme, c'est-à-dire ses dimensions, et son type : entier, décimal, vrai ou faux. Ce type compte, car un tableau qui mélange des entiers et des décimaux les convertit tous en décimaux. Il faut donc toujours savoir ce que l'on manipule avant de calculer.

### En pratique
```python
# NumPy porte le raccourci habituel « np »
import numpy as np

# un tableau à partir d'une liste d'âges, et une suite régulière
ages = np.array([19, 18, 28, 33, 32])
suite = np.arange(0, 10, 2)

# forme et type de chaque tableau
print(ages.shape, ages.dtype)
print(suite, suite.dtype)
```
Comment lire ce résultat : `ages` contient 5 valeurs entières, rangées sur une seule dimension. `suite` compte de 0 à 8 par pas de 2, et le 10 n'est pas inclus : la borne de fin est toujours exclue.

### Le piège
Croire qu'un tableau peut contenir n'importe quoi. Il garde un seul type : si l'on y glisse un seul décimal, tous les entiers deviennent décimaux, et si l'on y glisse du texte, tout devient du texte.

### À retenir
- Un tableau a une forme et un type, à vérifier avant de calculer.
- La borne de fin d'une suite n'est jamais incluse.

## Filtrer avec une condition {#np.masques}
### L'essentiel
Un [[masque]] est une série de réponses vrai ou faux, une par valeur, qui répond à une question : cette valeur est-elle supérieure à 30 ? On l'obtient en comparant le tableau à un nombre. Appliqué au tableau, le masque ne garde que les valeurs pour lesquelles la réponse est vrai. On peut aussi compter les réponses vrai pour savoir combien de valeurs remplissent la condition. Pour combiner deux conditions, on utilise le symbole « et » ou le symbole « ou », chaque condition étant entourée de parenthèses.

### En pratique
```python
# un tableau d'indices de masse corporelle
bmi = np.array([27.9, 33.8, 33.0, 22.7, 28.9, 25.7])

# le masque : vrai pour les valeurs au-dessus de 30
masque = bmi > 30
print(masque)
print(bmi[masque], masque.sum())
```
Comment lire ce résultat : deux valeurs sur six dépassent 30, et seules celles-là sont conservées. `sum` compte les réponses vrai, puisque vrai vaut 1 et faux vaut 0 : c'est la façon la plus courte de compter.

### Le piège
Utiliser « and » ou « or » pour combiner des masques. Python répond par une erreur, car il ne sait pas décider pour un tableau entier. Il faut les symboles `&` et `|`, avec des parenthèses autour de chaque condition.

### À retenir
- Un masque est une question posée à toutes les valeurs à la fois.
- On compte avec `sum`, on garde avec le masque entre crochets.

## Calculer sans boucle {#np.vectorisation}
### L'essentiel
Calculer sur un tableau entier s'appelle [[vectoriser]]. Au lieu de parcourir les valeurs une à une, on écrit l'opération comme pour un seul nombre, et [[NumPy]] l'applique à chaque case. Multiplier par deux, soustraire une moyenne, prendre un logarithme : tout se fait en une ligne. Le code est plus court, plus lisible, et surtout beaucoup plus rapide, car la boucle est exécutée en langage compilé. Une boucle explicite sur des milliers de lignes est presque toujours le signe qu'il existe une écriture vectorisée.

### En pratique
```python
# on charge les frais des assurés dans un tableau
import pandas as pd
charges = pd.read_csv("assurance.csv")["charges"].to_numpy()

# deux calculs sur les 1 338 valeurs, sans boucle
en_milliers = charges / 1000
ecart = charges - charges.mean()
print(en_milliers[:3].round(2), ecart[:3].round(0))
```
Comment lire ce résultat : les trois premiers frais sont convertis en milliers d'euros, puis comparés à la moyenne générale. Un écart positif signifie que l'assuré coûte plus que la moyenne ; un écart négatif, qu'il coûte moins.

### Le piège
Écrire une boucle « pour chaque valeur » par habitude. Le résultat est juste, mais des dizaines de fois plus lent, et le code est plus long à relire.

### À retenir
- Une opération écrite pour un nombre s'applique à tout le tableau.
- Une boucle sur les lignes est un signal d'alerte.

## Calculer par ligne ou par colonne {#np.axes}
### L'essentiel
Un tableau à deux dimensions a deux axes : l'axe des lignes et l'axe des colonnes. Une statistique comme la moyenne peut se calculer sur l'ensemble, ou bien en parcourant un axe. Demander la moyenne le long des lignes donne une valeur par colonne ; la demander le long des colonnes donne une valeur par ligne. La confusion vient du vocabulaire : l'axe indiqué est celui qui disparaît dans le résultat. Dans le doute, on regarde la forme du résultat : elle dit tout de suite si l'on a obtenu une valeur par ligne ou par colonne.

### En pratique
```python
# trois assurés, deux mesures : âge et indice de masse corporelle
notes = np.array([[19, 27.9], [18, 33.8], [28, 33.0]])

# axe 0 : une moyenne par colonne ; axe 1 : une moyenne par ligne
print(notes.mean(axis=0).round(1))
print(notes.mean(axis=1).round(1))
```
Comment lire ce résultat : avec `axis=0`, on obtient deux valeurs, la moyenne de l'âge puis celle de l'indice. Avec `axis=1`, on en obtient trois, une par assuré. La forme du résultat confirme l'axe choisi.

### Le piège
Se tromper d'axe et obtenir des statistiques qui n'ont pas de sens, par exemple la moyenne d'un âge et d'une corpulence mélangés. Vérifier la forme du résultat évite l'erreur.

### À retenir
- L'axe indiqué est celui qui disparaît du résultat.
- On vérifie la forme obtenue.

## Combiner des tableaux de formes différentes {#np.broadcasting}
### L'essentiel
Que se passe-t-il si l'on additionne un tableau de trois lignes et deux colonnes avec un tableau d'une seule ligne de deux valeurs ? [[NumPy]] étire automatiquement le petit tableau pour qu'il corresponde au grand : c'est la [[diffusion]]. La règle est simple : en comparant les dimensions de la droite vers la gauche, elles doivent être égales, ou l'une d'elles doit valoir un. Cette règle permet de centrer chaque colonne sur sa moyenne en une ligne, sans boucle. Quand les formes sont incompatibles, NumPy le dit par une erreur claire.

### En pratique
```python
# la grille des trois assurés, et la moyenne de chaque colonne
moyennes = notes.mean(axis=0)

# on retranche à chaque ligne la moyenne de sa colonne
centre = notes - moyennes
print(centre.round(1))
print(centre.mean(axis=0).round(1))
```
Comment lire ce résultat : chaque colonne est maintenant centrée : ses valeurs sont écrites comme des écarts à la moyenne. La seconde ligne affichée vérifie que la moyenne de chaque colonne centrée est bien nulle.

### Le piège
Supposer que NumPy devine ce que l'on veut. La diffusion suit une règle stricte sur les dimensions : un tableau de trois valeurs ne se combine pas avec un tableau de deux, et l'erreur de forme qui en résulte est normale.

### À retenir
- Un petit tableau est étiré pour s'adapter au grand si les dimensions s'accordent.
- Centrer les colonnes en une ligne : le tableau moins ses moyennes.

## Résoudre avec des matrices {#np.algebre}
### L'essentiel
Beaucoup de modèles reviennent à résoudre un système d'équations : trouver les nombres qui, multipliés par des quantités connues, donnent des résultats connus. [[NumPy]] sait le faire avec des matrices. Un [[produit matriciel]] combine chaque ligne de la première matrice avec chaque colonne de la seconde, et se note avec le symbole arobase. Pour résoudre un système, on donne la matrice des [[coefficient|coefficients]] et la colonne des résultats, et une fonction dédiée renvoie les inconnues. C'est exactement ce que fait, en coulisses, une [[régression linéaire]].

### En pratique
```python
# deux équations : 2x + y = 5 et x + 3y = 10
coefficients = np.array([[2, 1], [1, 3]])
resultats = np.array([5, 10])

# on résout, puis on vérifie avec un produit matriciel
solution = np.linalg.solve(coefficients, resultats)
print(solution, coefficients @ solution)
```
Comment lire ce résultat : la solution est x = 1 et y = 3. La vérification multiplie les coefficients par la solution et retrouve bien 5 et 10 : le système est résolu, aux arrondis près de l'ordinateur.

### Le piège
Confondre le produit élément par élément, noté avec l'étoile, et le produit matriciel, noté avec l'arobase. Les deux sont valides, mais ne donnent pas du tout le même résultat.

### À retenir
- L'arobase est le produit de matrices ; l'étoile multiplie case par case.
- Résoudre un système revient à demander les inconnues à une fonction dédiée.

## Simuler le hasard {#np.simulation}
### L'essentiel
Simuler, c'est faire tirer au sort un grand nombre de valeurs pour observer ce qui se passe en moyenne. C'est très utile pour estimer une incertitude quand on n'a pas de formule. Un générateur aléatoire produit les tirages. Pour que le résultat soit identique à chaque exécution, on le crée avec une [[graine]], un nombre de départ fixé : deux générateurs de même graine donnent exactement la même suite. Un autre usage important est le [[rééchantillonnage]] : tirer, avec remise, de nouvelles séries dans les données existantes pour mesurer la fiabilité d'une moyenne.

### En pratique
```python
# un générateur à graine fixe : le résultat est reproductible
hasard = np.random.default_rng(42)

# 1 000 rééchantillonnages des frais, avec remise ; on garde chaque moyenne
moyennes = [hasard.choice(charges, size=len(charges)).mean() for _ in range(1000)]
print(round(np.mean(moyennes)), np.percentile(moyennes, [2.5, 97.5]).round())
```
Comment lire ce résultat : l'intervalle va d'environ 12 600 à 13 900 : il contient 95 % des moyennes simulées, et la moyenne réelle des données, près de 13 270, s'y trouve. Il : il montre de combien la moyenne pourrait varier si l'échantillon d'assurés était un peu différent.

### Le piège
Oublier la graine. Un résultat différent à chaque exécution rend toute comparaison impossible et toute erreur impossible à reproduire.

### À retenir
- Une graine fixe rend le hasard reproductible.
- Rééchantillonner mesure la fiabilité d'une moyenne sans formule.

## Sources {#sources}
- Notebook de cours 001 (NumPy) et ses exercices `001_numpy_fundamentals_exos.ipynb` : adapté pour Mission Data.
