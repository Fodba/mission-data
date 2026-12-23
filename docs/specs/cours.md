# Spécification : les cours du jeu (EF-15, T09)

Statut : révisée après le refus de D-06 et D-07 par Fef (chat, 2026-12-21) : « un "notebook" (version du jeu) repris et adapté par notion/thème […]. Le jeu s'adresse à un public qui n'est pas forcément développeur. » Sources permises : tout `cours/` (Fef, 19:25). Format : ADR-0002. Décisions prises ici : D-17 à D-19 (`docs/decisions-a-valider.md`).

## Résultat attendu

Un **cours** est un notebook du jeu sur un **thème** (une notion du métier, pas un notebook d'origine) : texte, code commenté, sortie de ce code et figures, dans l'ordre où on les lit. Un lecteur qui n'a jamais programmé comprend l'idée sans lire le code, puis voit sur un exemple ce que fait le code et comment lire son résultat. Chaque compétence du jeu renvoie à sa section ; chaque section renvoie aux missions et aux exercices qui la travaillent.

## Règles

### Thèmes

| Id | Règle |
|---|---|
| R-CO-01 | **20 cours**, un par thème, dans `mission_data/cours/<id>.md`, dans l'ordre de la mission. Chaque compétence de `competences.py` est dans **un seul** thème (table ci-dessous ; total 93). |
| R-CO-02 | La bibliothèque groupe les thèmes en 6 étapes : **Comprendre** (T01), **Explorer** (T02 à T08), **Préparer** (T09), **Modéliser** (T10 à T14), **Conclure** (T15), **Aller plus loin** (T16 à T20). |
| R-CO-03 | Sources : tout `cours/` (notebooks `notebooksLM/001` à `013`, notebooks et présentations de la racine, brief PDF, `guide_semaine3_comparatif.md`, `brief-machine-learning/`, diapositives de `Pipeline et optimisation des modèles/`). Rien hors du projet. Les journaux `sessions-codex/` et `coordination/` ne sont pas du contenu de cours. Chaque cours finit par « Sources » : fichiers utilisés, nommés sans chemin absolu (`R-SEC-14`), avec la mention « adapté pour Mission Data ». |

| Id | Thème (titre affiché) | Compétences | Sources principales |
|---|---|---|---|
| T01 `mission` | Comprendre la demande du client | prep.roles | brief PDF, `brief_assurance1.ipynb`, Présentation 1, `brief-machine-learning/README.md` |
| T02 `lire` | Ouvrir et parcourir un tableau | pd.lecture, pd.apercu, pd.selection | 002, `01_exploration_structure.ipynb` |
| T03 `calculer` | Calculer sur des colonnes entières | np.tableaux, np.masques, np.vectorisation, np.axes, np.broadcasting, np.algebre, np.simulation | 001, `001_numpy_fundamentals_exos.ipynb` |
| T04 `nettoyer` | Réparer un fichier abîmé | pd.manquants, pd.doublons, pd.types, pd.textes | 002, 004, Présentation 2 et son discours |
| T05 `resumer` | Résumer, croiser, assembler | pd.groupby, pd.pivot, pd.fusion, pd.export | 002 |
| T06 `decrire` | Décrire une colonne | eda.descriptif, eda.aberrants, eda.graph_univarie | 003, Présentation 1, `brief-machine-learning/01_EDA_insurance.ipynb` |
| T07 `liens` | Chercher des liens entre colonnes | eda.correlations, eda.graph_bivarie | 003, Présentation 1 |
| T08 `raconter` | Raconter ce que disent les données | eda.storytelling, eda.constats, metier.vulgarisation | 003, Présentation 1 |
| T09 `preparer` | Préparer les données pour un modèle | prep.imputation, prep.encodage, prep.echelle, prep.features | 004, Présentation 2, `brief-machine-learning/02_Preparation_donnees.ipynb`, `preprocessing.py` |
| T10 `evaluer` | Juger un modèle honnêtement | prep.decoupage, pipe.baseline, pipe.surapprentissage, pipe.cv, pipe.fuite | 007, `02c_Regression_lineaire.ipynb`, `brief-machine-learning/02c_…`, `04_…`, Présentation 3 |
| T11 `nombre` | Prédire un nombre (régression) | reg.metriques, reg.simple, reg.multiple, reg.coefficients, reg.residus, reg.regularisation, reg.polynome, reg.multicolinearite, reg.hypotheses | 006, Présentation 2 régression, `brief-machine-learning/05_Residus_et_importance.ipynb` |
| T12 `categorie` | Prédire une catégorie (classification) | clf.logistique, clf.metriques, clf.confusion, clf.arbres, clf.desequilibre, clf.roc | 005 |
| T13 `regler` | Assembler et régler un modèle | pipe.pipeline, pipe.grille, pipe.aleatoire, pipe.selection, pipe.importance | 007, Présentation 3, diapositives et `notes_slides_2-6.md`, `guide_semaine3_comparatif.md` |
| T14 `ensembles` | Faire travailler plusieurs modèles ensemble | ens.foret, ens.boosting | 008 |
| T15 `conclure` | Conclure pour le client | metier.significatif, metier.recommandation, metier.limites | `guide_semaine3_comparatif.md`, `RAPPORT_semaine3.md`, brief PDF |
| T16 `groupes` | Trouver des groupes | ns.kmeans, ns.silhouette, ns.cah, ns.dbscan, ns.segmentation | 010 |
| T17 `simplifier` | Simplifier et repérer l'inhabituel | ns.acp, ns.tsne, ns.anomalies | 010 |
| T18 `service` | Mettre un modèle en service et le surveiller | pipe.sauvegarde, pipe.api, pipe.suivi, prod.qualite, prod.ks, prod.psi, prod.prediction, prod.tests, prod.reentrainement, prod.boucle | 009, 011, `brief-machine-learning/` (`train_model.py`, `predict.py`, `app_prediction.py`, `track_mlflow.py`) |
| T19 `temps` | Prévoir dans le temps | ts.serie, ts.decomposition, ts.stationnarite, ts.reference, ts.arima, ts.retards, ts.validation | 012 |
| T20 `recommander` | Recommander | rc.matrice, rc.metriques, rc.popularite, rc.collaboratif, rc.contenu, rc.factorisation, rc.choix | 013 |

Comptes : 1+3+7+4+4+3+2+3+4+5+9+6+5+2+3+5+3+10+7+7 = 93.

### Contenu d'un cours

| Id | Règle |
|---|---|
| R-CO-04 | **Ouverture du thème** (ancre `intro`) : « De quoi parle ce cours » (2 à 4 phrases, situation du métier, le dossier client du cabinet, `docs/specs/scenario-intro.md`) ; « Ce que vous saurez faire » (une ligne par compétence) ; « À lire avant » (thèmes prérequis, liens internes) ; « Dans le jeu » calculé (R-CO-09). |
| R-CO-05 | **Une section par compétence**, ancre = identifiant (`pd.manquants`), titre en langage courant (« Repérer et traiter les cases vides »), dans cet ordre : **L'essentiel** (sans code : l'idée, une analogie de la vie courante, pourquoi le client s'y intéresse ; 60 à 150 mots) ; **En pratique** (une à quatre cellules de code, chacune suivie de sa sortie, puis « Comment lire ce résultat » qui commente les chiffres affichés) ; **Le piège** (l'erreur fréquente, celle que les missions repèrent, et le message que le joueur verra s'il la commet) ; **À retenir** (1 à 3 puces). 450 mots au plus hors code et sorties. |
| R-CO-06 | **Code pour un débutant** : cellule de 12 lignes au plus ; chaque ligne non évidente commentée en français au-dessus (`# on garde les lignes où l'âge est connu`) ; noms de variables en français quand ils sont créés dans le cours (`moyenne_charges`) ; une seule notion nouvelle par cellule ; `df` désigne le tableau de l'exemple, comme dans le jeu. Versions de `requirements.txt`. |
| R-CO-07 | **Vocabulaire** : tout terme technique (Python, statistique ou ML) est défini dans le **lexique du joueur** (`mission_data/cours/lexique.md` : terme, définition en une ou deux phrases sans autre jargon, analogie si utile, thème où il est expliqué). Il est marqué `[[terme]]` à sa première occurrence dans chaque section ; le jeu l'affiche souligné en pointillé avec la définition en infobulle et un lien vers le lexique. Les termes anglais d'usage (`DataFrame`, *overfitting*) sont donnés une fois, après le terme français. |
| R-CO-08 | **Adapté, pas recopié** : reformulé pour le jeu (le cabinet, le dossier client, la cible) ; aucune cellule d'origine reprise telle quelle au-delà de 10 lignes ; exemples sur les données du jeu (R-CO-12). |
| R-CO-09 | Le bloc « Dans le jeu » (missions qui travaillent la compétence, exercice d'entraînement s'il existe, maîtrise dans la partie ouverte) est **calculé** à partir des catalogues, jamais écrit dans le fichier de cours. |
| R-CO-10 | Formules : en texte Unicode et toujours précédées de leur traduction en mots (« l'erreur moyenne, sans signe : MAE = moyenne(|y − ŷ|) »). Pas de LaTeX. |

### Cellules, sorties et figures

| Id | Règle |
|---|---|
| R-CO-11 | Les cellules d'un cours s'enchaînent comme dans un notebook : les variables d'une cellule servent aux suivantes, du début à la fin du cours. Une cellule non exécutable telle quelle (API, extrait de fichier, code qui suppose un serveur) porte la marque `python illustratif` et n'a pas de sortie. |
| R-CO-12 | Données des exemples : les fichiers de `exemples/` (fil rouge : `assurance.csv` ; `titanic.csv` pour la classification ; `ventes.csv` pour le temps) ou de petits tableaux construits dans la cellule (recommandation, dérive simulée, graine fixe). Aucun téléchargement, aucun réseau. |
| R-CO-13 | **Sorties pré-calculées** (D-17) : l'outil `outils/cours/generer.py` exécute toutes les cellules d'un cours dans un **noyau confiné** (R-NO-01), dans l'ordre, et enregistre chaque sortie au format d'échange (R-NO-10 : texte, tableau en données, figure PNG vérifiée) dans `mission_data/cours/sorties/<id>.json` (+ `sorties/<id>/<cellule>.png`), avec l'empreinte du code de la cellule. Une cellule dont l'empreinte ne correspond plus a une **sortie périmée** : test rouge. Le jeu n'exécute rien à la lecture ; la sortie s'affiche avec le même rendu que dans les missions (`graphisme/charte-sorties.md`), sauf la taille des figures (R-CO-23). |
| R-CO-14 | **Schémas** (découpage apprentissage / test, validation croisée, pipeline, arbre…) : images PNG dessinées par Grapho dans `mission_data/cours/figures/`, insérées par `![texte alternatif](nom.png)` ; texte alternatif obligatoire. Une diapositive de `cours/` peut être reprise si Grapho la juge lisible et conforme à la charte ; sa source est citée. **Conditions de Securo** (`R-SEC-14`, révisée T11 bis) : PNG seulement, pas de SVG ; nom conforme à `^[a-z0-9][a-z0-9-]*\.png$` (sinon pas d'image : le texte alternatif s'affiche à sa place) ; élément image construit par le DOM, `src` = `/static/cours/figures/<nom>` ou `/static/cours/sorties/<id>/<nom>`, texte alternatif par propriété ; aucun bloc de texte dans le PNG (`tEXt`, `iTXt`, `zTXt`) ni `eXIf`, sauf `Software` ; aucune image ne montre de chemin, de nom de compte ni de machine (jugement de Grapho, à vérifier en particulier sur les diapositives reprises). |
| R-CO-15 | Blocs de code : coloration en lecture seule (CodeMirror embarqué), bouton « Copier » (M-CO-03, code du cours tel quel) et, si une mission est ouverte, « Copier dans mon carnet » : ajoute une cellule à la fin du carnet, sans l'exécuter. **Substitution (T31)** : chaque fichier d'exemple lu par le cours, `"assurance.csv"`, `"titanic.csv"`, `"ventes.csv"` (guillemets simples ou doubles, R-CO-12), devient `CHEMIN`, le fichier du dossier client de la mission (version abîmée) ; un fichier que le cours écrit puis relit (`"fumeurs.csv"`) reste tel quel. Cellule ajoutée, dans l'ordre : (1) `# Exemple du cours « {thème} » : adaptez les noms de colonnes à votre fichier` ; (2) si au moins un fichier est remplacé : `# « assurance.csv » (fichier du cours) est remplacé par CHEMIN, le fichier de votre mission` (plusieurs : `« a » et « b » (fichiers du cours) sont remplacés par …`) ; (3) si au moins un nom est affecté par une lecture remplacée (ligne `nom = pd.read_csv(CHEMIN…`, même indentée ; une lecture sans affectation, `print(pd.read_csv(CHEMIN))`, ne compte pas ; `"fumeurs.csv"` non remplacé ne compte pas) : **une seule ligne** qui cite tous ces noms, dans l'ordre d'apparition, sans doublon, joints par « et » comme en (2) : `# Attention : exécutée, cette cellule remplace « df » par le fichier de votre mission tel qu'il est, avant nettoyage.` (plusieurs : `… remplace « t » et « v » par …`) ; (4) le code ainsi modifié. Seuls des commentaires s'ajoutent. Confirmation : M-CO-05 a (fichier remplacé, 6 s) ou M-CO-05 b (aucun fichier lu, 4,2 s). Hors mission (bibliothèque) : pas de bouton. Entraînement libre : quand il aura un panneau de cours, même règle si son noyau définit `CHEMIN`, sinon copie sans substitution (M-CO-05 b). |
| R-CO-16 | Les cellules respectent le bac à sable : aucun accès réseau, aucun lancement de programme (`subprocess`, `os.system`, `multiprocessing` : R-NO-09), écriture seulement par chemin relatif (R-NO-06), `n_jobs` permis (calcul par fils, R-NO-09), aucun chargement d'objet sérialisé venu d'ailleurs ; une cellule qui sauvegarde un modèle montre `joblib.dump` dans le dossier de travail et rappelle de ne charger que ses propres fichiers. |

### Accès et lecture

| Id | Règle |
|---|---|
| R-CO-20 | Bouton « Cours » sur chaque compétence (écran Compétences), chaque compétence d'une mission (panneau de la mission), le bilan d'un exercice (« Revoir le cours », R-EL-16), un message d'erreur qui cite une notion (`docs/specs/erreurs-expliquees.md`). Il ouvre le thème à la section de la compétence. |
| R-CO-21 | Depuis une mission ou un exercice : **panneau latéral** sur la colonne de droite (D-08, validée), carnet et noyau intacts ; fermeture par `Échap` ou la croix ; bouton « Ouvrir en grand » vers la lecture pleine page. **Fenêtre de 960 px de large ou moins** (énoncé et panneau ne tiennent plus côte à côte) : le panneau devient une vue distincte, sur toute la fenêtre sous la barre du haut, et le bouton « ← Retour à la mission » remplace la croix ; `Échap` ferme toujours ; carnet, noyau et adresse restent intacts. À la fermeture, quelle que soit la largeur, le focus revient à l'élément qui a ouvert le cours (T30). |
| R-CO-22 | Bibliothèque `#/cours` (accueil et barre du haut, avec ou sans partie) : les 6 étapes et leurs thèmes (titre, une phrase, nombre de compétences, maîtrise moyenne si une partie est ouverte) ; recherche sur les titres de thème et de section, les libellés de compétence et les termes du lexique, sans tenir compte des accents ni de la casse ; accès au lexique. |
| R-CO-23 | Lecture pleine page `#/cours/{id}/{ancre}` : sommaire à gauche (« Tous les cours », sections, section courante surlignée), notebook au centre (texte, cellules, sorties ; une figure y prend la largeur de la colonne, sans dépasser sa taille naturelle ni la hauteur utile de la fenêtre), « Dans le jeu » à la fin de chaque section ; liens « section précédente / suivante » et « thème suivant ». **Section courante** : celle que traverse la ligne de lecture (40 % de la hauteur de la fenêtre), recalculée à chaque défilement ; la section désignée par l'adresse ou par le sommaire reste marquée tant que la page n'a pas défilé. **Fenêtre de 900 px ou moins** : une colonne ; le sommaire devient une bande collante sous la barre du haut, avec « Tous les cours » et un bouton « Sections » qui porte le nom de la section courante et déplie la liste par-dessus le texte ; la liste se replie au choix d'une section, par un clic hors du sommaire ou par `Échap` (le focus revient au bouton) ; un titre de section atteint par le sommaire s'arrête sous la bande (T30). |
| R-CO-24 | Le jeu se joue sans cours : un cours absent, illisible ou à sortie manquante n'empêche aucune mission ; le bouton affiche M-CO-01 ; une sortie manquante affiche M-CO-06 à sa place. |
| R-CO-25 | Les cours se lisent sans noyau : sans partie, hors Windows, noyau arrêté. |

### Retraits et sécurité

| Id | Règle |
|---|---|
| R-CO-30 | Supprimés : `POST /api/cours/{cid}`, l'ouverture par l'application par défaut (`os.startfile`, `xdg-open`, `open`), `DOSSIER_ML`, `chemin_cours`, `MISSION_DATA_COURS` ; les textes « notebook ouvert dans votre application » ; la section « Dossier des cours » du `README.md` (Piloto). |
| R-CO-31 | API en lecture seule : un identifiant de thème de la liste R-CO-01 (sinon 404, M-CO-02), sans accès disque construit à partir de l'entrée ; images servies depuis `mission_data/cours/figures/` et `sorties/` seulement. Rendu échappé côté client : aucun HTML du fichier interprété (`R-SEC-14`, `R-SEC-23`). |

## Messages

| Id | Texte |
|---|---|
| M-CO-01 | « Ce cours n'est pas disponible. Les missions restent jouables. » |
| M-CO-02 | « Cours introuvable. » |
| M-CO-03 | « Code copié. » |
| M-CO-04 | « Aucune section ni aucun mot du lexique ne parle de « {texte} ». » |
| M-CO-05 a | « Exemple ajouté à la fin de votre carnet. Le fichier du cours y est remplacé par CHEMIN, le fichier de votre mission : adaptez les noms de colonnes avant de l'exécuter. » (R-CO-15, au moins un fichier remplacé) |
| M-CO-05 b | « Exemple ajouté à la fin de votre carnet. Il travaille sur les données du cours : adaptez les noms de colonnes avant de l'exécuter. » (R-CO-15, cellule qui ne lit aucun fichier : petit tableau construit dans la cellule) |
| M-CO-06 | « Résultat de cet exemple indisponible. » |

## Gabarit d'une section (pour la rédaction)

```
## Repérer et traiter les cases vides {#pd.manquants}
### L'essentiel
Un tableau réel a des trous : une [[valeur manquante]] est une case où personne n'a rien saisi. C'est comme un questionnaire rendu avec des questions sautées : […]
### En pratique
```python
# combien de cases vides dans chaque colonne ?
df.isna().sum()
```
Comment lire ce résultat : la colonne `bmi` a 12 cases vides sur 1 338 lignes, soit moins de 1 % […]
### Le piège
[…] Si vous l'oubliez, la mission vous dira « … » (voir `erreurs-expliquees.md`).
### À retenir
- […]
```

## Acceptation

| Id | Critère |
|---|---|
| A-CO-01 | Intégrité (test) : 20 fichiers ; chaque compétence a exactement une section, dans le thème de la table, ancre = identifiant ; chaque cours a `intro` et « Sources » ; chaque section a ses 4 titres (R-CO-05) et ≤ 450 mots hors code ; cellules ≤ 12 lignes ; aucune balise HTML, aucun lien `http`, aucun chemin (`C:`, `/Users`, `DevIA`) ; chaque image citée existe dans `figures/` ou `sorties/`, a un texte alternatif et un nom conforme à R-CO-14 ; aucun fichier `.svg` sous `mission_data/cours/` ; chaque PNG de `figures/` et `sorties/` a une signature PNG valide et aucun bloc `tEXt`, `iTXt`, `zTXt` ni `eXIf` hors `Software` (`R-SEC-14` c) ; aucune cellule n'appelle `subprocess`, `os.system`, `os.startfile` ni `multiprocessing`. |
| A-CO-02 | Lexique (test) : chaque `[[terme]]` existe dans le lexique ; chaque terme du lexique présent dans une section y est marqué à sa première occurrence ; aucune définition du lexique n'emploie un autre terme du lexique sans le marquer. |
| A-CO-03 | Sorties (test) : chaque cellule non illustrative a une sortie à empreinte à jour ; `outils/cours/generer.py` exécute les 20 cours sans erreur dans le noyau confiné ; au plus 10 % de cellules illustratives par cours. |
| A-CO-04 | Contrôle du code : `DevIA`, `MISSION_DATA_COURS`, `startfile`, `xdg-open` absents de `mission_data/` (R-CO-30). Seule exemption : `mission_data/preambule_noyau.py`, qui remplace `os.startfile` par un refus (R-NO-09) ; ce fichier n'a le droit de nommer `startfile` que pour ce remplacement et ses commentaires, jamais pour l'appeler. |
| A-CO-05 | Parcours navigateur : depuis une mission, ouvrir le cours d'une compétence en panneau latéral, survoler un terme du lexique, « Copier dans mon carnet », fermer par `Échap`, le carnet est intact avec une cellule de plus non exécutée ; bibliothèque, recherche « fuite » qui trouve `pipe.fuite` et le terme du lexique ; captures. |
| A-CO-06 | Relecture de fond par Concepto de 3 thèmes tirés au hasard avant merge (exactitude, R-CO-05 à R-CO-08, lisibilité pour un non-développeur). |
| A-CO-07 | Critère C-10 de `docs/criteres-comprehension.md` jugé sur captures. |
