# Spécification : erreurs expliquées au joueur (EF-17, T08 bis)

Exigence de Fef (chat, 2026-12-21) : « Les messages d'erreur doivent aussi être expliqués au joueur. » Public : pas forcément développeur (EF-15). Existant : `rendu.expliquer_erreur`, `expliquer_syntaxe`, `pile_joueur` (`mission_data/rendu.py:375-520`), à étendre. Vocabulaire : lexique du joueur (R-CO-07). Décisions prises ici : D-20, D-21, D-45, D-46.

## 1. Erreurs Python du joueur

S'applique aux cellules d'une mission, d'un exercice, et au code copié depuis un cours.

| Id | Règle |
|---|---|
| R-ER-01 | Toute erreur levée par une cellule s'affiche sous la cellule dans un **bloc d'erreur expliquée**, jamais comme une trace Python brute. |
| R-ER-02 | Contenu du bloc, dans cet ordre : **titre** en langage courant (« Colonne introuvable ») ; **Ce qui s'est passé** (1 ou 2 phrases, cite l'objet en cause : `'Age'`) ; **Pourquoi c'est arrivé** (cause la plus probable dans ce contexte) ; **Comment avancer** (piste de vérification, suggestions de noms) ; **ligne en cause** (numéro, ligne surlignée dans l'éditeur) ; lien « Revoir le cours : {section} » si l'erreur relève d'une notion (colonne « Cours » du catalogue) ; **Message de Python** replié (type, message d'origine en anglais, lignes de la cellule seulement), avec la phrase « Python écrit ses erreurs en anglais : la dernière ligne est la plus utile. » |
| R-ER-03 | Une erreur levée dans une bibliothèque se rapporte à la **ligne du joueur** qui l'a appelée ; la bibliothèque est nommée (« levée par pandas »), sans chemin ni lignes internes (`pile_joueur`). |
| R-ER-04 | Les termes techniques des explications sont ceux du lexique et portent l'infobulle (R-CO-07). Une explication n'emploie pas de jargon absent du lexique. |
| R-ER-05 | **Pas de solution** : une piste peut donner une commande de diagnostic (`df.columns`, `df.dtypes`, `df.isna().sum()`), une syntaxe générale, ou un nom existant (colonne, variable, méthode : « Vouliez-vous dire `age` ? ») ; elle ne donne jamais la ligne qui répond à la mission ni le code corrigé de la cellule. |
| R-ER-06 | **Avertissements** (la cellule a réussi) : bloc distinct « Avertissement — ce n'est pas une erreur », couleur ambre, même structure courte (ce que ça veut dire, faut-il s'en soucier). Les avertissements identiques d'une cellule sont regroupés (« ×12 »). |
| R-ER-07 | **Erreur inconnue du catalogue** : titre « Erreur Python : {Type} », explication générique : la ligne en cause, la méthode (lire la dernière ligne du message, afficher les variables utilisées, découper la cellule), lien vers le guide des erreurs. |
| R-ER-08 | Délai dépassé, noyau arrêté, mémoire, processus, réponse trop volumineuse ou invalide, figures en excès : messages du noyau (M-NO, M-EL-04) au format de R-ER-20, avec leur « Pourquoi » (§3). |
| R-ER-09 | Les explications sont des **données** (titre, textes, objet, suggestions) renvoyées par le noyau et échappées à l'affichage (`R-SEC-23`, `R-SEC-09`) ; le noyau ne renvoie pas de HTML. |
| R-ER-10 | **Guide des erreurs** (aide du jeu, et lien de chaque bloc) : une fiche par entrée du catalogue : exemple de code fautif, bloc tel que le joueur le voit, explication, comment l'éviter. Calculé à partir du catalogue (pas de texte en double). |

### Catalogue (minimum)

« Ligne » = cas reconnu par le type et le message. Les textes sont des modèles ; `{…}` est calculé.

