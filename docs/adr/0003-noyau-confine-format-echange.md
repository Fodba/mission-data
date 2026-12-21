# ADR-0003 : noyau confiné et format d'échange sans pickle

Statut : **accepté** (Fef, chat, 2026-12-21 18:42 : « Le noyau est dans un bac à sable » ; 19:42 : pare-feu accepté, lecture isolée, fichiers extérieurs copiés dans le dossier du noyau, plafonds acceptés). Mécanisme : Securo (`menaces.md` §7, §9).

## Contexte

Le noyau exécute le code du joueur, et des cellules collées depuis un cours ou ailleurs, sous le compte du joueur, au même niveau que le serveur (`noyau.py:58-75`). Il renvoie ses valeurs au serveur par `pickle` (`noyau.py:40-41,165,179`) et le serveur relit des modèles par `joblib.load` (`semaine3.py:1195`) : un objet du joueur peut donc exécuter du code **dans le serveur**, ce qui annule tout confinement. Contraintes : Windows 10 Famille, joueur sans administrateur, sans dépendance nouvelle, aucune écriture hors du projet (`menaces.md` §9).

## Décision

1. **Confinement Windows, niveaux A et B obligatoires.** Niveau A : jeton à faible intégrité, Job Object (arrêt à la fermeture, plafonds, restrictions d'interface), dossier de travail étiqueté, environnement en liste fermée, contrôle sur le processus réel avant tout code (`R-SEC-17` à `R-SEC-21`). Niveau B : jeton restreint, lecture limitée au système, à l'interpréteur, à `mission_data/` et au dossier de la partie (`R-SEC-25`). Implémenté en `ctypes` (`advapi32`, `kernel32`), dans un module unique : « lancer un noyau confiné » et « preuve de confinement » lue sur le processus.
2. **Si le prototype du niveau B bloque une bibliothèque** (DLL, données de pandas, scikit-learn, LightGBM…) : on ajoute des droits de lecture sur des dossiers **du projet** seulement ; si cela ne suffit pas, retour à Fef. On n'exécute jamais au niveau A seul.
3. **Réseau** : règle de pare-feu sortante, posée **une fois** par Fef en administrateur avec un script fourni (`outils/pare-feu-noyau.ps1`), sur un interpréteur **réservé au noyau**. Attention : `.venv\Scripts\python.exe` n'est qu'un lanceur qui relance l'interpréteur de base, le même que celui du serveur ; bloquer celui-ci couperait aussi le serveur. Il faut donc une vraie copie de l'interpréteur dans le projet (emplacement, mise à jour et détection de la règle : Securo). Sans la règle, le jeu fonctionne et l'affiche (R-NO-15).
4. **Fichiers extérieurs** : le noyau ne lit aucun fichier du compte. Le joueur copie un fichier dans la partie (bouton du jeu ou copie manuelle) ; il est rangé dans `sauvegardes/<pid>/fichiers/`, écrit par le serveur, lisible et non inscriptible par le noyau (R-NO-16). Pas dans `travail/` : le serveur n'y écrit jamais (`R-SEC-24`).
5. **Pas de confinement prouvé, pas d'exécution** : hors Windows ou en cas d'échec, le noyau ne démarre pas, sauf option explicite `--noyau-non-isole` avec bandeau (R-NO-03, R-NO-04).
6. **Format d'échange noyau → serveur sans pickle** : JSON par ligne bornée ; tableaux NumPy non objet en octets avec type et forme ; `Series`, `DataFrame`, `Index` colonne par colonne ; décodage par liste fermée de types (R-NO-10). Le sens serveur → noyau n'est pas concerné.
7. **Les objets restent dans le noyau** : estimateurs et pipelines interrogés sur place (R-NO-11) ; HTML des tableaux construit hors du noyau (`R-SEC-23`).
8. **Plafonds** : mémoire = min(2 Go, moitié de la mémoire physique) ; processus = cœurs + 2 (`menaces.md` §7 n° 4), ajustables sur le banc.

## Conséquences

- Noyau de partie et noyau d'entraînement (ADR-0001) passent par le même lanceur ; dossiers de travail distincts (R-NO-05).
- Toutes les vérifications qui lisaient un objet par pickle ou `joblib.load` sont réécrites (inventaire par Codo sur les appels `lire_ou_echec`) ; le banc complet le prouve.
- Un fichier que le joueur veut lire doit d'abord être copié dans la partie : le jeu l'explique au moment de l'erreur (M-NO-10).
- Le projet contient une copie de l'interpréteur pour le noyau (taille du dépôt de travail, pas du dépôt git : dossier ignoré).
- Hors Windows, pas d'exécution réelle sans l'option ; le CDC le dit (§2, ENF-12).
- Premier démarrage d'un noyau plus long (confinement, cache de polices dans `travail/`).
- Garantie restante à dire (`R-SEC-26`, R-NO-13) : réseau ouvert tant que la règle n'est pas posée.

## Rejeté

- **Niveau A seul avec réserve affichée** : refusé par Fef (« isolé »).
- **Lecture d'un fichier extérieur par un chemin libre** : contraire au niveau B ; la copie dans la partie suffit (Fef).
- **Filtre de pickle** (`Unpickler` à liste de classes) : contournable, fragile d'une version de pandas à l'autre.
- **Filtrer les modules dans le noyau** (`socket`, `os`…) : contourné par `ctypes`.
- **AppContainer** : il faudrait ouvrir l'interpréteur de base et `.venv` à son SID et créer un profil dans le registre (écritures hors du projet).
- **Windows Sandbox, conteneur, WSL, machine virtuelle** : installation ou activation hors du projet ; contraire à ENF-01.
- **Python dans le navigateur (WebAssembly)** : bibliothèques du cours (LightGBM, XGBoost) non garanties ; non évalué.
