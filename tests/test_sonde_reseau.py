"""T14 : sonde réseau du noyau (R-SEC-27 (3) et (c), R-NO-15, M-NO-15, A-NO-08).

Contrat fixé par ces tests pour le code (Codo, T14). Ce qui n'est pas écrit ici est libre.

`mission_data.preambule_noyau` (dans le noyau) :
- `ADRESSE_SONDE = ("192.0.2.1", 9)` (adresse de documentation, RFC 5737), `DELAI_SONDE = 1.0` (secondes) ;
- `sonder_reseau() -> str` : une tentative de connexion TCP vers `ADRESSE_SONDE` par le module `socket`
  (`socket.socket(...)` puis `connect`, ou `socket.create_connection`), délai `DELAI_SONDE` ; « bloque » si la création
  du socket ou la connexion est refusée par le système avec `WSAEACCES` (`winerror == 10013`), « ouvert » pour tout
  autre résultat (connexion établie, délai dépassé, refus du destinataire, réseau injoignable, toute autre exception).
  Ne lève jamais : la sonde ne bloque pas le démarrage (R-NO-02) ;
- `RESEAU` : résultat de la sonde de ce noyau, posé au démarrage du noyau, avant le message « prêt » et avant tout
  code (préambule de la partie compris) ;
- `nature_refus(exc)` rend « reseau » quand l'erreur (ou une de ses causes) porte `winerror == 10013` : connexion
  refusée par le bac à sable, M-NO-15 sous l'erreur Python.

`mission_data.rendu.AIDES_BAC["reseau"]` : M-NO-15, texte exact de `docs/specs/noyau.md`.

`mission_data.noyau` (dans le serveur) :
- le message « prêt » du noyau porte `"reseau"` ; `lire_reseau(pret: dict) -> str` rend « bloque » pour la seule
  valeur exacte « bloque », « ouvert » sinon (clé absente, autre texte, autre type) : un message forgé ou abîmé ne fait
  jamais promettre « bloqué » ;
- `Noyau.reseau` : None avant le premier démarrage, puis l'état de la sonde du dernier démarrage ;
- `SONDE_IMPOSEE: str | None = None` : réglage de test qui remplace le résultat de la sonde dans `Noyau.reseau`
  (« bloque » ou « ouvert ») ; prouve R-NO-13 et R-NO-15 sans règle de pare-feu (`specs/noyau.md`, interfaces de test) ;
- `derniere_sonde() -> str | None` : état du dernier démarrage de noyau du serveur (toute partie), None avant le
  premier ; c'est l'état que l'aide « Ce que le bac à sable protège » compose (R-NO-13 « selon la dernière sonde »).

API : `GET /api/parties/{pid}/noyau` rend aussi `"reseau"` (`Noyau.reseau` de la partie, None sans noyau démarré) ;
`GET /api/aide/bac-a-sable` rend `{"titre", "blocs", "texte"}` (voir `tests/test_aide_bac.py`).

La machine de test n'a pas la règle de pare-feu : une connexion réelle du noyau n'y est pas refusée par le système,
la sonde réelle y rend « ouvert ». L'essai sous la règle réelle est manuel (Fef, R-SEC-27 (e)).
"""
from __future__ import annotations

import socket

import pytest

from .conftest import client_securise
from .outils_bac import JEUX, WINDOWS, noyau, texte

M_NO_15 = ("Le bac à sable bloque les connexions du noyau vers Internet. Téléchargez le fichier avec votre navigateur, "
           "puis ajoutez-le avec « Ajouter un fichier… ».")
WSAEACCES = 10013
PREAMBULE_SONDE = ("import mission_data.preambule_noyau as _p\n"
                   "open('reseau_au_preambule.txt', 'w').write(repr(getattr(_p, 'RESEAU', 'absent')))")
"""Premier code exécuté dans le noyau : écrit l'état de la sonde tel qu'il est avant tout code du joueur (« absent »
si le préambule du noyau n'a pas de sonde : le noyau démarre quand même, les autres tests tournent)."""


