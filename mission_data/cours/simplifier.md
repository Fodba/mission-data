# Simplifier et repérer l'inhabituel

## Ouverture {#intro}
### De quoi parle ce cours
Un fichier de vingt colonnes ne se dessine pas : on ne sait pas tracer un nuage en vingt dimensions. Pourtant, l'essentiel de l'information tient souvent dans deux ou trois directions bien choisies. Ce cours présente deux façons de résumer beaucoup de colonnes en deux, pour les voir, et une méthode pour trouver les lignes qui ne ressemblent à aucune autre. Les exemples utilisent les assurés du dossier d'assurance.

### Ce que vous saurez faire
- Résumer plusieurs colonnes en quelques axes avec l'[[analyse en composantes principales]].
- Dessiner une carte de voisinage avec la méthode [[t-SNE]].
- Repérer les lignes inhabituelles avec une [[forêt d'isolement]].

### À lire avant
- [Préparer les données pour un modèle](#/cours/preparer)
- [Trouver des groupes](#/cours/groupes)

## Résumer en quelques axes {#ns.acp}
### L'essentiel
L'[[analyse en composantes principales]] cherche la direction dans laquelle les données s'étalent le plus, puis, perpendiculairement, la suivante, et ainsi de suite. Ces directions sont les [[composante|composantes]]. Chacune est un mélange pondéré des colonnes d'origine, et elles sont classées par la part de variation qu'elles portent. En gardant les deux premières, on dessine un nuage plat qui conserve le plus possible de l'information. Les colonnes doivent être à la même échelle, sinon la plus grande décide seule. La méthode ne perd que la variation portée par les axes écartés.

### En pratique
```python
# toutes les colonnes en nombres, à la même échelle, puis deux axes
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
df = pd.read_csv("assurance.csv")
X = pd.get_dummies(df, drop_first=True, dtype=int)
Z = StandardScaler().fit_transform(X)
acp = PCA(n_components=2).fit(Z)
print(acp.explained_variance_ratio_.round(2))
```
Comment lire ce résultat : le premier axe porte environ 22 % de la variation, le deuxième environ 16 % : à eux deux, près de 40 % de l'information de neuf colonnes. Les deux axes ne suffisent pas à tout résumer, mais ils donnent une vue d'ensemble que l'on peut dessiner.

### Le piège
Interpréter un axe comme si c'était une colonne d'origine. Une composante mélange plusieurs colonnes : on regarde ses pondérations pour savoir ce qu'elle représente.

### À retenir
- Les composantes sont classées par la part de variation qu'elles portent.
- Les colonnes doivent être à la même échelle avant la projection.

## Dessiner une carte de voisinage {#ns.tsne}
### L'essentiel
La méthode [[t-SNE]] construit une carte à deux dimensions où des lignes voisines dans le tableau d'origine restent proches. Elle est faite pour voir : elle révèle souvent des paquets qu'une projection ordinaire écrase. Mais elle se lit avec précaution. Les distances entre paquets éloignés ne veulent rien dire, la forme et la taille des paquets non plus, et deux lancements avec des réglages différents donnent des cartes différentes. Elle ne produit pas de modèle réutilisable sur de nouvelles données : c'est un outil d'exploration, pas de prédiction.

### En pratique
```python
# carte de 600 assurés, colorés selon qu'ils sont fumeurs
import matplotlib.pyplot as plt
from sklearn.manifold import TSNE
echantillon = X.sample(600, random_state=0)
entrees = echantillon.drop(columns="smoker_yes")  # la colonne « fumeur » ne sert qu'à colorier
carte = TSNE(n_components=2, perplexity=30, random_state=0).fit_transform(StandardScaler().fit_transform(entrees))
couleurs = echantillon["smoker_yes"].map({1: "tab:red", 0: "tab:blue"})
plt.scatter(carte[:, 0], carte[:, 1], c=couleurs, s=10)
plt.title("Carte de voisinage de 600 assurés (rouge : fumeurs)")
```
Comment lire ce résultat : la carte n'a pas reçu la colonne « fumeur », qui ne sert qu'à colorier les points. Chaque paquet réunit des assurés d'une même région, et le plus souvent d'un même sexe : ces colonnes à deux valeurs, une fois mises à la même échelle, pèsent lourd dans les distances. Les fumeurs, en rouge, ne forment pas un paquet à eux : ils s'écartent en petites traînées au bord du paquet de leur région, éloignés par leurs frais médicaux, bien plus élevés. Une carte de voisinage montre ce que les colonnes fournies séparent le plus, pas forcément ce qui intéresse : ici la région et le sexe plutôt que le tabac. Les positions précises des paquets n'ont pas de signification : seule leur existence en a.

### Le piège
Déduire des distances entre paquets. Deux paquets éloignés sur la carte ne sont pas forcément plus différents que deux paquets voisins.

### À retenir
- t-SNE sert à voir des paquets, pas à mesurer des distances.
- Il ne se réutilise pas sur de nouvelles données.

## Repérer l'inhabituel {#ns.anomalies}
### L'essentiel
Une [[anomalie]] est une ligne qui ne ressemble pas aux autres : une fraude, une panne, une erreur de saisie. Comme on n'a pas d'exemples étiquetés, on cherche ce qui est facile à isoler. La [[forêt d'isolement]] construit des arbres qui coupent les données au hasard : une ligne ordinaire, entourée de voisines, demande de nombreuses coupures pour être isolée ; une ligne inhabituelle en demande peu. On choisit la part de lignes que l'on veut signaler, puis l'on examine ce qui est signalé : l'algorithme propose, l'humain décide.

### En pratique
```python
# on signale les 5 % de lignes les plus faciles à isoler
from sklearn.ensemble import IsolationForest
foret = IsolationForest(contamination=0.05, random_state=0).fit(Z)
signale = foret.predict(Z) == -1
print(signale.sum(), round(df.loc[signale, "charges"].mean()), round(df.loc[~signale, "charges"].mean()))
```
Comment lire ce résultat : 67 assurés sont signalés, soit 5 % du fichier. Leurs frais moyens sont nettement supérieurs à ceux des autres : l'algorithme a trouvé des profils atypiques et coûteux. À l'humain de dire s'il s'agit d'erreurs, de cas rares légitimes ou de fraudes.

### Le piège
Supprimer les anomalies sans les examiner. Elles peuvent être exactement ce que le client cherche.

### À retenir
- Une anomalie est une ligne facile à isoler.
- La méthode propose des candidats ; l'examen revient à l'humain.

## Sources {#sources}
- Notebook de cours 010 (apprentissage non supervisé : ACP, t-SNE, anomalies) : adapté pour Mission Data.
