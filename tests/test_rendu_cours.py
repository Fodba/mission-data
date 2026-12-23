"""T30 : rendu des cours à 900 px (jugement de Grapho du 2026-12-23, `graphisme/jugements/2026-12-23-panneaux-et-cours.md`,
majeurs 4 à 6, mineurs 8 et 9 notés M-G1 et M-G2 ; R-CO-23, R-CO-21, R-CO-07, critère C-10).

Contrat fixé par ces tests (un changement passe par Piloto) :
- (4) lecture d'un cours hors partie : à l'arrivée sur une section et après un défilement d'une demi-fenêtre dans
  cette section, la fenêtre montre, hors barre du haut (`#barre`), un lien « Tous les cours » vers `#/cours` et un
  accès au sommaire : soit au moins deux liens de sections du cours dans un `nav` de `#app`, soit un bouton nommé
  « Sommaire » ou « Sections » qui, une fois activé, montre ces liens. « Visible » : entier dans la fenêtre, sous la
  barre du haut, et non recouvert (l'élément trouvé au centre de son rectangle est lui ou l'un de ses descendants).
  « Sans prendre la place du texte » : une bande fixe ou collante qui porte ces accès et passe au-dessus de la
  colonne de lecture mesure au plus 25 % de la hauteur de la fenêtre (seuil de Testo, à juger sur captures) ;
- (5) cours ouvert depuis une mission à 900 px, deux formes admises (ticket de Piloto) :
  a. rectangles disjoints : le panneau du cours ne chevauche ni l'énoncé (`.mission .brief`) ni le carnet
     (`.mission .travail`), tous deux affichés ;
  b. vue distincte : le panneau occupe toute la fenêtre sous la barre du haut et montre un bouton ou un lien de
     retour vers la mission (nom contenant « retour » ou « revenir », et « mission ») ; ce retour rend l'énoncé et
     le carnet, sans changer l'adresse ni le nombre de cellules (R-CO-21).
  Le panneau reste un élément `role="complementary"` au nom commençant par « Cours » (repère de test_cours_page) ;
- (6) figures des cours (PNG pré-calculés, `mission_data/cours/sorties/<id>/`) en lecture pleine page à 900 et
  1280 px : largeur affichée ≥ 90 % de la largeur de contenu de la colonne de lecture (`.cours-lecture`) ;
  graduations ≥ 10 px à l'écran. Une figure est une image : la taille des graduations se calcule, elle ne se lit
  pas dans un style. Taille à l'écran = taille en points (`xtick.labelsize`, `ytick.labelsize` du style du noyau,
  `mission_data/noyau_worker.py` ; aucun code de cours ne la change, vérifié) × résolution du PNG (bloc `pHYs`) /
  72 × largeur affichée / largeur naturelle ;
- M-G1 : dans chaque section de chaque cours, la première occurrence de « machine learning » est un terme marqué
  du lexique, ou suit de près (même paragraphe, 80 caractères au plus) la marque d'un terme du lexique dont la
  définition le nomme (forme de R-CO-07 : terme français, puis le terme anglais) ;
- M-G2 : à 1280×720 et 1920×1080, après un saut de défilement (sans passer par le sommaire) qui place la ligne de
  lecture (40 % de la fenêtre) dans une section, le sommaire marque cette section (`aria-current`).

Jeu lancé comme par `lancer.bat`, Edge du système sans fenêtre (même lancement que test_cours_page). Délais : ceux
de test_panneaux_lateraux (écran sans noyau 15 s ; partie et premier démarrage du noyau, mesurés à froid, voir
`attente_noyau.py`).
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import struct

import pytest

from . import outils_cours as oc
from .attente_noyau import attendre_noyau_pret
from .outils_cours import RACINE, lire_cours, lire_lexique

DELAI = 15_000
DELAI_PARTIE = 90_000
MISSION = "s1.charger"
LECTURE = ("nettoyer", "pd.manquants")
"""Section longue (cellules, sorties, figure) : la lecture y défile d'une demi-fenêtre sans en sortir."""
PART_BANDE = 0.25
"""Part de la fenêtre au plus occupée par une bande fixe ou collante d'accès au-dessus de la colonne de lecture."""
PART_LARGEUR = 0.90
GRADUATION_MIN = 10.0
PROCHE = 80
"""Caractères au plus entre la marque d'un terme français et le terme anglais qui le suit (M-G1)."""

VISIBLE = """(e) => {
  const r = e.getBoundingClientRect();
  const s = getComputedStyle(e);
  if (r.width < 1 || r.height < 1 || s.visibility === 'hidden') return 'invisible';
  const barre = document.getElementById('barre');
  const haut = Math.max(0, barre ? barre.getBoundingClientRect().bottom : 0);  // barre sortie du cadre : 0
  const larg = document.documentElement.clientWidth;
  if (r.top < haut - 1 || r.bottom > innerHeight + 1 || r.left < -1 || r.right > larg + 1)
    return `hors fenêtre (haut ${Math.round(r.top)}, bas ${Math.round(r.bottom)}, sous la barre à ${Math.round(haut)}, fenêtre ${innerHeight})`;
  const h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  if (!h || !(h === e || e.contains(h))) return `recouvert par ${h ? h.tagName.toLowerCase() + '.' + h.className : 'rien'}`;
  return '';
}"""
"""Rend '' si l'élément est entier dans la fenêtre, sous la barre du haut et non recouvert ; sinon la raison."""

