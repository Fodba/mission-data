"""T12, R-NO-14 : « Préparation du bac à sable… » pendant le démarrage du noyau ; ouverture d'une mission quand le
bac à sable ne démarre pas (revue Testo de T12).

Règles : `docs/specs/noyau.md` R-NO-14 (l'indicateur affiche « Préparation du bac à sable… » tant que le préambule
n'a pas répondu), M-NO-01 (« Réessayez »), `docs/criteres-comprehension.md` C-14, maquette
`graphisme/maquettes/bac-a-sable.html#preparation`.

Contrat fixé par ces tests :
- `GET /api/parties/{pid}/noyau` → `{"etat": "arrete" | "preparation" | "pret", "reseau": …}` (T14 : `reseau`
  est None tant qu'aucune sonde n'a répondu pour ce démarrage, puis « bloque » ou « ouvert ») ; ne démarre aucun noyau et répond
  sans attendre la requête qui le démarre (elle tient le verrou de la partie) ; « preparation » du lancement du bac
  à sable jusqu'à la réponse du préambule ; jamais bloqué sur « preparation » après un démarrage en échec.
- Page de mission : pendant le démarrage, `.chargement.preparation` (`role="status"`) avec « Préparation du bac à
  sable… » et son explication, puis la mission.
- Ouverture d'une mission : seul l'échec du **démarrage** du noyau est absorbé (la mission s'ouvre, M-NO-01 à la
  première cellule) ; une autre erreur du noyau pendant la pose des variables fournies n'est pas masquée par une
  mission ouverte sans ses variables.
- « Réessayez » (M-NO-01) : quand une cellule de la mission redémarre enfin le noyau, les variables fournies par la
  mission sont posées avant que la cellule s'exécute (comme après « Redémarrer »).
"""
from __future__ import annotations

import importlib.util
import os
import re
import threading
import time
from pathlib import Path

import pytest

from .attente_noyau import attendre_noyau_pret
from .outils_bac import JEUX, WINDOWS, bac, noyau

RACINE = Path(__file__).resolve().parents[1]
DUREE_MAX_ROUTE = 1.0
"""Secondes au plus pour lire l'état pendant un démarrage (la route ne doit pas attendre le verrou de la partie)."""
TEXTE = "Préparation du bac à sable…"
EXPLICATION = "Le premier démarrage peut prendre plus de temps."
DELAI = 15_000
DELAI_PARTIE = 90_000
DELAI_PREPARATION = 60_000
"""Millisecondes laissées à l'écran « Préparation du bac à sable… » pour apparaître (la fin de la préparation, elle,
s'attend sur l'état du noyau : `attente_noyau`)."""


def _partie(serveur):
    p = serveur.Partie.creer(JEUX / "titanic.csv", "Survived")
    serveur.registre.ajouter(p)
    return p


def _mission_jouable(serveur, p, avec_fournies: bool = False) -> str:
    for mid, m in serveur.PAR_ID.items():
        if m.disponible(p.ctx) is None and (not avec_fournies or m.fournies(p.ctx)):
            return mid
    pytest.fail("aucune mission jouable sur le Titanic" + (" avec variables fournies" if avec_fournies else ""))


def _suivre(client, url: str, fil: threading.Thread) -> list[tuple[str, float]]:
    """États lus pendant que `fil` tourne, avec la durée de chaque lecture."""
    vus = []
    while fil.is_alive():
        debut = time.monotonic()
        r = client.get(url)
        assert r.status_code == 200, r.text[:300]
        vus.append((r.json()["etat"], time.monotonic() - debut))
        time.sleep(0.1)
    return vus


# ---------------------------------------------------------------------------
# Route d'état et `Noyau.etat`
# ---------------------------------------------------------------------------
def test_rno14_route_d_etat_ne_demarre_pas_le_noyau(client, serveur):
    p = _partie(serveur)
    for _ in range(2):
        r = client.get(f"/api/parties/{p.id}/noyau")
        assert r.status_code == 200 and r.json() == {"etat": "arrete", "reseau": None}, r.text[:300]
    assert p._noyau is None, "R-NO-14 : lire l'état a créé ou démarré le noyau"
    assert client.get("/api/parties/inconnue/noyau").status_code == 404


