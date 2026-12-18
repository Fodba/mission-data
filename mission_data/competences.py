"""Catalogue des compétences travaillées, reliées aux cours du dossier DevIA/ML.

`cours` : (fichier du notebook, section). Le brief est cité comme « brief ».
"""
from __future__ import annotations

import os
from pathlib import Path

DOSSIER_ML = Path(os.environ.get("MISSION_DATA_COURS", Path.home() / "Documents" / "DevIA" / "ML"))
NB = {
    "001": "notebooksLM/001_numpy_fundamentals.ipynb",
    "002": "notebooksLM/002_course_pandas.ipynb",
    "003": "notebooksLM/003_data_analysis_visualization.ipynb",
    "004": "notebooksLM/004_data_preparation.ipynb",
    "005": "notebooksLM/005_classification.ipynb",
    "006": "notebooksLM/006_regression_lineaire.ipynb",
    "007": "notebooksLM/007_ml_advanced_techniques.ipynb",
    "008": "notebooksLM/008_ensemble_methods_xgboost.ipynb",
    "009": "notebooksLM/009_evidently_drift_detection.ipynb",
    "010": "notebooksLM/010_unsupervised_learning.ipynb",
    "011": "notebooksLM/011_model_monitoring_prod.ipynb",
    "012": "notebooksLM/012_series_temporelles.ipynb",
    "013": "notebooksLM/013_systemes_recommandation.ipynb",
    "brief": "Brief Métier _ Prédiction des charges d’assurance.pdf",
}

DOMAINES = [
    ("numpy", "NumPy", "Calcul vectorisé sur des tableaux"),
    ("pandas", "Pandas", "Lire, nettoyer, filtrer, agréger"),
    ("eda", "Exploration et visualisation", "Comprendre les données et le montrer"),
    ("prep", "Préparation des données", "Rendre les données utilisables par un modèle"),
    ("reg", "Régression", "Prédire une valeur numérique"),
    ("clf", "Classification", "Prédire une catégorie"),
    ("pipe", "Pipeline et optimisation", "Évaluer proprement et régler un modèle"),
    ("ens", "Méthodes d'ensemble", "Forêts aléatoires et boosting"),
    ("metier", "Communication métier", "Conclure, recommander, assumer les limites"),
    ("nonsup", "Non supervisé", "Regrouper, réduire, repérer l'inhabituel"),
    ("prod", "Production et surveillance", "Détecter la dérive, réentraîner, versionner"),
    ("temps", "Séries temporelles", "Décomposer et prévoir dans le temps"),
    ("reco", "Recommandation", "Suggérer les bons éléments à chacun"),
]

