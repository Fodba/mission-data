"""T12 étape 2 : préalables du noyau confiné (R-SEC-27 (1), R-SEC-17 préalables, R-NO-02 (1), R-NO-03).

Copie de l'interpréteur `noyau-python/` hors `site-packages`, `python3XX._pth` écrit par le serveur (mode isolé, sans
`import site`), empreinte vérifiée et copie rétablie au même chemin avant chaque noyau ; volumes à droits persistants ;
sauvegardes dans le projet ; Windows seulement. Contrat : `tests/outils_bac.py`.
"""
from __future__ import annotations

import ast
import os
import sys
from pathlib import Path

import pytest

from .outils_bac import (M_NO_01, M_NO_02, M_NO_16, TEMOIN, WINDOWS, bac, empreinte, meme_chemin,
                         noyau, sortie, sous)

NOM_PTH = f"python{sys.version_info.major}{sys.version_info.minor}._pth"
DLL = f"python{sys.version_info.major}{sys.version_info.minor}.dll"


def lignes_pth(fichier: Path) -> list[str]:
    """Entrées d'un `._pth` (lignes non vides, hors commentaires)."""
    return [l.strip() for l in fichier.read_text("utf-8").splitlines() if l.strip() and not l.strip().startswith("#")]


def verifier_pth(B, copie: Path) -> None:
    """R-SEC-27 (1) : `Lib`, `DLLs`, chemin absolu de `.venv\\Lib\\site-packages`, racine du projet ; sans `site`."""
    lignes = lignes_pth(copie / NOM_PTH)
    assert "import site" not in lignes, lignes
    assert lignes[:2] == ["Lib", "DLLs"], lignes
    assert len(lignes) == 4, lignes
    assert Path(lignes[2]).is_absolute() and meme_chemin(lignes[2], B.RACINE / ".venv" / "Lib" / "site-packages")
    assert Path(lignes[3]).is_absolute() and meme_chemin(lignes[3], B.RACINE)


@pytest.fixture(scope="module")
def copie(tmp_path_factory):
    """Copie de l'interpréteur faite une fois dans un dossier de test ; chaque test l'altère puis la fait rétablir."""
    dossier = tmp_path_factory.mktemp("copie")
    return dossier, bac().verifier_copie(dossier)


@WINDOWS
def test_rsec27_copie_creee_hors_site_packages(copie):
    B = bac()
    copie, exe = copie
    assert meme_chemin(exe, copie / "python.exe")
    for f in ("python.exe", DLL, "DLLs/_ctypes.pyd", "Lib/os.py", NOM_PTH):
        assert (copie / f).is_file(), f
    assert empreinte(copie / "python.exe") == empreinte(Path(sys.base_prefix) / "python.exe")
    site = copie / "Lib" / "site-packages"
    assert not site.exists() or not any(site.iterdir()), "la copie ne prend pas site-packages (R-SEC-27)"
    verifier_pth(B, copie)


