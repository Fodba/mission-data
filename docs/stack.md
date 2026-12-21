# Mission Data : stack technique

Rétro-documentation de l'existant (`CONCEPTION.md` §Choix techniques, `requirements.txt`), plus les effets de l'analyse des menaces (`docs/securite/menaces.md` §8). Décisions nouvelles : `docs/adr/`.

## Lancer sans installation (ENF-01)

**Commande de référence** (Windows), depuis la racine du projet ou par double-clic :

```bat
lancer.bat
```

Au premier lancement, `lancer.bat` crée `.venv` et installe les dépendances d'exécution (`requirements.txt`) ; ensuite il lance `.venv\Scripts\python.exe -m mission_data` et ouvre le navigateur. Décision de Fef n° 2 (2026-12-21) : cela vaut « lancement sans installation ». Prérequis : Python 3.10 ou plus récent dans le `PATH`.

**Adresse à secret** (`R-SEC-02`, à construire en T10) : chaque lancement tire un secret ; le navigateur s'ouvre sur `http://127.0.0.1:<port>/` avec ce secret, que la page échange contre un cookie de session. L'adresse complète n'est affichée que dans la console de lancement. Un favori ou un onglet d'un lancement précédent ne fonctionne plus : on relance `lancer.bat`. Le `README.md` §Lancer sans installation est à mettre à jour en même temps (Piloto).

