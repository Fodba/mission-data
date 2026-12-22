"""T09 : outil de génération des sorties de cours (docs/specs/cours.md R-CO-11, R-CO-12, R-CO-13, R-CO-16 ;
R-NO-01 ; `R-SEC-14` c, `R-SEC-23`).

Contrat fixé par ces tests (un changement passe par Piloto) : `outils/cours/generer.py` expose
`generer_cours(source: Path, dossier_sorties: Path) -> dict`, qui exécute dans l'ordre les cellules exécutables du
cours `source` dans **un** noyau confiné (`mission_data.noyau.Noyau`), puis écrit `<dossier_sorties>/<nom>.json`
(format de `tests/outils_cours.py`) et les figures en PNG dans `<dossier_sorties>/<nom>/`, et rend ce qu'il a
écrit. Les fichiers de `exemples/` se lisent par leur nom seul (`pd.read_csv("assurance.csv")`). Une cellule en
erreur arrête la génération par une exception, sans rien écrire. En ligne de commande :
`python -X utf8 outils/cours/generer.py [<id>…]` régénère `mission_data/cours/sorties/` (non testé ici : c'est
la même fonction sur les 20 cours, campagne de recette A-CO-03).
"""
from __future__ import annotations

import importlib.util
import json
import os

import pytest

from .outils_cours import RACINE, analyser, blocs_interdits, empreinte, NOM_IMAGE

pytestmark = pytest.mark.skipif(os.name != "nt", reason="noyau confiné : Windows seulement (ADR-0003)")

COURS_ESSAI = """# Essai
## Ouverture {#intro}
### De quoi parle ce cours
Un essai.
## Lire {#pd.lecture}
### En pratique
```python
# on lit le fichier d'exemple par son nom
import os
import pandas as pd
df = pd.read_csv("assurance.csv")
print(f"{len(df)} {os.getpid()}")
```
```python illustratif
# jamais exécutée : elle lancerait un programme
import subprocess
subprocess.run(["calc"])
```
```python
# la variable de la cellule précédente sert ici
moyenne_age = round(df["age"].mean(), 1)
moyenne_age
```
```python
# une figure
import matplotlib.pyplot as plt
plt.plot([1, 2, 3], [1, 4, 9])
plt.title("essai")
```
## Sources {#sources}
- adapté pour Mission Data
"""


def _generer():
    chemin = RACINE / "outils" / "cours" / "generer.py"
    assert chemin.is_file(), "outil absent : outils/cours/generer.py (R-CO-13)"
    spec = importlib.util.spec_from_file_location("generer_cours_du_projet", chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def generer(tmp_path, monkeypatch):
    monkeypatch.setenv("MISSION_DATA_SAUVEGARDES", str(tmp_path / "sauvegardes"))
    return _generer()


def test_rco13_generation_dans_le_noyau_confine_avec_empreintes(generer, tmp_path, monkeypatch):
    """R-CO-13, R-CO-11, R-CO-12, R-NO-01 : les cellules exécutables s'exécutent dans l'ordre, dans un noyau
    (processus distinct du serveur), en partageant leurs variables ; l'exemple se lit par son nom ; la cellule
    illustrative n'est ni exécutée ni enregistrée ; chaque entrée porte l'empreinte de son code ; la figure est un
    PNG rangé à part, sans métadonnées hors `Software`, et aucune clé `html` n'est enregistrée (`R-SEC-23`)."""
    import mission_data.noyau as N

    executions = []
    vrai = N.Noyau.executer

    def espion(self, code, *a, **k):
        executions.append(code)
        return vrai(self, code, *a, **k)
    monkeypatch.setattr(N.Noyau, "executer", espion)

    source = tmp_path / "essai.md"
    source.write_text(COURS_ESSAI, encoding="utf-8")
    sorties = tmp_path / "sorties"
    rendu = generer.generer_cours(source, sorties)

    ecrit = json.loads((sorties / "essai.json").read_text(encoding="utf-8"))
    assert rendu == ecrit
    executables = [c for c in analyser("essai", COURS_ESSAI).cellules if not c.illustratif]
    assert [e["empreinte"] for e in ecrit["cellules"]] == [empreinte(c.code) for c in executables]
    assert ecrit["cours"] == "essai"
    assert not any("subprocess" in code for code in executions), "cellule illustrative exécutée"
    assert all(any(c.code in x or x in c.code for x in executions) for c in executables), "exécution hors Noyau"

    lecture, moyenne, figure = ecrit["cellules"]
    texte = "".join(s.get("contenu", "") for s in lecture.get("sorties", []) if s.get("type") == "texte")
    nombre, pid = texte.split()
    assert nombre == "1338"
    assert int(pid) != os.getpid(), "cellule exécutée dans le processus du serveur (R-NO-01)"
    assert moyenne["resultat"]["exact"] == "39.2"
    assert not any(e.get("erreur") for e in ecrit["cellules"])
    assert "html" not in json.dumps(ecrit)

    noms = figure["figures"]
    assert len(noms) == 1 and NOM_IMAGE.match(noms[0])
    png = (sorties / "essai" / noms[0]).read_bytes()
    assert blocs_interdits(png) == []
    assert sorted(p.name for p in (sorties / "essai").iterdir()) == noms


def test_rco13_cellule_en_erreur_arrete_la_generation_sans_rien_ecrire(generer, tmp_path):
    """A-CO-03 : un cours dont une cellule échoue n'a pas de sortie enregistrée (pas de résultat faux ou partiel
    montré au joueur) ; une sortie déjà présente n'est pas remplacée."""
    source = tmp_path / "casse.md"
    source.write_text(COURS_ESSAI.replace('round(df["age"].mean(), 1)', "1 / 0"), encoding="utf-8")
    sorties = tmp_path / "sorties"
    sorties.mkdir()
    ancien = sorties / "casse.json"
    ancien.write_text('{"cours": "casse", "cellules": []}', encoding="utf-8")
    with pytest.raises(Exception) as exc:
        generer.generer_cours(source, sorties)
    assert "ZeroDivisionError" in str(exc.value) or "division" in str(exc.value).lower(), str(exc.value)
    assert ancien.read_text(encoding="utf-8") == '{"cours": "casse", "cellules": []}'
    assert not (sorties / "casse").exists()
