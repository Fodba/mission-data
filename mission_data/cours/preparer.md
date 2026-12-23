# Préparer les données pour un modèle

## Ouverture {#intro}
### De quoi parle ce cours
Un modèle d'[[apprentissage automatique]] (en anglais, machine learning) est exigeant : il ne comprend que des nombres, refuse les trous et se laisse troubler par des colonnes d'échelles très différentes. La préparation consiste à transformer le fichier du client en un tableau que l'ordinateur sait lire. C'est souvent la partie la plus longue du travail, et celle qui influence le plus la qualité du résultat. Les exemples de ce cours portent sur les passagers du Titanic.

### Ce que vous saurez faire
- Combler les cases vides avec une valeur raisonnée.
- Transformer des colonnes de texte en colonnes de nombres.
- Mettre des colonnes d'échelles différentes sur la même base.
- Créer de nouvelles colonnes plus parlantes à partir des anciennes.

### À lire avant
- [Réparer un fichier abîmé](#/cours/nettoyer)
- [Décrire une colonne](#/cours/decrire)

## Combler les cases vides {#prep.imputation}
### L'essentiel
Un modèle ne sait pas calculer avec une case vide. Combler consiste à y mettre une valeur choisie avec soin : la [[médiane]] d'une colonne de nombres, la valeur la plus fréquente d'une colonne de catégories. Cette valeur ne vient pas de nulle part : on la calcule à partir des données d'entraînement, puis on la réutilise telle quelle sur les nouvelles données. Calculer la médiane sur l'ensemble du fichier, y compris la partie réservée au test, laisserait fuiter de l'information. On peut aussi ajouter une colonne qui signale quelles cases étaient vides : l'absence est parfois une information.

### En pratique
```python
# la stratégie de l'outil de remplissage est la médiane
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
titanic = pd.read_csv("titanic.csv")
# on met d'abord une partie de côté (le test) : la médiane ne la verra pas
app, test = train_test_split(titanic, test_size=0.2, random_state=0)
imputeur = SimpleImputer(strategy="median")
# on apprend la médiane sur l'entraînement seul, puis on remplit les deux parties avec la même valeur
app[["Age"]] = imputeur.fit_transform(app[["Age"]])
test[["Age"]] = imputeur.transform(test[["Age"]])
print(imputeur.statistics_, app["Age"].isna().sum(), test["Age"].isna().sum())
```
Comment lire ce résultat : la médiane apprise sur l'entraînement est 29 ans. Elle a servi à remplir les cases vides des deux parties : il reste 0 trou dans chacune (les deux derniers nombres). Le test n'a pas servi à calculer cette valeur ; l'outil la retient et l'applique à l'identique, comme il le ferait sur de futurs passagers.

### Le piège
Calculer la valeur de remplissage sur tout le fichier avant de séparer apprentissage et test. Le modèle bénéficie alors d'informations venant des données de test, et son score est trop optimiste.

### À retenir
- On apprend la valeur de remplissage sur l'entraînement uniquement.
- Une case vide peut elle-même être une information.

## Transformer le texte en nombres {#prep.encodage}
### L'essentiel
Un modèle ne lit pas « male » ou « female ». Il faut remplacer les catégories par des nombres. Pour une colonne à deux [[modalité|modalités]], on peut simplement coder 0 et 1. Pour une colonne à plusieurs modalités sans ordre, comme un port ou une région, on crée une colonne par modalité, qui vaut 1 si la ligne appartient à cette modalité et 0 sinon : c'est l'[[encodage à chaud]]. Remplacer trois régions par 1, 2 et 3 serait trompeur, car le modèle y verrait un ordre et des distances qui n'existent pas.

### En pratique
```python
# une colonne par modalité du port d'embarquement
ports = pd.get_dummies(titanic["Embarked"], prefix="port", dtype=int)

# les trois premières lignes
print(ports.head(3))
print(ports.sum().to_dict())
```
Comment lire ce résultat : chaque ligne a un seul 1 parmi les trois colonnes, celle de son port. Le total par colonne retrouve les effectifs des ports : 168 passagers pour C, 77 pour Q, 644 pour S. Les deux passagers sans port ont une ligne de zéros.

### Le piège
Coder des catégories sans ordre par des nombres successifs. Le modèle croit alors que « la région 3 » est trois fois « la région 1 » et apprend une logique absurde.

### À retenir
- Deux modalités : 0 et 1. Plus de deux, sans ordre : une colonne par modalité.
- Ne jamais numéroter des catégories qui n'ont pas d'ordre.

## Mettre les colonnes à la même échelle {#prep.echelle}
### L'essentiel
L'âge va de 0 à 80, le prix du billet de 0 à 512. Pour certains modèles, qui comparent des distances ou ajustent des [[coefficient|coefficients]], une colonne aux grandes valeurs écrase les autres sans raison. On les met donc à la même échelle. La [[standardisation]] soustrait la moyenne et divise par l'[[écart-type]] : chaque colonne se retrouve centrée sur zéro, avec une dispersion de un. Les [[arbre de décision|arbres de décision]] n'en ont pas besoin, mais les modèles linéaires et les méthodes de voisinage en ont besoin. Comme pour le remplissage, on apprend les paramètres sur l'entraînement seul.

### En pratique
```python
# standardisation de deux colonnes : moyenne 0 et écart-type 1
from sklearn.preprocessing import StandardScaler
# la moyenne et l'écart-type s'apprennent sur l'entraînement (app) ; le test est transformé avec les mêmes valeurs
echelle = StandardScaler()
app_standard = echelle.fit_transform(app[["Age", "Fare"]])
test_standard = echelle.transform(test[["Age", "Fare"]])
print(app_standard.mean(axis=0).round(2), app_standard.std(axis=0).round(2))
print(test_standard.mean(axis=0).round(2))
```
Comment lire ce résultat : sur l'entraînement, les deux colonnes sont exactement centrées sur zéro, avec un écart-type de un (première et deuxième lignes). Sur le test, mis à l'échelle avec les valeurs de l'entraînement, les moyennes sont proches de zéro sans l'être exactement (−0,01 et 0,03) : c'est normal, et c'est le signe que le test n'a pas servi à régler l'échelle. L'âge et le prix du billet, qui n'avaient aucune commune mesure, peuvent maintenant peser de la même façon dans le modèle.

### Le piège
Standardiser avant de séparer entraînement et test. La moyenne et l'écart-type doivent venir de l'entraînement seul, sinon des informations du test s'infiltrent dans la préparation.

### À retenir
- Standardiser : retrancher la moyenne, diviser par l'écart-type.
- Les paramètres s'apprennent sur l'entraînement uniquement.

## Créer de nouvelles colonnes {#prep.features}
### L'essentiel
Les colonnes d'un fichier ne sont pas toujours les plus parlantes. Une [[caractéristique]] est une colonne que l'on crée à partir des autres pour mieux exprimer une idée. Le nombre de frères, sœurs, conjoints, parents et enfants à bord se combine en une seule colonne « taille de la famille ». Un nom contient un titre. Une date contient un jour de la semaine. Ces colonnes apportent au modèle un savoir que l'analyste possède déjà. La qualité des caractéristiques compte souvent davantage que le choix de l'algorithme.

### En pratique
```python
# la taille de la famille : la personne elle-même, plus ses proches à bord
titanic["famille"] = titanic["SibSp"] + titanic["Parch"] + 1

# taux de survie selon la taille de la famille
print(titanic.groupby("famille")["Survived"].mean().round(2).head(5))
```
Comment lire ce résultat : les passagers seuls ont un taux de survie de 30 %, les petites familles de deux à quatre personnes s'en sortent nettement mieux, jusqu'à 72 % pour quatre. Les familles de cinq personnes ou plus s'en sortent le moins bien, avec 20 %. La colonne créée révèle donc un lien que les colonnes d'origine masquaient.

### Le piège
Créer une colonne à partir de la [[cible]] ou de ce qui n'est connu qu'après coup : le modèle semble parfait, mais il triche. On vérifie que chaque colonne créée est disponible au moment de la prédiction.

### À retenir
- Une bonne caractéristique traduit une idée du métier.
- Elle ne doit pas contenir la réponse.

## Sources {#sources}
- Notebook de cours 004 (préparation), présentation 2, `brief-machine-learning/02_Preparation_donnees.ipynb`, `preprocessing.py` : adapté pour Mission Data.
