"""Captures avant / après du correctif « boutons de cellule » (retour de Fef du 2026-12-22, commit 1377527).

Usage : python -X utf8 recette/scripts/captures_boutons_cellule.py <racine_de_la_copie> <dossier_captures> <version>
  racine_de_la_copie : copie du jeu à lancer (copie principale sur `dev` ou worktree) ; son `outils/captures.py`
                       lance le serveur depuis cette copie, sur des sauvegardes temporaires.
  version            : `avant` ou `apres`, repris dans le nom des captures.
Captures : `cellule-<cas>-<etat>-<version>-<largeur>x<hauteur>.png` (la cellule seule, marge de 16 px) et
`mission-<cas>-<etat>-<version>-<largeur>x<hauteur>.png` (la fenêtre entière), pour 1280 et 900 px de large.
À lancer par `node outils/lancer.mjs` (le serveur écrit ses sauvegardes dans le temporaire du système).
"""
from __future__ import annotations

import importlib.util
import os
import re
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

COPIE = Path(sys.argv[1]).resolve()
SORTIE = Path(sys.argv[2]).resolve()
VERSION = sys.argv[3]
HAUTEUR = 900
MISSION = "s1.charger"
DELAI = 15_000

_COLONNES = "'age', 'sexe', 'imc', 'enfants', 'fumeur', 'region', 'charges', "
LIGNE_LONGUE = "selection = df_brut[[" + _COLONNES * 3 + "'age']]"
CAS = [
    # (cas, code, état) ; état : active (souris ailleurs), survolee (autre cellule active), bulle (souris sur Exécuter)
    ("ligne1-longue", LIGNE_LONGUE + "\nprint(selection.shape)\nselection.head()", "active"),
    ("ligne2-longue", "import numpy as np\n" + LIGNE_LONGUE + "\nselection.head()", "survolee"),
    ("ligne-unique", LIGNE_LONGUE, "active"),
    ("ligne1-longue", LIGNE_LONGUE + "\nprint(selection.shape)\nselection.head()", "bulle"),
]


def _captures_de_la_copie():
    spec = importlib.util.spec_from_file_location("captures_de_la_copie", COPIE / "outils" / "captures.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _bouton(page, debut: str):
    return page.get_by_role("button", name=re.compile("^\\s*" + re.escape(debut)))


def _creer_partie(nav, adresse: str) -> str:
    """Partie sur le dossier d'exemple Mutuelle Horizon Santé (parcours de test_parcours_recit) : rend son id."""
    page = nav.new_page(viewport={"width": 1280, "height": HAUTEUR})
    page.goto(adresse)
    page.wait_for_load_state("networkidle")
    passer = _bouton(page, "Passer l'introduction")
    if passer.count() and passer.first.is_visible():
        passer.first.click()
    page.locator("[data-chemin]").filter(has_text="Mutuelle Horizon Santé").click()
    _bouton(page, "Passer au cadrage").first.click()
    page.locator("#lancer").click()
    commencer = _bouton(page, "Commencer la semaine 1")
    expect(commencer.first).to_be_visible(timeout=90_000)
    commencer.first.click()
    page.wait_for_url(re.compile(r"#/p/[^/]+$"))
    pid = re.search(r"#/p/([^/]+)$", page.url).group(1)
    page.close()
    return pid


def _capturer(nav, adresse: str, pid: str, largeur: int, cas: str, code: str, etat: str) -> None:
    page = nav.new_page(viewport={"width": largeur, "height": HAUTEUR})
    page.set_default_timeout(DELAI)
    page.goto(adresse)
    page.wait_for_load_state("networkidle")
    page.goto(page.url.split("#")[0] + f"#/p/{pid}/m/{MISSION}")
    page.wait_for_selector(".cellule .cm-editor")
    if page.locator(".cellule").count() < 2:
        page.locator(".cellule").first.locator(".cm-content").click()
        page.click("[data-a=plus]")
        expect(page.locator(".cellule")).to_have_count(2)
    cellule, autre = page.locator(".cellule").first, page.locator(".cellule").nth(1)
    cellule.locator(".cm-content").click()
    page.keyboard.press("Control+A")
    page.keyboard.insert_text(code)
    expect(cellule.locator(".cm-line")).to_have_count(code.count("\n") + 1)
    if etat == "survolee":
        autre.locator(".cm-content").click()
    cellule.scroll_into_view_if_needed()
    if etat == "active":
        page.mouse.move(2, 2)
    elif etat == "survolee":
        boite = cellule.locator(".cm-line").first.bounding_box()
        page.mouse.move(boite["x"] + boite["width"] / 2, boite["y"] + boite["height"] / 2)
    else:
        cellule.locator("[data-a=executer]").hover()
    page.wait_for_timeout(500)  # fin du fondu de la barre (0,1 s) et de la bulle
    taille = f"{VERSION}-{largeur}x{HAUTEUR}"
    boite = cellule.bounding_box()
    page.screenshot(path=str(SORTIE / f"cellule-{cas}-{etat}-{taille}.png"),
                    clip={"x": max(boite["x"] - 16, 0), "y": max(boite["y"] - 16, 0),
                          "width": min(boite["width"] + 32, largeur - max(boite["x"] - 16, 0)),
                          "height": boite["height"] + 32})
    page.screenshot(path=str(SORTIE / f"mission-{cas}-{etat}-{taille}.png"))
    print("capture", cas, etat, taille, flush=True)
    page.close()


def main() -> None:
    SORTIE.mkdir(parents=True, exist_ok=True)
    captures = _captures_de_la_copie()
    port = captures.port_libre()
    env = dict(os.environ, MISSION_DATA_SAUVEGARDES=tempfile.mkdtemp(prefix="md_boutons_"), PYTHONUTF8="1")
    serveur, adresse = captures.lancer_serveur(port, env)
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch(channel="msedge", headless=True)
            pid = _creer_partie(nav, adresse)
            for largeur in (1280, 900):
                for cas, code, etat in CAS:
                    _capturer(nav, adresse, pid, largeur, cas, code, etat)
            nav.close()
    finally:
        captures.signaler_erreurs_serveur(serveur)


if __name__ == "__main__":
    main()