| Cas | Titre | Ce qui s'est passé / Pourquoi | Comment avancer | Cours |
|---|---|---|---|---|
| `KeyError` sur un `DataFrame` | Colonne introuvable | Le tableau `{df}` n'a pas de colonne `{clé}`. Les noms tiennent compte des majuscules, des accents et des espaces. | Afficher `{df}.columns` ; suggestions proches | T02 `pd.selection` |
| `KeyError` autre | Clé introuvable | Cette clé n'existe pas dans le dictionnaire ou l'index consulté. | afficher les clés (`.keys()`, `.index`) | T02 |
| `NameError` (`pd`, `np`, `plt`, `sns`) | Bibliothèque non chargée | `{nom}` n'est pas défini : le noyau a redémarré ou l'import n'a pas été exécuté. | exécuter la cellule d'import | — |
| `NameError` autre | Nom inconnu | La variable `{nom}` n'existe pas encore : la cellule qui la crée n'a pas été exécutée, ou le nom est mal écrit. | exécuter les cellules du haut ; suggestions | — |
| `AttributeError` sur un `DataFrame`, `{nom}` proche d'une colonne (même nom à la casse, aux accents, aux espaces ou `_` près) ou colonne d'un autre tableau de l'espace (R-ER-13) | Colonne écrite comme un attribut | `{df}` n'a pas d'attribut `{nom}` ; la colonne la plus proche est `{colonne}` (ou : `{nom}` est une colonne de `{autre_df}`, pas de `{df}`). L'écriture `df.nom` ne trouve une colonne que si le nom est exactement le même. | écrire `{df}["{colonne}"]` ; afficher `{df}.columns` | T02 `pd.selection` |
| `AttributeError` autre | Méthode inconnue | Un objet `{type}` n'a pas de méthode `{nom}` (faute de frappe, ou méthode d'un autre type d'objet, ou méthode retirée dans cette version : `DataFrame.append` → `pd.concat`). | suggestions ; `type(objet)` | — |
| `AttributeError: 'NoneType'` | Résultat vide | La ligne précédente n'a rien renvoyé (`None`) : souvent une méthode appelée avec `inplace=True`, ou une fonction sans `return`. | retirer `inplace=True` et garder le résultat dans une variable | T04 |
| `TypeError` texte et nombre | Calcul sur du texte | La colonne contient des nombres stockés comme du texte. | `df.dtypes` ; convertir la colonne | T04 `pd.types` |
| `ValueError: could not convert string to float` (pandas) | Texte dans une colonne de nombres | La valeur `{valeur}` n'est pas un nombre (virgule décimale, espace, unité). | repérer les valeurs fautives | T04 `pd.types` |
| même message levé par scikit-learn | Le modèle reçoit du texte | Un modèle ne calcule que sur des nombres ; une colonne de catégories est restée en texte. | encoder les catégories | T09 `prep.encodage` |
| `ValueError: Input … contains NaN` | Cases vides dans les données du modèle | Le modèle refuse les valeurs manquantes. | les compléter ou retirer les lignes | T09 `prep.imputation` |
| `ValueError: … inconsistent numbers of samples` | X et y n'ont pas la même longueur | Les lignes de `X` et de `y` ne correspondent plus (filtrage d'un seul des deux). | comparer `len(X)` et `len(y)` | T10 `prep.decoupage` |
| `ValueError: Unknown label type: continuous` | Cible numérique pour une classification | Un modèle de classification attend des catégories, pas un nombre continu. | vérifier la cible ou choisir une régression | T12 |
| `ValueError: Length of values … index` | Longueurs différentes | La colonne ajoutée n'a pas autant de valeurs que le tableau de lignes. | comparer les longueurs | T05 |
| `TypeError: … object is not callable` | Parenthèses en trop | `{nom}` est une valeur, pas une fonction (ex. `df.shape()` au lieu de `df.shape`). | retirer les parenthèses | T02 |
| `TypeError: … unexpected keyword argument` | Option inconnue | La fonction n'a pas d'option `{nom}` dans cette version. | vérifier l'orthographe ; `help(fonction)` | — |
| `IndexError` | Position hors limites | Cette position n'existe pas ; les positions commencent à 0. | `len(...)` | T03 |
| `ZeroDivisionError` | Division par zéro | Un dénominateur vaut zéro. | vérifier les effectifs ou totaux | — |
| `NotFittedError` | Modèle pas encore entraîné | On demande une prédiction à un modèle qui n'a pas appris. | appeler `fit` d'abord | T10 |
| `FileNotFoundError` | Fichier introuvable | Le chemin ne mène à aucun fichier de la partie. | `CHEMIN` pour le dossier client ; `FICHIERS / "nom"` pour un fichier ajouté (R-NO-16) | — |
| `PermissionError` (lecture) | Fichier hors du bac à sable | M-NO-10 | — | — |
| `PermissionError` (écriture) | Écriture hors du dossier de travail | M-NO-07 | — | — |
| `PermissionError` ou `WinError 367` (lancement de programme : `subprocess`, `os.system`, `os.startfile`, `multiprocessing`, `ProcessPoolExecutor`, `joblib` en `loky`, `n_jobs` dans un fil créé par le joueur) | Programme refusé par le bac à sable | M-NO-05 | — | — |
| `OSError` `[WinError 10013]`, `URLError` qui l'enveloppe (connexion refusée) | Connexion bloquée par le bac à sable | M-NO-15 | — | — |
| `ModuleNotFoundError` | Bibliothèque non disponible | `{nom}` n'est pas dans le jeu, et on ne peut pas en installer (bac à sable). Disponibles : liste. | utiliser une bibliothèque disponible | — |
| `SyntaxError`, `IndentationError` | Erreur d'écriture | Python ne comprend pas la ligne ; explication de `expliquer_syntaxe` (parenthèse non fermée, `:` manquant, décalage…), position du curseur dans la ligne. | — | — |
| Avertissement `SettingWithCopyWarning` | Modification d'une copie | Vous modifiez peut-être une copie d'un extrait, pas le tableau d'origine. | `.loc[...]` ou `.copy()` | T02 |
| Avertissement `ConvergenceWarning` | Le modèle n'a pas fini d'apprendre | L'apprentissage s'est arrêté avant d'être stable (données à des échelles différentes, trop peu d'itérations). | mettre à l'échelle ; `max_iter` | T09 `prep.echelle` |
| Avertissement `FutureWarning`, `DeprecationWarning` | Écriture appelée à changer | Le code marche aujourd'hui, une version future l'écrira autrement. | rien d'urgent | — |
| Avertissement `UndefinedMetricWarning` | Mesure incalculable | Une classe n'est jamais prédite : la mesure vaut 0 par convention. | regarder la matrice de confusion | T12 `clf.confusion` |
| Avertissement `RuntimeWarning` (division, NaN) | Calcul sans résultat | Une division par zéro ou une case vide a produit `nan` ou `inf`. | chercher les zéros et les vides | T04 |