def preambule():
    import mission_data.preambule_noyau as P
    return P


def module_noyau():
    import mission_data.noyau as N
    return N


def _erreur(winerror: int, errno_: int = 13) -> OSError:
    """Erreur Windows telle que la lève `socket` (le type, `PermissionError` pour 10013, vient de `winerror`)."""
    return OSError(errno_, "erreur simulée", None, winerror)


# ---------------------------------------------------------------------------
# Sonde, dans le noyau : interprétation du résultat (R-SEC-27 (3))
# ---------------------------------------------------------------------------
def _faux_socket(creation: BaseException | None = None, connexion: BaseException | None = None):
    """Classe qui remplace `socket.socket` : retient les appels, lève `creation` à la création, `connexion` à
    `connect` (None : connexion établie)."""

    class FauxSocket:
        appels: list = []

        def __init__(self, *args, **kwargs):
            FauxSocket.appels.append(("socket", args))
            if creation is not None:
                raise creation

        def settimeout(self, delai):
            FauxSocket.appels.append(("delai", delai))

        def setblocking(self, drapeau):
            FauxSocket.appels.append(("bloquant", drapeau))

        def connect(self, adresse):
            FauxSocket.appels.append(("connexion", tuple(adresse)))
            if connexion is not None:
                raise connexion

        def connect_ex(self, adresse):
            try:
                self.connect(adresse)
            except OSError as e:
                return e.winerror or e.errno
            return 0

        def close(self):
            FauxSocket.appels.append(("fermeture", None))

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self.close()
            return False

    return FauxSocket


@pytest.mark.parametrize("cas, creation, connexion, attendu", [
    ("connexion refusée par le système (WSAEACCES)", None, _erreur(WSAEACCES), "bloque"),
    ("création du socket refusée par le système (WSAEACCES)", _erreur(WSAEACCES), None, "bloque"),
    ("connexion établie", None, None, "ouvert"),
    ("délai dépassé", None, socket.timeout("timed out"), "ouvert"),
    ("refus du destinataire (10061)", None, _erreur(10061, 111), "ouvert"),
    ("réseau injoignable (10051)", None, _erreur(10051, 101), "ouvert"),
    ("accès refusé d'un autre code (5)", None, _erreur(5), "ouvert"),
    ("exception inattendue", None, RuntimeError("panne"), "ouvert"),
    ("exception inattendue à la création", RuntimeError("panne"), None, "ouvert"),
])
def test_rsec27_3_sonde_bloque_seulement_sur_wsaeacces(monkeypatch, cas, creation, connexion, attendu):
    """R-SEC-27 (3) : seul un refus du système (10013) à la création ou à la connexion vaut « bloque » ; tout autre
    résultat vaut « ouvert », sans exception levée (la sonde ne bloque jamais le démarrage, R-NO-02)."""
    P = preambule()
    faux = _faux_socket(creation, connexion)
    monkeypatch.setattr(socket, "socket", faux)
    assert P.sonder_reseau() == attendu, f"{cas} : {faux.appels}"


def test_rsec27_3_sonde_vise_l_adresse_de_documentation_avec_un_delai_d_une_seconde(monkeypatch):
    """R-SEC-27 (3) : tentative vers 192.0.2.1:9 (RFC 5737), délai de 1 s au plus (jamais sans délai)."""
    P = preambule()
    assert P.ADRESSE_SONDE == ("192.0.2.1", 9)
    assert P.DELAI_SONDE == 1.0
    faux = _faux_socket(None, socket.timeout("timed out"))
    monkeypatch.setattr(socket, "socket", faux)
    P.sonder_reseau()
    assert ("connexion", ("192.0.2.1", 9)) in faux.appels, faux.appels
    delais = [v for nom, v in faux.appels if nom == "delai"]
    assert delais and all(v is not None and 0 < v <= 1.0 for v in delais), f"délai de la sonde : {faux.appels}"
    assert ("fermeture", None) in faux.appels, "socket de la sonde non fermé"


