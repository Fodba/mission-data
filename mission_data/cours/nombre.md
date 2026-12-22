# Prédire un nombre (régression)

## Ouverture {#intro}
### De quoi parle ce cours
Prévoir le coût d'un assuré ou le prix d'une maison, c'est répondre par une quantité et non par une catégorie : on parle de régression. C'est le cœur du dossier d'assurance : prévoir les frais annuels d'une personne d'après son âge, sa corpulence ou son tabagisme. Ce cours construit la démarche pas à pas, du modèle le plus simple au modèle complet, avec les outils pour mesurer ses erreurs et vérifier qu'il tient ses promesses.

### Ce que vous saurez faire
- Mesurer l'erreur d'un modèle qui prédit un nombre.
- Construire une régression avec une seule colonne explicative.
- Construire une régression avec toutes les colonnes explicatives.
- Lire les [[coefficient|coefficients]] du modèle complet et en tirer des conclusions prudentes.
- Examiner les erreurs pour détecter ce que le modèle rate.
- Limiter la complexité d'un modèle avec la [[régularisation]].
- Modéliser des courbes avec des termes élevés à une puissance.
- Reconnaître des colonnes redondantes et leurs effets.
- Vérifier les conditions d'application d'une [[régression linéaire]].

### À lire avant
- [Préparer les données pour un modèle](#/cours/preparer)
- [Juger un modèle honnêtement](#/cours/evaluer)

## Mesurer l'erreur d'un modèle {#reg.metriques}
### L'essentiel
Pour juger un modèle qui prédit un nombre, on regarde l'écart entre chaque prédiction et la réalité. Trois mesures reviennent toujours. L'erreur absolue moyenne dit, en euros, de combien le modèle se trompe en général : [[MAE]] = moyenne(|y − ŷ|). L'erreur quadratique, notée [[RMSE]], élève les écarts au carré avant de les moyenner puis prend la racine : elle punit davantage les grosses erreurs. Le [[coefficient]] de détermination, noté [[R²]], dit quelle part de la variation des données le modèle explique : zéro pour un modèle qui répond toujours la moyenne, un pour un modèle parfait.

### En pratique
```python
# les données : colonnes en nombres, 80 % pour apprendre, 20 % pour tester
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
df = pd.read_csv("assurance.csv")
y = df["charges"]
X = pd.get_dummies(df.drop(columns="charges"), drop_first=True, dtype=int)
X_app, X_test, y_app, y_test = train_test_split(X, y, test_size=0.2, random_state=0)
```
```python
# modèle de référence : toujours la moyenne des frais d'apprentissage
from sklearn.dummy import DummyRegressor
moyenne = DummyRegressor().fit(X_app, y_app).predict(X_test)
print(round(mean_absolute_error(y_test, moyenne)), round(mean_squared_error(y_test, moyenne) ** 0.5), round(r2_score(y_test, moyenne), 2))
```
Comment lire ce résultat : en répondant toujours la moyenne, on se trompe en général d'environ 9 400 euros (MAE) ; la RMSE, plus élevée, avoisine 12 600. Le R², proche de zéro, confirme que cette référence n'explique rien. Tout vrai modèle doit faire mieux.

### Le piège
Citer un score sans dire en quelle unité l'erreur est exprimée. Une erreur de 4 000 est énorme pour un coût de 2 000 euros, et minime pour un coût de 60 000.

### À retenir
- MAE : l'erreur typique, en euros. RMSE : sensible aux grosses erreurs. R² : part expliquée.
- On compare toujours à une référence qui répond la moyenne.

## Une seule colonne explicative {#reg.simple}
### L'essentiel
La [[régression linéaire]] simple cherche la droite qui passe au plus près d'un [[nuage de points]]. Avec une colonne explicative, par exemple l'âge, le modèle propose une formule de la forme : frais prévus = ordonnée à l'origine + [[pente]] × âge. La pente dit de combien les frais augmentent, en moyenne, quand l'âge augmente d'une année. La droite est choisie pour que la somme des carrés des écarts soit la plus petite possible. C'est le modèle le plus facile à expliquer à un client, mais aussi le plus limité : une seule information pour tout prévoir.

### En pratique
```python
# une droite : frais = ordonnée + pente × âge
from sklearn.linear_model import LinearRegression
simple = LinearRegression().fit(X_app[["age"]], y_app)
prevus = simple.predict(X_test[["age"]])
print(round(simple.intercept_), round(simple.coef_[0]), round(r2_score(y_test, prevus), 2))
```
Comment lire ce résultat : la pente, environ 240, signifie qu'un an de plus coûte en moyenne 240 euros de plus par an. Mais le [[R²]], autour de 0,13, montre que l'âge n'explique qu'environ un dixième de la variation des frais : la droite est utile pour la [[tendance]], pas pour prévoir une personne.

### Le piège
Prolonger la droite au-delà des données. Le fichier compte des assurés de 18 à 64 ans : la formule ne dit rien d'un enfant ni d'une personne de 90 ans.

### À retenir
- Une pente chiffre l'effet moyen d'une unité de la colonne.
- Un R² faible signale qu'une seule colonne ne suffit pas.

## Plusieurs colonnes explicatives {#reg.multiple}
### L'essentiel
La régression multiple utilise toutes les colonnes à la fois : âge, corpulence, nombre d'enfants, tabac, région. Chaque colonne reçoit sa propre [[pente]], calculée en tenant compte des autres : on lit l'effet d'une colonne toutes choses égales par ailleurs. Les colonnes de catégories sont d'abord transformées en colonnes de zéro et de un. Le modèle reste une simple somme pondérée, donc facile à expliquer, mais il combine bien plus d'information qu'une seule colonne. En général, l'erreur baisse nettement et le [[coefficient]] de détermination monte.

### En pratique
```python
# toutes les colonnes explicatives à la fois
multiple = LinearRegression().fit(X_app, y_app)
prevus = multiple.predict(X_test)
print(round(mean_absolute_error(y_test, prevus)), round(r2_score(y_test, prevus), 2))
```
Comment lire ce résultat : l'erreur moyenne tombe à environ 3 900 euros, contre 9 400 pour la référence. Le [[R²]] atteint 0,80 : le modèle explique plus des trois quarts des variations des frais sur des assurés qu'il n'a jamais vus. L'ajout du tabac fait l'essentiel de la différence avec le modèle à une seule colonne.

### Le piège
Ajouter des colonnes sans fin dans l'espoir d'améliorer le score. Au-delà d'un certain point, on apprend le bruit, et l'écart entre entraînement et test grandit.

### À retenir
- Chaque pente se lit toutes choses égales par ailleurs.
- On vérifie le gain sur le test, pas sur l'entraînement.

## Lire les coefficients {#reg.coefficients}
### L'essentiel
Un [[coefficient]] dit comment la prédiction change quand la colonne augmente d'une unité, les autres colonnes restant fixes. Pour une colonne de zéro et de un, il donne l'écart moyen entre les deux groupes. C'est ce qui fait la force de ce modèle : on peut l'expliquer. Il faut néanmoins rester prudent. Un coefficient mesure une association dans ces données, pas une cause. Il dépend aussi de l'unité de la colonne : comparer directement la [[pente]] de l'âge, en années, et celle d'une colonne de zéro et de un n'a pas de sens sans réflexion.

### En pratique
```python
# coefficients du modèle complet, du plus négatif au plus positif
coefficients = pd.Series(multiple.coef_, index=X.columns).round(0)
print(coefficients.sort_values())
```
Comment lire ce résultat : être fumeur ajoute environ 23 600 euros par an, toutes choses égales par ailleurs, bien plus que n'importe quelle autre colonne. Une année de plus ajoute environ 250 euros ; un point d'indice de masse corporelle, environ 340. Les coefficients des régions sont petits : la région pèse peu sur le prix.

### Le piège
Croire qu'un coefficient décrit ce qui arriverait si l'on changeait la valeur d'un assuré. Il décrit une différence entre des assurés semblables, pas un effet garanti.

### À retenir
- Coefficient : variation de la prédiction pour une unité de plus.
- Une association n'est pas une cause.

## Examiner les erreurs {#reg.residus}
### L'essentiel
Un [[résidu]] est l'écart entre la valeur réelle et la valeur prédite pour une ligne. Un bon modèle laisse des résidus qui ressemblent à du hasard : autant de positifs que de négatifs, sans motif visible. En traçant les résidus en fonction de la prédiction, on repère ce que le modèle a raté. Une courbe signifie que le lien n'est pas en ligne droite. Un éventail qui s'ouvre signifie que l'erreur grandit avec le montant. Un paquet isolé indique un groupe que le modèle ne sait pas distinguer. Les résidus disent où se trouve la marge de progrès.

### En pratique
```python
# résidus du modèle complet, en fonction de la prédiction
import matplotlib.pyplot as plt
residus = y_test - prevus
plt.scatter(prevus, residus, s=10, alpha=0.6)
plt.axhline(0, color="black")
plt.title("Erreurs du modèle selon le montant prévu")
plt.xlabel("Frais prévus (euros)")
plt.ylabel("Erreur : réel moins prévu (euros)")
```
Comment lire ce résultat : les points ne se répartissent pas au hasard autour de zéro. Ils dessinent des paquets distincts, et la dispersion augmente avec les frais prévus : le modèle se trompe davantage sur les gros contrats. Le modèle linéaire passe à côté d'interactions, notamment entre le tabac et la corpulence.

### Le piège
Se contenter d'un [[R²]] élevé sans regarder les résidus. Un score global peut cacher des erreurs très inégales selon les cas.

### À retenir
- Un bon modèle laisse des résidus sans motif visible.
- Un motif dans les résidus indique quoi améliorer.

## Limiter la complexité {#reg.regularisation}
### L'essentiel
Quand un modèle a beaucoup de colonnes, il peut attribuer à certaines des [[coefficient|coefficients]] démesurés pour coller au bruit des données. La [[régularisation]] ajoute une pénalité sur la taille des coefficients : le modèle doit trouver un compromis entre coller aux données et rester raisonnable. Dans le modèle de type Ridge, la pénalité porte sur la somme des carrés des coefficients ; un réglage, noté alpha, dose la force de la contrainte. Un alpha nul redonne le modèle ordinaire ; un alpha très grand écrase tous les coefficients. On choisit alpha par [[validation croisée]].

### En pratique
```python
# modèle pénalisé comparé au modèle ordinaire, tous deux sur des colonnes standardisées
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
ordinaire = make_pipeline(StandardScaler(), LinearRegression()).fit(X_app, y_app)
ridge = make_pipeline(StandardScaler(), Ridge(alpha=10)).fit(X_app, y_app)
for nom, m in (("ordinaire", ordinaire), ("pénalisé", ridge)):
    # m[-1] est la dernière étape : le modèle lui-même, qui porte les coefficients
    print(nom, round(r2_score(y_test, m.predict(X_test)), 3), round(abs(m[-1].coef_).sum()))
```
Comment lire ce résultat : les deux modèles ont presque le même [[R²]], ce qui est normal sur peu de colonnes bien choisies. La somme des coefficients du modèle pénalisé est légèrement plus petite (16 381 contre 16 561, sur des colonnes standardisées pour les comparer à armes égales) : la pénalité les a un peu rapprochés de zéro. Le gain apparaîtrait surtout avec beaucoup de colonnes.

### Le piège
Régulariser des colonnes qui ne sont pas à la même échelle. La pénalité frappe les coefficients des colonnes à petites valeurs, qui ont mécaniquement de gros coefficients : on standardise d'abord.

### À retenir
- La pénalité empêche les coefficients de devenir démesurés.
- On règle sa force par validation croisée, sur des colonnes mises à la même échelle.

## Modéliser des courbes {#reg.polynome}
### L'essentiel
Une droite ne suit pas une courbe. Pour que le modèle linéaire en épouse une, on ajoute des colonnes calculées à partir des anciennes : le carré de l'âge, le produit de l'âge et de l'indice de masse corporelle. Le modèle reste une somme pondérée, mais ces nouvelles colonnes lui permettent de dessiner des courbes et de combiner des effets. Plus le degré est élevé, plus la courbe est souple, et plus le risque d'apprendre le bruit grandit. Le degré deux suffit souvent. Là encore, on choisit par [[validation croisée]] sur l'entraînement ; le test ne sert qu'à la fin, pour vérifier le choix.

### En pratique
```python
# degré 2 : carrés et produits des colonnes, puis régression linéaire
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures
courbe = make_pipeline(PolynomialFeatures(2), LinearRegression()).fit(X_app, y_app)
print(round(courbe.score(X_app, y_app), 2), round(courbe.score(X_test, y_test), 2))
```
Comment lire ce résultat : le [[R²]] sur le test atteint 0,88, contre 0,80 pour le modèle linéaire, car les produits de colonnes capturent des interactions, comme tabac et corpulence. Il se trouve même au-dessus du score d'entraînement (0,84) : cela tient au hasard du découpage et montre seulement que le modèle n'apprend pas par cœur ; pour choisir le degré, la validation croisée sur l'entraînement tranche.

### Le piège
Augmenter le degré jusqu'à obtenir un score d'entraînement parfait. La courbe passe alors par tous les points, bruit compris, et se comporte de façon aberrante sur de nouvelles valeurs.

### À retenir
- Des colonnes calculées permettent à un modèle linéaire de suivre des courbes.
- Le degré se choisit par validation croisée sur l'entraînement ; le test ne sert qu'à la fin.

## Reconnaître des colonnes redondantes {#reg.multicolinearite}
### L'essentiel
Quand deux colonnes disent presque la même chose, comme une taille en centimètres et en pouces, le modèle ne sait plus à laquelle attribuer l'effet. Le score reste bon, mais les [[coefficient|coefficients]] deviennent instables : un petit changement des données les fait varier fortement, avec parfois des signes inverses. C'est la [[colinéarité]]. Pour la repérer, on regarde les [[corrélation|corrélations]] entre colonnes explicatives. Quand on la découvre, on retire l'une des colonnes redondantes ou on les combine. La prédiction n'en souffre pas, mais l'interprétation, si.

### En pratique
```python
# on ajoute une colonne quasi identique à l'indice de masse corporelle
import numpy as np
bruit = np.random.default_rng(1).normal(0, 0.5, len(X_app))
X_dup = X_app.assign(bmi_bis=X_app["bmi"] * 2.2 + bruit)
dup = LinearRegression().fit(X_dup, y_app)
print(round(X_dup["bmi"].corr(X_dup["bmi_bis"]), 3), dup.coef_[X_dup.columns.get_loc("bmi")].round(0))
```
Comment lire ce résultat : les deux colonnes sont corrélées à plus de 0,99. Le coefficient de l'indice de masse corporelle n'a plus rien de commun avec les 340 environ du modèle précédent : l'effet est partagé de façon arbitraire avec la colonne jumelle. La prédiction reste correcte, mais le coefficient n'est plus lisible.

### Le piège
Interpréter les coefficients sans avoir vérifié les corrélations entre colonnes explicatives. Des conclusions fausses en découlent, alors que le score semble excellent.

### À retenir
- Des colonnes redondantes rendent les coefficients instables.
- On retire l'une des deux avant d'interpréter.

## Vérifier les conditions d'application {#reg.hypotheses}
### L'essentiel
La [[régression linéaire]] repose sur des conditions : le lien est en ligne droite, les erreurs sont centrées sur zéro, leur dispersion reste la même quel que soit le montant, et elles ne dépendent pas les unes des autres. Quand ces conditions sont respectées, les interprétations des [[coefficient|coefficients]] sont fiables. Quand elles ne le sont pas, la prédiction peut rester utile, mais les [[intervalle de confiance|intervalles de confiance]] et les conclusions sur l'effet d'une colonne deviennent douteux. On les vérifie sur les [[résidu|résidus]], par un graphique ou par quelques chiffres comparés entre petites et grosses prédictions.

### En pratique
```python
# la dispersion des erreurs est-elle la même pour les petites et les grosses prédictions ?
bas = prevus < np.median(prevus)
print(round(residus[bas].std()), round(residus[~bas].std()))
print(round(residus.skew(), 2))
```
Comment lire ce résultat : l'[[écart-type]] des erreurs est bien plus grand pour les grosses prédictions que pour les petites, ce qui montre que la dispersion n'est pas constante. L'[[asymétrie]] positive indique de plus quelques très grosses sous-estimations. Une des conditions n'est pas respectée : on prévient le client que les marges d'erreur varient avec le montant.

### Le piège
Appliquer une régression linéaire sans jamais regarder ses conditions. Le modèle tourne sans erreur, mais ses explications peuvent être fausses.

### À retenir
- Les conditions se vérifient sur les résidus.
- Une condition non respectée se dit au client plutôt que de se cacher.

## Sources {#sources}
- Notebook de cours 006 (régression linéaire), présentation 2 sur la régression, `brief-machine-learning/05_Residus_et_importance.ipynb` : adapté pour Mission Data.
