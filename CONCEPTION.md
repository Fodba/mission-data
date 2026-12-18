# Mission Data : conception

## But

Un jeu pour s'entraîner aux compétences du **brief « Prédiction des charges d'assurance »** et des **notebooks de cours** du dossier `DevIA/ML`, **sur n'importe quel fichier CSV** et quel que soit le sujet.

Sources lues (2026-12-18) :
- `DevIA/ML/Brief Métier _ Prédiction des charges d'assurance.pdf` : 3 semaines (EDA ; préparation + baseline ; pipeline + optimisation), 3 soutenances.
- `DevIA/ML/notebooksLM/001` à `008` : NumPy, Pandas, analyse et visualisation, préparation, classification, régression linéaire, techniques avancées (pipeline, sélection, GridSearch, déséquilibre, évaluation, joblib, MLflow), ensembles (RF, XGBoost, LightGBM).
- `009` à `013` (dérive, non supervisé, monitoring, séries temporelles, recommandation) : chapitres d'extension, après le cœur.

## Principe de jeu

Le joueur est consultant junior « Dev Data IA » dans un cabinet. Il ouvre un **dossier client** (un CSV quelconque) et mène la mission en trois semaines, comme dans le brief.

1. **Cadrage** : il choisit la variable cible. Le jeu en déduit le type de tâche (régression ou classification) et propose une tâche annexe de l'autre type (ex. « charges au-dessus de la médiane » pour une cible numérique ; « tarif payé » pour une cible binaire), pour que toutes les compétences soient jouables sur tous les fichiers.
2. **Missions** : chaque mission est une demande du client ou du chef de projet, **générée à partir du fichier** (colonnes, types, valeurs réelles). Le joueur répond :
   - **en écrivant du Python** (pandas, NumPy, matplotlib, scikit-learn) dans un éditeur de cellule, exécuté dans un vrai noyau Python où `df` est déjà chargé. Il range sa réponse dans `reponse` (ou définit l'objet demandé : `pipeline`, une fonction…) ;
   - ou **par une décision** (choix d'encodage par colonne, constat métier vérifiable, choix du modèle final).
   Le jeu vérifie en recalculant lui-même la bonne réponse sur les données, puis explique l'écart.
3. **Soutenances** : en fin de semaine, un jury pose des questions construites **à partir des propres résultats du joueur** (sa MAE, ses plis, ses segments d'erreur…).
4. **Carte des compétences** : chaque compétence renvoie au notebook et à la section de cours qui l'enseignent ; la maîtrise monte avec les missions réussies, baisse avec les indices consommés.
5. **Entraînement libre** : exercices courts par compétence, tirés sur le fichier courant, pour retravailler un point faible.

### Rendre tout fichier jouable

- **Export « sale »** : la semaine 1 commence sur une version abîmée du fichier, produite avec une graine fixe (doublons, valeurs manquantes, nombres stockés en texte, espaces et casse incohérents dans les catégories). Ainsi les compétences de nettoyage s'exercent même sur un fichier propre. Le jeu le dit explicitement au joueur.
- **Pièges détectés** : colonnes identifiants, constantes, de forte cardinalité, dates, fuites de la cible (corrélation quasi parfaite). Ils deviennent des missions (« le client veut garder la colonne X : que répondez-vous ? »).

## Choix techniques

- **Serveur local Python** (FastAPI) : calculs réels avec pandas et scikit-learn, comme dans les cours.
- **Noyau d'exécution** : un processus Python séparé par partie, qui garde ses variables d'une cellule à l'autre (comme Jupyter), avec délai maximal et redémarrage. Sorties : texte, dernière expression, tableaux, figures matplotlib.
- **Interface** : page web locale, sans étape de compilation, en français. Éditeur de code CodeMirror (embarqué localement, pas de CDN), graphiques maison en SVG pour l'aperçu des données.
- **Sauvegardes** : dossier `sauvegardes/` du projet (ignoré par git), une partie par fichier.
- **Lancement** : `lancer.bat` (ou `python -m mission_data`), ouvre le navigateur.

## Hors périmètre de la première version

- Comptes multiples, mode en ligne.
- Correction automatique de texte libre : les constats et la recommandation se construisent par éléments vérifiables, pas en prose libre.
