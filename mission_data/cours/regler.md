# Assembler et régler un modèle

## Ouverture {#intro}
### De quoi parle ce cours
Un modèle utile n'est pas seulement un algorithme : c'est une chaîne complète, de la préparation des colonnes à la prédiction, que l'on doit pouvoir rejouer à l'identique sur de nouvelles données. Cette chaîne a des réglages, et leur choix influence fortement le résultat. Ce cours montre comment assembler la chaîne en un seul objet, chercher les meilleurs réglages sans tricher, garder les colonnes utiles et comprendre celles qui comptent vraiment.

### Ce que vous saurez faire
- Enchaîner préparation et modèle dans un [[pipeline]].
- Chercher les meilleurs réglages en essayant toutes les combinaisons.
- Chercher les meilleurs réglages en tirant des combinaisons au hasard.
- Ne garder que les colonnes les plus utiles.
- Mesurer l'importance de chaque colonne.

### À lire avant
- [Juger un modèle honnêtement](#/cours/evaluer)
- [Prédire une catégorie (classification)](#/cours/categorie)

## Enchaîner les étapes dans un pipeline {#pipe.pipeline}
### L'essentiel
Une chaîne de préparation comprend des étapes : combler les cases vides, standardiser les nombres, encoder les textes, puis apprendre. Les écrire à la main, l'une après l'autre, pousse à la faute : on oublie une étape sur les nouvelles données, ou l'on apprend la préparation sur le test. Un [[pipeline]] réunit toutes les étapes dans un seul objet. On l'entraîne d'un bloc, et chaque étape n'apprend que sur les données d'entraînement. Évalué par [[validation croisée]], il recalcule la préparation à chaque tour, ce qui supprime la [[fuite de données]].

### En pratique
![Les étapes de préparation enchaînées avec le modèle dans un seul objet qui apprend et se rejoue d'un bloc](schema-pipeline.png)

```python
# les outils de la chaîne, et les colonnes du Titanic
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
t = pd.read_csv("titanic.csv")
X, y = t[["Pclass", "Age", "Fare", "Sex"]], t["Survived"]
```
```python
# nombres : remplissage puis échelle ; texte : une colonne par modalité
prepa = ColumnTransformer([
    ("nombres", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), ["Pclass", "Age", "Fare"]),
    ("texte", OneHotEncoder(), ["Sex"]),
])
pipeline = make_pipeline(prepa, LogisticRegression(max_iter=1000))
print(cross_val_score(pipeline, X, y, cv=5).mean().round(3))
```
Comment lire ce résultat : le pipeline traite à la fois les cases vides de l'âge, les échelles et le texte du sexe, puis apprend. Sa part de bonnes réponses moyenne sur cinq découpages avoisine 0,79 ; la préparation est refaite à chaque découpage, sans fuite.

### Le piège
Préparer le tableau en dehors du pipeline puis le donner à la validation croisée. Chaque découpage hérite alors d'une préparation qui a vu le test, et le score est surestimé.

### À retenir
- Un pipeline contient toute la chaîne, de la préparation à la prédiction.
- Il évite la fuite de données et se rejoue à l'identique.

## Essayer toutes les combinaisons {#pipe.grille}
### L'essentiel
Les [[hyperparamètre|hyperparamètres]] sont les réglages d'un modèle, choisis par l'analyste avant l'apprentissage : la profondeur maximale d'un arbre, la force d'une pénalité. La [[recherche sur grille]] essaie toutes les combinaisons d'une liste de valeurs, évalue chacune par [[validation croisée]], et retient la meilleure. Le principe est simple, mais le coût croît vite : trois réglages à cinq valeurs font cent vingt-cinq essais, chacun répété cinq fois. Le [[jeu de test]] reste à l'écart, jusqu'à la toute fin, pour mesurer honnêtement le modèle retenu.

### En pratique
```python
# on essaie 5 profondeurs et 3 tailles de feuille, évaluées sur l'entraînement seul
from sklearn.model_selection import GridSearchCV, train_test_split
from sklearn.tree import DecisionTreeClassifier
X_app, X_test, y_app, y_test = train_test_split(X, y, test_size=0.2, random_state=0, stratify=y)
arbre = make_pipeline(prepa, DecisionTreeClassifier(random_state=0))
grille = {"decisiontreeclassifier__max_depth": [2, 3, 4, 5, 6], "decisiontreeclassifier__min_samples_leaf": [1, 5, 20]}
recherche = GridSearchCV(arbre, grille, cv=5).fit(X_app, y_app)
print(recherche.best_params_, round(recherche.best_score_, 3), round(recherche.score(X_test, y_test), 3))
```
Comment lire ce résultat : la meilleure combinaison est affichée avec son score en validation croisée, puis son score sur le test, mis de côté. Les deux sont proches : le choix n'a pas été sur-ajusté à l'entraînement, et le chiffre du test est le seul à annoncer au client.

### Le piège
Choisir les réglages en regardant le score du test. Le test sert alors à décider, et il cesse de mesurer : on annonce un score qui n'est plus honnête.

### À retenir
- Réglages choisis par validation croisée sur l'entraînement seul.
- Le test sert une fois, à la fin.

## Tirer des combinaisons au hasard {#pipe.aleatoire}
### L'essentiel
Quand les réglages sont nombreux, la grille devient trop longue. La [[recherche aléatoire]] tire au sort un nombre fixé de combinaisons dans des plages de valeurs, et évalue chacune par [[validation croisée]]. Elle explore des valeurs que la grille n'aurait pas essayées, et couvre mieux l'espace avec le même nombre d'essais. On fixe le nombre d'essais selon le temps disponible. Les résultats sont en général comparables à ceux de la grille, pour une fraction du coût, surtout quand certains réglages comptent beaucoup moins que d'autres.

### En pratique
```python
# 10 combinaisons tirées au hasard dans de larges plages
from scipy.stats import randint
from sklearn.model_selection import RandomizedSearchCV
plages = {"decisiontreeclassifier__max_depth": randint(2, 12), "decisiontreeclassifier__min_samples_leaf": randint(1, 40)}
alea = RandomizedSearchCV(arbre, plages, n_iter=10, cv=5, random_state=0).fit(X_app, y_app)
print(alea.best_params_, round(alea.best_score_, 3))
```
Comment lire ce résultat : avec dix essais seulement, la recherche trouve une combinaison dont le score en validation croisée est du même ordre que celui de la grille complète. La [[graine]] fixée rend le tirage reproductible.

### Le piège
Oublier de fixer la graine : deux exécutions donnent des réglages différents, et l'on ne peut plus reproduire le résultat annoncé au client.

### À retenir
- Un nombre d'essais fixé, des valeurs tirées dans des plages.
- Plus économe qu'une grille quand les réglages sont nombreux.

## Garder les colonnes utiles {#pipe.selection}
### L'essentiel
Toutes les colonnes ne se valent pas. Certaines apportent peu, d'autres ne font que du bruit. Choisir celles qui comptent simplifie le modèle, accélère l'apprentissage et limite le [[surapprentissage]]. Une méthode simple note chaque colonne par un test statistique de son lien avec la [[cible]], puis garde les meilleures. Cette sélection fait partie de la chaîne : elle doit être refaite à chaque tour de [[validation croisée]], sinon la sélection a vu le test. Mettre la sélection dans le [[pipeline]] garantit qu'elle n'utilise que l'entraînement.

### En pratique
```python
# on garde les 3 colonnes les mieux notées, dans le pipeline
from sklearn.feature_selection import SelectKBest, f_classif
selection = make_pipeline(prepa, SelectKBest(f_classif, k=3), LogisticRegression(max_iter=1000))
print(round(cross_val_score(selection, X_app, y_app, cv=5).mean(), 3))
print(selection.fit(X_app, y_app)[1].get_support())
```
Comment lire ce résultat : le score reste proche de celui du pipeline complet, avec trois colonnes au lieu de cinq. Le second affichage montre, dans l'ordre des colonnes préparées (classe, âge, prix, femme, homme), lesquelles sont gardées : le sexe, qui apparaît sous deux formes, et la classe du billet.

### Le piège
Sélectionner les colonnes sur l'ensemble des données avant le découpage. Les colonnes choisies sont celles qui collent au test, et le score est trop beau.

### À retenir
- La sélection se fait dans le pipeline, sur l'entraînement.
- Moins de colonnes, à score égal : un modèle plus simple.

## Mesurer l'importance des colonnes {#pipe.importance}
### L'essentiel
Quelles colonnes le modèle utilise-t-il vraiment ? La méthode par permutation répond sans regarder à l'intérieur du modèle. On mélange au hasard les valeurs d'une colonne dans le [[jeu de test]], ce qui détruit son lien avec la [[cible]], et l'on mesure de combien le score baisse. Plus la baisse est grande, plus la colonne comptait. Cette mesure fonctionne avec n'importe quel modèle, et sur des données que le modèle n'a pas vues. Elle dit ce que le modèle utilise, pas ce qui cause le phénomène.

### En pratique
```python
# on mélange chaque colonne du test et on mesure la perte de score
from sklearn.inspection import permutation_importance
pipeline.fit(X_app, y_app)
resultat = permutation_importance(pipeline, X_test, y_test, n_repeats=10, random_state=0)
print(pd.Series(resultat.importances_mean, index=X.columns).round(3).sort_values(ascending=False))
```
Comment lire ce résultat : le sexe arrive largement en tête : mélanger cette colonne fait perdre plus de vingt points de score. La classe du billet vient ensuite, tandis que l'âge et le prix comptent peu, une fois ces deux-là connues.

### Le piège
Prendre l'importance pour une cause. Une colonne importante pour le modèle peut simplement en remplacer une autre, absente du fichier, et corrélée avec elle.

### À retenir
- On mélange une colonne et l'on regarde de combien le score baisse.
- L'importance dit ce que le modèle utilise, pas ce qui explique le phénomène.

## Sources {#sources}
- Notebook de cours 007 (techniques avancées), présentation 3, diapositives de « Pipeline et optimisation des modèles » et `notes_slides_2-6.md`, `guide_semaine3_comparatif.md` : adapté pour Mission Data.
