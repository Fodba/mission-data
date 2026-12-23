# Raconter ce que disent les données

## Ouverture {#intro}
### De quoi parle ce cours
Une analyse juste mais incomprise ne sert à rien. Le client n'est pas statisticien : il veut savoir ce qu'il doit retenir et ce qu'il doit faire. Ce cours apprend à construire un graphique qui raconte une seule idée, à écrire des constats appuyés sur des chiffres vérifiés, et à traduire un résultat technique dans la langue du client.

### Ce que vous saurez faire
- Construire un graphique qui porte un message clair.
- Formuler un constat chiffré et vérifiable.
- Expliquer un résultat à quelqu'un qui n'est pas spécialiste.

### À lire avant
- [Décrire une colonne](#/cours/decrire)
- [Chercher des liens entre colonnes](#/cours/liens)

## Faire parler un graphique {#eda.storytelling}
### L'essentiel
Un graphique qui montre tout ne dit rien. Pour raconter, on choisit une idée, et on dessine ce qui la soutient. Le titre énonce la conclusion, pas le sujet : « Les fumeurs coûtent quatre fois plus » parle davantage que « Frais par statut ». On supprime ce qui distrait, on met en valeur ce qui compte par une couleur, on nomme les axes et on donne les unités. Un seul message par graphique. Si l'on en a deux à faire passer, on dessine deux graphiques. Le lecteur doit comprendre l'idée en cinq secondes, sans notice.

### En pratique
```python
# moyenne des frais par statut de fumeur, avec le message en titre
import pandas as pd
import matplotlib.pyplot as plt
df = pd.read_csv("assurance.csv")
moyennes = df.groupby("smoker")["charges"].mean()
plt.bar(["Non-fumeurs", "Fumeurs"], moyennes, color=["tab:blue", "tab:red"])
plt.title("Un fumeur coûte en moyenne près de quatre fois plus")
plt.ylabel("Frais moyens par an (euros)")
```
Comment lire ce résultat : deux barres suffisent. La plus haute, en rouge, représente les fumeurs, autour de 32 000 ; la plus basse, en bleu, les non-fumeurs, autour de 8 400. Le titre donne la conclusion, et la couleur distingue les deux groupes sans légende compliquée.

### Le piège
Un titre qui décrit le graphique au lieu de dire ce qu'il montre. Le lecteur doit alors deviner la conclusion lui-même, et il en tire parfois une autre.

### À retenir
- Un graphique, un message ; le titre l'énonce.
- Couleurs, axes et unités servent l'idée, pas la décoration.

## Écrire des constats vérifiables {#eda.constats}
### L'essentiel
Un constat est une phrase courte qui affirme un fait appuyé sur un chiffre : « 20 % des assurés sont fumeurs et représentent la moitié des frais totaux. » Il est précis, vérifiable, et il vient des données, pas d'une impression. Pour qu'il le soit vraiment, on le calcule par le code, et l'on garde la ligne de code à côté de la phrase : toute personne qui le relit peut recompter. On évite les mots vagues comme « beaucoup » ou « souvent » quand un pourcentage existe, et on précise toujours sur quoi il porte.

### En pratique
```python
# la part des fumeurs dans l'effectif et dans le total des frais
fumeurs = df["smoker"] == "yes"
part_effectif = fumeurs.mean() * 100
part_frais = df.loc[fumeurs, "charges"].sum() / df["charges"].sum() * 100
print(f"{part_effectif:.0f} % des assurés sont fumeurs, {part_frais:.0f} % des frais")
```
Comment lire ce résultat : les fumeurs ne forment qu'un assuré sur cinq, 20 % environ, mais ils pèsent pour 49 % des frais totaux, presque la moitié. Le constat peut s'écrire tel quel dans une présentation, à condition de citer l'effectif et la ligne de code qui le justifient.

### Le piège
Arrondir pour embellir ou omettre la base du calcul. Un pourcentage sans effectif, sur trois personnes ou sur trois mille, n'a pas la même valeur.

### À retenir
- Un constat : un fait, un chiffre, sa base de calcul.
- On calcule la phrase par le code, on ne l'écrit pas de mémoire.

## Expliquer sans jargon {#metier.vulgarisation}
### L'essentiel
Vulgariser, c'est traduire sans trahir. Les mots du métier de l'analyste, comme [[corrélation]], [[médiane]] ou [[écart-type]], ne font pas partie du vocabulaire du client. On les remplace par des images tirées de son quotidien et de ses chiffres : plutôt que « la médiane est de 9 382 », on dit « la moitié des assurés coûte moins de 9 400 euros par an ». On donne toujours un ordre de grandeur, on dit ce que cela change pour sa décision, et on réserve les termes techniques à une annexe, pour ceux qui voudraient vérifier.

### En pratique
```python
# trois chiffres techniques, traduits en phrases pour le client
mediane = df["charges"].median()
moyenne = df["charges"].mean()
# Python sépare les milliers par une virgule (9,382) ; en français, c'est une espace (9 382)
mediane_texte = f"{mediane:,.0f}".replace(",", " ")
moyenne_texte = f"{moyenne:,.0f}".replace(",", " ")
print(f"La moitié des assurés coûte moins de {mediane_texte} euros par an.")
print(f"Mais quelques contrats très chers font monter la moyenne à {moyenne_texte} euros.")
```
Comment lire ce résultat : les deux phrases disent la même chose que le résumé chiffré, sans un mot technique. Le client comprend aussi pourquoi les deux nombres diffèrent, ce qui lui évite de croire que l'un des deux est faux.

### Le piège
Remplacer une explication par un terme plus simple mais faux. Dire « la corrélation est de 0,3, donc 30 % des frais s'expliquent par l'âge » est une erreur : on ne traduit pas, on déforme.

### À retenir
- On parle en euros, en personnes et en pourcentages du client.
- Le vocabulaire technique va en annexe.

## Sources {#sources}
- Notebook de cours 003 (analyse et visualisation), présentation 1 : adapté pour Mission Data.
