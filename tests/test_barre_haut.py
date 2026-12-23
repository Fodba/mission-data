"""Mise en page de la barre du haut dans le vrai navigateur (T20) : une seule ligne, rien ne déborde.

Constat (capture 26_epilogue_900) : à 900 px, « Mission Data » et « 70 XP » passent sur deux lignes et le titre
du fil d'Ariane est coupé à « Livraison a… ». Contrat fixé par ces tests :
- la barre reste sur une seule ligne (hauteur de la barre inchangée, aucun texte de la barre sur plusieurs lignes) ;
- aucun débordement horizontal (la barre, la page) et chaque élément visible de la barre reste dans la fenêtre ;
- à 1280 et 900 px, le nom du client et la cible du fil sont lisibles en entier : seul le titre de la page
  s'abrège (ellipse) ;
- à 720 et 600 px la barre se replie (marque réduite au logo, cible masquée) mais les onglets, le fil et les
  points d'expérience restent présents et cliquables (dans la fenêtre, non recouverts).
Trois pages d'une partie : carte des missions, mission au titre long, épilogue (« Livraison au client »).
Jeu lancé comme par `lancer.bat`, Edge du système sans fenêtre (même lancement que test_mise_en_page_cellule).

T24 (rechargement d'une page de mission) : la route de la mission tient le noyau (12 s à chaud, plus de 2 min au
premier démarrage) ; la barre de la partie se dessine dès la réponse de `GET /api/parties/{pid}`, qui ne l'attend
pas. Les tests retiennent la réponse de la mission (interception du navigateur) au lieu de dépendre du noyau.
Si le joueur quitte la page pendant le chargement, ni la barre ni la page ne sont réécrites par la mission.

T27 (revue de Testo) : même contrat pour l'accueil et l'introduction, qui écrivent après une attente. Le joueur part
vers les cours pendant qu'un appel de l'accueil (ou l'enregistrement de « Passer l'introduction ») est retenu ;
la réponse tardive, qu'elle réussisse ou échoue, ne doit recouvrir ni la page des cours ni sa barre.
"""
from __future__ import annotations

import importlib.util
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from .attente_noyau import attendre_noyau_pret

RACINE = Path(__file__).resolve().parents[1]
DELAI = 15_000
"""Millisecondes laissées à un écran pour apparaître."""
DELAI_PARTIE = 90_000
"""Création d'une partie : contexte et export abîmé construits par le serveur."""
HAUTEUR = 900
HAUTEUR_BARRE = 52
"""Hauteur de la barre du haut sur une ligne (style.css, `.barre`)."""
PAGES = {"carte": "", "mission": "/m/s1.charger", "epilogue": "/epilogue"}

