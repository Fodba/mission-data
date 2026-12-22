"""Captures avant / après de T03 « mission indisponible » (feature/mission-indisponible, commit 876dd3d).

Usage : python -X utf8 recette/scripts/captures_mission_indisponible.py <racine_de_la_copie> <dossier_captures> <version>
  racine_de_la_copie : copie du jeu à lancer (copie principale sur `dev` ou worktree) ; son `outils/captures.py`
                       lance le serveur depuis cette copie, sur des sauvegardes temporaires.
  version            : `avant` ou `apres`, repris dans le nom des captures.
Partie sur le dossier d'exemple Mutuelle Horizon Santé (`assurance.csv`, sans colonne de dates) : les missions de
séries temporelles y sont indisponibles, `ts.serie` (code) et `ts.choix` (décision).
Captures : `indispo-<mission>-<version>-<largeur>x<hauteur>.png` (fenêtre entière, mission ouverte par son adresse),
puis `indispo-carte-<version>-<largeur>x<hauteur>.png` (carte des missions, chapitre des séries temporelles visible),
pour 1280 et 900 px de large, 900 px de haut, thème clair (le jeu n'en a pas d'autre).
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
MISSIONS = ("ts.serie", "ts.choix")
DELAI = 15_000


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


def _page(nav, adresse: str, largeur: int, fragment: str):
    page = nav.new_page(viewport={"width": largeur, "height": HAUTEUR})
    page.set_default_timeout(DELAI)
    page.goto(adresse)
    page.wait_for_load_state("networkidle")
    page.goto(page.url.split("#")[0] + fragment)
    page.wait_for_load_state("networkidle")
    return page


def _capturer_mission(nav, adresse: str, pid: str, largeur: int, mission: str) -> None:
    page = _page(nav, adresse, largeur, f"#/p/{pid}/m/{mission}")
    expect(page.locator(".brief h1")).to_be_visible()
    page.mouse.move(2, 2)
    page.wait_for_timeout(500)  # le carnet (version « avant ») se construit après l'arrivée des données
    taille = f"{VERSION}-{largeur}x{HAUTEUR}"
    page.screenshot(path=str(SORTIE / f"indispo-{mission}-{taille}.png"))
    print("capture", mission, taille, flush=True)
    page.close()


def _capturer_carte(nav, adresse: str, pid: str, largeur: int) -> None:
    page = _page(nav, adresse, largeur, f"#/p/{pid}")
    tuile = page.locator(f".tuile[data-id='{MISSIONS[0]}']")
    tuile.scroll_into_view_if_needed()
    page.mouse.move(2, 2)
    page.wait_for_timeout(500)
    taille = f"{VERSION}-{largeur}x{HAUTEUR}"
    page.screenshot(path=str(SORTIE / f"indispo-carte-{taille}.png"))
    print("capture carte", taille, flush=True)
    page.close()


def main() -> None:
    SORTIE.mkdir(parents=True, exist_ok=True)
    captures = _captures_de_la_copie()
    port = captures.port_libre()
    env = dict(os.environ, MISSION_DATA_SAUVEGARDES=tempfile.mkdtemp(prefix="md_indispo_"), PYTHONUTF8="1")
    serveur, adresse = captures.lancer_serveur(port, env)
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch(channel="msedge", headless=True)
            pid = _creer_partie(nav, adresse)
            for largeur in (1280, 900):
                for mission in MISSIONS:
                    _capturer_mission(nav, adresse, pid, largeur, mission)
                _capturer_carte(nav, adresse, pid, largeur)
            nav.close()
    finally:
        captures.signaler_erreurs_serveur(serveur)


if __name__ == "__main__":
    main()
