# Spécification : cours dans le jeu (EF-15, T09)

Statut : proposition (cadrage autonome). Sources : décisions de Fef n° 5 et 6 (`configuration/projet.md`, notes de lancement). Décisions prises à la place de Fef : `docs/decisions-a-valider.md` (D-06 à D-08), ADR-0002.

## Résultat attendu

Depuis une compétence, une mission ou un exercice, le joueur ouvre la section de cours qui l'enseigne, dans le jeu, sans quitter son travail. Il peut aussi parcourir et chercher dans la bibliothèque des cours. Le jeu ne lit plus rien hors de son dossier.

## Règles

### Contenu

| Id | Règle |
|---|---|
| R-CO-01 | 14 cours, rédigés dans le projet (`mission_data/cours/`, un fichier par cours), identifiés par les clés actuelles de `competences.NB` : `001` à `013` et `brief`. Titres : NumPy, Pandas, Analyse et visualisation, Préparation des données, Classification, Régression linéaire, Techniques avancées, Méthodes d'ensemble, Dérive des données, Non supervisé, Surveillance en production, Séries temporelles, Recommandation, La mission (méthode du brief). |
| R-CO-02 | Sources permises, et elles seules : `cours/notebooksLM/001` à `013` pour les cours `001` à `013` ; pour `brief`, les fichiers à la racine de `cours/` (brief PDF, `guide_semaine3_comparatif.md`, présentations, notebooks de la racine). Interdits : `cours/brief-machine-learning/`, `cours/sessions-codex/`, `cours/coordination/`, tout dossier hors du projet. |
| R-CO-03 | **Une section par compétence** : chacune des 93 compétences de `competences.py` a exactement une section, d'ancre égale à son identifiant (ex. `reg.metriques`), dans le cours de son notebook actuel. Chaque cours commence par une section d'introduction (ancre `intro`, « Ce que vous saurez faire »). |
| R-CO-04 | Contenu d'une section, dans cet ordre : **L'idée** (2 à 4 phrases) ; **Quand s'en servir** ; **Le code** (au moins un bloc Python, sauf domaine « Communication métier ») ; **Le piège** (l'erreur fréquente, souvent celle que les missions repèrent). 350 mots au plus, code non compris. |
| R-CO-05 | **Adapté, pas recopié** : reformulé en français, pour le jeu (on parle de `df`, de la cible, du dossier client) ; code mis à jour pour les versions de `requirements.txt` ; aucune cellule de notebook recopiée telle quelle au-delà de 10 lignes. Chaque cours se termine par « Source : notebook {n°} « {titre d'origine} », adapté. » |
| R-CO-06 | Format : Markdown restreint (ADR-0002) : `#` titre, `##` section avec ancre explicite `{#id}`, paragraphes, listes, **gras**, *italique*, code en ligne, blocs ```` ```python ````, tableaux simples, encadrés `> À retenir :` et `> Piège :`. Interdits : HTML brut, images, liens externes, chemins de fichiers. |
| R-CO-07 | Formules en texte Unicode, pas de LaTeX (ex. « RMSE = √ moyenne((y − ŷ)²) »). |
| R-CO-08 | Le bloc « Dans le jeu » de chaque section (missions qui travaillent la compétence, exercice d'entraînement s'il existe) est **calculé** à partir des catalogues, jamais écrit dans le fichier de cours. |

### Accès et lecture

| Id | Règle |
|---|---|
| R-CO-10 | Bouton « Cours » sur : chaque compétence (écran Compétences), chaque compétence travaillée par une mission (panneau de la mission), le bilan d'un exercice (« Revoir le cours », R-EL-16). Il ouvre la section de la compétence. |
| R-CO-11 | Depuis une mission ou un exercice, le cours s'ouvre dans un **panneau latéral** sur la colonne de droite, sans quitter l'écran : carnet, cellules et noyau restent intacts. Le panneau se ferme par `Échap` ou sa croix. |
| R-CO-12 | Bibliothèque `#/cours` (accessible depuis l'accueil et la barre du haut, avec ou sans partie ouverte) : les 14 cours groupés par domaine, et une recherche qui filtre sur les titres de section et les libellés de compétence, sans tenir compte des accents ni de la casse. |
| R-CO-13 | Lecture pleine page `#/cours/{id}/{ancre}` : sommaire à gauche (section courante surlignée), texte au centre, bloc « Dans le jeu » à la fin de chaque section ; liens « section précédente / suivante ». |
| R-CO-14 | Blocs de code : coloration en lecture seule (CodeMirror embarqué) et bouton « Copier » (message M-CO-03). |
| R-CO-15 | Le jeu se joue sans cours : un cours absent ou illisible n'empêche aucune mission ; le bouton affiche M-CO-01. |
| R-CO-16 | Les blocs de code des cours sont écrits pour le bac à sable (R-NO-01) : aucun accès réseau (pas de téléchargement de jeu de données), écriture seulement par chemin relatif (dossier de travail, R-NO-06), `n_jobs` ≤ 2, aucun chargement d'objet sérialisé venu d'ailleurs. Un bloc qui sauvegarde un modèle montre `joblib.dump` dans le dossier de travail et rappelle de ne charger que ses propres fichiers. |

### Retraits

| Id | Règle |
|---|---|
| R-CO-20 | Supprimés : `POST /api/cours/{cid}`, l'ouverture par l'application par défaut (`os.startfile`, `xdg-open`, `open`), `DOSSIER_ML`, `chemin_cours` et la variable `MISSION_DATA_COURS`. |
| R-CO-21 | Les textes de l'interface qui parlent de « notebook ouvert dans votre application » et la section « Dossier des cours » du `README.md` sont remplacés (le `README.md` par Piloto). |
| R-CO-22 | Lecture seule : l'API des cours ne prend en entrée qu'un identifiant de cours de la liste R-CO-01 ; tout autre identifiant donne 404 (M-CO-02), sans accès disque construit à partir de l'entrée. Rendu échappé côté client : aucun HTML du fichier n'est interprété. Exigences de Securo applicables : `docs/securite/menaces.md` (`R-SEC-…`). |

## Messages

| Id | Texte |
|---|---|
| M-CO-01 | « Ce cours n'est pas disponible. Les missions restent jouables. » |
| M-CO-02 | « Cours introuvable. » |
| M-CO-03 | « Code copié. » |
| M-CO-04 | Recherche sans résultat : « Aucune section ne parle de « {texte} ». » |

## Données

- Catalogue des compétences : les champs `notebook`, `section`, `fichier` cèdent la place à `cours` (clé R-CO-01) et `ancre` (identifiant de la compétence) ; la provenance (notebook, section d'origine) reste affichée en petit sous le titre de la section.
- API proposée : liste des cours (id, titre, domaine, sections : ancre, titre, compétences) et contenu d'un cours (Markdown + métadonnées). Noms laissés à Codo.

## Acceptation

| Id | Critère |
|---|---|
| A-CO-01 | Test d'intégrité : 14 fichiers ; chaque compétence a une section unique, ancre = identifiant ; chaque cours a `intro` et une ligne « Source : » ; aucune balise HTML, aucun lien `http`, aucun chemin (`C:`, `/Users`, `DevIA`) ; R-CO-04 respecté (titres présents, ≤ 350 mots hors code). |
| A-CO-02 | Contrôle du code : `DevIA`, `MISSION_DATA_COURS`, `startfile`, `xdg-open` absents de `mission_data/` (R-CO-20). |
| A-CO-03 | Les blocs de code des cours `001` à `008` s'exécutent sans erreur, **dans le noyau confiné** (R-CO-16), sur `exemples/assurance.csv` chargé dans `df` (ceux qui en dépendent), ou portent la marque ```` ```python illustratif ```` quand ils ne sont pas exécutables tels quels. |
| A-CO-04 | Parcours navigateur : depuis une mission, ouvrir le cours d'une compétence en panneau latéral, fermer par `Échap`, le carnet est intact ; bibliothèque, recherche « fuite » qui trouve `pipe.fuite` ; captures. |
| A-CO-05 | Relecture de fond par Concepto de 3 cours tirés au hasard (exactitude, adaptation au jeu, R-CO-04, R-CO-05) avant merge. |
| A-CO-06 | Critère C-10 de `docs/criteres-comprehension.md` jugé sur captures. |
