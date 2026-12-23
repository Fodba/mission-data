# Lexique du joueur

## cible
Définition : La colonne que l'on cherche à prévoir, celle dont le client veut connaître la valeur à l'avance.
Analogie : C'est la question posée à l'examen : tout le reste du tableau sert à y répondre.
Thème : mission/prep.roles

## variable explicative
Définition : Colonne qui décrit la situation et peut aider à prévoir la [[cible]].
Thème : mission/prep.roles

## CSV
Définition : Fichier de texte qui représente un tableau : chaque ligne du fichier est une ligne du tableau, et des virgules séparent les colonnes.
Thème : lire/pd.lecture

## DataFrame
Définition : Le tableau de [[pandas]], avec des colonnes nommées et des lignes numérotées, que l'on manipule par le code.
Analogie : C'est une feuille de calcul que l'on pilote avec des instructions au lieu de la souris.
Thème : lire/pd.lecture

## pandas
Définition : Bibliothèque Python qui lit, nettoie et résume des tableaux de données.
Thème : lire/pd.lecture

## NumPy
Définition : Bibliothèque Python qui calcule très vite sur des tableaux de nombres.
Thème : calculer/np.tableaux

## masque
Définition : Série de réponses vrai ou faux, une par valeur, qui répond à une question et sert à filtrer un tableau.
Thème : calculer/np.masques

## vectoriser
Définition : Écrire un calcul pour un seul nombre et le faire appliquer à toutes les valeurs d'un tableau d'un coup, sans boucle.
Thème : calculer/np.vectorisation

## diffusion
Définition : Règle par laquelle [[NumPy]] étire automatiquement un petit tableau pour le combiner avec un plus grand.
Thème : calculer/np.broadcasting

## produit matriciel
Définition : Façon de combiner deux grilles de nombres : chaque ligne de la première est associée à chaque colonne de la seconde.
Thème : calculer/np.algebre

## graine
Définition : Nombre de départ d'un générateur aléatoire : avec la même graine, le hasard donne toujours la même suite.
Thème : calculer/np.simulation

## rééchantillonnage
Définition : Tirage, avec remise, de nouvelles séries de valeurs dans les données existantes, pour mesurer la fiabilité d'un résultat.
Thème : calculer/np.simulation

## valeur manquante
Définition : Case d'un tableau où personne n'a rien saisi.
Analogie : C'est une question sautée dans un questionnaire rendu.
Thème : nettoyer/pd.manquants

## doublon
Définition : Ligne répétée à l'identique dans un tableau, souvent après une saisie en double ou une fusion de fichiers.
Thème : nettoyer/pd.doublons

## clé
Définition : Colonne commune à deux tableaux, qui identifie la même chose dans les deux et permet de les réunir.
Thème : resumer/pd.fusion

## tableau croisé
Définition : Tableau à double entrée : une colonne en lignes, une autre en colonnes, et une statistique à chaque intersection.
Thème : resumer/pd.pivot

## médiane
Définition : Valeur du milieu quand on range les valeurs de la plus petite à la plus grande : la moitié des valeurs lui est inférieure.
Thème : decrire/eda.descriptif

## écart-type
Définition : Mesure de l'étalement des valeurs autour de leur moyenne : plus il est grand, plus elles sont dispersées.
Thème : decrire/eda.descriptif

## asymétrie
Définition : Mesure du déséquilibre d'une colonne : elle est positive quand quelques valeurs très grandes étirent la queue vers la droite.
Thème : decrire/eda.descriptif

## quartile
Définition : Valeur qui sépare les données rangées en quatre parts de même effectif.
Thème : decrire/eda.aberrants

## valeur aberrante
Définition : Valeur très éloignée des autres, qui peut être une erreur de saisie ou un cas rare bien réel.
Thème : decrire/eda.aberrants

## histogramme
Définition : Graphique en barres qui compte les valeurs d'une colonne par tranches de même largeur.
Thème : decrire/eda.graph_univarie

## corrélation
Définition : Nombre entre moins un et un qui mesure si deux colonnes varient ensemble en ligne droite.
Thème : liens/eda.correlations

## nuage de points
Définition : Graphique où chaque ligne du tableau est un point, placé selon la valeur de deux colonnes.
Thème : liens/eda.graph_bivarie

## boîte à moustaches
Définition : Graphique qui résume une colonne par son centre, son étalement et ses valeurs extrêmes, pour comparer plusieurs groupes côte à côte.
Thème : liens/eda.graph_bivarie