Équivalent manuel (autres systèmes, non garantis) : `python -m venv .venv`, `pip install -r requirements.txt`, `python -m mission_data`. Options : `--port <n>`, `--sans-navigateur` (l'adresse à secret est alors à copier depuis la console), `--noyau-non-isole` (développement ou système autre que Windows : noyau sans bac à sable, bandeau permanent ; R-NO-04). Hors Windows sans cette option, le jeu s'ouvre mais n'exécute aucun code (R-NO-03).

## Choix

| Couche | Choix | Justification |
|---|---|---|
| Langage, calcul | Python 3.10+, pandas 2.3, NumPy 2.2, scikit-learn 1.7, SciPy 1.15, statsmodels 0.15, imbalanced-learn 0.14, XGBoost 3.2, LightGBM 4.7, joblib 1.6 | les bibliothèques des notebooks 001 à 013 : le joueur écrit le même code qu'en cours, et le jeu recalcule avec les mêmes outils |
| Figures | matplotlib 3.10, seaborn 0.13 | idem ; style des figures fixé par `graphisme/charte-sorties.md` |
| Serveur | FastAPI 0.162 + uvicorn 0.54, `python-multipart` (import), à l'écoute de `127.0.0.1` seulement | API locale simple |
| Sécurité de l'API | middleware Starlette unique (T10) : contrôle de `Host` (`R-SEC-01`), secret de session en cookie `HttpOnly`, `SameSite=Strict` (`R-SEC-02`), contrôle d'`Origin` et en-tête propre à l'application sur toute requête non `GET` (`R-SEC-03`), CSP stricte et `nosniff` sur toutes les réponses (`R-SEC-10`) | le serveur exécute du Python : une page web ou un autre compte ne doit pas pouvoir l'appeler. Les tests fournissent hôte et secret par un réglage de test, jamais par une désactivation |
| Noyau d'exécution | un processus Python par partie (`noyau.py`, `noyau_worker.py`), variables gardées, délai, redémarrage ; un noyau d'entraînement unique (ADR-0001) ; lancé par `-u -s -m mission_data.noyau_worker` | le code du joueur ne peut ni bloquer ni faire tomber le serveur |
| Bac à sable du noyau | module de confinement en `ctypes` (`advapi32`, `kernel32`), **Windows seulement**, aucune dépendance : jeton à faible intégrité, `CreateProcessAsUserW` suspendu, Job Object, étiquette d'intégrité du dossier de travail, environnement en liste fermée, contrôle sur le processus réel (ADR-0003, `R-SEC-17` à `R-SEC-21`, `menaces.md` §9) ; niveau B obligatoire (jeton restreint, `R-SEC-25`). Noyau lancé sur une **copie de l'interpréteur réservée au noyau**, dans le projet et ignorée par git (le lanceur de `.venv` relance l'interpréteur du serveur), que bloque une règle de pare-feu sortante posée une fois par Fef en administrateur (`outils/pare-feu-noyau.ps1`, R-NO-15 ; emplacement et détection : Securo). Fichiers extérieurs : `sauvegardes/<pid>/fichiers/` (R-NO-16). Linux, macOS : pas de confinement, noyau refusé sauf `--noyau-non-isole` | décision de Fef ; `pywin32` absent et pas d'administrateur : `ctypes` est le seul moyen sans installation ; `subprocess.Popen` ne sait pas passer un jeton |
| Échanges noyau → serveur | JSON par ligne de taille bornée ; tableaux NumPy non objet en octets (type, forme) ; `Series`/`DataFrame`/`Index` colonne par colonne ; décodeur à liste fermée de types ; aucun `pickle`, `joblib.load`, `read_pickle`, `allow_pickle=True` côté serveur ; HTML des tableaux construit hors du noyau (ADR-0003, R-NO-10, R-NO-11, `R-SEC-12`, `R-SEC-22`, `R-SEC-23`) | un objet désérialisé par pickle exécute du code dans le serveur : sans ce format, le bac à sable se contourne |
| Interface | HTML, CSS et JavaScript sans compilation (`mission_data/web/`), routeur par `#/…` ; aucun script en ligne, aucun `on…=` (CSP) | aucune chaîne de build à installer |
| Éditeur | CodeMirror embarqué (`web/vendor/codemirror.js`, reconstruit par `outils/editeur/`, `npm run build`, rarement ; version notée, `R-SEC-15`) | coloration Python, hors ligne |
| Cours | 20 notebooks du jeu par thème : Markdown restreint avec cellules dans `mission_data/cours/`, lexique `lexique.md`, schémas PNG `figures/`, sorties pré-calculées `sorties/` produites par `outils/cours/generer.py` dans le noyau confiné ; rendu par `md()` échappé, CodeMirror lecture seule et `sorties.js` (ADR-0002, `docs/specs/cours.md`, `R-SEC-14`) | contenu versionné, sans dépendance, sans HTML interprété ; résultats justes sans exécution à la lecture |
| Sauvegardes | `sauvegardes/<id>/` (`partie.json`, `source.csv`, version abîmée) et `sauvegardes/_imports/` (noms générés, `R-SEC-07`), ignorés par git ; ailleurs par `MISSION_DATA_SAUVEGARDES` | une partie = un dossier ; sa suppression efface aussi la copie d'import (`R-SEC-13`) |
| Dépendances | `requirements.txt` = exécution seulement ; `requirements-dev.txt` = `-r requirements.txt` + `pytest`, `httpx`, `playwright` ; versions figées, audit `pip-audit` en recette (`R-SEC-15`) | le joueur n'installe pas les outils de test |
| Tests | pytest 9.2, httpx (client de test), banc `tests/banc.py` sur 7 CSV de `tests/jeux/`, parcours Playwright 1.66 avec Edge (`outils/captures*.py`) | le banc prouve chaque correction sur des fichiers variés |

## Commandes de vérification

Environnement de développement : `.venv\Scripts\python -m pip install -r requirements-dev.txt` (après la séparation de `R-SEC-15`). Dans le kit, passer par `node outils/lancer.mjs --agent <agent> -- …` (écritures dans le dossier temporaire du système) ; pytest avec `--basetemp .tmp/<agent>/pytest`.

| But | Commande |
|---|---|
| Tests unitaires | `.venv\Scripts\python -m pytest -q tests` |
| Banc ciblé | `.venv\Scripts\python -X utf8 -m tests.banc <jeu> <ids>` |
| Banc complet (≈ 0,55 Go, lancer seul) | `.venv\Scripts\python -X utf8 -m tests.banc tous` |
| Parcours et captures | `.venv\Scripts\python -X utf8 outils/captures.py` et `outils/captures_code.py` (adresse à secret à fournir après T10) |

## Points d'attention

- K-Means limité à un fil (OpenMP plus lent sur petites données) ; missions marquées `lourde`.
- Bac à sable : plafonds du Job Object validés par Fef (mémoire = min(2 Go, moitié de la mémoire physique) ; processus = cœurs + 2 ; R-NO-18), ajustables sur le banc ; `lancer.bat` crée ou met à jour la copie de l'interpréteur du noyau au premier lancement ; `TEMP`, `MPLCONFIGDIR`, `JOBLIB_TEMP_FOLDER` pointés dans le dossier de travail (`R-SEC-21`). Les tests du confinement tournent sous Windows ; le reste de la suite fournit un réglage de test, jamais une désactivation silencieuse.
- Aucune requête réseau sortante (`R-SEC-16`) : pas de CDN, de police distante ni de télémétrie, cours compris.
- Toute valeur du CSV insérée dans du code passe par `repr()` (`R-SEC-08`) ; toute valeur insérée dans la page passe par `esc()` (`R-SEC-09`). Vaut aussi pour les gabarits d'entraînement et le rendu des cours.
