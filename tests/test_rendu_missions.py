"""T29 : page des missions, règles du jeu à portée et missions indisponibles lisibles.

Défauts jugés par Grapho (`graphisme/jugements/2026-12-23-panneaux-et-cours.md`, majeurs 1 et 2) :
- à 900×600, « Comment jouer » et le barème ne se lisent qu'après ~6 520 px de défilement : le joueur peut ouvrir
  la première mission sans avoir vu les règles ;
- la mission indisponible « La matrice de confusion » et sa raison sont blanchies (`.tuile.indispo { opacity: .45 }`,
  raison en `.muet`) ; C-03 (`docs/criteres-comprehension.md`) exige « pourquoi une mission est grisée : raison en
  clair ».

Contrat fixé par ces tests (la forme reste au choix de Codo, jugée ensuite sur captures), à 900×600, 1280×600,
1280×720 et 1920×1080 :
- règles à portée (C-03, majeur 1 de Grapho) : un bloc qui contient un titre « Comment jouer » et la phrase du barème
  (`recit.bareme`, la même que l'API : points de départ, coût d'un indice et d'un essai raté) se lit en entier après
  **au plus une hauteur de fenêtre de défilement**, c'est-à-dire dans les deux premiers écrans de la page. Le détail
  peut rester plus bas ; un titre dont le barème est replié ou caché ne compte pas ;
- missions indisponibles (C-03, majeur 2 de Grapho), pour **chacune** des missions indisponibles du dossier (dont
  « La matrice de confusion ») : la tuile montre son titre et sa raison en texte (pas seulement en infobulle), avec un
  contraste d'au moins 4,5:1 (WCAG AA, texte courant) mesuré sur les styles calculés, opacités et fonds
  semi-transparents des ancêtres compris ; l'indisponibilité se signale autrement que par un texte blanchi : fond ou
  contour différent d'une tuile jouable, ou libellé « indisponible » lisible (4,5:1).

Fichier : l'exemple de la Mutuelle Horizon Santé (régression, sans colonne de dates : `s2` matrice de confusion et
missions de séries temporelles indisponibles). Jeu lancé comme par `lancer.bat`, Edge du système sans fenêtre (même
lancement que `test_panneaux_lateraux`). La partie est créée une fois ; aucun noyau n'est démarré.
"""
from __future__ import annotations

import importlib.util
import os
import re
from pathlib import Path

import pytest

from mission_data import recit
from mission_data.partie import COUT_ESSAI, COUT_INDICE, PLANCHER, POINTS_BASE

RACINE = Path(__file__).resolve().parents[1]
DELAI = 15_000
"""Millisecondes laissées à un écran pour apparaître."""
DELAI_PARTIE = 90_000
"""Création d'une partie : contexte et export abîmé construits par le serveur."""
TAILLES = ((900, 600), (1280, 600), (1280, 720), (1920, 1080))
CONTRASTE_MIN = 4.5
"""WCAG 2.1 AA, texte de taille courante (titre de tuile 14,5 px, raison 12 px)."""
MATRICE = "La matrice de confusion"
"""Mission indisponible relevée par Grapho sur ce dossier (réservée à la classification)."""
BAREME = recit.bareme(POINTS_BASE, COUT_INDICE, COUT_ESSAI, PLANCHER)
"""Phrase du barème affichée par le jeu (`partie.py` → `recit.bareme`), sans chiffre écrit en dur ici."""

MISSIONS = """async (pid) => {
  const jeton = localStorage.getItem('mission_data_jeton');
  const entetes = { 'X-Mission-Data': '1' };
  if (jeton) entetes['X-Mission-Jeton'] = jeton;
  const c = await (await fetch(`/api/parties/${pid}`, { headers: entetes })).json();
  return c.chapitres.flatMap((ch) => ch.missions).map((m) => ({
    id: m.id, titre: m.titre, disponible: m.disponible, raison: m.raison || '', jury: m.demandeur === 'jury', statut: m.statut }));
}"""
"""Missions de la partie, lues dans l'API que lit la page (`campagne.js`)."""