## apprentissage automatique
Définition : Méthode où l'ordinateur tire lui-même une règle d'un grand nombre d'exemples, au lieu qu'on la lui écrive à la main ; le plus souvent pour prévoir une [[cible]], parfois pour trouver des groupes dans les données. En anglais : machine learning.
Analogie : C'est apprendre à reconnaître un champignon comestible en regardant des centaines de photos déjà triées, plutôt qu'en lisant une liste de règles.
Thème : preparer/intro

## encodage à chaud
Définition : Transformation d'une colonne de catégories en autant de colonnes de zéro et de un qu'elle a de [[modalité|modalités]].
Thème : preparer/prep.encodage

## modalité
Définition : Une des valeurs possibles d'une colonne de catégories, par exemple « homme » ou « femme ».
Thème : preparer/prep.encodage

## standardisation
Définition : Transformation qui retranche la moyenne d'une colonne puis divise par son [[écart-type]], pour la centrer sur zéro.
Thème : preparer/prep.echelle

## caractéristique
Définition : Colonne que l'on donne à un modèle pour décrire chaque ligne, créée ou non à partir des colonnes d'origine.
Thème : preparer/prep.features

## jeu d'entraînement
Définition : Partie des données sur laquelle le modèle apprend.
Thème : evaluer/prep.decoupage

## jeu de test
Définition : Partie des données mise de côté, que le modèle ne voit jamais pendant l'apprentissage, et qui sert à mesurer sa qualité.
Analogie : C'est l'examen final, dont on ne connaît pas les questions à l'avance.
Thème : evaluer/prep.decoupage

## stratification
Définition : Façon de découper les données en gardant la même part de chaque catégorie dans chaque partie.
Thème : evaluer/prep.decoupage

## modèle de référence
Définition : Modèle volontairement simple, qui répond toujours la même chose, et dont le score fixe le niveau minimal à dépasser.
Thème : evaluer/pipe.baseline

## surapprentissage
Définition : Défaut d'un modèle qui a appris par cœur ses données d'entraînement, bruit compris, et se trompe sur de nouveaux cas.
Analogie : C'est l'élève qui récite ses fiches sans avoir compris le cours.
Thème : evaluer/pipe.surapprentissage

## sous-apprentissage
Définition : Défaut d'un modèle trop simple, qui se trompe même sur les données d'entraînement.
Thème : evaluer/pipe.surapprentissage

## validation croisée
Définition : Évaluation répétée où les données sont coupées en parts, chacune servant à son tour de test pendant que les autres servent à apprendre.
Thème : evaluer/pipe.cv

## fuite de données
Définition : Information venue du test ou de l'avenir qui s'infiltre dans l'apprentissage et donne un score trop beau pour être vrai.
Thème : evaluer/pipe.fuite

## MAE
Définition : Erreur absolue moyenne : l'écart moyen, sans signe, entre les valeurs prévues et les valeurs réelles, dans l'unité de la colonne.
Thème : nombre/reg.metriques

## RMSE
Définition : Racine de l'erreur quadratique moyenne : comme la [[MAE]], mais elle punit davantage les grosses erreurs.
Thème : nombre/reg.metriques

## R²
Définition : Part de la variation des données qu'un modèle explique : zéro pour un modèle qui répond toujours la moyenne, un pour un modèle parfait.
Thème : nombre/reg.metriques

## régression linéaire
Définition : Modèle qui prévoit un nombre par une somme pondérée des colonnes, ajustée pour que les écarts soient les plus petits possible.
Thème : nombre/reg.simple

## pente
Définition : Variation moyenne de la prédiction quand la colonne augmente d'une unité.
Thème : nombre/reg.simple

## coefficient
Définition : Nombre qui pondère une colonne dans un modèle linéaire : il dit de combien la prédiction change quand la colonne augmente d'une unité.
Thème : nombre/reg.coefficients

## résidu
Définition : Écart entre la valeur réelle et la valeur prédite pour une ligne.
Thème : nombre/reg.residus

## régularisation
Définition : Pénalité qui empêche les [[coefficient|coefficients]] de devenir démesurés, pour qu'un modèle ne colle pas au bruit.
Thème : nombre/reg.regularisation

## colinéarité
Définition : Situation où des colonnes explicatives disent presque la même chose, ce qui rend leurs [[coefficient|coefficients]] instables.
Thème : nombre/reg.multicolinearite

