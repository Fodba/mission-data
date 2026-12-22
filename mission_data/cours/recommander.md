# Recommander

## Ouverture {#intro}
### De quoi parle ce cours
Comment suggérer à chacun les films, les produits ou les articles qui lui plairont, parmi des milliers ? C'est le travail d'un système de recommandation. Il part d'une grille de notes, presque vide, où chaque utilisateur n'a noté qu'une poignée d'éléments, et cherche à deviner les notes manquantes. Ce cours construit toute la chaîne sur une petite grille fabriquée pour l'occasion : lecture des données, mesure de la qualité, puis quatre méthodes, de la plus simple à la plus fine.

### Ce que vous saurez faire
- Représenter des avis sous forme de grille utilisateurs et éléments.
- Mesurer la qualité d'une liste de recommandations.
- Mettre en place la référence la plus simple : recommander les plus populaires.
- Recommander d'après les utilisateurs qui se ressemblent.
- Recommander d'après les [[caractéristique|caractéristiques]] des éléments.
- Résumer la grille en quelques facteurs cachés.
- Choisir une méthode selon la situation.

### À lire avant
- [Juger un modèle honnêtement](#/cours/evaluer)
- [Simplifier et repérer l'inhabituel](#/cours/simplifier)

## Une grille de notes {#rc.matrice}
### L'essentiel
Le point de départ d'un système de recommandation est une grille : une ligne par utilisateur, une colonne par élément, et à l'intersection la note donnée, quand il y en a une. La grande majorité des cases sont vides, car personne ne note tout. Le taux de remplissage est donc une première mesure à connaître : plus il est faible, plus la tâche est difficile. Cette grille est la seule matière de la plupart des méthodes. Ici, nous fabriquons une grille de 60 utilisateurs et 40 films, répartis en deux goûts et deux genres, avec un hasard fixé.

### En pratique
```python
# 60 utilisateurs de deux goûts, 40 films de deux genres, une graine fixée
import numpy as np
import pandas as pd
hasard = np.random.default_rng(0)
gouts, genre = hasard.integers(0, 2, size=60), np.arange(40) % 2
notes = np.where(gouts[:, None] == genre[None, :], 4, 2) + hasard.integers(-1, 2, size=(60, 40))
notes = np.clip(notes, 1, 5).astype(float)
notes[hasard.random((60, 40)) < 0.3] = np.nan
matrice = pd.DataFrame(notes, index=[f"u{i}" for i in range(60)], columns=[f"film{j}" for j in range(40)])
print(matrice.shape, round(matrice.isna().mean().mean(), 2))
```
Comment lire ce résultat : la grille compte 60 lignes et 40 colonnes, et environ 30 % des cases sont vides : chaque utilisateur a noté une vingtaine de films sur quarante. C'est très rempli : dans un vrai service, plus de 95 % des cases sont vides. Un utilisateur aime les films de son genre préféré et note plus bas les autres : c'est ce motif que les méthodes vont chercher.

### Le piège
Remplir les cases vides par un zéro sur des notes de 1 à 5. Une absence de note n'est pas une mauvaise note : la plupart des méthodes la traitent à part.

### À retenir
- Une ligne par utilisateur, une colonne par élément, des cases en partie vides, presque toutes en vrai.
- Le taux de remplissage mesure la difficulté.

## Mesurer une liste de recommandations {#rc.metriques}
### L'essentiel
Une recommandation se juge sur ce qu'on montre, pas sur la note prédite. On cache une partie des notes connues pour faire office de test, on construit pour chaque utilisateur une liste de k éléments, et l'on compte combien de ceux qu'il a aimés s'y trouvent. La [[précision]] à k est la part de la liste qui plaît. Le [[rappel]] à k est la part de ce qu'il aime que la liste retrouve. Une mesure complémentaire, le [[gain cumulé normalisé]], récompense davantage les bons éléments placés en tête de liste. Ces mesures ne s'appliquent qu'aux éléments pas encore notés par l'utilisateur.

### En pratique
```python
# la moitié des notes connues sont cachées pour servir de test
connu = matrice.notna().to_numpy()
cache = connu & (hasard.random(connu.shape) < 0.5)
app = matrice.mask(pd.DataFrame(cache, index=matrice.index, columns=matrice.columns))

def precision_k(scores, k=5):
    part = []
    for u in range(len(matrice)):
        ordre = np.argsort(np.where(app.iloc[u].notna(), -np.inf, scores[u]))[::-1][:k]
        part.append((cache[u] & (matrice.iloc[u].to_numpy() >= 4))[ordre].sum() / k)
    return round(float(np.mean(part)), 3)
print(precision_k(hasard.random(matrice.shape)))
```
Comment lire ce résultat : une liste tirée au hasard ne contient que quelques films aimés et cachés : la précision vaut environ 0,16 : moins d'un film proposé sur cinq est un film aimé et caché. C'est le niveau de départ, que toute vraie méthode doit dépasser nettement.

### Le piège
Évaluer sur des notes que le modèle a utilisées pour apprendre. Il faut toujours cacher des notes avant d'apprendre, puis recommander des éléments non notés.

### À retenir
- Précision à k : part de la liste qui plaît. Rappel à k : part de ce qui plaît retrouvé.
- On cache des notes avant d'apprendre.

## Recommander les plus populaires {#rc.popularite}
### L'essentiel
La méthode la plus simple recommande à tout le monde les éléments les mieux notés, ou les plus souvent notés. Elle ne personnalise rien, mais elle est étonnamment difficile à battre, surtout pour un nouvel utilisateur dont on ne sait rien. Elle joue le rôle de référence : toute méthode plus sophistiquée doit faire mieux, sinon elle n'apporte rien. Il faut seulement veiller à ne pas recommander un élément noté une seule fois avec la note maximale : on exige un nombre minimal d'avis, ou l'on tire la moyenne vers la moyenne générale.

### En pratique
```python
# score de chaque film : sa note moyenne sur la partie visible de la grille
popularite = app.mean().fillna(0).to_numpy()
scores_pop = np.tile(popularite, (len(matrice), 1))
print(precision_k(scores_pop))
```
Comment lire ce résultat : la même liste est proposée à tous. Sa [[précision]], environ 0,17, est à peine meilleure que celle du hasard, car les goûts des deux groupes d'utilisateurs s'opposent : les films populaires pour l'un sont moins appréciés par l'autre. C'est la référence à battre.

### Le piège
Se fier à la moyenne d'un élément peu noté. Un film noté une fois avec 5 arrive en tête, sans avoir été confirmé par personne.

### À retenir
- Recommander les mieux notés est la référence incontournable.
- On exige un nombre minimal d'avis.

## Recommander d'après les voisins {#rc.collaboratif}
### L'essentiel
Le [[filtrage collaboratif]] raisonne ainsi : les gens qui ont aimé les mêmes films que vous aiment sans doute les mêmes autres films. On mesure la ressemblance entre deux utilisateurs par la [[similarité cosinus]] de leurs lignes de notes : proche de un, ils notent de la même façon. Pour un élément non noté, on calcule la moyenne des notes des autres utilisateurs, pondérée par leur ressemblance avec celui qu'on conseille. La méthode ne nécessite aucune description des éléments, mais elle a besoin d'assez d'avis communs, et devient lourde sur de grandes grilles.

### En pratique
```python
# notes recentrées sur 3 (neutre), cases vides à zéro = « sans avis »
# ressemblance entre utilisateurs, puis moyenne pondérée des notes des autres
from sklearn.metrics.pairwise import cosine_similarity
remplie = (app - 3).fillna(0).to_numpy()
sim = cosine_similarity(remplie)
np.fill_diagonal(sim, 0)
scores_collab = sim @ remplie / (np.abs(sim).sum(axis=1, keepdims=True) + 1e-9)
print(precision_k(scores_collab))
```
Comment lire ce résultat : la [[précision]] atteint 0,36, plus du double de la méthode populaire : la liste est maintenant personnalisée. Les utilisateurs de même goût se ressemblent, et leurs notes servent à deviner celles qui manquent. Les notes sont recentrées sur 3, la note neutre : un zéro à la place d'une note absente veut alors dire « sans avis ».

### Le piège
Appliquer la méthode à un nouvel utilisateur qui n'a encore noté aucun film. Sa ressemblance avec les autres est nulle : on se rabat sur la popularité.

### À retenir
- On recommande ce qu'ont aimé les utilisateurs qui vous ressemblent.
- Un nouvel utilisateur sans avis n'a pas de voisins.

## Recommander d'après le contenu {#rc.contenu}
### L'essentiel
Le filtrage par contenu part des [[caractéristique|caractéristiques]] des éléments : genre d'un film, auteur d'un livre, catégorie d'un produit. On construit le profil d'un utilisateur à partir de ce qu'il a aimé, par exemple les genres qu'il apprécie, puis on recommande les éléments dont les caractéristiques collent à ce profil. Cette méthode fonctionne dès qu'un élément existe, même noté par personne, ce qui règle le problème des nouveautés. Elle tend en revanche à enfermer l'utilisateur dans ses goûts connus, sans lui proposer de découverte.

### En pratique
```python
# profil = les genres des films aimés (note de 4 ou plus), score = adéquation au genre
caracteristiques = np.eye(2)[genre]
aimes = (app.fillna(0).to_numpy() >= 4).astype(float)
profil = aimes @ caracteristiques
scores_contenu = profil @ caracteristiques.T
print(precision_k(scores_contenu))
```
Comment lire ce résultat : la [[précision]], 0,32, est proche de celle du [[filtrage collaboratif]] : le genre explique presque entièrement les goûts de notre grille fabriquée. Sur des données réelles, les caractéristiques sont moins nettes, et la méthode est en général combinée à la précédente.

### Le piège
Ne recommander que des éléments semblables à ceux déjà aimés. L'utilisateur finit par ne plus rien découvrir, et se lasse.

### À retenir
- Profil de l'utilisateur et caractéristiques des éléments : on les rapproche.
- Utile pour les éléments nouveaux, limité pour la découverte.

## Résumer la grille en facteurs cachés {#rc.factorisation}
### L'essentiel
La [[factorisation matricielle]] suppose que quelques facteurs cachés expliquent les notes : par exemple un goût pour le genre A et un goût pour le genre B. Elle décompose la grille en deux petites tables : l'une décrit chaque utilisateur par ses affinités avec les facteurs, l'autre décrit chaque élément par sa part dans chaque facteur. Une note se reconstitue en combinant les deux. Les facteurs ne sont pas nommés à l'avance : la méthode les découvre. Elle gère très bien des grilles vides et reste la base de nombreux systèmes industriels.

### En pratique
```python
# deux facteurs cachés trouvés par décomposition en valeurs singulières
from sklearn.decomposition import TruncatedSVD
svd = TruncatedSVD(n_components=2, random_state=0)
affinites = svd.fit_transform(remplie)
scores_svd = affinites @ svd.components_
print(precision_k(scores_svd))
```
Comment lire ce résultat : avec seulement deux facteurs, la [[précision]], 0,36, rejoint celle du [[filtrage collaboratif]]. La méthode a retrouvé d'elle-même l'opposition entre les deux genres, sans qu'on lui en donne la description. Le nombre de facteurs est un réglage à choisir par validation.

### Le piège
Prendre trop de facteurs. La grille est alors reconstruite à l'identique, bruit compris, et la qualité des recommandations baisse sur de nouveaux éléments.

### À retenir
- Peu de facteurs cachés suffisent à reconstituer les goûts.
- Leur nombre est un réglage, à choisir sur des notes cachées.

## Choisir une méthode {#rc.choix}
### L'essentiel
Aucune méthode ne gagne dans tous les cas. Sans avis encore, on recommande les plus populaires. Avec beaucoup d'avis, le [[filtrage collaboratif]] et la factorisation brillent. Quand les éléments sont bien décrits et souvent nouveaux, le contenu est précieux. En pratique, on combine souvent plusieurs méthodes. Le choix dépend aussi du volume de données, du temps de calcul admis, et du besoin d'expliquer pourquoi un élément est proposé. Quelle que soit la méthode, on compare toujours avec la référence des plus populaires, sur des notes cachées.

### En pratique
```python
# comparaison des méthodes, sur les mêmes notes cachées
resultats = {"hasard": precision_k(hasard.random(matrice.shape)), "populaires": precision_k(scores_pop),
             "voisins": precision_k(scores_collab), "contenu": precision_k(scores_contenu),
             "facteurs": precision_k(scores_svd)}
print(resultats)
```
Comment lire ce résultat : les trois méthodes personnalisées, entre 0,32 et 0,36, font plus du double de la référence populaire, 0,17, qui dépasse à peine le hasard (0,13 sur ce tirage). Les écarts entre elles sont faibles, sur une grille aussi petite et régulière. Sur des données réelles, c'est le coût de calcul, la facilité d'explication et le démarrage à froid qui feraient la différence.

### Le piège
Choisir la méthode la plus sophistiquée par principe. Si la référence populaire fait presque aussi bien, le surcoût n'est pas justifié.

### À retenir
- Pas de méthode unique : le choix dépend des données et du contexte.
- On mesure toujours contre la référence populaire.

## Sources {#sources}
- Notebook de cours 013 (systèmes de recommandation) : adapté pour Mission Data.