MESURE = """() => {
  const barre = document.getElementById('barre');
  const b = barre.getBoundingClientRect();
  const largeur = document.documentElement.clientWidth;
  const plies = [];
  const hors = [];
  const coupes = [];
  const recouverts = [];
  const presents = {};
  const feuilles = [...barre.querySelectorAll('a, strong, span, code, div')]
    .filter((e) => [...e.childNodes].some((n) => n.nodeType === 3 && n.data.trim()));
  for (const e of feuilles) {
    const s = getComputedStyle(e);
    const r = e.getBoundingClientRect();
    if (s.display === 'none' || s.visibility === 'hidden' || r.width === 0) continue;
    const lignes = new Set();
    for (const n of e.childNodes) {
      if (n.nodeType !== 3 || !n.data.trim()) continue;
      const g = document.createRange();
      g.selectNodeContents(n);
      for (const x of g.getClientRects()) lignes.add(Math.round(x.top / 4));
    }
    const nom = (e.className || e.tagName) + ':' + e.textContent.trim().slice(0, 24);
    if (lignes.size > 1) plies.push(nom);
    if (r.left < -0.5 || r.right > largeur + 0.5) hors.push(nom);
    if (e.scrollWidth > e.clientWidth + 1 && s.textOverflow === 'ellipsis') coupes.push(e.textContent.trim());
  }
  const q = (sel) => { const e = barre.querySelector(sel); return e && getComputedStyle(e).display !== 'none' ? e : null; };
  for (const [nom, sel] of [['marque', '.marque'], ['onglets', '.onglets'], ['xp', '.xp'], ['fil', '.fil']]) {
    const e = q(sel);
    if (!e) { presents[nom] = null; continue; }
    const r = e.getBoundingClientRect();
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    const dessus = document.elementFromPoint(cx, cy);
    presents[nom] = !!dessus && e.contains(dessus);
  }
  const cible = q('.fil code');
  return {
    hauteur: Math.round(b.height), largeur,
    debordePage: document.documentElement.scrollWidth > largeur,
    debordeBarre: barre.scrollWidth > barre.clientWidth + 1,
    plies, hors, coupes, presents,
    cibleVisible: !!cible && cible.getBoundingClientRect().right <= barre.querySelector('.fil').getBoundingClientRect().right + 0.5,
    clientVisible: (() => { const c = q('.fil a strong'); return !!c && c.scrollWidth <= c.clientWidth + 1; })(),
    clientDansFil: (() => {
      const c = q('.fil a strong');
      return !!c && c.getBoundingClientRect().right <= barre.querySelector('.fil').getBoundingClientRect().right + 0.5;
    })(),
    titreVisible: (() => { const t = q('.fil > strong'); return !!t && t.getBoundingClientRect().width > 8; })(),
  };
}"""


