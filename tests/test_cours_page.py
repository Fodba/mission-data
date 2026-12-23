"""T09 : les cours dans le vrai navigateur (docs/specs/cours.md A-CO-05, R-CO-07, R-CO-15, R-CO-20 à R-CO-25 ;
`R-SEC-14` b).

Jeu lancé comme par `lancer.bat`, Edge du système sans fenêtre (même lancement que test_barre_haut). Repères
d'interface fixés par ces tests (un changement passe par Piloto) :
- bibliothèque `#/cours`, lien depuis la barre du haut ; thème `#/cours/<id>`, section `#/cours/<id>/<ancre>`,
  lexique `#/cours/lexique` (dans une partie, le préfixe `#/p/<pid>/` est admis) ;
- recherche : champ `type="search"` ; sommaire : `nav` nommée « Sommaire », section courante `aria-current` ;
- terme du lexique : infobulle `role="tooltip"` au survol, avec un lien vers le lexique ;
- cellules : CodeMirror en lecture seule ; boutons « Copier » et « Copier dans mon carnet » ;
- panneau latéral : élément `role="complementary"` (ou `aside`) au nom commençant par « Cours » ;
- boutons « Cours » : attribut `data-cours="<compétence>"` (convention existante du jeu).
"""
from __future__ import annotations

import importlib.util
import json
import os
import re

import pytest

from . import outils_cours as oc
from .attente_noyau import attendre_noyau_pret
from .outils_cours import ETAPES, IDS, M_CO, RACINE, lire_cours, lire_lexique, m_co_04

DELAI = 15_000
DELAI_PARTIE = 90_000
RE_SECTION = r"#/(?:p/[^/]+/)?cours/{cid}/{ancre}$"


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
        nav = p.chromium.launch(channel="msedge", headless=True)
        yield nav
        nav.close()


@pytest.fixture()
def page(navigateur):
    from playwright.sync_api import expect

    expect.set_options(timeout=DELAI)
    contexte = navigateur.new_context(viewport={"width": 1280, "height": 900},
                                      permissions=["clipboard-read", "clipboard-write"])
    p = contexte.new_page()
    p.set_default_timeout(DELAI)
    yield p
    contexte.close()


def _ouvrir(page, adresse: str, route: str = "") -> None:
    """Ouvre le jeu par l'adresse de lancement, puis la route demandée ; attend la fin des appels à l'API."""
    page.goto(adresse)
    page.wait_for_load_state("networkidle")
    if route:
        page.goto(page.url.split("#")[0] + route)
        page.wait_for_load_state("networkidle")


def _bouton(page, debut: str):
    return page.get_by_role("button", name=re.compile("^\\s*" + re.escape(debut)))


def _passer_introduction(page) -> None:
    """Au premier lancement, l'accueil ouvre l'introduction du récit (T17) : la passer pour atteindre l'accueil."""
    passer = _bouton(page, "Passer l'introduction")
    try:
        passer.first.wait_for(state="visible", timeout=3000)
    except Exception:  # pas d'introduction : l'accueil est déjà affiché
        return
    passer.first.click()
    page.wait_for_load_state("networkidle")


@pytest.fixture(scope="module")
def partie(jeu, navigateur):
    """Partie créée une fois sur un dossier d'exemple, noyau démarré par l'ouverture de sa première mission."""
    from playwright.sync_api import expect

    contexte = navigateur.new_context(viewport={"width": 1280, "height": 900})
    page = contexte.new_page()
    page.set_default_timeout(DELAI)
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
        pid = re.search(r"#/p/([^/]+)$", page.url).group(1)
        page.goto(page.url + "/m/s1.charger")
        attendre_noyau_pret(page, pid)
        return pid
    finally:
        contexte.close()


def _premier_terme(cid: str, ancre: str) -> tuple[str, str]:
    """(forme affichée, terme) du premier `[[…]]` de la section : le parcours le survole."""
    s = lire_cours(cid).section(ancre)
    assert s is not None, f"section {cid}/{ancre} absente"
    m = oc.MARQUE.search(s.texte())
    assert m, f"aucun terme du lexique marqué dans {cid}/{ancre} (A-CO-05 : survoler un terme)"
    return (m.group(2) or m.group(1)).strip(), m.group(1).strip()


def _debut_definition(terme: str) -> str:
    t = lire_lexique()[terme.casefold()]
    return oc.texte_lisible(t.definition).replace("*", "").strip()[:40]


