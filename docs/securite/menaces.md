# Mission Data : analyse des menaces (Securo, 2026-12-21)

Niveau de sécurité : `complet`. Analyse de l'existant sur `dev` (`78301b6`), à reprendre quand `docs/cdc.md` et `docs/stack.md` existeront. Les lignes citées valent pour ce commit.

## 1. Périmètre et hypothèses

- Application locale : serveur FastAPI/uvicorn sur `127.0.0.1:<port>` (`__main__.py:31`, port 8765 ou le suivant libre), interface web servie par ce même serveur, un noyau Python par partie (`noyau.py:67`).
- **Le joueur exécute son propre code** : c'est la fonction du jeu, comme dans Jupyter. Ce code a tous les droits de l'utilisateur. Ce n'est pas une menace, à condition que **seul le joueur** puisse en soumettre (§4, M-01 à M-03).
- Un programme qui tourne déjà sous le compte du joueur est hors périmètre : il a déjà tous les droits.
- Rien ne sort de la machine aujourd'hui : pas de télémétrie, pas de compte, pas de CDN (`index.html` ne charge que `/static/…`).

| Attaquant | Ce qu'il peut faire | Vraisemblance |
|---|---|---|
| A1. Site web ouvert dans le navigateur pendant que le jeu tourne | requêtes intersites vers `127.0.0.1` (CSRF) ; rebinding DNS (son domaine pointe ensuite vers `127.0.0.1`, le navigateur le traite comme même origine) | réaliste : le joueur navigue (tutoriels, Kaggle) pendant qu'il joue |
| A2. Autre compte de la même machine | se connecte à `127.0.0.1:<port>` | réaliste dans le cas d'usage « formation » : postes partagés de salle de cours |
| A3. Auteur d'un CSV téléchargé | contrôle noms de colonnes, valeurs, taille, encodage | réaliste : le jeu invite à apporter « n'importe quel CSV » |
| A4. Chaîne d'approvisionnement | paquet PyPI compromis ou vulnérable | faible, mais 17 paquets installés au premier lancement |

## 2. Ce qu'il faut protéger

| Bien | Pourquoi |
|---|---|
| B1. La machine du joueur (exécution de code sous son compte) | `POST /api/parties/{pid}/executer` exécute du Python arbitraire (`serveur.py:216-223`) |
| B2. Les fichiers du joueur (lecture) | `POST /api/analyser` et `POST /api/parties` lisent et copient un chemin quelconque (`serveur.py:126-130`, `partie.py:56`) |
| B3. Les CSV du joueur (données personnelles possibles) | copiés dans `sauvegardes/_imports/` et `sauvegardes/<pid>/source.csv` |
| B4. La progression (XP, missions) | `partie.json` ; `POST …/solution` remet le score à 0 (`partie.py:164-170`) |
| B5. La disponibilité du poste (disque, mémoire) | import sans limite de taille (`serveur.py:119-120`), lecture complète en mémoire (`donnees.py:79`) ; machine déjà juste en mémoire (`docs/adoption.md` §4) |

## 3. Surfaces d'entrée