def test_rno14_preparation_lue_sans_attendre_puis_arrete_si_le_bac_a_sable_echoue(client, serveur, monkeypatch):
    """Démarrage retenu dans le lancement du bac à sable : la route répond « preparation » aussitôt ; le lancement
    échoue (M-NO-01) : l'état revient à « arrete », jamais bloqué sur « preparation »."""
    p = _partie(serveur)
    mid = _mission_jouable(serveur, p)
    entre, libere = threading.Event(), threading.Event()

    def lancer_retenu(n):
        entre.set()
        assert libere.wait(60), "lancement jamais libéré par le test"
        raise bac().EchecBacASable("contrôle")

    monkeypatch.setattr(bac(), "lancer", lancer_retenu)
    monkeypatch.setattr(bac(), "plafond_memoire", lambda: 2**30)
    reponse = {}
    fil = threading.Thread(target=lambda: reponse.setdefault("r", client.get(f"/api/parties/{p.id}/missions/{mid}")))
    fil.start()
    try:
        assert entre.wait(120), "l'ouverture de la mission n'a pas démarré le noyau"
        debut = time.monotonic()
        r = client.get(f"/api/parties/{p.id}/noyau")
        duree = time.monotonic() - debut
        assert r.json() == {"etat": "preparation", "reseau": None}, r.text[:300]
        assert duree < DUREE_MAX_ROUTE, f"R-NO-14 : la route d'état a attendu le démarrage ({duree:.2f} s)"
    finally:
        libere.set()
        fil.join(120)
    assert reponse["r"].status_code == 200, reponse["r"].text[:300]
    assert client.get(f"/api/parties/{p.id}/noyau").json() == {"etat": "arrete", "reseau": None}, (
        "R-NO-14 : démarrage en échec, l'état reste « preparation »")


@WINDOWS
def test_rno14_preparation_jusqu_a_la_reponse_du_preambule(tmp_path):
    """Le processus tourne déjà (bac à sable posé) mais le préambule n'a pas répondu : encore « preparation »."""
    n = noyau(tmp_path / "travail", preambule="import time\ntime.sleep(4)", demarrer=False)
    vus = []
    fil = threading.Thread(target=n.demarrer)
    fil.start()
    try:
        while fil.is_alive():
            vus.append((n.etat, n.vivant))
            time.sleep(0.05)
        fil.join()
        assert ("preparation", True) in vus, f"R-NO-14 : préambule en cours sans « preparation » : {sorted(set(vus))}"
        assert n.etat == "pret"
    finally:
        n.arreter()
    assert n.etat == "arrete"


@WINDOWS
def test_rno14_etat_pendant_l_ouverture_d_une_mission(client, serveur):
    """Vrai bac à sable : « arrete », puis « preparation » lue sans attendre pendant l'ouverture, puis « pret »."""
    p = _partie(serveur)
    mid = _mission_jouable(serveur, p)
    url = f"/api/parties/{p.id}/noyau"
    assert client.get(url).json() == {"etat": "arrete", "reseau": None}
    reponse = {}
    fil = threading.Thread(target=lambda: reponse.setdefault("r", client.get(f"/api/parties/{p.id}/missions/{mid}")))
    fil.start()
    vus = _suivre(client, url, fil)
    fil.join()
    assert reponse["r"].status_code == 200, reponse["r"].text[:300]
    etats = [e for e, _ in vus]
    assert "preparation" in etats, f"R-NO-14 : « preparation » jamais lue pendant le démarrage : {etats}"
    assert max(d for _, d in vus) < DUREE_MAX_ROUTE, f"R-NO-14 : la route d'état a attendu : {vus}"
    final = client.get(url).json()
    assert final["etat"] == "pret" and final["reseau"] in ("bloque", "ouvert"), final


# ---------------------------------------------------------------------------
# Ouverture d'une mission quand le noyau ne démarre pas (revue Testo de T12)
# ---------------------------------------------------------------------------
class NoyauFactice:
    """Noyau sans processus : démarrages en échec programmés (M-NO-01), journal des appels."""

    def __init__(self, echecs: int = 0, vivant: bool = False, erreur_injection: Exception | None = None):
        self.echecs, self.vivant, self.erreur_injection = echecs, vivant, erreur_injection
        self.journal: list = []

    @property
    def etat(self) -> str:
        return "pret" if self.vivant else "arrete"

    def demarrer(self) -> None:
        self.journal.append(("demarrer",))
        if self.echecs:
            self.echecs -= 1
            raise bac().EchecBacASable("contrôle")
        self.vivant = True

    def injecter(self, **valeurs) -> None:
        if self.erreur_injection:
            raise self.erreur_injection
        self.journal.append(("injecter", tuple(sorted(valeurs))))

    def executer(self, code: str, delai: float = 90) -> dict:
        self.journal.append(("executer", code))
        return {"ok": True, "stdout": "", "stderr": "", "resultat": None, "figures": [], "erreur": None}

    def variables(self) -> list:
        return []

    def arreter(self) -> None:
        self.vivant = False