def _verifier_infobulle(page, zone, cid: str, ancre: str) -> None:
    """R-CO-07 : terme souligné en pointillé ; au survol, infobulle avec la définition et un lien vers le lexique."""
    from playwright.sync_api import expect

    forme, terme = _premier_terme(cid, ancre)
    cible = zone.get_by_text(forme, exact=True).first
    expect(cible).to_be_visible()
    style = cible.evaluate("(e) => { const s = getComputedStyle(e); "
                           "return [s.textDecorationStyle, s.borderBottomStyle, s.textDecorationLine].join(' '); }")
    assert "dotted" in style, f"« {forme} » n'est pas souligné en pointillé ({style})"
    cible.hover()
    bulle = page.get_by_role("tooltip").filter(has_text=_debut_definition(terme))
    expect(bulle.first).to_be_visible()
    assert bulle.first.locator('a[href*="cours/lexique"]').count() >= 1, "infobulle sans lien vers le lexique"


# ---------------------------------------------------------------------------
# Bibliothèque et recherche (R-CO-22)
# ---------------------------------------------------------------------------
def test_rco22_bibliotheque_depuis_la_barre_six_etapes_vingt_themes(jeu, page):
    """R-CO-22, R-CO-02, R-CO-25 : sans partie, la barre du haut mène à la bibliothèque : 6 étapes nommées, les 20
    thèmes (titre, nombre de compétences), un accès au lexique."""
    from playwright.sync_api import expect

    _ouvrir(page, jeu)
    _passer_introduction(page)
    lien = page.locator('#barre a[href="#/cours"]')
    expect(lien).to_be_visible()
    lien.click()
    expect(page).to_have_url(re.compile(r"#/cours$"))
    for nom, _ in ETAPES:
        expect(page.get_by_role("heading", name=nom, exact=True)).to_be_visible()
    for cid in IDS:
        carte = page.locator(f'#app a[href="#/cours/{cid}"]').first
        expect(carte).to_be_visible()
        n = len(oc.COMPETENCES_DU_THEME[cid])
        expect(carte).to_contain_text(oc.TITRES[cid])
        expect(carte).to_contain_text(f"{n} compétence" + ("s" if n > 1 else ""))
    expect(page.locator('#app a[href^="#/cours/lexique"]').first).to_be_visible()


def test_rco22_recherche_sans_accents_ni_casse_et_message_sans_resultat(jeu, page):
    """R-CO-22, A-CO-05, M-CO-04 : « FUITE » trouve la section `pipe.fuite` et le terme du lexique ; « preparer »
    trouve le thème « Préparer les données pour un modèle » ; un mot absent donne M-CO-04."""
    from playwright.sync_api import expect

    _ouvrir(page, jeu, "#/cours")
    champ = page.locator('#app input[type="search"]')
    champ.fill("FUITE")
    expect(page.locator('#app a[href$="cours/evaluer/pipe.fuite"]').first).to_be_visible()
    expect(page.locator('#app a[href^="#/cours/lexique"]').filter(has_text=re.compile("fuite", re.I)).first).to_be_visible()
    champ.fill("preparer")
    expect(page.locator('#app a[href$="cours/preparer"]').filter(has_text="Préparer les données").first).to_be_visible()
    champ.fill("xqzw")
    expect(page.get_by_text(m_co_04("xqzw"))).to_be_visible()


def test_rco07_page_du_lexique_liste_tous_les_termes(jeu, page):
    """R-CO-07, R-CO-22 : la page du lexique montre chaque terme et sa définition."""
    from playwright.sync_api import expect

    _ouvrir(page, jeu, "#/cours/lexique")
    lexique = lire_lexique()
    expect(page.locator("#app")).to_contain_text(next(iter(lexique.values())).terme)
    texte = page.locator("#app").inner_text().casefold()
    manquants = [t.terme for t in lexique.values() if t.terme.casefold() not in texte]
    assert not manquants, f"termes absents de la page du lexique : {manquants[:10]}"