def _captures():
    spec = importlib.util.spec_from_file_location("captures_du_projet", RACINE / "outils" / "captures.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def jeu(tmp_path_factory):
    """Jeu lancé (sous-processus) sur des sauvegardes neuves : rend l'adresse à secret affichée au lancement."""
    captures = _captures()
    port = captures.port_libre()
    env = dict(os.environ, MISSION_DATA_SAUVEGARDES=str(tmp_path_factory.mktemp("sauvegardes")), PYTHONUTF8="1")
    serveur, adresse = captures.lancer_serveur(port, env)
    yield adresse
    serveur.arreter()


@pytest.fixture(scope="module")
def navigateur():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        nav = p.chromium.launch(channel="msedge", headless=True)  # Edge du système, comme outils/captures.py
        yield nav
        nav.close()


def _nouvelle_page(navigateur, largeur: int):
    from playwright.sync_api import expect

    expect.set_options(timeout=DELAI)
    contexte = navigateur.new_context(viewport={"width": largeur, "height": HAUTEUR})
    page = contexte.new_page()
    page.set_default_timeout(DELAI)
    return contexte, page


def _ouvrir(page, adresse: str) -> None:
    """Ouvre le jeu par l'adresse de lancement et attend la fin des appels à l'API."""
    page.goto(adresse)
    page.wait_for_load_state("networkidle")


def _bouton(page, debut: str):
    return page.get_by_role("button", name=re.compile("^\\s*" + re.escape(debut)))


@pytest.fixture(scope="module")
def partie(jeu, navigateur):
    """Partie créée une fois sur un dossier d'exemple (parcours de test_parcours_recit A-SC-02), noyau démarré par
    l'ouverture de sa mission (`attente_noyau`) : les tests mesurent la mise en page, pas le démarrage. Rend son id."""
    from playwright.sync_api import expect

    contexte, page = _nouvelle_page(navigateur, 1280)
    try:
        _ouvrir(page, jeu)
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
        page.goto(page.url + PAGES["mission"])
        attendre_noyau_pret(page, pid)
        page.wait_for_selector("#barre .xp")
        return pid
    finally:
        contexte.close()


@pytest.mark.parametrize("largeur", (1280, 900, 720, 600))
@pytest.mark.parametrize("page_nom", sorted(PAGES))
def test_t20_barre_du_haut_sur_une_ligne_sans_debordement(jeu, navigateur, partie, largeur, page_nom):
    """T20 : la barre ne se replie pas sur deux lignes, ne déborde pas, et garde ses éléments accessibles."""
    contexte, page = _nouvelle_page(navigateur, largeur)
    try:
        _ouvrir(page, jeu)
        page.goto(page.url.split("#")[0] + f"#/p/{partie}{PAGES[page_nom]}")
        page.wait_for_selector("#barre .xp")
        page.wait_for_load_state("networkidle")
        m = page.evaluate(MESURE)
        assert m["hauteur"] <= HAUTEUR_BARRE + 1, f"{page_nom} {largeur} px : barre sur plusieurs lignes ({m['hauteur']} px)"
        assert not m["plies"], f"{page_nom} {largeur} px : textes de la barre sur plusieurs lignes : {m['plies']}"
        assert not m["debordePage"], f"{page_nom} {largeur} px : débordement horizontal de la page"
        assert not m["debordeBarre"], f"{page_nom} {largeur} px : débordement horizontal de la barre"
        assert not m["hors"], f"{page_nom} {largeur} px : éléments hors de la fenêtre : {m['hors']}"
        for nom in ("marque", "onglets", "xp", "fil"):
            assert m["presents"][nom], f"{page_nom} {largeur} px : « {nom} » absent ou recouvert ({m['presents']})"
        if largeur >= 900:
            assert m["clientVisible"], f"{page_nom} {largeur} px : nom du client abrégé ({m['coupes']})"
            assert m["cibleVisible"], f"{page_nom} {largeur} px : cible du fil coupée ou absente"
    finally:
        contexte.close()


NOM_LONG = "Cabinet de conseil en assurance et prévoyance collective du grand ouest — direction régionale"[:76]
"""Nom de client saisi de 76 caractères (la saisie en accepte jusqu'à 80)."""


@pytest.mark.parametrize("largeur", (1280, 900))
def test_t20_nom_de_client_long_s_abrege_sans_chasser_le_reste(jeu, navigateur, partie, largeur):
    """T20 (revue de Testo) : un nom de client très long s'abrège par une ellipse ; la barre reste sur une ligne,
    le nom ne dépasse pas le fil, la cible et le titre de la page restent présents."""
    contexte, page = _nouvelle_page(navigateur, largeur)
    try:
        _ouvrir(page, jeu)
        page.goto(page.url.split("#")[0] + f"#/p/{partie}{PAGES['mission']}")
        page.wait_for_selector("#barre .xp")
        page.wait_for_load_state("networkidle")
        page.evaluate("(nom) => { document.querySelector('#barre .fil a strong').textContent = nom; }", NOM_LONG)
        m = page.evaluate(MESURE)
        assert m["hauteur"] <= HAUTEUR_BARRE + 1, f"{largeur} px : barre sur plusieurs lignes ({m['hauteur']} px)"
        assert not m["plies"], f"{largeur} px : textes sur plusieurs lignes : {m['plies']}"
        assert not m["debordeBarre"] and not m["debordePage"], f"{largeur} px : débordement horizontal"
        assert m["clientDansFil"], f"{largeur} px : le nom du client dépasse le fil"
        assert NOM_LONG in m["coupes"], f"{largeur} px : le nom long n'est pas abrégé par une ellipse"
        assert m["cibleVisible"], f"{largeur} px : cible du fil coupée ou absente"
        assert m["titreVisible"], f"{largeur} px : titre de la page disparu"
    finally:
        contexte.close()


BARRE_SANS_MISSION = DELAI
"""Millisecondes laissées à la barre de la partie pour paraître pendant que la mission est retenue (T24). La mission
reste retenue jusqu'à ce que le test la relâche : ce délai ne mesure pas la vitesse de `GET /api/parties/{pid}` (qui
ne prend pas le verrou de la partie), il prouve que la barre n'attend pas la mission."""
MISSION = "s1.charger"


class _Retenue:
    """Retient dans le navigateur la première requête vers chacun des `chemins` (adresse sans requête), jusqu'à
    `relacher` : simule une route lente (mission qui attend le noyau) sans dépendre du noyau. Les requêtes suivantes
    vers les mêmes chemins passent."""

    def __init__(self, page, *chemins: str):
        self.chemins = set(chemins)
        self.vus: set[str] = set()
        self.tenues: list = []
        page.route(lambda url: urlsplit(url).path in self.chemins, self._tenir)

    def _tenir(self, route) -> None:
        chemin = urlsplit(route.request.url).path
        if chemin in self.vus:
            route.continue_()
            return
        self.vus.add(chemin)
        self.tenues.append(route)

    def relacher(self) -> None:
        """Laisse partir les requêtes retenues (sans effet sur une requête abandonnée par la page)."""
        from playwright.sync_api import Error

        for route in self.tenues:
            try:
                route.continue_()
            except Error:
                pass
        self.tenues.clear()


ACCUEIL = '#barre .lien-barre[href="#/introduction"]'
"""Lien propre à la barre de l'accueil (« Revoir l'introduction ») : signe que la barre est celle de l'accueil.
`#barre .lien-barre` seul désigne aujourd'hui trois liens (introduction, aide du bac à sable de T14, cours de T09)
et viole le mode strict de Playwright."""


def _adresse_mission(page, pid: str) -> str:
    return page.url.split("#")[0] + f"#/p/{pid}/m/{MISSION}"


def test_t24_rechargement_d_une_mission_barre_de_la_partie_sans_attendre_la_mission(jeu, navigateur, partie):
    """T24 : F5 sur une page de mission. Tant que la mission n'a pas répondu (noyau en démarrage), la barre montre
    déjà la partie (client, onglets, XP) et non une barre vide ou celle de l'accueil ; le titre de la mission
    s'ajoute quand elle arrive."""
    from playwright.sync_api import expect

    contexte, page = _nouvelle_page(navigateur, 1280)
    retenue = None
    try:
        _ouvrir(page, jeu)
        page.goto(_adresse_mission(page, partie))
        page.wait_for_selector("#barre .fil > strong")
        client = page.locator("#barre .fil a strong").inner_text()
        xp = page.locator("#barre .xp").inner_text()
        titre = page.locator("#barre .fil > strong").inner_text()

        retenue = _Retenue(page, f"/api/parties/{partie}/missions/{MISSION}")
        page.reload()
        expect(page.locator("#barre .xp")).to_have_text(xp, timeout=BARRE_SANS_MISSION)
        expect(page.locator("#barre .fil a strong")).to_have_text(client)
        expect(page.locator("#barre .onglets")).to_be_visible()
        expect(page.locator("#barre .lien-barre")).to_have_count(0)
        assert retenue.tenues, "la mission n'a pas été demandée au rechargement"
        expect(page.locator("#app .chargement")).to_be_visible()
        expect(page.locator("#app .mission")).to_have_count(0)

        retenue.relacher()
        expect(page.locator("#barre .fil > strong")).to_have_text(titre)
        expect(page.locator("#app .mission")).to_be_visible()
    finally:
        if retenue:
            retenue.relacher()
        contexte.close()


def test_t24_quitter_une_mission_en_chargement_ne_reecrit_ni_la_barre_ni_la_page(jeu, navigateur, partie):
    """T24 : le joueur ouvre une mission puis revient à l'accueil avant qu'elle ait répondu. Les réponses tardives
    de la partie et de la mission ne remplacent ni la barre de l'accueil ni la page de l'accueil."""
    from playwright.sync_api import expect

    contexte, page = _nouvelle_page(navigateur, 1280)
    chemin_mission = f"/api/parties/{partie}/missions/{MISSION}"
    retenue = None
    try:
        _ouvrir(page, jeu)
        expect(page.locator(ACCUEIL)).to_be_visible()
        retenue = _Retenue(page, f"/api/parties/{partie}", chemin_mission)
        page.goto(_adresse_mission(page, partie))
        for _ in range(50):
            if len(retenue.tenues) == 2:
                break
            page.wait_for_timeout(100)
        assert len(retenue.tenues) == 2, f"partie et mission non demandées ensemble : {sorted(retenue.vus)}"

        page.locator("#barre .marque").click()
        expect(page.locator(ACCUEIL)).to_be_visible()
        expect(page.locator("#app [data-chemin]").first).to_be_visible()

        chemins = sorted(retenue.vus)
        with page.expect_response(lambda r: urlsplit(r.url).path == chemins[0], timeout=DELAI_PARTIE), \
                page.expect_response(lambda r: urlsplit(r.url).path == chemins[1], timeout=DELAI_PARTIE):
            retenue.relacher()
        page.wait_for_timeout(500)  # laisse au code de la page le temps de traiter les réponses tardives
        expect(page.locator("#barre .xp")).to_have_count(0)
        expect(page.locator(ACCUEIL)).to_be_visible()
        expect(page.locator("#app .mission")).to_have_count(0)
        expect(page.locator("#app [data-chemin]").first).to_be_visible()
    finally:
        if retenue:
            retenue.relacher()
        contexte.close()


AUTRE_MISSION = "s1.types"


def test_t24_mission_abandonnee_ne_retire_pas_le_nettoyage_de_la_mission_ouverte(jeu, navigateur, partie):
    """T24 (revue) : le joueur ouvre une mission A, part vers une mission B avant que A ait répondu ; B s'affiche,
    puis A répond enfin. La réponse tardive de A ne doit rien écrire, pas même le nettoyage que le routeur garde
    pour la page ouverte : en quittant B, son carnet est enregistré (`carnet.sauver`, POST des cellules de B)."""
    from playwright.sync_api import expect

    contexte, page = _nouvelle_page(navigateur, 1280)
    chemin_a = f"/api/parties/{partie}/missions/{MISSION}"
    cellules_b = f"/api/parties/{partie}/missions/{AUTRE_MISSION}/cellules"
    retenue = None
    try:
        _ouvrir(page, jeu)
        retenue = _Retenue(page, chemin_a)
        page.goto(_adresse_mission(page, partie))
        for _ in range(50):
            if retenue.tenues:
                break
            page.wait_for_timeout(100)
        assert retenue.tenues, "la mission A n'a pas été demandée"

        page.goto(page.url.split("#")[0] + f"#/p/{partie}/m/{AUTRE_MISSION}")
        expect(page.locator("#app .mission")).to_be_visible()

        with page.expect_response(lambda r: urlsplit(r.url).path == chemin_a, timeout=DELAI_PARTIE):
            retenue.relacher()
        page.wait_for_timeout(500)  # laisse au code de la page A le temps de traiter sa réponse tardive
        expect(page.locator("#app .mission")).to_be_visible()

        with page.expect_request(lambda r: urlsplit(r.url).path == cellules_b, timeout=DELAI):
            page.locator("#barre .marque").click()
    finally:
        if retenue:
            retenue.relacher()
        contexte.close()


BIBLIOTHEQUE = "#app .cours-bibliotheque"
"""Page des cours (`cours.js`, `pageBibliotheque`), destination du joueur dans les tests T27."""
LIEN_COURS = '#barre a[href="#/cours"]'
"""Lien « Cours » de la barre hors partie (accueil, introduction)."""


def _repondre(route, fin: str) -> None:
    """Laisse partir une requête retenue : réponse du serveur (`reponse`) ou panne simulée (`echec`, HTTP 500)."""
    from playwright.sync_api import Error

    try:
        if fin == "echec":
            route.fulfill(status=500, json={"detail": "panne simulée par le test"})
        else:
            route.continue_()
    except Error:
        pass  # requête déjà abandonnée par la page


def _attendre(page, tenues: list, quoi: str) -> None:
    for _ in range(50):
        if tenues:
            return
        page.wait_for_timeout(100)
    raise AssertionError(f"{quoi} n'a pas été demandé")


def _introduction_vue(page, jeu: str) -> None:
    """Ouvre le jeu et passe l'introduction si elle s'affiche (sauvegardes neuves) : l'accueil s'ouvre ensuite seul."""
    from playwright.sync_api import expect

    _ouvrir(page, jeu)
    passer = _bouton(page, "Passer l'introduction")
    if passer.count() and passer.first.is_visible():
        passer.first.click()
    expect(page.locator(ACCUEIL)).to_be_visible()
    page.wait_for_load_state("networkidle")


def _cours_intacts(page) -> None:
    """La page des cours et sa barre sont restées celles des cours après la réponse tardive."""
    from playwright.sync_api import expect

    page.wait_for_timeout(500)  # laisse au code de la page abandonnée le temps de traiter la réponse tardive
    expect(page.locator(BIBLIOTHEQUE)).to_be_visible()
    expect(page.locator("#app .accueil")).to_have_count(0)
    expect(page.locator("#app .intro")).to_have_count(0)
    expect(page.locator("#app").get_by_text("Impossible d'afficher cette page")).to_have_count(0)
    expect(page.locator(ACCUEIL)).to_have_count(0)
    expect(page.locator(f"{LIEN_COURS}.actif")).to_be_visible()
    assert page.url.endswith("#/cours"), f"adresse changée : {page.url}"


@pytest.mark.parametrize("fin", ("reponse", "echec"))
@pytest.mark.parametrize("appel", ("/api/preferences", "/api/accueil"))
def test_t27_accueil_tardif_ne_recouvre_pas_les_cours(jeu, navigateur, appel, fin):
    """T27 : l'accueil se recharge, un de ses deux appels est retenu, le joueur ouvre les cours ; quand l'appel
    répond enfin (ou échoue), ni l'accueil ni la page d'erreur du routeur ne s'écrivent sur les cours.
    `/api/preferences` retenu : la barre est encore vide, le joueur change d'adresse ; `/api/accueil` retenu : la
    barre de l'accueil est posée, il clique « Cours »."""
    from playwright.sync_api import expect

    contexte, page = _nouvelle_page(navigateur, 1280)
    tenues: list = []
    vus: set[str] = set()

    def tenir(route) -> None:
        if route.request.method != "GET" or vus:
            route.continue_()
            return
        vus.add(appel)
        tenues.append(route)

    try:
        _introduction_vue(page, jeu)
        page.route(lambda url: urlsplit(url).path == appel, tenir)
        page.reload()
        _attendre(page, tenues, appel)
        if appel == "/api/accueil":
            expect(page.locator(ACCUEIL)).to_be_visible()
            page.locator(LIEN_COURS).click()
        else:
            page.evaluate("() => { location.hash = '#/cours'; }")
        expect(page.locator(BIBLIOTHEQUE)).to_be_visible()

        for route in tenues:
            _repondre(route, fin)
        tenues.clear()
        _cours_intacts(page)
    finally:
        for route in tenues:
            _repondre(route, "reponse")
        contexte.close()


def test_t27_introduction_passee_puis_cours_avant_l_enregistrement(jeu, navigateur):
    """T27 (cause de l'instabilité de `test_rco22_bibliotheque…`) : le joueur clique « Passer l'introduction », puis
    « Cours » avant que l'enregistrement de la préférence ait répondu. La réponse tardive ne doit pas enchaîner sur
    l'accueil par-dessus les cours. La première lecture des préférences est rendue « introduction non vue » pour que
    l'introduction s'ouvre quel que soit l'ordre des tests."""
    from playwright.sync_api import expect

    contexte, page = _nouvelle_page(navigateur, 1280)
    tenues: list = []
    vus: set[str] = set()

    def preferences(route) -> None:
        methode = route.request.method
        if methode in vus:
            route.continue_()
            return
        vus.add(methode)
        if methode == "GET":
            reponse = route.fetch()
            route.fulfill(response=reponse, json={**reponse.json(), "introduction_vue": False})
        else:
            tenues.append(route)

    try:
        _introduction_vue(page, jeu)
        page.route(lambda url: urlsplit(url).path == "/api/preferences", preferences)
        page.reload()
        _bouton(page, "Passer l'introduction").first.click()
        _attendre(page, tenues, "l'enregistrement de la préférence")
        page.locator(LIEN_COURS).click()
        expect(page.locator(BIBLIOTHEQUE)).to_be_visible()

        for route in tenues:
            _repondre(route, "reponse")
        tenues.clear()
        _cours_intacts(page)
    finally:
        for route in tenues:
            _repondre(route, "reponse")
        contexte.close()