BANDE = """(e) => {
  let x = e;
  while (x && x !== document.body && !/^(fixed|sticky)$/.test(getComputedStyle(x).position)) x = x.parentElement;
  if (!x || x === document.body) return null;
  const r = x.getBoundingClientRect();
  const col = document.querySelector('#app .cours-lecture');
  const c = col ? col.getBoundingClientRect() : null;
  const dessus = c ? Math.min(r.right, c.right) - Math.max(r.left, c.left) > 1 : true;
  return { hauteur: Math.round(r.height), dessus, nom: x.tagName.toLowerCase() + '.' + x.className };
}"""
"""Bande fixe ou collante qui porte l'élément, et si elle passe au-dessus de la colonne de lecture."""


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


def _page(navigateur, largeur: int, hauteur: int):
    from playwright.sync_api import expect

    expect.set_options(timeout=DELAI)
    contexte = navigateur.new_context(viewport={"width": largeur, "height": hauteur})
    page = contexte.new_page()
    page.set_default_timeout(DELAI)
    return contexte, page


def _ouvrir(page, adresse: str, route: str) -> None:
    """Ouvre le jeu par l'adresse de lancement, puis la route (l'échange du secret perd tout fragment ajouté)."""
    page.goto(adresse)
    page.wait_for_load_state("networkidle")
    page.goto(page.url.split("#")[0] + route)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)


def _bouton(page, debut: str):
    return page.get_by_role("button", name=re.compile("^\\s*" + re.escape(debut)))


@pytest.fixture(scope="module")
def partie(jeu, navigateur):
    """Partie créée une fois sur un dossier d'exemple, noyau démarré par l'ouverture de sa première mission."""
    from playwright.sync_api import expect

    contexte, page = _page(navigateur, 1280, 900)
    try:
        page.goto(jeu)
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
        pid = re.search(r"#/p/([^/]+)$", page.url).group(1)
        page.goto(page.url + f"/m/{MISSION}")
        attendre_noyau_pret(page, pid)
        page.wait_for_selector(".mission .brief", timeout=DELAI_PARTIE)
        return pid
    finally:
        contexte.close()


# ---------------------------------------------------------------------------
# (4) Lecture hors partie : retour et sommaire à portée (R-CO-23)
# ---------------------------------------------------------------------------
def _acces_lecture(page, cid: str) -> list[str]:
    """Défauts d'accès à la position de défilement courante : « Tous les cours » et sommaire (contrat, point 4)."""
    defauts = []
    retours = page.locator('#app a[href$="#/cours"]').filter(has_text=re.compile("Tous les cours", re.I))
    raisons = [retours.nth(i).evaluate(VISIBLE) for i in range(retours.count())]
    if "" not in raisons:
        defauts.append(f"« Tous les cours » hors de vue ({'; '.join(raisons) or 'absent de la page'})")
    vus = [retours.nth(i) for i, r in enumerate(raisons) if r == ""]

    liens = page.locator(f'#app nav a[href*="/cours/{cid}/"]')
    lisibles = [liens.nth(i) for i in range(liens.count()) if liens.nth(i).evaluate(VISIBLE) == ""]
    if len(lisibles) >= 2:
        vus.append(lisibles[0])
    else:
        boutons = page.locator("#app button").filter(has_text=re.compile("sommaire|sections", re.I))
        bouton = next((boutons.nth(i) for i in range(boutons.count()) if boutons.nth(i).evaluate(VISIBLE) == ""), None)
        if bouton is None:
            defauts.append(f"sommaire hors de vue ({len(lisibles)} lien(s) de section visible(s), aucun bouton "
                           "« Sommaire » ou « Sections » visible)")
        else:
            vus.append(bouton)
    for e in vus:
        b = e.evaluate(BANDE)
        if b and b["dessus"] and b["hauteur"] > PART_BANDE * page.viewport_size["height"]:
            defauts.append(f"bande d'accès {b['nom']} de {b['hauteur']} px au-dessus du texte (au plus "
                           f"{int(PART_BANDE * 100)} % de {page.viewport_size['height']} px)")
    return defauts


def _ouvrir_sommaire(page, cid: str) -> list[str]:
    """Si le sommaire est replié derrière un bouton, l'ouvre et vérifie que les liens de sections se voient."""
    liens = page.locator(f'#app nav a[href*="/cours/{cid}/"]')
    if sum(liens.nth(i).evaluate(VISIBLE) == "" for i in range(liens.count())) >= 2:
        return []
    boutons = page.locator("#app button").filter(has_text=re.compile("sommaire|sections", re.I))
    bouton = next((boutons.nth(i) for i in range(boutons.count()) if boutons.nth(i).evaluate(VISIBLE) == ""), None)
    if bouton is None:
        return []  # déjà relevé par _acces_lecture
    bouton.click()
    page.wait_for_timeout(300)
    n = sum(liens.nth(i).evaluate(VISIBLE) == "" for i in range(liens.count()))
    return [] if n >= 2 else [f"le bouton du sommaire ouvert, {n} lien(s) de section visible(s)"]


