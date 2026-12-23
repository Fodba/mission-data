"""T31 : un exemple du cours copié dans le carnet d'une mission (docs/specs/cours.md R-CO-15, M-CO-05, R-CO-12 ;
jugement de Grapho du 2026-12-23, majeur 7).

Défaut : la cellule copiée lit `pd.read_csv("assurance.csv")` alors que la mission fournit `CHEMIN`, et la
confirmation ne parle que des colonnes. Deux corrections sont admises, la cellule copiée est jugée sur l'une ou
l'autre :
- **A, substitution** : chaque fichier d'exemple lu (`"assurance.csv"`, `"titanic.csv"`, `"ventes.csv"`, R-CO-12)
  devient `CHEMIN`, le reste du code est inchangé (arguments et suite de la ligne compris) ;
- **B, signalement** : le code est recopié tel quel, et un commentaire ajouté (ligne entière ou fin de ligne) nomme
  le fichier du cours et dit de le remplacer par `CHEMIN`.

Dans les deux cas : la cellule commence par l'en-tête `# Exemple du cours « {thème} »` (exemple de cours, pas
réponse à la mission), garde le conseil sur les colonnes, n'est pas exécutée ; seuls des commentaires s'ajoutent.

Comportements nouveaux que le code introduit, testés ici :
1. texte de la cellule copiée quand l'exemple lit un fichier du cours (A ou B), pour les 21 cellules des 20 cours ;
2. message de confirmation : dit que le fichier est à remplacer ou remplacé par `CHEMIN` (« fichier », « CHEMIN »),
   en plus des colonnes ;
3. cellule sans fichier lu : recopiée telle quelle, sans commentaire de fichier ni `CHEMIN` ;
4. cellule qui relit un fichier écrit plus haut par le cours (`fumeurs.csv`, R-CO-12) : ni substitution, ni
   commentaire de remplacement (ce fichier n'est pas celui du cours) ;
5. hors mission (cours hors partie, cours d'une partie en pleine page) : pas de « Copier dans mon carnet »,
   « Copier » rend le code du cours tel quel, fichier d'exemple compris (pas de `CHEMIN` disponible).

Les autres cours sont servis à la place de `lire` (lien « Cours » du brief de `s1.charger`) par une route
Playwright : le panneau de la mission et sa fonction d'ajout sont les vrais.
"""
from __future__ import annotations

import re

import pytest

from .attente_noyau import attendre_noyau_pret
from .outils_cours import IDS, TITRES, lire_cours
# Fixtures du jeu lancé, d'Edge et de la partie (une par module) : celles des tests de pages du cours.
from .test_cours_page import _cellules, _ouvrir, jeu, navigateur, page, partie  # noqa: F401

FICHIER_DU_COURS = re.compile(r"""(["'])(assurance|titanic|ventes)\.csv\1""")
# Texte du document de l'éditeur (celui que le noyau exécute), pas les lignes dessinées (`.cm-line`) : CodeMirror ne
# dessine que les lignes de sa fenêtre d'affichage estimée, et les copies s'empilent sous la fenêtre du navigateur.
TEXTE_CM = ("(e) => { const v = window.CM.EditorView.findFromDOM(e.closest('.cm-editor'));"
            " if (!v) throw new Error('éditeur CodeMirror introuvable'); return v.state.doc.toString(); }")
COURS_DU_BRIEF = re.compile(r".*/api/cours/lire(\?.*)?$")


def _texte(locator) -> str:
    """Texte complet de l'éditeur CodeMirror contenu dans `locator`, lu dans l'état de l'éditeur."""
    return locator.locator(".cm-content").evaluate(TEXTE_CM)


