# Prédire une catégorie (classification)

## Ouverture {#intro}
### De quoi parle ce cours
Prévoir si un passager survivra ou si un client va résilier, c'est répondre par un choix parmi quelques catégories : on parle de classification. Le travail ne s'arrête pas à construire le modèle : il faut mesurer ses erreurs, qui n'ont pas toutes le même coût, et savoir ce qui se passe quand une catégorie est rare. Les exemples portent sur la survie des passagers du Titanic.

### Ce que vous saurez faire
- Construire un modèle qui donne une probabilité d'appartenir à une catégorie.
- Mesurer la qualité des réponses avec plusieurs indicateurs.
- Lire un tableau qui compte les bonnes et les mauvaises réponses.
- Construire un [[arbre de décision]] et en lire les règles.
- Traiter une catégorie rare.
- Juger un modèle indépendamment du [[seuil]] de décision.

### À lire avant
- [Préparer les données pour un modèle](#/cours/preparer)
- [Juger un modèle honnêtement](#/cours/evaluer)

## Estimer une probabilité {#clf.logistique}
### L'essentiel
Malgré son nom, la [[régression logistique]] sert à classer. Au lieu de prédire un nombre quelconque, elle calcule une probabilité comprise entre zéro et un : celle que la ligne appartienne à la catégorie recherchée. Elle combine les colonnes en une somme pondérée, comme la [[régression linéaire]], puis écrase le résultat entre zéro et un. Pour trancher, on compare la probabilité à un [[seuil]], souvent un demi : au-dessus, on répond oui. Comme la régression linéaire, ce modèle se lit : chaque [[coefficient]] dit si la colonne rend la catégorie plus ou moins probable.

### En pratique
```python
# données du Titanic : âge rempli, sexe en 0 et 1, quatre colonnes explicatives
import pandas as pd
from sklearn.model_selection import train_test_split
t = pd.read_csv("titanic.csv")
t["femme"] = (t["Sex"] == "female").astype(int)
colonnes = ["Pclass", "Age", "femme", "Fare"]
X_app, X_test, y_app, y_test = train_test_split(t[colonnes], t["Survived"], test_size=0.2, random_state=0, stratify=t["Survived"])
# l'âge manquant est rempli par la médiane de l'entraînement seul, pour les deux parties
mediane_age = X_app["Age"].median()
X_app = X_app.fillna({"Age": mediane_age})
X_test = X_test.fillna({"Age": mediane_age})
```
```python
# modèle standardisé : probabilité de survie des trois premiers passagers du test
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
modele = make_pipeline(StandardScaler(), LogisticRegression()).fit(X_app, y_app)
print(modele.predict_proba(X_test)[:3].round(2))
print(round(modele.score(X_test, y_test), 3))
print(round((y_test == 0).mean(), 2))  # référence : répondre toujours « non »
```
Comment lire ce résultat : chaque ligne donne deux probabilités, celle de non-survie puis celle de survie, qui se complètent à un. La première valeur affichée après les probabilités est la part de bonnes réponses sur le test, qui avoisine 0,80 ; la dernière est la référence, 0,61, obtenue en répondant toujours « non » : le modèle est très au-dessus.

### Le piège
Prendre une probabilité pour une certitude. Un passager à 0,55 est classé parmi les survivants, mais ce n'est guère plus qu'un tirage à pile ou face.

### À retenir
- Le modèle donne une probabilité, le seuil donne la réponse.
- On compare toujours à la référence qui répond la catégorie la plus fréquente.

## Mesurer la qualité des réponses {#clf.metriques}
### L'essentiel
La part de bonnes réponses ne dit pas tout. Deux erreurs sont possibles : annoncer une survie qui n'a pas lieu, ou manquer un survivant. La [[précision]] répond à : parmi ceux que le modèle annonce comme survivants, quelle part l'est vraiment ? Le [[rappel]] répond à : parmi les vrais survivants, quelle part le modèle retrouve-t-il ? Un modèle prudent a une bonne précision et un faible rappel ; un modèle généreux, l'inverse. Le [[score F1]] résume les deux en un seul nombre. Selon le client, une erreur coûte plus que l'autre : c'est lui qui décide ce qui compte.

### En pratique
```python
# trois indicateurs sur le jeu de test
from sklearn.metrics import precision_score, recall_score, f1_score
predits = modele.predict(X_test)
print(round(precision_score(y_test, predits), 2), round(recall_score(y_test, predits), 2), round(f1_score(y_test, predits), 2))
```
Comment lire ce résultat : une précision proche de 0,77 signifie que trois survivants annoncés sur quatre le sont réellement. Un rappel proche de 0,68 signifie que le modèle retrouve près de sept survivants sur dix. Les deux sont du même ordre : le modèle n'est ni trop prudent ni trop généreux.

### Le piège
Ne regarder que la part de bonnes réponses. Sur une catégorie rare, un modèle qui ne détecte jamais rien peut afficher plus de 90 % de bonnes réponses, tout en étant totalement inutile.

### À retenir
- Précision : fiabilité des alertes. Rappel : part des cas retrouvés.
- Le client choisit l'erreur qu'il veut éviter le plus.

## Lire la matrice de confusion {#clf.confusion}
### L'essentiel
La [[matrice de confusion]] compte tout ce que le modèle a répondu, case par case. En ligne, la réalité ; en colonne, la réponse du modèle. Sur la diagonale se trouvent les bonnes réponses : les vrais négatifs et les vrais positifs. Hors de la diagonale se trouvent les deux types d'erreur : les [[faux positif|faux positifs]], à tort annoncés, et les [[faux négatif|faux négatifs]], manqués. Cette matrice est le point de départ de tous les autres indicateurs, et elle montre à quoi ressemblent les erreurs. Elle se lit en pourcentage par ligne pour comparer des catégories de tailles différentes.

### En pratique
```python
# matrice de confusion du modèle sur le test
from sklearn.metrics import ConfusionMatrixDisplay
affichage = ConfusionMatrixDisplay.from_predictions(y_test, predits, display_labels=["Décédé", "Survivant"], cmap="Blues")
```
Comment lire ce résultat : la case en haut à gauche compte les décédés bien reconnus, celle en bas à droite les survivants bien reconnus. Les deux autres cases, hors diagonale, comptent les erreurs : une vingtaine de survivants manqués, et une quinzaine de décédés annoncés survivants. La matrice dit où le modèle se trompe, ce qu'un seul pourcentage ne peut pas faire.

### Le piège
Lire la matrice dans le mauvais sens. On vérifie toujours si les lignes sont la réalité et les colonnes la réponse du modèle, avant de nommer les erreurs.

### À retenir
- Diagonale : bonnes réponses. Hors diagonale : les deux sortes d'erreur.
- Tous les indicateurs de classification se calculent à partir d'elle.

## Construire un arbre de décision {#clf.arbres}
### L'essentiel
Un [[arbre de décision]] pose une suite de questions simples, chacune sur une colonne : le passager est-il une femme ? Son billet coûte-t-il plus de 50 ? À chaque question, les données se séparent en deux, jusqu'à des groupes assez homogènes pour répondre. L'arbre se lit comme un organigramme, ce qui le rend très explicable. Il capture sans effort des interactions et des [[seuil|seuils]]. Son défaut est de pouvoir apprendre par cœur : on limite donc sa profondeur. Les règles qu'il découvre servent souvent au client pour mieux comprendre ses propres données.

### En pratique
![Un arbre à deux niveaux : une première question sur le sexe, puis une seconde question selon la réponse, jusqu'à une réponse finale](schema-arbre-decision.png)

```python
# un arbre limité à trois niveaux, et ses règles écrites en texte
from sklearn.tree import DecisionTreeClassifier, export_text
arbre = DecisionTreeClassifier(max_depth=3, random_state=0).fit(X_app, y_app)
print(export_text(arbre, feature_names=colonnes))
print(round(arbre.score(X_test, y_test), 3))
```
Comment lire ce résultat : la première question de l'arbre porte sur le sexe : c'est la colonne qui sépare le mieux survivants et décédés. Pour les hommes, la deuxième question porte sur le prix du billet ; pour les femmes, sur la classe du billet. Chaque feuille donne la réponse finale pour les passagers qui y arrivent.

### Le piège
Laisser l'arbre grandir sans limite. Il finit par poser une question par passager et obtient un score parfait à l'entraînement, qui ne se retrouve pas sur le test.

### À retenir
- Un arbre est une suite de questions oui ou non, lisible comme un organigramme.
- On limite sa profondeur pour qu'il généralise.

## Traiter une catégorie rare {#clf.desequilibre}
### L'essentiel
Dans la détection de fraude ou de panne, la catégorie qui compte est rare : un cas sur cent, parfois moins. Un modèle apprend alors à répondre « rien à signaler » presque tout le temps, et obtient une excellente part de bonnes réponses sans jamais trouver ce que l'on cherche. Plusieurs remèdes existent. On peut donner plus de poids à la catégorie rare pendant l'apprentissage, ou la dupliquer artificiellement. On peut aussi baisser le [[seuil]] de décision. Dans tous les cas, on juge le résultat avec le [[rappel]] de la catégorie rare, non avec la part de bonnes réponses.

### En pratique
```python
# on ne garde que 60 survivants : la catégorie « survivant » devient rare
rare = pd.concat([t[t["Survived"] == 0], t[t["Survived"] == 1].sample(60, random_state=0)])
Xr_app, Xr_test, yr_app, yr_test = train_test_split(rare[colonnes], rare["Survived"], random_state=0, stratify=rare["Survived"])
mediane_rare = Xr_app["Age"].median()
Xr_app = Xr_app.fillna({"Age": mediane_rare})
Xr_test = Xr_test.fillna({"Age": mediane_rare})
for poids in (None, "balanced"):
    m = LogisticRegression(class_weight=poids, max_iter=1000).fit(Xr_app, yr_app)
    print(poids, round(recall_score(yr_test, m.predict(Xr_test)), 2))
```
Comment lire ce résultat : sans correction, le rappel de la catégorie rare reste bas, 0,40 : le modèle manque six survivants sur dix. Avec les poids équilibrés, il monte à 0,67 : il en retrouve nettement plus, au prix de quelques fausses alertes de plus.

### Le piège
Se réjouir d'une part de bonnes réponses de 90 % sur un fichier où 90 % des lignes appartiennent à la même catégorie. Le modèle n'a rien appris.

### À retenir
- Pour une catégorie rare, on juge avec le rappel et la [[précision]] de cette catégorie.
- Des poids équilibrés aident à ne pas ignorer la catégorie rare.

## Juger sans choisir de seuil {#clf.roc}
### L'essentiel
Le choix du [[seuil]] de décision modifie le compromis entre [[faux positif|faux positifs]] et [[faux négatif|faux négatifs]]. Pour juger un modèle indépendamment de ce choix, on trace la [[courbe ROC]] : pour chaque seuil possible, on place le taux de vrais positifs en fonction du taux de faux positifs. Un modèle sans intérêt suit la diagonale ; un modèle excellent s'approche du coin supérieur gauche. L'aire sous cette courbe, notée [[AUC]], résume tout en un nombre : 0,5 pour le hasard, 1 pour le modèle parfait. Elle donne la probabilité de classer un cas positif au-dessus d'un cas négatif.

### En pratique
```python
# courbe ROC du modèle logistique, avec la diagonale du hasard
import matplotlib.pyplot as plt
from sklearn.metrics import roc_auc_score, roc_curve
proba = modele.predict_proba(X_test)[:, 1]
faux, vrais, _ = roc_curve(y_test, proba)
plt.plot(faux, vrais, label=f"modèle (AUC = {roc_auc_score(y_test, proba):.2f})")
plt.plot([0, 1], [0, 1], "--", label="hasard")
plt.title("Courbe ROC")
plt.xlabel("Taux de faux positifs")
plt.ylabel("Taux de vrais positifs")
plt.legend()
```
Comment lire ce résultat : la courbe s'écarte nettement de la diagonale vers le coin supérieur gauche, avec une AUC de 0,82. Un survivant tiré au hasard reçoit donc, dans 82 % des cas, une probabilité plus élevée qu'un décédé tiré au hasard.

### Le piège
Prendre l'AUC pour une probabilité de bonne réponse. Elle ne dit rien d'un seuil précis : il faut ensuite choisir le seuil qui convient au client.

### À retenir
- La courbe ROC résume tous les seuils possibles.
- AUC : 0,5 pour le hasard, 1 pour un modèle parfait.

## Sources {#sources}
- Notebook de cours 005 (classification) : adapté pour Mission Data.
