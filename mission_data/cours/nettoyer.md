# Réparer un fichier abîmé

## Ouverture {#intro}
### De quoi parle ce cours
Un fichier réel est rarement propre : des cases restent vides, des lignes apparaissent deux fois, un nombre est lu comme du texte, une même ville s'écrit de trois façons. Le cabinet ne livre jamais un résultat construit sur de telles données sans les avoir réparées. Ce cours suit un fichier de passagers du Titanic, volontairement imparfait, et montre comment le remettre en état sans perdre d'information utile.

### Ce que vous saurez faire
- Repérer les cases vides et choisir quoi en faire.
- Trouver et supprimer les lignes en double.
- Corriger le type d'une colonne mal lue.
- Nettoyer des textes qui s'écrivent de plusieurs façons.

### À lire avant
- [Ouvrir et parcourir un tableau](#/cours/lire)

## Repérer et traiter les cases vides {#pd.manquants}
### L'essentiel
Un tableau réel a des trous : une [[valeur manquante]] est une case où personne n'a rien saisi. C'est comme un questionnaire rendu avec des questions sautées. Ces trous ne sont pas sans conséquence : la plupart des calculs les ignorent en silence, et la plupart des modèles refusent de travailler avec eux. La première étape est de les compter, colonne par colonne. La seconde est de choisir : supprimer les lignes concernées si elles sont rares, ou remplir le trou par une valeur raisonnable, comme la [[médiane]] de la colonne, quand on ne veut pas perdre la ligne.

### En pratique
```python
# on ouvre le fichier des passagers
import pandas as pd
titanic = pd.read_csv("titanic.csv")

# cases vides par colonne, seulement celles qui en ont
vides = titanic.isna().sum()
print(vides[vides > 0])
```
```python
# on remplit l'âge manquant par l'âge médian, sur une copie
propre = titanic.copy()
propre["Age"] = propre["Age"].fillna(propre["Age"].median())
print(propre["Age"].isna().sum())
```
Comment lire ce résultat : la colonne `Age` a 177 cases vides sur 891 lignes, soit un passager sur cinq ; `Cabin` en a 687, presque toutes. Après remplissage par la médiane, il ne reste aucun trou dans l'âge. Pour la cabine, la colonne est trop vide pour être réparée.

### Le piège
Remplir ou supprimer sans réfléchir. Une colonne vide aux trois quarts n'apprend rien, et une médiane appliquée trop largement fait croire à une exactitude qui n'existe pas. La mission vous demandera de justifier le choix.

### À retenir
- On compte les trous avant de décider.
- Supprimer si c'est rare, remplir si l'on veut garder la ligne, écarter la colonne si elle est presque vide.

## Trouver et supprimer les doublons {#pd.doublons}
### L'essentiel
Un [[doublon]] est une ligne répétée à l'identique, souvent après une saisie en double ou une fusion de fichiers. Un doublon est dangereux, car il compte deux fois dans les moyennes et peut se retrouver à la fois dans les données d'entraînement et dans les données de test, ce qui rend l'évaluation trop flatteuse. On les repère en demandant à [[pandas]] quelles lignes ressemblent trait pour trait à une ligne précédente. On les supprime en conservant la première apparition. Attention : deux personnes réelles peuvent avoir les mêmes valeurs, d'où l'intérêt de connaître le fichier.

### En pratique
```python
# le fichier des assurés contient-il des lignes en double ?
assurance = pd.read_csv("assurance.csv")
print(assurance.duplicated().sum())

# on garde la première apparition et on contrôle la taille
sans_doublon = assurance.drop_duplicates()
print(assurance.shape, sans_doublon.shape)
```
Comment lire ce résultat : une seule ligne est en double sur 1 338. Après suppression, il reste 1 337 lignes. C'est peu, mais le réflexe compte : sur un fichier plus abîmé, l'écart serait bien plus grand.

### Le piège
Supprimer des lignes qui se ressemblent mais ne sont pas un vrai doublon : deux assurés peuvent avoir le même âge, le même sexe et les mêmes frais par hasard. Si le fichier a un identifiant, c'est lui qui décide.

### À retenir
- On compte les doublons, on garde la première apparition, on contrôle la taille.
- Un identifiant unique est le meilleur détecteur.

## Corriger le type d'une colonne {#pd.types}
### L'essentiel
Chaque colonne a un type : entier, décimal, texte, date. Si le fichier contient un mot parasite dans une colonne de nombres, par exemple « n/a » ou « inconnu », [[pandas]] lit toute la colonne comme du texte, et plus aucun calcul n'est possible. Il faut alors convertir : demander à pandas de lire chaque valeur comme un nombre, et de mettre une case vide à la place de celles qu'il ne comprend pas. On peut aussi déclarer qu'une colonne contient quelques catégories, ce qui la rend plus légère et plus claire pour les modèles.

### En pratique
```python
# une colonne de nombres abîmée par un texte parasite
bruit = pd.Series(["12", "7.5", "n/a", "30"])

# conversion : ce qui n'est pas un nombre devient une case vide
nombres = pd.to_numeric(bruit, errors="coerce")
print(nombres.tolist())
```
```python
# la colonne « Embarked » comme catégorie
titanic["Embarked"] = titanic["Embarked"].astype("category")
print(titanic["Embarked"].cat.categories.tolist())
```
Comment lire ce résultat : « n/a » est devenu une case vide, tandis que les trois autres valeurs sont redevenues des nombres calculables. Le port d'embarquement n'a que trois catégories : C, Q et S.

### Le piège
Convertir sans regarder ce qui a échoué. Une conversion forcée transforme les erreurs en cases vides : si leur nombre explose, il faut remonter à la source plutôt que de les laisser passer.

### À retenir
- Une colonne de nombres lue comme du texte signale un parasite.
- Après une conversion forcée, on recompte les cases vides.

## Nettoyer des textes {#pd.textes}
### L'essentiel
Les textes saisis à la main sont pleins de variantes : majuscules, espaces en trop, accents. « Paris », « paris » et « Paris  » désignent la même ville, mais l'ordinateur y voit trois valeurs différentes, et un regroupement donnera trois groupes. On normalise donc : on retire les espaces autour, on met tout en minuscules, on remplace les variantes connues. On peut aussi extraire une information cachée dans un texte, comme le titre de civilité d'un nom. Ces opérations s'appliquent à toute la colonne d'un coup, grâce aux outils dédiés au texte.

### En pratique
```python
# un texte irrégulier : espaces et majuscules différentes
villes = pd.Series([" Paris", "paris ", "LYON", "Lyon"])
print(villes.str.strip().str.lower().value_counts().to_dict())
```
```python
# le titre se trouve entre la virgule et le point dans « Nom, Titre. Prénom »
titres = titanic["Name"].str.extract(r", ([A-Za-z ]+)\.")[0]
print(titres.value_counts().head(4).to_dict())
```
Comment lire ce résultat : après nettoyage, il n'y a plus que deux villes, avec deux occurrences chacune. Dans le fichier du Titanic, le titre le plus fréquent est « Mr », devant « Miss » et « Mrs » : une information précieuse, cachée dans un texte.

### Le piège
Nettoyer sans contrôler. Un remplacement trop large peut fusionner deux valeurs réellement différentes ; on compare toujours le nombre de valeurs distinctes avant et après.

### À retenir
- On retire les espaces et on uniformise la casse avant de compter.
- Un texte peut cacher une colonne utile.

## Sources {#sources}
- Notebooks de cours 002 (pandas) et 004 (préparation), présentation 2 et son discours : adapté pour Mission Data.
