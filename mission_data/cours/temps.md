# Prévoir dans le temps

## Ouverture {#intro}
### De quoi parle ce cours
Quand les lignes d'un fichier sont des mesures datées, l'ordre compte : demain ressemble à aujourd'hui, et le lundi ressemble aux autres lundis. Les outils habituels, qui mélangent les lignes au hasard, deviennent faux. Ce cours suit les ventes quotidiennes d'une boutique pendant trois ans, pour apprendre à les décrire, à en séparer la [[tendance]] et les [[saison|saisons]], puis à prévoir la suite sans tricher avec le calendrier.

### Ce que vous saurez faire
- Construire une série régulière indexée par des dates.
- Séparer la tendance, la saison et le reste.
- Vérifier si une série est stable dans le temps.
- Se donner des prévisions de référence à battre.
- Utiliser un modèle conçu pour les séries.
- Transformer la série en tableau de colonnes décalées pour utiliser un modèle classique.
- Évaluer un modèle de série en respectant l'ordre du temps.

### À lire avant
- [Juger un modèle honnêtement](#/cours/evaluer)
- [Prédire un nombre (régression)](#/cours/nombre)

## Construire une série régulière {#ts.serie}
### L'essentiel
Une [[série temporelle]] est une suite de valeurs mesurées à intervalles réguliers : chaque jour, chaque mois. Pour la manipuler, on place les dates en index du tableau, ce qui permet de découper par période, de regrouper par mois ou de calculer des moyennes glissantes. Il faut aussi vérifier la régularité : un jour manquant décale tous les calculs qui comptent un nombre de jours. On impose donc une fréquence, et l'on voit tout de suite les trous. Regrouper par période, par exemple en moyennes mensuelles, donne une première image de la [[tendance]].

### En pratique
```python
# ventes quotidiennes, dates en index, fréquence journalière imposée
import pandas as pd
v = pd.read_csv("ventes.csv", parse_dates=["date"]).set_index("date")["ventes"].asfreq("D")
print(v.index.min().date(), v.index.max().date(), len(v), int(v.isna().sum()))

# moyenne par mois : la tendance apparaît
print(v.resample("MS").mean().round(0).head(4))
```
Comment lire ce résultat : la série couvre 1 096 jours, du 1er janvier 2023 au 31 décembre 2025, sans jour manquant. Les moyennes mensuelles montrent déjà des niveaux différents d'un mois à l'autre.

### Le piège
Oublier de vérifier les trous. Une série avec des jours manquants donne des moyennes glissantes et des décalages faux, sans aucune erreur apparente.

### À retenir
- Dates en index, fréquence imposée, trous contrôlés.
- Regrouper par période pour voir la tendance.

## Séparer tendance et saison {#ts.decomposition}
### L'essentiel
Une série se lit comme la somme de trois éléments : une [[tendance]], qui est l'évolution lente du niveau ; une [[saison]], qui est le motif qui se répète à période fixe, par exemple chaque semaine ; et un reste, qui est ce qu'on ne sait pas expliquer. La décomposition les isole. Elle permet de répondre à des questions précises : les ventes montent-elles d'une année sur l'autre ? Le samedi est-il vraiment le meilleur jour ? Il faut préciser la période de la saison : sept jours pour une saison hebdomadaire sur des données quotidiennes.

### En pratique
```python
# décomposition additive, saison de 7 jours : tendance + saison + reste
from statsmodels.tsa.seasonal import seasonal_decompose
parts = seasonal_decompose(v, model="additive", period=7)
print(parts.seasonal.iloc[:7].round(1).tolist())
parts.plot()
```
Comment lire ce résultat : les sept valeurs données sont l'écart typique de chaque jour de la semaine à la moyenne, en commençant par un dimanche. Le graphique place en haut la série, puis la tendance, la saison et le reste. Un reste sans motif visible indique que la décomposition a bien capté l'essentiel.

### Le piège
Choisir une mauvaise période. Une saison annoncée à sept jours sur des données qui se répètent tous les trente jours ne capte rien, et le reste garde tout le motif.

### À retenir
- Tendance, saison, reste : trois couches à isoler.
- On indique la période de la saison.

## Vérifier la stabilité {#ts.stationnarite}
### L'essentiel
Une série est [[stationnaire]] quand son niveau moyen et sa dispersion ne changent pas avec le temps. La plupart des modèles de séries l'exigent. Une série avec une [[tendance]] ne l'est pas. Le test de [[Dickey-Fuller]] augmenté vérifie la stabilité : sa [[valeur p]], quand elle est petite, plaide pour une série stationnaire. Si elle ne l'est pas, on la différencie : on remplace chaque valeur par sa différence avec la précédente, ce qui supprime la tendance. On travaille alors sur les variations plutôt que sur les niveaux.

### En pratique
```python
# valeur p du test sur la série, puis sur ses variations d'un jour à l'autre
from statsmodels.tsa.stattools import adfuller
print(round(adfuller(v)[1], 3))
print(round(adfuller(v.diff().dropna())[1], 3))
```
Comment lire ce résultat : la première valeur p concerne la série brute, la seconde, ses variations jour après jour. Une valeur proche de zéro plaide pour la stabilité. Si la série brute n'est pas stable et que ses variations le sont, une [[différenciation]] suffit pour la rendre exploitable par les modèles.

### Le piège
Différencier par réflexe. Sur une série déjà stable, la différence ajoute du bruit et abîme l'information.

### À retenir
- Stationnaire : niveau et dispersion constants dans le temps.
- La différenciation retire la tendance.

## Se donner des prévisions de référence {#ts.reference}
### L'essentiel
Avant d'utiliser un modèle sophistiqué, on mesure ce que donnent deux prévisions sans intelligence. La prévision naïve répète la dernière valeur connue. La prévision saisonnière répète la dernière semaine, si la série est hebdomadaire. Elles fixent le niveau à dépasser. Pour évaluer, on découpe les données selon le temps : on apprend sur le passé, on teste sur la fin de la série. On ne mélange jamais les lignes au hasard, car on prédirait le passé en connaissant l'avenir.

### En pratique
```python
# les 92 derniers jours servent de test ; deux prévisions sans modèle
import numpy as np
from sklearn.metrics import mean_absolute_error
app, test = v[:"2025-09-30"], v["2025-10-01":]
naive = np.full(len(test), app.iloc[-1])
saison = np.resize(app.iloc[-7:].to_numpy(), len(test))
print(round(mean_absolute_error(test, naive), 1), round(mean_absolute_error(test, saison), 1))
```
Comment lire ce résultat : répéter la dernière valeur se trompe en moyenne d'environ 24,5 ventes par jour ; répéter la dernière semaine, d'environ 22,9. La seconde fait mieux : le rythme hebdomadaire est une information utile, que tout modèle doit exploiter pour la dépasser.

### Le piège
Découper au hasard une série pour évaluer. Le modèle verrait des jours situés après ceux qu'il doit prédire, et son score serait faussé.

### À retenir
- Le test est la fin de la série, jamais un tirage au hasard.
- Naïve et saisonnière : deux références simples à battre.

## Utiliser un modèle de série {#ts.arima}
### L'essentiel
Les modèles [[ARIMA]] prévoient une valeur à partir de ses valeurs passées et de ses erreurs passées. Trois nombres les règlent : combien de valeurs passées on regarde, combien de fois on différencie, combien d'erreurs passées on regarde. [[SARIMA]] ajoute la même logique pour la [[saison]] : il tient compte de ce qui s'est passé à la même période de la semaine précédente. L'ajustement est automatique ; le choix des réglages demande un peu d'expérience, et se confirme par les prévisions sur le test. On les compare toujours aux références simples.

### En pratique
```python
# un modèle avec saison hebdomadaire, ajusté sur le passé, qui prévoit les 92 jours de test
from statsmodels.tsa.statespace.sarimax import SARIMAX
modele_ts = SARIMAX(app, order=(1, 1, 1), seasonal_order=(1, 0, 1, 7)).fit(disp=False)
prevu = modele_ts.forecast(len(test))
print(round(mean_absolute_error(test, prevu), 1))
```
Comment lire ce résultat : l'erreur moyenne est d'environ 18 ventes par jour, meilleure que celle de la prévision saisonnière. Le modèle apporte donc un vrai gain, modéré, qu'il faut juger à l'aune du coût de calcul et de la difficulté à l'expliquer au client.

### Le piège
Régler le modèle en regardant le test, puis annoncer le score du test. On règle sur une partie de l'entraînement, et l'on garde le test pour la fin.

### À retenir
- ARIMA : passé de la série et erreurs passées ; SARIMA : la même idée pour la saison.
- On compare toujours aux références simples.

## Passer par des colonnes décalées {#ts.retards}
### L'essentiel
On peut aussi utiliser un modèle ordinaire de régression, à condition de transformer la série en tableau. Pour chaque jour, on ajoute des colonnes qui donnent les valeurs passées : celle de la veille, celle de la semaine précédente. On peut y joindre des colonnes connues à l'avance, comme une promotion prévue ou la météo annoncée. Chaque ligne devient une question : étant donné ce que l'on sait la veille, combien vendra-t-on demain ? Cette approche permet de mêler aisément plusieurs colonnes explicatives.

### En pratique
```python
# colonnes décalées : ventes de la veille et d'il y a 7 jours, promotion prévue
from sklearn.linear_model import LinearRegression
d = pd.read_csv("ventes.csv", parse_dates=["date"]).set_index("date")
d["hier"], d["il_y_a_7_jours"] = d["ventes"].shift(1), d["ventes"].shift(7)
d = d.dropna()
colonnes = ["hier", "il_y_a_7_jours", "promo"]
d_app, d_test = d[:"2025-09-30"], d["2025-10-01":]
regression = LinearRegression().fit(d_app[colonnes], d_app["ventes"])
print(round(mean_absolute_error(d_test["ventes"], regression.predict(d_test[colonnes])), 1))

# référence à un jour : répéter les ventes de la veille
print(round(mean_absolute_error(d_test["ventes"], d_test["hier"]), 1))
```
Comment lire ce résultat : l'erreur moyenne est de 13 ventes par jour, contre 24,2 pour la prévision naïve à un jour, qui répète les ventes de la veille : le gain est réel, et il vient surtout des ventes d'il y a sept jours et de la promotion prévue. Attention, cette régression prévoit un jour à la fois d'après les ventes réelles de la veille, alors que les modèles précédents prévoyaient 92 jours d'un coup : on ne compare donc pas son erreur à la leur, seulement à la référence à un jour. Elle suppose aussi que la promotion soit connue le jour de la prévision.

### Le piège
Utiliser une colonne qu'on ne connaîtra pas au moment de prévoir, comme la température réelle du jour au lieu de la météo annoncée. La [[fuite de données]] est ici discrète.

### À retenir
- Des colonnes décalées transforment la série en tableau ordinaire.
- Chaque colonne doit être connue au moment de la prévision.

## Évaluer en respectant le temps {#ts.validation}
### L'essentiel
La [[validation croisée]] ordinaire mélange passé et futur : elle est interdite sur une série. On utilise une version qui respecte l'ordre : une série de découpages où le [[jeu d'entraînement]] s'agrandit à chaque tour, et où le test est toujours la période qui suit. On obtient plusieurs scores, chacun obtenu en prévoyant le futur d'après le passé, et l'on regarde leur moyenne et leur dispersion. Si les scores se dégradent dans le temps, le modèle vieillit mal, et il faudra le réentraîner régulièrement.

### En pratique
```python
# cinq découpages successifs : l'entraînement grandit, le test est toujours la période suivante
from sklearn.model_selection import TimeSeriesSplit, cross_val_score
scores = cross_val_score(LinearRegression(), d[colonnes], d["ventes"], cv=TimeSeriesSplit(n_splits=5), scoring="neg_mean_absolute_error")
print((-scores).round(1))
```
Comment lire ce résultat : chaque valeur est l'erreur moyenne sur une période de test, en ventes par jour. Elles sont du même ordre : le modèle se comporte de façon stable dans le temps. Si l'erreur augmentait de tour en tour, il faudrait s'en inquiéter.

### Le piège
Utiliser une validation croisée classique sur une série. Elle donne des scores trop bons, car le modèle apprend sur des jours situés après ceux qu'il doit prédire.

### À retenir
- Entraînement toujours avant le test, et qui grandit à chaque tour.
- On regarde l'évolution des scores dans le temps.

## Sources {#sources}
- Notebook de cours 012 (séries temporelles) : adapté pour Mission Data.
