"""T32 : la barre du haut reste dans la fenêtre sur les pages longues, sans masquer le contenu.

Constat (Codo-2, revue de T30 ; majeur, Fef 2026-12-23) : `html, body { height: 100% }` (style.css) borne `body` à une
hauteur de fenêtre. La barre `#barre` est collante (`position: sticky`) dans `body` : dès que la page a défilé d'une
hauteur de fenêtre (moins la barre), son bloc conteneur est sorti du cadre et la barre part avec lui.

Contrat fixé par ces tests :
- (1) sur chaque écran (relevé des routes de app.js : les écrans longs du ticket, page des missions, cours, guide des
  erreurs, lettre, cadrage, mission, et tous les autres, car le défaut tient à `body` et non à une page), à 900×600,
  1280×720 et 1920×1080 : après défilement jusqu'en bas de page, puis à mi-page, la barre est collée en haut de la
  fenêtre (bord haut à 0 ± 1 px) et ses éléments (marque, onglets, fil, XP, liens) ne sont recouverts par rien.
  Un écran plus court que trois fenêtres est allongé par un bloc vide ajouté à la fin de `#app` (`temoin-longueur`) :
  la longueur d'une page dépend du CSV du joueur (colonnes, carnet), la barre doit tenir quelle qu'elle soit ;
- (2) la barre ne recouvre pas le contenu qu'une ancre amène en haut de la fenêtre : titre de section d'un cours
  (`aller` de cours.js, `h2.scrollIntoView({ block: "start" })`, arrivée sur `#/cours/<id>/<ancre>` ou clic du
  sommaire) et chapitre de la page des missions (campagne.js, `#chapitre-<id>` amené en haut après « Vu » sur la
  bulle d'Inès ; même appel, sans l'animation) : le haut et le bas de l'élément visé ne sont recouverts ni par la
  barre ni par la bande du sommaire ;
- (3) comportements neufs de la correction :
  a. jusqu'à 900 px, la bande collante du sommaire d'un cours reste collée sous la barre réelle (bord haut de la bande
     = bas de la barre ± 1 px), barre visible, que le contournement `caler` (cours.js, posé par T30) reste ou non ;
  b. le bandeau d'état global (R-ER-22, « jeu injoignable », `afficherBandeau` d'outils.js, placé « sous la barre du
     haut ») reste dans la fenêtre sous la barre pendant le défilement, sans la recouvrir : une fois `body` libéré,
     barre et bandeau, tous deux collés à `top: 0`, se superposeraient en permanence (le bandeau, au-dessus, masque
     déjà la barre entre 52 px et une fenêtre de défilement).
- (4) revue du tour 1 : aucune page ne déborde à droite, aucun contenu ne sort d'une carte ou d'une colonne latérale ;
- (5) revue du tour 2 : les décalages réécrits sur `--haut-barre` (f60364c) gardent leurs valeurs d'avant, et les
  grilles de jauges (page des compétences, carte « Compétences » de la page des missions) leur disposition.
Un témoin prouve que les mesures voient une barre sortie, une barre recouverte et un titre masqué ; un autre par
contrôle (4) et (5).

Jeu lancé comme par `lancer.bat`, Edge du système sans fenêtre (même lancement que test_barre_haut et
test_panneaux_lateraux). Partie créée une fois sur un dossier d'exemple, noyau démarré par la fixture.
"""
from __future__ import annotations

import importlib.util
import os
import re
from pathlib import Path

import pytest

from .attente_noyau import attendre_noyau_pret

RACINE = Path(__file__).resolve().parents[1]
DELAI = 15_000
"""Millisecondes laissées à un écran sans noyau pour apparaître."""
DELAI_PARTIE = 90_000
"""Création d'une partie, analyse d'un dossier sans cache, ou page de mission (la route attend le noyau, déjà démarré
par la fixture)."""
TAILLES = ((900, 600), (1280, 720), (1920, 1080))
MISSION = "s1.charger"
COURS = "preparer"
"""Cours au sommaire le plus long parmi ceux des premières missions (comme test_panneaux_lateraux)."""
ECRAN_PRET = "#app > :not(.chargement)"
"""Écran affiché : `#app` ne montre plus le « Chargement… » posé par le routeur."""

IMAGE = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))"
"""Attente de deux images : laisse passer les calculs posés sur le défilement (`requestAnimationFrame`)."""

