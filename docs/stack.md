# Mission Data : stack technique

Rétro-documentation de l'existant (`CONCEPTION.md` §Choix techniques, `requirements.txt`), plus les effets de l'analyse des menaces (`docs/securite/menaces.md` §8, révisée T11 bis puis T13 : niveau B adopté). Décisions nouvelles : `docs/adr/`.

## Lancer sans installation (ENF-01)

**Commande de référence** (Windows), depuis la racine du projet ou par double-clic :

```bat
lancer.bat
```

Au premier lancement, `lancer.bat` crée `.venv` et installe les dépendances d'exécution (`requirements.txt`) ; ensuite il lance `.venv\Scripts\python.exe -m mission_data` et ouvre le navigateur. Décision de Fef n° 2 (2026-12-21) : cela vaut « lancement sans installation ». Prérequis : Python 3.10 ou plus récent dans le `PATH`. La copie de l'interpréteur du noyau (`noyau-python/`) n'est **pas** l'affaire de `lancer.bat` : le serveur la crée ou la vérifie avant chaque noyau (`R-SEC-27`).

**Adresse à secret** (`R-SEC-02` révisée) : chaque lancement tire un secret ; le navigateur s'ouvre sur `http://127.0.0.1:<port>/` avec ce secret, que la page échange contre un cookie de session et un **jeton de page** (remis une fois, dans le fragment de la redirection, gardé en `localStorage`) ; chaque appel `/api/*` porte ce jeton dans un en-tête propre à l'application. Un second onglet ouvert sur `/` fonctionne ; un favori ou un onglet d'un lancement précédent ne fonctionne plus (M-ER-04) : on relance `lancer.bat`. L'adresse complète n'est affichée que dans la console de lancement.