# ---------------------------------------------------------------------------
# Serveur : lecture du message « prêt » (une valeur forgée ne promet jamais « bloqué »)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("pret, attendu", [
    ({"pret": True, "reseau": "bloque"}, "bloque"),
    ({"pret": True, "reseau": "ouvert"}, "ouvert"),
    ({"pret": True}, "ouvert"),
    ({"pret": True, "reseau": None}, "ouvert"),
    ({"pret": True, "reseau": "BLOQUE"}, "ouvert"),
    ({"pret": True, "reseau": "bloqué"}, "ouvert"),
    ({"pret": True, "reseau": " bloque"}, "ouvert"),
    ({"pret": True, "reseau": True}, "ouvert"),
    ({"pret": True, "reseau": ["bloque"]}, "ouvert"),
    ({"pret": True, "reseau": {"etat": "bloque"}}, "ouvert"),
])
def test_rsec27_3_lire_reseau_seule_la_valeur_exacte_bloque(pret, attendu):
    """R-SEC-27 (3), R-NO-15 : le serveur ne promet « connexions directes bloquées » que sur la valeur exacte."""
    assert module_noyau().lire_reseau(pret) == attendu


def test_rno15_reseau_inconnu_avant_le_premier_demarrage(tmp_path):
    """R-NO-15 : un noyau jamais démarré n'a pas d'état réseau (None, ni « ouvert » ni « bloque »)."""
    n = noyau(tmp_path / "travail", demarrer=False)
    assert n.reseau is None
    assert module_noyau().SONDE_IMPOSEE is None, "réglage de test laissé en service par défaut"


# ---------------------------------------------------------------------------
# M-NO-15 : connexion refusée depuis une cellule
# ---------------------------------------------------------------------------
def _leve(exc: BaseException, contexte: BaseException | None = None) -> BaseException:
    """`exc` levée comme le fait une bibliothèque (pendant la gestion de `contexte`), puis rattrapée."""
    try:
        if contexte is None:
            raise exc
        try:
            raise contexte
        except BaseException:
            raise exc
    except BaseException as e:
        return e


def test_mno15_nature_refus_reseau_sur_wsaeacces():
    """R-NO-15 : une connexion refusée par le système (10013), seule ou en cause d'une erreur d'`urllib`, est un refus
    « reseau » ; une `PermissionError` de fichier reste une lecture ou une écriture."""
    import urllib.error

    P = preambule()
    assert P.nature_refus(_leve(_erreur(WSAEACCES))) == "reseau"
    assert P.nature_refus(_leve(urllib.error.URLError("refus"), _erreur(WSAEACCES))) == "reseau"
    assert P.nature_refus(_leve(PermissionError(13, "Accès refusé", "C:\\hors-partie\\x.csv"))) == "lecture"


@pytest.mark.parametrize("exc", [socket.timeout("timed out"), _erreur(10061, 111), _erreur(10051, 101),
                                 socket.gaierror(11001, "getaddrinfo failed")])
def test_mno15_autres_erreurs_reseau_sans_m_no_15(exc):
    """R-NO-15 : délai dépassé, refus du destinataire, réseau injoignable, nom inconnu : pas un refus du bac à sable."""
    assert preambule().nature_refus(_leve(exc)) is None


def test_mno15_texte_de_l_aide_du_bac():
    """M-NO-15 : texte exact de `docs/specs/noyau.md`, choisi par le serveur pour la nature « reseau »."""
    from mission_data import rendu
    assert rendu.AIDES_BAC["reseau"] == M_NO_15
    assert rendu.reprendre_erreur({"type": "URLError", "bac": "reseau"})["bac"] == M_NO_15


