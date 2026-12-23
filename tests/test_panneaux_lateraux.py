"""T25 : sur chaque écran à colonne latérale, tout bloc de la colonne est atteignable par défilement.

Constat de Fef (2026-12-22, page des missions) : le panneau de droite `.lateral` (campagne.js, style.css `.lateral`)
est collant (`position: sticky`) et plus haut que la fenêtre ; « Compétences » et « Comment jouer » ne se lisent
jamais en entier. Périmètre élargi par Fef : vérifier tous les écrans, à toutes les hauteurs de fenêtre.

Le panneau est atteignable en fin de page (un panneau collant s'arrête au bas de sa grille), mais seulement après
avoir fait défiler toute la colonne principale (5 976 px de page à 1280×720 sur une partie neuve, mesure du
2026-12-23) : c'est ce que Fef a vu.

Contrat fixé par ces tests, pour chaque écran et chaque taille de fenêtre :
- chaque enfant direct d'un panneau latéral (carte, titre, bouton, lien du sommaire…) se lit en entier à une
  position de défilement au moins : la page défile de haut en bas, et chaque zone défilante qui contient le panneau
  (ou le panneau lui-même) défile aussi ; à chaque position, la partie visible d'un bloc est celle qui est dans la
  fenêtre, sous la barre du haut (collante) et dans chaque ancêtre qui coupe son contenu (`overflow` autre que
  `visible` ; seul un ancêtre `auto` ou `scroll` défile) ; un bloc jamais lu en entier est « inatteignable » ;
- le panneau ne fait pas défiler plus loin qu'une page ordinaire : un bloc se lit en entier au plus tard quand la
  page a défilé de (bas du bloc à l'ouverture − hauteur de la fenêtre), à un pas de mesure près ; sinon il est
  « tardif » (le joueur doit parcourir toute la colonne principale pour le lire). Un panneau qui tient dans la
  fenêtre, qui défile avec la page ou qui défile lui-même passe ; un panneau collant plus haut que la fenêtre,
  non ;
- les panneaux collés par `collerSansCouper` (`PANNEAUX_SANS_DEFILEMENT`) n'ont pas leur propre barre de défilement :
  le joueur fait défiler la page, rien d'autre (critère de rendu de Piloto, revue T25) ; aucune zone qu'ils contiennent
  ne défile non plus en elle-même (`overflow` `auto` ou `scroll` avec un contenu plus haut qu'elle) : T29, majeur 3 de
  Grapho (`graphisme/jugements/2026-12-23-panneaux-et-cours.md`), liste `.liste-guide` du guide des erreurs bornée à
  60vh avec sa propre barre, à toutes les tailles.

Écrans à colonne latérale (relevé de style.css et des routes de app.js, revue T25 du 2026-12-23) :
- lettre du client avant le cadrage `#/lettre` et relue depuis la partie `#/p/<pid>/lettre` : `.cote` (collant) ;
- cadrage `#/cadrage`, cible choisie : `.panneau-cible` (collant au-delà de 1050 px) ;
- page des missions `#/p/<pid>` : `.lateral` (collant au-delà de 1050 px) ;
- guide des erreurs `#/guide-erreurs` : liste de recherche `.guide > aside` (collante au-delà de 850 px) ;
- page d'un cours, dans la partie `#/p/<pid>/cours/<id>` et hors partie `#/cours/<id>` : `.sommaire` (collant,
  hauteur bornée, défilant) ;
- mission `#/p/<pid>/m/<mid>` : consignes `.brief`, variables `.variables`, panneau du cours `.panneau-cours`
  (colonnes défilantes de la grille, panneau fixe).
Les autres écrans (accueil, introduction, fiche, ordre de mission, données, compétences, épilogue, bibliothèque des
cours, lexique, aide du bac à sable) n'ont pas de colonne latérale collante ni fixe : la page défile normalement.

Tailles : 900×600, 1280×600, 1280×720, 1920×1080 (demande de Piloto, plus 1280×600, où les panneaux sont collants
et la fenêtre la plus basse). Jeu lancé comme par `lancer.bat`, Edge du système sans fenêtre (même lancement que
test_barre_haut).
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
"""Création d'une partie, analyse du cadrage sans cache, ou page de mission (la route attend le noyau, déjà démarré
par la fixture)."""
TAILLES = ((900, 600), (1280, 600), (1280, 720), (1920, 1080))
TOLERANCE = 2
"""Pixels d'un bloc qui peuvent ne jamais être vus (arrondis des positions)."""
PAS = 30
"""Pas de défilement de la mesure, en pixels."""
MISSION = "s1.charger"
COURS = "preparer"
"""Cours au sommaire le plus long parmi ceux des premières missions."""