MESURE_BARRE = """async (allonger) => {
  const image = IMAGE_JS;
  const page = document.scrollingElement;
  const barre = document.getElementById('barre');
  const longueur0 = page.scrollHeight;
  let allongee = false;
  if (allonger && page.scrollHeight - innerHeight < 2 * innerHeight) {
    const d = document.createElement('div');
    d.className = 'temoin-longueur';
    d.style.height = `${3 * innerHeight}px`;
    document.getElementById('app').appendChild(d);
    allongee = true;
  }
  const max = page.scrollHeight - page.clientHeight;
  const masque = (e) => {
    const q = e.getBoundingClientRect();
    const x = q.left + q.width / 2, y = q.top + q.height / 2;
    if (x < 0 || y < 0 || x >= innerWidth || y >= innerHeight) return 'hors de la fenêtre';
    const dessus = document.elementFromPoint(x, y);
    if (!dessus) return 'rien au point';
    if (e.contains(dessus)) return '';
    return `sous ${dessus.tagName.toLowerCase()}${dessus.classList.length ? '.' + [...dessus.classList].join('.') : ''}`;
  };
  const releves = [];
  for (const [nom, y] of [['bas de page', max], ['mi-page', Math.round(max / 2)]]) {
    page.scrollTop = y;
    await image();
    const r = barre.getBoundingClientRect();
    const masques = [];
    for (const e of barre.querySelectorAll('.marque, .onglets, .fil, .xp, .lien-barre')) {
      const s = getComputedStyle(e);
      if (s.display === 'none' || s.visibility === 'hidden' || e.getBoundingClientRect().width === 0) continue;
      const m = masque(e);
      if (m) masques.push(`${e.className.split(' ')[0]} : ${m}`);
    }
    releves.push({ nom, y: Math.round(page.scrollTop), haut: Math.round(r.top * 10) / 10, bas: Math.round(r.bottom), masques });
  }
  page.scrollTop = 0;
  return { longueur0, longueur: page.scrollHeight, fenetre: innerHeight, allongee, releves };
}""".replace("IMAGE_JS", IMAGE)
"""Défile en bas de page puis à mi-page (après allongement éventuel) et relève, à chaque position, le bord haut de la
barre et ceux de ses éléments qui sont recouverts ou hors de la fenêtre."""

MESURE_ANCRES = """async ([cibles, vise]) => {
  const image = IMAGE_JS;
  const masquees = [];
  let vues = 0;
  for (const c of document.querySelectorAll(cibles)) {
    const e = vise ? c.querySelector(vise) : c;
    if (!e || e.getBoundingClientRect().height < 1) continue;
    vues += 1;
    c.scrollIntoView({ block: 'start' });
    await image();
    const r = e.getBoundingClientRect();
    const x = r.left + Math.min(24, r.width / 2);
    const fautes = [];
    for (const [nom, y] of [['haut', r.top + 2], ['bas', r.bottom - 2]]) {
      const dessus = y >= 0 && y < innerHeight ? document.elementFromPoint(x, y) : null;
      if (!dessus) fautes.push(`${nom} hors de la fenêtre`);
      else if (!e.contains(dessus)) {
        const o = dessus.closest('#barre, nav.sommaire, .bandeau-global') || dessus;
        fautes.push(`${nom} sous ${o.id ? '#' + o.id : o.tagName.toLowerCase() + '.' + [...o.classList].join('.')}`);
      }
    }
    if (fautes.length) {
      const nom = (e.textContent || '').trim().replace(/\\s+/g, ' ').slice(0, 30);
      masquees.push(`« ${nom} » (haut à ${Math.round(r.top)} px, défilement ${Math.round(scrollY)}) : ${fautes.join(', ')}`);
    }
  }
  scrollTo(0, 0);
  return { vues, masquees };
}""".replace("IMAGE_JS", IMAGE)
"""Amène chaque élément `cibles` en haut de la fenêtre (même appel que l'application) et vérifie que l'élément `vise`
qu'il contient (ou lui-même) n'est recouvert ni en haut ni en bas."""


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


def _nouvelle_page(navigateur, largeur: int, hauteur: int):
    from playwright.sync_api import expect

    expect.set_options(timeout=DELAI)
    contexte = navigateur.new_context(viewport={"width": largeur, "height": hauteur})
    page = contexte.new_page()
    page.set_default_timeout(DELAI)
    return contexte, page


def _bouton(page, debut: str):
    return page.get_by_role("button", name=re.compile("^\\s*" + re.escape(debut)))


@pytest.fixture(scope="module")
def partie(jeu, navigateur):
    """Partie créée une fois sur un dossier d'exemple (parcours de test_panneaux_lateraux), en relevant au passage les
    adresses de la lettre et du cadrage ; noyau démarré par l'ouverture de sa mission. Rend les fragments d'adresse
    des écrans hors partie et l'id de la partie."""
    from playwright.sync_api import expect

    contexte, page = _nouvelle_page(navigateur, 1280, 900)
    try:
        page.goto(jeu)
        page.wait_for_load_state("networkidle")
        passer = _bouton(page, "Passer l'introduction")
        if passer.count() and passer.first.is_visible():
            passer.first.click()
        page.locator("[data-chemin]").filter(has_text="Mutuelle Horizon Santé").click()
        cadrage = _bouton(page, "Passer au cadrage").first
        expect(cadrage).to_be_visible()
        lettre = "#" + page.url.split("#", 1)[1]
        cadrage.click()
        expect(page.locator("#lancer")).to_be_enabled(timeout=DELAI_PARTIE)
        adresse_cadrage = "#" + page.url.split("#", 1)[1]
        page.locator("#lancer").click()
        commencer = _bouton(page, "Commencer la semaine 1")
        expect(commencer.first).to_be_visible(timeout=DELAI_PARTIE)
        commencer.first.click()
        page.wait_for_url(re.compile(r"#/p/[^/]+$"))
        pid = re.search(r"#/p/([^/]+)$", page.url).group(1)
        page.goto(page.url + f"/m/{MISSION}")
        attendre_noyau_pret(page, pid)
        page.wait_for_selector(".mission .brief", timeout=DELAI_PARTIE)
        assert lettre.startswith("#/lettre?"), f"adresse de la lettre inattendue : {lettre}"
        return {"pid": pid, "lettre": lettre, "cadrage": adresse_cadrage, "fiche": lettre.replace("#/lettre?", "#/fiche?", 1)}
    finally:
        contexte.close()


