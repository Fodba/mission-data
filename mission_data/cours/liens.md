# Chercher des liens entre colonnes

## Ouverture {#intro}
### De quoi parle ce cours
Un modèle ne peut prévoir une colonne que si d'autres colonnes en portent la trace. Chercher des liens, c'est vérifier cette condition avant de construire quoi que ce soit : les assurés plus âgés coûtent-ils plus cher ? Le tabac change-t-il la facture ? Ce cours donne le chiffre qui résume un lien, puis le graphique qui le rend visible, et rappelle pourquoi les deux doivent aller ensemble.

### Ce que vous saurez faire
- Mesurer la [[corrélation]] entre deux colonnes numériques.
- Choisir et lire un graphique qui montre une relation.

### À lire avant
- [Décrire une colonne](#/cours/decrire)

## Mesurer une corrélation {#eda.correlations}
### L'essentiel
La [[corrélation]] est un nombre entre moins un et un qui résume si deux colonnes évoluent ensemble. Proche de un, elles montent ensemble. Proche de moins un, l'une monte quand l'autre baisse. Proche de zéro, il n'y a pas de lien en ligne droite. Ce nombre ne dit rien de la cause : deux colonnes peuvent évoluer ensemble parce qu'une troisième les influence toutes les deux. On calcule en général toutes les corrélations d'un coup, dans une matrice, où chaque case croise deux colonnes. Une corrélation mesure uniquement un lien régulier, en ligne droite, pas n'importe quelle relation.

### En pratique
```python
# corrélation de chaque colonne numérique avec les frais
import pandas as pd
df = pd.read_csv("assurance.csv")
numeriques = df[["age", "bmi", "children", "charges"]]
print(numeriques.corr()["charges"].round(2))
```
Comment lire ce résultat : l'âge a un lien modéré avec les frais, environ 0,30 : plus on est âgé, plus on coûte, mais de façon peu régulière. L'indice de masse corporelle est faible, environ 0,20, et le nombre d'enfants presque nul. Le tabac, absent ici car c'est un texte, est pourtant le facteur le plus fort : une corrélation basse ne signifie pas « sans importance ».

### Le piège
Conclure qu'une corrélation prouve une cause, ou qu'une corrélation proche de zéro prouve l'absence de lien. Un lien en forme de courbe, ou entre catégories, échappe à ce calcul.

### À retenir
- La corrélation mesure un lien en ligne droite, jamais une cause.
- Les colonnes de texte ne figurent pas dans le calcul.

## Dessiner une relation {#eda.graph_bivarie}
### L'essentiel
Un [[nuage de points]] place chaque ligne du tableau comme un point : une colonne en abscisse, une autre en ordonnée. La forme du nuage raconte la relation : une [[pente]], un éventail, des paquets séparés. En colorant les points selon une troisième colonne, par exemple le statut de fumeur, on découvre souvent ce que la [[corrélation]] cachait. Pour une colonne de catégories face à une colonne de nombres, on compare plutôt des [[boîte à moustaches|boîtes à moustaches]], qui montrent le centre et l'étalement de chaque groupe côte à côte. Le graphique et le chiffre se complètent.

### En pratique
```python
# nuage âge / frais, coloré selon le statut de fumeur
import matplotlib.pyplot as plt
couleurs = df["smoker"].map({"yes": "tab:red", "no": "tab:blue"})
plt.scatter(df["age"], df["charges"], c=couleurs, s=10, alpha=0.6)
plt.title("Frais selon l'âge, par statut de fumeur")
plt.xlabel("Âge (années)")
plt.ylabel("Frais (euros)")
```
Comment lire ce résultat : trois nuages se superposent, chacun montant avec l'âge. Le plus bas, en bleu, regroupe la plupart des non-fumeurs ; le plus haut, en rouge, les fumeurs, nettement plus coûteux à tout âge. La faible corrélation globale cachait donc des liens nets, que la couleur révèle.

### Le piège
Un nuage trop dense, où tous les points se recouvrent et où l'on ne voit plus rien. On réduit la taille des points et on les rend semi-transparents.

### À retenir
- Un nuage de points montre ce qu'un chiffre cache.
- Une troisième colonne, en couleur, révèle souvent des groupes.

## Sources {#sources}
- Notebook de cours 003 (analyse et visualisation), présentation 1 : adapté pour Mission Data.
