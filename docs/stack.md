# Mission Data : stack technique

Rétro-documentation de l'existant (`CONCEPTION.md` §Choix techniques, `requirements.txt`). Les décisions nouvelles sont dans `docs/adr/`.

## Lancer sans installation (ENF-01)

**Commande de référence** (Windows) : double-cliquer sur `lancer.bat`, ou depuis la racine du projet :

```bat
lancer.bat
```

Au premier lancement, `lancer.bat` crée `.venv` et installe `requirements.txt` ; ensuite il lance `.venv\Scripts\python.exe -m mission_data` et ouvre `http://127.0.0.1:8765/`. Décision de Fef n° 2 (2026-12-21) : cela vaut « lancement sans installation ». Prérequis : Python 3.10 ou plus récent dans le `PATH`.

Équivalent manuel (autres systèmes, non garantis) : `python -m venv .venv`, `pip install -r requirements.txt`, `python -m mission_data`. Options : `--port <n>`, `--sans-navigateur`.

## Choix

| Couche | Choix | Justification |
|---|---|---|
| Langage, calcul | Python 3.10+, pandas 2.3, NumPy 2.2, scikit-learn 1.7, SciPy 1.15, statsmodels 0.15, imbalanced-learn 0.14, XGBoost 3.2, LightGBM 4.7, joblib 1.6 | les bibliothèques des notebooks 001 à 013 : le joueur écrit le même code qu'en cours, et le jeu recalcule avec les mêmes outils |
| Figures | matplotlib 3.10, seaborn 0.13 | idem ; style des figures fixé par `graphisme/charte-sorties.md` |
| Serveur | FastAPI 0.162 + uvicorn 0.54, `python-multipart` (import de fichier) | API locale simple, sur `127.0.0.1:8765` |
| Noyau d'exécution | un processus Python par partie (`noyau.py`, `noyau_worker.py`), variables gardées, délai, redémarrage ; un noyau d'entraînement unique (ADR-0001) | le code du joueur ne peut pas bloquer ni faire tomber le serveur |
| Interface | HTML, CSS et JavaScript sans compilation (`mission_data/web/`), routeur par `#/…` | aucune chaîne de build à installer |
| Éditeur | CodeMirror embarqué (`web/vendor/codemirror.js`, reconstruit par `outils/editeur/`, `npm run build`, rarement) | coloration Python, hors ligne |
| Cours | Markdown restreint dans `mission_data/cours/`, rendu par l'interface (ADR-0002) | contenu versionné, lisible et relu comme du texte, sans dépendance |
| Sauvegardes | `sauvegardes/<id>/` (`partie.json`, `source.csv`, version abîmée), ignoré par git ; ailleurs par `MISSION_DATA_SAUVEGARDES` | une partie = un dossier, facile à supprimer |
| Tests | pytest 9.2, httpx (client de test), banc `tests/banc.py` sur 7 CSV de `tests/jeux/`, parcours Playwright 1.66 avec Edge (`outils/captures*.py`) | le banc prouve chaque correction sur des fichiers variés |

## Commandes de vérification

Dans le kit, passer par `node outils/lancer.mjs --agent <agent> -- …` (écritures dans le dossier temporaire du système) ; pytest avec `--basetemp .tmp/<agent>/pytest`.

| But | Commande |
|---|---|
| Tests unitaires | `.venv\Scripts\python -m pytest -q tests` |
| Banc ciblé | `.venv\Scripts\python -X utf8 -m tests.banc <jeu> <ids>` |
| Banc complet (≈ 0,55 Go, lancer seul) | `.venv\Scripts\python -X utf8 -m tests.banc tous` |
| Parcours et captures | `.venv\Scripts\python -X utf8 outils/captures.py` et `outils/captures_code.py` |

## Points d'attention

- K-Means limité à un fil (OpenMP plus lent sur petites données) ; missions marquées `lourde`.
- `pytest` et `playwright` sont dans `requirements.txt` : le joueur les installe aussi (≈ dette, voir D-09).
- Pas d'accès réseau sortant ; aucune ressource en ligne (ENF-02).