def _decomposer(copie: str, attendu: str) -> list[str] | None:
    """Commentaires ajoutés si `copie` est `attendu` plus des commentaires seulement (lignes entières, lignes vides
    ou fin de ligne `  # …`) ; `None` si une ligne de code diffère ou manque. Un commentaire de fin de ligne est rendu
    avec sa ligne de code : il désigne le fichier lu sur cette ligne."""
    orig = attendu.strip("\n").split("\n")
    j, ajouts = 0, []
    for ligne in copie.rstrip("\n").split("\n"):
        o = orig[j].rstrip() if j < len(orig) else None
        if o is not None and ligne.rstrip() == o:
            j += 1
        elif o and ligne.startswith(o) and ligne[len(o):].lstrip().startswith("#"):
            ajouts.append(f"{o}  {ligne[len(o):].strip()}")
            j += 1
        elif not ligne.strip() or ligne.lstrip().startswith("#"):
            ajouts.append(ligne.strip())
        else:
            return None
    return ajouts if j == len(orig) else None


def _juger(copie: str, code: str, titre: str) -> str | None:
    """Défaut de la cellule copiée depuis l'exemple `code` du cours `titre` (règles du module), `None` si conforme."""
    premiere = copie.split("\n", 1)[0]
    if not premiere.startswith(f"# Exemple du cours « {titre} »"):
        return f"en-tête absent ou changé : {premiere!r}"
    fichiers = sorted({m.group(2) + ".csv" for m in FICHIER_DU_COURS.finditer(code)})
    tel_quel = _decomposer(copie, code)
    if fichiers:
        substitue = _decomposer(copie, FICHIER_DU_COURS.sub("CHEMIN", code))
        if substitue is not None:
            ajouts = substitue
        elif tel_quel is not None:
            ajouts = tel_quel
            notes = " ".join(ajouts)
            manque = [f for f in fichiers if f not in notes] + ([] if "CHEMIN" in notes else ["CHEMIN"])
            if manque:
                return (f"le code lit {fichiers} sans substitution par CHEMIN, et aucun commentaire ajouté ne nomme "
                        f"{manque} (commentaires : {ajouts})")
        else:
            return "le code de l'exemple est modifié au-delà du nom du fichier du cours"
    else:
        if tel_quel is None:
            return "le code d'un exemple qui ne lit aucun fichier du cours a été modifié"
        ajouts = tel_quel
        notes = " ".join(ajouts)
        if "CHEMIN" in notes or ".csv" in notes:
            return f"commentaire de fichier à remplacer sur un exemple qui ne lit aucun fichier du cours : {ajouts}"
    if "colonnes" not in " ".join(ajouts):
        return f"le conseil d'adapter les colonnes a disparu (commentaires : {ajouts})"
    return None


def _mission(page, jeu, partie):
    """Ouvre la mission `s1.charger`, noyau prêt ; rend le lien « Cours » du brief (cours `lire`)."""
    from playwright.sync_api import expect

    _ouvrir(page, jeu, f"#/p/{partie}/m/s1.charger")
    attendre_noyau_pret(page, partie)
    expect(_cellules(page).first).to_be_visible()
    return page.locator('.brief [data-cours="pd.lecture"]').first


def _servir_a_la_place_de_lire(page) -> list[str]:
    """Route : `/api/cours/lire` rend le cours dont l'identifiant est dans la liste rendue (modifiable)."""
    cible = ["lire"]

    def servir(route):
        url = route.request.url.replace("/api/cours/lire", f"/api/cours/{cible[0]}")
        route.fulfill(response=route.fetch(url=url))
    page.route(COURS_DU_BRIEF, servir)
    return cible


def _panneau(page, lien, cid: str):
    """Ouvre le panneau du cours par le lien du brief et attend le cours `cid`."""
    from playwright.sync_api import expect

    lien.click()
    panneau = page.get_by_role("complementary", name=re.compile(r"^\s*Cours"))
    expect(panneau).to_have_attribute("aria-label", f"Cours : {TITRES[cid]}")
    expect(panneau.locator(".cellule-cours").first).to_be_visible()
    return panneau


def _copier(page, panneau, rang: int) -> tuple[str, str, object]:
    """« Copier dans mon carnet » sur la cellule `rang` du panneau : rend (code affiché, texte copié, cellule)."""
    from playwright.sync_api import expect

    cellule_cours = panneau.locator(".cellule-cours").nth(rang)
    affiche = _texte(cellule_cours.locator(".code-cours"))
    n = _cellules(page).count()
    cellule_cours.get_by_role("button", name=re.compile("Copier dans mon carnet")).click()
    expect(_cellules(page)).to_have_count(n + 1)
    derniere = _cellules(page).last
    return affiche, _texte(derniere), derniere


