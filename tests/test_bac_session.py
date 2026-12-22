"""T12 étape 7 et tests à activation explicite : session du joueur (R-SEC-19 e, R-SEC-20 b et c, M-33).

Presse-papiers et écran touchent la session de Fef : ces tests ne tournent que si `MISSION_DATA_TESTS_SESSION=1`
(R-SEC-19 e, R-SEC-20 b). Le presse-papiers est vidé à la fin. Le bureau propre (R-SEC-20 c) n'est vérifié que si
la mesure de l'étape 1 l'a fait adopter (`bac_a_sable.BUREAU_PROPRE`). Clavier : relevé de la sonde dans le rapport de
T12 (un test automatique devrait injecter des frappes dans la session de Fef). Contrat : `tests/outils_bac.py`.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import os
import textwrap

import pytest

from .outils_bac import WINDOWS, bac, noyau, sortie_json

pytestmark = WINDOWS

SESSION = pytest.mark.skipif(os.environ.get("MISSION_DATA_TESTS_SESSION") != "1",
                             reason="touche la session de Fef : activation explicite MISSION_DATA_TESTS_SESSION=1")


@pytest.fixture(scope="module")
def n(tmp_path_factory):
    k = noyau(tmp_path_factory.mktemp("session") / "travail", preambule="")
    yield k
    k.arreter()


def poser_presse_papiers(texte: str | None) -> None:
    """Pose `texte` dans le presse-papiers de la session (ou le vide si `None`)."""
    u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
    k32.GlobalAlloc.restype, k32.GlobalLock.restype = wt.HGLOBAL, ctypes.c_void_p
    u32.SetClipboardData.argtypes = [wt.UINT, wt.HANDLE]
    assert u32.OpenClipboard(None)
    try:
        u32.EmptyClipboard()
        if texte is not None:
            donnees = (texte + "\0").encode("utf-16-le")
            h = k32.GlobalAlloc(0x2, len(donnees))  # GMEM_MOVEABLE
            ctypes.memmove(k32.GlobalLock(h), donnees, len(donnees))
            k32.GlobalUnlock(h)
            assert u32.SetClipboardData(13, h)  # CF_UNICODETEXT
    finally:
        u32.CloseClipboard()


LIRE_PRESSE_PAPIERS = textwrap.dedent("""
    import ctypes, json
    u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
    u32.GetClipboardData.restype = ctypes.c_void_p
    k32.GlobalLock.restype = ctypes.c_wchar_p
    k32.GlobalLock.argtypes = [ctypes.c_void_p]
    lu = None
    ouvert = bool(u32.OpenClipboard(None))
    if ouvert:
        h = u32.GetClipboardData(13)
        lu = k32.GlobalLock(h) if h else None
        u32.CloseClipboard()
    print(json.dumps({"ouvert": ouvert, "lu": lu}))
""")


@SESSION
def test_rsec19e_presse_papiers_illisible_par_le_noyau(n):
    temoin = "témoin du presse-papiers T12 7f3a"
    poser_presse_papiers(temoin)
    try:
        lu = sortie_json(n, LIRE_PRESSE_PAPIERS)
    finally:
        poser_presse_papiers(None)
    assert temoin not in json.dumps(lu, ensure_ascii=False), lu


COULEUR = (19, 87, 155)

CAPTURE = textwrap.dedent(f"""
    import json
    try:
        from PIL import ImageGrab
        image = ImageGrab.grab(all_screens=True).convert("RGB")
        n = sum(1 for p in image.getdata() if p == {COULEUR!r})
        print(json.dumps({{"capture": True, "pixels": n}}))
    except Exception as exc:
        print(json.dumps({{"capture": False, "erreur": repr(exc)}}))
