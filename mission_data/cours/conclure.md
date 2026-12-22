# Conclure pour le client

## Ouverture {#intro}
### De quoi parle ce cours
Le travail d'analyse se termine par une réponse que le client peut utiliser. Cela suppose trois choses : savoir si un écart observé est réel ou dû au hasard, transformer un résultat en une recommandation précise, et dire honnêtement ce que l'étude ne permet pas d'affirmer. C'est ce qui sépare un rapport crédible d'un bel exercice technique. Les exemples reprennent le dossier d'assurance.

### Ce que vous saurez faire
- Dire si un écart entre deux groupes est [[significatif]].
- Formuler une recommandation chiffrée et actionnable.
- Énoncer les limites de l'étude sans la discréditer.

### À lire avant
- [Raconter ce que disent les données](#/cours/raconter)
- [Juger un modèle honnêtement](#/cours/evaluer)

## Un écart est-il réel ? {#metier.significatif}
### L'essentiel
Les frais moyens des fumeurs sont plus élevés que ceux des non-fumeurs dans le fichier. Mais l'échantillon est limité : un autre échantillon donnerait peut-être un autre écart. Un test statistique répond à la question : si les deux groupes étaient en réalité identiques, quelle serait la chance d'observer un écart au moins aussi grand par pur hasard ? Cette chance s'appelle la [[valeur p]]. Quand elle est très petite, en dessous de cinq pour cent par convention, on déclare l'écart [[significatif]]. Significatif ne veut pas dire important : un écart minuscule peut être significatif sur de très grands fichiers.

### En pratique
```python
# test de comparaison de deux moyennes : fumeurs contre non-fumeurs
import pandas as pd
from scipy import stats
df = pd.read_csv("assurance.csv")
fumeurs = df.loc[df["smoker"] == "yes", "charges"]
autres = df.loc[df["smoker"] == "no", "charges"]
test = stats.ttest_ind(fumeurs, autres, equal_var=False)
print(round(fumeurs.mean() - autres.mean()), test.pvalue)
```
Comment lire ce résultat : l'écart observé est d'environ 23 600 euros par an. La valeur p est pratiquement nulle, très en dessous de 0,05 : un tel écart ne peut pas raisonnablement venir du hasard. L'écart est donc à la fois significatif et important.

### Le piège
Confondre « significatif » et « important ». Une valeur p minuscule peut accompagner un écart sans intérêt pratique ; et l'inverse : un écart important sur trop peu de lignes peut ne pas être significatif.

### À retenir
- Une valeur p faible dit que le hasard explique mal l'écart.
- On donne toujours la taille de l'écart à côté de la valeur p.

## Formuler une recommandation {#metier.recommandation}
### L'essentiel
Une recommandation répond à la question du client : que faire maintenant ? Elle part d'un constat chiffré, propose une action précise, et en estime l'effet. Elle ne dit pas « il faudrait mieux suivre les fumeurs » mais « ajouter un facteur tabac à la tarification, qui représenterait près de 23 000 euros d'écart par assuré et par an ». Elle nomme aussi le risque de se tromper. Une bonne recommandation tient en quelques lignes que le client peut recopier dans un compte rendu de réunion, sans connaissance technique.

### En pratique
```python
# la recommandation s'écrit à partir de chiffres calculés, pas de mémoire
ecart = fumeurs.mean() - autres.mean()
part = (df["smoker"] == "yes").mean() * 100
# Python sépare les milliers par une virgule (23,616) ; en français, c'est une espace (23 616)
ecart_texte = f"{ecart:,.0f}".replace(",", " ")
print(f"Constat : un fumeur coûte {ecart_texte} euros de plus par an qu'un non-fumeur.")
print(f"Action : introduire le tabac dans la grille de tarifs ({part:.0f} % des assurés concernés).")
```
Comment lire ce résultat : chaque phrase s'appuie sur un chiffre issu des données et peut être recalculée. L'action est concrète, et le nombre d'assurés concernés donne une idée de son ampleur. Il reste au client à décider, en connaissant les limites, que le chapitre suivant rappelle.

### Le piège
Une recommandation vague ou jamais chiffrée. Le client ne peut ni la défendre devant son comité, ni mesurer plus tard si elle a été utile.

### À retenir
- Constat chiffré, action précise, effet estimé, risque nommé.
- Chaque chiffre se recalcule par une ligne de code.

## Dire les limites de l'étude {#metier.limites}
### L'essentiel
Toute étude a des limites, et les cacher fragilise la confiance. Les données peuvent ne pas représenter la population que le client vise : un fichier venant d'un seul pays, d'une seule période. Certaines catégories peuvent être trop petites pour qu'on en tire des conclusions. Une association n'est pas une cause. Le modèle a été éprouvé sur des assurés ressemblant à ceux du fichier, non sur des profils nouveaux. Énoncer ces limites ne diminue pas le travail : cela précise le domaine dans lequel il est fiable, et protège le client contre un usage abusif.

### En pratique
```python
# la limite la plus simple à vérifier : la taille des petits groupes
groupes = df.groupby(["region", "smoker"]).size()
print(groupes.sort_values().head(3))
print(df["age"].min(), df["age"].max())
```
Comment lire ce résultat : les plus petits groupes, des fumeurs de certaines régions, comptent moins de 70 personnes : les moyennes qui les concernent sont fragiles. L'âge du fichier va de 18 à 64 ans : l'étude ne dit rien des assurés plus jeunes ou plus âgés, et le client doit le savoir avant d'étendre la conclusion.

### Le piège
Étendre la conclusion à des cas que le fichier ne couvre pas. Un modèle sait interpoler entre ce qu'il a vu, il ne devine pas ce qui n'y figure pas.

### À retenir
- Limites à dire : représentativité, effectifs, association et cause, domaine de validité.
- Ce que l'on ne sait pas est une information pour le client.

## Sources {#sources}
- `guide_semaine3_comparatif.md`, `RAPPORT_semaine3.md`, brief métier (PDF) : adapté pour Mission Data.
