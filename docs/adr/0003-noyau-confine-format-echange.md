# ADR-0003 : noyau confiné et format d'échange sans pickle

Statut : **accepté** (Fef, chat, 2026-12-21 18:42 : « Le noyau est dans un bac à sable » ; 19:42 : pare-feu accepté, lecture isolée, fichiers extérieurs copiés dans le dossier du noyau, plafonds acceptés). **Révisé T11 bis** (2026-12-21, `menaces.md` §7 révisé) : n° 3 précisé, n° 8 changé (aucun processus enfant au lieu de « cœurs + 2 ») : **à valider** (D-26, D-27). Mécanisme : Securo (`menaces.md` §7, §9).

## Contexte

Le noyau exécute le code du joueur, et des cellules collées depuis un cours ou ailleurs, sous le compte du joueur, au même niveau que le serveur (`noyau.py:58-75`). Il renvoie ses valeurs au serveur par `pickle` (`noyau.py:40-41,165,179`) et le serveur relit des modèles par `joblib.load` (`semaine3.py:1195`) : un objet du joueur peut donc exécuter du code **dans le serveur**, ce qui annule tout confinement. Contraintes : Windows 10 Famille, joueur sans administrateur, sans dépendance nouvelle, aucune écriture hors du projet (`menaces.md` §9).

## Décision

1. **Confinement Windows, niveaux A et B obligatoires.** Niveau A : jeton à faible intégrité, Job Object (arrêt à la fermeture, plafonds, restrictions d'interface), dossier de travail étiqueté, environnement en liste fermée, contrôle sur le processus réel avant tout code (`R-SEC-17` à `R-SEC-21`). Niveau B : jeton restreint, un SID par noyau, lecture limitée au système, à l'interpréteur, à `mission_data/`, `exemples/` et au dossier de la partie (`R-SEC-25`). Implémenté en `ctypes` (`advapi32`, `kernel32`), dans un module unique : « lancer un noyau confiné » et « preuve de confinement » lue sur le processus.
2. **Si le prototype du niveau B bloque une bibliothèque** (DLL, données de pandas, scikit-learn, LightGBM…) : on ajoute des droits de lecture sur des dossiers **du projet** seulement ; si cela ne suffit pas, retour à Fef. On n'exécute jamais au niveau A seul.
3. **Réseau** (`R-SEC-27`, R-NO-15). `.venv\Scripts\python.exe` n'est qu'un lanceur qui relance l'interpréteur de base, celui du serveur : bloquer celui-ci couperait le serveur. Tout noyau tourne donc sur une **copie de l'interpréteur** dans le projet, `noyau-python/` (ignorée par git, hors `site-packages`), lancée directement ; **le serveur la vérifie** (version, empreintes) et la recopie au même chemin avant chaque noyau. Le script `outils/pare-feu-noyau.ps1`, lancé **une fois** par Fef en administrateur, pose deux règles de blocage, **sortante et entrante** (sans règle entrante, Windows proposerait au joueur d'autoriser le programme), sur cette copie seule. **Preuve par sonde** à chaque démarrage de noyau, jamais par lecture des règles (pare-feu désactivé, autre produit, projet déplacé). Promesse : « **connexions directes bloquées** », jamais « réseau coupé » : DNS, chemins `\\serveur` et services locaux restent hors d'atteinte d'une règle par programme (D-27). Sans règle effective, le jeu fonctionne et affiche « réseau ouvert ».
4. **Fichiers extérieurs** : le noyau ne lit aucun fichier du compte. Le joueur copie un fichier dans la partie (bouton du jeu ou copie manuelle) ; il est rangé dans `sauvegardes/<pid>/fichiers/`, écrit par le serveur, lisible et non inscriptible par le noyau (R-NO-16, `R-SEC-28`). Pas dans `travail/` : le serveur n'y écrit jamais (`R-SEC-24`).
5. **Pas de confinement prouvé, pas d'exécution** : hors Windows, sur un disque sans droits persistants ou en cas d'échec d'une étape, le noyau ne démarre pas, sauf option explicite `--noyau-non-isole` avec bandeau (R-NO-02 à R-NO-04).
6. **Format d'échange noyau → serveur sans pickle** : JSON par ligne bornée ; tableaux NumPy non objet en octets avec type et forme ; `Series`, `DataFrame`, `Index` colonne par colonne ; décodage par liste fermée de types (R-NO-10). Le sens serveur → noyau n'est pas concerné.
7. **Les objets restent dans le noyau** : estimateurs et pipelines interrogés sur place (R-NO-11) ; HTML des tableaux construit hors du noyau (`R-SEC-23`).
8. **Plafonds** : mémoire = min(2 Go, moitié de la mémoire physique), ajustable sur le banc ; **un seul processus, aucun processus enfant** (politique posée au lancement, `R-SEC-19`), qui remplace le plafond « cœurs + 2 » validé par Fef (D-26) : une règle de pare-feu vise un programme, un programme lancé depuis une cellule (`curl.exe`, PowerShell) y échapperait. `n_jobs` passe par des fils (`joblib` réglé par le préambule).

## Conséquences

- Les trois noyaux (partie, entraînement, génération des cours) passent par le même lanceur ; dossiers de travail et SID distincts (R-NO-05).
- Toutes les vérifications qui lisaient un objet par pickle ou `joblib.load` sont réécrites (inventaire par Codo sur les appels `lire_ou_echec`) ; le banc complet le prouve.
- Un fichier que le joueur veut lire doit d'abord être copié dans la partie : le jeu l'explique au moment de l'erreur (M-NO-10).
- Le projet contient `noyau-python/` (taille du dossier de travail, pas du dépôt git).
- Un code qui lance un programme échoue (M-NO-05) ; aucune mission actuelle n'en lance (vérifié par Securo dans `missions/`).
- Hors Windows, pas d'exécution réelle sans l'option ; le CDC le dit (§2, ENF-12).
- Premier démarrage d'un noyau plus long (copie de l'interpréteur, droits sur `.venv/`, cache de polices dans le dossier de travail).
- Garanties restantes à dire (`R-SEC-26`, R-NO-13) : réseau ouvert tant que la sonde ne constate pas le blocage ; même bloqué, DNS, `\\serveur`, services locaux et fichiers lisibles par tous les comptes.

## Rejeté

- **Niveau A seul avec réserve affichée** : refusé par Fef (« isolé »).
- **Lecture d'un fichier extérieur par un chemin libre** : contraire au niveau B ; la copie dans la partie suffit (Fef).
- **Plafond de processus (« cœurs + 2 »)**, avec ou sans surveillance des programmes lancés : un programme lancé échappe à la règle de pare-feu, et agit avant d'être arrêté.
- **Règle de pare-feu par utilisateur ou par SID ; règles sur chaque programme du système** : non vérifiable ici ; liste jamais complète.
- **Filtre de pickle** (`Unpickler` à liste de classes) : contournable, fragile d'une version de pandas à l'autre.
- **Filtrer les modules dans le noyau** (`socket`, `os`…) : contourné par `ctypes`.
- **AppContainer** : il faudrait ouvrir l'interpréteur de base et `.venv` à son SID et créer un profil dans le registre (écritures hors du projet).
- **Windows Sandbox, conteneur, WSL, machine virtuelle** : installation ou activation hors du projet ; contraire à ENF-01.
- **Python dans le navigateur (WebAssembly)** : bibliothèques du cours (LightGBM, XGBoost) non garanties ; non évalué.
