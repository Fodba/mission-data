"""Captures de T09 « les cours du jeu » (docs/specs/cours.md A-CO-05, A-CO-07 ; critère C-10) : bibliothèque,
recherche, lecture pleine page (texte, cellule et sa sortie, figure, schéma, infobulle), lexique, panneau latéral
depuis une mission, « Copier dans mon carnet ».

Usage : python -X utf8 recette/scripts/captures_cours.py <racine_de_la_copie> <dossier_captures>
  racine_de_la_copie : copie du jeu à lancer (copie principale sur `dev`, T09 mergé). Le noyau confiné ne démarre
                       que sur des sauvegardes rangées sous cette copie (R-NO-02) : elles vont dans
                       `<copie>/.tmp/executo/captures-cours-<horodatage>/`.
Pour chaque largeur (1280 et 900 px, 900 px de haut, thème clair, le jeu n'en a pas d'autre), `<nom>-<l>x900.png` :
  sans partie
    cours-bibliotheque        `#/cours` : les 6 étapes et leurs thèmes ;
    cours-recherche           recherche « fuite » : sections et termes du lexique trouvés ;
    cours-lecture             `#/cours/nettoyer/pd.manquants` : sommaire, section courante, « L'essentiel » ;
    cours-cellule             même section, première cellule et sa sortie amenées à l'écran ;
    cours-infobulle           même section, premier terme souligné survolé : définition en infobulle ;
    cours-figure              `#/cours/decrire/eda.graph_univarie` : figure pré-calculée à l'écran ;
    cours-schema              `#/cours/evaluer` : premier schéma dessiné (`figures/`) à l'écran ;
    cours-fin-section         `#/cours/nettoyer/pd.manquants` : « Le piège », « À retenir », « Dans le jeu » ;
    cours-lexique             `#/cours/lexique` ;
  dans une partie (Mutuelle Horizon Santé, créée une fois)
    cours-bibliotheque-partie `#/p/<pid>/cours` : jauges de maîtrise ;
    cours-panneau             mission `s1.charger`, « Cours » de `pd.lecture` : panneau latéral à la section ;
    cours-panneau-infobulle   premier terme du panneau survolé ;
    cours-carnet-copie        « Copier dans mon carnet », puis `Échap` : carnet avec la cellule ajoutée, non exécutée.
Aucune cellule n'est exécutée. À lancer par `node outils/lancer.mjs` (le navigateur écrit dans le temporaire du
système).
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


def _captures_de_la_copie():
    spec = importlib.util.spec_from_file_location("captures_de_la_copie", COPIE / "outils" / "captures.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _bouton(page, debut: str):
    return page.get_by_role("button", name=re.compile("^\\s*" + re.escape(debut)))


def _aller(page, adresse: str, route: str) -> None:
    """Ouvre `route` dans le jeu. L'adresse de lancement (`/?jeton=…`) redirige vers `/#session=…` et perd tout
    fragment ajouté (serveur.py, échange du secret) : la page qui n'est pas encore sur le jeu l'ouvre d'abord seule,
    puis la route s'ouvre sur l'adresse sans secret. Cause de l'échec du 2026-12-23 12:12 (`.carte-cours` introuvable :
    la page était restée sur l'introduction de l'accueil)."""
    if not page.url.startswith(adresse.split("?")[0]):
        page.goto(adresse)
        page.wait_for_load_state("networkidle")
    page.goto(page.url.split("#")[0] + route)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(400)


def _capture(page, nom: str, largeur: int, souris: bool = True) -> None:
    if souris:
        page.mouse.move(2, 2)
    fichier = SORTIE / f"{nom}-{largeur}x{HAUTEUR}.png"
    page.screenshot(path=str(fichier))
    print("capture", fichier.name, flush=True)


def _section(page, ancre: str):
    return page.locator(f'[id="section-{ancre}"]')


def _creer_partie(page, adresse: str) -> str:
    """Partie neuve sur le dossier Mutuelle Horizon Santé (parcours de test_cours_page) : rend son id."""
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


def _sans_partie(page, adresse: str, largeur: int) -> None:
    _aller(page, adresse, "#/cours")
    expect(page.locator(".carte-cours").first).to_be_visible()
    _capture(page, "cours-bibliotheque", largeur)

    page.locator("input[type=search]").fill("fuite")
    expect(page.locator(".resultats-cours a").first).to_be_visible()
    page.wait_for_timeout(300)
    _capture(page, "cours-recherche", largeur)

    _aller(page, adresse, "#/cours/nettoyer/pd.manquants")
    section = _section(page, "pd.manquants")
    expect(section).to_be_visible()
    _capture(page, "cours-lecture", largeur)
    section.locator(".cellule-cours").first.scroll_into_view_if_needed()
    page.wait_for_timeout(300)
    _capture(page, "cours-cellule", largeur)
    terme = section.locator(".terme").first
    terme.scroll_into_view_if_needed()
    terme.hover()
    expect(page.locator(".info-terme")).to_be_visible()
    page.wait_for_timeout(200)
    _capture(page, "cours-infobulle", largeur, souris=False)
    section.locator(".dans-le-jeu").scroll_into_view_if_needed()
    page.wait_for_timeout(300)
    _capture(page, "cours-fin-section", largeur)

    _aller(page, adresse, "#/cours/decrire/eda.graph_univarie")
    figure = _section(page, "eda.graph_univarie").locator(".so-figure img").first
    expect(figure).to_be_visible()
    figure.scroll_into_view_if_needed()
    page.wait_for_timeout(400)
    _capture(page, "cours-figure", largeur)

    _aller(page, adresse, "#/cours/evaluer")
    schema = page.locator("img.schema").first
    schema.scroll_into_view_if_needed()
    expect(schema).to_be_visible()
    page.wait_for_timeout(400)
    _capture(page, "cours-schema", largeur)

    _aller(page, adresse, "#/cours/lexique")
    expect(page.locator(".terme-entree").first).to_be_visible()
    _capture(page, "cours-lexique", largeur)


def _dans_la_partie(page, adresse: str, pid: str, largeur: int) -> None:
    _aller(page, adresse, f"#/p/{pid}/cours")
    expect(page.locator(".carte-cours .jauge").first).to_be_attached()
    _capture(page, "cours-bibliotheque-partie", largeur)

    _aller(page, adresse, f"#/p/{pid}/m/{MISSION}")
    expect(page.locator(".brief h1")).to_be_visible(timeout=DELAI_NOYAU)
    page.wait_for_load_state("networkidle")
    cellules = page.locator(".travail .liste-cellules").first.locator(".cellule")
    n_avant = cellules.count()
    page.locator('.brief [data-cours="pd.lecture"]').first.click()
    panneau = page.locator("aside.panneau-cours")
    titre = panneau.locator('[id="section-pd.lecture"] h2')
    expect(titre).to_be_in_viewport()
    page.wait_for_timeout(400)
    _capture(page, "cours-panneau", largeur)

    terme = panneau.locator('[id="section-pd.lecture"] .terme').first
    terme.hover()
    expect(page.locator(".info-terme")).to_be_visible()
    page.wait_for_timeout(200)
    _capture(page, "cours-panneau-infobulle", largeur, souris=False)

    panneau.get_by_role("button", name=re.compile("Copier dans mon carnet")).first.click()
    expect(cellules).to_have_count(n_avant + 1)
    page.keyboard.press("Escape")
    expect(panneau).to_have_count(0)
    cellules.last.scroll_into_view_if_needed()
    page.wait_for_timeout(400)
    _capture(page, "cours-carnet-copie", largeur)


def main() -> None:
    SORTIE.mkdir(parents=True, exist_ok=True)
    sauvegardes = COPIE / ".tmp" / "executo" / f"captures-cours-{time.strftime('%Y%m%d-%H%M%S')}"
    sauvegardes.mkdir(parents=True)
    captures = _captures_de_la_copie()
    env = dict(os.environ, MISSION_DATA_SAUVEGARDES=str(sauvegardes), PYTHONUTF8="1")
    serveur, adresse = captures.lancer_serveur(captures.port_libre(), env)
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch(channel="msedge", headless=True)
            pid = None
            for largeur in (1280, 900):
                page = nav.new_page(viewport={"width": largeur, "height": HAUTEUR})
                page.set_default_timeout(DELAI)
                _sans_partie(page, adresse, largeur)
                pid = pid or _creer_partie(page, adresse)
                _dans_la_partie(page, adresse, pid, largeur)
                page.close()
            nav.close()
    finally:
        captures.signaler_erreurs_serveur(serveur)


if __name__ == "__main__":
    main()