Équivalent manuel (autres systèmes, non garantis) : `python -m venv .venv`, `pip install -r requirements.txt`, `python -m mission_data`. Options : `--port <n>`, `--sans-navigateur` (l'adresse à secret est alors à copier depuis la console), `--noyau-non-isole` (développement ou système autre que Windows : noyau sans bac à sable, bandeau permanent ; R-NO-04). Hors Windows sans cette option, le jeu s'ouvre mais n'exécute aucun code (R-NO-03).

**Pare-feu du noyau** (une fois, facultatif mais recommandé) : `outils/pare-feu-noyau.ps1`, lancé en administrateur ; option de retrait ; mode d'emploi dans le `README.md` (R-NO-15, `R-SEC-27`).

## Choix

| Couche | Choix | Justification |
|---|---|---|
| Langage, calcul | Python 3.10+, pandas 2.3, NumPy 2.2, scikit-learn 1.7, SciPy 1.15, statsmodels 0.15, imbalanced-learn 0.14, XGBoost 3.2, LightGBM 4.7, joblib 1.6 | les bibliothèques des notebooks 001 à 013 : le joueur écrit le même code qu'en cours, et le jeu recalcule avec les mêmes outils |
| Figures | matplotlib 3.10, seaborn 0.13 | idem ; style des figures fixé par `graphisme/charte-sorties.md` |
| Serveur | FastAPI 0.162 + uvicorn 0.54, `python-multipart` (import, ajout de fichier), à l'écoute de `127.0.0.1` seulement ; `/docs`, `/redoc`, `/openapi.json` désactivés (`R-SEC-16`) | API locale simple |
| Sécurité de l'API | middleware Starlette unique (T10, `securite.py`) : contrôle de `Host` (`R-SEC-01`), secret de session en cookie `HttpOnly`, `SameSite=Strict`, plus jeton de page en en-tête (`R-SEC-02`), contrôle d'`Origin` et en-tête propre à l'application sur toute requête non `GET` (`R-SEC-03`), CSP stricte et `nosniff` sur toutes les réponses (`R-SEC-10`) | le serveur exécute du Python : une page web ou un autre compte ne doit pas pouvoir l'appeler. Les tests fournissent hôte, secret et jeton par un réglage de test, jamais par une désactivation |
| Noyau d'exécution | un processus Python par partie (`noyau.py`, `noyau_worker.py`), variables gardées, délai, redémarrage ; noyau d'entraînement à part (ADR-0001) ; noyau de génération des cours ; lancés **directement** sur `noyau-python\python.exe -u -B -m <module d'amorçage>` (le module installe le remède des tubes nommés, puis exécute `noyau_worker`) ; **jamais** par le lanceur de `.venv` (processus enfant) ni par `sys._base_executable` (ADR-0003 n° 3) | le code du joueur ne peut ni bloquer ni faire tomber le serveur |
| Copie de l'interpréteur | `noyau-python/` à la racine, ignoré par git : copie de l'interpréteur de base hors `site-packages` (`python.exe`, DLL de Python et du runtime, `DLLs\`, `Lib\`) ; fichier `python3XX._pth` (`python310._pth` pour Python 3.10) **écrit par le serveur** dans la copie, mode isolé sans `import site` : `Lib`, `DLLs`, chemin absolu de `.venv\Lib\site-packages`, racine du projet. Créée par le serveur au premier noyau ; **avant chaque noyau**, le serveur compare version, SHA-256 des exécutables et DLL **et contenu du `._pth`** à ce qu'il attend et les rétablit au même chemin s'ils diffèrent ; non inscriptible par tout noyau ; le serveur ne s'exécute jamais depuis elle (`R-SEC-27`) | une règle de pare-feu vise un programme : il faut un programme propre aux noyaux, à chemin stable, pour que la règle reste valide après une mise à jour de Python ; le `._pth` décide de `sys.path`, il entre donc dans l'empreinte |
| Bac à sable du noyau | module de confinement en `ctypes` (`advapi32`, `kernel32`), **Windows seulement**, aucune dépendance ; niveaux A et B réunis en un seul mécanisme (prototype T13, modules réutilisables : tableau « Réutilisable » de `docs/securite/prototype-niveau-b.md`) : jeton restreint (`CreateRestrictedToken`, SID commun + un SID par noyau, `R-SEC-25`) à faible intégrité, `CreateProcessAsUserW` suspendu avec `DETACHED_PROCESS`, handles limités aux trois tubes, politique « aucun processus enfant », Job Object (un processus actif, mémoire bornée, restrictions d'interface), étiquette d'intégrité du dossier de travail, environnement en liste fermée, bureau propre dans la station de service partagée, une ACE `0x20062` ajoutée au SID commun (`R-SEC-20` c, d), contrôle sur le processus réel puis sonde réseau (ADR-0003, `R-SEC-17` à `R-SEC-21`, `R-SEC-25`, `R-SEC-27`, `menaces.md` §9). Préambule : `joblib.parallel_config(backend="threading")` hors de tout `with`, dans le fil qui exécute les cellules (R-NO-09) ; copie du cache des polices. **Cache des polices de matplotlib** : construit une fois par le serveur, en JSON, dans `noyau-python\cache-matplotlib\` (lisible par le SID commun par héritage, inscriptible par aucun noyau, hors empreinte) ; chaque noyau le copie dans son `MPLCONFIGDIR` (R-NO-14). Fichiers extérieurs : `sauvegardes/<pid>/fichiers/` (R-NO-16, `R-SEC-28`). Linux, macOS : pas de confinement, noyau refusé sauf `--noyau-non-isole` | décision de Fef ; `pywin32` absent et pas d'administrateur : `ctypes` est le seul moyen sans installation ; `subprocess.Popen` ne sait pas passer un jeton |
| Échanges noyau → serveur | JSON par ligne de taille bornée ; tableaux NumPy non objet en octets (type, forme) ; `Series`/`DataFrame`/`Index` colonne par colonne ; décodeur à liste fermée de types ; aucun `pickle`, `joblib.load`, `read_pickle`, `allow_pickle=True` côté serveur ; HTML des tableaux construit hors du noyau (ADR-0003, R-NO-10, R-NO-11, `R-SEC-12`, `R-SEC-22`, `R-SEC-23`) | un objet désérialisé par pickle exécute du code dans le serveur : sans ce format, le bac à sable se contourne |
| Interface | HTML, CSS et JavaScript sans compilation (`mission_data/web/`), routeur par `#/…` ; aucun script en ligne, aucun `on…=` (CSP) ; `api()` (`web/js/outils.js`) ajoute l'en-tête du jeton à chaque appel | aucune chaîne de build à installer |
| Éditeur | CodeMirror embarqué (`web/vendor/codemirror.js`, reconstruit par `outils/editeur/`, `npm run build`, rarement ; version notée, `R-SEC-15`) | coloration Python, hors ligne |
| Cours | 20 notebooks du jeu par thème : Markdown restreint avec cellules dans `mission_data/cours/`, lexique `lexique.md`, schémas PNG `figures/` (aux conditions de `R-SEC-14`, R-CO-14 ; pas de SVG), sorties pré-calculées `sorties/` produites par `outils/cours/generer.py` dans le noyau confiné ; rendu par `md()` échappé, CodeMirror lecture seule et `sorties.js` (ADR-0002, `docs/specs/cours.md`) | contenu versionné, sans dépendance, sans HTML interprété ; résultats justes sans exécution à la lecture |
| Sauvegardes | `sauvegardes/<id>/` (`partie.json`, `source.csv` copie intacte lue par le serveur seul, `dossier_client.csv` version abîmée lue par le noyau (R-NO-07), `fichiers/`, `travail/`, `entrainement/`), `sauvegardes/_imports/` (noms générés, `R-SEC-07`) et `sauvegardes/_cours/` (génération), ignorés par git ; `MISSION_DATA_SAUVEGARDES` doit rester dans le dossier du projet quand le bac à sable est actif (hypothèse prudente, D-31) | une partie = un dossier ; sa suppression efface aussi la copie d'import (`R-SEC-13`) ; aucun droit posé hors du projet (ADR-0003 n° 2) |
| Dépendances | `requirements.txt` = exécution seulement ; `requirements-dev.txt` = `-r requirements.txt` + `pytest`, `httpx`, `playwright` ; versions figées, audit `pip-audit` en recette (`R-SEC-15`) ; le bac à sable n'ajoute aucune dépendance | le joueur n'installe pas les outils de test |
| Tests | pytest 9.2, httpx (client de test), banc `tests/banc.py` sur 7 CSV de `tests/jeux/`, parcours Playwright 1.66 avec Edge (`outils/captures*.py`) | le banc prouve chaque correction sur des fichiers variés |

## Commandes de vérification

Environnement de développement : `.venv\Scripts\python -m pip install -r requirements-dev.txt` (après la séparation de `R-SEC-15`). Dans le kit, passer par `node outils/lancer.mjs --agent <agent> -- …` (écritures dans le dossier temporaire du système) ; pytest avec `--basetemp .tmp/<agent>/pytest`.

| But | Commande |
|---|---|
| Tests unitaires | `.venv\Scripts\python -m pytest -q tests` |
| Banc ciblé | `.venv\Scripts\python -X utf8 -m tests.banc <jeu> <ids>` |
| Banc complet (≈ 0,55 Go, lancer seul ; sous le noyau confiné : `R-SEC-25`) | `.venv\Scripts\python -X utf8 -m tests.banc tous` |
| Parcours et captures | `.venv\Scripts\python -X utf8 outils/captures.py` et `outils/captures_code.py` (hôte, secret et jeton par réglage de test) |

## Points d'attention

- K-Means limité à un fil (OpenMP plus lent sur petites données) ; missions marquées `lourde`.
- Bac à sable : mémoire = min(2 Go, moitié de la mémoire physique) (R-NO-18), ajustable sur le banc ; ligne du protocole bornée à 256 Mo par défaut (R-NO-12) ; aucun processus enfant (D-26), `n_jobs` par fils ; `JOBLIB_MULTIPROCESSING` jamais posé (il ramènerait `n_jobs` à 1) ; lecture résiduelle de ce que Windows ouvre à tous les comptes (D-32, R-NO-13) ; `TEMP`, `TMP`, `MPLCONFIGDIR`, `JOBLIB_TEMP_FOLDER`, `USERPROFILE`, `HOME`, `APPDATA`, `LOCALAPPDATA` pointés dans le dossier de travail (`R-SEC-21`). Droits sur `.venv/` posés une fois (des dizaines de milliers de fichiers), puis contrôlés par échantillon. Les tests du confinement tournent sous Windows ; le reste de la suite fournit un réglage de test, jamais une désactivation silencieuse.
- `.gitignore` : ajouter `noyau-python/` (Piloto).
- Aucune requête réseau sortante du jeu lui-même (`R-SEC-16`) : pas de CDN, de police distante ni de télémétrie, cours compris. Le code du joueur, lui, n'est bloqué que si la sonde le constate (R-NO-15).
- Toute valeur du CSV ou nom de fichier de `fichiers/` inséré dans du code passe par `repr()` (`R-SEC-08`) ; toute valeur insérée dans la page passe par `esc()` (`R-SEC-09`). Vaut aussi pour les gabarits d'entraînement et le rendu des cours.
