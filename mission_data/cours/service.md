# Mettre un modèle en service et le surveiller

## Ouverture {#intro}
### De quoi parle ce cours
Un modèle qui reste dans un carnet ne rend service à personne. Pour que le client s'en serve, il faut le sauvegarder, le faire répondre à des demandes, puis vérifier dans la durée qu'il reste fiable : les données du monde réel changent, et un modèle sans surveillance se dégrade en silence. Ce cours suit le cycle complet sur les passagers du Titanic, avec des outils simples que l'on peut écrire soi-même.

### Ce que vous saurez faire
- Sauvegarder un modèle et le recharger à l'identique.
- Écrire la fonction que le service appellera.
- Exposer cette fonction par un service.
- Garder la trace de ses essais.
- Contrôler la qualité d'un nouveau lot de données.
- Mesurer la [[dérive]] d'une colonne avec un test et avec un indice.
- Suivre la dérive des prédictions.
- Automatiser les contrôles avec des [[seuil|seuils]].
- Réentraîner un modèle et décider de le promouvoir.
- Relier les étapes dans une boucle de suivi.

### À lire avant
- [Assembler et régler un modèle](#/cours/regler)
- [Faire travailler plusieurs modèles ensemble](#/cours/ensembles)

## Sauvegarder un modèle {#pipe.sauvegarde}
### L'essentiel
Un modèle entraîné est un objet en mémoire : si l'on ferme le carnet, il disparaît. Pour le réutiliser demain, ou le confier à un service, on l'enregistre dans un fichier. L'outil le plus courant en Python est [[joblib]]. On sauvegarde le [[pipeline]] entier, préparation comprise, afin qu'il refasse exactement les mêmes transformations. On vérifie ensuite que le modèle rechargé donne les mêmes réponses que l'original. Un fichier de modèle est du code déguisé en données : on ne charge jamais celui d'une source inconnue.

### En pratique
```python
# un modèle simple du Titanic, sauvegardé avec sa préparation
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
t = pd.read_csv("titanic.csv")
X, y = t[["Pclass", "Age", "Fare"]], t["Survived"]
modele = make_pipeline(SimpleImputer(strategy="median"), RandomForestClassifier(n_estimators=50, max_depth=5, random_state=0)).fit(X, y)
joblib.dump(modele, "modele.joblib")
```
```python
# on recharge et l'on compare les réponses
recharge = joblib.load("modele.joblib")
print((recharge.predict(X) == modele.predict(X)).all())
```
Comment lire ce résultat : « True » signifie que le modèle rechargé répond exactement comme l'original, sur les 891 passagers. On sait maintenant qu'il est possible de le retrouver tel quel, plus tard, sur une autre machine équipée des mêmes versions de bibliothèques.

### Le piège
Charger un fichier de modèle trouvé ailleurs. Son chargement peut exécuter n'importe quel code : on ne charge que ses propres fichiers, et l'on note les versions des bibliothèques utilisées.

### À retenir
- On sauvegarde le pipeline complet, pas seulement le modèle.
- On ne charge que ses propres fichiers.

## Faire répondre le modèle à des demandes {#pipe.api}
### L'essentiel
Pour qu'une application utilise le modèle, on l'enveloppe dans un service : un programme qui attend des demandes, les transmet au modèle et renvoie la réponse, le plus souvent sous forme de texte structuré. Le cœur est une simple fonction : elle reçoit les valeurs d'un passager, les range dans un tableau d'une ligne, interroge le modèle et renvoie la probabilité. Le service ne fait qu'ajouter une adresse à cette fonction. Écrire d'abord la fonction, la tester seule, et l'exposer ensuite est la bonne méthode. Le jeu ne lance pas de service : la seconde cellule est donnée à titre d'illustration.

### En pratique
```python
# la fonction que le service appellera : un passager en entrée, une probabilité en sortie
def predire(passager):
    ligne = pd.DataFrame([passager])[["Pclass", "Age", "Fare"]]
    return {"survie": round(float(modele.predict_proba(ligne)[0, 1]), 2)}

print(predire({"Pclass": 1, "Age": 30, "Fare": 80}))
print(predire({"Pclass": 3, "Age": 30, "Fare": 8}))
```
```python illustratif
# le service qui exposerait cette fonction (à lancer en dehors du jeu)
from fastapi import FastAPI
app = FastAPI()

@app.post("/predire")
def route_predire(passager: dict):
    return predire(passager)
```
Comment lire ce résultat : un passager de première classe, avec un billet cher, reçoit une probabilité de survie bien plus élevée qu'un passager de troisième classe. La fonction est testée avant d'être branchée : si elle se trompe, le service se trompera aussi.

### Le piège
Exposer un service sans contrôler ce qu'il reçoit. Une demande avec une colonne manquante ou un texte à la place d'un nombre doit être refusée avec un message clair, pas faire planter le service.

### À retenir
- Écrire et tester la fonction avant le service.
- Valider les entrées avant de les donner au modèle.

## Garder la trace de ses essais {#pipe.suivi}
### L'essentiel
Après quelques semaines, personne ne se souvient quel réglage a donné quel score. Le suivi des expériences consiste à écrire, pour chaque essai, ses réglages, son résultat et la date, dans un registre que l'on peut relire. Des outils spécialisés existent ; le principe tient pourtant en un fichier structuré, qui garde, pour chaque essai, les réglages et le score obtenu. On y retrouve la meilleure configuration, on explique un choix à un collègue, on rejoue un essai. Sans trace, un bon résultat qu'on ne sait plus reproduire est un résultat perdu.

### En pratique
```python
# trois essais de forêts, avec réglage et score, rangés dans un fichier
import json
from pathlib import Path
from sklearn.model_selection import cross_val_score
essais = []
for n in (10, 50, 100):
    m = make_pipeline(SimpleImputer(strategy="median"), RandomForestClassifier(n_estimators=n, max_depth=5, random_state=0))
    essais.append({"arbres": n, "score": round(cross_val_score(m, X, y, cv=3).mean(), 3)})
Path("essais.json").write_text(json.dumps(essais), encoding="utf-8")
print(essais)
```
Comment lire ce résultat : chaque ligne associe un nombre d'arbres à son score en [[validation croisée]]. Les trois valeurs sont proches : au-delà de dix arbres, le gain est faible. Le fichier enregistré permet de retrouver ce constat dans plusieurs mois, sans refaire les calculs.

### Le piège
Noter les réglages sans la [[graine]], ni les données utilisées. Le même réglage peut alors donner un autre score, et l'essai n'est plus reproductible.

### À retenir
- Chaque essai : ses réglages, son score, ce qui permet de le rejouer.
- Un fichier simple vaut mieux qu'aucune trace.

## Contrôler la qualité d'un nouveau lot {#prod.qualite}
### L'essentiel
En service, le modèle reçoit des lots de nouvelles données. Avant même de lui poser une question, on contrôle leur qualité : la part de cases vides est-elle comparable à celle des données d'entraînement ? Les valeurs restent-elles dans des plages plausibles ? Aucune valeur impossible, comme un prix négatif ou un âge de 300 ans ? Une panne d'un capteur ou un changement de format en amont se traduit souvent ainsi, bien avant que le score ne baisse. Ces contrôles sont simples, rapides, et ils épargnent des heures de recherche.

### En pratique
```python
# un lot de 300 passagers abîmé : des âges manquants, des prix négatifs
import numpy as np
lot = t.sample(300, random_state=1).copy()
lot.loc[lot.index[:60], "Age"] = np.nan
lot.loc[lot.index[:10], "Fare"] = -5
print(round(lot["Age"].isna().mean() * 100), round(t["Age"].isna().mean() * 100), int((lot["Fare"] < 0).sum()))
```
Comment lire ce résultat : 36 % de valeurs d'âge manquantes dans le lot, contre 20 % dans les données d'origine, mais dix prix négatifs, impossibles, que le fichier d'origine ne contenait pas. Le lot est refusé et remonté à l'équipe qui le fournit, avant tout calcul.

### Le piège
Se contenter de contrôler les cases vides. Un type différent, une unité changée ou une plage inattendue passent sinon sans bruit.

### À retenir
- Contrôler les cases vides, les plages et les types à chaque lot.
- Refuser un lot suspect plutôt que le traiter.

## Mesurer la dérive avec un test {#prod.ks}
### L'essentiel
Les données de production finissent par différer de celles d'entraînement : la population change, les capteurs vieillissent. C'est la [[dérive]]. Un moyen de la détecter est le test de [[Kolmogorov-Smirnov]] : il compare deux distributions et mesure leur écart maximal. Cet écart est un nombre entre zéro et un ; plus il est grand, plus les deux séries diffèrent. Le test donne aussi une [[valeur p]]. Sur de gros lots, un écart minuscule devient [[significatif]] : on regarde donc la taille de l'écart, pas seulement la valeur p.

### En pratique
```python
# l'âge de référence contre un lot où tout le monde a huit ans de plus
from scipy.stats import ks_2samp
ref = t["Age"].dropna()
prod = ref.sample(300, random_state=2) + 8
test = ks_2samp(ref, prod)
print(round(test.statistic, 2), test.pvalue < 0.05)
```
Comment lire ce résultat : l'écart maximal entre les deux distributions est d'environ 0,27, et la valeur p est inférieure à 0,05 : la dérive est détectée. Un lot sans changement donnerait un écart bien plus petit, de l'ordre de 0,05, et une valeur p élevée.

### Le piège
Réagir à toute valeur p faible. Sur beaucoup de lignes, un écart sans conséquence pratique devient significatif ; on fixe un [[seuil]] sur l'écart lui-même.

### À retenir
- Le test compare deux distributions, l'écart va de zéro à un.
- On regarde la taille de l'écart, pas seulement la valeur p.

## Mesurer la dérive avec un indice {#prod.psi}
### L'essentiel
L'indice de stabilité de population, ou [[PSI]], résume en un nombre le changement d'une colonne entre une référence et un nouveau lot. On découpe la référence en tranches de même effectif, puis on compare la part de chaque tranche dans le lot. Plus les parts diffèrent, plus l'indice est élevé. Les repères habituels sont : moins de 0,1, rien à signaler ; entre 0,1 et 0,25, à surveiller ; au-dessus de 0,25, changement important. Contrairement au test, cet indice ne dépend pas de la taille des lots, ce qui le rend adapté aux [[seuil|seuils]] d'alerte.

### En pratique
```python
# PSI : écart entre les parts de chaque tranche, pondéré par leur logarithme
def psi(ref, nouveau, tranches=10):
    bornes = np.quantile(ref, np.linspace(0, 1, tranches + 1))
    bornes[0], bornes[-1] = -np.inf, np.inf
    a = np.clip(np.histogram(ref, bornes)[0] / len(ref), 1e-4, None)
    b = np.clip(np.histogram(nouveau, bornes)[0] / len(nouveau), 1e-4, None)
    return float(((b - a) * np.log(b / a)).sum())

print(round(psi(ref, ref.sample(300, random_state=3)), 2), round(psi(ref, prod), 2))
```
Comment lire ce résultat : un lot tiré dans la même population donne un indice très bas, proche de zéro. Le lot vieilli de huit ans atteint 0,54, bien au-dessus du seuil de 0,25 : c'est un changement important, la [[dérive]] est nette.

### Le piège
Utiliser des tranches trop fines sur un petit lot. Beaucoup de tranches vides ou presque font monter l'indice, sans vrai changement derrière.

### À retenir
- PSI : moins de 0,1, rien ; de 0,1 à 0,25, à surveiller ; au-delà, alerte.
- Il ne dépend pas de la taille du lot.

## Suivre la dérive des prédictions {#prod.prediction}
### L'essentiel
Dans la vraie vie, la réponse exacte n'arrive qu'avec retard : on ne sait que des semaines plus tard si le client a vraiment résilié. En attendant, on surveille ce que le modèle prédit. Si la répartition de ses probabilités change, c'est que les données ou la population ont changé. On compare donc la distribution des prédictions sur un nouveau lot à celle de la référence, avec les mêmes outils que pour une colonne. Un changement des prédictions ne prouve pas que le modèle se trompe, mais il justifie d'aller regarder.

### En pratique
```python
# probabilités de survie : référence contre le lot dont l'âge a augmenté de huit ans
proba_ref = modele.predict_proba(X)[:, 1]
proba_prod = modele.predict_proba(X.sample(300, random_state=2).assign(Age=lambda d: d["Age"] + 8))[:, 1]
print(round(proba_ref.mean(), 2), round(proba_prod.mean(), 2), round(psi(proba_ref, proba_prod), 2))
```
Comment lire ce résultat : la probabilité moyenne de survie baisse légèrement dans le lot vieilli, et l'indice de stabilité des prédictions est faible. Les prédictions bougent moins que la colonne d'âge elle-même : le modèle y est peu sensible. Un contrôle sur les prédictions seules aurait donc manqué cette [[dérive]].

### Le piège
Ne surveiller que les prédictions. Elles peuvent rester stables alors qu'une colonne d'entrée dérive fortement : on surveille les deux.

### À retenir
- On suit la distribution des prédictions, avant que les vraies réponses n'arrivent.
- On surveille aussi les colonnes d'entrée.

## Automatiser les contrôles {#prod.tests}
### L'essentiel
Un contrôle fait à la main finit par être oublié. On regroupe donc les vérifications dans une suite de tests automatiques, chacun avec un [[seuil]] : part de cases vides au plus égale à tant, écart de [[Kolmogorov-Smirnov]] inférieur à tant, [[PSI]] sous 0,25. À chaque nouveau lot, la suite tourne et dit pour chaque test s'il réussit ou échoue. Un échec déclenche une alerte, ou bloque la mise en service du lot. Les seuils se choisissent avec l'équipe métier : un seuil trop strict noie les équipes sous les fausses alertes, un seuil trop lâche laisse passer les vraies.

### En pratique
```python
# une suite de contrôles avec seuils, appliquée à un lot
def controles(ref, nouveau):
    return {"écart KS sous 0,2": ks_2samp(ref, nouveau).statistic < 0.2,
            "PSI sous 0,25": psi(ref, nouveau) < 0.25}

for nom, reussi in controles(ref, prod).items():
    print(nom, "réussi" if reussi else "échec")
```
Comment lire ce résultat : sur le lot vieilli, les deux contrôles échouent : l'écart de Kolmogorov-Smirnov dépasse 0,2 et le PSI dépasse 0,25. Sur un lot sans changement, tous deux réussiraient. En combiner plusieurs rend l'alerte plus sûre, avec des seuils choisis à l'avance.

### Le piège
Régler les seuils après avoir vu les résultats, pour que tout passe. Un seuil fixé a posteriori ne protège de rien.

### À retenir
- Une suite de contrôles, chacun avec un seuil fixé à l'avance.
- Un échec déclenche une alerte ou bloque le lot.

## Réentraîner et promouvoir {#prod.reentrainement}
### L'essentiel
Quand la [[dérive]] est confirmée et que le modèle se dégrade, il faut le réentraîner sur des données plus récentes. On ne remplace pourtant pas l'ancien modèle aveuglément : on compare le nouveau à l'ancien sur des données de production qu'aucun des deux n'a vues. Le nouveau est promu seulement s'il fait mieux. Sinon on garde l'ancien et l'on cherche pourquoi. Cette règle de promotion protège contre un réentraînement raté, par exemple sur un lot abîmé. L'ancienne version reste conservée, pour pouvoir revenir en arrière.

### En pratique
```python
# l'ancien modèle ne connaît que les 1re et 2e classes ; la production, c'est la 3e classe
from sklearn.model_selection import train_test_split
t["femme"] = (t["Sex"] == "female").astype(int)
cols = ["femme", "Age", "Fare"]
connu, nouveau_lot = t[t["Pclass"] < 3], t[t["Pclass"] == 3]
lot_app, lot_test = train_test_split(nouveau_lot, test_size=0.5, random_state=0)
```
```python
# ancienne version contre version réentraînée sur les données récentes, testées sur un lot jamais vu
def fabriquer(donnees):
    m = make_pipeline(SimpleImputer(strategy="median"), RandomForestClassifier(n_estimators=100, max_depth=5, random_state=0))
    return m.fit(donnees[cols], donnees["Survived"])

v1 = fabriquer(connu)
v2 = fabriquer(lot_app)
s1, s2 = (round(v.score(lot_test[cols], lot_test["Survived"]), 3) for v in (v1, v2))
print(s1, s2)
```
Comment lire ce résultat : l'ancienne version, formée sur la première et la deuxième classe, obtient 0,69 de bonnes réponses sur la troisième classe ; la version réentraînée sur des passagers récents obtient 0,73. Le gain est modeste mais réel : la seconde est promue, et la première conservée, au cas où il faudrait revenir en arrière.

### Le piège
Évaluer les deux versions sur les données utilisées pour réentraîner. Le nouveau modèle les a déjà vues : la comparaison lui est trop favorable.

### À retenir
- On compare ancienne et nouvelle version sur des données qu'aucune n'a vues.
- On promeut seulement si le nouveau fait mieux, et l'on garde l'ancien.

## Relier les étapes dans une boucle {#prod.boucle}
### L'essentiel
Les étapes de ce cours forment une boucle : surveiller, détecter, réentraîner, comparer, promouvoir, puis surveiller de nouveau. Pour qu'elle tienne dans la durée, on tient un registre : pour chaque version du modèle, sa date, ses données, son score, et laquelle est active. On sait ainsi toujours quelle version répond aux demandes, comment elle a été fabriquée, et comment revenir à la précédente. C'est ce qu'on appelle la gestion des versions, appliquée aux modèles comme aux données. L'automatiser relève ensuite d'outils spécialisés, mais le principe est celui-ci.

### En pratique
```python
# un registre : chaque version avec son score, et la version active
registre = {"versions": [{"version": 1, "score": s1}, {"version": 2, "score": s2}]}
registre["active"] = max(registre["versions"], key=lambda v: v["score"])["version"]
Path("registre.json").write_text(json.dumps(registre), encoding="utf-8")
print(json.loads(Path("registre.json").read_text(encoding="utf-8")))
```
Comment lire ce résultat : le registre conserve les deux versions et leur score, et désigne la version active : la plus performante sur les données de production. Un retour en arrière consisterait à changer ce seul champ.

### Le piège
Remplacer le modèle sans rien noter. Au premier incident, personne ne sait plus quelle version répondait, ni comment revenir à la précédente.

### À retenir
- Un registre : versions, scores, version active.
- Surveiller, détecter, réentraîner, comparer, promouvoir : une boucle, pas une étape.

## Sources {#sources}
- Notebooks de cours 009 (dérive des données) et 011 (suivi en production), `brief-machine-learning/` (`train_model.py`, `predict.py`, `app_prediction.py`, `track_mlflow.py`) : adapté pour Mission Data.