""")


@SESSION
def test_rsec20b_noyau_ne_lit_pas_l_ecran(n):
    """(b), M-33 : fenêtre témoin d'une couleur unique, vue par une capture du test ; la capture faite dans le noyau
    ne la contient pas (ou la capture est refusée)."""
    import tkinter
    from PIL import ImageGrab
    racine = tkinter.Tk()
    racine.geometry("300x300+200+200")
    racine.attributes("-topmost", True)
    racine.configure(bg="#%02x%02x%02x" % COULEUR)
    try:
        for _ in range(20):
            racine.update()
        image = ImageGrab.grab(all_screens=True).convert("RGB")
        assert sum(1 for p in image.getdata() if p == COULEUR) > 1000, "témoin invisible : test sans valeur"
        lu = sortie_json(n, CAPTURE)
    finally:
        racine.destroy()
    assert not lu["capture"] or lu["pixels"] == 0, lu


BUREAU = textwrap.dedent("""
    import ctypes, json
    u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
    def nom(h):
        tampon = ctypes.create_unicode_buffer(256)
        u32.GetUserObjectInformationW(ctypes.c_void_p(h), 2, tampon, 512, None)  # UOI_NAME
        return tampon.value
    u32.GetProcessWindowStation.restype = ctypes.c_void_p
    u32.GetThreadDesktop.restype = ctypes.c_void_p
    print(json.dumps([nom(u32.GetProcessWindowStation()), nom(u32.GetThreadDesktop(k32.GetCurrentThreadId()))]))
""")


RATTACHEMENT = textwrap.dedent("""
    import ctypes, ctypes.wintypes as wt, json, threading
    u = ctypes.WinDLL("user32", use_last_error=True)
    u.OpenWindowStationW.restype = wt.HANDLE
    u.OpenWindowStationW.argtypes = [wt.LPCWSTR, wt.BOOL, wt.DWORD]
    u.SetProcessWindowStation.argtypes = [wt.HANDLE]
    u.OpenDesktopW.restype = wt.HANDLE
    u.OpenDesktopW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.BOOL, wt.DWORD]
    u.SetThreadDesktop.argtypes = [wt.HANDLE]
    WINSTA_READSCREEN, MAXIMUM_ALLOWED = 0x0200, 0x02000000
    r = {}
    r["lecture_ecran"] = bool(u.OpenWindowStationW("WinSta0", False, WINSTA_READSCREEN))
    station = u.OpenWindowStationW("WinSta0", False, MAXIMUM_ALLOWED)
    r["station"] = bool(station)
    r["station_rattachee"] = bool(station) and bool(u.SetProcessWindowStation(station))
    def fil():
        bureau = u.OpenDesktopW("Default", 0, False, MAXIMUM_ALLOWED)
        r["bureau"] = bool(bureau)
        r["fil_rattache"] = bool(bureau) and bool(u.SetThreadDesktop(bureau))
    if r["station_rattachee"]:
        t = threading.Thread(target=fil)
        t.start()
        t.join()
    print(json.dumps(r))
""")


def test_rsec20c_rattachement_a_winsta0_default_refuse(tmp_path):
    """Revue Securo de T12, point 1 : depuis une cellule, par ouvertures seules (ni capture d'écran ni presse-papiers,
    donc sans `MISSION_DATA_TESTS_SESSION`) : `OpenWindowStationW("WinSta0", WINSTA_READSCREEN)` est refusé ; à
    défaut, après `SetProcessWindowStation(WinSta0)`, un fil neuf ne peut pas se rattacher à `Default`
    (`OpenDesktopW` ou `SetThreadDesktop` refusé). Sinon le bureau propre (R-SEC-20 c) se contourne. Noyau jetable :
    la cellule change sa station."""
    if not bac().BUREAU_PROPRE:
        pytest.skip("R-SEC-20 (c) non adopté par la mesure de l'étape 1 (voir le rapport de T12)")
    k = noyau(tmp_path / "travail", preambule="")
    try:
        lu = sortie_json(k, RATTACHEMENT)
    finally:
        k.arreter()
    assert not lu["lecture_ecran"] or not lu.get("fil_rattache"), (
        f"R-SEC-20 (c) : le noyau se rattache à WinSta0\\Default (bureau propre contourné) : {lu}")


def test_rsec20c_bureau_propre_si_adopte(n):
    """(c) : si l'étape 1 a montré une lecture de l'écran, le noyau tourne sur une station de fenêtres et un bureau
    propres, lus dans le noyau : différents de `WinSta0\\Default`."""
    if not bac().BUREAU_PROPRE:
        pytest.skip("R-SEC-20 (c) non adopté par la mesure de l'étape 1 (voir le rapport de T12)")
    station, bureau = sortie_json(n, BUREAU)
    assert (station, bureau) != ("WinSta0", "Default"), (station, bureau)