ECRANS = {
    # nom : (fragment d'adresse, attente de l'écran, délai). Routes de app.js (`router`, `PAGES_PARTIE`, `routeCours`).
    "accueil": (lambda p: "#/", "#app .accueil", DELAI),
    "introduction": (lambda p: "#/introduction", "#app .intro", DELAI),
    "fiche": (lambda p: p["fiche"], ECRAN_PRET, DELAI_PARTIE),
    "lettre": (lambda p: p["lettre"], ".courrier-page .cote", DELAI),
    "cadrage": (lambda p: p["cadrage"], ".panneau-cible #lancer", DELAI_PARTIE),
    "ordre": (lambda p: f"#/p/{p['pid']}/ordre", "#app .ordre", DELAI),
    "missions": (lambda p: f"#/p/{p['pid']}", ".campagne .lateral", DELAI),
    "mission": (lambda p: f"#/p/{p['pid']}/m/{MISSION}", ".mission .brief", DELAI_PARTIE),
    "donnees": (lambda p: f"#/p/{p['pid']}/donnees", ECRAN_PRET, DELAI),
    "competences": (lambda p: f"#/p/{p['pid']}/competences", ECRAN_PRET, DELAI),
    "lettre-partie": (lambda p: f"#/p/{p['pid']}/lettre", ".courrier-page .cote", DELAI),
    "cours-partie": (lambda p: f"#/p/{p['pid']}/cours/{COURS}", ".sommaire a", DELAI),
    "guide-erreurs": (lambda p: "#/guide-erreurs", ".guide-erreurs .liste-guide a", DELAI),
    "aide-bac": (lambda p: "#/aide/bac-a-sable", ECRAN_PRET, DELAI),
    "bibliotheque": (lambda p: "#/cours", "#app .cours-bibliotheque", DELAI),
    "cours": (lambda p: f"#/cours/{COURS}", ".sommaire a", DELAI),
    "lexique": (lambda p: "#/cours/lexique", ECRAN_PRET, DELAI),
}
HORS_PARTIE = {"accueil", "introduction", "guide-erreurs", "aide-bac", "bibliotheque", "cours", "lexique"}
"""Écrans ouverts sans partie : la partie (création longue, noyau) ne leur sert pas. L'épilogue n'est pas mesuré :
sur une partie neuve, sa route renvoie à la page des missions (`pageEpilogue`, recit.js), déjà mesurée."""


def _ouvrir(request, navigateur, jeu, ecran: str, taille):
    """Ouvre `ecran` à la `taille` voulue (adresse sans le secret, déjà échangé) ; rend (contexte, page)."""
    fragment, attente, delai = ECRANS[ecran]
    partie = None if ecran in HORS_PARTIE else request.getfixturevalue("partie")
    contexte, page = _nouvelle_page(navigateur, *taille)
    page.goto(jeu)
    page.wait_for_load_state("networkidle")
    passer = _bouton(page, "Passer l'introduction")  # sauvegardes neuves : l'accueil s'ouvrirait sur l'introduction
    if passer.count() and passer.first.is_visible():
        passer.first.click()
        page.wait_for_load_state("networkidle")
    page.goto(page.url.split("#")[0] + fragment(partie))
    page.wait_for_selector(attente, timeout=delai)
    page.wait_for_load_state("networkidle")
    erreur = page.locator("#app").get_by_text("Impossible d'afficher cette page")
    assert not erreur.count(), f"{ecran} : page d'erreur du routeur au lieu de l'écran"
    return contexte, page


def _defauts_barre(m: dict) -> list[str]:
    """Positions où la barre n'est pas collée en haut de la fenêtre, ou a un élément recouvert."""
    defauts = []
    for r in m["releves"]:
        if abs(r["haut"]) > 1:
            defauts.append(f"{r['nom']} (défilement {r['y']} px) : barre à {r['haut']} px du haut de la fenêtre "
                           f"(bas à {r['bas']} px)")
        if r["masques"]:
            defauts.append(f"{r['nom']} (défilement {r['y']} px) : éléments de la barre non visibles : {r['masques']}")
    return defauts