AIDE = """(bareme) => {
  const norme = (t) => (t || '').replace(/\\s+/g, ' ').trim();
  const vu = (x) => x.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && x.getBoundingClientRect().height >= 1;
  const page = document.scrollingElement;
  const barre = document.getElementById('barre');
  const H = window.innerHeight;
  const cible = norme(bareme);
  // Éléments les plus profonds qui portent toute la phrase du barème, et titres « Comment jouer », visibles.
  const baremes = [...document.body.querySelectorAll('*')].filter((x) => norme(x.textContent).includes(cible)
    && ![...x.children].some((y) => norme(y.textContent).includes(cible))).filter(vu);
  const titres = [...document.body.querySelectorAll('h1,h2,h3,h4,h5,h6,summary,[role=heading]')]
    .filter((x) => /^comment jouer/i.test(norme(x.textContent)) && vu(x));
  const blocs = new Set();
  for (const t of titres) for (const b of baremes) { let a = t; while (a && !a.contains(b)) a = a.parentElement; if (a) blocs.add(a); }
  const luEnEntier = (b) => {
    const r = b.getBoundingClientRect();
    let haut = Math.max(0, barre ? barre.getBoundingClientRect().bottom : 0), bas = H;
    for (let x = b.parentElement; x && x !== document.body && x !== document.documentElement; x = x.parentElement) {
      if (getComputedStyle(x).overflowY !== 'visible') { const c = x.getBoundingClientRect(); haut = Math.max(haut, c.top); bas = Math.min(bas, c.bottom); }
    }
    return r.top >= haut - 2 && r.bottom <= bas + 2;
  };
  const max = Math.max(0, page.scrollHeight - page.clientHeight);
  const releves = [];
  for (const b of blocs) {
    let lu = null;
    for (let y = 0; y <= max + 9; y += 10) { page.scrollTop = Math.min(y, max); if (luEnEntier(b)) { lu = Math.min(y, max); break; } }
    page.scrollTop = 0;
    releves.push({ nom: b.tagName.toLowerCase() + (b.classList.length ? '.' + [...b.classList].join('.') : ''),
      hauteur: Math.round(b.getBoundingClientRect().height), lu });
  }
  page.scrollTop = 0;
  const lus = releves.filter((r) => r.lu !== null).map((r) => r.lu);
  return { titres: titres.length, baremes: baremes.length, releves, premier: lus.length ? Math.min(...lus) : null,
    fenetre: H, page: page.scrollHeight };
}"""
"""Défilement de page (px) après lequel un bloc « Comment jouer » + barème se lit en entier pour la première fois
(`premier`, null s'il ne se lit jamais en entier), et le relevé de chaque bloc candidat."""