### Contrat de données (T16, questions de Testo)

Champs renvoyés par le noyau puis par `rendu.reprendre_erreur` ; noms figés. Textes : texte brut, code entre accents graves (rendu en code par le client après échappement, R-ER-09). Champ sans valeur : `null` (texte) ou `[]` (liste), jamais absent.

| Id | Règle |
|---|---|
| R-ER-11 | **Erreur de cellule** (`erreur` de la réponse d'exécution) : `type` (nom Python : `KeyError`) ; `titre` (colonne « Titre », ou « Erreur Python : {Type} », R-ER-07) ; `quoi` (Ce qui s'est passé) ; `pourquoi` (Pourquoi c'est arrivé) ; `que_faire` (Comment avancer) ; ces trois textes jamais vides ; `cours` (identifiant de section, ex. `pd.selection`, ou du thème quand le catalogue n'en donne pas, ex. `T03` ; `null` si « — ») ; `guide` (identifiant de la fiche du guide des erreurs, R-ER-10 : un par ligne du catalogue, `inconnue` pour R-ER-07 ; jamais `null`) ; `objet` (nom en cause : `'Age'`) ; `suggestions` (noms existants proches, 3 au plus) ; `ligne` (numéro dans la cellule) ; `lignes` (pile du joueur : `ligne`, `code`, `colonne` pour la syntaxe) ; `bibliotheque` (« pandas »… ou `null`) ; `message` (message d'origine en anglais) ; `trace` (lignes de la cellule seulement, R-ER-03) ; `colonnes`, `df`, `internes` : inchangés. Le champ `explication` disparaît (remplacé par `quoi`, `pourquoi`, `que_faire`). |
| R-ER-12 | **Avertissement** (sortie `type: "avertissement"`) : `categorie`, `message`, `nombre` (≥ 1, regroupement R-ER-06), `ligne`, `technique` : inchangés ; ajoutés : `titre`, `quoi` (ce que ça veut dire), `pourquoi`, `que_faire` (faut-il s'en soucier, piste), `cours`, `guide`, mêmes règles que R-ER-11. Avertissement absent du catalogue : `titre` « Avertissement de Python : {categorie} », textes génériques (la cellule a réussi ; lire le message ; rien n'est bloqué). |
| R-ER-13 | « Colonne écrite comme un attribut » prime sur « Méthode inconnue » : `AttributeError` sur un `DataFrame` dont le nom demandé, comparé sans casse, accents, espaces ni `_`, égale celui d'une colonne, ou qui est une colonne d'un autre `DataFrame` de l'espace. Cellules témoins : `df = pd.DataFrame({"Age": [30, 40]})` puis `df.age` → `objet` `age`, `suggestions` contient `Age` ; `ventes = pd.DataFrame({"prix": [1]})`, `df = ventes.drop(columns="prix")`, puis `df.prix` → `quoi` cite `ventes`. Sinon : « Méthode inconnue ». |

## 2. Verdicts de soumission

| Id | Règle |
|---|---|
| R-ER-15 | Une soumission impossible à évaluer n'est pas un essai raté et ne coûte rien : `reponse` absente (M-ER-01), type non relisible (M-NO-06), erreur dans la cellule au moment de soumettre (M-ER-02). |
| R-ER-16 | Un écart (essai raté) suit EF-08 : attendu / obtenu, puis la cause probable en mots (« votre moyenne inclut les doublons »), sans la solution. |
| R-ER-17 | **Le code du joueur échoue pendant la vérification** (sa fonction, son modèle ou son fichier lève une exception quand la mission l'appelle ou le relit : `atelier`, `production`, `reco`, `semaine2`, `semaine3`) : le message du verdict garde la phrase de la mission **sans le texte de l'exception** (« Votre fonction `psi` lève une erreur sur `age`. ») ; le verdict porte un champ `erreur` au contrat de R-ER-11 (catalogue appliqué à l'exception ; `ligne`, `lignes` seulement si la pile atteint une cellule du joueur). Ligne de `details` : nom de l'appel + `titre` (« ✗ `ma_fonction` lève une erreur : Colonne introuvable ») ; plusieurs échecs : `erreur` décrit le premier. C'est un essai raté (compté), à la différence de R-ER-15 : la cellule s'exécute, c'est la réponse qui échoue. |

## 3. Erreurs du jeu

| Id | Règle |
|---|---|
| R-ER-20 | Tout message d'erreur du jeu a trois parties, une phrase chacune : **Ce qui s'est passé**, **Pourquoi**, **Que faire** (un bouton quand l'action est dans le jeu : « Réessayer », « Relancer le noyau », « Choisir un autre fichier »). Pas de trace, pas de chemin absolu, pas de code HTTP seul. |
| R-ER-21 | Aucun texte d'exception n'est affiché tel quel (`serveur.py:147` « Lecture impossible : {exc} », `:182`) : l'exception est classée (encodage, séparateur, fichier vide, binaire…) et donne son message ; sinon M-ER-09. Un code court de diagnostic (`E-LECTURE-03`) peut figurer dans un repli « Détails techniques ». |
| R-ER-22 | Placement : au plus près de l'action (sous le bouton, sous la cellule, dans le panneau) ; bandeau en haut pour un état global (serveur injoignable) ; état du réseau du noyau : mention dans l'indicateur du noyau (R-NO-15) ; page entière seulement pour la session expirée. Jamais de boîte `alert()`. |
| R-ER-23 | Le client web traduit chaque échec d'appel : pas de réponse → M-ER-03 ; 401 (cookie de session ou jeton de page absent, périmé ou invalide, `R-SEC-02` révisée) ou 403 de session → M-ER-04 ; 404 de partie → M-ER-05 ; 404 de fichier → M-ER-11 ; 413 → M-ER-14 (R-SEC-06) ; autre → M-ER-09. |
| R-ER-24 | Forme d'une réponse d'erreur du jeu (API) : `{"detail": {"id": "M-ER-06", "quoi": …, "pourquoi": …, "que_faire": …, "action": …, "code": …}}` ; `action` : identifiant du bouton (`reessayer`, `relancer_noyau`, `choisir_fichier`, `accueil`) ou `null` ; `code` : code de diagnostic (R-ER-21) ou `null`. Le client affiche les trois phrases et le bouton, jamais `detail` brut. |
| R-ER-25 | Un fichier se désigne **toujours par son identifiant** (exemple : celui que donne l'accueil ; fichier importé : celui que rend l'import) ; un chemin, **même le chemin absolu d'un exemple**, est refusé (404, aucune lecture), comme le veut `R-SEC-05`. Les tests et le client n'envoient que des identifiants. |

### Messages

Format : Ce qui s'est passé / Pourquoi / Que faire.

| Id | Situation | Texte |
|---|---|---|
| M-ER-01 | `reponse` absente | Le jeu n'a pas trouvé de réponse. / Il lit la variable `reponse` après vos cellules, et elle n'existe pas. / Rangez votre résultat dans `reponse` (`reponse = …`), exécutez la cellule, puis soumettez. Cet essai n'est pas compté. |
| M-ER-02 | erreur à la soumission | La dernière exécution s'est terminée par une erreur. / Le jeu ne vérifie qu'un carnet qui s'exécute jusqu'au bout. / Corrigez l'erreur signalée sous la cellule, puis soumettez. Cet essai n'est pas compté. |
| M-ER-03 | serveur injoignable | Le jeu ne répond plus. / La fenêtre de lancement (console noire) a sans doute été fermée, ou l'ordinateur s'est mis en veille. / Relancez `lancer.bat` ; votre partie est sauvegardée. |
| M-ER-04 | session expirée | Cet onglet n'a pas la clé d'accès du lancement en cours (il vient d'un lancement précédent, ou il a été ouvert sans passer par `lancer.bat`). / Chaque lancement crée une nouvelle clé d'accès, pour qu'aucun autre site ne puisse piloter le jeu. / Fermez cet onglet et utilisez celui que `lancer.bat` vient d'ouvrir (ou relancez `lancer.bat`). |
| M-ER-05 | partie introuvable | Cette partie n'existe plus. / Elle a été supprimée, ou son dossier a été déplacé. / Revenez à l'accueil pour choisir une autre partie. |
| M-ER-06 | CSV illisible : encodage | Le fichier n'a pas pu être lu. / Ses caractères ne sont dans aucun encodage reconnu (le fichier est peut-être un Excel renommé). / Ouvrez-le dans votre tableur et enregistrez-le en « CSV UTF-8 ». |
| M-ER-07 | CSV trop petit | Ce fichier est trop petit pour une mission. / Il faut au moins 2 colonnes et 30 lignes pour explorer et entraîner un modèle. / Choisissez un fichier plus complet ou un exemple. |
| M-ER-08 | cible refusée | Cette colonne ne peut pas servir de cible : {raison}. / Le jeu doit pouvoir prédire une valeur qui varie et qui a un sens. / Choisissez une autre colonne ; les colonnes pièges sont signalées. |
| M-ER-09 | erreur imprévue | Une erreur imprévue s'est produite dans le jeu. / Ce n'est pas dû à votre code. / Réessayez ; si elle revient, relancez le jeu. Votre partie est sauvegardée. |
| M-ER-10 | partie illisible | Cette partie ne peut pas être ouverte. / Son fichier de sauvegarde est abîmé. / Vos autres parties ne sont pas touchées ; vous pouvez la supprimer depuis l'accueil. |
| M-ER-11 | fichier introuvable (404, R-ER-25) | Ce fichier n'est plus disponible. / Il a été retiré du jeu, ou la page a été ouverte avant un relancement. / Revenez à l'accueil pour choisir un fichier. |
| M-ER-12 | CSV illisible : lignes de longueurs différentes ou séparateur non reconnu (`E-LECTURE-03`, R-ER-21) ; bouton « Choisir un autre fichier » | Le fichier n'a pas pu être lu comme un tableau. / Ses lignes n'ont pas toutes le même nombre de colonnes, ou son séparateur n'est pas reconnu. / Ouvrez-le dans votre tableur et enregistrez-le en « CSV UTF-8 », une ligne par enregistrement. |
| M-ER-13 | modification de la fiche d'un exemple (409 ; la fiche n'existe que pour un fichier importé, R-SC-07 ; l'interface ne la propose pas, cas d'un appel direct) ; bouton « Accueil » | Ce dossier d'exemple a déjà sa fiche rédigée. / Le jeu fournit lui-même le dossier des exemples ; seule la fiche d'un fichier importé se modifie. / Pour décrire votre propre fichier, importez-le depuis l'accueil. |
| M-ER-14 | fichier trop gros (413, `R-SEC-06`), import ou ajout ; texte du client, le chiffre suit le plafond de `R-SEC-06` ; bouton « Choisir un autre fichier » | Ce fichier est trop volumineux. / Le jeu accepte les fichiers jusqu'à 100 Mo, pour rester fluide sur votre ordinateur. / Choisissez un fichier plus petit, ou gardez seulement les lignes et les colonnes utiles. |
| M-ER-15 | extension refusée à l'import (ni `.csv`, ni `.tsv`, ni `.txt` ; `E-LECTURE-04`) ; bouton « Choisir un autre fichier » | Ce fichier n'est pas un fichier CSV. / Le jeu lit les tableaux enregistrés en texte (`.csv`, `.tsv` ou `.txt`) ; un classeur Excel (`.xlsx`, `.xls`) ou un autre document n'en est pas un. / Ouvrez-le dans votre tableur, enregistrez-le en « CSV UTF-8 », puis importez ce nouveau fichier. |

### « Pourquoi » des messages existants

À ajouter aux messages des autres spécifications, qui gardent leur texte (Ce qui s'est passé + Que faire).

| Message | Pourquoi |
|---|---|
| M-NO-01, M-NO-02 | Votre code s'exécute dans un bac à sable qui protège votre ordinateur ; sans lui, le jeu préfère ne rien exécuter. |
| M-NO-04 | Le bac à sable réserve une quantité de mémoire au noyau pour que votre ordinateur reste utilisable. |
| M-NO-05 | Un programme lancé depuis le noyau sortirait du bac à sable (il pourrait se connecter à Internet ou agir hors de la partie) ; les calculs parallèles de scikit-learn, XGBoost et LightGBM passent par des fils, qui restent dans le noyau ; un fil que vous créez vous-même ne reçoit pas ce réglage. |
| M-NO-15 | Le bac à sable bloque les connexions directes du code exécuté, pour qu'il ne puisse pas envoyer vos données ni télécharger un programme sans vous (limites : aide « Ce que le bac à sable protège »). |
| M-NO-16 | Le bac à sable s'appuie sur les droits d'accès de Windows, que ces disques ne conservent pas. |
| M-NO-06 | Le jeu ne relit que des valeurs simples, pour ne jamais exécuter de code venu du noyau. |
| M-NO-07, M-NO-10 | Le bac à sable protège vos fichiers personnels : le noyau ne lit ni votre dossier personnel ni vos autres parties, et n'écrit que dans son dossier de travail ; un fichier à lire doit d'abord être copié dans la partie. |
| M-NO-08 | Une réponse trop grosse ou mal formée pourrait ralentir ou bloquer le jeu : le noyau est redémarré pour protéger la partie. |
| M-NO-18 | Trop de figures, ou des figures très grandes, rendraient la page lente ou la bloqueraient : le jeu n'en affiche qu'une quantité raisonnable par cellule. |
| M-EL-04, délai de mission | Un calcul trop long (boucle sans fin, grille de réglages trop grande, fichier très gros) bloquerait le jeu. Que faire : travailler sur un échantillon (`df.sample(5000)`), réduire la grille. |

## Acceptation

| Id | Critère |
|---|---|
| A-ER-01 | Tests : chaque ligne du catalogue, provoquée par une cellule témoin, produit son titre, ses trois textes, la bonne ligne en cause et, s'il y a lieu, le lien de cours ; aucune explication ne contient le code de la solution d'une mission (contrôle sur le banc : aucun texte d'explication n'inclut une ligne de solution officielle). |
| A-ER-02 | Erreur levée dans pandas ou scikit-learn : ligne du joueur désignée, aucun chemin de fichier dans le bloc (recherche de `site-packages`, `C:\`). |
| A-ER-03 | Erreur inconnue (exception définie dans la cellule) : bloc générique R-ER-07. |
| A-ER-04 | R-ER-15 : soumission sans `reponse`, puis avec une erreur : essais et score inchangés, M-ER-01 puis M-ER-02. |
| A-ER-05 | R-ER-21, R-ER-17 : recherche dans `mission_data/`, **missions comprises** : aucun `{exc}` ni `str(exc)` envoyé au client dans un message, un verdict ou ses `details`. Seules sources permises : le champ `message` d'une erreur ou d'un avertissement du joueur (R-ER-11, R-ER-12, repli « Message de Python ») et le calcul des explications qui le lit ; chacune justifiée dans la liste des sources permises du test. Import d'un binaire renommé `.csv` : M-ER-06. |
| A-ER-08 | R-ER-17 : une fonction du joueur qui lève `KeyError` pendant la vérification d'une mission : verdict sans texte d'exception, `erreur.titre` « Colonne introuvable », essai compté. |
| A-ER-09 | R-ER-11, R-ER-12 : chaque erreur et chaque avertissement des cellules témoins d'A-ER-01 porte tous les champs du contrat, `quoi`, `pourquoi`, `que_faire` non vides, `guide` non nul. R-ER-24 : chaque M-ER renvoyé par l'API a la forme `detail` complète. |
| A-ER-06 | R-ER-23 : serveur arrêté pendant un parcours : bandeau M-ER-03 ; cookie de session retiré : page M-ER-04 ; jeton de page retiré du `localStorage` (cookie gardé) : page M-ER-04 ; second onglet ouvert sur `/` : fonctionne. |
| A-ER-07 | Critère C-16 de `docs/criteres-comprehension.md` jugé sur captures. |
