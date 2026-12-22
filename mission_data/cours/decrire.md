# Décrire une colonne

## Ouverture {#intro}
### De quoi parle ce cours
Avant de chercher des liens ou de construire un modèle, il faut connaître chaque colonne comme on connaît un collègue : ses valeurs habituelles, ses excentricités, sa forme. Ce cours décrit une colonne par quelques chiffres bien choisis, apprend à repérer les valeurs qui s'écartent du lot, puis la dessine pour la voir d'un coup d'œil. C'est la première partie de toute exploration sérieuse.

### Ce que vous saurez faire
- Résumer une colonne numérique par sa moyenne, sa [[médiane]] et sa dispersion.
- Repérer les [[valeur aberrante|valeurs aberrantes]] avec une règle claire.
- Dessiner la distribution d'une colonne.

### À lire avant
- [Ouvrir et parcourir un tableau](#/cours/lire)
- [Résumer, croiser, assembler](#/cours/resumer)

## Résumer une colonne par des chiffres {#eda.descriptif}
### L'essentiel
Pour décrire une colonne de nombres, on donne deux choses : où elle se situe, et jusqu'où elle s'étale. Le centre se mesure par la moyenne, qui est le total divisé par l'effectif, ou par la [[médiane]], qui est la valeur du milieu quand on range tout du plus petit au plus grand. La médiane résiste mieux aux valeurs extrêmes. L'étalement se mesure par l'[[écart-type]], qui dit de combien les valeurs s'éloignent en général de la moyenne. Quand la moyenne et la médiane diffèrent beaucoup, la colonne est déséquilibrée : quelques valeurs très grandes tirent la moyenne vers le haut.

### En pratique
```python
# trois repères pour la colonne des frais
import pandas as pd
df = pd.read_csv("assurance.csv")
frais = df["charges"]
print(round(frais.mean()), round(frais.median()), round(frais.std()))

# l'asymétrie : positive quand la queue s'étire vers les grandes valeurs
print(round(frais.skew(), 2))
```
Comment lire ce résultat : la moyenne, près de 13 270, dépasse nettement la médiane, 9 382 : la moitié des assurés coûte moins de 9 382 par an. L'écart-type, environ 12 110, est presque aussi grand que la moyenne : les frais sont très dispersés. L'[[asymétrie]], positive et élevée, confirme une longue queue vers les gros montants.

### Le piège
Ne retenir que la moyenne. Elle est confortable, mais elle ne dit rien de l'étalement ni des valeurs extrêmes, et elle peut décrire un assuré que personne ne ressemble vraiment.

### À retenir
- On donne toujours un centre et un étalement.
- Moyenne bien au-dessus de la médiane : valeurs élevées qui tirent la moyenne.

## Repérer les valeurs aberrantes {#eda.aberrants}
### L'essentiel
Une [[valeur aberrante]] est une valeur très éloignée des autres. Ce peut être une erreur de saisie, un cas rare mais réel, ou le signe d'un phénomène à comprendre. La règle la plus courante s'appuie sur les [[quartile|quartiles]] : on prend la distance entre le quart inférieur et le quart supérieur des valeurs, on la multiplie par un et demi, et on considère comme suspecte toute valeur plus éloignée que cela des deux quarts. Cette règle ne dit pas qu'une valeur est fausse ; elle dit seulement qu'elle mérite un regard avant d'être gardée ou écartée.

### En pratique
```python
# règle des quartiles : bornes au-delà desquelles une valeur est suspecte
q1, q3 = frais.quantile([0.25, 0.75])
ecart = q3 - q1
bas, haut = q1 - 1.5 * ecart, q3 + 1.5 * ecart
suspects = frais[(frais < bas) | (frais > haut)]
print(round(haut), len(suspects), round(suspects.min()))
```
Comment lire ce résultat : toute valeur au-dessus d'environ 34 490 est signalée : cela concerne 139 assurés sur 1 338, soit un peu plus de 10 %. Aucun n'est une erreur évidente : ce sont des contrats réellement coûteux, souvent ceux de fumeurs. On les garde, mais on le note.

### Le piège
Supprimer toutes les valeurs signalées par automatisme. Les écarter fausserait l'image des cas les plus coûteux, justement ceux qui intéressent un assureur.

### À retenir
- La règle des quartiles signale, elle ne condamne pas.
- On cherche à comprendre une valeur extrême avant de l'écarter.

## Dessiner la distribution {#eda.graph_univarie}
### L'essentiel
Un [[histogramme]] découpe l'éventail des valeurs en tranches de même largeur et dessine, pour chacune, une barre dont la hauteur est le nombre de lignes concernées. On voit d'un coup d'œil où se concentrent les valeurs, si la forme est symétrique, s'il y a plusieurs bosses. Le nombre de tranches est un choix : trop peu, on perd la forme ; trop, on voit du bruit. Pour une colonne de catégories, on utilise des barres horizontales ou verticales qui comptent chaque [[modalité]]. Un bon graphique a toujours un titre et des axes nommés.

### En pratique
```python
# histogramme des frais en 30 tranches, avec titre et axes nommés
import matplotlib.pyplot as plt
plt.hist(frais, bins=30)
plt.title("Répartition des frais annuels")
plt.xlabel("Frais (euros)")
plt.ylabel("Nombre d'assurés")
```
Comment lire ce résultat : la grande barre à gauche montre que la plupart des assurés coûtent peu. À droite, la queue s'étire jusqu'à plus de 60 000 : quelques contrats très chers. Cette forme asymétrique explique l'écart entre la moyenne et la [[médiane]] vu plus haut.

### Le piège
Un graphique sans titre ni légende des axes. Le lecteur ne sait plus ce qu'il regarde, ni en quelle unité, et le message se perd.

### À retenir
- Un histogramme montre la forme : centre, étalement, bosses.
- Titre et axes nommés : toujours.

## Sources {#sources}
- Notebook de cours 003 (analyse et visualisation), présentation 1, `brief-machine-learning/01_EDA_insurance.ipynb` : adapté pour Mission Data.