@pytest.mark.parametrize("taille", TAILLES, ids=lambda t: f"{t[0]}x{t[1]}")
@pytest.mark.parametrize("ecran", sorted(ECRANS))
def test_t32_1_barre_dans_la_fenetre_apres_defilement(request, jeu, navigateur, ecran, taille):
    """T32 (1) : en bas de page puis à mi-page, la barre du haut est collée en haut de la fenêtre et visible."""
    contexte, page = _ouvrir(request, navigateur, jeu, ecran, taille)
    try:
        m = page.evaluate(MESURE_BARRE, True)
        longueur = (f"page de {m['longueur0']} px" + (f", allongée à {m['longueur']} px" if m["allongee"] else "")
                    + f", fenêtre de {m['fenetre']} px")
        defauts = _defauts_barre(m)
        assert not defauts, f"{ecran} {taille[0]}×{taille[1]} ({longueur}) :\n- " + "\n- ".join(defauts)
    finally:
        contexte.close()


ANCRES = {
    # nom : (écran, éléments amenés en haut, élément vérifié dans chacun)
    "cours-partie": ("cours-partie", ".section-cours > h2", None),
    "cours": ("cours", ".section-cours > h2", None),
    "chapitres": ("missions", '.chapitre[id^="chapitre-"]', ".chapitre-tete"),
}


@pytest.mark.parametrize("taille", TAILLES, ids=lambda t: f"{t[0]}x{t[1]}")
@pytest.mark.parametrize("ancre", sorted(ANCRES))
def test_t32_2_la_barre_ne_masque_pas_le_contenu_vise_par_une_ancre(request, jeu, navigateur, ancre, taille):
    """T32 (2) : un titre de section de cours, ou la tête d'un chapitre de la page des missions, amené en haut de la
    fenêtre comme le fait l'application, n'est recouvert ni par la barre ni par la bande du sommaire."""
    ecran, cibles, vise = ANCRES[ancre]
    contexte, page = _ouvrir(request, navigateur, jeu, ecran, taille)
    try:
        m = page.evaluate(MESURE_ANCRES, [cibles, vise])
        assert m["vues"] >= 2, f"{ancre} {taille[0]}×{taille[1]} : {m['vues']} cible(s) mesurée(s) : la mesure ne voit rien"
        assert not m["masquees"], (f"{ancre} {taille[0]}×{taille[1]} : contenu masqué après le saut à l'ancre :\n- "
                                   + "\n- ".join(m["masquees"]))
    finally:
        contexte.close()


BANDE = """async () => {
  const image = IMAGE_JS;
  const page = document.scrollingElement;
  const barre = document.getElementById('barre');
  const bande = document.querySelector('#app nav.sommaire');
  const bouton = bande && bande.querySelector('.bouton-sections');
  const max = page.scrollHeight - page.clientHeight;
  const releves = [];
  for (const [nom, y] of [['bas de page', max], ['mi-page', Math.round(max / 2)], ['une fenêtre', innerHeight]]) {
    page.scrollTop = y;
    await image();
    const b = barre.getBoundingClientRect(), s = bande.getBoundingClientRect(), q = bouton.getBoundingClientRect();
    const dessus = document.elementFromPoint(q.left + q.width / 2, q.top + q.height / 2);
    releves.push({ nom, y: Math.round(page.scrollTop), barre: Math.round(b.top * 10) / 10, basBarre: Math.round(b.bottom * 10) / 10,
                   bande: Math.round(s.top * 10) / 10, boutonVisible: !!dessus && bouton.contains(dessus) });
  }
  page.scrollTop = 0;
  return { longueur: page.scrollHeight, fenetre: innerHeight, releves };
}""".replace("IMAGE_JS", IMAGE)
"""Relève, à trois positions de défilement, la barre, la bande du sommaire (≤ 900 px) et la visibilité de son bouton."""


@pytest.mark.parametrize("taille", ((900, 600), (720, 600)), ids=lambda t: f"{t[0]}x{t[1]}")
@pytest.mark.parametrize("ecran", ("cours", "cours-partie"))
def test_t32_3a_bande_du_sommaire_collee_sous_la_barre_reelle(request, jeu, navigateur, ecran, taille):
    """T32 (3a) : jusqu'à 900 px, la bande du sommaire reste collée juste sous la barre (± 1 px), barre en haut de la
    fenêtre et bouton « Sections » visible, quelle que soit la position de lecture."""
    contexte, page = _ouvrir(request, navigateur, jeu, ecran, taille)
    try:
        m = page.evaluate(BANDE)
        assert m["longueur"] > 3 * m["fenetre"], f"{ecran} : page de {m['longueur']} px, trop courte pour la mesure"
        defauts = []
        for r in m["releves"]:
            if abs(r["barre"]) > 1:
                defauts.append(f"{r['nom']} ({r['y']} px) : barre à {r['barre']} px du haut de la fenêtre")
            if abs(r["bande"] - r["basBarre"]) > 1:
                defauts.append(f"{r['nom']} ({r['y']} px) : bande à {r['bande']} px, bas de la barre à {r['basBarre']} px")
            if not r["boutonVisible"]:
                defauts.append(f"{r['nom']} ({r['y']} px) : bouton « Sections » recouvert ou hors de la fenêtre")
        assert not defauts, f"{ecran} {taille[0]}×{taille[1]} :\n- " + "\n- ".join(defauts)
    finally:
        contexte.close()