## intervalle de confiance
Définition : Plage de valeurs qui contient la valeur cherchée avec une probabilité annoncée, souvent 95 %.
Thème : nombre/reg.hypotheses

## régression logistique
Définition : Modèle de classification qui calcule la probabilité qu'une ligne appartienne à une catégorie, d'après une somme pondérée des colonnes.
Thème : categorie/clf.logistique

## seuil
Définition : Valeur de coupure qui transforme un nombre en décision : au-dessus, on répond oui ; en dessous, on répond non.
Thème : categorie/clf.logistique

## précision
Définition : Parmi les cas que le modèle annonce comme positifs, part de ceux qui le sont vraiment.
Thème : categorie/clf.metriques

## rappel
Définition : Parmi les vrais cas positifs, part de ceux que le modèle retrouve.
Thème : categorie/clf.metriques

## score F1
Définition : Nombre unique qui résume la [[précision]] et le [[rappel]], utile quand les deux comptent.
Thème : categorie/clf.metriques

## faux positif
Définition : Cas annoncé positif par le modèle alors qu'il ne l'est pas.
Thème : categorie/clf.confusion

## faux négatif
Définition : Cas positif que le modèle a manqué.
Thème : categorie/clf.confusion

## matrice de confusion
Définition : Tableau qui compte, case par case, les bonnes réponses et les deux sortes d'erreur d'un modèle de classification.
Thème : categorie/clf.confusion

## arbre de décision
Définition : Modèle qui pose une suite de questions oui ou non sur les colonnes, comme un organigramme, jusqu'à une réponse.
Thème : categorie/clf.arbres

## courbe ROC
Définition : Courbe qui montre, pour chaque [[seuil]] possible, la part de vrais positifs retrouvés en fonction de la part de [[faux positif|faux positifs]].
Thème : categorie/clf.roc

## AUC
Définition : Aire sous la [[courbe ROC]] : 0,5 pour le hasard, 1 pour un modèle parfait.
Thème : categorie/clf.roc

## pipeline
Définition : Objet qui enchaîne la préparation des colonnes et le modèle en une seule chaîne, entraînée et rejouée d'un bloc.
Thème : regler/pipe.pipeline

## hyperparamètre
Définition : Réglage d'un modèle, choisi par l'analyste avant l'apprentissage, comme la profondeur maximale d'un arbre.
Thème : regler/pipe.grille

## recherche sur grille
Définition : Méthode qui essaie toutes les combinaisons d'une liste de valeurs de réglages, chacune évaluée par [[validation croisée]].
Thème : regler/pipe.grille

## recherche aléatoire
Définition : Méthode qui tire au sort un nombre fixé de combinaisons de réglages dans des plages de valeurs.
Thème : regler/pipe.aleatoire

## forêt aléatoire
Définition : Ensemble de centaines d'[[arbre de décision|arbres de décision]], chacun construit sur un échantillon différent, qui votent pour la réponse finale.
Thème : ensembles/ens.foret

## boosting
Définition : Méthode qui construit des petits arbres l'un après l'autre, chacun corrigeant les erreurs de l'ensemble des précédents.
Thème : ensembles/ens.boosting

## taux d'apprentissage
Définition : Taille de la correction ajoutée à chaque étape du [[boosting]] : plus il est faible, plus il faut d'arbres.
Thème : ensembles/ens.boosting

## XGBoost
Définition : Implémentation très rapide et très utilisée du [[boosting]].
Thème : ensembles/ens.boosting

## valeur p
Définition : Probabilité d'observer un écart au moins aussi grand par pur hasard si les deux groupes comparés étaient en réalité identiques.
Thème : conclure/metier.significatif

## significatif
Définition : Se dit d'un écart dont la [[valeur p]] est très petite, en général sous 5 % : le hasard l'explique mal.
Thème : conclure/metier.significatif

## apprentissage non supervisé
Définition : Apprentissage sans réponse fournie : on cherche une structure dans les données, comme des groupes, sans [[cible]] à prévoir.
Thème : groupes

## k-moyennes
Définition : Méthode de regroupement qui place k centres, rattache chaque ligne au plus proche, puis déplace chaque centre au milieu de son groupe, jusqu'à stabilité.
Thème : groupes/ns.kmeans

