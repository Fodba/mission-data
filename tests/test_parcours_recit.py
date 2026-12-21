"""Scénario et introduction (T17) dans le vrai navigateur : A-SC-01 à A-SC-03 de docs/specs/scenario-intro.md.

Jeu lancé comme par `lancer.bat` (sous-processus, sauvegardes dans un dossier temporaire neuf), Edge du système
sans fenêtre piloté par Playwright ; même lancement que `outils/captures.py`. Le contrat de l'API est dans
`test_recit.py` ; le rendu se juge sur captures (A-SC-05, campagne d'Exécuto).

Contrat fixé par ces tests pour l'interface (textes de la spécification et des maquettes de Grapho) :
- Introduction : s'ouvre seule tant que `introduction_vue` est faux ; boutons « Suivant… » (volets 1 et 2),
  « Choisir mon premier dossier » (volet 3), « Passer l'introduction » sur chaque volet ; les deux derniers
  mènent à l'accueil et enregistrent la préférence. « Revoir l'introduction » est visible à l'accueil.
- Accueil : « Apporter votre propre dossier » ; chaque exemple est un élément `[data-chemin]` cliquable qui
  affiche l'organisation ; il ouvre la lettre du client.
- Fichier importé (`input[type=file]`) : aperçu puis fiche ; champ libellé « Nom du client… », boutons
  « Enregistrer et continuer » et « Plus tard » ; puis la lettre.
- Lettre : bouton « Passer au cadrage ». Cadrage : question d'Inès « Quelle colonne le client veut-il
  prévoir ? », colonne suggérée marquée `[data-col="<cible>"] .suggere`, bouton `#lancer`.
- Ordre de mission : titre « Ordre de mission », bouton « Commencer la semaine 1 », qui ouvre la carte.
- Carte : organisation du client, phrase de récit du chapitre, lien « Relire le brief du client ».
- Tout texte saisi ou venu du serveur est affiché en texte (R-SEC-09).

L'ordre des tests compte pour le premier : il exige un jeu jamais lancé (sauvegardes neuves).
"""
from __future__ import annotations

import importlib.util
import os
import re
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
JEUX = Path(__file__).parent / "jeux"
DELAI = 15_000
"""Millisecondes laissées à un écran pour apparaître."""
DELAI_PARTIE = 90_000
"""Création d'une partie : contexte et export abîmé construits par le serveur."""
BALISE = '<img src=x onerror="window.__xss=1">Brasserie'
RECIT_S1 = "Le client veut d'abord savoir ce que contient son fichier et s'il est fiable."