INJOIGNABLE = "/api/t32-injoignable"
"""Adresse d'API coupée par le test (requête abandonnée) : `api` d'outils.js y voit le jeu injoignable (M-ER-03)."""

BANDEAU = """async () => {
  const image = IMAGE_JS;
  const page = document.scrollingElement;
  const barre = document.getElementById('barre');
  const bandeau = document.querySelector('.bandeau-global');
  if (!bandeau) return { absent: true };
  const bouton = bandeau.querySelector('[data-reessayer]');
  const max = page.scrollHeight - page.clientHeight;
  const visible = (e) => {
    const q = e.getBoundingClientRect();
    const x = q.left + q.width / 2, y = q.top + q.height / 2;
    const dessus = x >= 0 && y >= 0 && x < innerWidth && y < innerHeight ? document.elementFromPoint(x, y) : null;
    return !!dessus && e.contains(dessus);
  };
  const releves = [];
  for (const [nom, y] of [['300 px', 300], ['mi-page', Math.round(max / 2)], ['bas de page', max]]) {
    page.scrollTop = y;
    await image();
    const b = barre.getBoundingClientRect(), d = bandeau.getBoundingClientRect();
    releves.push({ nom, y: Math.round(page.scrollTop), barre: Math.round(b.top * 10) / 10, basBarre: Math.round(b.bottom * 10) / 10,
                   bandeau: Math.round(d.top * 10) / 10, basBandeau: Math.round(d.bottom), fenetre: innerHeight,
                   marque: visible(barre.querySelector('.marque')), reessayer: visible(bouton), present: !!document.querySelector('.bandeau-global') });
  }
  page.scrollTop = 0;
  return { absent: false, longueur: page.scrollHeight, releves };
}""".replace("IMAGE_JS", IMAGE)
"""Relève la barre et le bandeau d'état global à trois positions de défilement."""


@pytest.mark.parametrize("taille", ((900, 600), (1280, 720)), ids=lambda t: f"{t[0]}x{t[1]}")
def test_t32_3b_bandeau_d_etat_global_sous_la_barre_pendant_le_defilement(request, jeu, navigateur, taille):
    """T32 (3b), R-ER-22 : jeu injoignable sur la page des missions (longue). Le bandeau, posé par `api` comme dans
    le jeu (requête abandonnée), reste sous la barre et dans la fenêtre ; ni lui ni la barre ne sont recouverts."""
    contexte, page = _ouvrir(request, navigateur, jeu, "missions", taille)
    try:
        page.route(f"**{INJOIGNABLE}", lambda route: route.abort())
        page.evaluate("""async (chemin) => {
          const { api } = await import('/static/js/outils.js');
          try { await api(chemin); } catch { /* M-ER-03 attendu */ }
        }""", INJOIGNABLE)
        m = page.evaluate(BANDEAU)
        assert not m["absent"], "le bandeau d'état global ne s'est pas affiché (jeu injoignable)"
        defauts = []
        for r in m["releves"]:
            ou = f"{r['nom']} ({r['y']} px)"
            if not r["present"]:
                defauts.append(f"{ou} : bandeau retiré pendant la mesure")
            if abs(r["barre"]) > 1 or not r["marque"]:
                defauts.append(f"{ou} : barre à {r['barre']} px du haut de la fenêtre, marque visible : {r['marque']}")
            if r["bandeau"] < r["basBarre"] - 1 or r["basBandeau"] > r["fenetre"] or not r["reessayer"]:
                defauts.append(f"{ou} : bandeau de {r['bandeau']} à {r['basBandeau']} px (bas de la barre à "
                               f"{r['basBarre']} px), « Réessayer » visible : {r['reessayer']}")
        assert not defauts, f"missions {taille[0]}×{taille[1]} (page de {m['longueur']} px) :\n- " + "\n- ".join(defauts)
    finally:
        contexte.close()