MESURE = """(selecteur) => {
  const panneaux = [...document.querySelectorAll(selecteur)].filter((p) => {
    const s = getComputedStyle(p);
    return !p.hidden && s.display !== 'none' && s.visibility !== 'hidden' && p.getBoundingClientRect().height > 0;
  });
  if (!panneaux.length) return { absent: true };
  const page = document.scrollingElement;
  const barre = document.getElementById('barre');
  const coupe = (s) => s.overflowY !== 'visible';
  const defile = (s) => /(auto|scroll)/.test(s.overflowY);  // le joueur ne fait pas défiler un `overflow: hidden`
  const defilants = new Set();
  for (const p of panneaux) {
    for (let x = p; x && x !== document.body && x !== document.documentElement; x = x.parentElement) {
      if (defile(getComputedStyle(x)) && x.scrollHeight > x.clientHeight + 1) defilants.add(x);
    }
  }
  page.scrollTop = 0;  // la préparation de l'écran (clic) a pu faire défiler : la mesure part du haut
  for (const d of defilants) d.scrollTop = 0;
  const blocs = [];
  for (const p of panneaux) {
    for (const b of p.children) {
      const s = getComputedStyle(b);
      if (b.hidden || s.display === 'none' || s.visibility === 'hidden' || b.getBoundingClientRect().height < 1) continue;
      const texte = (b.innerText || b.textContent || b.tagName).trim().replace(/\\s+/g, ' ').slice(0, 40);
      // Bas du bloc à l'ouverture (page et zones défilantes en haut) : il suffit d'une page ordinaire défilée de
      // `bas0 - hauteur de la fenêtre` pour le lire en entier.
      blocs.push({ b, nom: texte || b.className || b.tagName, vus: [], bas0: b.getBoundingClientRect().bottom, atteint: null });
    }
  }
  const visible = (b) => {
    let haut = Math.max(0, barre ? barre.getBoundingClientRect().bottom : 0);
    let bas = window.innerHeight;
    for (let x = b.parentElement; x && x !== document.body && x !== document.documentElement; x = x.parentElement) {
      if (coupe(getComputedStyle(x))) { const r = x.getBoundingClientRect(); haut = Math.max(haut, r.top); bas = Math.min(bas, r.bottom); }
    }
    return [haut, bas];
  };
  const jamaisVus = (o) => {
    o.vus.sort((a, b) => a[0] - b[0]);
    let couvert = 0, bout = 0;
    for (const [a, b] of o.vus) { if (b <= bout) continue; couvert += b - Math.max(a, bout); bout = b; }
    return Math.round(o.b.getBoundingClientRect().height - couvert);
  };
  const relever = (y) => {
    for (const o of blocs) {
      if (o.atteint !== null) continue;
      const r = o.b.getBoundingClientRect();
      const [haut, bas] = visible(o.b);
      const debut = Math.max(r.top, haut) - r.top, fin = Math.min(r.bottom, bas) - r.top;
      if (fin > debut) o.vus.push([debut, fin]);
      if (jamaisVus(o) <= TOLERANCE_PX) o.atteint = y;
    }
  };
  const positions = (max) => { const l = []; for (let y = 0; y < max; y += PAS) l.push(y); l.push(max); return l; };
  const maxPage = page.scrollHeight - page.clientHeight;
  for (const y of positions(Math.max(0, maxPage))) {
    page.scrollTop = y;
    relever(y);
    for (const d of defilants) {
      for (const t of positions(d.scrollHeight - d.clientHeight)) { d.scrollTop = t; relever(y); }
      d.scrollTop = 0;
    }
  }
  page.scrollTop = 0;
  const inatteignables = [], tardifs = [];
  for (const o of blocs) {
    const attendu = Math.max(0, Math.round(o.bas0 - window.innerHeight));
    if (o.atteint === null) {
      inatteignables.push(`${o.nom} (${jamaisVus(o)} px sur ${Math.round(o.b.getBoundingClientRect().height)} jamais visibles)`);
    } else if (o.atteint > attendu + PAS + TOLERANCE_PX) {
      tardifs.push(`${o.nom} (lu en entier après ${o.atteint} px de défilement ; ${attendu} px dans une page ordinaire)`);
    }
  }
  const p0 = panneaux[0];
  return {
    absent: false, blocs: blocs.length, inatteignables, tardifs,
    defileLuiMeme: panneaux.some((p) => getComputedStyle(p).overflowY !== 'visible'),
    // T29 : zones contenues dans le panneau qui défilent en elles-mêmes (liste bornée du guide…) : seconde barre.
    barresInternes: panneaux.flatMap((p) => [...p.querySelectorAll('*')]).filter((x) => /(auto|scroll)/.test(getComputedStyle(x).overflowY)
      && x.scrollHeight > x.clientHeight + 1 && x.getBoundingClientRect().height >= 1)
      .map((x) => x.tagName.toLowerCase() + (x.classList.length ? '.' + [...x.classList].join('.') : '')),
    position: getComputedStyle(p0).position,
    hauteurPanneau: Math.round(p0.getBoundingClientRect().height), fenetre: window.innerHeight,
  };
}""".replace("TOLERANCE_PX", str(TOLERANCE)).replace("PAS", str(PAS))
"""Rend, pour les panneaux désignés par `selecteur`, les blocs (enfants directs) jamais lus en entier et ceux qui ne
se lisent qu'après avoir parcouru toute la colonne principale."""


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
    """Partie créée une fois sur un dossier d'exemple (parcours de test_barre_haut), en relevant au passage les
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
        expect(page.locator("#lancer")).to_be_enabled()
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
        return {"pid": pid, "lettre": lettre, "cadrage": adresse_cadrage}
    finally:
        contexte.close()


def _ouvrir_cours_dans_la_mission(page) -> None:
    """Ouvre le panneau du cours depuis la première fiche « Cours ↗ » des consignes de la mission."""
    page.locator(".brief [data-cours]").first.click()
    page.wait_for_selector(".panneau-cours .corps-panneau h1")


GUIDE = ".guide-erreurs .guide > aside"
"""Liste de recherche du guide des erreurs (guide.js)."""

ECRANS = {
    # nom : (fragment d'adresse, attente de l'écran, panneaux mesurés, délai, préparation après affichage)
    "lettre": (lambda p: p["lettre"], ".courrier-page .cote", (".cote",), DELAI, None),
    "cadrage": (lambda p: p["cadrage"], ".panneau-cible #lancer", (".panneau-cible",), DELAI_PARTIE, None),
    "missions": (lambda p: f"#/p/{p['pid']}", ".campagne .lateral", (".lateral",), DELAI, None),
    "lettre-partie": (lambda p: f"#/p/{p['pid']}/lettre", ".courrier-page .cote", (".cote",), DELAI, None),
    "guide-erreurs": (lambda p: "#/guide-erreurs", f"{GUIDE} .liste-guide a", (GUIDE,), DELAI, None),
    "cours": (lambda p: f"#/p/{p['pid']}/cours/{COURS}", ".sommaire a", (".sommaire",), DELAI, None),
    "cours-hors-partie": (lambda p: f"#/cours/{COURS}", ".sommaire a", (".sommaire",), DELAI, None),
    "mission": (lambda p: f"#/p/{p['pid']}/m/{MISSION}", ".mission .brief", (".brief", ".variables", ".panneau-cours .corps-panneau"),
                DELAI_PARTIE, _ouvrir_cours_dans_la_mission),
}
HORS_PARTIE = {"guide-erreurs", "cours-hors-partie"}
"""Écrans ouverts sans partie : la partie (création longue, noyau) ne leur sert pas."""
PANNEAUX_SANS_DEFILEMENT = {".cote", ".panneau-cible", ".lateral", GUIDE}
"""Panneaux collés par `collerSansCouper` (outils.js) : ils défilent avec la page, jamais en eux-mêmes."""


@pytest.mark.parametrize("taille", TAILLES, ids=lambda t: f"{t[0]}x{t[1]}")
@pytest.mark.parametrize("ecran", sorted(ECRANS))
def test_t25_chaque_bloc_du_panneau_lateral_est_atteignable(request, jeu, navigateur, ecran, taille):
    """T25 : aucun bloc d'un panneau latéral n'est coupé (colonne sans défilement) ni repoussé en fin de page (panneau
    collant plus haut que la fenêtre) : chacun se lit en entier au plus tard là où une page ordinaire le montrerait.
    Un panneau de `PANNEAUX_SANS_DEFILEMENT` n'a pas sa propre barre de défilement."""
    fragment, attente, panneaux, delai, preparer = ECRANS[ecran]
    partie = None if ecran in HORS_PARTIE else request.getfixturevalue("partie")
    largeur, hauteur = taille
    contexte, page = _nouvelle_page(navigateur, largeur, hauteur)
    try:
        # Panneau des variables ouvert (préférence du joueur gardée par la page de mission).
        page.add_init_script("localStorage.setItem('variables', '1')")
        page.goto(jeu)
        page.wait_for_load_state("networkidle")
        page.goto(page.url.split("#")[0] + fragment(partie))  # adresse sans le secret, déjà échangé
        page.wait_for_selector(attente, timeout=delai)
        page.wait_for_load_state("networkidle")
        if preparer:
            preparer(page)
        for selecteur in panneaux:
            m = page.evaluate(MESURE, selecteur)
            if m["absent"] and selecteur == ".variables" and largeur <= 1050:
                continue  # masquées par choix sous 1050 px (style.css, `@media (max-width: 1050px)`)
            assert not m["absent"], f"{ecran} {largeur}×{hauteur} : panneau {selecteur} absent"
            assert m["blocs"], f"{ecran} {largeur}×{hauteur} : panneau {selecteur} sans bloc mesurable"
            assert not m["inatteignables"] and not m["tardifs"], (
                f"{ecran} {largeur}×{hauteur} : {selecteur} ({m['position']}, {m['hauteurPanneau']} px pour une "
                f"fenêtre de {m['fenetre']} px), blocs jamais lus en entier : {m['inatteignables']} ; "
                f"lus seulement en fin de colonne : {m['tardifs']}")
            if selecteur in PANNEAUX_SANS_DEFILEMENT:
                assert not m["defileLuiMeme"], (
                    f"{ecran} {largeur}×{hauteur} : {selecteur} coupe ou fait défiler son contenu (overflow) : "
                    "seconde barre de défilement")
                assert not m["barresInternes"], (
                    f"{ecran} {largeur}×{hauteur} : {selecteur} contient une zone qui défile en elle-même "
                    f"({m['barresInternes']}) : seconde barre de défilement (T29, majeur 3 de Grapho)")
    finally:
        contexte.close()