# ---------------------------------------------------------------------------
# Noyau réel (Windows, sans règle de pare-feu sur la machine de test)
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def lance(tmp_path_factory):
    """Noyau confiné dont le premier code écrit l'état de la sonde (`PREAMBULE_SONDE`)."""
    travail = tmp_path_factory.mktemp("sonde") / "travail"
    n = noyau(travail, preambule=PREAMBULE_SONDE)
    yield n, travail
    n.arreter()


@WINDOWS
def test_rsec27_3_sonde_faite_dans_le_noyau_avant_tout_code_et_a_chaque_demarrage(lance):
    """R-SEC-27 (3), R-NO-02 (4) : la sonde a tourné dans le noyau avant son premier code ; `Noyau.reseau` en vient
    (« ouvert » sans règle) ; un redémarrage refait la sonde dans le nouveau processus."""
    n, travail = lance
    temoin = travail / "reseau_au_preambule.txt"
    assert temoin.read_text(encoding="utf-8") == "'ouvert'", "sonde absente ou faite après le premier code"
    assert n.reseau == "ouvert"
    temoin.unlink()
    n.demarrer()
    assert temoin.read_text(encoding="utf-8") == "'ouvert'"
    assert n.reseau == "ouvert"


@WINDOWS
def test_rsec27c_sonde_imposee_bloque_puis_retiree(lance, monkeypatch):
    """R-SEC-27 (c) : réglage de test « bloque » → `Noyau.reseau` et `derniere_sonde()` à « bloque » ; réglage retiré,
    le démarrage suivant rend l'état mesuré (« ouvert »)."""
    n, _ = lance
    N = module_noyau()
    monkeypatch.setattr(N, "SONDE_IMPOSEE", "bloque")
    n.demarrer()
    assert n.reseau == "bloque" and N.derniere_sonde() == "bloque"
    monkeypatch.setattr(N, "SONDE_IMPOSEE", None)
    n.demarrer()
    assert n.reseau == "ouvert" and N.derniere_sonde() == "ouvert"


CELLULE_REFUS_RESEAU = """
import urllib.error
try:
    raise OSError(13, "accès refusé par le système", None, 10013)
except OSError as e:
    raise urllib.error.URLError(e)
"""
"""Ce que lève `urllib.request.urlopen` quand le pare-feu refuse la connexion au noyau (WinError 10013)."""


@WINDOWS
def test_mno15_connexion_refusee_dans_une_cellule(lance):
    """R-NO-15 : erreur Python suivie de M-NO-15 ; le noyau reste vivant."""
    n, _ = lance
    res = n.executer(CELLULE_REFUS_RESEAU, delai=60)
    assert not res["ok"]
    assert M_NO_15 in texte(res), texte(res)
    assert n.vivant


@WINDOWS
def test_mno15_absent_sans_regle_connexion_reelle(lance):
    """R-NO-15, sans règle : une vraie connexion du noyau vers 192.0.2.1:9 échoue (délai ou réseau), sans refus du
    système, donc sans M-NO-15 (ce serait promettre un blocage qui n'existe pas)."""
    n, _ = lance
    res = n.executer("import urllib.request\nurllib.request.urlopen('http://192.0.2.1:9/', timeout=1)", delai=60)
    assert not res["ok"]
    assert M_NO_15 not in texte(res), texte(res)