def test_t32_les_mesures_voient_les_defauts(request, jeu, navigateur):
    """Témoin, indépendant de la correction choisie : barre qui défile avec la page (`position: relative`) : relevée
    hors du haut de la fenêtre ; barre fixée en haut (`position: fixed`) : aucun défaut relevé ; la même recouverte
    par un calque transparent : éléments relevés masqués ; titres de section sans marge d'ancre, barre fixée : au
    moins un titre relevé masqué par la barre. Sans ce témoin, un test vert pourrait venir d'une mesure qui ne voit
    rien."""
    contexte, page = _ouvrir(request, navigateur, jeu, "cours", (1280, 720))
    try:
        page.add_style_tag(content="#barre { position: relative !important; }")
        m = page.evaluate(MESURE_BARRE, True)
        assert any(r["haut"] < -1 for r in m["releves"]), m

        page.add_style_tag(content="#barre { position: fixed !important; top: 0; left: 0; right: 0; }")
        m = page.evaluate(MESURE_BARRE, True)
        assert not _defauts_barre(m), m
        page.evaluate("""() => { const c = document.createElement('div'); c.id = 'temoin-calque';
          c.style.cssText = 'position:fixed;top:0;left:0;right:0;height:60px;z-index:1000;background:transparent';
          document.body.appendChild(c); }""")
        m = page.evaluate(MESURE_BARRE, True)
        assert all(r["masques"] for r in m["releves"]), m
        page.evaluate("() => document.getElementById('temoin-calque').remove()")

        page.add_style_tag(content=".section-cours, .section-cours > h2 { scroll-margin-top: 0 !important; }")
        m = page.evaluate(MESURE_ANCRES, [".section-cours > h2", None])
        assert m["vues"] >= 2 and any("#barre" in x for x in m["masquees"]), m
    finally:
        contexte.close()


DEBORDEMENTS = """() => {
  const largeur = document.documentElement.clientWidth;
  const nom = (e) => e.tagName.toLowerCase() + (e.classList.length ? '.' + [...e.classList].join('.') : '');
  const libre = (e, bord) => {
    for (let p = e.parentElement; p && p !== bord; p = p.parentElement) {
      const s = getComputedStyle(p);
      if (s.overflowX !== 'visible' || s.position === 'absolute' || s.position === 'fixed') return false;
    }
    return true;
  };
  const fautes = [], sortis = [];
  for (const bloc of document.querySelectorAll('#app .carte, #app .lateral, #app .cote, #app aside')) {
    const c = bloc.getBoundingClientRect();
    if (c.width < 1 || c.height < 1) continue;
    for (const e of bloc.querySelectorAll('*')) {
      const s = getComputedStyle(e);
      if (s.position === 'absolute' || s.position === 'fixed' || s.display === 'none' || s.visibility === 'hidden') continue;
      const r = e.getBoundingClientRect();
      if (r.width < 1 || r.height < 1 || (r.right <= c.right + 1 && r.left >= c.left - 1) || !libre(e, bloc)) continue;
      if (sortis.some((x) => x.contains(e))) continue;
      sortis.push(e);
      const f = `${nom(e)} dans ${nom(bloc)} : ${Math.round(r.left - c.left)} à ${Math.round(r.right - c.left)} px pour ${Math.round(c.width)} px`;
      if (!fautes.includes(f)) fautes.push(f);
    }
  }
  return { page: document.documentElement.scrollWidth - largeur, fautes: fautes.slice(0, 8) };
}"""
"""Relève le débordement horizontal de la page (px) et, dans chaque carte et colonne latérale de `#app`, les éléments
qui en sortent à gauche ou à droite (le plus extérieur seulement ; ceux qu'un parent rogne ou fait défiler, et les
bulles en position absolue, sont exclus)."""


@pytest.mark.parametrize("taille", TAILLES, ids=lambda t: f"{t[0]}x{t[1]}")
@pytest.mark.parametrize("ecran", sorted(ECRANS))
def test_t32_4_aucun_debordement_horizontal_de_la_page_ni_des_cartes(request, jeu, navigateur, ecran, taille):
    """T32 (4), revue du tour 1 (régression de T29, `test_barre_haut` carte-1280) : aucune page ne déborde à droite
    de la fenêtre, et aucun contenu ne sort d'une carte ou d'une colonne latérale. Le contrôle est appliqué à chaque
    écran et à chaque taille, 1920 px compris : à cette largeur la page ne déborde plus (la colonne latérale est loin
    du bord), mais la grille `.domaines` sort toujours de sa carte."""
    contexte, page = _ouvrir(request, navigateur, jeu, ecran, taille)
    try:
        m = page.evaluate(DEBORDEMENTS)
        defauts = ([f"la page déborde de {m['page']} px à droite"] if m["page"] > 0 else []) + m["fautes"]
        assert not defauts, f"{ecran} {taille[0]}×{taille[1]} :\n- " + "\n- ".join(defauts)
    finally:
        contexte.close()


def test_t32_4_la_mesure_voit_un_debordement(request, jeu, navigateur):
    """Témoin du contrôle (4) : un bloc de 2000 px posé dans une carte de la page des missions est relevé (dans la
    carte et pour la page) ; le même dans un parent qui le fait défiler n'est pas relevé."""
    contexte, page = _ouvrir(request, navigateur, jeu, "missions", (1280, 720))
    try:
        page.evaluate("""() => { const d = document.createElement('div'); d.id = 'temoin-large'; d.style.width = '2000px';
          d.style.height = '4px'; document.querySelector('#app .carte').appendChild(d); }""")
        m = page.evaluate(DEBORDEMENTS)
        assert m["page"] > 0 and any("temoin-large" in f or "div dans" in f for f in m["fautes"]), m
        page.evaluate("""() => { const d = document.getElementById('temoin-large'); const b = document.createElement('div');
          b.style.overflowX = 'auto'; d.replaceWith(b); b.appendChild(d); }""")
        m2 = page.evaluate(DEBORDEMENTS)
        assert len(m2["fautes"]) == len(m["fautes"]) - 1, (m, m2)
    finally:
        contexte.close()