def _message(page) -> str:
    """Texte du dernier message affiché (toast)."""
    from playwright.sync_api import expect

    toast = page.locator(".toast").last
    expect(toast).to_be_visible()
    return toast.inner_text()


# ---------------------------------------------------------------------------
# Mission ouverte : fichier du cours remplacé ou signalé (R-CO-15, Grapho 7)
# ---------------------------------------------------------------------------
def test_rco15_copie_lit_chemin_ou_signale_le_fichier_dans_la_cellule(jeu, page, partie):
    """R-CO-15, R-CO-12 : depuis la mission, la première cellule de « Ouvrir et parcourir un tableau » copiée dans le
    carnet lit `CHEMIN` (A) ou signale par un commentaire que `assurance.csv` est à remplacer par `CHEMIN` (B) ;
    en-tête d'exemple et conseil des colonnes gardés ; cellule non exécutée."""
    lien = _mission(page, jeu, partie)
    code = lire_cours("lire").cellules[0].code
    assert '"assurance.csv"' in code, "témoin : la première cellule du cours ne lit plus assurance.csv"
    panneau = _panneau(page, lien, "lire")
    affiche, copie, derniere = _copier(page, panneau, 0)
    assert affiche.strip() == code.strip(), "témoin : la cellule 0 du panneau n'est pas la cellule 0 du cours"
    defaut = _juger(copie, code, TITRES["lire"])
    assert defaut is None, f"{defaut}\n--- cellule copiée ---\n{copie}"
    assert "vierge" in (derniere.get_attribute("class") or ""), "la cellule copiée a été exécutée"


def test_rco15_message_de_copie_dit_que_le_fichier_est_a_remplacer(jeu, page, partie):
    """M-CO-05 (à réécrire), Grapho 7 : la confirmation d'une copie qui lit un fichier du cours dit, en clair, que ce
    fichier est à remplacer ou a été remplacé par `CHEMIN` (« fichier » et « CHEMIN »), et garde les colonnes."""
    lien = _mission(page, jeu, partie)
    panneau = _panneau(page, lien, "lire")
    _copier(page, panneau, 0)
    message = _message(page)
    manque = [m for m in ("carnet", "fichier", "CHEMIN", "colonnes") if m not in message]
    assert not manque, f"confirmation sans {manque} : « {message} »"


def test_rco15_tous_les_cours_copie_lit_chemin_ou_signale_le_fichier(jeu, page, partie):
    """Contrôle de toutes les cellules du même genre : chacune des cellules des 20 cours qui lit un fichier
    d'exemple (`assurance.csv`, `titanic.csv`, `ventes.csv` ; arguments et suites de ligne comme
    `parse_dates=[…]).set_index(…)`) est copiée depuis le panneau de la mission et jugée par la même règle."""
    lien = _mission(page, jeu, partie)
    cible = _servir_a_la_place_de_lire(page)
    a_copier = [(cid, k, cel.code) for cid in IDS for k, cel in enumerate(lire_cours(cid).cellules)
                if FICHIER_DU_COURS.search(cel.code)]
    assert len(a_copier) >= 21, f"témoin : {len(a_copier)} cellules lisent un fichier d'exemple (21 attendues)"
    defauts = []
    for cid in dict.fromkeys(c for c, _, _ in a_copier):
        cible[0] = cid
        panneau = _panneau(page, lien, cid)
        for _, k, code in (x for x in a_copier if x[0] == cid):
            affiche, copie, derniere = _copier(page, panneau, k)
            if affiche.strip() != code.strip():
                defauts.append(f"{cid}[{k}] : témoin, la cellule du panneau n'est pas celle du cours")
                continue
            defaut = _juger(copie, code, TITRES[cid])
            if defaut:
                defauts.append(f"{cid}[{k}] : {defaut}")
            if "vierge" not in (derniere.get_attribute("class") or ""):
                defauts.append(f"{cid}[{k}] : la cellule copiée a été exécutée")
    assert not defauts, f"{len(defauts)} cellule(s) sur {len(a_copier)} :\n" + "\n".join(defauts)


