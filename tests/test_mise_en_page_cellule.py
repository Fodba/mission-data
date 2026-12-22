"""Mise en page des cellules de code dans le vrai navigateur : les boutons d'action ne cachent pas le code.

Retour de Fef (2026-12-22, 00:40) : « dans les cellules de code, les boutons d'actions cachent la fin de la
ligne et le code écrit n'est plus visible. » La barre `.outils-cellule` (exécuter, monter, descendre,
supprimer) flotte sur le haut de l'éditeur ; le retour à la ligne de l'éditeur mène le texte jusqu'au bord
droit de la cellule, donc sous la barre.

Contrat fixé par ces tests (sans préjuger de la correction) :
- quand la barre est visible (cellule active, survolée, ou les deux), aucun caractère du code de la cellule
  n'a son rectangle recoupé par celui de la barre ;
- la barre reste visible et entière dans la carte de la cellule quand la cellule est active ou survolée
  (les boutons restent accessibles à la souris).
Mesure : rectangle de chaque caractère non blanc des lignes `.cm-line` (Range.getClientRects) contre
`getBoundingClientRect` de la barre. Fenêtres de 1280 et 900 pixels de large ; une première ligne longue
(au-delà de la largeur de la cellule), une deuxième ligne longue après une première courte, et une cellule
d'une seule ligne longue.

Jeu lancé comme par `lancer.bat` (sous-processus, sauvegardes temporaires), Edge du système sans fenêtre,
même lancement que `tests/test_parcours_recit.py`.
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
MISSION = "s1.charger"
HAUTEUR = 900

_COLONNES = "'age', 'sexe', 'imc', 'enfants', 'fumeur', 'region', 'charges', "
LIGNE_LONGUE = "selection = df_brut[[" + _COLONNES * 3 + "'age']]"
"""Ligne de code réaliste plus large que la cellule, coupable à peu près tous les 10 caractères : le retour à
la ligne de l'éditeur mène chaque rangée jusqu'au bord droit de la cellule."""
CODES = {
    "ligne1_longue": LIGNE_LONGUE + "\nprint(selection.shape)\nselection.head()",
    "ligne2_longue": "import numpy as np\n" + LIGNE_LONGUE + "\nselection.head()",
    "ligne_unique_longue": LIGNE_LONGUE,
}
ETATS = ("active", "survolee", "active_et_survolee")
"""active : le joueur écrit (focus dans l'éditeur), la souris est ailleurs ; survolee : la souris est sur le
code, une autre cellule est active ; active_et_survolee : les deux."""

MESURE = """(cellule) => {
  const barre = cellule.querySelector('.outils-cellule');
  const carte = cellule.querySelector('.carte-cellule');
  const style = getComputedStyle(barre);
  const b = barre.getBoundingClientRect();
  const c = carte.getBoundingClientRect();
  const visible = style.display !== 'none' && style.visibility !== 'hidden' && parseFloat(style.opacity) > 0.05
    && b.width > 0 && b.height > 0;
  const recouverts = [];
  let total = 0;
  for (const ligne of cellule.querySelectorAll('.cm-line')) {
    const marche = document.createTreeWalker(ligne, NodeFilter.SHOW_TEXT);
    for (let n = marche.nextNode(); n; n = marche.nextNode()) {
      for (let i = 0; i < n.data.length; i++) {
        if (/\\s/.test(n.data[i])) continue;
        total++;
        const r = document.createRange();
        r.setStart(n, i);
        r.setEnd(n, i + 1);
        for (const x of r.getClientRects()) {
          const l = Math.min(x.right, b.right) - Math.max(x.left, b.left);
          const h = Math.min(x.bottom, b.bottom) - Math.max(x.top, b.top);
          if (l > 0.5 && h > 0.5) { recouverts.push(n.data[i]); break; }
        }
      }
    }
  }
  return {
    visible, total, recouverts: recouverts.join(''),
    dedans: b.left >= c.left - 0.5 && b.right <= c.right + 0.5 && b.top >= c.top - 0.5 && b.bottom <= c.bottom + 0.5,
    barre: [b.left, b.top, b.right, b.bottom].map(Math.round),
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
        page.goto(page.url + f"/m/{MISSION}")
        attendre_noyau_pret(page, pid)
        page.wait_for_selector(".cellule .cm-editor")
        return pid
    finally:
        contexte.close()


@pytest.mark.parametrize("largeur", (1280, 900))
@pytest.mark.parametrize("code", sorted(CODES))
@pytest.mark.parametrize("etat", ETATS)
def test_retour_fef_boutons_de_cellule_ne_cachent_aucun_caractere_du_code(jeu, navigateur, partie, largeur, code, etat):
    """Retour de Fef 2026-12-22 : aucun caractère du code n'est sous la barre de boutons quand elle est visible ;
    la barre reste visible et entière dans la carte quand la cellule est active ou survolée."""
    from playwright.sync_api import expect

    contexte, page = _nouvelle_page(navigateur, largeur)
    try:
        _ouvrir(page, jeu)
        page.goto(page.url.split("#")[0] + f"#/p/{partie}/m/{MISSION}")
        page.wait_for_selector(".cellule .cm-editor")
        if page.locator(".cellule").count() < 2:
            page.locator(".cellule").first.locator(".cm-content").click()
            page.click("[data-a=plus]")
            expect(page.locator(".cellule")).to_have_count(2)
        cellule = page.locator(".cellule").first
        autre = page.locator(".cellule").nth(1)

        cellule.locator(".cm-content").click()
        page.keyboard.press("Control+A")
        page.keyboard.insert_text(CODES[code])
        expect(cellule.locator(".cm-line")).to_have_count(CODES[code].count("\n") + 1)
        if etat == "survolee":
            autre.locator(".cm-content").click()
            expect(autre).to_have_class(re.compile(r"\bactive\b"))
        cellule.scroll_into_view_if_needed()
        if etat == "active":
            page.mouse.move(2, 2)
        else:
            boite = cellule.locator(".cm-line").first.bounding_box()
            page.mouse.move(boite["x"] + boite["width"] / 2, boite["y"] + boite["height"] / 2)
        page.wait_for_timeout(300)  # fin du fondu d'apparition de la barre (transition de 0,1 s)

        m = cellule.evaluate(MESURE)
        assert m["total"] > 150, f"mesure : {m['total']} caractères seulement relevés dans la cellule"
        assert m["visible"], f"{etat} : la barre de boutons de la cellule doit être visible"
        assert m["dedans"], f"{etat} : la barre de boutons dépasse de la carte de la cellule ({m['barre']})"
        assert not m["recouverts"], (
            f"Retour de Fef ({code}, {etat}, {largeur} px) : {len(m['recouverts'])} caractères du code sous la barre "
            f"de boutons {m['barre']} : « {m['recouverts']} »")
    finally:
        contexte.close()
