# Faire travailler plusieurs modèles ensemble

## Ouverture {#intro}
### De quoi parle ce cours
Un seul modèle peut se tromper ; cent modèles qui votent se trompent rarement tous au même endroit. Les méthodes d'ensemble combinent un grand nombre de petits modèles pour en obtenir un plus fiable. Elles dominent aujourd'hui la plupart des projets sur données de type tableau. Ce cours présente les deux grandes familles, la [[forêt aléatoire]] et le [[boosting]], sur la survie des passagers du Titanic.

### Ce que vous saurez faire
- Construire une forêt aléatoire et comprendre pourquoi elle généralise mieux qu'un arbre isolé.
- Construire un modèle de boosting et régler son rythme d'apprentissage.

### À lire avant
- [Prédire une catégorie (classification)](#/cours/categorie)
- [Assembler et régler un modèle](#/cours/regler)

## Une forêt d'arbres {#ens.foret}
### L'essentiel
Un [[arbre de décision]] est vite trop spécialisé. Pour corriger cela, on en fait pousser des centaines, chacun sur un échantillon différent des lignes, et sur un sous-ensemble de colonnes tiré au hasard à chaque question. Les arbres se trompent chacun à leur manière ; leurs erreurs se compensent quand ils votent. C'est une [[forêt aléatoire]]. Elle est robuste, demande peu de réglages et fournit gratuitement une mesure de l'importance des colonnes. Son prix est le temps de calcul, et la perte de lisibilité : on ne lit plus une forêt comme un organigramme.

### En pratique
```python
# les données du Titanic et un découpage à 80 % / 20 %
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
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
# 200 arbres limités à 6 niveaux, comparés à un arbre seul
from sklearn.tree import DecisionTreeClassifier
foret = RandomForestClassifier(n_estimators=200, max_depth=6, random_state=0).fit(X_app, y_app)
seul = DecisionTreeClassifier(max_depth=6, random_state=0).fit(X_app, y_app)
print(round(seul.score(X_test, y_test), 3), round(foret.score(X_test, y_test), 3))
print(dict(zip(colonnes, foret.feature_importances_.round(2))))
```
Comment lire ce résultat : la forêt dépasse l'arbre isolé de quelques points sur le test, grâce au vote de ses 200 arbres. L'importance des colonnes confirme le rôle du sexe et du prix du billet, mais ne dit pas dans quel sens elles jouent.

### Le piège
Croire qu'une forêt ne peut pas surapprendre. Elle est plus robuste, mais avec des arbres très profonds et peu de données, l'écart entre entraînement et test reste à surveiller.

### À retenir
- Beaucoup d'arbres différents qui votent généralisent mieux qu'un seul.
- Peu de réglages, mais on garde un œil sur l'écart entraînement-test.

## Corriger les erreurs une à une {#ens.boosting}
### L'essentiel
Le [[boosting]] suit une autre logique. On construit les petits arbres l'un après l'autre : chacun s'attache à corriger les erreurs commises par l'ensemble des précédents. À chaque étape, on ajoute une petite correction, dosée par le [[taux d'apprentissage]]. Un taux faible demande plus d'arbres, mais donne souvent un modèle plus précis. Des implémentations très rapides, comme [[XGBoost]], rendent cette méthode très compétitive. Plus sensible aux réglages qu'une forêt, elle peut apprendre le bruit si l'on enchaîne trop d'arbres : on surveille donc le score sur des données de validation.

### En pratique
```python
# 100 petits arbres, chacun corrigeant les erreurs des précédents
from xgboost import XGBClassifier
boost = XGBClassifier(n_estimators=100, max_depth=3, learning_rate=0.1, random_state=0)
boost.fit(X_app, y_app)
print(round(boost.score(X_app, y_app), 3), round(boost.score(X_test, y_test), 3))
```
Comment lire ce résultat : le score du boosting sur le test se situe au niveau de la forêt, voire un peu au-dessus, avec des arbres bien plus petits. Le score d'entraînement (0,89) dépasse un peu celui du test (0,83) : l'écart de six points reste modéré, le modèle ne s'est pas contenté de retenir les données.

### Le piège
Augmenter sans fin le nombre d'arbres. Le score d'entraînement monte sans cesse alors que celui de validation (des données mises de côté pendant l'apprentissage) finit par redescendre : on s'arrête à ce moment-là.

### À retenir
- Le boosting ajoute des arbres qui corrigent les erreurs des précédents.
- Taux d'apprentissage faible et nombre d'arbres raisonnable : le bon compromis.

## Sources {#sources}
- Notebook de cours 008 (méthodes d'ensemble et XGBoost) : adapté pour Mission Data.
