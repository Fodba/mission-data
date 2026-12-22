"""T12 étape 7 et tests à activation explicite : session du joueur (R-SEC-19 e, R-SEC-20 b, c et d, M-33).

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
import struct
import textwrap

import pytest

from .outils_bac import WINDOWS, bac, confinement, noyau, sortie_json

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


# -- R-SEC-20 (d) : station de service de la session, partagée avec d'autres programmes du joueur ---------------------

READ_CONTROL, WRITE_DAC, WRITE_OWNER, GENERIC_ALL = 0x20000, 0x40000, 0x80000, 0x10000000
DACL_INFO, LABEL_INFO, SE_WINDOW_OBJECT = 0x4, 0x10, 7
DROIT_TEMOIN = 0x100  # WINSTA_ENUMERATE : droit quelconque de l'ACE témoin, posée pour un SID que nul ne porte
GA_GX_GW_GR, OI_CI_IO, NP = 0xF0000000, 0x0B, 0x04
SID_SYSTEME = "S-1-5-18"


def _api():
    """user32, advapi32 et kernel32 avec les signatures utilisées ici (chargés à l'appel : hors Windows, le module
    se collecte quand même)."""
    pv, dw = ctypes.c_void_p, wt.DWORD
    u = ctypes.WinDLL("user32", use_last_error=True)
    a = ctypes.WinDLL("advapi32", use_last_error=True)
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    u.CreateWindowStationW.restype = pv
    u.CreateWindowStationW.argtypes = [wt.LPCWSTR, dw, dw, pv]
    u.CloseWindowStation.argtypes = [pv]
    u.GetUserObjectInformationW.argtypes = [pv, ctypes.c_int, pv, dw, ctypes.POINTER(dw)]
    a.GetSecurityInfo.restype = a.SetSecurityInfo.restype = dw
    a.GetSecurityInfo.argtypes = [pv, ctypes.c_int, dw, pv, pv, ctypes.POINTER(pv), ctypes.POINTER(pv),
                                  ctypes.POINTER(pv)]
    a.SetSecurityInfo.argtypes = [pv, ctypes.c_int, dw, pv, pv, pv, pv]
    a.GetAclInformation.argtypes = [pv, pv, dw, ctypes.c_int]
    a.GetAce.argtypes = [pv, dw, ctypes.POINTER(pv)]
    a.AddAce.argtypes = [pv, dw, dw, pv, dw]
    a.DeleteAce.argtypes = [pv, dw]
    a.InitializeAcl.argtypes = [pv, dw, dw]
    a.AddAccessAllowedAce.argtypes = [pv, dw, dw, pv]
    a.ConvertSidToStringSidW.argtypes = [pv, ctypes.POINTER(wt.LPWSTR)]
    a.ConvertStringSidToSidW.argtypes = [wt.LPCWSTR, ctypes.POINTER(pv)]
    a.GetLengthSid.restype = dw
    a.GetLengthSid.argtypes = [pv]
    k.LocalFree.argtypes = [pv]
    return u, a, k


def _station_de_service(droits: int):
    """Handle de la station de service de la session, obtenu comme le serveur l'obtient (`CreateWindowStationW(NULL)`,
    qui rend la station existante `Service-0x0-<LUID>$`), et son nom."""
    u, _, _ = _api()
    h = u.CreateWindowStationW(None, 0, droits, None)
    assert h, f"CreateWindowStationW(NULL) refusé : {ctypes.get_last_error()}"
    tampon = ctypes.create_unicode_buffer(256)
    u.GetUserObjectInformationW(h, 2, tampon, ctypes.sizeof(tampon), None)  # UOI_NAME
    return h, tampon.value or "station de service de la session"


def _aces(acl) -> list[tuple]:
    """ACE d'une ACL, dans l'ordre : (type, drapeaux, masque, SID en texte) ; type inconnu : (type, drapeaux, None,
    octets en hexadécimal)."""
    _, a, k = _api()
    if not acl:
        return []
    taille = (wt.DWORD * 3)()  # ACL_SIZE_INFORMATION : AceCount, AclBytesInUse, AclBytesFree
    assert a.GetAclInformation(acl, taille, ctypes.sizeof(taille), 2), ctypes.get_last_error()
    res = []
    for i in range(taille[0]):
        p = ctypes.c_void_p()
        assert a.GetAce(acl, i, ctypes.byref(p)), ctypes.get_last_error()
        genre, drapeaux, longueur = struct.unpack("<BBH", ctypes.string_at(p.value, 4))
        brut = ctypes.string_at(p.value, longueur)
        if genre in (0x0, 0x1, 0x2, 0x11):  # accès permis, refusé, audit, étiquette : masque puis SID
            sid = wt.LPWSTR()
            assert a.ConvertSidToStringSidW(p.value + 8, ctypes.byref(sid)), ctypes.get_last_error()
            res.append((genre, drapeaux, struct.unpack_from("<I", brut, 4)[0], sid.value))
            k.LocalFree(sid)
        else:
            res.append((genre, drapeaux, None, brut.hex()))
    return res


def _descripteur(h) -> tuple[list, list]:
    """(ACE de la DACL, ACE de l'étiquette d'intégrité) de la station `h`, relues en `READ_CONTROL`."""
    _, a, k = _api()
    sd, dacl, sacl = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
    code = a.GetSecurityInfo(h, SE_WINDOW_OBJECT, DACL_INFO | LABEL_INFO, None, None, ctypes.byref(dacl),
                             ctypes.byref(sacl), ctypes.byref(sd))
    assert code == 0, f"GetSecurityInfo(station) : {code}"
    try:
        return _aces(dacl.value), _aces(sacl.value)
    finally:
        k.LocalFree(sd)


def _ajouter_temoin(h, sid_texte: str, masque: int = DROIT_TEMOIN) -> None:
    """Ajoute à la fin de la DACL de la station une ACE permise de `masque` pour `sid_texte`, sans rien changer aux
    ACE existantes (copiées telles quelles, dans l'ordre)."""
    _, a, k = _api()
    sd, dacl, sid = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
    assert a.GetSecurityInfo(h, SE_WINDOW_OBJECT, DACL_INFO, None, None, ctypes.byref(dacl), None,
                             ctypes.byref(sd)) == 0
    assert a.ConvertStringSidToSidW(sid_texte, ctypes.byref(sid)), ctypes.get_last_error()
    try:
        assert dacl.value, "station sans DACL : test sans objet"
        taille = (wt.DWORD * 3)()
        assert a.GetAclInformation(dacl, taille, ctypes.sizeof(taille), 2)
        revision = ctypes.string_at(dacl.value, 1)[0]
        neuve = ctypes.create_string_buffer(taille[1] + 8 + a.GetLengthSid(sid))
        assert a.InitializeAcl(neuve, ctypes.sizeof(neuve), revision), ctypes.get_last_error()
        if taille[0]:
            premiere = ctypes.c_void_p()
            assert a.GetAce(dacl, 0, ctypes.byref(premiere))
            assert a.AddAce(neuve, revision, 0xFFFFFFFF, premiere, taille[1] - 8), ctypes.get_last_error()
        assert a.AddAccessAllowedAce(neuve, revision, masque, sid), ctypes.get_last_error()
        code = a.SetSecurityInfo(h, SE_WINDOW_OBJECT, DACL_INFO, None, None, neuve, None)
        assert code == 0, f"SetSecurityInfo(station, témoin) : {code}"
    finally:
        k.LocalFree(sid)
        k.LocalFree(sd)


def _poser_masque(h, sid_texte: str, masque: int) -> int | None:
    """Donne à l'ACE permise de `sid_texte` dans la DACL de la station le masque `masque`, en place (rien d'autre ne
    change) ; s'il n'y en a pas, l'ajoute à la fin (`_ajouter_temoin`). Rend le masque d'avant, ou `None` si l'ACE
    n'existait pas."""
    _, a, k = _api()
    sd, dacl = ctypes.c_void_p(), ctypes.c_void_p()
    assert a.GetSecurityInfo(h, SE_WINDOW_OBJECT, DACL_INFO, None, None, ctypes.byref(dacl), None,
                             ctypes.byref(sd)) == 0
    try:
        for i, ace in enumerate(_aces(dacl.value)):
            if ace[0] == 0x0 and ace[3] == sid_texte:
                p = ctypes.c_void_p()
                assert a.GetAce(dacl, i, ctypes.byref(p)), ctypes.get_last_error()
                ctypes.c_uint32.from_address(p.value + 4).value = masque
                code = a.SetSecurityInfo(h, SE_WINDOW_OBJECT, DACL_INFO, None, None, dacl, None)
                assert code == 0, f"SetSecurityInfo(station, masque de {sid_texte}) : {code}"
                return ace[2]
    finally:
        k.LocalFree(sd)
    _ajouter_temoin(h, sid_texte, masque)
    return None


def _retirer_temoin(h, sid_texte: str) -> None:
    """Retire de la DACL de la station les seules ACE qui citent `sid_texte` (le témoin, ou l'ACE du SID commun posée
    par le test), le reste tel quel."""
    _, a, k = _api()
    sd, dacl = ctypes.c_void_p(), ctypes.c_void_p()
    assert a.GetSecurityInfo(h, SE_WINDOW_OBJECT, DACL_INFO, None, None, ctypes.byref(dacl), None,
                             ctypes.byref(sd)) == 0
    try:
        indices = [i for i, ace in enumerate(_aces(dacl.value)) if ace[3] == sid_texte]
        for i in reversed(indices):
            assert a.DeleteAce(dacl, i), ctypes.get_last_error()
        if indices:
            code = a.SetSecurityInfo(h, SE_WINDOW_OBJECT, DACL_INFO, None, None, dacl, None)
            assert code == 0, f"SetSecurityInfo(station, retrait du témoin) : {code}"
    finally:
        k.LocalFree(sd)


def _sous_suite(petite: list, grande: list) -> bool:
    """Vrai si `petite` se lit dans `grande`, dans le même ordre (d'autres éléments pouvant s'intercaler)."""
    reste = iter(grande)
    return all(any(x == y for y in reste) for x in petite)


@pytest.mark.parametrize("masque_commun_avant", [None, 0x2037F, 0x3],
                         ids=["station-telle-quelle", "ace-commun-plus-large-0x2037F", "ace-commun-autre-0x3"])
def test_rsec20d_station_partagee_rien_retire_une_ace_ajoutee(tmp_path, masque_commun_avant):
    """R-SEC-20 (d), contre-vérification de Securo sur 7adc655, complétée après l'accord de Fef sur 0x20062 (Securo,
    04:53) : la station de service de la session est partagée (bacs à sable de Brave et de WebView2) ; le démarrage
    d'un noyau n'y retire, n'y remplace ni n'y change aucune ACE d'un autre SID, ne change pas l'étiquette, et laisse
    au SID commun **exactement une** ACE permise dont le masque est **égal** à `DROITS_STATION` (0x20062) : ni moins
    (le noyau ne démarrerait pas), ni plus, même si une ACE du SID commun plus large existait déjà (`0x2037F`, droits
    d'une version antérieure du jeu, lecture de l'écran comprise) ou portait un droit hors du minimum (`0x3` :
    énumération des bureaux).

    La station de la session peut déjà avoir été réécrite par une version antérieure du jeu : une comparaison
    « avant / après » seule passerait alors à tort (le code réécrit ce qu'il a déjà écrit). Le test pose donc d'abord
    une ACE témoin, pour un SID tiré au hasard que nul ne porte (sans effet sur aucun programme), et la retire à la fin
    (elle seule) : une DACL remplacée la perd. Selon le cas, il donne d'abord à l'ACE du SID commun le masque
    `masque_commun_avant` (en place, ou ajoutée si absente), et lui rend à la fin le masque qu'elle avait (ou la
    retire si elle n'existait pas) : la station est laissée comme le test l'a trouvée. Un noyau démarré par cas
    (jetable, l'un après l'autre) ; aucun appel à `ExitWindowsEx`."""
    if not bac().BUREAU_PROPRE:
        pytest.skip("R-SEC-20 (c) non adopté : le jeu ne touche pas la station de service")
    u, _, _ = _api()
    station, nom = _station_de_service(READ_CONTROL | WRITE_DAC)
    temoin, commun = confinement().sid_aleatoire(), bac().sid_commun()
    pose, masque_trouve = False, None
    try:
        _ajouter_temoin(station, temoin)
        try:
            if masque_commun_avant is not None:
                masque_trouve, pose = _poser_masque(station, commun, masque_commun_avant), True
            avant, etiquette_avant = _descripteur(station)
            assert (0x0, 0x0, DROIT_TEMOIN, temoin) in avant, f"ACE témoin non posée : test sans valeur ({avant})"
            if pose:
                assert [ace[2] for ace in avant if ace[3] == commun] == [masque_commun_avant], (
                    f"ACE du SID commun non posée à {masque_commun_avant:#x} : test sans valeur ({avant})")
            k = noyau(tmp_path / "travail", preambule="")
            k.arreter()
            apres, etiquette_apres = _descripteur(station)
        finally:
            _retirer_temoin(station, temoin)
            if pose and masque_trouve is None:
                _retirer_temoin(station, commun)
            elif pose:
                _poser_masque(station, commun, masque_trouve)
    finally:
        u.CloseWindowStation(station)

    autres_avant = [ace for ace in avant if ace[3] != commun]
    autres_apres = [ace for ace in apres if ace[3] != commun]
    retirees = [ace for ace in autres_avant if ace not in autres_apres]
    assert not retirees, f"R-SEC-20 (d) : ACE retirées de la station partagée {nom} : {retirees} (après : {apres})"
    assert autres_apres == autres_avant, (
        f"R-SEC-20 (d) : ACE des autres SID changées sur {nom} (ajout, ordre ou droits) : {avant} → {apres}")
    au_commun = [ace for ace in apres if ace[3] == commun]
    assert len(au_commun) == 1, f"R-SEC-20 (d) : ACE du SID commun sur {nom} : {au_commun} (exactement une attendue)"
    attendu = bac().DROITS_STATION
    assert au_commun[0][:3] == (0x0, 0x0, attendu), (
        f"R-SEC-20 (d) : l'ACE du SID commun sur {nom} doit être permise, sans héritage, de masque égal à "
        f"DROITS_STATION {attendu:#x} : {au_commun[0][:3]} (avant : "
        f"{[hex(ace[2]) for ace in avant if ace[3] == commun] or 'absente'})")
    if etiquette_avant:
        assert etiquette_apres == etiquette_avant, (
            f"R-SEC-20 (d) : étiquette de {nom} changée : {etiquette_avant} → {etiquette_apres}")


def test_rsec20d_ace_du_sid_commun_absente_ajoutee_en_dernier(tmp_path):
    """R-SEC-20 (d), mineur 1 de Securo rendu bloquant par Piloto (T12, 10:00) : chemin de chaque nouvelle session
    Windows, où la station de service n'a pas encore d'ACE du SID commun. Le test retire d'abord l'ACE du SID commun
    (après avoir posé l'ACE témoin d'un SID que nul ne porte, comme le test précédent), démarre un noyau, puis vérifie :
    une seule ACE du SID commun, permise, sans héritage, de masque égal à `DROITS_STATION`, **en dernière position** ;
    toutes les autres ACE (témoin compris) intactes, dans le même ordre ; étiquette inchangée. À la fin, il retire le
    témoin et rend au SID commun les ACE qu'il avait trouvées (mêmes masques). Un seul noyau, jetable ; aucun appel à
    `ExitWindowsEx`."""
    if not bac().BUREAU_PROPRE:
        pytest.skip("R-SEC-20 (c) non adopté : le jeu ne touche pas la station de service")
    u, _, _ = _api()
    station, nom = _station_de_service(READ_CONTROL | WRITE_DAC)
    temoin, commun = confinement().sid_aleatoire(), bac().sid_commun()
    try:
        trouvees = [ace[2] for ace in _descripteur(station)[0] if ace[0] == 0x0 and ace[3] == commun]
        _ajouter_temoin(station, temoin)
        try:
            _retirer_temoin(station, commun)
            avant, etiquette_avant = _descripteur(station)
            assert (0x0, 0x0, DROIT_TEMOIN, temoin) in avant, f"ACE témoin non posée : test sans valeur ({avant})"
            assert not [ace for ace in avant if ace[3] == commun], (
                f"ACE du SID commun non retirée : test sans valeur ({avant})")
            k = noyau(tmp_path / "travail", preambule="")
            k.arreter()
            apres, etiquette_apres = _descripteur(station)
        finally:
            _retirer_temoin(station, temoin)
            _retirer_temoin(station, commun)
            for masque in trouvees:
                _ajouter_temoin(station, commun, masque)
    finally:
        u.CloseWindowStation(station)

    attendu = bac().DROITS_STATION
    assert [ace for ace in apres if ace[3] != commun] == avant, (
        f"R-SEC-20 (d) : ACE des autres SID changées sur {nom} (retrait, ajout, ordre ou droits) : {avant} → {apres}")
    assert [ace for ace in apres if ace[3] == commun] == [(0x0, 0x0, attendu, commun)], (
        f"R-SEC-20 (d) : ACE du SID commun sur {nom} après démarrage, une seule attendue, permise, sans héritage, de "
        f"masque DROITS_STATION {attendu:#x} : {[ace for ace in apres if ace[3] == commun]}")
    assert apres[-1][3] == commun, f"R-SEC-20 (d) : l'ACE du SID commun n'est pas ajoutée à la fin de {nom} : {apres}"
    if etiquette_avant:
        assert etiquette_apres == etiquette_avant, (
            f"R-SEC-20 (d) : étiquette de {nom} changée : {etiquette_avant} → {etiquette_apres}")


STATION_SAINE = pytest.mark.skipif(
    os.environ.get("MISSION_DATA_TESTS_STATION_SAINE") != "1",
    reason="diagnostic : la station de service de la session de Fef a été réécrite par une version antérieure du jeu "
           "(7adc655) et ne redevient saine qu'à la fermeture de sa session Windows (décision de Fef, 2026-12-22) ; "
           "activation explicite MISSION_DATA_TESTS_STATION_SAINE=1, sur une session ouverte après cette version")


@STATION_SAINE
def test_rsec20d_station_de_service_saine():
    """R-SEC-20 (d) : la station de service de la session garde les ACE que Windows lui donne, celles dont ont besoin
    les autres programmes du joueur. Référence figée, d'après les sondes de Securo (T12, 03:33 et 04:26 : la station
    d'une session saine a la DACL de `WinSta0`) : pour le SID de connexion puis pour le système, une ACE héritable aux
    bureaux (OI CI IO, GA GX GW GR) et une ACE propre à la station (NP, 0xF037F), dans cet ordre. Lecture seule ; aucun
    noyau démarré.

    Rouge tant que la station de la session a été réécrite par une version du jeu qui remplaçait sa DACL (7adc655) :
    le code corrigé n'y retire rien, donc ne la répare pas ; seule la fin de la session Windows la rétablit."""
    u, _, _ = _api()
    station, nom = _station_de_service(READ_CONTROL)
    try:
        dacl, _ = _descripteur(station)
    finally:
        u.CloseWindowStation(station)
    connexion = confinement().sid_connexion()
    reference = [(0x0, OI_CI_IO, GA_GX_GW_GR, connexion), (0x0, NP, 0xF037F, connexion),
                 (0x0, OI_CI_IO, GA_GX_GW_GR, SID_SYSTEME), (0x0, NP, 0xF037F, SID_SYSTEME)]
    assert _sous_suite(reference, dacl), (
        f"R-SEC-20 (d) : {nom} n'a plus les ACE d'une session saine {reference} : {dacl}. Si elle a été réécrite par "
        "une version antérieure du jeu, fermer la session Windows la rétablit.")