CONTRASTE = """(el) => {
  const lire = (c) => {
    let m = c.match(/^rgba?\\(([^)]+)\\)$/);
    if (m) { const v = m[1].split(/[\\s,\\/]+/).filter(Boolean).map(Number); return [v[0], v[1], v[2], v.length > 3 ? v[3] : 1]; }
    m = c.match(/^color\\(srgb ([^)]+)\\)$/);
    if (m) { const v = m[1].split(/[\\s\\/]+/).filter(Boolean).map(Number); return [255 * v[0], 255 * v[1], 255 * v[2], v.length > 3 ? v[3] : 1]; }
    return null;
  };
  const sur = (h, f) => [0, 1, 2].map((i) => h[i] * h[3] + f[i] * (1 - h[3]));
  const melange = (c, f, o) => [0, 1, 2].map((i) => c[i] * o + f[i] * (1 - o));
  const lum = (c) => { const l = c.map((v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
    return 0.2126 * l[0] + 0.7152 * l[1] + 0.0722 * l[2]; };
  const chaine = [];
  for (let x = el; x; x = x.parentElement) chaine.unshift(x);
  const genants = [];
  const nom = (x) => x.tagName.toLowerCase() + (x.classList.length ? '.' + [...x.classList].join('.') : '');
  // Pixel rendu par la chaîne d'ancêtres à partir de `i`, posé sur `derriere` (opaque) : fonds composés de haut en
  // bas, puis opacité de groupe de chaque ancêtre ; `texte` : pixel de la lettre, sinon pixel du fond sous la lettre.
  const rendu = (i, derriere, texte) => {
    const s = getComputedStyle(chaine[i]);
    if (s.filter !== 'none') genants.push(`${nom(chaine[i])} : filter ${s.filter}`);
    if (s.mixBlendMode !== 'normal') genants.push(`${nom(chaine[i])} : mix-blend-mode ${s.mixBlendMode}`);
    if (s.backgroundImage !== 'none') genants.push(`${nom(chaine[i])} : fond en image ou en dégradé`);
    const fond = lire(s.backgroundColor);
    if (!fond) genants.push(`${nom(chaine[i])} : couleur de fond illisible (${s.backgroundColor})`);
    const couche = fond ? sur(fond, derriere) : derriere;
    let contenu;
    if (i < chaine.length - 1) contenu = rendu(i + 1, couche, texte);
    else if (texte) { const c = lire(s.color); if (!c) genants.push(`${nom(el)} : couleur illisible (${s.color})`); contenu = c ? sur(c, couche) : couche; }
    else contenu = couche;
    return melange(contenu, derriere, parseFloat(s.opacity));
  };
  const blanc = [255, 255, 255];
  const t = rendu(0, blanc, true), f = rendu(0, blanc, false);
  const [a, b] = [lum(t), lum(f)].sort((p, q) => q - p);
  const hex = (c) => '#' + c.map((v) => Math.round(v).toString(16).padStart(2, '0')).join('');
  return { rapport: Math.round(100 * (a + 0.05) / (b + 0.05)) / 100, texte: hex(t), fond: hex(f), genants: [...new Set(genants)] };
}"""
"""Contraste (WCAG) entre la couleur rendue du texte de `el` et celle du fond sous lui, d'après les styles calculés
de toute la chaîne d'ancêtres ; `genants` : ce qui rend la mesure incertaine (filtre, dégradé…)."""

TUILE = """(m) => {
  const norme = (t) => (t || '').replace(/\\s+/g, ' ').trim();
  const vu = (x) => x.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && x.getBoundingClientRect().height >= 1;
  const tuile = document.querySelector(`[data-id="${CSS.escape(m.id)}"]`);
  if (!tuile) return { absente: true };
  const profonds = (test) => [tuile, ...tuile.querySelectorAll('*')].filter((x) => test(norme(x.textContent))
    && ![...x.children].some((y) => test(norme(y.textContent))));
  const marque = (liste, role) => liste.filter(vu).map((x, i) => { x.setAttribute('data-t29', `${role}-${i}`); return `${role}-${i}`; });
  document.querySelectorAll('[data-t29]').forEach((x) => x.removeAttribute('data-t29'));
  const titre = norme(m.titre), raison = norme(m.raison);
  const s = getComputedStyle(tuile);
  return {
    absente: false,
    titres: marque(profonds((t) => t.includes(titre)), 'titre'),
    raisons: raison ? marque(profonds((t) => t.includes(raison)), 'raison') : [],
    libelles: marque(profonds((t) => /indisponible/i.test(t) && !(raison && t.includes(raison))), 'libelle'),
    cadre: { fond: s.backgroundColor, contour: s.borderTopColor, trait: s.borderTopStyle, epaisseur: s.borderTopWidth },
  };
}"""
"""Repère dans la tuile de la mission `m` (attribut `data-t29`) les éléments visibles les plus profonds qui portent son
titre, sa raison et un libellé « indisponible », et rend le fond et le contour calculés de la tuile."""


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
def partie(jeu, navigateur) -> str:
    """Partie créée une fois sur l'exemple de la Mutuelle Horizon Santé (parcours de `test_panneaux_lateraux`, sans
    noyau) : rend son id."""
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
        cadrage.click()
        expect(page.locator("#lancer")).to_be_enabled()
        page.locator("#lancer").click()
        commencer = _bouton(page, "Commencer la semaine 1")
        expect(commencer.first).to_be_visible(timeout=DELAI_PARTIE)
        commencer.first.click()
        page.wait_for_url(re.compile(r"#/p/[^/]+$"))
        return re.search(r"#/p/([^/]+)$", page.url).group(1)
    finally:
        contexte.close()


