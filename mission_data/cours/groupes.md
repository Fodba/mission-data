# Trouver des groupes

## Ouverture {#intro}
### De quoi parle ce cours
Parfois, personne n'a dit au jeu de données ce qu'il faut prédire : on veut seulement savoir si les lignes forment des familles. Regrouper des clients qui se ressemblent permet d'adapter une offre, un message ou un tarif à chaque famille. Comme aucune réponse n'est fournie, on parle d'[[apprentissage non supervisé]] : le jugement du résultat repose sur sa cohérence et son utilité, pas sur un score de bonnes réponses.

### Ce que vous saurez faire
- Regrouper des lignes avec la méthode des centres mobiles.
- Choisir le nombre de groupes avec un indicateur de qualité.
- Construire une hiérarchie de groupes et la lire.
- Trouver des groupes de forme libre et repérer les cas isolés.
- Décrire chaque groupe pour en faire des segments utiles.

### À lire avant
- [Préparer les données pour un modèle](#/cours/preparer)
- [Décrire une colonne](#/cours/decrire)

## Regrouper par centres mobiles {#ns.kmeans}
### L'essentiel
La méthode des [[k-moyennes]] (K-means) cherche k groupes. Elle commence par placer k centres au hasard, rattache chaque ligne au centre le plus proche, puis déplace chaque centre au milieu de son groupe, et recommence jusqu'à ce que plus rien ne bouge. Comme elle mesure des distances, les colonnes doivent être à la même échelle, sinon la plus grande écrase les autres. Il faut aussi choisir k à l'avance, et le résultat dépend du tirage initial : on relance plusieurs fois et l'on garde la meilleure solution.

### En pratique
```python
# trois colonnes mises à la même échelle, puis trois groupes
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
df = pd.read_csv("assurance.csv")
Z = StandardScaler().fit_transform(df[["age", "bmi", "charges"]])
km = KMeans(n_clusters=3, n_init=10, random_state=0).fit(Z)
print(pd.Series(km.labels_).value_counts().sort_index().to_dict())
```
Comment lire ce résultat : chaque assuré reçoit un numéro de groupe, de 0 à 2, et l'on obtient la taille de chaque groupe. Les numéros n'ont aucun sens en eux-mêmes : seul compte ce que les assurés d'un même groupe ont en commun, ce que la dernière section de ce cours décrit.

### Le piège
Oublier la mise à l'échelle. Les frais, en milliers d'euros, imposeraient leur loi : le groupe se ferait quasi uniquement sur cette colonne.

### À retenir
- Les k-moyennes rattachent chaque ligne au centre le plus proche.
- Colonnes à la même échelle, plusieurs lancements, k choisi à l'avance.

## Choisir le nombre de groupes {#ns.silhouette}
### L'essentiel
Combien de groupes y a-t-il ? Le [[score de silhouette]] aide à répondre. Pour chaque ligne, il compare sa distance moyenne aux lignes de son groupe à sa distance moyenne aux lignes du groupe voisin le plus proche. Il vaut un si la ligne est bien à sa place, zéro si elle est à la frontière, moins un si elle est probablement mal rangée. La moyenne sur toutes les lignes juge le regroupement. On essaie plusieurs valeurs de k et l'on retient celle dont la silhouette est la meilleure, sans oublier de vérifier que les groupes ont un sens métier.

### En pratique
```python
# score de silhouette pour 2 à 6 groupes
from sklearn.metrics import silhouette_score
for k in range(2, 7):
    etiquettes = KMeans(n_clusters=k, n_init=10, random_state=0).fit_predict(Z)
    print(k, round(silhouette_score(Z, etiquettes), 3))
```
Comment lire ce résultat : plus la valeur est proche de un, mieux séparés sont les groupes. Ici, les valeurs sont modestes, autour de 0,3 : les assurés ne forment pas des îlots nets, plutôt un continuum que l'on découpe. Le meilleur k n'est donc qu'un choix commode, à confirmer par l'utilité des groupes pour le client.

### Le piège
Choisir mécaniquement le k de meilleur score. Un indicateur ne remplace pas le jugement : un découpage un peu moins bon, mais interprétable, vaut mieux.

### À retenir
- Silhouette proche de un : groupes nets. Proche de zéro : groupes qui se recouvrent.
- On croise le score et l'utilité pour le client.

## Construire une hiérarchie {#ns.cah}
### L'essentiel
La classification ascendante hiérarchique ne demande pas k à l'avance. Elle part de chaque ligne seule, puis fusionne à chaque étape les deux groupes les plus proches, jusqu'à ce qu'il n'en reste qu'un. Le résultat se lit sur un [[dendrogramme]] : un arbre renversé dont la hauteur des branches mesure la distance de fusion. En coupant l'arbre à une hauteur choisie, on obtient le nombre de groupes que l'on souhaite. Les longues branches verticales indiquent des groupes bien séparés. La méthode devient lente sur de très grands fichiers : on l'applique à un échantillon.

### En pratique
```python
# dendrogramme sur 200 assurés tirés au hasard, coupé aux 12 derniers regroupements
import matplotlib.pyplot as plt
from scipy.cluster.hierarchy import dendrogram, linkage
echantillon = Z[pd.Series(range(len(Z))).sample(200, random_state=0)]
dendrogram(linkage(echantillon, method="ward"), truncate_mode="lastp", p=12)
plt.title("Hiérarchie de 200 assurés")
plt.ylabel("Distance de fusion")
```
Comment lire ce résultat : les branches du bas regroupent des assurés très proches ; celles du haut rassemblent de grands groupes distants. Une coupure horizontale à mi-hauteur donne trois ou quatre groupes : plus on la place haut, moins il y en a. Chaque saut important signale une fusion qui mélange des assurés dissemblables.

### Le piège
Lire le dendrogramme comme s'il montrait des liens entre voisins de gauche à droite. Seule compte la hauteur à laquelle les branches se rejoignent, pas leur ordre sur la page.

### À retenir
- Le dendrogramme montre toutes les fusions, de la plus fine à la plus large.
- On choisit le nombre de groupes en coupant à une hauteur.

## Trouver des groupes de forme libre {#ns.dbscan}
### L'essentiel
Les [[k-moyennes]] cherchent des groupes ronds. [[DBSCAN]], lui, cherche des zones denses : un point appartient à un groupe s'il a assez de voisins dans un rayon donné. Les groupes peuvent avoir n'importe quelle forme, et leur nombre se découvre tout seul. Les points isolés, trop éloignés de tout, ne reçoivent aucun groupe : ils sont étiquetés comme du bruit. C'est un avantage pour repérer les cas inhabituels, mais le réglage du rayon et du nombre de voisins est délicat : un rayon trop petit voit du bruit partout, un rayon trop grand fond tout en un seul groupe.

### En pratique
```python
# zones denses : rayon 0,4, au moins 8 voisins ; l'étiquette -1 désigne le bruit
from sklearn.cluster import DBSCAN
densite = DBSCAN(eps=0.4, min_samples=8).fit(Z)
print(pd.Series(densite.labels_).value_counts().sort_index().to_dict())
```
Comment lire ce résultat : l'étiquette moins un compte les assurés trop isolés pour appartenir à une zone dense, souvent des profils atypiques. Les autres étiquettes sont des groupes trouvés par la méthode, sans que l'on ait donné leur nombre.

### Le piège
Laisser les réglages par défaut sans regarder le résultat. Un rayon mal choisi renvoie soit un seul groupe, soit presque uniquement du bruit.

### À retenir
- Un groupe est une zone dense ; les points isolés sont du bruit.
- Le rayon et le nombre de voisins se règlent en regardant le résultat.

## Décrire les groupes {#ns.segmentation}
### L'essentiel
Un groupe sans description ne sert à rien : « le groupe 2 » ne parle à personne. La [[segmentation]] consiste à décrire chaque groupe par ses [[caractéristique|caractéristiques]] moyennes et par sa taille, puis à lui donner un nom que le client comprendra. On compare les moyennes de chaque colonne dans chaque groupe, et l'on retient ce qui les distingue. On vérifie aussi que les groupes sont assez gros pour justifier une action. Un segment utile est stable, lisible, et suggère une décision : un tarif, un message, un service adapté.

### En pratique
```python
# profil moyen de chaque groupe des k-moyennes, avec sa taille
profil = df.assign(groupe=km.labels_).groupby("groupe")[["age", "bmi", "charges"]].mean().round(0)
profil["effectif"] = pd.Series(km.labels_).value_counts().sort_index()
print(profil)
```
Comment lire ce résultat : un groupe réunit les assurés les plus coûteux, avec des frais moyens très supérieurs aux autres ; les deux autres se distinguent surtout par l'âge. Chacun peut recevoir un nom, par exemple « profils à coût élevé » ou « assurés jeunes », et une action adaptée.

### Le piège
Inventer une histoire pour des groupes qui n'en ont pas. Si les profils moyens sont presque identiques, le découpage ne sert à rien, quelle que soit sa beauté.

### À retenir
- Décrire chaque groupe, lui donner un nom, vérifier sa taille.
- Un segment sert s'il suggère une action.

## Sources {#sources}
- Notebook de cours 010 (apprentissage non supervisé) : adapté pour Mission Data.
