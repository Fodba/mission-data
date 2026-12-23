# Mission Data : cahier des charges

Rétro-documentation de l'existant (décision de Fef, 2026-12-21), plus deux évolutions à construire. Sources : `CONCEPTION.md`, `README.md`, code sur `dev` (`137489c`). Vocabulaire : `docs/GLOSSAIRE.md`. Statut de chaque exigence : **livré** (sur `dev`) ou **à construire**.

## 1. Contexte et utilisateurs

| Utilisateur | Objectif |
|---|---|
| Apprenant en data / IA (formation « Dev Data IA ») | s'entraîner aux compétences du brief *Prédiction des charges d'assurance* et des notebooks 001 à 013, sur n'importe quel CSV |
| Apprenant avec son propre fichier | appliquer la démarche complète (exploration, préparation, modèle, pipeline) à un sujet qui l'intéresse |

Le joueur est consultant junior : il ouvre un dossier client (un CSV), choisit la cible et mène la mission en trois semaines, puis des chapitres d'extension. Usage individuel, sur un poste Windows, sans réseau.

## 2. Périmètre

**Inclus** : tout CSV lisible (séparateur, décimale, encodage détectés) ; 95 missions en 9 chapitres ; soutenances ; compétences et maîtrise ; plusieurs parties sauvegardées ; entraînement libre ; cours intégrés au jeu.

**Exclu** : comptes multiples, mode en ligne, correction de texte libre (`CONCEPTION.md` §Hors périmètre) ; fichiers Excel, bases de données ; macOS et Linux non garantis : le jeu s'y ouvre mais n'exécute aucun code, sans exception (ENF-12, R-NO-03, R-NO-04, D-47).

## 3. Exigences fonctionnelles

| Id | Exigence | Statut | Détail |
|---|---|---|---|
| EF-01 | Ouvrir un dossier client : déposer un CSV ou choisir un exemple (`exemples/assurance.csv`, `titanic.csv`, `ventes.csv`). Séparateur, décimale et encodage sont détectés. On ne joue que sur un exemple ou un fichier importé, désigné par identifiant, jamais par un chemin (`R-SEC-05`). Import plafonné à 100 Mo, refusé avec un message qui invite à échantillonner (`R-SEC-06`) ; nom de stockage généré (`R-SEC-07`). | livré, à durcir (T10 et suivants) | `donnees.py`, `docs/securite/menaces.md` |
| EF-02 | Avant le cadrage, montrer un aperçu du fichier : lignes, colonnes, types, manquants. | livré | `/api/analyser` |
| EF-03 | Cadrage : le joueur clique sur la cible ; le jeu en déduit le type de tâche (régression ou classification), prépare une tâche annexe de l'autre type et signale les pièges (identifiant, texte libre, date, constante, forte cardinalité, fuite). Une cible inutilisable est refusée avec la raison. | livré | `contexte.py` |
| EF-04 | La partie travaille sur une version abîmée (graine fixe : doublons, trous, nombres en texte, catégories mal saisies), annoncée au joueur. Le fichier d'origine n'est jamais modifié. | livré | `donnees.salir` |
| EF-05 | Carte des missions : 9 chapitres, statut et score de chaque mission, prochaine mission proposée. Une mission injouable sur ce fichier est marquée indisponible avec sa raison. | livré (défaut T03 : cellule vide affichée pour une mission indisponible) | `partie.carte` |
| EF-06 | Mission de code : énoncé à gauche, carnet de cellules au centre (`Maj+Entrée`), variables à droite. Noyau Python par partie qui garde ses variables, délai maximal, redémarrage. Sorties typées (texte, tableaux, figures, erreurs expliquées). | livré | `noyau.py`, `rendu.py`, `graphisme/charte-sorties.md` |
| EF-07 | Mission de décision et mission de constats : formulaire (choix, nombres, choix par ligne) ou constats chiffrés construits par éléments. | livré | `missions/base.py` |
| EF-08 | Soumettre : le jeu recalcule la bonne réponse sur les données du joueur, compare avec tolérance et explique l'écart ; après réussite, affiche le bilan (« ce qu'il faut retenir ») et propose la mission suivante. | livré | `verif.py` |
| EF-09 | Score d'une mission : 100 points, −20 par indice, −10 par essai raté après le premier, plancher 30 ; solution consultable, mais une mission « vue » rapporte 0. Seul le meilleur score compte. | livré | `docs/uml/etats-mission.md` |
| EF-10 | Soutenances de fin de semaine : questions construites à partir des résultats réels du joueur. | livré | missions `demandeur = jury` |
| EF-11 | Compétences : 93 compétences en 13 domaines, chacune reliée à un cours ; maîtrise = moyenne des scores des missions qui la travaillent (modifiée par l'entraînement, R-EL-30). | livré, à étendre | `competences.py`, `partie.maitrise` |
| EF-12 | Parties : plusieurs parties, reprise à la dernière mission, sauvegarde automatique dans `sauvegardes/<id>/`. Supprimer une partie efface toutes les copies du fichier du joueur, copie d'import comprise (`R-SEC-13`). | livré, effacement à compléter | `partie.py` |
| EF-13 | Onglet Données : explorer la version de travail du fichier. | livré | `web/js/donnees.js` |
| EF-14 | Entraînement libre : exercices courts par compétence, tirés sur le fichier de la partie, pour retravailler un point faible. | à construire (T04) | `docs/specs/entrainement-libre.md` |
| EF-15 | Cours dans le jeu : 20 notebooks du jeu, un par thème (notion du métier), tirés et adaptés de `cours/`, lisibles par un non-développeur (texte, code commenté, résultat, figures, lexique en infobulle) ; chaque compétence ouvre sa section, chaque section renvoie à ses missions ; bibliothèque et recherche. Plus aucune lecture hors du projet ni ouverture d'application externe (`R-SEC-14`). | à construire (T09) | `docs/specs/cours.md` |
| EF-16 | Fichiers de la partie : le joueur ajoute à sa partie d'autres fichiers (csv, tsv, txt, json, 100 Mo au plus) par un bouton ou par copie dans le dossier de la partie, et les lit depuis son code par `FICHIERS / "nom"`. Effacés avec la partie. | à construire (T11) | R-NO-16, R-NO-17 |
| EF-17 | Erreurs expliquées : toute erreur Python du joueur s'affiche en langage courant (ce qui s'est passé, pourquoi, comment avancer, ligne en cause, lien de cours), sans donner la solution, message d'origine replié ; avertissements distingués ; tout message d'erreur du jeu dit ce qui s'est passé, pourquoi et que faire, sans trace ni texte d'exception brut ; guide des erreurs dans l'aide. | partiel (explications de `rendu.py`), à construire | `docs/specs/erreurs-expliquees.md` |
| EF-18 | Scénario introduit : premier jour au cabinet, dossiers clients présentés avec leur contexte métier, lettre du client, ordre de mission après le cadrage, récit des chapitres, transitions et épilogue ; fiche du dossier pour un fichier importé. | à construire | `docs/specs/scenario-intro.md` |