def test_t12_ouvrir_ne_masque_pas_une_erreur_du_noyau_hors_demarrage(serveur):
    """Noyau démarré, pose des variables fournies en échec (processus arrêté, M-NO-08…) : l'erreur remonte, comme
    avant T12. Seul l'échec du démarrage (M-NO-01) ouvre la mission sans ses variables."""
    from mission_data.noyau import ErreurNoyau

    p = _partie(serveur)
    mid = _mission_jouable(serveur, p, avec_fournies=True)
    p._noyau = NoyauFactice(vivant=True, erreur_injection=ErreurNoyau("le processus Python s'est arrêté"))
    with pytest.raises(ErreurNoyau):
        p.ouvrir(mid)


def test_t12_m_no_01_reessayer_pose_les_variables_fournies_avant_la_cellule(client, serveur):
    """M-NO-01 dit « Réessayez » : la mission s'est ouverte sans noyau ; la cellule suivante le démarre enfin. Ses
    variables fournies doivent être posées avant la cellule, sinon la mission reste sans elles (NameError)."""
    p = _partie(serveur)
    mid = _mission_jouable(serveur, p, avec_fournies=True)
    attendues = ("injecter", tuple(sorted(serveur.PAR_ID[mid].fournies(p.ctx))))
    factice = p._noyau = NoyauFactice(echecs=1)
    r = client.get(f"/api/parties/{p.id}/missions/{mid}")
    assert r.status_code == 200 and r.json()["fournies"] == [], r.text[:300]
    code = "x = 1"
    r = client.post(f"/api/parties/{p.id}/executer", json={"code": code, "mission": mid, "cellules": [code]})
    assert r.status_code == 200 and r.json()["ok"], r.text[:300]
    journal = factice.journal
    assert ("executer", code) in journal, journal
    avant = journal[:journal.index(("executer", code))]
    assert attendues in avant, (
        f"M-NO-01 puis réessai : variables fournies de {mid} jamais posées avant la cellule ; appels : {journal}")


# ---------------------------------------------------------------------------
# Page de mission (navigateur)
# ---------------------------------------------------------------------------
def _captures():
    spec = importlib.util.spec_from_file_location("captures_du_projet", RACINE / "outils" / "captures.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def jeu(tmp_path_factory):
    """Jeu lancé (sous-processus) sur des sauvegardes neuves sous `--basetemp` (dans le projet, R-NO-02)."""
    captures = _captures()
    env = dict(os.environ, MISSION_DATA_SAUVEGARDES=str(tmp_path_factory.mktemp("sauvegardes")), PYTHONUTF8="1")
    serveur, adresse = captures.lancer_serveur(captures.port_libre(), env)
    yield adresse
    serveur.arreter()


def _bouton(page, debut: str):
    return page.get_by_role("button", name=re.compile("^\\s*" + re.escape(debut)))


@WINDOWS
def test_rno14_c14_page_de_mission_affiche_la_preparation_puis_la_mission(jeu):
    """Partie neuve (Mutuelle Horizon Santé), première mission ouverte : « Préparation du bac à sable… » avec son
    explication, annoncé (`role="status"`), puis la mission elle-même."""
    from playwright.sync_api import expect, sync_playwright

    with sync_playwright() as pw:
        nav = pw.chromium.launch(channel="msedge", headless=True)
        try:
            page = nav.new_page(viewport={"width": 1280, "height": 900})
            page.set_default_timeout(DELAI)
            expect.set_options(timeout=DELAI)
            page.goto(jeu)
            page.wait_for_load_state("networkidle")
            passer = _bouton(page, "Passer l'introduction")
            if passer.count() and passer.first.is_visible():
                passer.first.click()
            page.locator("[data-chemin]").filter(has_text="Mutuelle Horizon Santé").click()
            _bouton(page, "Passer au cadrage").first.click()
            page.locator("#lancer").click()
            commencer = _bouton(page, "Commencer la semaine 1")
            expect(commencer.first).to_be_visible(timeout=DELAI_PARTIE)
            commencer.first.click()
            page.wait_for_url(re.compile(r"#/p/[^/]+$"))
            pid = re.search(r"#/p/([^/]+)$", page.url).group(1)
            page.goto(page.url + "/m/s1.charger")
            ecran = page.locator(".chargement.preparation")
            expect(ecran).to_be_visible(timeout=DELAI_PREPARATION)
            assert ecran.get_attribute("role") == "status"
            expect(ecran).to_contain_text(TEXTE)
            expect(ecran).to_contain_text(EXPLICATION)
            attendre_noyau_pret(page, pid)  # au tout premier démarrage de l'installation, plus de 90 s
            expect(page.locator(".brief h1")).to_be_visible()
            expect(ecran).to_have_count(0)
        finally:
            nav.close()