def test_rco15_cellule_sans_fichier_copiee_telle_quelle(jeu, page, partie):
    """R-CO-15 : une cellule qui ne lit aucun fichier (« résumé chiffré », `df.describe()`) est copiée telle quelle
    sous l'en-tête d'exemple, sans `CHEMIN` ni commentaire de fichier ; la confirmation garde les colonnes."""
    lien = _mission(page, jeu, partie)
    code = lire_cours("lire").cellules[2].code
    assert not FICHIER_DU_COURS.search(code) and "read_" not in code, "témoin : la cellule 2 lit un fichier"
    panneau = _panneau(page, lien, "lire")
    affiche, copie, _ = _copier(page, panneau, 2)
    assert affiche.strip() == code.strip(), "témoin : la cellule 2 du panneau n'est pas la cellule 2 du cours"
    defaut = _juger(copie, code, TITRES["lire"])
    assert defaut is None, f"{defaut}\n--- cellule copiée ---\n{copie}"
    message = _message(page)
    assert "carnet" in message and "colonnes" in message, f"confirmation : « {message} »"


def test_rco15_fichier_ecrit_par_le_cours_n_est_pas_remplace(jeu, page, partie):
    """R-CO-12 : `relu = pd.read_csv("fumeurs.csv")` relit le fichier écrit par la cellule d'avant : la copie ne le
    remplace pas par `CHEMIN` et n'ajoute aucun commentaire de fichier à remplacer."""
    lien = _mission(page, jeu, partie)
    cours = lire_cours("resumer").cellules
    k = next(i for i, c in enumerate(cours) if 'read_csv("fumeurs.csv")' in c.code)
    cible = _servir_a_la_place_de_lire(page)
    cible[0] = "resumer"
    panneau = _panneau(page, lien, "resumer")
    affiche, copie, _ = _copier(page, panneau, k)
    assert affiche.strip() == cours[k].code.strip(), "témoin : cellule du panneau différente de celle du cours"
    defaut = _juger(copie, cours[k].code, TITRES["resumer"])
    assert defaut is None, f"{defaut}\n--- cellule copiée ---\n{copie}"
    notes = [ligne for ligne in copie.split("\n") if ligne.lstrip().startswith("#") and "fumeurs.csv" in ligne]
    assert not notes, f"commentaire qui désigne fumeurs.csv comme fichier à remplacer : {notes}"


# ---------------------------------------------------------------------------
# Hors mission : comportement conservé, pas de CHEMIN (ticket T31, point 3)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("dans_une_partie", [False, True], ids=["hors-partie", "partie-pleine-page"])
def test_rco15_hors_mission_copier_rend_le_code_du_cours_tel_quel(jeu, page, partie, dans_une_partie):
    """R-CO-15, M-CO-03 : sans mission ouverte (cours hors partie `#/cours/lire`, ou cours d'une partie en pleine
    page), pas de « Copier dans mon carnet » ; « Copier » met le code du cours tel quel, `assurance.csv` compris."""
    from playwright.sync_api import expect

    code = lire_cours("lire").cellules[0].code
    _ouvrir(page, jeu, f"#/p/{partie}/cours/lire" if dans_une_partie else "#/cours/lire")
    expect(page.locator(".cellule-cours").first).to_be_visible()
    expect(page.get_by_role("button", name=re.compile("Copier dans mon carnet"))).to_have_count(0)
    page.locator(".cellule-cours").first.get_by_role("button", name="Copier", exact=True).click()
    expect(page.locator(".toast").filter(has_text="Code copié.")).to_be_visible()
    copie = page.evaluate("() => navigator.clipboard.readText()").replace("\r", "").rstrip("\n")
    assert copie == code, f"code copié hors mission différent du cours :\n{copie}"
    assert '"assurance.csv"' in copie and "CHEMIN" not in copie