def _captures():
    spec = importlib.util.spec_from_file_location("captures_du_projet", RACINE / "outils" / "captures.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def jeu(tmp_path_factory):
    """Jeu lancé (sous-processus), jamais lancé avant : rend l'adresse à secret affichée au lancement."""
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


@pytest.fixture()
def page(navigateur):
    from playwright.sync_api import expect

    expect.set_options(timeout=DELAI)
    contexte = navigateur.new_context(viewport={"width": 1366, "height": 900})
    p = contexte.new_page()
    p.set_default_timeout(DELAI)
    yield p
    contexte.close()


def ouvrir(page, adresse: str) -> None:
    """Ouvre le jeu par l'adresse de lancement et attend la fin des appels à l'API."""
    page.goto(adresse)
    page.wait_for_load_state("networkidle")


def corps(page) -> str:
    """Texte affiché (éléments cachés exclus), apostrophes et espaces typographiques ramenées."""
    t = page.locator("body").inner_text()
    return t.replace("\u2019", "'").replace("\u00a0", " ").replace("\u202f", " ")


def bouton(page, debut: str):
    return page.get_by_role("button", name=re.compile("^\\s*" + re.escape(debut)))


def passer_l_introduction(page) -> None:
    """Pour les tests qui ne portent pas sur l'introduction : la passe si elle est ouverte."""
    passer = bouton(page, "Passer l'introduction")
    if passer.count() and passer.first.is_visible():
        passer.first.click()
    page.get_by_text("Apporter votre propre dossier").first.wait_for()


def sans_script_injecte(page) -> None:
    assert page.evaluate("window.__xss") is None, "R-SEC-09 : la balise saisie a été exécutée"
    assert page.locator('img[src="x"]').count() == 0, "R-SEC-09 : la balise saisie a été insérée dans la page"


def test_a_sc_01_introduction_au_premier_lancement_puis_revoir(jeu, page):
    from playwright.sync_api import expect

    ouvrir(page, jeu)
    passer = bouton(page, "Passer l'introduction")
    expect(passer.first).to_be_visible()
    t = corps(page).lower()
    for mot in ("clairval conseil", "consultant junior", "inès garnier"):
        assert mot in t, f"R-SC-05 volet 1 : « {mot} » absent"
    passer.first.click()
    expect(page.get_by_text("Apporter votre propre dossier").first).to_be_visible()
    expect(bouton(page, "Passer l'introduction")).to_have_count(0)

    page.reload()
    page.wait_for_load_state("networkidle")
    expect(page.get_by_text("Apporter votre propre dossier").first).to_be_visible()
    assert not bouton(page, "Passer l'introduction").count(), "A-SC-01 : l'introduction ne s'ouvre plus"

    page.get_by_text("Revoir l'introduction").first.click()
    expect(bouton(page, "Passer l'introduction").first).to_be_visible()
    bouton(page, "Suivant").first.click()
    t = corps(page).lower()
    assert "trois semaines" in t and "soutenance" in t, "R-SC-05 volet 2 : comment se passe une mission"
    expect(bouton(page, "Passer l'introduction").first).to_be_visible()
    bouton(page, "Suivant").first.click()
    t = corps(page).lower()
    for mot in ("carnet", "cours", "bac à sable", "100"):
        assert mot in t, f"R-SC-05 volet 3 : « {mot} » absent"
    expect(bouton(page, "Passer l'introduction").first).to_be_visible()
    bouton(page, "Choisir mon premier dossier").first.click()
    expect(page.get_by_text("Apporter votre propre dossier").first).to_be_visible()


def test_a_sc_02_dossier_exemple_lettre_cadrage_ordre_carte(jeu, page):
    from playwright.sync_api import expect

    ouvrir(page, jeu)
    passer_l_introduction(page)
    dossier = page.locator("[data-chemin]").filter(has_text="Mutuelle Horizon Santé")
    expect(dossier).to_have_count(1)
    dossier.click()

    expect(bouton(page, "Passer au cadrage").first).to_be_visible()
    t = corps(page)
    for fragment in ("Marc Roussel", "Clairval Conseil", "doublons"):
        assert fragment in t, f"R-SC-08 : « {fragment} » absent de la lettre"
    bouton(page, "Passer au cadrage").first.click()

    expect(page.locator('[data-col="charges"] .suggere')).to_be_visible()
    assert "Quelle colonne le client veut-il prévoir" in corps(page), "R-SC-09 : la question d'Inès"
    page.locator("#lancer").click()

    commencer = bouton(page, "Commencer la semaine 1")
    expect(commencer.first).to_be_visible(timeout=DELAI_PARTIE)
    t = corps(page)
    assert "Ordre de mission" in t and "charges" in t, "R-SC-10"
    commencer.first.click()

    expect(page.get_by_text(RECIT_S1).first).to_be_visible()
    assert re.search(r"#/p/[^/]+$", page.url), page.url
    assert "Mutuelle Horizon Santé" in corps(page), "R-SC-11 : en-tête de la carte"
    page.get_by_text("Relire le brief du client").first.click()
    expect(page.get_by_text("Marc Roussel").first).to_be_visible()


def test_a_sc_03_fichier_importe_fiche_a_balise_affichee_en_texte(jeu, page):
    from playwright.sync_api import expect

    ouvrir(page, jeu)
    passer_l_introduction(page)
    page.locator("input[type=file]").first.set_input_files(str(JEUX / "vins.csv"))

    nom = page.get_by_label(re.compile("Nom du client"))
    expect(nom).to_be_visible(timeout=DELAI_PARTIE)
    expect(bouton(page, "Plus tard").first).to_be_visible()
    nom.fill(BALISE)
    bouton(page, "Enregistrer et continuer").first.click()

    expect(bouton(page, "Passer au cadrage").first).to_be_visible()
    assert BALISE in corps(page), "A-SC-03 : le nom saisi figure dans la lettre, en texte"
    sans_script_injecte(page)
    bouton(page, "Passer au cadrage").first.click()
    page.locator("#lancer").click()
    commencer = bouton(page, "Commencer la semaine 1")
    expect(commencer.first).to_be_visible(timeout=DELAI_PARTIE)
    assert BALISE in corps(page), "R-SC-10 : ordre de mission"
    sans_script_injecte(page)
    commencer.first.click()

    expect(page.get_by_text(RECIT_S1).first).to_be_visible()
    assert BALISE in corps(page), "A-SC-03 : en-tête de la carte"
    sans_script_injecte(page)
    page.goto(page.url.split("#")[0] + "#/")
    page.wait_for_load_state("networkidle")
    expect(page.get_by_text("Apporter votre propre dossier").first).to_be_visible()
    assert BALISE in corps(page), "R-SC-06 : la partie en cours affiche son client"
    sans_script_injecte(page)


def test_r_sc_15_fichier_importe_aucune_infobulle_meme_pour_une_colonne_nommee_constructor(jeu, page, tmp_path):
    """R-SC-15/R-SC-16 (revue Testo T17) : un fichier importé n'a pas de sens de colonnes ; une colonne nommée
    comme une propriété héritée des objets JavaScript (`constructor`, `toString`) ne doit pas faire paraître une
    infobulle avec le code d'une fonction, ni au cadrage ni dans l'onglet Données."""
    from playwright.sync_api import expect

    lignes = ["constructor;toString;valeur"]
    lignes += [f"{i % 17};{'abc'[i % 3]};{(i * 37) % 101}" for i in range(120)]
    fichier = tmp_path / "proprietes.csv"
    fichier.write_text("\n".join(lignes) + "\n", encoding="utf-8")

    ouvrir(page, jeu)
    passer_l_introduction(page)
    page.locator("input[type=file]").first.set_input_files(str(fichier))
    expect(bouton(page, "Plus tard").first).to_be_visible(timeout=DELAI_PARTIE)
    bouton(page, "Plus tard").first.click()
    bouton(page, "Passer au cadrage").first.click()
    expect(page.locator('[data-col="constructor"]')).to_be_visible()
    assert page.locator(".infobulle").count() == 0, "R-SC-15 : infobulle de sens sur un fichier importé (cadrage)"
    assert "native code" not in page.content(), "R-SC-16 : le code d'une fonction JavaScript est affiché"

    page.locator('[data-col="valeur"]').click()
    page.locator("#lancer").click()
    commencer = bouton(page, "Commencer la semaine 1")
    expect(commencer.first).to_be_visible(timeout=DELAI_PARTIE)
    commencer.first.click()
    expect(page.get_by_text(RECIT_S1).first).to_be_visible()
    page.evaluate("location.hash = location.hash + '/donnees'")
    expect(page.locator("th", has_text="constructor").first).to_be_visible()
    assert page.locator(".infobulle").count() == 0, "R-SC-15 : infobulle de sens sur un fichier importé (Données)"
    assert "native code" not in page.content(), "R-SC-16 : le code d'une fonction JavaScript est affiché"
