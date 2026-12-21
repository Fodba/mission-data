# Spécification : le noyau en bac à sable

Domaine : exécution du code du joueur (noyau de partie, noyau d'entraînement, blocs des cours). Décision de Fef (2026-12-21) : « Le noyau est dans un bac à sable. Il sera isolé du reste du système. » Mécanisme et garanties : `docs/securite/menaces.md` §9 ; exigences de sécurité : `R-SEC-12`, `R-SEC-17` à `R-SEC-26` (non recopiées ici) ; choix : ADR-0003. Ici : ce que le joueur voit et ce que le jeu fait.

## Règles

| Id | Règle |
|---|---|
| R-NO-01 | **Tout** code exécuté pour le joueur l'est dans un noyau confiné : noyau de partie, noyau d'entraînement (R-EL-12), blocs de cours exécutés par le banc (R-CO-16), solutions officielles, vérifications qui interrogent un objet du joueur. Aucune exception côté serveur. |
| R-NO-02 | Démarrage : confinement (niveau A, `R-SEC-17`) **puis** contrôle sur le processus réel **puis** préambule. Si une étape échoue : aucun code exécuté, noyau abandonné, message M-NO-01 avec le nom de l'étape ; le serveur et la partie restent intacts ; le bouton « Réessayer » relance le démarrage. |
| R-NO-03 | Hors Windows : le noyau ne démarre pas (M-NO-02), sauf option de lancement `--noyau-non-isole`. Le reste du jeu (accueil, cartes, compétences, cours, sauvegardes) fonctionne. |
| R-NO-04 | Option `--noyau-non-isole` (tout système, prévue pour le développement) : le noyau démarre sans confinement ; bandeau permanent M-NO-03 en haut de chaque écran, non refermable ; la console de lancement l'écrit aussi. L'option ne se garde pas d'un lancement à l'autre et n'existe ni dans `lancer.bat` ni dans une variable d'environnement. |
| R-NO-05 | **Dossiers de travail** (le seul endroit où le noyau écrit, `R-SEC-18`) : noyau de partie → `sauvegardes/<pid>/travail/` ; noyau d'entraînement → `sauvegardes/<pid>/entrainement/`, vidé à chaque démarrage de ce noyau (suppression sans suivre jonctions ni liens, `R-SEC-24`). Les deux sont distincts : un exercice ne peut pas déposer de fichier qu'une mission relit (`travail/modeles/`). |
| R-NO-06 | Le répertoire courant du noyau est son dossier de travail : un chemin relatif (`modeles/modele.joblib`, `export.csv`) y écrit. Une écriture ailleurs échoue (`PermissionError`) ; le jeu ajoute l'explication M-NO-07 sous l'erreur Python. |
| R-NO-07 | Le fichier du joueur est lu par le noyau dans sa copie de partie (`sauvegardes/<pid>/source.csv`, variable `CHEMIN`), jamais dans `exemples/` ni `_imports/` : condition du niveau B (`R-SEC-25`), qui ne donne accès qu'au dossier de partie. |
| R-NO-08 | **Mémoire** : un dépassement du plafond du noyau (`R-SEC-19`) arrête le noyau, le redémarre, garde les cellules et affiche M-NO-04 avec le plafond en Go (virgule décimale). Même traitement que le délai dépassé (ENF-06). |
| R-NO-09 | **Processus** : une création refusée au plafond (`n_jobs=-1` trop large, boucle de processus) donne l'erreur Python suivie de M-NO-05 ; le noyau n'est redémarré que s'il ne répond plus. |
| R-NO-10 | **Format d'échange** (`R-SEC-12`, ADR-0003) : une valeur relue par le jeu (`reponse`, variables lues par une vérification, panneau des variables) doit être d'un type de la liste fermée : `None`, booléen, entier, flottant, texte, liste, tuple, dictionnaire à clés texte de ces types, scalaire et tableau NumPy de type non objet, `Index`, `Series`, `DataFrame` (colonnes de ces types, texte, date, catégorie). Tout autre type : vérification en échec avec M-NO-06 ; l'essai n'est **pas** compté (ni pénalité, ni changement de statut). |
| R-NO-11 | Un estimateur, un pipeline ou tout objet du joueur reste dans le noyau : la vérification l'interroge sur place (prédictions, `get_params()` en texte, nom de classe) et ne rapatrie que des valeurs de R-NO-10. Le panneau des variables affiche pour ces objets le nom de la classe et un résumé texte calculé dans le noyau, échappé à l'affichage (`R-SEC-23`). |
| R-NO-12 | Réponse trop volumineuse du noyau (`R-SEC-22`) : noyau redémarré, cellules gardées, M-NO-08. Une figure invalide est écartée sans message bloquant (la cellule affiche M-NO-09 à sa place). |
| R-NO-13 | **Aide du jeu** : une page « Ce que le bac à sable protège » (accessible depuis l'aide et depuis M-NO-01 à M-NO-03) reprend le tableau « Ce qui est garanti » de `menaces.md` §9 pour la plateforme et le niveau réellement en service, réserves comprises (réseau non coupé ; lecture des fichiers personnels possible au niveau A). Même texte que le `README.md` (`R-SEC-26`). |
| R-NO-14 | Le premier démarrage du noyau d'une partie peut être plus long (confinement, cache des polices de matplotlib dans le dossier de travail) : l'indicateur d'état du noyau affiche « Préparation du bac à sable… » tant que le préambule n'a pas répondu. |

## Messages

| Id | Texte |
|---|---|
| M-NO-01 | « Le bac à sable du noyau n'a pas pu être mis en place (étape : {étape}). Par prudence, aucun code n'est exécuté. Réessayez ; si le problème persiste, relancez le jeu. » |
| M-NO-02 | « Le bac à sable du noyau n'existe que sous Windows. Par prudence, le code n'est pas exécuté sur ce système. Le reste du jeu reste disponible. » |
| M-NO-03 | Bandeau : « Noyau non isolé : le code exécuté a les mêmes droits que vous sur cet ordinateur. » |
| M-NO-04 | « Le calcul a dépassé la mémoire réservée au noyau ({plafond} Go) : le noyau a été redémarré. Vos cellules sont conservées. Travaillez sur un échantillon ou libérez des variables (`del`). » |
| M-NO-05 | « Le noyau ne peut pas lancer plus de {n} processus à la fois. Réduisez `n_jobs` (par exemple `n_jobs=2`). » |
| M-NO-06 | « « {nom} » est un objet {type} que le jeu ne relit pas. Rangez-y un nombre, un texte, une liste, un tableau NumPy, une Series ou un DataFrame. Cet essai n'est pas compté. » |
| M-NO-07 | « Le noyau n'écrit que dans le dossier de travail de la partie. Utilisez un chemin relatif, par exemple `modeles/modele.joblib`. » |
| M-NO-08 | « Le noyau a renvoyé une sortie trop volumineuse : il a été redémarré. Vos cellules sont conservées. Affichez un extrait (`df.head()`) plutôt que l'objet entier. » |
| M-NO-09 | « Figure illisible : elle n'a pas été affichée. » |

## Acceptation

| Id | Critère |
|---|---|
| A-NO-01 | Tests de `R-SEC-17` à `R-SEC-24` verts sous Windows, pour le noyau de partie **et** le noyau d'entraînement. |
| A-NO-02 | R-NO-02 et R-NO-03 : échec simulé de chaque étape (réglage de test) et système simulé non Windows : aucune cellule exécutée (fichier témoin absent), message affiché, serveur vivant, partie intacte. |
| A-NO-03 | R-NO-04 : avec l'option, bandeau présent sur chaque écran (captures) ; sans l'option, absent. |
| A-NO-04 | R-NO-05 et R-NO-06 : un exercice qui écrit `modeles/modele.joblib` ne crée rien dans `travail/` ; une écriture à la racine du projet échoue avec M-NO-07. |
| A-NO-05 | R-NO-10 : `reponse` = un objet d'une classe définie par le joueur : M-NO-06, essais et score inchangés ; banc complet vert (missions et gabarits n'utilisent que des types de la liste). |
| A-NO-06 | R-NO-11 : les missions de semaine 3 qui vérifiaient un modèle par `joblib.load` passent leur solution officielle et refusent leur réponse fausse, sans aucun chargement d'objet côté serveur (contrôle `R-SEC-12` a). |
| A-NO-07 | R-NO-13 : page d'aide présente, conforme au tableau de §9 ; critère C-14 de `docs/criteres-comprehension.md` jugé sur capture. |

## Interfaces de test proposées

- `Noyau` reçoit un réglage de test qui fait échouer une étape nommée du confinement et un réglage qui simule un système non Windows : prouve R-NO-02, R-NO-03 sans toucher au système.
- Le décodeur du format d'échange est une fonction pure (octets → valeur ou refus motivé) : se teste seule sur la liste de R-NO-10 et sur des entrées forgées.