# ---------------------------------------------------------------------------
# Lecture pleine page (R-CO-23, R-CO-13, R-CO-15)
# ---------------------------------------------------------------------------
def test_rco23_lecture_pleine_page_sommaire_cellules_sorties_dans_le_jeu(jeu, page):
    """R-CO-23, R-CO-13, R-CO-09 : sommaire avec la section courante marquée, section amenée à l'écran, cellules en
    lecture seule, sorties pré-calculées affichées (textes et figures), « Dans le jeu » avec les missions de la
    compétence, liens vers la section suivante et le thème suivant."""
    from playwright.sync_api import expect

    cours = lire_cours("nettoyer")
    s = cours.section("pd.manquants")
    assert s is not None
    _ouvrir(page, jeu, "#/cours/nettoyer/pd.manquants")
    sommaire = page.get_by_role("navigation", name=re.compile("Sommaire"))
    expect(sommaire).to_be_visible()
    for ancre in oc.COMPETENCES_DU_THEME["nettoyer"]:
        expect(sommaire.locator(f'a[href$="/{ancre}"]')).to_have_count(1)
    expect(sommaire.locator('a[href$="/pd.manquants"][aria-current]')).to_have_count(1)
    expect(page.get_by_role("heading", name=s.titre, exact=True)).to_be_in_viewport()

    editeurs = page.locator("#app .cm-content")
    expect(editeurs).to_have_count(len(cours.cellules))
    assert editeurs.evaluate_all("(es) => es.every((e) => e.getAttribute('contenteditable') === 'false')"), \
        "cellule de cours modifiable (CodeMirror en lecture seule, R-CO-15)"
    premier = editeurs.first
    avant = premier.inner_text()
    premier.click()
    page.keyboard.type("zz")
    assert premier.inner_text() == avant

    sorties = json.loads((oc.SORTIES / "nettoyer.json").read_text(encoding="utf-8"))["cellules"]
    lignes = [l.strip() for e in sorties for it in e.get("sorties", []) if it.get("type") == "texte"
              for l in str(it.get("contenu", "")).split("\n") if l.strip()]
    for l in lignes[:3]:
        expect(page.locator("#app").get_by_text(l, exact=False).first).to_be_visible()
    n_figures = sum(len(e.get("figures") or []) for e in sorties)
    expect(page.locator('#app img[src^="/static/cours/sorties/nettoyer/"]')).to_have_count(n_figures)

    assert page.locator("#app").get_by_text("Dans le jeu").count() >= len(oc.COMPETENCES_DU_THEME["nettoyer"])
    for titre in ("Où sont les trous ?", "Le grand nettoyage"):
        expect(page.locator("#app").get_by_text(titre).first).to_be_visible()
    expect(page.get_by_role("link", name=re.compile("section suivante", re.I)).first).to_be_attached()
    suivant = page.get_by_role("link", name=re.compile("thème suivant", re.I)).first
    assert re.search(r"cours/resumer(/intro)?$", suivant.get_attribute("href") or ""), suivant.get_attribute("href")


def test_rco07_terme_du_lexique_en_infobulle_dans_la_lecture(jeu, page):
    """R-CO-07 : un terme marqué est souligné en pointillé et montre sa définition au survol."""
    _ouvrir(page, jeu, "#/cours/nettoyer/pd.manquants")
    _verifier_infobulle(page, page.locator("#app"), "nettoyer", "pd.manquants")


def test_rco15_copier_le_code_d_une_cellule(jeu, page):
    """R-CO-15, M-CO-03 : « Copier » met le code de la cellule dans le presse-papiers et affiche « Code copié. » ;
    sans mission ouverte, pas de « Copier dans mon carnet »."""
    from playwright.sync_api import expect

    cours = lire_cours("nettoyer")
    _ouvrir(page, jeu, "#/cours/nettoyer")
    page.get_by_role("button", name="Copier", exact=True).first.click()
    expect(page.locator(".toast").filter(has_text=M_CO["03"])).to_be_visible()
    copie = page.evaluate("() => navigator.clipboard.readText()")
    assert copie.replace("\r", "").rstrip("\n") == cours.cellules[0].code
    expect(page.get_by_role("button", name=re.compile("Copier dans mon carnet"))).to_have_count(0)


# ---------------------------------------------------------------------------
# Indisponibilité (R-CO-24)
# ---------------------------------------------------------------------------
def test_rco24_cours_indisponible_affiche_m_co_01(jeu, page):
    """R-CO-24, M-CO-01 : si l'API du cours échoue (réponse vide, erreur 500), la page le dit sans détail technique."""
    from playwright.sync_api import expect

    page.route("**/api/cours/nettoyer", lambda route: route.fulfill(status=500, body=""))
    _ouvrir(page, jeu, "#/cours/nettoyer")
    expect(page.get_by_text(M_CO["01"])).to_be_visible()