## 4. Exigences non fonctionnelles

| Id | Exigence |
|---|---|
| ENF-01 | Lancement par `lancer.bat` (vaut « sans installation », décision de Fef n° 2) ; commande de référence dans `docs/stack.md`. Le lancement ouvre une adresse qui porte un secret tiré à chaque lancement (`R-SEC-02`) : un favori ne suffit plus, on relance `lancer.bat`. |
| ENF-02 | Tout est local : serveur sur `127.0.0.1` seulement, aucune requête réseau sortante, aucune ressource en ligne (pas de CDN, de police distante, de télémétrie) (`R-SEC-16`). |
| ENF-03 | Le jeu (serveur, page, cours) ne lit ni n'écrit hors du dossier du projet, hors fichier choisi par le joueur dans le sélecteur du navigateur (décisions de Fef n° 5 et 6). Le code du joueur, dans le noyau, ne lit que le système, l'interpréteur, `mission_data/` et le dossier de sa partie (`R-SEC-25`, niveau B obligatoire) ; il n'écrit que dans son dossier de travail (R-NO-05) et dans les emplacements « faible intégrité » du profil que Windows lui laisse (`R-SEC-18`). Un fichier extérieur se copie dans la partie (EF-16). |
| ENF-04 | Interface entièrement en français ; nombres de l'interface avec virgule décimale, données affichées avec le point (décision de Grapho, à valider : D-01). |
| ENF-05 | Robustesse : chaque mission jouable passe sa solution officielle et refuse sa réponse fausse plausible sur les 7 CSV de `tests/jeux/` (banc). |
| ENF-06 | Une erreur du joueur (code faux, boucle infinie, noyau mort, mémoire du noyau dépassée, programme ou connexion refusés par le bac à sable, réponse trop volumineuse ou invalide, figures en excès, objet non relisible) n'arrête jamais le jeu : message expliqué, noyau redémarré si besoin, cellules gardées, partie intacte (R-NO-08 à R-NO-12, `R-SEC-19`, `R-SEC-22`). |
| ENF-07 | Les tests n'écrivent jamais dans `sauvegardes/` (`MISSION_DATA_SAUVEGARDES`). |
| ENF-08 | Mémoire : au plus un noyau de mission par partie ouverte et un seul noyau d'entraînement pour tout le jeu (ADR-0001). |
| ENF-09 | Rendu au niveau d'un produit : charte globale et maquettes de tous les écrans (T05), jugées sur captures. |
| ENF-10 | Sécurité : exigences `R-SEC-01` à `R-SEC-28` de `docs/securite/menaces.md` (Securo), dont l'API locale protégée (`Host`, secret de session, `Origin`, CSP : `R-SEC-01` à `03`, `10`), à faire en T10 avant tout autre ticket qui touche `serveur.py`. Les nouvelles routes (entraînement, cours) y sont soumises. |
| ENF-11 | Compréhension : `docs/criteres-comprehension.md` satisfait sur captures. |
| ENF-12 | **Noyau en bac à sable** (décision de Fef, 2026-12-21) : tout code du joueur s'exécute dans un noyau confiné, de partie ou d'entraînement ; sans confinement prouvé, aucun code n'est exécuté, sans exception : ni option ni réglage ne l'autorise (R-NO-04, D-47). Aucun objet ne revient du noyau au serveur par un mécanisme qui exécute du code. Confinement en un seul mécanisme (niveaux A et B réunis : jeton restreint à faible intégrité, ADR-0003 n° 1) : écriture limitée au dossier de travail ; lecture limitée au jeu et à la partie, sauf ce que Windows ouvre à tous les comptes (lecture résiduelle, D-32) ; aucun programme lancé depuis le noyau, `n_jobs` par fils (R-NO-09, D-26) ; mémoire bornée (R-NO-18). Réseau : noyaux lancés directement sur une copie de l'interpréteur (mode isolé par un `._pth` écrit par le serveur), vérifiée par le serveur, que bloquent deux règles de pare-feu posées une fois par Fef en administrateur ; l'état est **mesuré** par une sonde à chaque démarrage : « connexions directes bloquées » (jamais « réseau coupé », D-27) ou « réseau ouvert » affiché (R-NO-15). Le jeu dit exactement ce que le bac à sable protège et ce qu'il ne protège pas (lecture résiduelle, DNS, `\\serveur`, services locaux), même texte dans l'aide et le `README.md` (R-NO-13, textes T-1 à T-H). Règles : `docs/specs/noyau.md` (R-NO) ; sécurité : `R-SEC-12`, `R-SEC-17` à `R-SEC-28` ; choix : ADR-0003. |

