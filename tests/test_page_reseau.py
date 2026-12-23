"""T14 dans le vrai navigateur : indicateur réseau du noyau et page d'aide (R-NO-13, R-NO-15, A-NO-07, A-NO-08).

Contrat fixé par ces tests pour la page (Codo, T14). Ce qui n'est pas écrit ici est libre.
- L'indicateur du noyau (`.etat-noyau`, écran mission) lit l'état réseau dans `GET /api/parties/{pid}/noyau`
  (`reseau`, voir `tests/test_sonde_reseau.py`) une fois la mission affichée. « ouvert » : la mention « réseau
  ouvert » dans l'indicateur, infobulle (`title`) M-NO-11 ; « bloque » : aucune mention « réseau ouvert » dans la
  page, infobulle M-NO-14. La mention reste quand l'indicateur passe par « Occupé » puis « Prêt ».
- L'indicateur porte un lien vers la page d'aide, adresse `#/aide/bac-a-sable`.
- La page `#/aide/bac-a-sable` affiche le titre « Ce que le bac à sable protège » et le texte des blocs que rend
  `GET /api/aide/bac-a-sable` (mise en forme du markdown : gras, puces, code).

La machine de test n'a pas la règle de pare-feu : la sonde réelle rend « ouvert ». L'état « bloque » est simulé par
la réponse de `GET /api/parties/{pid}/noyau` (interception du navigateur) ; côté serveur, il est prouvé par le réglage
`noyau.SONDE_IMPOSEE` (test_sonde_reseau).
Jeu lancé comme par `lancer.bat`, Edge du système sans fenêtre ; partie et noyau prêts : fixtures de test_barre_haut.
"""
from __future__ import annotations

import json
import re

import pytest

from .test_barre_haut import DELAI, PAGES, _nouvelle_page, _ouvrir, jeu, navigateur, partie  # noqa: F401 (fixtures)

M_NO_11 = ("Réseau ouvert : la règle de pare-feu du noyau n'est pas en service, le code exécuté peut se connecter à "
           "Internet. Pour la poser, voir l'aide « Ce que le bac à sable protège ».")
M_NO_14 = ("Connexions directes bloquées : le code exécuté ne peut pas ouvrir de connexion vers Internet. Ce que le "
           "bac à sable ne bloque pas : voir l'aide « Ce que le bac à sable protège ».")
TITRE = "Ce que le bac à sable protège"
ADRESSE_AIDE = "#/aide/bac-a-sable"


def _texte_brut(markdown: str) -> list[str]:
    """Lignes du texte affiché d'un markdown de l'aide : gras, code et marques de puce retirés."""
    lignes = []
    for l in markdown.splitlines():
        l = re.sub(r"^- ", "", l.strip()).replace("**", "").replace("`", "")
        if l:
            lignes.append(l)
    return lignes


def _infobulles(page) -> list[str]:
    """`title` de l'indicateur du noyau et de ses éléments."""
    return page.evaluate("""() => {
      const e = document.querySelector('.etat-noyau');
      if (!e) return [];
      return [e, ...e.querySelectorAll('[title]')].map((x) => x.getAttribute('title')).filter(Boolean);
    }""")


def _ouvrir_mission(page, jeu, partie):
    _ouvrir(page, jeu)
    page.goto(page.url.split("#")[0] + f"#/p/{partie}{PAGES['mission']}")
    page.wait_for_selector(".etat-noyau")
    page.wait_for_load_state("networkidle")


def test_rno15_indicateur_reseau_ouvert_sans_regle(jeu, navigateur, partie):
    """A-NO-08, sans règle : mention « réseau ouvert », infobulle M-NO-11 ; la mention reste après une exécution."""
    from playwright.sync_api import expect

    contexte, page = _nouvelle_page(navigateur, 1280)
    try:
        _ouvrir_mission(page, jeu, partie)
        indicateur = page.locator(".etat-noyau")
        expect(indicateur).to_contain_text("réseau ouvert")
        assert M_NO_11 in _infobulles(page), _infobulles(page)
        page.locator("[data-a=tout]").click()
        expect(indicateur).not_to_have_class(re.compile(r"\boccupe\b"), timeout=DELAI * 4)
        expect(indicateur).to_contain_text("Prêt")
        expect(indicateur).to_contain_text("réseau ouvert")
        assert M_NO_11 in _infobulles(page), _infobulles(page)
    finally:
        contexte.close()


def test_rno15_indicateur_connexions_bloquees(jeu, navigateur, partie):
    """A-NO-08, sonde « bloque » (réponse simulée) : infobulle M-NO-14, aucune mention « réseau ouvert » dans la page."""
    from playwright.sync_api import expect

    contexte, page = _nouvelle_page(navigateur, 1280)
    corps = json.dumps({"etat": "pret", "reseau": "bloque"})
    page.route(re.compile(rf"/api/parties/{re.escape(partie)}/noyau$"),
               lambda route: route.fulfill(status=200, content_type="application/json", body=corps))
    try:
        _ouvrir_mission(page, jeu, partie)
        expect(page.locator(".etat-noyau")).to_contain_text("Prêt")
        page.wait_for_function(
            "(t) => [...document.querySelectorAll('.etat-noyau, .etat-noyau [title]')].some((e) => e.title === t)",
            arg=M_NO_14, timeout=DELAI)
        assert M_NO_11 not in _infobulles(page)
        assert "réseau ouvert" not in page.locator("body").inner_text().lower()
    finally:
        contexte.close()