def test_rco24_sortie_manquante_affiche_m_co_06_a_sa_place(jeu, page):
    """R-CO-24, M-CO-06 : sans sorties, chaque cellule exécutable montre « Résultat de cet exemple indisponible. »
    et le texte du cours reste lisible."""
    from playwright.sync_api import expect

    def sans_sorties(route):
        r = route.fetch()
        d = r.json()
        d["sorties"] = []
        route.fulfill(response=r, json=d)
    page.route("**/api/cours/nettoyer", sans_sorties)
    cours = lire_cours("nettoyer")
    _ouvrir(page, jeu, "#/cours/nettoyer")
    executables = sum(not c.illustratif for c in cours.cellules)
    expect(page.get_by_text(M_CO["06"])).to_have_count(executables)
    expect(page.get_by_role("heading", name=cours.section("pd.manquants").titre, exact=True)).to_be_visible()


# ---------------------------------------------------------------------------
# Contenu hostile (R-SEC-14 b, R-CO-31)
# ---------------------------------------------------------------------------
HOSTILE = [
    '<img src="x" onerror="window.__pirate=1"> <script>window.__pirate=2</script> <b>gras</b>',
    "![distante](http://exemple.invalid/x.png) ![remonte](../../x.png) ![disque](C:/x.png) ![vecto](x.svg)",
    "![bon](schema-sonde.png)",
    "[piege](javascript:window.__pirate=3) [externe](http://exemple.invalid/page)",
]


def test_rsec14_contenu_hostile_affiche_en_texte_sans_requete(jeu, page):
    """`R-SEC-14` b, R-CO-31 : balises HTML, image distante, `../../x.png`, `C:/x.png`, `x.svg` : texte affiché, aucun
    script exécuté, aucune requête sortante ni hors `/static/cours/` ; une image au nom conforme a un `src` sous
    `/static/cours/figures/` et son texte alternatif par propriété ; aucun lien `javascript:` ni externe."""
    from playwright.sync_api import expect

    def hostile(route):
        r = route.fetch()
        d = r.json()
        d["texte"] = re.sub(r"(### De quoi parle ce cours\n)", lambda m: m.group(1) + "\n".join(HOSTILE) + "\n",
                            d["texte"].replace("\r", ""), count=1)
        route.fulfill(response=r, json=d)
    requetes = []
    page.on("request", lambda req: requetes.append(req.url))
    page.route("**/api/cours/nettoyer", hostile)
    _ouvrir(page, jeu, "#/cours/nettoyer")
    app = page.locator("#app")
    expect(app).to_contain_text("<script>window.__pirate=2</script>")
    assert page.evaluate("() => window.__pirate") is None
    assert app.locator("script, [onerror]").count() == 0
    assert app.locator("b").filter(has_text="gras").count() == 0, "balise <b> du cours interprétée"
    for alt in ("distante", "remonte", "disque", "vecto"):
        expect(app).to_contain_text(alt)
    srcs = app.locator("img").evaluate_all("(es) => es.map((e) => e.getAttribute('src'))")
    hors = [s for s in srcs if not re.match(r"^/static/cours/(figures|sorties/nettoyer)/[a-z0-9][a-z0-9-]*\.png$", s or "")]
    assert not hors, f"images hors de /static/cours/ : {hors}"
    bon = app.locator('img[src="/static/cours/figures/schema-sonde.png"]')
    expect(bon).to_have_count(1)
    assert bon.evaluate("(e) => e.alt") == "bon"
    liens = app.locator("a").evaluate_all("(es) => es.map((e) => e.getAttribute('href') || '')")
    assert not [h for h in liens if re.match(r"^\s*(javascript:|https?:|//)", h, re.I)], liens
    origine = re.match(r"^https?://[^/]+", jeu).group(0)
    assert not [u for u in requetes if not u.startswith(origine) and not u.startswith("data:")], requetes
    assert not [u for u in requetes if re.search(r"x\.(png|svg)$|exemple\.invalid", u)], requetes


# ---------------------------------------------------------------------------
# Depuis une partie (A-CO-05, R-CO-20, R-CO-21)
# ---------------------------------------------------------------------------
def _cellules(page):
    return page.locator(".travail .liste-cellules").first.locator(".cellule")


