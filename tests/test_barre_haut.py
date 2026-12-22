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
"""
from __future__ import annotations

import importlib.util
import os
import re
from pathlib import Path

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