def test_rno13_aide_depuis_l_indicateur_texte_de_la_derniere_sonde(jeu, navigateur, partie):
    """R-NO-13 : le lien de l'indicateur ouvre l'aide ; titre et blocs de la composition en service (sonde « ouvert ») :
    T-RO affiché, T-RB absent ; jamais « réseau coupé »."""
    from playwright.sync_api import expect

    from mission_data import aide_bac

    contexte, page = _nouvelle_page(navigateur, 1280)
    try:
        _ouvrir_mission(page, jeu, partie)
        page.locator(f".etat-noyau a[href='{ADRESSE_AIDE}']").click()
        page.wait_for_url(re.compile(re.escape(ADRESSE_AIDE) + "$"))
        expect(page.get_by_role("heading", name=TITRE)).to_be_visible()
        affiche = re.sub(r"\s+", " ", page.locator("#app").inner_text())
        ids = aide_bac.blocs_en_service("ouvert", windows=True)
        assert "T-RO" in ids and "T-RB" not in ids, ids
        for ligne in _texte_brut(aide_bac.markdown(ids)):
            assert re.sub(r"\s+", " ", ligne) in affiche, f"« {ligne} » absent de la page"
        for ligne in _texte_brut(aide_bac.markdown(["T-RB"])):
            assert ligne not in affiche, f"T-RB affiché avec la sonde « ouvert » : {ligne}"
        assert "réseau coupé" not in affiche.lower()
    finally:
        contexte.close()


# ---------------------------------------------------------------------------
# Autres chemins vers l'aide (R-NO-13 : « depuis l'aide … depuis M-NO-01, M-NO-02 »), revue Testo de T14
# ---------------------------------------------------------------------------
M_NO_01_CONTROLE = ("Le bac à sable du noyau n'a pas pu être mis en place (étape : contrôle). Par prudence, aucun code "
                    "n'est exécuté. Réessayez ; si le problème persiste, relancez le jeu.")


def _reponse_echec(message: str, aide_bac: bool) -> str:
    """Réponse de `POST …/executer` d'une cellule que le noyau n'a pas exécutée (`Noyau.reponse_echec`)."""
    return json.dumps({"ok": False, "stdout": "", "resultat": None, "figures": [], "redemarre": False,
                       "erreur": {"type": "Noyau", "message": message, "trace": "", "ligne": None,
                                  "aide_bac": aide_bac}})


@pytest.mark.parametrize("aide_bac", [True, False])
def test_rno13_lien_d_aide_sous_un_bac_a_sable_impossible(jeu, navigateur, partie, aide_bac):
    """R-NO-13 : sous M-NO-01 (réponse simulée, `aide_bac` vrai), un lien vers `#/aide/bac-a-sable` qui ouvre l'aide ;
    sous un échec ordinaire du noyau (`aide_bac` faux, sans refus du bac à sable), aucun lien."""
    from playwright.sync_api import expect

    contexte, page = _nouvelle_page(navigateur, 1280)
    corps = _reponse_echec(M_NO_01_CONTROLE if aide_bac else "Le calcul a dépassé le délai.", aide_bac)
    page.route(re.compile(rf"/api/parties/{re.escape(partie)}/executer$"),
               lambda route: route.fulfill(status=200, content_type="application/json", body=corps))
    try:
        _ouvrir_mission(page, jeu, partie)
        page.locator("[data-a=tout]").click()
        erreur = page.locator(".so-erreur").first
        expect(erreur).to_be_visible(timeout=DELAI)
        lien = erreur.locator(f"a[href='{ADRESSE_AIDE}']")
        if not aide_bac:
            expect(lien).to_have_count(0)
            return
        expect(lien).to_have_count(1)
        lien.click()
        page.wait_for_url(re.compile(re.escape(ADRESSE_AIDE) + "$"))
        expect(page.get_by_role("heading", name=TITRE)).to_be_visible()
    finally:
        contexte.close()


def test_rno13_lien_d_aide_dans_la_barre_de_l_accueil(jeu, navigateur, partie):
    """R-NO-13 (« depuis l'aide ») et C-14 : l'accueil, hors de toute mission, mène à l'aide du bac à sable.
    `partie` : l'introduction du premier lancement est déjà passée, l'accueil s'affiche."""
    from playwright.sync_api import expect

    contexte, page = _nouvelle_page(navigateur, 1280)
    try:
        _ouvrir(page, jeu)
        lien = page.locator(f"#barre a[href='{ADRESSE_AIDE}']")
        expect(lien).to_have_count(1)
        lien.click()
        page.wait_for_url(re.compile(re.escape(ADRESSE_AIDE) + "$"))
        expect(page.get_by_role("heading", name=TITRE)).to_be_visible()
    finally:
        contexte.close()