@WINDOWS
@pytest.mark.parametrize("fichier", ["python.exe", DLL, "DLLs/_ctypes.pyd"])
def test_rsec27_copie_alteree_d_un_octet_retablie(copie, fichier):
    """R-SEC-27 (b) : un octet changé dans un exécutable ou une DLL de la copie : rétabli au même chemin."""
    B = bac()
    copie, _ = copie
    attendu = empreinte(Path(sys.base_prefix) / fichier)
    octets = bytearray((copie / fichier).read_bytes())
    octets[len(octets) // 2] ^= 0xFF
    (copie / fichier).write_bytes(bytes(octets))
    assert empreinte(copie / fichier) != attendu  # l'altération est réelle
    assert meme_chemin(B.verifier_copie(copie), copie / "python.exe")
    assert empreinte(copie / fichier) == attendu


@WINDOWS
@pytest.mark.parametrize("ajout", ["import site\n", "C:\\\n"])
def test_rsec27_pth_modifie_retabli(copie, ajout):
    """R-SEC-27 (b) : `._pth` modifié (retour de `site`, chemin ajouté) : rétabli, il décide de `sys.path`."""
    B = bac()
    copie, _ = copie
    with (copie / NOM_PTH).open("a", encoding="utf-8") as f:
        f.write(ajout)
    B.verifier_copie(copie)
    verifier_pth(B, copie)


@WINDOWS
def test_rsec27_copie_impossible_m_no_01(tmp_path, monkeypatch):
    """R-SEC-27 (b) : copie impossible (interpréteur de base introuvable) : M-NO-01, étape « copie de l'interpréteur »."""
    B = bac()
    monkeypatch.setattr(B, "PYTHON_BASE", tmp_path / "absent")
    with pytest.raises(B.EchecBacASable) as e:
        B.verifier_copie(tmp_path / "copie")
    assert e.value.etape == "copie de l'interpréteur"
    assert str(e.value) == M_NO_01.format(etape="copie de l'interpréteur")


@WINDOWS
def test_rsec17_volume_du_projet_reconnu():
    """Le disque du projet (NTFS) garde les droits : `droits_persistants` lit `FILE_PERSISTENT_ACLS`."""
    B = bac()
    assert B.droits_persistants(B.RACINE) is True


@WINDOWS
@pytest.mark.parametrize("disque", ["projet", "sauvegardes"])
def test_rsec17_disque_sans_droits_persistants_m_no_16(tmp_path, monkeypatch, disque):
    """R-SEC-17 (b), A-NO-02 : volume sans droits simulé (projet ou sauvegardes) : M-NO-16, aucun code exécuté."""
    B = bac()
    travail = tmp_path / "sauvegardes" / "p" / "travail"
    travail.mkdir(parents=True)
    # `droits_persistants(chemin)` est appelé pour le projet et pour le dossier de travail (le chemin suffit à la
    # fonction pour trouver son volume) : le faux refuse l'un ou l'autre.
    if disque == "projet":
        def faux(chemin):
            return sous(chemin, tmp_path)
    else:
        def faux(chemin):
            return not sous(chemin, tmp_path)

    monkeypatch.setattr(B, "droits_persistants", faux)
    n = noyau(travail, demarrer=False)
    with pytest.raises(B.EchecBacASable) as e:
        n.demarrer()
    assert e.value.etape == "disque"
    assert str(e.value) == M_NO_16
    assert not (travail / TEMOIN).exists() and not n.vivant


@WINDOWS
def test_rno02_sauvegardes_hors_du_projet_refusees(tmp_path):
    """R-NO-02 (1) : un dossier de travail hors du projet : étape « emplacement des sauvegardes », rien de créé."""
    B = bac()
    lettre = next(l for l in "QRSTUVWXYZ" if not os.path.exists(f"{l}:\\"))
    travail = Path(f"{lettre}:\\sauvegardes\\p\\travail")
    n = noyau(travail, demarrer=False)
    with pytest.raises(B.EchecBacASable) as e:
        n.demarrer()
    assert e.value.etape == "emplacement des sauvegardes"
    assert str(e.value) == M_NO_01.format(etape="emplacement des sauvegardes")
    assert not n.vivant


def test_rno03_hors_windows_m_no_02(tmp_path, monkeypatch):
    """R-NO-03 : système simulé non Windows : M-NO-02, aucun code exécuté (fichier témoin absent)."""
    B = bac()
    monkeypatch.setattr(B, "est_windows", lambda: False)
    travail = tmp_path / "travail"
    n = noyau(travail, demarrer=False)
    with pytest.raises(B.EchecBacASable) as e:
        n.demarrer()
    assert e.value.etape == "système"
    assert str(e.value) == M_NO_02
    assert not (travail / TEMOIN).exists() and not n.vivant


@WINDOWS
def test_rsec27_noyau_lance_sur_la_copie(tmp_path):
    """R-SEC-27 (a) : le noyau tourne sur `noyau-python\\python.exe` (relu sur le processus), préambule exécuté."""
    from . import fenetres as F
    B = bac()
    travail = tmp_path / "travail"
    n = noyau(travail)
    try:
        assert (travail / TEMOIN).read_text("utf-8") == "préambule exécuté"  # le témoin marche
        assert meme_chemin(F.image(n.processus.pid), B.COPIE / "python.exe")
        assert meme_chemin(sortie(n, "import sys\nprint(sys.executable)").strip(), B.COPIE / "python.exe")
        assert not meme_chemin(sys.executable, B.COPIE / "python.exe")  # le serveur ne tourne pas sur la copie
    finally:
        n.arreter()


@WINDOWS
def test_rsec27_pth_retabli_avant_le_noyau(tmp_path):
    """R-SEC-27 (b), A-NO-02 : `._pth` de la vraie copie modifié entre deux noyaux : rétabli, noyau démarré sans `site`."""
    B = bac()
    n = noyau(tmp_path / "travail1")  # crée la copie si besoin
    n.arreter()
    pth = B.COPIE / NOM_PTH
    with pth.open("a", encoding="utf-8") as f:
        f.write("import site\n")
    n = noyau(tmp_path / "travail2")
    try:
        verifier_pth(B, B.COPIE)
        assert sortie(n, "import sys\nprint('site' in sys.modules)").strip() == "False"
    finally:
        n.arreter()


LANCEURS = {"noyau.py", "bac_a_sable.py", "confinement.py", "session.py", "partie.py", "noyau_worker.py"}


def test_rsec27_aucun_lancement_hors_copie():
    """R-SEC-27 (a), R-NO-15 : aucun noyau lancé par `sys.executable`, `sys._base_executable` ou le lanceur du
    `.venv` ; aucun appel qui crée un processus dans les modules qui démarrent un noyau (`LANCEURS`), hors des
    primitives Windows de `confinement`. (`serveur.py` ouvre encore les notebooks par `os.startfile` : R-SEC-14, ticket
    des cours, hors T12.)

    Lecture du code (AST), docstrings exclues : un remplacement de `os.system` dans le préambule du noyau (R-NO-09)
    n'est pas un appel ; un texte qui explique « jamais `.venv\\Scripts\\python.exe` » non plus."""
    racine = Path(__file__).resolve().parent.parent / "mission_data"
    fautes = []
    for f in racine.rglob("*.py"):
        arbre = ast.parse(f.read_text("utf-8"))
        docstrings = {id(n.body[0].value) for n in ast.walk(arbre)
                      if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                      and n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
        for x in ast.walk(arbre):
            if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and isinstance(x.ctx, ast.Load) \
                    and (x.value.id, x.attr) in {("sys", "executable"), ("sys", "_base_executable")}:
                fautes.append(f"{f.relative_to(racine)}:{x.lineno} : sys.{x.attr}")
            elif f.name in LANCEURS and isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute) \
                    and x.func.attr in {"Popen", "startfile", "system", "popen", "run", "call", "check_output"} \
                    and isinstance(x.func.value, ast.Name) and x.func.value.id in {"os", "subprocess"}:
                fautes.append(f"{f.relative_to(racine)}:{x.lineno} : {x.func.value.id}.{x.func.attr}()")
            elif isinstance(x, ast.Constant) and isinstance(x.value, str) and id(x) not in docstrings \
                    and "scripts" in x.value.lower() and "python" in x.value.lower() \
                    and ("\\" in x.value or "/" in x.value):
                fautes.append(f"{f.relative_to(racine)}:{x.lineno} : {x.value[:60]!r}")
    assert not fautes, fautes
