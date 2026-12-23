"""T16 : le client web traduit chaque échec d'appel (spec `docs/specs/erreurs-expliquees.md` R-ER-22, R-ER-23,
A-ER-06).

Parcours dans le jeu réel (sous-processus lancé comme par `lancer.bat`, sauvegardes temporaires), Edge du système
sans fenêtre, même lancement que `tests/test_mission_indisponible.py`. Chaque message est cherché par sa première
phrase (texte de la spec), puis ses deux autres phrases dans le même bloc.
"""
from __future__ import annotations

import importlib.util
import os
import re
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
DELAI = 15_000
CLE_JETON = "mission_data_jeton"
"""Clé du jeton de page dans `localStorage` (`web/js/outils.js`)."""

M_ER_03 = ("Le jeu ne répond plus.",
           "La fenêtre de lancement (console noire) a sans doute été fermée, ou l'ordinateur s'est mis en veille.",
           "Relancez lancer.bat ; votre partie est sauvegardée.")
M_ER_04 = ("Cet onglet n'a pas la clé d'accès du lancement en cours (il vient d'un lancement précédent, ou il a été "
           "ouvert sans passer par lancer.bat).",
           "Chaque lancement crée une nouvelle clé d'accès, pour qu'aucun autre site ne puisse piloter le jeu.",
           "Fermez cet onglet et utilisez celui que lancer.bat vient d'ouvrir (ou relancez lancer.bat).")
M_ER_05 = ("Cette partie n'existe plus.", "Elle a été supprimée, ou son dossier a été déplacé.",
           "Revenez à l'accueil pour choisir une autre partie.")


def _captures():
    spec = importlib.util.spec_from_file_location("captures_du_projet", RACINE / "outils" / "captures.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _lancer(tmp_path_factory):
    captures = _captures()
    env = dict(os.environ, MISSION_DATA_SAUVEGARDES=str(tmp_path_factory.mktemp("sauvegardes")), PYTHONUTF8="1")
    return captures.lancer_serveur(captures.port_libre(), env)


@pytest.fixture(scope="module")
def jeu(tmp_path_factory):
    """Jeu lancé pour le module : rend l'adresse à secret affichée au lancement."""
    serveur, adresse = _lancer(tmp_path_factory)
    yield adresse
    serveur.arreter()


@pytest.fixture(scope="module")
def navigateur():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        nav = p.chromium.launch(channel="msedge", headless=True)
        yield nav
        nav.close()


def _norme(texte: str) -> str:
    return re.sub(r"\s+", " ", texte.replace("`", "").replace("’", "'").replace("\u202f", " ")).strip()


def _ouvrir(navigateur, adresse: str):
    """Onglet ouvert par l'adresse de lancement (session ouverte), accueil affiché."""
    from playwright.sync_api import expect

    expect.set_options(timeout=DELAI)
    contexte = navigateur.new_context(viewport={"width": 1280, "height": 900})
    page = contexte.new_page()
    page.set_default_timeout(DELAI)
    page.goto(adresse)
    page.wait_for_load_state("networkidle")
    return contexte, page


def _aller(page, route: str) -> None:
    """Change de page dans l'application (changement du fragment : pas de rechargement)."""
    page.evaluate("(r) => { location.hash = r; }", route)


def _assert_message(page, message: tuple[str, ...], ident: str) -> None:
    from playwright.sync_api import expect

    premiere = page.get_by_text(re.compile(re.escape(message[0][:40])))
    expect(premiere.first, f"{ident} : première phrase absente").to_be_visible()
    texte = _norme(page.locator("body").inner_text())
    manquantes = [p for p in message if _norme(p) not in texte]
    assert not manquantes, f"{ident} : phrases absentes : {manquantes}"


def test_a_er_06_serveur_arrete_bandeau_m_er_03(navigateur, tmp_path_factory):
    """A-ER-06, R-ER-22 : serveur arrêté pendant un parcours : bandeau M-ER-03 (pas de page d'erreur brute)."""
    serveur, adresse = _lancer(tmp_path_factory)
    contexte, page = _ouvrir(navigateur, adresse)
    try:
        serveur.arreter()
        _aller(page, "#/introduction")
        _assert_message(page, M_ER_03, "M-ER-03")
        assert "Failed to fetch" not in page.locator("body").inner_text(), "R-ER-23 : message du navigateur affiché"
    finally:
        contexte.close()


def test_a_er_06_cookie_retire_page_m_er_04(jeu, navigateur):
    """A-ER-06, R-ER-23 : cookie de session retiré : page M-ER-04."""
    contexte, page = _ouvrir(navigateur, jeu)
    try:
        contexte.clear_cookies()
        _aller(page, "#/introduction")
        _assert_message(page, M_ER_04, "M-ER-04")
    finally:
        contexte.close()


def test_a_er_06_jeton_de_page_retire_page_m_er_04(jeu, navigateur):
    """A-ER-06, R-ER-23 : jeton de page retiré du `localStorage` (cookie gardé) : page M-ER-04."""
    contexte, page = _ouvrir(navigateur, jeu)
    try:
        assert page.evaluate("(k) => localStorage.getItem(k)", CLE_JETON), "témoin : jeton de page absent"
        page.evaluate("(k) => localStorage.removeItem(k)", CLE_JETON)
        _aller(page, "#/introduction")
        _assert_message(page, M_ER_04, "M-ER-04")
    finally:
        contexte.close()


def test_a_er_06_second_onglet_sur_la_racine_fonctionne(jeu, navigateur):
    """A-ER-06 (témoin) : un second onglet ouvert sur `/` du même navigateur fonctionne (accueil, pas de M-ER-04)."""
    from playwright.sync_api import expect

    contexte, page = _ouvrir(navigateur, jeu)
    try:
        second = contexte.new_page()
        second.goto(page.url.split("#")[0])
        second.wait_for_load_state("networkidle")
        # accueil, ou introduction au premier lancement : une page du jeu chargée par l'API
        expect(second.locator("[data-chemin], button:has-text(\"Passer l'introduction\")").first).to_be_visible()
        assert not second.locator(".session-expiree").count(), "A-ER-06 : le second onglet est refusé"
    finally:
        contexte.close()


def test_r_er_23_partie_introuvable_m_er_05(jeu, navigateur):
    """R-ER-23 : adresse d'une partie qui n'existe plus : M-ER-05, avec le chemin de retour à l'accueil."""
    contexte, page = _ouvrir(navigateur, jeu)
    try:
        _aller(page, "#/p/partie-supprimee")
        _assert_message(page, M_ER_05, "M-ER-05")
        assert "partie introuvable" not in page.locator("body").inner_text(), "R-ER-23 : texte brut du serveur"
    finally:
        contexte.close()