REGLAGES = """() => {
  const nombre = (v) => Math.round(parseFloat(v) * 10) / 10;
  const releve = [];
  const sels = ['.lateral', '.panneau-cible', '.cote', '.guide-erreurs aside', '.sommaire', '.section-cours',
                '.section-cours > h2', '.terme-entree', '.chapitre', '.domaines', '.jauges-domaines'];
  for (const sel of sels) {
    for (const e of document.querySelectorAll('#app ' + sel)) {
      const s = getComputedStyle(e);
      if (s.display === 'none' || e.getBoundingClientRect().width < 1) continue;
      releve.push({ sel, position: s.position, display: s.display, top: s.top, maxHeight: s.maxHeight,
        marge: s.scrollMarginTop, hc: parseFloat(s.getPropertyValue('--hauteur-collant')) || 0,
        colonnes: s.display.includes('grid') ? s.gridTemplateColumns.split(' ').map(nombre) : [],
        ecartCol: parseFloat(s.columnGap) || 0, ecartLigne: parseFloat(s.rowGap) || 0,
        largeur: nombre(e.getBoundingClientRect().width),
        enfants: [...e.children].map((c) => nombre(c.getBoundingClientRect().width)) });
    }
  }
  return { fenetre: innerHeight, releve };
}"""
"""Relève, pour chaque élément réglé sur la barre du haut ou portant une grille de jauges, ses valeurs calculées :
position, `top`, `max-height`, `scroll-margin-top`, hauteur publiée du panneau collant, pistes et écarts de grille."""

COLLANTS = (".lateral", ".panneau-cible", ".cote", ".guide-erreurs aside")
"""Panneaux collés sous la barre (style.css, règle des colonnes latérales collantes de T25)."""
REGLAGES_ECRANS = {
    # écran : sélecteurs qui doivent y être mesurés (un écran sans eux rendrait le contrôle vide)
    "missions": {".chapitre", ".jauges-domaines"},
    "cadrage": set(),
    "lettre": set(),
    "guide-erreurs": set(),
    "cours": {".sommaire", ".section-cours", ".section-cours > h2"},
    "cours-partie": {".sommaire", ".section-cours", ".section-cours > h2"},
    "lexique": {".terme-entree"},
    "competences": {".domaines"},
}
COLLANT_DE = {"missions": ".lateral", "cadrage": ".panneau-cible", "lettre": ".cote", "guide-erreurs": ".guide-erreurs aside"}
"""Panneau collant attendu, collé (`position: sticky`), sur chaque écran à 1280 px et au-delà."""


def _grille(r: dict, minimum: float, ecart_col: float, ecart_ligne: float) -> list[str]:
    """Écarts d'une grille `repeat(auto-fill, minmax(<minimum>, 1fr))` : pistes au moins `minimum`, autant qu'il en
    tient, qui remplissent la largeur, écarts `ecart_col` × `ecart_ligne`."""
    cols, w = r["colonnes"], r["largeur"]
    if not cols:
        return [f"{r['sel']} : pas une grille (display {r['display']})"]
    defauts = []
    n = len(cols)
    if min(cols) < minimum - 0.5:
        defauts.append(f"{r['sel']} : pistes {cols} sous {minimum} px")
    if (n + 1) * minimum + n * ecart_col <= w + 0.5:
        defauts.append(f"{r['sel']} : {n} pistes {cols} dans {w} px, il en tiendrait {n + 1}")
    if abs(sum(cols) + (n - 1) * ecart_col - w) > 1:
        defauts.append(f"{r['sel']} : pistes {cols} + écarts ne remplissent pas {w} px")
    if (r["ecartCol"], r["ecartLigne"]) != (ecart_col, ecart_ligne):
        defauts.append(f"{r['sel']} : écarts {r['ecartCol']} × {r['ecartLigne']} px, attendu {ecart_col} × {ecart_ligne}")
    return defauts


