# Résumer, croiser, assembler

## Ouverture {#intro}
### De quoi parle ce cours
Un client veut rarement des milliers de lignes : il veut des totaux, des comparaisons, une réponse à « qui coûte le plus cher ? ». Ce cours montre comment passer d'un tableau détaillé à un tableau de synthèse, comment croiser deux critères, comment réunir deux fichiers qui parlent des mêmes personnes, et comment sauvegarder le résultat pour le remettre au client.

### Ce que vous saurez faire
- Calculer un résumé par groupe.
- Croiser deux colonnes dans un tableau à double entrée.
- Assembler deux tableaux grâce à une colonne commune.
- Enregistrer un tableau dans un fichier.

### À lire avant
- [Ouvrir et parcourir un tableau](#/cours/lire)
- [Réparer un fichier abîmé](#/cours/nettoyer)

## Résumer par groupe {#pd.groupby}
### L'essentiel
Comparer des groupes est la question la plus fréquente d'une analyse : les fumeurs coûtent-ils plus cher que les non-fumeurs ? La démarche se résume en trois temps. On sépare le tableau en groupes selon une colonne, on calcule une statistique pour chaque groupe, puis on rassemble les résultats dans un petit tableau. Une seule instruction fait les trois. On peut demander plusieurs statistiques à la fois : la moyenne, la [[médiane]], le nombre de lignes. Le nombre de lignes de chaque groupe est toujours à regarder, car une moyenne calculée sur trois personnes ne vaut pas celle calculée sur trois cents.

### En pratique
```python
# frais moyens, médians et effectif selon le statut de fumeur
import pandas as pd
df = pd.read_csv("assurance.csv")
bilan = df.groupby("smoker")["charges"].agg(["mean", "median", "count"])
print(bilan.round(0))
```
Comment lire ce résultat : les fumeurs sont 274 et coûtent en moyenne environ 32 050 par an, contre environ 8 434 pour les 1 064 non-fumeurs. L'écart est énorme, près de quatre fois plus : c'est la première grande piste du dossier.

### Le piège
Conclure à partir d'une moyenne sans regarder la taille du groupe, ni la médiane. Un groupe minuscule ou quelques valeurs extrêmes peuvent suffire à créer un écart trompeur.

### À retenir
- Séparer, calculer, rassembler : une instruction suffit.
- On affiche toujours l'effectif à côté de la moyenne.

## Croiser deux colonnes {#pd.pivot}
### L'essentiel
Un [[tableau croisé]] place une colonne en lignes, une autre en colonnes, et affiche une statistique à l'intersection. C'est le format familier des tableaux de bord : on lit d'un coup d'œil comment deux critères se combinent. Par exemple, le coût moyen selon la région et le statut de fumeur. On y voit tout de suite si l'écart entre fumeurs et non-fumeurs est le même partout, ou s'il change d'une région à l'autre. Les cases vides indiquent une combinaison absente des données, ce qui est aussi une information.

### En pratique
```python
# frais moyens selon la région (lignes) et le statut de fumeur (colonnes)
croise = df.pivot_table(index="region", columns="smoker", values="charges", aggfunc="mean")
print(croise.round(0))
```
Comment lire ce résultat : dans les quatre régions, les fumeurs coûtent de trois à plus de quatre fois plus que les non-fumeurs. L'écart ne vient donc pas de la région : le tabac est un facteur à part entière.

### Le piège
Croiser trop de critères : chaque case devient trop petite pour que sa moyenne soit fiable. Deux critères suffisent presque toujours.

### À retenir
- Un tableau croisé montre comment deux critères se combinent.
- Une case vide est une combinaison qui n'existe pas dans les données.

## Assembler deux tableaux {#pd.fusion}
### L'essentiel
Les informations d'un client sont souvent réparties dans plusieurs fichiers : l'un décrit les personnes, l'autre leurs contrats. Pour les réunir, on s'appuie sur une colonne commune, la [[clé]], qui identifie la même chose dans les deux. La fusion associe chaque ligne du premier tableau à la ligne correspondante du second. On choisit alors ce qui arrive aux lignes sans correspondance : les écarter, ou les garder avec des cases vides. Dans le second cas, on préserve toutes les lignes du tableau principal, ce qui évite de perdre des personnes sans s'en apercevoir.

### En pratique
```python
# un petit tableau de référence : le coût de la vie par région
vie = pd.DataFrame({"region": ["southwest", "southeast", "northwest"], "indice_vie": [95, 100, 105]})

# on garde tous les assurés, avec l'indice quand la région est connue
fusion = df.merge(vie, on="region", how="left")
print(fusion.shape, fusion["indice_vie"].isna().sum())
```
Comment lire ce résultat : toutes les 1 338 lignes sont conservées, avec une colonne de plus. Le tableau de référence ne connaît que trois régions : les assurés de la quatrième gardent une case vide, 324 au total. C'est exactement ce que le contrôle doit révéler.

### Le piège
Fusionner sans contrôler le nombre de lignes avant et après. Si la clé n'est pas unique dans l'un des tableaux, les lignes se multiplient en silence et les moyennes sont faussées.

### À retenir
- La clé est la colonne qui identifie la même chose dans les deux tableaux.
- On compare toujours le nombre de lignes avant et après.

## Enregistrer le résultat {#pd.export}
### L'essentiel
Une fois le travail fait, il faut le remettre : un fichier propre, que le client ou un collègue peut ouvrir. On enregistre le tableau dans un nouveau fichier [[CSV]], sans toucher à l'original. On choisit de ne pas écrire le numéro de ligne, qui n'apporte rien et encombre la lecture. Enfin, on relit le fichier produit pour vérifier qu'il contient bien ce que l'on croit : c'est le seul moyen de s'assurer qu'aucune colonne n'a été perdue ou abîmée en chemin.

### En pratique
```python
# on enregistre les seuls fumeurs, sans numéro de ligne
fumeurs = df[df["smoker"] == "yes"]
fumeurs.to_csv("fumeurs.csv", index=False)
```
```python
# relecture de contrôle
relu = pd.read_csv("fumeurs.csv")
print(relu.shape, list(relu.columns) == list(fumeurs.columns))
```
Comment lire ce résultat : le fichier relu a bien 274 lignes et 7 colonnes, et ses colonnes portent les mêmes noms que celles du tableau enregistré. Rien n'a été perdu en route.

### Le piège
Écraser le fichier d'origine en enregistrant sous le même nom. On garde toujours l'original intact, et le résultat dans un fichier séparé.

### À retenir
- On enregistre sans numéro de ligne et dans un nouveau fichier.
- On relit pour vérifier.

## Sources {#sources}
- Notebook de cours 002 (pandas) : adapté pour Mission Data.