def _ouvrir_missions(navigateur, jeu: str, pid: str, largeur: int, hauteur: int):
    """Ouvre la page des missions de `pid` dans une fenêtre `largeur`×`hauteur` ; rend (contexte, page)."""
    contexte, page = _nouvelle_page(navigateur, largeur, hauteur)
    page.goto(jeu)
    page.wait_for_load_state("networkidle")
    page.goto(page.url.split("#")[0] + f"#/p/{pid}")  # adresse sans le secret, déjà échangé
    page.wait_for_selector(".tuile")
    page.wait_for_load_state("networkidle")
    return contexte, page


@pytest.mark.parametrize("taille", TAILLES, ids=lambda t: f"{t[0]}x{t[1]}")
def test_t29_comment_jouer_et_bareme_dans_les_deux_premiers_ecrans(jeu, navigateur, partie, taille):
    """C-03, majeur 1 de Grapho : « Comment jouer » et le barème se lisent en entier après au plus une hauteur de
    fenêtre de défilement (deux premiers écrans), pas en fin de colonne (~6 520 px à 900×600 avant T29)."""
    largeur, hauteur = taille
    contexte, page = _ouvrir_missions(navigateur, jeu, partie, largeur, hauteur)
    try:
        m = page.evaluate(AIDE, BAREME)
        assert m["titres"] and m["baremes"], (
            f"{largeur}×{hauteur} : titre « Comment jouer » visible : {m['titres']}, phrase du barème visible : "
            f"{m['baremes']} (attendu : « {BAREME} »)")
        assert m["releves"], f"{largeur}×{hauteur} : aucun bloc ne contient à la fois « Comment jouer » et le barème"
        assert m["premier"] is not None and m["premier"] <= m["fenetre"], (
            f"{largeur}×{hauteur} : « Comment jouer » et le barème lus en entier après {m['premier']} px de défilement "
            f"(page de {m['page']} px) ; attendu au plus {m['fenetre']} px (deux premiers écrans). Blocs : {m['releves']}")
    finally:
        contexte.close()


