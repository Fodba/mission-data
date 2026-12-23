"""R-ER-04 (fusion de dev dans T16, ee7930a) : termes du lexique marqués dans les explications du catalogue.

Contrat fixé par ces tests :
- chaque marque `[[terme]]` ou `[[terme|forme affichée]]` d'un texte du catalogue (`erreurs.ENTREES` : titre, quoi,
  pourquoi, que_faire) désigne une entrée du lexique du joueur (`mission_data/cours/lexique.md`), hors code (entre
  accents graves, une marque reste du code) ; le champ `exemple` est du code Python, jamais analysé ;
- sous une cellule (`sorties.rendreErreur`, branché par `brancherSorties`) et dans le guide des erreurs, le terme
  est souligné (`.terme`, forme affichée) et son survol ouvre l'infobulle du lexique (`role="tooltip"`) avec sa
  définition ; une marque écrite entre accents graves reste du code, sans infobulle.
"""
from __future__ import annotations

import re

import pytest

from .outils_cours import lire_lexique
from .test_erreurs_client import _aller, _ouvrir, jeu, navigateur  # noqa: F401 (fixtures)

MARQUE = re.compile(r"\[\[([^\[\]|]+?)(?:\|([^\[\]]+?))?\]\]")
CHAMPS = ("titre", "quoi", "pourquoi", "que_faire")


def marques_hors_code(texte: str) -> list[str]:
    """Termes marqués dans `texte`, hors des passages entre accents graves."""
    return [m.group(1).strip() for i, morceau in enumerate(texte.split("`")) if i % 2 == 0
            for m in MARQUE.finditer(morceau)]


def marques_du_catalogue() -> list[tuple[str, str, str]]:
    """(entrée, champ, terme) pour chaque marque des textes du catalogue."""
    from mission_data import erreurs

    return [(ident, champ, terme) for ident, entree in erreurs.ENTREES.items() for champ in CHAMPS
            if isinstance(entree.get(champ), str) for terme in marques_hors_code(entree[champ])]


def test_rer04_le_catalogue_marque_des_termes():
    """Témoin : le catalogue porte des marques (6 entrées à la fusion ee7930a), et l'analyse les trouve."""
    trouves = {terme for _, _, terme in marques_du_catalogue()}
    assert {"valeur manquante", "cible", "pandas"} <= trouves, trouves
    assert marques_hors_code("a [[x|y]] `[[code]]` [[z]]") == ["x", "z"]


def test_rer04_chaque_terme_marque_est_dans_le_lexique():
    """R-ER-04 : un terme marqué sans entrée du lexique donnerait un soulignement sans infobulle."""
    lexique = lire_lexique()
    absents = [f"{ident}.{champ} : [[{terme}]]" for ident, champ, terme in marques_du_catalogue()
               if terme.casefold() not in lexique]
    assert not absents, f"R-ER-04 : termes marqués absents du lexique : {absents}"


ERREUR = {"type": "ValueError", "titre": "Valeurs manquantes dans les données",
          "quoi": "Le modèle a reçu des cases vides.",
          "pourquoi": "Le modèle refuse les [[valeur manquante|valeurs manquantes]] ; `df[[\"a\"]]` reste du code.",
          "que_faire": "Remplissez-les avant `fit`.", "cours": None, "guide": "nan", "message": "Input X contains NaN.",
          "objet": None, "suggestions": [], "lignes": [], "colonnes": None, "df": None, "internes": 0,
          "bibliotheque": None, "trace": "", "ligne": None, "bac": None}
"""Erreur au contrat de R-ER-11 telle que le serveur l'envoie sous une cellule (texte de l'entrée `nan`)."""


def _survol_montre_la_definition(page, terme) -> None:
    from playwright.sync_api import expect

    definition = lire_lexique()["valeur manquante"]
    terme.hover()
    bulle = page.get_by_role("tooltip")
    expect(bulle).to_be_visible()
    expect(bulle).to_contain_text("valeur manquante", ignore_case=True)
    debut = re.sub(r"\[\[([^\]|]+\|)?([^\]]+)\]\]", r"\2", definition.definition)[:30]
    expect(bulle).to_contain_text(debut)


def test_rer04_infobulle_sous_une_cellule(jeu, navigateur):
    """R-ER-04 : sous une cellule, « valeurs manquantes » est souligné et son survol montre la définition du lexique ;
    `df[["a"]]` reste du code."""
    from playwright.sync_api import expect

    contexte, page = _ouvrir(navigateur, jeu)
    try:
        page.evaluate("""async (erreur) => {
          const s = await import('/static/js/sorties.js');
          const bloc = document.createElement('div');
          bloc.id = 'sous-cellule';
          bloc.innerHTML = s.rendreErreur(erreur);
          document.getElementById('app').replaceChildren(bloc);
          s.brancherSorties(bloc);
        }""", ERREUR)
        terme = page.locator("#sous-cellule .terme")
        expect(terme).to_have_count(1)
        expect(terme).to_have_text("valeurs manquantes")
        expect(page.locator("#sous-cellule code").filter(has_text='df[["a"]]')).to_have_count(1)
        _survol_montre_la_definition(page, terme)
    finally:
        contexte.close()


def test_rer04_infobulle_dans_le_guide_des_erreurs(jeu, navigateur):
    """R-ER-04 : la fiche du guide de l'entrée `nan` souligne le même terme, avec la même infobulle."""
    from playwright.sync_api import expect

    contexte, page = _ouvrir(navigateur, jeu)
    try:
        _aller(page, "#/guide-erreurs/nan")
        terme = page.locator(".terme[data-terme='valeur manquante']").first
        expect(terme).to_be_visible()
        _survol_montre_la_definition(page, terme)
    finally:
        contexte.close()
