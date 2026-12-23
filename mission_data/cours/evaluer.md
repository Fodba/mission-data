# Juger un modèle honnêtement

## Ouverture {#intro}
### De quoi parle ce cours
Construire un modèle est facile ; savoir s'il est bon l'est beaucoup moins. Un modèle qui impressionne sur les données qu'il connaît peut s'effondrer sur de nouveaux cas, et personne ne s'en aperçoit tant qu'on ne l'a pas mis à l'épreuve. Ce cours donne les règles du jeu : séparer les données, se donner un point de comparaison, reconnaître l'apprentissage par cœur, et éviter la triche involontaire. Les exemples portent sur la survie des passagers du Titanic.

### Ce que vous saurez faire
- Séparer les données en une partie d'entraînement et une partie de test.
- Se donner un [[modèle de référence]] à battre.
- Reconnaître un modèle qui a appris par cœur.
- Évaluer un modèle de façon plus stable par [[validation croisée]].
- Repérer et éviter la [[fuite de données]].

### À lire avant
- [Préparer les données pour un modèle](#/cours/preparer)

## Séparer entraînement et test {#prep.decoupage}
### L'essentiel
Un élève qui reçoit les questions de l'examen à l'avance ne prouve rien en les réussissant. Il en va de même d'un modèle. On met donc de côté une partie des données, le [[jeu de test]], que le modèle ne voit jamais pendant l'apprentissage. Le reste, le [[jeu d'entraînement]], sert à apprendre. Le score obtenu sur le test mesure la capacité à généraliser à de nouveaux cas, c'est-à-dire ce qui intéresse le client. On fixe une [[graine]] pour que le découpage soit reproductible, et on garde, quand c'est utile, la même proportion de chaque catégorie dans les deux parties.

### En pratique
![Un fichier coupé en deux parties : environ 80 % des lignes pour apprendre, 20 % mises de côté pour tester](schema-decoupage.png)

```python
# sexe en 0 et 1, quatre colonnes explicatives
import pandas as pd
from sklearn.model_selection import train_test_split
t = pd.read_csv("titanic.csv")
t["femme"] = (t["Sex"] == "female").astype(int)
X, y = t[["Pclass", "Age", "femme", "Fare"]], t["Survived"]
# 80 % pour apprendre, 20 % pour tester, graine fixée
X_app, X_test, y_app, y_test = train_test_split(X, y, test_size=0.2, random_state=0, stratify=y)
# l'âge manquant se remplit après le découpage, avec la médiane de l'entraînement seul
mediane = X_app["Age"].median()
X_app, X_test = X_app.fillna({"Age": mediane}), X_test.fillna({"Age": mediane})
print(X_app.shape, X_test.shape)
```
Comment lire ce résultat : 712 passagers servent à apprendre et 179 sont mis de côté. L'âge manquant est rempli après le découpage, avec la [[médiane]] de l'entraînement : le test n'a aucune part dans cette valeur. L'option de [[stratification]] garde la même part de survivants dans les deux parties, ce qui rend la comparaison équitable.

### Le piège
Regarder le jeu de test pour régler le modèle, puis annoncer le score sur ce même jeu. Il ne mesure plus rien : il a servi à choisir. Le test doit rester intact jusqu'à l'évaluation finale.

### À retenir
- Le test mesure ce que le modèle ne connaît pas.
- On fixe la graine et l'on ne touche plus au test avant la fin.

## Se donner un modèle de référence {#pipe.baseline}
### L'essentiel
Un score de 80 % est-il bon ? Cela dépend de ce qu'on aurait obtenu sans effort. Un [[modèle de référence]] est un modèle volontairement simple, qui répond toujours la même chose : la catégorie la plus fréquente, ou la moyenne. Il fixe le niveau minimal à dépasser. Sur le Titanic, comme 62 % des passagers n'ont pas survécu, répondre « il ne survit pas » à tout le monde suffit à obtenir 62 % de bonnes réponses. Un modèle qui ne bat pas ce niveau n'a rien appris d'utile.

### En pratique
```python
# modèle qui prédit toujours la catégorie la plus fréquente
from sklearn.dummy import DummyClassifier
reference = DummyClassifier(strategy="most_frequent").fit(X_app, y_app)

# part de bonnes réponses sur le test
print(round(reference.score(X_test, y_test), 3))
```
Comment lire ce résultat : la référence obtient environ 0,615 de bonnes réponses sans rien comprendre aux passagers. C'est ce chiffre, et non zéro, que le vrai modèle doit dépasser pour justifier son existence.

### Le piège
Annoncer un score sans le comparer à la référence. Sur des données déséquilibrées, un score élevé peut ne rien prouver du tout.

### À retenir
- On calcule d'abord le score d'un modèle sans intelligence.
- Un modèle utile bat ce score de façon nette.

## Reconnaître l'apprentissage par cœur {#pipe.surapprentissage}
### L'essentiel
Un modèle trop flexible peut mémoriser les données d'entraînement, y compris leur bruit, au lieu d'en tirer des règles générales. Il obtient alors un score parfait sur ce qu'il a vu, et un score nettement plus bas sur de nouveaux cas : c'est le [[surapprentissage]]. Le signe qui ne trompe pas est l'écart entre le score d'entraînement et celui du test. À l'inverse, un modèle trop simple obtient de mauvais scores partout : c'est le [[sous-apprentissage]]. Le bon modèle se situe entre les deux, à une complexité qui généralise.

### En pratique
```python
# un arbre sans limite de profondeur, puis un arbre limité à trois niveaux
from sklearn.tree import DecisionTreeClassifier
for profondeur in (None, 3):
    arbre = DecisionTreeClassifier(max_depth=profondeur, random_state=0).fit(X_app, y_app)
    print(profondeur, round(arbre.score(X_app, y_app), 2), round(arbre.score(X_test, y_test), 2))
```
Comment lire ce résultat : l'arbre sans limite retient presque tout l'entraînement, 0,98 environ, mais chute sur le test : il a appris par cœur. L'arbre limité à trois niveaux obtient un score moins bon à l'entraînement, mais l'écart avec le test est faible : il généralise mieux.

### Le piège
Se réjouir d'un score d'entraînement élevé. Ce qui compte, c'est le score du test, et surtout l'écart entre les deux.

### À retenir
- Gros écart entre entraînement et test : surapprentissage.
- Limiter la complexité d'un modèle réduit souvent l'écart.

## Évaluer de façon plus stable {#pipe.cv}
### L'essentiel
Un seul découpage entraînement/test donne un seul score, qui dépend du hasard : un autre tirage donnerait un autre chiffre. La [[validation croisée]] répète l'exercice. On coupe les données d'apprentissage en cinq parts égales ; chaque part sert à son tour de test, pendant que les quatre autres servent à apprendre. On obtient cinq scores, dont on regarde la moyenne et la dispersion. Une dispersion faible rend le résultat crédible ; une dispersion forte avertit que le score dépend beaucoup des données tirées. Le coût est un temps de calcul multiplié par cinq.

### En pratique
![Cinq tours successifs : à chaque tour, un cinquième différent des données sert de test et les quatre autres servent à apprendre](schema-validation-croisee.png)

```python
# cinq découpages successifs de la part d'apprentissage, avec un arbre limité à trois niveaux
from sklearn.model_selection import cross_val_score
arbre = DecisionTreeClassifier(max_depth=3, random_state=0)
scores = cross_val_score(arbre, X_app, y_app, cv=5)
print(scores.round(3), round(scores.mean(), 3), round(scores.std(), 3))
```
Comment lire ce résultat : les cinq scores se situent entre 0,78 et 0,87 et leur moyenne avoisine 0,82, nettement au-dessus de la référence de 0,62. Leur [[écart-type]] est faible : le résultat ne dépend pas d'un tirage chanceux.

### Le piège
Interpréter la moyenne sans regarder la dispersion. Une moyenne de 0,80 avec des scores allant de 0,6 à 0,95 raconte une autre histoire qu'avec des scores groupés.

### À retenir
- Chaque part sert de test à son tour ; on garde moyenne et dispersion.
- Un score fiable est un score stable.

## Éviter la fuite de données {#pipe.fuite}
### L'essentiel
La [[fuite de données]] survient quand le modèle reçoit, pendant l'apprentissage, une information qu'il n'aura pas au moment de prédire. Cela arrive de deux manières. Une colonne peut contenir la réponse sous une autre forme, comme une date de décès pour prédire un décès. Ou bien une transformation est calculée sur toutes les données avant le découpage, comme une moyenne qui englobe le test. Le score obtenu est alors spectaculaire, et faux. Un score trop beau est donc un signal d'alarme : avant de fêter, on cherche d'où vient la fuite.

### En pratique
```python
# on ajoute une colonne qui recopie la réponse, avec 5 % d'erreurs
import numpy as np
hasard = np.random.default_rng(0)
X_fuite = X_app.copy()
X_fuite["indice"] = y_app.where(hasard.random(len(y_app)) > 0.05, 1 - y_app)
scores = cross_val_score(arbre, X_fuite, y_app, cv=5)
print(round(scores.mean(), 3))
```
Comment lire ce résultat : le score grimpe à environ 0,95, contre environ 0,82 sans la colonne. Un tel saut ne vient pas d'un meilleur modèle, mais d'une colonne qui contient presque la réponse. C'est le réflexe à avoir face à un score trop beau.

### Le piège
Préparer les données sur l'ensemble du fichier avant de les séparer. La fuite est discrète, aucune erreur n'apparaît, et le score flatteur ne s'effondre que le jour de la mise en service.

### À retenir
- Chaque colonne doit exister au moment de la prédiction.
- Toute transformation s'apprend sur l'entraînement seul.

## Sources {#sources}
- Notebook de cours 007 (techniques avancées), `02c_Regression_lineaire.ipynb`, `brief-machine-learning/02c_…` et `04_…`, présentation 3 : adapté pour Mission Data.