# ---------------------------------------------------------------------------
# API : état réseau du noyau et aide selon la dernière sonde
# ---------------------------------------------------------------------------
@WINDOWS
def test_rno15_api_etat_reseau_du_noyau_et_aide(serveur, monkeypatch):
    """R-NO-15, R-NO-13 par l'API : `reseau` None avant le noyau, « ouvert » après son démarrage (aide avec T-RO,
    sans T-RB) ; réglage « bloque » puis redémarrage : « bloque » (aide avec T-RB, sans T-RO)."""
    N = module_noyau()
    p = serveur.Partie.creer(JEUX / "titanic.csv", "Survived", nom="sonde-api")
    serveur.registre.ajouter(p)
    base = f"/api/parties/{p.id}"
    with client_securise(serveur) as c:
        j = c.get(f"{base}/noyau").json()
        assert "reseau" in j and j["reseau"] is None, j
        assert c.post(f"{base}/executer", json={"code": "x = 1"}).json()["ok"]
        assert c.get(f"{base}/noyau").json() == {"etat": "pret", "reseau": "ouvert"}
        aide = c.get("/api/aide/bac-a-sable").json()
        assert "T-RO" in aide["blocs"] and "T-RB" not in aide["blocs"], aide["blocs"]
        from mission_data import aide_bac
        assert aide["titre"] == "Ce que le bac à sable protège"
        assert aide["blocs"] == aide_bac.blocs_en_service("ouvert", windows=True)
        assert aide["texte"] == aide_bac.markdown(aide["blocs"])

        monkeypatch.setattr(N, "SONDE_IMPOSEE", "bloque")
        assert c.post(f"{base}/redemarrer").status_code == 200
        assert c.post(f"{base}/executer", json={"code": "x = 2"}).json()["ok"]
        assert c.get(f"{base}/noyau").json()["reseau"] == "bloque"
        aide = c.get("/api/aide/bac-a-sable").json()
        assert "T-RB" in aide["blocs"] and "T-RO" not in aide["blocs"], aide["blocs"]


# ---------------------------------------------------------------------------
# Lien vers l'aide sous un bac à sable impossible (R-NO-13 : « depuis M-NO-01, M-NO-02 »), revue Testo de T14
# ---------------------------------------------------------------------------
def test_rno13_bac_impossible_la_reponse_de_cellule_demande_le_lien_d_aide(serveur, monkeypatch):
    """R-NO-13 : une cellule refusée parce que le bac à sable n'a pas pu être mis en place (M-NO-01, étape
    « contrôle ») porte `erreur.aide_bac` vrai, que la page traduit en lien vers l'aide ; une réponse d'échec
    ordinaire du noyau (délai, mémoire) ne le porte pas."""
    from mission_data import bac_a_sable as B
    N = module_noyau()

    def lancer_en_echec(n):
        raise B.EchecBacASable("contrôle")

    monkeypatch.setattr(B, "lancer", lancer_en_echec)
    monkeypatch.setattr(B, "plafond_memoire", lambda: 2**30)
    p = serveur.Partie.creer(JEUX / "titanic.csv", "Survived", nom="lien-aide-m-no-01")
    serveur.registre.ajouter(p)
    with client_securise(serveur) as c:
        r = c.post(f"/api/parties/{p.id}/executer", json={"code": "x = 1"}).json()
    assert r["ok"] is False and r["erreur"]["type"] == "Noyau", r
    assert "contrôle" in r["erreur"]["message"], r
    assert r["erreur"]["aide_bac"] is True, r
    assert N.Noyau.reponse_echec("délai dépassé", redemarre=True)["erreur"]["aide_bac"] is False


def test_ano03_systeme_non_windows_m_no_02_avec_lien_et_aide_t_h(serveur, monkeypatch):
    """A-NO-03, R-NO-03 : système simulé non Windows : aucune cellule exécutée, M-NO-02 avec le lien d'aide
    (`aide_bac`), et l'aide composée de T-H puis T-C."""
    from mission_data import bac_a_sable as B
    monkeypatch.setattr(B, "est_windows", lambda: False)
    p = serveur.Partie.creer(JEUX / "titanic.csv", "Survived", nom="non-windows")
    serveur.registre.ajouter(p)
    with client_securise(serveur) as c:
        r = c.post(f"/api/parties/{p.id}/executer", json={"code": "x = 1"}).json()
        aide = c.get("/api/aide/bac-a-sable").json()
    assert r["ok"] is False and r["erreur"]["message"] == B.M_NO_02, r
    assert r["erreur"]["aide_bac"] is True, r
    assert aide["blocs"] == ["T-H", "T-C"], aide["blocs"]