def test_t29_missions_indisponibles_lisibles(jeu, navigateur, partie):
    """C-03, majeur 2 de Grapho : sur chaque tuile de mission indisponible, titre et raison visibles en texte, contraste
    ≥ 4,5:1 ; indisponibilité signalée par le fond, le contour ou un libellé lisible, pas par un texte blanchi."""
    contexte, page = _ouvrir_missions(navigateur, jeu, partie, *TAILLES[0])
    try:
        missions = page.evaluate(MISSIONS, partie)
        indisponibles = [m for m in missions if not m["disponible"]]
        # Référence : tuile jouable ordinaire (ni en cours, ni réussie, ni soutenance), au cadre de base.
        jouable = next(m for m in missions if m["disponible"] and not m["jury"] and m["statut"] == "a_faire")
        assert MATRICE in [m["titre"] for m in indisponibles], (
            f"« {MATRICE} » devrait être indisponible sur un dossier de régression : {[m['titre'] for m in indisponibles]}")
        defauts: dict[str, list[str]] = {}  # constat → tailles de fenêtre où il est fait (écrit une seule fois)
        for largeur, hauteur in TAILLES:
            page.set_viewport_size({"width": largeur, "height": hauteur})
            taille = f"{largeur}×{hauteur}"
            noter = lambda constat: defauts.setdefault(constat, []).append(taille)  # noqa: E731
            reference = page.evaluate(TUILE, jouable)["cadre"]
            for m in indisponibles:
                quoi = f"« {m['titre']} »"
                t = page.evaluate(TUILE, m)
                if t["absente"]:
                    noter(f"{quoi} : tuile absente de la page")
                    continue
                if not t["titres"]:
                    noter(f"{quoi} : titre absent ou invisible")
                if not t["raisons"]:
                    noter(f"{quoi} : raison « {m['raison']} » absente du texte visible de la tuile")
                for marque in t["titres"] + t["raisons"]:
                    c = page.evaluate(CONTRASTE, page.locator(f'[data-t29="{marque}"]').element_handle())
                    if c["genants"] or c["rapport"] < CONTRASTE_MIN:
                        noter(f"{quoi} {marque.split('-')[0]} : contraste {c['rapport']}:1 "
                              f"(texte {c['texte']} sur {c['fond']}){' ' + str(c['genants']) if c['genants'] else ''}")
                libelle_lisible = False
                for marque in t["libelles"]:
                    c = page.evaluate(CONTRASTE, page.locator(f'[data-t29="{marque}"]').element_handle())
                    libelle_lisible |= not c["genants"] and c["rapport"] >= CONTRASTE_MIN
                if not (libelle_lisible or t["cadre"] != reference):
                    noter(f"{quoi} : indisponibilité signalée par le seul blanchiment (fond et contour d'une tuile "
                          f"jouable : {t['cadre']} ; libellé « indisponible » lisible : non)")
        assert not defauts, "Missions indisponibles peu lisibles :\n" + "\n".join(
            f"{constat} [{', '.join(tailles)}]" for constat, tailles in defauts.items())
    finally:
        contexte.close()


def test_t29_les_mesures_voient_les_defauts(jeu, navigateur):
    """Témoin des mesures : un texte blanchi par l'opacité d'un ancêtre passe sous 4,5:1, un texte gris #767676 sur
    blanc vaut 4,54:1 ; un bloc « Comment jouer » + barème en haut de page se lit sans défilement, le même repoussé à
    5 000 px non. Sans ce témoin, un test vert pourrait venir d'une mesure qui ne voit rien."""
    contexte, page = _nouvelle_page(navigateur, 900, 600)
    try:
        page.goto(jeu)
        page.wait_for_load_state("networkidle")
        page.evaluate("""(bareme) => {
          document.getElementById('app').innerHTML = `<div class="page" style="background:#fff">
            <div id="t-gris" style="color:#767676">gris</div>
            <div id="t-voile" style="opacity:.45"><div style="background:#fff;color:#1a1f26">voilé</div></div>
            <section id="t-aide"><h3>Comment jouer</h3><p></p></section>
            <div style="height:5000px"></div></div>`;
          document.querySelector('#t-aide p').textContent = bareme;
        }""", BAREME)
        gris = page.evaluate(CONTRASTE, page.locator("#t-gris").element_handle())
        assert abs(gris["rapport"] - 4.54) <= 0.02 and not gris["genants"], gris
        voile = page.evaluate(CONTRASTE, page.locator("#t-voile div").element_handle())
        assert voile["rapport"] < CONTRASTE_MIN, voile
        m = page.evaluate(AIDE, BAREME)
        assert m["premier"] is not None and m["premier"] <= m["fenetre"], m
        page.evaluate("() => { const a = document.getElementById('t-aide'); a.parentElement.append(a); }")
        m = page.evaluate(AIDE, BAREME)
        assert m["premier"] is not None and m["premier"] > m["fenetre"], m
    finally:
        contexte.close()
