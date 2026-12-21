"""Jeton de session côté page : revue Securo de T15, point mineur (a) (R-SEC-02, ticket T11).

Contrat fixé par ces tests pour le code :
- La page ne range le jeton du fragment `#session=<jeton>` (clé `CLE_JETON` d'`outils.js`) qu'après un appel de
  contrôle à l'API **réussi avec ce jeton** (en-tête `X-Mission-Jeton`). Un jeton refusé n'est pas rangé et ne
  remplace pas un jeton déjà rangé : une adresse forgée `http://127.0.0.1:<port>/#session=<n'importe quoi>` ne
  coupe pas le joueur de sa partie.
- Dans tous les cas, `session=` disparaît de la barre d'adresse.
- Secret faux à l'adresse de lancement : redirection vers `/#/`, écran « relancer le jeu » (C-13).

Vrai navigateur (Edge du système sans fenêtre, piloté par Playwright) sur le jeu lancé comme par `lancer.bat`, sauvegardes dans un
dossier temporaire ; même lancement que `outils/captures.py`.
"""
from __future__ import annotations

import importlib.util
import os
import re
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
CLE_JETON = re.search(r'export const CLE_JETON = "([^"]+)"',
                      (RACINE / "mission_data" / "web" / "js" / "outils.js").read_text(encoding="utf-8")).group(1)
FAUX = "jeton-forge-par-une-autre-page-0123456789"


def _captures():
    spec = importlib.util.spec_from_file_location("captures_du_projet", RACINE / "outils" / "captures.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def jeu(tmp_path_factory):
    """Jeu lancé (sous-processus) : rend l'origine et l'adresse à secret affichée au lancement."""
    captures = _captures()
    port = captures.port_libre()
    env = dict(os.environ, MISSION_DATA_SAUVEGARDES=str(tmp_path_factory.mktemp("sauvegardes")), PYTHONUTF8="1")
    serveur, adresse = captures.lancer_serveur(port, env)
    yield f"http://127.0.0.1:{port}", adresse
    serveur.arreter()


@pytest.fixture(scope="module")
def navigateur():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        nav = p.chromium.launch(channel="msedge", headless=True)  # Edge du système, comme outils/captures.py
        yield nav
        nav.close()


def jeton_range(page):
    return page.evaluate(f"localStorage.getItem({CLE_JETON!r})")


def ouvrir(page, url: str) -> None:
    """Chargement complet (pas un simple changement de fragment), puis attente de la fin des appels à l'API."""
    page.goto("about:blank")
    page.goto(url)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)


def session_expiree(page) -> bool:
    return page.locator(".session-expiree").count() > 0


def test_rsec02_bon_jeton_range_apres_controle_et_retire_de_l_adresse(jeu, navigateur):
    origine, adresse = jeu
    contexte = navigateur.new_context()
    page = contexte.new_page()
    try:
        reponse = page.goto(adresse)
        echange = reponse.request.redirected_from
        assert echange is not None, "pas de redirection après l'adresse de lancement"
        jeton = re.search(r"#session=([^&]+)", echange.response().headers["location"]).group(1)
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(300)
        assert jeton_range(page) == jeton
        assert "session=" not in page.url, page.url
        assert not session_expiree(page)
    finally:
        contexte.close()


def test_rsec02_jeton_forge_dans_le_fragment_ne_remplace_pas_le_bon(jeu, navigateur):
    """Un lien forgé `/#session=<faux>` (autre page, autre programme local) : le bon jeton reste, le jeu marche."""
    origine, adresse = jeu
    contexte = navigateur.new_context()
    page = contexte.new_page()
    try:
        ouvrir(page, adresse)
        bon = jeton_range(page)
        assert bon, "témoin : le bon jeton est rangé"
        ouvrir(page, f"{origine}/#session={FAUX}")
        assert jeton_range(page) == bon, "le jeton forgé a remplacé celui du lancement"
        assert not session_expiree(page), "le lien forgé a coupé la page du jeu"
        assert "session=" not in page.url, page.url
    finally:
        contexte.close()


def test_rsec02_jeton_forge_sans_jeton_range_n_est_pas_range(jeu, navigateur):
    origine, _ = jeu
    contexte = navigateur.new_context()
    page = contexte.new_page()
    try:
        ouvrir(page, f"{origine}/#session={FAUX}")
        assert jeton_range(page) is None, "jeton rangé sans contrôle"
        assert session_expiree(page), "C-13 : la page doit expliquer qu'il faut relancer le jeu"
        assert "session=" not in page.url, page.url
    finally:
        contexte.close()


def test_rsec02_secret_faux_mene_a_l_accueil_explicite_et_a_l_ecran_relancer(jeu, navigateur):
    origine, _ = jeu
    contexte = navigateur.new_context()
    page = contexte.new_page()
    try:
        ouvrir(page, f"{origine}/?jeton=faux")
        assert page.url == f"{origine}/#/", page.url
        assert jeton_range(page) is None
        assert session_expiree(page)
    finally:
        contexte.close()