## 5. Contraintes

- Python 3.10 ou plus récent, Windows 10 (Famille comprise), sans droits d'administrateur ; navigateur Edge ou Chrome récent.
- Le bac à sable n'ajoute aucune dépendance (`ctypes`) et n'écrit rien hors du projet pour se mettre en place (`menaces.md` §9).
- Interface sans étape de compilation ; CodeMirror embarqué (`web/vendor/codemirror.js`).
- `cours/` reste hors dépôt (décision de Fef n° 5) : seuls les cours adaptés, écrits dans le projet, sont livrés.

## 6. Critères d'acceptation

| Id | Critère | Vérification |
|---|---|---|
| CA-01 | EF-01 à EF-13 : le parcours accueil → cadrage → mission réussie → compétences passe sur `assurance.csv`, `titanic.csv` et `ventes.csv`. | `outils/captures.py`, `outils/captures_code.py` |
| CA-02 | ENF-05 : banc complet sans échec. | `python -X utf8 -m tests.banc tous` |
| CA-03 | `pytest -q tests` vert, tests des règles `R-EL-…` et `R-CO-…` compris. | Testo |
| CA-04 | EF-14 : critères de `docs/specs/entrainement-libre.md` §Acceptation. | banc d'entraînement + parcours |
| CA-05 | EF-15 : critères de `docs/specs/cours.md` §Acceptation ; aucun chemin hors projet dans le code (`grep DevIA`, `grep MISSION_DATA_COURS`, `grep startfile` vides, hors `preambule_noyau.py` : A-CO-04). | Testo |
| CA-06 | ENF-09, ENF-11 : verdict favorable de Grapho sur les captures de tous les écrans. | Grapho |
| CA-07 | ENF-10 : audit de Securo sans point bloquant (T06). | Securo |
| CA-08 | ENF-12 : critères A-NO-01 à A-NO-11 de `docs/specs/noyau.md` ; banc complet vert avec le noyau confiné. | Testo, Securo |
| CA-09 | EF-17 : critères A-ER-01 à A-ER-07 de `docs/specs/erreurs-expliquees.md`. | Testo, Grapho |
| CA-10 | EF-18 : critères A-SC-01 à A-SC-05 de `docs/specs/scenario-intro.md`. | Testo, Grapho |