def test_aco05_panneau_lateral_depuis_une_mission(jeu, page, partie):
    """A-CO-05, R-CO-21, R-CO-15, M-CO-05 : depuis la mission, « Cours » d'une compétence ouvre le panneau latéral
    à sa section ; le carnet reste en place ; un terme montre sa définition ; « Copier dans mon carnet » ajoute une
    cellule non exécutée à la fin, précédée du commentaire du cours ; `Échap` ferme ; le carnet garde la cellule."""
    from playwright.sync_api import expect

    route = f"#/p/{partie}/m/s1.charger"
    _ouvrir(page, jeu, route)
    attendre_noyau_pret(page, partie)
    expect(_cellules(page).first).to_be_visible()
    n_avant = _cellules(page).count()
    adresse = page.url
    page.locator('.brief [data-cours="pd.lecture"]').first.click()
    panneau = page.get_by_role("complementary", name=re.compile(r"^\s*Cours"))
    expect(panneau).to_be_visible()
    s = lire_cours("lire").section("pd.lecture")
    expect(panneau.get_by_role("heading", name=s.titre, exact=True)).to_be_in_viewport()
    assert page.url == adresse, "ouvrir le cours a quitté la mission"
    expect(_cellules(page)).to_have_count(n_avant)
    ouvrir = panneau.get_by_role("link", name=re.compile("Ouvrir en grand"))
    assert re.search(RE_SECTION.format(cid="lire", ancre=r"pd\.lecture"), ouvrir.get_attribute("href") or "")

    _verifier_infobulle(page, panneau, "lire", "pd.lecture")

    panneau.get_by_role("button", name=re.compile("Copier dans mon carnet")).first.click()
    expect(page.locator(".toast").filter(has_text=M_CO["05"][:40])).to_be_visible()
    expect(_cellules(page)).to_have_count(n_avant + 1)
    derniere = _cellules(page).last
    # Texte de la cellule ligne à ligne (`.cm-line`) : `inner_text` rend une ligne vide de CodeMirror par
    # plusieurs sauts de ligne, et le test ne pourrait pas passer pour un code qui en contient.
    texte = derniere.locator(".cm-content").evaluate(
        "(e) => [...e.querySelectorAll('.cm-line')].map((l) => l.textContent).join('\\n')").replace("\u00a0", " ")
    entete = "# Exemple du cours « Ouvrir et parcourir un tableau » : adaptez les noms de colonnes à votre fichier"
    premiere, _, reste = texte.partition("\n")
    assert premiere.strip() == entete, premiere
    codes = [c.code.strip() for c in lire_cours("lire").cellules]
    assert reste.strip() in codes, "la cellule ajoutée n'est pas le code d'une cellule du cours"
    assert "vierge" in (derniere.get_attribute("class") or ""), "la cellule copiée a été exécutée"

    page.keyboard.press("Escape")
    expect(panneau).to_be_hidden()
    assert page.url == adresse
    expect(_cellules(page)).to_have_count(n_avant + 1)


def test_rco20_bouton_cours_sur_chaque_competence_de_l_ecran_competences(jeu, page, partie):
    """R-CO-20 : l'écran Compétences a un bouton « Cours » par compétence (93) ; il ouvre le thème à la section."""
    from playwright.sync_api import expect

    _ouvrir(page, jeu, f"#/p/{partie}/competences")
    boutons = page.locator("#app [data-cours]")
    expect(boutons).to_have_count(93)
    page.locator('#app [data-cours="pd.manquants"]').click()
    expect(page).to_have_url(re.compile(RE_SECTION.format(cid="nettoyer", ancre=r"pd\.manquants")))
    titre = lire_cours("nettoyer").section("pd.manquants").titre
    expect(page.get_by_role("heading", name=titre, exact=True)).to_be_in_viewport()


def test_rco22_bibliotheque_accessible_dans_une_partie(jeu, page, partie):
    """R-CO-22 : dans une partie, la barre du haut garde l'accès à la bibliothèque."""
    from playwright.sync_api import expect

    _ouvrir(page, jeu, f"#/p/{partie}")
    lien = page.locator("#barre a").filter(has_text=re.compile("Cours")).first
    expect(lien).to_be_visible()
    assert re.search(r"#/(p/[^/]+/)?cours$", lien.get_attribute("href") or "")
