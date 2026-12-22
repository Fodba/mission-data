"""T03 : une mission indisponible n'affiche jamais une zone de travail vide.

Défaut connu (`JOURNAL.md`, `docs/adoption.md` point 2, `docs/cdc.md` EF-05) : la page d'une mission injouable
sur ce fichier montre sa raison dans le brief, mais aussi, à droite, la barre du carnet et une cellule de code
vide (mission de code) ou le formulaire de réponse et le brouillon (mission de décision).
Règles : `docs/criteres-comprehension.md` C-03 (« pourquoi une mission est grisée : raison en clair, jamais une
mission vide ») ; `docs/GLOSSAIRE.md` « Mission indisponible : mission injouable sur ce fichier, affichée avec sa
raison ».

Contrat fixé par ces tests (la forme de la page reste au choix de Codo, jugée ensuite sur captures) :
- navigateur : sur la page d'une mission indisponible (adresse directe `#/p/<id>/m/<mission>`, seule voie d'accès :
  la tuile de la carte n'est pas cliquable), la raison est visible, et aucun élément de travail n'est visible :
  ni cellule ni éditeur de code, ni barre du carnet (« Tout exécuter », « + Cellule », « Redémarrer »), ni bouton
  d'ajout de cellule, ni formulaire de réponse, ni brouillon, ni bouton « Soumettre » ;
- API : ouvrir une mission indisponible ne la met pas « en cours » et n'en fait pas la dernière mission de la
  partie (une mission injouable ne se joue pas ; `recit.js` lit `derniere_mission` pour savoir si le joueur a
  commencé).

Fichier : l'exemple de la Mutuelle Horizon Santé (`exemples/assurance.csv`, cible `charges`), sans colonne de
dates : les missions de séries temporelles y sont indisponibles, `ts.serie` (code) et `ts.choix` (décision).
Jeu lancé comme par `lancer.bat` (sous-processus, sauvegardes temporaires), Edge du système sans fenêtre, même
lancement que `tests/test_mise_en_page_cellule.py`.
"""
from __future__ import annotations

import importlib.util
import os
import re
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
EXEMPLE = RACINE / "exemples" / "assurance.csv"
CIBLE = "charges"
DELAI = 15_000
"""Millisecondes laissées à un écran pour apparaître."""
DELAI_PARTIE = 90_000
"""Création d'une partie : contexte et export abîmé construits par le serveur."""
INDISPONIBLES = ("ts.serie", "ts.choix")
"""Une mission de code et une mission de décision, injouables sans colonne de dates."""
RAISON = "pas de colonne de dates"
"""Extrait de la raison donnée par `missions/temps.py` (`disponible_temps`)."""
TRAVAIL = {
    "cellule de code": ".cellule",
    "éditeur de code": ".cm-editor",
    "bouton « Tout exécuter »": "[data-a=tout]",
    "bouton « + Cellule »": "[data-a=plus]",
    "bouton « Redémarrer »": "[data-a=redemarrer]",
    "bouton « + Cellule de code »": "[data-a=ajout]",
    "formulaire de réponse": ".formulaire",
    "brouillon de calcul": ".brouillon",
    "bouton « Soumettre »": "[data-a=soumettre]",
}
"""Éléments de travail qui ne doivent pas être visibles sur la page d'une mission indisponible."""

VISIBLES = """(selecteur) => [...document.querySelectorAll(selecteur)].filter((e) => {
  const s = getComputedStyle(e);
  return s.display !== 'none' && s.visibility !== 'hidden' && e.getClientRects().length > 0
    && !e.closest('[hidden]');
}).length"""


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


def _nouvelle_page(navigateur, largeur: int = 1280):
    from playwright.sync_api import expect

    expect.set_options(timeout=DELAI)
    contexte = navigateur.new_context(viewport={"width": largeur, "height": 900})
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
    """Partie créée une fois sur le dossier de la Mutuelle Horizon Santé (parcours A-SC-02) : rend son id."""
    from playwright.sync_api import expect

    contexte, page = _nouvelle_page(navigateur)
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
        return re.search(r"#/p/([^/]+)$", page.url).group(1)
    finally:
        contexte.close()


@pytest.mark.parametrize("mission", INDISPONIBLES)
def test_t03_c03_mission_indisponible_raison_visible_sans_zone_de_travail(jeu, navigateur, partie, mission):
    """T03, C-03 : la raison est visible et aucun élément de travail (cellule, carnet, formulaire) n'est visible."""
    from playwright.sync_api import expect

    contexte, page = _nouvelle_page(navigateur)
    try:
        _ouvrir(page, jeu)
        page.goto(page.url.split("#")[0] + f"#/p/{partie}/m/{mission}")
        expect(page.locator(".brief h1")).to_be_visible()
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(300)  # le carnet se construit après l'arrivée des données
        expect(page.get_by_text(RAISON).first).to_be_visible()
        visibles = {nom: page.evaluate(VISIBLES, sel) for nom, sel in TRAVAIL.items()}
        presents = {nom: n for nom, n in visibles.items() if n}
        assert not presents, (
            f"T03, C-03 : mission indisponible {mission}, éléments de travail visibles (jamais une mission vide) : "
            f"{presents}")
    finally:
        contexte.close()


def test_t03_c03_raison_ecrite_comme_une_phrase(jeu, navigateur, partie):
    """T03, C-03 (raison en clair, revue Testo) : la raison est une phrase (majuscule initiale, point final unique).

    Les raisons des missions (`disponible`) sont écrites en minuscule, sans point, pour être insérées après « : » ;
    la page de la mission indisponible les montre seules dans un paragraphe.
    """
    from playwright.sync_api import expect

    contexte, page = _nouvelle_page(navigateur)
    try:
        _ouvrir(page, jeu)
        page.goto(page.url.split("#")[0] + f"#/p/{partie}/m/{INDISPONIBLES[0]}")
        expect(page.get_by_text(RAISON).first).to_be_visible()
        texte = page.get_by_text(RAISON).first.inner_text().strip()
        assert texte[:1].isupper(), f"T03 : la raison commence par une minuscule : « {texte} »"
        assert texte.endswith(".") and not texte.endswith(".."), f"T03 : la raison n'a pas un point final : « {texte} »"
    finally:
        contexte.close()


def test_t03_ouvrir_mission_indisponible_ne_la_met_pas_en_cours(client, serveur):
    """T03 : ouvrir une mission injouable ne change ni son statut (`a_faire`) ni la dernière mission de la partie."""
    p = serveur.Partie.creer(EXEMPLE, CIBLE)
    serveur.registre.ajouter(p)
    base = f"/api/parties/{p.id}"
    for mission in INDISPONIBLES:
        r = client.get(f"{base}/missions/{mission}")
        assert r.status_code == 200, r.text[:300]
        d = r.json()
        assert d["disponible"] is False and RAISON in d["raison"], f"{mission} devrait être indisponible : {d}"
        assert d["suivi"]["statut"] == "a_faire", f"T03 : {mission} indisponible passée « {d['suivi']['statut']} »"
    carte = client.get(base).json()
    statuts = {m["id"]: m["statut"] for ch in carte["chapitres"] for m in ch["missions"] if m["id"] in INDISPONIBLES}
    assert statuts == {m: "a_faire" for m in INDISPONIBLES}, f"T03 : statuts sur la carte : {statuts}"
    assert carte["partie"]["derniere_mission"] is None, (
        f"T03 : une mission indisponible devient la dernière mission : {carte['partie']['derniere_mission']}")
