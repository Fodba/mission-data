"""A-NO-03, R-NO-04 (D-47) : aucun mode sans confinement.

`--noyau-non-isole` n'existe plus : le lancement s'arrête sur l'erreur d'`argparse` (code de sortie non nul, aucun
serveur lancé), et l'option n'est plus citée nulle part dans le code, le `README.md`, `lancer.bat` ni les tests (hors
ce fichier, qui la cherche).
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
MOTIFS = ("noyau-non-isole", "non_isole")
SUFFIXES_TEXTE = {".py", ".js", ".html", ".css", ".md", ".json", ".txt", ".bat", ".ps1", ".ipynb"}


def test_ano03_option_noyau_non_isole_refusee_par_argparse(tmp_path):
    """A-NO-03 : `python -m mission_data --noyau-non-isole` sort aussitôt sur l'erreur d'argparse (code 2), avant le
    message de démarrage : aucun serveur, aucun noyau. Garde : vert dès l'écriture (l'option n'existe déjà plus)."""
    env = {**os.environ, "MISSION_DATA_SAUVEGARDES": str(tmp_path / "sauvegardes")}
    proc = subprocess.Popen([sys.executable, "-m", "mission_data", "--noyau-non-isole", "--sans-navigateur"],
                            cwd=RACINE, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            encoding="utf-8", errors="replace")
    try:
        sortie, erreur = proc.communicate(timeout=60)
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        proc.communicate()
        raise AssertionError("l'option a été acceptée : le jeu a démarré au lieu de s'arrêter sur argparse")
    assert proc.returncode == 2, (proc.returncode, sortie, erreur)
    assert "--noyau-non-isole" in erreur and "unrecognized arguments" in erreur, erreur
    assert "Mission Data démarre" not in sortie, sortie


def _fichiers_a_controler():
    """Fichiers texte de `mission_data/` et `tests/` (hors ce fichier), `README.md`, `lancer.bat`."""
    yield RACINE / "README.md"
    yield RACINE / "lancer.bat"
    for dossier in (RACINE / "mission_data", RACINE / "tests"):
        for f in dossier.rglob("*"):
            if (f.is_file() and f.suffix in SUFFIXES_TEXTE and "__pycache__" not in f.parts
                    and f.resolve() != Path(__file__).resolve()):
                yield f


def test_ano03_option_citee_nulle_part():
    """A-NO-03 (contrôle automatique) : ni `noyau-non-isole` ni `non_isole` dans `mission_data/`, `tests/`,
    `README.md`, `lancer.bat`."""
    fautes = []
    for f in _fichiers_a_controler():
        for n, ligne in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if any(m in ligne for m in MOTIFS):
                fautes.append(f"{f.relative_to(RACINE)}:{n} : {ligne.strip()[:100]}")
    assert not fautes, "\n".join(fautes)