# id : (domaine, libellé, notebook, section)
_C = [
    ("np.tableaux", "numpy", "Créer et convertir des tableaux, dtypes", "001", "1. Les Arrays NumPy"),
    ("np.masques", "numpy", "Indexation booléenne et filtres", "001", "2. Indexation booléenne"),
    ("np.vectorisation", "numpy", "Opérations vectorisées, sans boucle", "001", "3. Opérations vectorisées"),
    ("np.axes", "numpy", "Statistiques par axe", "001", "5. Opérations par axe"),
    ("np.broadcasting", "numpy", "Broadcasting", "001", "6. Broadcasting"),
    ("np.algebre", "numpy", "Algèbre linéaire (produit matriciel, systèmes)", "001", "7. Algèbre linéaire"),
    ("np.simulation", "numpy", "Simulation et rééchantillonnage", "001", "Exercice 3 : Monte Carlo"),
    ("pd.lecture", "pandas", "Lire un CSV (séparateur, décimale, encodage)", "002", "9.1 Import de données"),
    ("pd.apercu", "pandas", "Aperçu, info, types", "002", "3. Exploration des données"),
    ("pd.selection", "pandas", "Sélection loc / iloc et filtres", "002", "4. Sélection et filtrage"),
    ("pd.manquants", "pandas", "Repérer les valeurs manquantes", "002", "5.2 Valeurs manquantes"),
    ("pd.doublons", "pandas", "Doublons", "002", "5.1 Gestion des doublons"),
    ("pd.types", "pandas", "Conversion de types", "002", "5.3 Conversion de types"),
    ("pd.textes", "pandas", "Nettoyer des chaînes de caractères", "002", "5.4 Nettoyage de chaînes"),
    ("pd.groupby", "pandas", "Regrouper et agréger (groupby)", "002", "6.3 groupby"),
    ("pd.pivot", "pandas", "Tableaux croisés (pivot_table)", "002", "8.2 Tableaux croisés"),
    ("pd.fusion", "pandas", "Fusionner des tables (merge)", "002", "8.1 Fusion de DataFrames"),
    ("pd.export", "pandas", "Exporter (CSV, JSON)", "002", "9.2 Export"),
    ("eda.descriptif", "eda", "Statistiques descriptives, asymétrie", "003", "3.1 Analyse univariée"),
    ("eda.correlations", "eda", "Corrélations", "003", "Comprendre les matrices de corrélation"),
    ("eda.aberrants", "eda", "Valeurs aberrantes (règle IQR)", "004", "3. Méthode IQR"),
    ("eda.graph_univarie", "eda", "Graphiques de distribution", "003", "4.1 Graphiques univariés"),
    ("eda.graph_bivarie", "eda", "Graphiques de relation", "003", "4.2 Graphiques bivariés"),
    ("eda.storytelling", "eda", "Titres, axes, lisibilité", "003", "8. Storytelling et UX"),
    ("eda.constats", "eda", "Constats métier argumentés", "brief", "Semaine 1 : hypothèses et insights"),
    ("prep.roles", "prep", "Choisir les variables, écarter identifiants et fuites", "004", "7. Sélection des features"),
    ("prep.decoupage", "prep", "Découpage train / test reproductible", "005", "Division Train/Test"),
    ("prep.imputation", "prep", "Imputer sans fuite", "004", "2. Valeurs manquantes"),
    ("prep.encodage", "prep", "Encodage one-hot", "004", "5. Encodage"),
    ("prep.echelle", "prep", "Standardisation", "004", "6. Normalisation et standardisation"),
    ("prep.features", "prep", "Créer des variables (interactions, carrés)", "004", "4. Feature engineering"),
    ("reg.metriques", "reg", "MAE, RMSE, R²", "006", "Métriques d'évaluation"),
    ("reg.simple", "reg", "Régression linéaire simple", "006", "1. Régression simple"),
    ("reg.multiple", "reg", "Régression linéaire multiple", "006", "2. Régression multiple"),
    ("reg.coefficients", "reg", "Interpréter les coefficients", "006", "2. Régression multiple"),
    ("reg.residus", "reg", "Analyse des résidus", "006", "Analyse des résidus"),
    ("reg.regularisation", "reg", "Ridge, Lasso, ElasticNet", "006", "4. Régularisation"),
    ("reg.polynome", "reg", "Régression polynomiale", "006", "5. Régression polynomiale"),
    ("reg.multicolinearite", "reg", "Multicolinéarité (VIF)", "006", "6. Multicolinéarité"),
    ("reg.hypotheses", "reg", "Vérifier les hypothèses (hétéroscédasticité)", "brief", "Semaine 3 bonus"),
    ("clf.logistique", "clf", "Régression logistique", "005", "Algorithme 1 : Régression logistique"),
    ("clf.metriques", "clf", "Exactitude, précision, rappel, F1", "005", "Métriques détaillées"),
    ("clf.confusion", "clf", "Matrice de confusion", "005", "Matrice de confusion"),
    ("clf.arbres", "clf", "Arbre de décision", "005", "Algorithme 2 : Arbre de décision"),
    ("clf.desequilibre", "clf", "Classes déséquilibrées (poids, SMOTE)", "007", "4. Données déséquilibrées"),
    ("clf.roc", "clf", "Courbes ROC et précision-rappel, seuil", "007", "Métriques adaptées : ROC-AUC"),
    ("pipe.baseline", "pipe", "Modèle naïf de référence", "brief", "Semaine 3 : comparatif"),
    ("pipe.surapprentissage", "pipe", "Surapprentissage (écart train / test)", "007", "5.1 Overfitting"),
    ("pipe.pipeline", "pipe", "Pipeline et ColumnTransformer", "007", "1. Pipelines"),
    ("pipe.fuite", "pipe", "Fuite de données", "007", "1. Pipeline avec validation croisée"),
    ("pipe.cv", "pipe", "Validation croisée", "007", "5.4 Validation croisée"),
    ("pipe.grille", "pipe", "GridSearchCV", "007", "3. Grid Search"),
    ("pipe.aleatoire", "pipe", "RandomizedSearchCV", "007", "3. Random Search"),
    ("pipe.selection", "pipe", "Sélection de variables (SelectKBest)", "007", "2. Sélection de features"),
    ("pipe.importance", "pipe", "Importance par permutation", "brief", "Semaine 3 : interprétabilité"),
    ("pipe.sauvegarde", "pipe", "Sauvegarde joblib et métadonnées", "007", "6. Sauvegarde"),
    ("pipe.api", "pipe", "Fonction de prédiction réutilisable", "007", "Fonction de prédiction pour une API"),
    ("pipe.suivi", "pipe", "Suivi des expériences", "007", "7.2 MLflow"),
    ("ens.foret", "ens", "Forêt aléatoire", "008", "1. Random Forest"),
    ("ens.boosting", "ens", "Gradient boosting (XGBoost, LightGBM)", "008", "2. XGBoost"),
    ("metier.significatif", "metier", "Distinguer un gain réel du bruit", "brief", "Semaine 3 : justification"),
    ("metier.recommandation", "metier", "Recommandation finale", "brief", "Semaine 3 : comparatif final"),
    ("metier.limites", "metier", "Limites et risques", "brief", "Présentation #3"),
    ("metier.vulgarisation", "metier", "Expliquer à un public métier", "brief", "Communication"),
    ("ns.kmeans", "nonsup", "K-Means et méthode du coude", "010", "1. Clustering par partitionnement : K-Means"),
    ("ns.silhouette", "nonsup", "Évaluer des clusters (silhouette)", "010", "2.1. Le score de silhouette"),
    ("ns.cah", "nonsup", "Clustering hiérarchique (CAH)", "010", "3. Clustering hiérarchique : CAH"),
    ("ns.dbscan", "nonsup", "DBSCAN et courbe des k-distances", "010", "4. Clustering par densité : DBSCAN"),
    ("ns.acp", "nonsup", "ACP et variance expliquée", "010", "5. Réduction de dimensionnalité : PCA"),
    ("ns.tsne", "nonsup", "t-SNE et comparaison avec l'ACP", "010", "6. Réduction de dimensionnalité : t-SNE"),
    ("ns.anomalies", "nonsup", "Détection d'anomalies (Isolation Forest, LOF)", "010", "7. Détection d'anomalies"),
    ("ns.segmentation", "nonsup", "Interpréter des segments pour le métier", "010", "8. Cas pratique : segmentation"),
    ("prod.qualite", "prod", "Qualité d'un nouveau lot de données", "009", "3. Rapport de qualité des données"),
    ("prod.ks", "prod", "Dérive des variables (test de Kolmogorov-Smirnov)", "011", "3.3 Détection de dérive statistique"),
    ("prod.psi", "prod", "Indice de stabilité de population (PSI)", "009", "4. Rapport de dérive des données"),
    ("prod.prediction", "prod", "Dérive des prédictions et dégradation du modèle", "009", "5bis. Prediction drift"),
    ("prod.tests", "prod", "Tests automatiques à seuils sur un lot", "009", "7. Test Suites : monitoring automatisé"),
    ("prod.reentrainement", "prod", "Réentraîner et promouvoir un modèle", "011", "3.4 Réentraînement automatique et promotion"),
    ("prod.boucle", "prod", "La boucle MLOps (registre, versions de données)", "011", "5. Récapitulatif : la boucle MLOps"),
    ("ts.serie", "temps", "Construire une série régulière (index temporel, resample)", "012", "1.2. Génération d'une série"),
    ("ts.decomposition", "temps", "Tendance et saisonnalité (décomposition)", "012", "1.3. Décomposition classique"),
    ("ts.stationnarite", "temps", "Stationnarité, test ADF, différenciation", "012", "2. Stationnarité et test ADF"),
    ("ts.reference", "temps", "Découpage temporel et prévisions naïves", "012", "3.2. Découpage temporel et modèles de référence"),
    ("ts.arima", "temps", "Modèles ARIMA et SARIMA", "012", "3. Modèles ARIMA et SARIMA"),
    ("ts.retards", "temps", "Variables de retard et machine learning", "012", "5.1. Transformer la série en problème supervisé"),
    ("ts.validation", "temps", "Validation temporelle (TimeSeriesSplit) et fuites", "012", "5.3. Validation temporelle"),
    ("rc.matrice", "reco", "Matrice utilisateurs × éléments", "013", "1.1. La matrice utilisateurs-éléments"),
    ("rc.metriques", "reco", "precision@k, recall@k, NDCG@k", "013", "2.2. precision@k, recall@k et NDCG@k"),
    ("rc.popularite", "reco", "Modèle de référence : la popularité", "013", "1.4. Premiers modèles de référence"),
    ("rc.collaboratif", "reco", "Filtrage collaboratif (similarité cosinus)", "013", "3. Filtrage collaboratif"),
    ("rc.contenu", "reco", "Filtrage basé sur le contenu", "013", "4. Filtrage basé sur le contenu"),
    ("rc.factorisation", "reco", "Factorisation matricielle (SVD)", "013", "5. Factorisation matricielle"),
    ("rc.choix", "reco", "Choisir un système (démarrage à froid, production)", "013", "6. Cas pratique : comparer et choisir"),
]

COMPETENCES = {
    cid: {"id": cid, "domaine": dom, "libelle": lib, "notebook": nb, "section": sec, "fichier": NB[nb]}
    for cid, dom, lib, nb, sec in _C
}


def chemin_cours(cid: str) -> Path | None:
    c = COMPETENCES.get(cid)
    if not c:
        return None
    p = DOSSIER_ML / c["fichier"]
    return p if p.exists() else None