def test_t25_la_mesure_trouve_un_bloc_coupe(jeu, navigateur):
    """Témoin de la mesure : un bloc coupé par une colonne `overflow: hidden` est « inatteignable » ; un panneau
    collant plus haut que la fenêtre à côté d'une colonne longue rend son dernier bloc « tardif » ; rendus ordinaires,
    ni l'un ni l'autre n'est signalé. Sans ce témoin, un test vert pourrait venir d'une mesure qui ne voit rien."""
    contexte, page = _nouvelle_page(navigateur, 1280, 600)
    try:
        page.goto(jeu)
        page.wait_for_load_state("networkidle")
        page.evaluate("""() => {
          document.getElementById('app').innerHTML = `<div class="page"><div style="display:grid;grid-template-columns:1fr 300px;align-items:start;height:500px;overflow:hidden">
            <div>court</div><aside class="temoin" style="position:sticky;top:72px">
              <div style="height:300px">haut</div><div style="height:300px">bas</div></aside></div></div>`;
        }""")
        m = page.evaluate(MESURE, ".temoin")
        assert m["blocs"] == 2
        assert len(m["inatteignables"]) == 1 and m["inatteignables"][0].startswith("bas"), m
        page.evaluate("() => { const g = document.querySelector('.temoin').parentElement; g.style.height = 'auto'; g.style.overflow = 'visible'; }")
        m = page.evaluate(MESURE, ".temoin")
        assert not m["inatteignables"] and not m["tardifs"], m
        # Constat de Fef : panneau collant plus haut que la fenêtre, à côté d'une colonne longue : « bas » ne se lit
        # qu'en fin de page ; le même panneau qui défile avec la page passe.
        page.evaluate("() => { document.querySelector('.temoin').parentElement.firstElementChild.style.height = '4000px'; }")
        m = page.evaluate(MESURE, ".temoin")
        assert not m["inatteignables"] and len(m["tardifs"]) == 1 and m["tardifs"][0].startswith("bas"), m
        page.evaluate("() => { document.querySelector('.temoin').style.position = 'static'; }")
        m = page.evaluate(MESURE, ".temoin")
        assert not m["inatteignables"] and not m["tardifs"], m
        assert not m["barresInternes"], m
        # T29 : une liste bornée dans le panneau, plus courte que son contenu, défile en elle-même (`.liste-guide`).
        page.evaluate("""() => { const b = document.querySelector('.temoin').lastElementChild;
          b.style.cssText = 'height:auto;max-height:100px;overflow:auto'; b.innerHTML = '<div style="height:400px">liste</div>'; }""")
        m = page.evaluate(MESURE, ".temoin")
        assert m["barresInternes"] == ["div"] and not m["defileLuiMeme"], m
        page.evaluate("() => { document.querySelector('.temoin').lastElementChild.style.maxHeight = 'none'; }")
        m = page.evaluate(MESURE, ".temoin")
        assert not m["barresInternes"], m
    finally:
        contexte.close()