def _ecarts_reglages(ecran: str, taille, m: dict) -> list[str]:
    """Compare les valeurs relevées par REGLAGES à celles d'avant f60364c (valeurs fixes de 110a6db) ; rend les écarts."""
    largeur, _ = taille
    h = m["fenetre"]
    etroit = largeur <= 900
    marges = {".section-cours": 118 if etroit else 70, ".section-cours > h2": 118 if etroit else 72,
              ".terme-entree": 70, ".chapitre": 72}
    defauts, vus = [], set()
    for r in m["releve"]:
        sel = r["sel"]
        vus.add(sel)
        if sel in COLLANTS and r["position"] == "sticky":
            attendu = min(72, h - r["hc"] - 16)
            vus.add("collant " + sel)
            if abs(float(r["top"].removesuffix("px")) - attendu) > 0.5:
                defauts.append(f"{sel} : top {r['top']}, attendu min(72 px, {h} - {r['hc']} - 16 px) = {attendu} px")
        elif sel == ".sommaire" and not etroit:
            if (r["top"], r["maxHeight"]) != ("76px", f"{h - 96}px"):
                defauts.append(f".sommaire : top {r['top']}, max-height {r['maxHeight']} ; attendu 76px, {h - 96}px")
        elif sel in marges and r["marge"] != f"{marges[sel]}px":
            defauts.append(f"{sel} : scroll-margin-top {r['marge']}, attendu {marges[sel]}px")
        elif sel == ".domaines":
            defauts += _grille(r, 360, 16, 16)
        elif sel == ".jauges-domaines":
            if largeur <= 1050:
                defauts += _grille(r, 180, 24, 0)
            elif r["colonnes"] or any(abs(w - r["largeur"]) > 1 for w in r["enfants"]):
                defauts.append(f".jauges-domaines : jauges sur {r['largeur']} px attendues l'une sous l'autre, pleine "
                               f"largeur (display {r['display']}, pistes {r['colonnes']}, jauges {r['enfants'][:4]})")
    manquants = REGLAGES_ECRANS[ecran] - vus
    if largeur >= 1280 and ecran in COLLANT_DE:
        manquants |= {"collant " + COLLANT_DE[ecran]} - vus
    if manquants:
        defauts.append(f"non mesurés (contrôle vide) : {sorted(manquants)}")
    return defauts


@pytest.mark.parametrize("taille", TAILLES, ids=lambda t: f"{t[0]}x{t[1]}")
@pytest.mark.parametrize("ecran", sorted(REGLAGES_ECRANS))
def test_t32_5_reglages_sous_la_barre_et_grilles_de_jauges_inchanges(request, jeu, navigateur, ecran, taille):
    """T32 (5), revue du tour 2 (f60364c) : les valeurs fixes réécrites sur `--haut-barre` gardent leurs valeurs
    calculées d'avant (110a6db) : panneaux collants `top: min(72px, 100vh - hauteur - 16px)`, sommaire `top: 76px`
    et `max-height: 100vh - 96px` au-delà de 900 px, marges d'ancre des sections 70 px et des titres 72 px (118 px
    jusqu'à 900 px), des termes du lexique 70 px, des chapitres 72 px ; la grille `.domaines` de la page des
    compétences reste `minmax(360px, 1fr)`, écart 16 px ; les jauges de la carte « Compétences » de la page des
    missions sont en colonnes de 180 px au moins (écart 0 × 24 px) jusqu'à 1050 px (T29), l'une sous l'autre
    au-delà."""
    contexte, page = _ouvrir(request, navigateur, jeu, ecran, taille)
    try:
        m = page.evaluate(REGLAGES)
        defauts = _ecarts_reglages(ecran, taille, m)
        assert not defauts, f"{ecran} {taille[0]}×{taille[1]} :\n- " + "\n- ".join(defauts)
    finally:
        contexte.close()


def test_t32_5_la_mesure_voit_un_reglage_change(request, jeu, navigateur):
    """Témoin du contrôle (5) : une barre de 60 px (`--haut-barre`) décale les marges d'ancre du cours ; une grille
    `.domaines` à une piste, et des jauges de la carte « Compétences » remises en grille au-delà de 1050 px, sont
    relevées."""
    contexte, page = _ouvrir(request, navigateur, jeu, "cours", (1280, 720))
    try:
        assert not _ecarts_reglages("cours", (1280, 720), page.evaluate(REGLAGES))
        page.add_style_tag(content=":root { --haut-barre: 60px; }")
        d = _ecarts_reglages("cours", (1280, 720), page.evaluate(REGLAGES))
        assert any("scroll-margin-top 78px" in x for x in d) and any(".sommaire : top 84px" in x for x in d), d
    finally:
        contexte.close()
    contexte, page = _ouvrir(request, navigateur, jeu, "competences", (1280, 720))
    try:
        page.add_style_tag(content=".domaines { grid-template-columns: 1fr !important; }")
        d = _ecarts_reglages("competences", (1280, 720), page.evaluate(REGLAGES))
        assert any("il en tiendrait" in x for x in d), d
    finally:
        contexte.close()
    contexte, page = _ouvrir(request, navigateur, jeu, "missions", (1280, 720))
    try:
        page.add_style_tag(content=".jauges-domaines { display: grid; grid-template-columns: repeat(auto-fill, minmax(360px, 1fr)); }")
        d = _ecarts_reglages("missions", (1280, 720), page.evaluate(REGLAGES))
        assert any("l'une sous l'autre" in x for x in d), d
    finally:
        contexte.close()