@pytest.mark.parametrize("taille", ((900, 600), (900, 900), (1280, 720)), ids=lambda t: f"{t[0]}x{t[1]}")
def test_t30_4_lecture_hors_partie_garde_tous_les_cours_et_le_sommaire_a_portee(jeu, navigateur, taille):
    """Grapho majeur 4, R-CO-23 : pendant la lecture d'une section hors partie (à l'arrivée sur l'ancre, puis une
    demi-fenêtre plus bas dans la section), « Tous les cours » et un accès au sommaire restent visibles, sans bande
    qui mange le texte. 1280×720 : non-régression (jugé satisfait)."""
    from playwright.sync_api import expect

    cid, ancre = LECTURE
    contexte, page = _page(navigateur, *taille)
    try:
        _ouvrir(page, jeu, f"#/cours/{cid}/{ancre}")
        titre = lire_cours(cid).section(ancre).titre
        expect(page.get_by_role("heading", name=titre, exact=True)).to_be_in_viewport()
        defauts = [f"à l'arrivée : {d}" for d in _acces_lecture(page, cid)]

        box = page.locator("#app .cours-lecture").first.bounding_box()
        page.mouse.move(box["x"] + box["width"] / 2, taille[1] * 0.6)
        page.mouse.wheel(0, taille[1] // 2)
        page.wait_for_timeout(500)
        dans = page.locator(f'[id="section-{ancre}"]').evaluate(
            "(s) => { const r = s.getBoundingClientRect(), y = innerHeight / 2; return r.top < y && r.bottom > y; }")
        assert dans, f"le défilement est sorti de la section {ancre} : la mesure ne lit plus la section"
        defauts += [f"dans la section : {d}" for d in _acces_lecture(page, cid)]
        defauts += [f"dans la section : {d}" for d in _ouvrir_sommaire(page, cid)]
        assert not defauts, f"{taille[0]}×{taille[1]} :\n- " + "\n- ".join(defauts)
    finally:
        contexte.close()


# ---------------------------------------------------------------------------
# (6) Figures : largeur de lecture et graduations (R-CO-23, C-10)
# ---------------------------------------------------------------------------
CODE_QUI_CHANGE_LES_POLICES = re.compile(r"fontsize|labelsize|tick_params|rcParams|\brc\(|set_fontsize|font_scale")


def _taille_graduations_points() -> float:
    """Taille des graduations en points dans le style du noyau (`noyau_worker.py`), la plus petite des deux axes."""
    source = (RACINE / "mission_data" / "noyau_worker.py").read_text(encoding="utf-8")
    tailles = [float(m.group(1)) for m in re.finditer(r'"[xy]tick\.labelsize":\s*([\d.]+)', source)]
    assert len(tailles) == 2, ("tailles des graduations introuvables dans noyau_worker.py (`\"xtick.labelsize\": N`) : "
                               "la mesure des figures doit être revue avec Testo")
    return min(tailles)


def _dpi_png(chemin) -> float:
    """Résolution d'un PNG (bloc `pHYs`, en pixels par mètre) en points par pouce."""
    octets = chemin.read_bytes()
    i = octets.find(b"pHYs")
    assert i > 0, f"{chemin.name} : pas de bloc pHYs, résolution inconnue"
    x, _, unite = struct.unpack(">IIB", octets[i + 4:i + 13])
    assert unite == 1, f"{chemin.name} : unité pHYs inconnue"
    return x * 0.0254


def graduation_px(points: float, dpi: float, affichee: float, naturelle: float) -> float:
    """Taille à l'écran, en pixels CSS, d'un texte de `points` dans un PNG à `dpi` affiché à `affichee` px."""
    return points * dpi / 72 * affichee / naturelle


def _figures_des_cours() -> dict[str, list[str]]:
    figures = {}
    for f in sorted(oc.SORTIES.glob("*.json")):
        noms = [n for e in json.loads(f.read_text(encoding="utf-8"))["cellules"] for n in (e.get("figures") or [])]
        if noms:
            figures[f.stem] = noms
    return figures


def test_t30_6_calcul_des_graduations_sur_des_cas_types():
    """Témoin de la mesure (6) : 10 pt à 144 dpi font 20 px dans l'image ; affichée à la moitié, 10 px ; réduite à
    430 px pour 1000 px, 8,6 px (sous le seuil) ; et aucun cours ne change la taille des polices de ses figures."""
    assert graduation_px(10, 144, 400, 800) == pytest.approx(10.0)
    assert graduation_px(10, 144, 430, 1000) < GRADUATION_MIN
    figures = _figures_des_cours()
    assert sum(map(len, figures.values())) >= 9, f"figures des cours introuvables : {figures}"
    for cid in figures:
        codes = [c.code for c in lire_cours(cid).cellules]
        assert not [c for c in codes if CODE_QUI_CHANGE_LES_POLICES.search(c)], \
            f"{cid} : une cellule change la taille des polices ; la mesure des graduations doit être revue"


@pytest.mark.parametrize("largeur", (900, 1280))
def test_t30_6_figures_des_cours_largeur_de_lecture_et_graduations_lisibles(jeu, navigateur, largeur):
    """Grapho majeur 6 : chaque figure de chaque cours, en lecture pleine page, occupe au moins 90 % de la colonne de
    lecture et ses graduations font au moins 10 px à l'écran (contrôle étendu des 2 figures jugées à toutes)."""
    from playwright.sync_api import expect

    points = _taille_graduations_points()
    contexte, page = _page(navigateur, largeur, 900)
    defauts = []
    try:
        for cid, noms in _figures_des_cours().items():
            _ouvrir(page, jeu, f"#/cours/{cid}")
            images = page.locator("#app .cours-lecture .sortie-cours .so-figure img")
            expect(images).to_have_count(len(noms))
            for k in range(len(noms)):
                img = images.nth(k)
                img.scroll_into_view_if_needed()
                page.wait_for_function("(e) => e.complete && e.naturalWidth > 0", arg=img.element_handle())
                page.wait_for_timeout(150)
                m = img.evaluate("""(e) => {
                  const c = e.closest('.cours-lecture'), s = getComputedStyle(c);
                  return { affichee: e.getBoundingClientRect().width, naturelle: e.naturalWidth, src: e.getAttribute('src'),
                           colonne: c.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight) };
                }""")
                nom = m["src"].rsplit("/", 1)[-1]
                px = graduation_px(points, _dpi_png(oc.SORTIES / cid / nom), m["affichee"], m["naturelle"])
                if m["affichee"] < PART_LARGEUR * m["colonne"]:
                    defauts.append(f"{cid}/{nom} : {m['affichee']:.0f} px de large pour une colonne de "
                                   f"{m['colonne']:.0f} px (au moins {PART_LARGEUR * m['colonne']:.0f})")
                if px < GRADUATION_MIN:
                    defauts.append(f"{cid}/{nom} : graduations de {px:.2f} px (au moins {GRADUATION_MIN:.0f})")
    finally:
        contexte.close()
    assert not defauts, f"{largeur} px :\n- " + "\n- ".join(defauts)


# ---------------------------------------------------------------------------
# M-G1 : « machine learning » défini dès sa première occurrence (R-CO-07)
# ---------------------------------------------------------------------------
def test_mg1_machine_learning_defini_a_sa_premiere_occurrence_dans_chaque_section():
    """Grapho mineur 8 (M-G1), R-CO-07 : contrôle appliqué à tous les cours, pas seulement à « Préparer les données
    pour un modèle »."""
    lexique = lire_lexique()
    motif = oc.motif_terme("machine learning")
    defauts, vues = [], 0
    for cid in oc.IDS:
        for s in lire_cours(cid).sections:
            t = s.texte()
            m = motif.search(t)
            if not m:
                continue
            vues += 1
            bon = False
            for mq in oc.MARQUE.finditer(t):
                entree = lexique.get(mq.group(1).strip().casefold())
                if entree is None or mq.start() > m.start():
                    continue
                dedans = mq.end() >= m.end()
                definit = motif.search(entree.terme) or motif.search(entree.definition)
                proche = 0 <= m.start() - mq.end() <= PROCHE and "\n" not in t[mq.end():m.start()]
                bon = bon or bool(dedans and motif.search(entree.terme)) or bool(definit and proche)
            if not bon:
                defauts.append(f"{cid}/{s.ancre} : « {t[max(0, m.start() - 30):m.end() + 10]} »")
    assert vues, "« machine learning » n'apparaît plus dans les cours : le contrôle est à revoir"
    assert not defauts, "« machine learning » sans définition à sa première occurrence :\n- " + "\n- ".join(defauts)


# ---------------------------------------------------------------------------
# M-G2 : le repère actif du sommaire suit la section lue
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("taille", ((1280, 720), (1920, 1080)), ids=lambda t: f"{t[0]}x{t[1]}")
def test_mg2_le_sommaire_marque_la_section_lue_apres_un_saut_de_defilement(jeu, navigateur, taille):
    """Grapho mineur 9 (M-G2) : pour chaque section du cours « preparer », un saut de défilement place la ligne de
    lecture (40 % de la fenêtre) dans la section ; le sommaire la marque `aria-current`. Un saut, comme `Page
    suivante` ou la barre de défilement : il fait passer un titre de section par-dessus la bande observée par
    `IntersectionObserver` (cours.js), sans l'y arrêter."""
    from playwright.sync_api import expect

    contexte, page = _page(navigateur, *taille)
    defauts = []
    try:
        _ouvrir(page, jeu, "#/cours/preparer")
        expect(page.locator('#app nav a[href*="/cours/preparer/"]').first).to_be_visible()
        ancres = [s.ancre for s in lire_cours("preparer").sections if s.ancre not in ("intro", "sources")]
        for ancre in ancres:
            lue = page.evaluate("""(ancre) => {
              const s = document.getElementById('section-' + ancre);
              const r = s.getBoundingClientRect(), y0 = scrollY + r.top;
              const cible = y0 + Math.min(r.height * 0.6, Math.max(0, r.height - 10));
              window.scrollTo(0, cible - innerHeight * 0.4);
              return null;
            }""", ancre)
            page.wait_for_timeout(600)
            lue = page.evaluate("""() => {
              const y = innerHeight * 0.4;
              const s = [...document.querySelectorAll('#app .section-cours')].find((x) => {
                const r = x.getBoundingClientRect(); return r.top <= y && r.bottom > y; });
              return s ? s.id.replace(/^section-/, '') : null;
            }""")
            if lue is None:
                continue
            actif = page.locator("#app nav a[aria-current]")
            noms = [actif.nth(i).get_attribute("href") or "" for i in range(actif.count())]
            if not any(h.endswith(f"/{lue}") for h in noms):
                defauts.append(f"ligne de lecture dans « {lue} », sommaire actif : {noms or 'aucun'}")
    finally:
        contexte.close()
    assert not defauts, f"{taille[0]}×{taille[1]} :\n- " + "\n- ".join(defauts)


# ---------------------------------------------------------------------------
# (5) Cours ouvert depuis une mission : ni l'énoncé ni le carnet masqués (R-CO-21)
# ---------------------------------------------------------------------------
RECOUVREMENT = """([panneau, autres]) => {
  const barre = document.getElementById('barre');
  const haut = Math.max(0, barre ? barre.getBoundingClientRect().bottom : 0);
  const larg = document.documentElement.clientWidth, h = innerHeight;
  const p = panneau.getBoundingClientRect();
  const rect = (r) => ({ g: Math.round(r.left), d: Math.round(r.right), h: Math.round(r.top), b: Math.round(r.bottom) });
  const res = { panneau: rect(p), pleine: p.left <= 1 && p.right >= larg - 1 && p.top <= haut + 1 && p.bottom >= h - 1, autres: {} };
  for (const [nom, e] of Object.entries(autres)) {
    if (!e) { res.autres[nom] = { affiche: false }; continue; }
    const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    const affiche = r.width >= 1 && r.height >= 1 && s.display !== 'none' && s.visibility !== 'hidden';
    const lx = Math.min(r.right, p.right, larg) - Math.max(r.left, p.left, 0);
    const ly = Math.min(r.bottom, p.bottom, h) - Math.max(r.top, p.top, haut);
    res.autres[nom] = { affiche, rect: rect(r), chevauche: affiche && lx > 1 && ly > 1, largeur: Math.round(Math.max(0, lx)) };
  }
  return res;
}"""
"""Rectangle du panneau, s'il couvre toute la fenêtre sous la barre, et son chevauchement de l'énoncé et du carnet."""


@pytest.mark.parametrize("taille", ((900, 600), (900, 900)), ids=lambda t: f"{t[0]}x{t[1]}")
def test_t30_5_cours_depuis_la_mission_ne_masque_ni_l_enonce_ni_le_carnet(jeu, navigateur, partie, taille):
    """Grapho majeur 5, R-CO-21 : à 900 px, le cours ouvert par « Cours » d'une fiche de la mission laisse l'énoncé et
    le carnet entiers (rectangles disjoints) OU les remplace par une vue distincte avec un retour visible vers la
    mission, qui rend la mission telle qu'elle était."""
    from playwright.sync_api import expect

    contexte, page = _page(navigateur, *taille)
    try:
        _ouvrir(page, jeu, f"#/p/{partie}/m/{MISSION}")
        attendre_noyau_pret(page, partie)
        page.wait_for_selector(".mission .brief", timeout=DELAI_PARTIE)
        cellules = page.locator(".travail .liste-cellules").first.locator(".cellule")
        expect(cellules.first).to_be_visible()
        n_avant, adresse = cellules.count(), page.url
        page.locator('.brief [data-cours="pd.lecture"]').first.click()
        panneau = page.get_by_role("complementary", name=re.compile(r"^\s*Cours"))
        expect(panneau).to_be_visible()
        page.wait_for_timeout(400)
        m = page.evaluate(RECOUVREMENT, [panneau.element_handle(), {
            "énoncé": page.query_selector(".mission .brief"), "carnet": page.query_selector(".mission .travail")}])
        autres = m["autres"]
        disjoints = all(a["affiche"] and not a["chevauche"] for a in autres.values())
        if disjoints:
            return
        assert m["pleine"], (
            f"{taille[0]}×{taille[1]} : le panneau du cours {m['panneau']} ni ne laisse l'énoncé et le carnet entiers "
            f"ni ne forme une vue distincte (toute la fenêtre sous la barre) : {autres}")
        retour = panneau.get_by_role("button", name=re.compile(r"(retour|revenir).*mission", re.I)).or_(
            panneau.get_by_role("link", name=re.compile(r"(retour|revenir).*mission", re.I)))
        assert retour.count() >= 1, "vue distincte du cours sans bouton ni lien de retour vers la mission"
        raison = retour.first.evaluate(VISIBLE)
        assert raison == "", f"retour vers la mission hors de vue : {raison}"
        retour.first.click()
        expect(panneau).to_be_hidden()
        expect(page.locator(".mission .brief")).to_be_visible()
        assert page.url == adresse, "le retour a changé l'adresse de la mission"
        expect(cellules).to_have_count(n_avant)
    finally:
        contexte.close()


# ---------------------------------------------------------------------------
# Revue du tour 1 (Testo) : comportements nouveaux de R-CO-21 et R-CO-23 mis à jour par Concepto (T30)
# ---------------------------------------------------------------------------
POINT_NEUTRE = """() => {
  const nav = document.querySelector('#app nav.sommaire');
  const larg = document.documentElement.clientWidth;
  for (let y = innerHeight - 30; y > innerHeight / 2; y -= 20) {
    for (const x of [larg - 40, larg - 120, larg - 200]) {
      const e = document.elementFromPoint(x, y);
      if (e && !nav.contains(e)
          && !e.closest('a, button, input, textarea, select, summary, [tabindex], [contenteditable], .cm-editor, img'))
        return { x, y, cible: e.tagName.toLowerCase() + '.' + e.className };
    }
  }
  return null;
}"""
"""Point de la fenêtre hors du sommaire et sur rien d'actif (texte du cours) : un clic n'y fait rien d'autre."""

EST_FOCUS = "(e) => e === document.activeElement"
FOCUS = "() => { const e = document.activeElement; return e ? e.outerHTML.slice(0, 90) : 'rien'; }"


def test_t30_bouton_sections_porte_la_section_lue_et_se_replie(jeu, navigateur):
    """R-CO-23, fenêtre de 900 px ou moins : le bouton « Sections » porte le nom de la section courante et déplie la
    liste (`aria-expanded`) ; elle se replie par un clic hors du sommaire, par `Échap` (le focus revient au bouton)
    et au choix d'une section, dont le titre s'arrête sous la bande et dont le nom passe sur le bouton."""
    from playwright.sync_api import expect

    cid, ancre = LECTURE
    sections = lire_cours(cid).sections
    i = next(k for k, s in enumerate(sections) if s.ancre == ancre)
    autre = sections[i + 1]
    contexte, page = _page(navigateur, 900, 700)
    try:
        _ouvrir(page, jeu, f"#/cours/{cid}/{ancre}")
        bouton = page.locator("#app nav button").filter(has_text=re.compile("sections", re.I))
        expect(bouton).to_have_count(1)
        expect(bouton).to_be_visible()
        liens = page.locator(f'#app nav a[href*="/cours/{cid}/"]')

        def vus() -> int:
            return sum(liens.nth(k).evaluate(VISIBLE) == "" for k in range(liens.count()))

        def replie(quand: str) -> None:
            page.wait_for_timeout(200)
            assert bouton.get_attribute("aria-expanded") == "false", f"{quand} : aria-expanded n'est pas « false »"
            assert vus() == 0, f"{quand} : {vus()} lien(s) de section encore visible(s)"

        def deplier() -> None:
            bouton.click()
            page.wait_for_timeout(200)
            assert bouton.get_attribute("aria-expanded") == "true", "bouton activé : aria-expanded n'est pas « true »"
            assert vus() >= 2, f"bouton activé : {vus()} lien(s) de section visible(s), la liste ne se déplie pas"

        assert oc.normaliser(sections[i].titre) in oc.normaliser(bouton.inner_text()), \
            f"à l'arrivée sur « {sections[i].titre} », le bouton porte « {bouton.inner_text()} »"
        replie("à l'arrivée")

        deplier()
        point = page.evaluate(POINT_NEUTRE)
        assert point, "témoin : aucun point neutre hors du sommaire pour le clic"
        page.mouse.click(point["x"], point["y"])
        replie(f"clic hors du sommaire (sur {point['cible']})")

        deplier()
        page.keyboard.press("Escape")
        replie("Échap")
        assert bouton.evaluate(EST_FOCUS), f"après Échap, le focus est sur {page.evaluate(FOCUS)}, pas sur le bouton"

        deplier()
        page.locator(f'#app nav a[href$="/cours/{cid}/{autre.ancre}"]').click()
        replie(f"choix de « {autre.titre} »")
        page.wait_for_timeout(300)
        assert page.url.endswith(f"/cours/{cid}/{autre.ancre}"), f"adresse après le choix : {page.url}"
        actifs = page.locator("#app nav a[aria-current]")
        assert [actifs.nth(k).get_attribute("href").rsplit("/", 1)[-1] for k in range(actifs.count())] == [autre.ancre]
        assert oc.normaliser(autre.titre) in oc.normaliser(bouton.inner_text()), \
            f"après le choix de « {autre.titre} », le bouton porte « {bouton.inner_text()} »"
        titre = page.locator(f'[id="section-{autre.ancre}"] > h2')
        bas_bande = page.locator("#app nav.sommaire").evaluate("(n) => n.getBoundingClientRect().bottom")
        haut_titre = titre.evaluate("(h) => h.getBoundingClientRect().top")
        assert haut_titre >= bas_bande - 1, f"titre atteint à {haut_titre:.0f} px, sous la bande qui finit à {bas_bande:.0f}"
        raison = titre.evaluate(VISIBLE)
        assert raison == "", f"titre de « {autre.titre} » atteint par le sommaire : {raison}"
    finally:
        contexte.close()


@pytest.mark.parametrize("largeur, vue_distincte", ((960, True), (961, False)), ids=("960px", "961px"))
def test_t30_panneau_du_cours_forme_selon_la_largeur_et_focus_rendu(jeu, navigateur, partie, largeur, vue_distincte):
    """R-CO-21 : jusqu'à 960 px, vue distincte sous la barre avec « ← Retour à la mission » et sans croix ; au-delà,
    panneau latéral avec la croix et sans retour. Deux fermetures par largeur (retour ou croix, puis `Échap`) : le
    focus revient au bouton « Cours » qui a ouvert le cours (ouvert au clavier), adresse et cellules intactes."""
    from playwright.sync_api import expect

    contexte, page = _page(navigateur, largeur, 700)
    try:
        _ouvrir(page, jeu, f"#/p/{partie}/m/{MISSION}")
        attendre_noyau_pret(page, partie)
        page.wait_for_selector(".mission .brief", timeout=DELAI_PARTIE)
        cellules = page.locator(".travail .liste-cellules").first.locator(".cellule")
        expect(cellules.first).to_be_visible()
        n_avant, adresse = cellules.count(), page.url
        ouvrant = page.locator('.brief [data-cours="pd.lecture"]').first
        panneau = page.get_by_role("complementary", name=re.compile(r"^\s*Cours"))
        croix = panneau.get_by_role("button", name="Fermer le cours")
        retour = panneau.get_by_role("button", name=re.compile(r"retour.*mission", re.I))
        for fermeture in ("retour" if vue_distincte else "croix", "Échap"):
            ouvrant.focus()
            page.keyboard.press("Enter")
            expect(panneau).to_be_visible()
            page.wait_for_timeout(300)
            forme = page.evaluate(RECOUVREMENT, [panneau.element_handle(), {}])
            if vue_distincte:
                assert forme["pleine"], f"{largeur} px : le panneau {forme['panneau']} n'occupe pas la fenêtre sous la barre"
                expect(retour).to_be_visible()
                expect(croix).to_be_hidden()
            else:
                assert not forme["pleine"], f"{largeur} px : le panneau occupe toute la fenêtre au lieu de la colonne"
                expect(croix).to_be_visible()
                expect(retour).to_be_hidden()
            if fermeture == "Échap":
                page.keyboard.press("Escape")
            else:
                (retour if fermeture == "retour" else croix).click()
            expect(panneau).to_be_hidden()
            assert ouvrant.evaluate(EST_FOCUS), \
                f"{largeur} px, fermeture par {fermeture} : focus sur {page.evaluate(FOCUS)}, pas sur le bouton « Cours »"
            assert page.url == adresse, f"{largeur} px, fermeture par {fermeture} : adresse changée ({page.url})"
            expect(cellules).to_have_count(n_avant)
    finally:
        contexte.close()


LUE = """() => {
  const y = innerHeight * 0.4;
  const s = [...document.querySelectorAll('#app .section-cours')].find((x) => {
    const r = x.getBoundingClientRect(); return r.top <= y && r.bottom > y; });
  return s ? s.id.replace(/^section-/, '') : null;
}"""
"""Section que traverse la ligne de lecture (40 % de la fenêtre), ou null."""


def _actifs(page) -> list[str]:
    actifs = page.locator("#app nav a[aria-current]")
    return [actifs.nth(k).get_attribute("href").rsplit("/", 1)[-1] for k in range(actifs.count())]


def test_t30_repere_ligne_a_40_pourcent_et_section_designee_tant_que_rien_ne_defile(jeu, navigateur):
    """R-CO-23 : (a) la section courante change quand son haut passe la ligne de 40 % de la fenêtre (20 px de part
    et d'autre : section précédente, puis elle) ; (b) la dernière section, trop courte pour que la ligne la traverse,
    reste marquée quand on y arrive par l'adresse ou par le sommaire, jusqu'au premier défilement."""
    cid = "preparer"
    sections = lire_cours(cid).sections
    derniere = sections[-1].ancre
    contexte, page = _page(navigateur, 1280, 720)
    defauts = []
    try:
        _ouvrir(page, jeu, f"#/cours/{cid}/{derniere}")
        lue = page.evaluate(LUE)
        assert lue != derniere, f"témoin : la ligne de lecture traverse « {derniere} » à l'arrivée, le cas (b) ne prouve rien"
        if _actifs(page) != [derniere]:
            defauts.append(f"arrivée par l'adresse sur « {derniere} » : sommaire actif {_actifs(page)}")

        for k in (2, 3, 4):
            s, avant = sections[k], sections[k - 1]
            for decalage, attendue in ((20, avant.ancre), (-20, s.ancre)):
                page.evaluate("""([a, d]) => { const r = document.getElementById('section-' + a).getBoundingClientRect();
                  scrollTo(0, scrollY + r.top - (innerHeight * 0.4 + d)); }""", [s.ancre, decalage])
                page.wait_for_timeout(300)
                if _actifs(page) != [attendue]:
                    defauts.append(f"haut de « {s.ancre} » à {decalage:+d} px de la ligne de 40 % : sommaire actif "
                                   f"{_actifs(page)}, attendu [{attendue}]")

        page.locator(f'#app nav a[href$="/cours/{cid}/{derniere}"]').click()
        page.wait_for_timeout(400)
        if _actifs(page) != [derniere]:
            defauts.append(f"choix de « {derniere} » dans le sommaire : sommaire actif {_actifs(page)}")
        page.mouse.move(640, 500)
        page.mouse.wheel(0, -200)
        page.wait_for_timeout(400)
        lue = page.evaluate(LUE)
        if _actifs(page) != [lue]:
            defauts.append(f"premier défilement après le choix : ligne dans « {lue} », sommaire actif {_actifs(page)}")
    finally:
        contexte.close()
    assert not defauts, "\n- " + "\n- ".join(defauts)


HAUTEUR_LIMITE = 0.80
"""Part de la hauteur utile au moins occupée par une figure qui ne prend pas la largeur de la colonne (bornée par la
hauteur de la fenêtre, R-CO-23)."""


@pytest.mark.parametrize("taille", ((1280, 720), (900, 600)), ids=lambda t: f"{t[0]}x{t[1]}")
def test_t30_figures_des_cours_tiennent_dans_la_hauteur_utile(jeu, navigateur, taille):
    """R-CO-23, C-10 : en fenêtre basse, chaque figure de chaque cours tient en entier dans la hauteur utile (fenêtre
    moins la barre du haut et, jusqu'à 900 px, la bande du sommaire), sans dépasser sa largeur naturelle ; elle prend
    la largeur de la colonne (90 %) sauf si la hauteur la borne (alors au moins 80 % de la hauteur utile), et ses
    graduations restent d'au moins 10 px."""
    from playwright.sync_api import expect

    points = _taille_graduations_points()
    contexte, page = _page(navigateur, *taille)
    defauts, bornees = [], 0
    try:
        for cid, noms in _figures_des_cours().items():
            _ouvrir(page, jeu, f"#/cours/{cid}")
            images = page.locator("#app .cours-lecture .sortie-cours .so-figure img")
            expect(images).to_have_count(len(noms))
            for k in range(len(noms)):
                img = images.nth(k)
                img.scroll_into_view_if_needed()
                page.wait_for_function("(e) => e.complete && e.naturalWidth > 0", arg=img.element_handle())
                page.wait_for_timeout(150)
                m = img.evaluate("""(e) => {
                  const c = e.closest('.cours-lecture'), s = getComputedStyle(c), r = e.getBoundingClientRect();
                  const barre = document.getElementById('barre'), nav = document.querySelector('#app nav.sommaire');
                  const bande = matchMedia('(max-width: 900px)').matches && nav ? nav.offsetHeight : 0;
                  return { affichee: r.width, haute: r.height, naturelle: e.naturalWidth, src: e.getAttribute('src'),
                           utile: innerHeight - (barre ? barre.offsetHeight : 0) - bande,
                           colonne: c.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight) };
                }""")
                nom = f"{cid}/{m['src'].rsplit('/', 1)[-1]}"
                if m["affichee"] > m["naturelle"] + 1:
                    defauts.append(f"{nom} : agrandie à {m['affichee']:.0f} px pour {m['naturelle']} px naturels")
                if m["haute"] > m["utile"] + 1:
                    defauts.append(f"{nom} : {m['haute']:.0f} px de haut pour {m['utile']:.0f} px de hauteur utile")
                large = m["affichee"] >= PART_LARGEUR * min(m["colonne"], m["naturelle"])
                bornee = m["haute"] >= HAUTEUR_LIMITE * m["utile"]
                bornees += bornee and not large
                if not (large or bornee):
                    defauts.append(f"{nom} : {m['affichee']:.0f} × {m['haute']:.0f} px, ni la largeur de la colonne "
                                   f"({m['colonne']:.0f}) ni la hauteur utile ({m['utile']:.0f})")
                px = graduation_px(points, _dpi_png(oc.SORTIES / nom), m["affichee"], m["naturelle"])
                if px < GRADUATION_MIN:
                    defauts.append(f"{nom} : graduations de {px:.2f} px (au moins {GRADUATION_MIN:.0f})")
    finally:
        contexte.close()
    assert not defauts, f"{taille[0]}×{taille[1]} :\n- " + "\n- ".join(defauts)
    if taille[1] <= 600:
        assert bornees, "témoin : aucune figure bornée par la hauteur à 600 px de haut, la borne n'est pas exercée"
