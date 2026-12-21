# ADR-0003 : noyau confiné et format d'échange sans pickle

Statut : accepté pour le principe (décision de Fef, chat, 2026-12-21 18:42 : « Le noyau est dans un bac à sable ») ; mécanisme proposé par Securo et Concepto, à valider : D-10 à D-13.

## Contexte

Le noyau exécute le code du joueur, et des cellules collées depuis un cours ou ailleurs, sous le compte du joueur, au même niveau que le serveur (`noyau.py:58-75`). Il renvoie ses valeurs au serveur par `pickle` (`noyau.py:40-41,165,179`) et le serveur relit des modèles par `joblib.load` (`semaine3.py:1195`) : un objet du joueur peut donc exécuter du code **dans le serveur**, ce qui annule tout confinement du noyau. Contraintes : Windows 10 Famille, sans administrateur, sans dépendance nouvelle, aucune écriture hors du projet (`menaces.md` §9).

## Décision

1. **Confinement Windows, niveau A obligatoire** : jeton à faible intégrité, Job Object (arrêt à la fermeture, plafonds de mémoire et de processus, restrictions d'interface), dossier de travail étiqueté, environnement en liste fermée, contrôle sur le processus réel avant tout code (`R-SEC-17` à `R-SEC-21`). Implémenté en `ctypes` (`advapi32`, `kernel32`), dans un module unique qui expose une seule opération « lancer un noyau confiné » et une « preuve de confinement » lue sur le processus.
2. **Niveau B (lecture confinée, `R-SEC-25`)** : adopté seulement si un prototype passe le banc complet sous jeton restreint.
3. **Pas de confinement, pas d'exécution** : hors Windows ou en cas d'échec, le noyau ne démarre pas, sauf option explicite `--noyau-non-isole` avec bandeau (R-NO-03, R-NO-04).
4. **Format d'échange noyau → serveur sans pickle** : JSON par ligne bornée ; tableaux NumPy non objet en octets avec type et forme ; `Series`, `DataFrame`, `Index` colonne par colonne ; décodage par liste fermée de types (R-NO-10). Le sens serveur → noyau (variables fournies) n'est pas concerné : le noyau peut faire confiance au serveur.
5. **Les objets restent dans le noyau** : estimateurs et pipelines sont interrogés sur place (R-NO-11) ; le HTML des tableaux est construit hors du noyau (`R-SEC-23`).

## Conséquences

- Le noyau de partie et le noyau d'entraînement (ADR-0001) passent par le même lanceur ; deux dossiers de travail distincts (R-NO-05).
- Toutes les vérifications qui lisaient un objet par pickle ou `joblib.load` sont réécrites (inventaire à faire par Codo sur les 120 appels `lire_ou_echec`) ; le banc complet le prouve.
- Le jeu ne tourne plus en exécution réelle hors Windows sans l'option ; le CDC le dit (§2, ENF-12).
- Démarrage du noyau un peu plus long ; premier graphique d'une partie plus lent (cache de polices dans `travail/`).
- Garanties limitées, et dites (`R-SEC-26`, R-NO-13) : réseau non coupé ; au niveau A, lecture des fichiers du compte possible.

## Rejeté

- **Filtre de pickle** (`Unpickler` à liste de classes) : contournable, fragile d'une version de pandas à l'autre.
- **Filtrer les modules dans le noyau** (`socket`, `os`…) : contourné par `ctypes`, pas une barrière.
- **AppContainer** : il faudrait ouvrir `C:\Python310` et `.venv` à son SID et créer un profil dans le registre (écritures hors du projet) ; chargement des bibliothèques natives incertain.
- **Windows Sandbox, conteneur, WSL, machine virtuelle** : installation ou activation hors du projet, droits d'administrateur ; contraire à ENF-01.
- **Pare-feu Windows, WFP** pour couper le réseau : administrateur requis ; laissé en option à Fef (question Q-01).
- **Python dans le navigateur (WebAssembly)** : changerait toute l'exécution et les bibliothèques du cours (LightGBM, XGBoost) ne sont pas garanties ; non évalué.
