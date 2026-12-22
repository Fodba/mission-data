"""Captures de T12 « noyau confiné » : écran « Préparation du bac à sable… » (R-NO-14, C-14) et aides du bac à sable
sous une erreur de cellule (M-NO-05, M-NO-07, M-NO-10).

Usage : python -X utf8 recette/scripts/captures_preparation_noyau.py <racine_de_la_copie> <dossier_captures>
  racine_de_la_copie : copie du jeu à lancer (copie principale sur `dev`, T12 mergé). Le noyau confiné ne démarre
                       que sur des sauvegardes rangées sous cette copie (R-NO-02) : elles vont dans
                       `<copie>/.tmp/executo/captures-preparation-<horodatage>/`.
Pour chaque largeur (1280 et 900 px, 900 px de haut, thème clair, le jeu n'en a pas d'autre) : une partie neuve sur
le dossier d'exemple Mutuelle Horizon Santé (son noyau n'a jamais démarré), première mission `s1.charger` ouverte :
  `preparation-<l>x900.png`     écran de préparation, pris dès son apparition (le démarrage dure quelques secondes) ;
  `mission-prete-<l>x900.png`   la mission une fois le noyau prêt ;
  `refus-ecriture-<l>x900.png`  cellule qui écrit hors de `travail/` : erreur Python, explication, M-NO-07 ;
  `refus-lecture-<l>x900.png`   cellule qui lit `source.csv` de la partie : erreur, M-NO-10 ;
  `refus-processus-<l>x900.png` cellule qui lance `subprocess` : erreur, M-NO-05.
Les cellules n'écrivent et ne lisent que dans le dossier de la partie temporaire ; aucune ne touche l'écran ni le
presse-papiers. À lancer par `node outils/lancer.mjs` (le navigateur écrit dans le temporaire du système).
"""
from __future__ import annotations

import importlib.util
import os
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

COPIE = Path(sys.argv[1]).resolve()
SORTIE = Path(sys.argv[2]).resolve()
HAUTEUR = 900
MISSION = "s1.charger"
DELAI = 15_000
DELAI_PARTIE = 90_000
DELAI_NOYAU = 120_000
REFUS = (
    ("ecriture", "open('../essai_hors_travail.txt', 'w').write('x')", "dossier de travail de la partie"),
    ("lecture", "open('../source.csv').read()", "ne lit que les fichiers de la partie"),
    ("processus", "import subprocess\nsubprocess.run(['cmd', '/c', 'echo', 'x'])", "lancer d'autres programmes"),
)
"""Nom de la capture, code de la cellule, extrait attendu de l'aide du bac à sable (M-NO-07, M-NO-10, M-NO-05)."""


def _captures_de_la_copie():
    spec = importlib.util.spec_from_file_location("captures_de_la_copie", COPIE / "outils" / "captures.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _bouton(page, debut: str):
    return page.get_by_role("button", name=re.compile("^\\s*" + re.escape(debut)))


def _creer_partie(page, adresse: str) -> str:
    """Partie neuve sur le dossier Mutuelle Horizon Santé (parcours de test_parcours_recit) : rend son id."""
    page.goto(adresse)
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
    return re.search(r"#/p/([^/]+)$", page.url).group(1)


def _capture(page, nom: str, largeur: int) -> None:
    page.mouse.move(2, 2)
    fichier = SORTIE / f"{nom}-{largeur}x{HAUTEUR}.png"
    page.screenshot(path=str(fichier))
    print("capture", fichier.name, flush=True)


def _refus(page, largeur: int) -> None:
    """Chaque cellule de refus, exécutée dans la première cellule, capturée avec son erreur et l'aide du bac."""
    cellule = page.locator(".cellule").first
    for nom, code, extrait in REFUS:
        cellule.locator(".cm-content").click()
        page.keyboard.press("Control+A")
        page.keyboard.insert_text(code)
        page.keyboard.press("Shift+Enter")
        aide = cellule.locator(".so-bac").filter(has_text=extrait)
        expect(aide).to_be_visible(timeout=DELAI_NOYAU)
        cellule.locator(".sortie").scroll_into_view_if_needed()
        page.wait_for_timeout(300)
        _capture(page, f"refus-{nom}", largeur)


def _largeur(nav, adresse: str, largeur: int) -> None:
    page = nav.new_page(viewport={"width": largeur, "height": HAUTEUR})
    page.set_default_timeout(DELAI)
    pid = _creer_partie(page, adresse)
    debut = time.monotonic()
    page.goto(page.url.split("#")[0] + f"#/p/{pid}/m/{MISSION}")
    expect(page.locator(".chargement.preparation")).to_be_visible(timeout=DELAI_NOYAU)
    _capture(page, "preparation", largeur)
    expect(page.locator(".brief h1")).to_be_visible(timeout=DELAI_NOYAU)
    print(f"préparation vue, mission ouverte en {time.monotonic() - debut:.1f} s", flush=True)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(500)
    _capture(page, "mission-prete", largeur)
    _refus(page, largeur)
    page.close()


def main() -> None:
    SORTIE.mkdir(parents=True, exist_ok=True)
    sauvegardes = COPIE / ".tmp" / "executo" / f"captures-preparation-{time.strftime('%Y%m%d-%H%M%S')}"
    sauvegardes.mkdir(parents=True)
    captures = _captures_de_la_copie()
    env = dict(os.environ, MISSION_DATA_SAUVEGARDES=str(sauvegardes), PYTHONUTF8="1")
    serveur, adresse = captures.lancer_serveur(captures.port_libre(), env)
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch(channel="msedge", headless=True)
            for largeur in (1280, 900):
                _largeur(nav, adresse, largeur)
            nav.close()
    finally:
        captures.signaler_erreurs_serveur(serveur)


if __name__ == "__main__":
    main()