| Surface | Fichier | Atteinte cross-site sans préliminaire CORS (A1, CSRF) | Atteinte par rebinding DNS (A1) ou autre compte (A2) |
|---|---|---|---|
| `POST` à corps JSON (`/api/analyser`, `/api/parties`, `…/executer`, `…/cellules`, `…/soumettre`) | `serveur.py` | non : FastAPI n'analyse le JSON que sous `application/json`, ce qui déclenche un préliminaire refusé (pas de CORS). Protection implicite, à prouver (R-SEC-03) | **oui, lecture des réponses comprise** |
| `POST /api/importer` (multipart) | `serveur.py:113` | **oui** : formulaire multipart = requête simple | oui |
| `POST` sans corps (`…/indice`, `…/solution`, `…/redemarrer`, `/api/cours/{cid}`) | `serveur.py:252-298` | **oui** : requête simple | oui |
| `GET` à effet de bord (`GET …/missions/{mid}` : enregistre l'état, prépare le noyau) | `serveur.py:203-207`, `partie.py:118` | oui (balise image), sans lecture de la réponse | oui |
| `DELETE /api/parties/{pid}` | `serveur.py:178` | non (préliminaire) | oui |
| Fichier CSV (noms de colonnes, valeurs, taille) | `donnees.py:44-82` | — | — (A3) |
| Fragment d'adresse `#/…` (pid, mid, `chemin`, `vue`) | `web/js/app.js:34-46` | lien ou navigation vers `127.0.0.1` | — |
| Protocole serveur ↔ noyau (JSON + pickle par tubes) | `noyau.py:36-41`, `noyau_worker.py:102-107` | non exposé hors processus | — |
| Fichier `modele.joblib` écrit par le joueur, rechargé par le serveur | `missions/semaine3.py:1195` | — | — |
| Ouverture d'un notebook par l'application par défaut | `serveur.py:288-298` (`os.startfile`) | oui (`POST` sans corps) | oui |
| Variables d'environnement `MISSION_DATA_SAUVEGARDES`, `MISSION_DATA_COURS` | `partie.py:26`, `competences.py:10` | — | — (compte du joueur seulement) |

## 4. Menaces et mesures

Gravité = celle du défaut **tel qu'il existe aujourd'hui**.

| ID | Menace (scénario en une phrase) | Attaquant | Bien | Gravité | Mesure | Exigences |
|---|---|---|---|---|---|---|
| M-01 | Une page web fait pointer son domaine vers `127.0.0.1` (rebinding), puis, en même origine apparente, liste les parties, en crée une sur un exemple et exécute du code : prise de contrôle du poste. | A1 | B1, B2 | **bloquant** | contrôle de l'en-tête `Host` ; jeton de session | R-SEC-01, R-SEC-02 |
| M-02 | Un autre compte de la machine appelle l'API locale et exécute du code sous le compte du joueur. | A2 | B1, B2, B3 | **majeur** | jeton de session secret par lancement | R-SEC-02 |
| M-03 | Une page web envoie des requêtes simples : import multipart en boucle (disque saturé, imports écrasés), `…/solution` (score remis à 0), `…/redemarrer` (variables perdues), `/api/cours/{cid}` (applications ouvertes sur le bureau). | A1 | B4, B5 | **majeur** | contrôle d'`Origin` et en-tête propre à l'application sur toute requête qui modifie l'état ; plus de `GET` à effet de bord | R-SEC-03, R-SEC-04 |
| M-04 | Via M-01 ou M-02, `/api/analyser` ou `/api/parties` reçoit le chemin d'un fichier du joueur hors du jeu ; l'aperçu (12 puis 200 lignes) et les messages d'erreur en renvoient le contenu. | A1, A2 | B2 | **majeur** (bloquant combiné à M-01) | n'accepter que des fichiers du jeu, désignés par identifiant | R-SEC-05 |
| M-05 | Un fichier importé très gros (ou envoyé en boucle par M-03) remplit le disque ou épuise la mémoire au chargement. | A1, A3 | B5 | **majeur** | plafond de taille à l'import, refus avant écriture complète | R-SEC-06 |
| M-06 | Un fichier importé porte un nom choisi (nom réservé Windows, nom d'un import existant) : écrasement silencieux ou écriture vers un périphérique. | A1, A3 | B3, B5 | mineur | nom de stockage généré par le serveur | R-SEC-07 |
| M-07 | Un nom de colonne ou une valeur du CSV contient des guillemets, un retour à la ligne ou du code ; recopié tel quel dans du code Python exécuté par le serveur (`donnees.py:402`, `missions/semaine2.py:1330,1341`) ou proposé au joueur dans une cellule, il exécute ce code. | A3 | B1 | aucun défaut constaté (insertion par `repr` partout où vérifié) ; **majeur** si une régression apparaît | toute valeur issue du CSV insérée dans du code passe par `repr` | R-SEC-08 |
| M-08 | Un nom de colonne ou une valeur du CSV contient du HTML actif ; affiché sans échappement, il s'exécute dans la page, qui a accès à `…/executer` : prise de contrôle du poste par simple ouverture d'un CSV. | A3 | B1 | aucun défaut constaté sur les écrans lus (`esc()` en `web/js/outils.js:16`, `html.escape` en `rendu.py:178-252`) ; **bloquant** en cas de régression | échappement systématique ; CSP stricte en seconde barrière | R-SEC-09, R-SEC-10 |
| M-09 | Une valeur venue de l'adresse (`pid` dans `mission.js:559-560`) est insérée sans échappement dans un lien. Non exploitable aujourd'hui (le fragment reste encodé et la partie doit exister), fragile. | A1 | B1 | mineur | échapper aussi les valeurs venues de l'adresse | R-SEC-09 |
| M-10 | Les réponses d'erreur exposent des détails internes (texte d'exception brut, chemins absolus avec le nom du compte Windows) : `serveur.py:102,132,150,167,248`. | A1 (via M-01), A2 | B2 | mineur | messages génériques ; aucun chemin absolu dans les réponses | R-SEC-11 |
| M-11 | Le serveur désérialise (pickle, joblib) des objets produits par le code du joueur (`noyau.py:165,179`, `semaine3.py:1195`). Aujourd'hui sans gain pour un attaquant : le noyau a déjà les mêmes droits que le serveur. Deviendrait une évasion si le noyau était un jour confiné. | — | B1 | risque accepté (décision à valider, §7) | condition écrite : pas de confinement du noyau sans remplacer pickle et joblib côté serveur | R-SEC-12 |
| M-12 | Le CSV du joueur reste dans `sauvegardes/_imports/` après la suppression de la partie : le joueur croit avoir effacé des données personnelles qui restent sur le disque. | — | B3 | mineur | supprimer la copie d'import avec la partie (ou dès la création de la partie) | R-SEC-13 |
| M-13 | Le contenu de cours ajouté au jeu (décision 5 de Fef) est tiré de notebooks qui contiennent du HTML, des sorties, des liens et des images distantes ; rendu tel quel, il injecte du script ou appelle le réseau. | A4 (source tierce) | B1 | à concevoir (fonction à construire) | cours = contenu statique du jeu, rendu par le convertisseur Markdown échappé, sans ressource distante | R-SEC-14 |
| M-14 | Paquet vulnérable ou compromis installé par `lancer.bat` ; outils de test (`playwright`, `pytest`, `httpx`) installés chez chaque joueur sans nécessité. | A4 | B1 | mineur | audit des dépendances ; séparer dépendances d'exécution et de test ; empreintes | R-SEC-15 |
| M-15 | Une nouvelle fonction (entraînement libre, cours) ajoute un appel réseau sortant (CDN, police, télémétrie) et fait sortir des données ou une trace d'usage. | — | B3 | aucun défaut constaté | aucune requête sortante ; `connect-src 'self'` | R-SEC-10, R-SEC-16 |

**Risque accepté sans exigence** : le noyau n'est pas un bac à sable ; il hérite de l'environnement du joueur (`noyau.py:58`). Le code exécuté est celui du joueur, qui a déjà ces droits.

## 5. Exigences de sécurité

Gravité = gravité si l'exigence n'est pas tenue. État au commit `78301b6`.

| ID | Exigence (vérifiable) | Gravité | État | Test attendu (Testo) |
|---|---|---|---|---|
| R-SEC-01 | Toute requête dont l'en-tête `Host` n'est pas `127.0.0.1:<port>` ou `localhost:<port>` (port réel du lancement) est refusée (400 ou 403) avant tout traitement, pages statiques comprises. | bloquant | absente (aucun middleware, `serveur.py:40`) | requête vers `/api/parties` avec un `Host` étranger refusée ; avec `127.0.0.1:<port>` acceptée |
| R-SEC-02 | Chaque lancement tire un secret aléatoire (au moins 128 bits, module `secrets`). Le navigateur le reçoit par l'adresse ouverte au lancement et l'échange contre un cookie `HttpOnly`, `SameSite=Strict`. Toute route `/api/*` sans ce secret valide répond 401 ; la comparaison est à temps constant. Le secret n'est écrit ni dans un fichier ni dans un journal, et n'est affiché que dans la console de lancement. | majeur | absente | appel `/api/*` sans cookie, ou avec un mauvais secret : 401 ; avec le bon : 200. Le secret change d'un lancement à l'autre |
| R-SEC-03 | Toute requête `/api/*` autre que `GET` est refusée si `Origin` est absent ou différent de l'origine du serveur, ou si l'en-tête propre à l'application (ajouté par `api()` dans `web/js/outils.js`) manque. Les routes à corps JSON refusent tout autre `Content-Type`. | majeur | partielle : `Content-Type` imposé implicitement par FastAPI, rien d'autre | import multipart sans en-tête de l'application, ou avec une `Origin` étrangère : refusé ; `POST …/solution` sans corps venant d'une autre origine : refusé, score inchangé ; `POST …/executer` en `text/plain` : refusé, code non exécuté |
| R-SEC-04 | Aucune route `GET` ne modifie l'état (fichiers, `partie.json`, noyau). L'ouverture d'une mission qui enregistre la progression passe par une méthode non sûre. | mineur | absente (`serveur.py:203-207`) | après une série de `GET` sur toutes les routes, `partie.json` est identique à l'octet près |
| R-SEC-05 | `/api/analyser` et la création de partie n'acceptent que les fichiers du jeu (exemples, imports), désignés par un identifiant et non par un chemin ; à défaut, chemin résolu (`resolve()`) et contenu dans `exemples/` ou `sauvegardes/_imports/`. Tout autre chemin : 404, sans lecture du fichier. | majeur (bloquant sans R-SEC-01) | absente (`serveur.py:126`, `partie.py:56`) | chemin absolu hors du jeu, chemin relatif avec remontée `..`, lien symbolique vers l'extérieur : refusés, et le fichier n'est pas ouvert |
| R-SEC-06 | L'import refuse (413) un fichier au-delà d'un plafond (proposé : 100 Mo, §7) en lisant le flux par blocs, sans écrire au-delà du plafond ; le fichier partiel est supprimé. | majeur | absente (`serveur.py:119-120`) | envoi d'un fichier dépassant le plafond d'un octet : 413, aucun fichier restant dans `_imports/` |
| R-SEC-07 | Le nom de stockage d'un import est généré par le serveur (identifiant aléatoire + extension de la liste permise) ; le nom d'origine n'est gardé que comme libellé. Un import n'en écrase jamais un autre. | mineur | absente (`serveur.py:118`) | deux imports de même nom : deux fichiers distincts ; nom réservé Windows ou nom avec séparateurs : stocké sous un nom généré |
| R-SEC-08 | Toute valeur issue du CSV (nom de colonne, modalité, classe, nom de cible) insérée dans du code Python exécuté (serveur, noyau, cellules proposées) passe par `repr()`, jamais par une interpolation de texte brut. | majeur | respectée aux endroits vérifiés : `donnees.py:382-397`, `missions/semaine2.py:1283-1297`, `contexte.py:86-87`, `missions/outils.py:25-26`, `missions/annexe.py:114-124` ; non vérifiée sur les 95 missions | banc sur un CSV hostile (noms de colonnes avec apostrophes, guillemets, retours à la ligne, crochets, dièse, barre oblique inverse, caractères non latins ; modalités du même genre) : toutes les solutions officielles passent, aucun effet de bord hors du dossier de la partie |
| R-SEC-09 | Toute donnée venue du CSV, du noyau, du serveur ou de l'adresse est insérée dans le DOM par `esc()`/`textContent`, ou par du HTML produit côté serveur avec `html.escape` sur chaque valeur. Aucun `innerHTML` ne reçoit une valeur non échappée. | bloquant | respectée sur les écrans lus, sauf `pid` non échappé (`web/js/mission.js:559-560`, `app.js:25`) | parcours de bout en bout sur un CSV dont noms de colonnes et valeurs contiennent des balises HTML actives : aucun script exécuté, texte affiché littéralement, sur chaque écran (accueil, cadrage, carte, données, mission, sorties, verdict, variables, compétences) |
| R-SEC-10 | Chaque réponse porte une CSP : `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'`, plus `X-Content-Type-Options: nosniff`. Aucun script en ligne, aucun gestionnaire `on…=` dans le HTML, aucun `eval` côté client. | majeur | absente ; faisable (0 gestionnaire en ligne dans `web/`, 0 `eval`/`new Function` dans `vendor/codemirror.js`) | en-têtes présents sur `/` et `/api/*` ; parcours de bout en bout sans violation CSP dans la console |
| R-SEC-11 | Les réponses d'erreur ne contiennent ni trace, ni texte d'exception brut de bibliothèque, ni chemin absolu ; les réponses normales ne renvoient pas de chemin absolu (identifiant ou nom de fichier seul). | mineur | absente (`serveur.py:102,132,150,167,248`) | CSV illisible, cible invalide, vérification qui plante : message en français sans chemin ni nom de module ; aucune réponse de l'API ne contient le dossier personnel |
| R-SEC-12 | Le serveur ne désérialise (pickle, joblib) que des objets venus du noyau de la partie ou de son dossier de travail, jamais d'un fichier importé ni d'une autre partie. Si le noyau est un jour confiné, ces échanges passent à un format de données sans exécution. | mineur | respectée | revue de code : aucun `pickle.load(s)`, `joblib.load`, `read_pickle` hors `noyau.py` et `missions/semaine3.py:1195` |
| R-SEC-13 | Supprimer une partie supprime toutes les copies du CSV qui lui sont liées (`sauvegardes/<pid>/`, copie d'import). | mineur | absente (`partie.py:328-333` ne touche pas `_imports/`) | importer, créer une partie, la supprimer : plus aucune copie du fichier dans `sauvegardes/` |
| R-SEC-14 | Les cours affichés dans le jeu sont du contenu du dépôt (pas de lecture de notebooks hors du jeu à l'exécution), rendus par le convertisseur Markdown échappé (`md()`), sans HTML brut ni ressource distante. Aucune ouverture d'application externe par le serveur (`os.startfile`, `xdg-open`, `open`). | majeur | absente (`serveur.py:288-298`, `competences.py:10`) | aucun appel à `os.startfile`/`subprocess` hors `noyau.py` ; cours contenant des balises HTML et une image distante : rendus en texte, aucune requête sortante |
| R-SEC-15 | Dépendances d'exécution et de test séparées (`requirements.txt` sans `pytest`, `playwright`, `httpx`) ; versions figées ; aucune vulnérabilité connue `bloquant` ou `majeur` à l'audit (`pip-audit` ou équivalent) ; CodeMirror embarqué avec sa version notée. | mineur | partielle (versions figées ; outils de test installés chez le joueur) | contrôle en recette (phase 5) |
| R-SEC-16 | L'application n'émet aucune requête réseau hors de `127.0.0.1` (pas de CDN, de police distante, de télémétrie) ; le serveur n'écoute que sur `127.0.0.1`. | majeur | respectée (`__main__.py:35`, `index.html`) | parcours de bout en bout : aucune requête vers un autre hôte ; démarrage : socket liée à `127.0.0.1` seulement |

Points pour Codo (non normatifs) : R-SEC-01 à 03 tiennent dans un middleware Starlette ; l'allow-list de `Host` et d'`Origin` dépend du port réel (`port_libre`, `__main__.py:10`). Les tests (`TestClient`, hôte `testserver`) et les parcours Playwright (adresse avec le secret) devront fournir hôte et secret : prévoir un réglage de test, pas une désactivation.

## 6. Hors périmètre

- Code malveillant que le joueur colle lui-même dans une cellule (même statut que dans Jupyter).
- Programme déjà actif sous le compte du joueur.
- Injection de formules dans les CSV : le jeu n'exporte pas de CSV vers un tableur.
- Triche (le code du joueur peut fausser les réponses du noyau) : question de jeu, pas de sécurité.

## 7. Décisions à valider (prises à la place de Fef)

1. **Noyau sans bac à sable** : risque accepté (M-11, §4), le joueur exécutant son propre code. Un confinement coûterait cher pour un gain nul face aux attaquants retenus.
2. **Secret de session par lancement** (R-SEC-02) : l'adresse ouverte au lancement contient le secret ; un favori `http://127.0.0.1:8765/` ne suffit plus après un redémarrage du jeu (on relance `lancer.bat`). Sans lui, un autre compte de la machine peut prendre le contrôle du poste (M-02).
3. **Plus de chemin libre** (R-SEC-05) : on ne joue que sur un exemple ou un fichier importé. L'interface actuelle ne propose déjà rien d'autre (`web/js/accueil.js:56,69`) : aucune perte de fonction.
4. **Plafond d'import : 100 Mo** (R-SEC-06), au vu de la mémoire limitée du poste ; au-delà, le jeu invite à échantillonner le fichier.
5. **Bouton « Cours »** : il ouvre des cours intégrés au jeu ; le serveur n'ouvre plus d'application externe (R-SEC-14), ce qui supprime aussi la lecture de `Documents/DevIA/ML` hors du projet.
6. **Copie d'import effacée avec la partie** (R-SEC-13).

## 8. Effets sur le cahier des charges et la stack (à transmettre à Concepto par Piloto)

- CDC : lancement par une adresse à secret (R-SEC-02) ; choix du fichier limité aux exemples et imports (R-SEC-05) ; plafond d'import (R-SEC-06) ; effacement des données avec la partie (R-SEC-13) ; cours intégrés, sans ouverture d'application externe (R-SEC-14) ; aucune requête sortante (R-SEC-16).
- Stack : middleware de sécurité (`Host`, `Origin`, secret, CSP) ; séparation `requirements.txt` / `requirements-dev.txt` (R-SEC-15) ; `README.md` §Lancer à mettre à jour pour l'adresse à secret.