## score de silhouette
Définition : Nombre entre moins un et un qui mesure à quel point chaque ligne est bien rangée dans son groupe, par rapport au groupe voisin.
Thème : groupes/ns.silhouette

## dendrogramme
Définition : Arbre renversé qui montre les fusions successives des groupes, la hauteur des branches mesurant la distance de fusion.
Thème : groupes/ns.cah

## DBSCAN
Définition : Méthode de regroupement qui cherche des zones denses de forme libre et met de côté les points isolés, étiquetés comme du bruit.
Thème : groupes/ns.dbscan

## segmentation
Définition : Description de chaque groupe par ses [[caractéristique|caractéristiques]] moyennes et sa taille, avec un nom que le client comprend.
Thème : groupes/ns.segmentation

## analyse en composantes principales
Définition : Méthode qui résume beaucoup de colonnes en quelques axes, les [[composante|composantes]], classés par la part de variation qu'ils portent.
Thème : simplifier/ns.acp

## composante
Définition : Un des axes trouvés par l'[[analyse en composantes principales]], mélange pondéré des colonnes d'origine.
Thème : simplifier/ns.acp

## t-SNE
Définition : Méthode qui dessine une carte à deux dimensions où les lignes voisines restent proches, pour voir des paquets.
Thème : simplifier/ns.tsne

## anomalie
Définition : Ligne qui ne ressemble pas aux autres : une fraude, une panne ou une erreur de saisie.
Thème : simplifier/ns.anomalies

## forêt d'isolement
Définition : Méthode qui repère les [[anomalie|anomalies]] : une ligne inhabituelle est isolée en peu de coupures au hasard.
Thème : simplifier/ns.anomalies

## joblib
Définition : Bibliothèque Python qui enregistre un objet, comme un modèle entraîné, dans un fichier et le recharge.
Thème : service/pipe.sauvegarde

## dérive
Définition : Changement des données de production par rapport à celles qui ont servi à l'entraînement.
Analogie : C'est un bateau qui s'écarte peu à peu de son cap sans que personne ne touche à la barre.
Thème : service/prod.ks

## Kolmogorov-Smirnov
Définition : Test qui compare deux distributions et mesure leur écart maximal, entre zéro et un.
Thème : service/prod.ks

## PSI
Définition : Indice de stabilité de population : un nombre qui résume le changement d'une colonne entre une référence et un nouveau lot, sous 0,1 rien à signaler.
Thème : service/prod.psi

## série temporelle
Définition : Suite de valeurs mesurées à intervalles réguliers, comme des ventes quotidiennes.
Thème : temps/ts.serie

## tendance
Définition : Évolution lente du niveau d'une série, à la hausse ou à la baisse.
Thème : temps/ts.decomposition

## saison
Définition : Motif qui se répète à période fixe dans une série, par exemple chaque semaine.
Thème : temps/ts.decomposition

## stationnaire
Définition : Se dit d'une série dont le niveau moyen et la dispersion ne changent pas avec le temps.
Thème : temps/ts.stationnarite

## Dickey-Fuller
Définition : Test statistique qui vérifie si une série est [[stationnaire]].
Thème : temps/ts.stationnarite

## différenciation
Définition : Remplacement de chaque valeur d'une série par sa différence avec la précédente, ce qui retire la [[tendance]].
Thème : temps/ts.stationnarite

## ARIMA
Définition : Modèle de série qui prévoit une valeur d'après ses valeurs passées et ses erreurs passées.
Thème : temps/ts.arima

## SARIMA
Définition : Extension d'[[ARIMA]] qui tient aussi compte de la [[saison]].
Thème : temps/ts.arima

## filtrage collaboratif
Définition : Méthode de recommandation fondée sur l'idée que des gens qui ont aimé les mêmes éléments aiment sans doute les mêmes autres.
Thème : recommander/rc.collaboratif

## similarité cosinus
Définition : Nombre qui mesure à quel point deux lignes de notes vont dans le même sens : un pour des goûts identiques, zéro pour des goûts sans lien.
Thème : recommander/rc.collaboratif

## factorisation matricielle
Définition : Méthode qui résume une grille de notes par quelques facteurs cachés, un pour chaque utilisateur et un pour chaque élément.
Thème : recommander/rc.factorisation

## gain cumulé normalisé
Définition : Mesure de qualité d'une liste de recommandations qui récompense davantage les bons éléments placés en tête.
Thème : recommander/rc.metriques
