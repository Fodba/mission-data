"""Captures de contrôle du jalon de la phase 4 (2026-12-23) : ce que `captures_panneaux_lateraux.py` et
`captures_cours.py` ne montrent pas des défauts corrigés par T29 à T32 (jugement de Grapho
`graphisme/jugements/2026-12-23-panneaux-et-cours.md`, majeurs 1, 2, 4, 5 et 7 ; T32 : barre du haut sur les pages
longues, débordement à droite de la colonne latérale).

Usage : python -X utf8 recette/scripts/captures_jalon.py <racine_de_la_copie> <dossier_captures>
  racine_de_la_copie : copie du jeu à lancer (copie principale sur `dev`). Le noyau confiné ne démarre que sur des
                       sauvegardes rangées sous cette copie (R-NO-02) :
                       `<copie>/.tmp/executo/captures-jalon-<horodatage>/`.
Une partie Mutuelle Horizon Santé créée une fois ; un seul onglet, redimensionné d'une taille à l'autre. Thème clair (le
jeu n'en a pas d'autre), fenêtre entière, barres de défilement affichées. `<nom>-<l>x<h>.png`, et une ligne
`mesure <nom> <l>x<h> : …` par capture :
  barre-<écran>-bas        T32 : page défilée jusqu'en bas. Écrans lettre, cadrage, missions, mission (`s1.charger`),
                           guide-erreurs, cours (`preparer`, hors partie) ; 900x600, 1280x720, 1920x1080. Mesure : bords
                           de la barre à mi-page et en bas, éléments de la barre recouverts ou hors fenêtre, débordement
                           horizontal de la page, premier élément non rogné qui dépasse le bord droit.
  missions-comment-jouer   majeur 1 : page des missions défilée juste assez pour lire en entier la carte « Comment
                           jouer » (barème compris) ; 900x600, 1280x600, 1280x720, 1920x1080. Mesure : défilement
                           nécessaire et hauteur de fenêtre (seuil de T29 : au plus une hauteur de fenêtre).
  missions-indisponible    majeur 2 : première tuile indisponible au centre de la fenêtre ; mêmes tailles. Mesure :
                           titre et raison lus dans la page.
  cours-section-defilee    majeur 4 : `#/cours/nettoyer/pd.manquants`, page défilée d'une fenêtre et demie dans la
                           lecture ; 900x600 et 900x900. Mesure : « ← Tous les cours » et « Sections » dans la fenêtre.
  cours-sections-ouvert    même page, « Sections » cliqué : liste des sections dépliée. Mesure : liens visibles.
  cours-copie-confirmation majeur 7 : mission `s1.charger`, « Cours » de `pd.lecture`, « Copier dans mon carnet » :
                           message de confirmation affiché ; 900x900 et 1280x900. Mesure : texte du message.
  cours-copie-cellule      majeurs 5 et 7 : retour à la mission (« ← Retour à la mission » à 900 px, Échap à 1280),
                           cellule copiée au centre. Mesure : panneau fermé, énoncé présent, trois premières lignes de
                           la cellule (lues dans l'état de l'éditeur, pas dans les lignes dessinées).
Aucune cellule n'est exécutée. Une erreur sur une capture est écrite (`ERREUR …`) et n'arrête pas les autres ; le code
de sortie vaut 1 s'il y en a eu. À lancer par `node outils/lancer.mjs` (le navigateur écrit dans le temporaire du
système).
"""
from __future__ import annotations

import importlib.util
import os
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

COPIE = Path(sys.argv[1]).resolve()
SORTIE = Path(sys.argv[2]).resolve()
DELAI = 15_000
DELAI_PARTIE = 90_000
"""Création de la partie, ou analyse du cadrage."""
DELAI_NOYAU = 180_000
"""Page d'une mission : la route attend le noyau de la partie (plus de 2 min au premier démarrage, T24)."""
MISSION = "s1.charger"
TAILLES_BARRE = ((900, 600), (1280, 720), (1920, 1080))
TAILLES_MISSIONS = ((900, 600), (1280, 600), (1280, 720), (1920, 1080))
TAILLES_COURS = ((900, 600), (900, 900))
TAILLES_COPIE = ((900, 900), (1280, 900))
ERREURS: list[str] = []
"""Captures en échec (nom et taille), relevées au fil du script."""
LARGEUR_VUE_DISTINCTE = 960
"""R-CO-21 : jusqu'à cette largeur, le cours ouvert depuis une mission est une vue à part, avec « Retour à la
mission »."""

ECRANS_BARRE = (
    # nom, fragment d'adresse (selon la partie), attente de l'écran, délai
    ("lettre", lambda p: p["lettre"], ".courrier-page .cote", DELAI),
    ("cadrage", lambda p: p["cadrage"], ".panneau-cible #lancer", DELAI_PARTIE),
    ("missions", lambda p: f"#/p/{p['pid']}", ".campagne .lateral", DELAI),
    ("mission", lambda p: f"#/p/{p['pid']}/m/{MISSION}", ".mission .brief", DELAI_NOYAU),
    ("guide-erreurs", lambda p: "#/guide-erreurs", ".guide-erreurs .liste-guide a", DELAI),
    ("cours", lambda p: "#/cours/preparer", ".sommaire a", DELAI),
)

IMAGE = "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))"
"""Attente de deux images : laisse passer les calculs posés sur le défilement."""

NOM_JS = "(x) => x.tagName.toLowerCase() + (x.classList.length ? '.' + [...x.classList].join('.') : '')"

MESURE_BARRE = """async () => {
  const image = IMAGE_JS, nom = NOM_JS;
  const page = document.scrollingElement;
  const barre = document.getElementById('barre');
  const max = Math.max(0, page.scrollHeight - page.clientHeight);
  const masque = (e) => {
    const q = e.getBoundingClientRect();
    const x = q.left + q.width / 2, y = q.top + q.height / 2;
    if (x < 0 || y < 0 || x >= innerWidth || y >= innerHeight) return 'hors de la fenêtre';
    const dessus = document.elementFromPoint(x, y);
    if (!dessus) return 'rien au point';
    return e.contains(dessus) ? '' : `sous ${nom(dessus)}`;
  };
  const releves = [];
  for (const [quand, y] of [['mi-page', Math.round(max / 2)], ['bas', max]]) {
    page.scrollTop = y;
    await image();
    const r = barre.getBoundingClientRect();
    const fautes = [];
    for (const e of barre.querySelectorAll('.marque, .onglets, .fil, .xp, .lien-barre')) {
      const s = getComputedStyle(e);
      if (s.display === 'none' || s.visibility === 'hidden' || e.getBoundingClientRect().width === 0) continue;
      const m = masque(e);
      if (m) fautes.push(`${e.className.split(' ')[0]} ${m}`);
    }
    releves.push(`${quand} (${Math.round(page.scrollTop)} px) : `
      + `barre de ${Math.round(r.top)} à ${Math.round(r.bottom)} px, `
      + (fautes.length ? `recouvert ou hors fenêtre : ${fautes.join(' ; ')}` : 'rien de recouvert'));
  }
  // Premier élément qui dépasse le bord droit sans être rogné par un ancêtre (zone défilante, overflow caché).
  const large = document.documentElement.clientWidth;
  const rogne = (e) => { for (let a = e.parentElement; a && a !== document.body; a = a.parentElement) {
    if (getComputedStyle(a).overflowX !== 'visible') return true; } return false; };
  let depasse = '';
  for (const e of document.querySelectorAll('#barre *, #app *')) {
    const q = e.getBoundingClientRect();
    if (q.width > 0 && q.height > 0 && q.right > large + 1 && !rogne(e)) {
      depasse = `${nom(e)} (bord droit à ${Math.round(q.right)} px pour ${large} px)`; break; }
  }
  return { releves, debord: page.scrollWidth - page.clientWidth, depasse };
}""".replace("IMAGE_JS", IMAGE).replace("NOM_JS", NOM_JS)
"""Défile à mi-page puis en bas (la page reste en bas) et relève la barre du haut et le débordement à droite."""

LIRE_EN_ENTIER = """async (sel) => {
  const image = IMAGE_JS;
  const e = [...document.querySelectorAll(sel)].find((x) => x.getBoundingClientRect().height >= 1);
  if (!e) return { absent: true };
  const page = document.scrollingElement;
  const barre = document.getElementById('barre');
  const max = Math.max(0, page.scrollHeight - page.clientHeight);
  let y = 0, lu = false;
  for (; y <= max; y += 10) {
    page.scrollTop = y;
    const r = e.getBoundingClientRect(), haut = Math.max(0, barre ? barre.getBoundingClientRect().bottom : 0);
    if ((lu = r.top >= haut - 2 && r.bottom <= innerHeight + 2)) break;
  }
  if (!lu) { y = max; page.scrollTop = max; }
  await image();
  const texte = (e.innerText || '').trim().replace(/\\s+/g, ' ').slice(0, 160);
  return { absent: false, y, max, lu, fenetre: innerHeight, texte };
}""".replace("IMAGE_JS", IMAGE)
"""Défilement minimal (pas de 10 px) qui montre en entier, sous la barre, le premier élément visible `sel`."""

DANS_LA_FENETRE = """(sel) => {
  const e = document.querySelector(sel);
  if (!e) return 'absent';
  const s = getComputedStyle(e), r = e.getBoundingClientRect();
  if (s.display === 'none' || s.visibility === 'hidden' || r.height < 1) return 'caché';
  const barre = document.getElementById('barre');
  const haut = Math.max(0, barre ? barre.getBoundingClientRect().bottom : 0);
  if (r.top < haut - 2 || r.bottom > innerHeight + 2 || r.left < -1 || r.right > innerWidth + 1)
    return `hors de la fenêtre (haut ${Math.round(r.top)} px, barre jusqu'à ${Math.round(haut)} px)`;
  return `visible (haut ${Math.round(r.top)} px)`;
}"""
"""État de `sel` : absent, caché, hors de la fenêtre (ou sous la barre du haut), visible."""

TEXTE_CM = ("(e) => { const v = window.CM.EditorView.findFromDOM(e.closest('.cm-editor'));"
            " if (!v) throw new Error('éditeur CodeMirror introuvable'); return v.state.doc.toString(); }")
"""Texte complet d'une cellule, lu dans l'état de l'éditeur (CodeMirror ne dessine pas les lignes hors vue, T31)."""


def _captures_de_la_copie():
    spec = importlib.util.spec_from_file_location("captures_de_la_copie", COPIE / "outils" / "captures.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _bouton(page, debut: str):
    return page.get_by_role("button", name=re.compile("^\\s*" + re.escape(debut)))


def _capture(page, nom: str, souris: bool = True) -> str:
    """Capture de la fenêtre entière sous `<nom>-<l>x<h>.png` ; rend `<l>x<h>`."""
    taille = f"{page.viewport_size['width']}x{page.viewport_size['height']}"
    if souris:
        page.mouse.move(2, 2)
    page.wait_for_timeout(300)
    fichier = SORTIE / f"{nom}-{taille}.png"
    page.screenshot(path=str(fichier))
    print("capture", fichier.name, flush=True)
    return taille


def _mesure(nom: str, taille: str, texte: str) -> None:
    print(f"mesure {nom} {taille} : {texte}", flush=True)


def _aller(page, base: str, fragment: str, attente: str, delai: int = DELAI) -> None:
    page.goto(base + fragment)
    page.wait_for_selector(attente, timeout=delai)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)


def _creer_partie(page, adresse: str) -> dict:
    """Partie neuve (parcours de captures_panneaux_lateraux) : id de la partie, adresses de la lettre et du cadrage."""
    page.goto(adresse)  # échange du secret de lancement contre le jeton de session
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
    print(f"partie créée : {pid}", flush=True)
    return {"pid": pid, "lettre": lettre, "cadrage": adresse_cadrage}


def _erreur(nom: str, echec: Exception) -> None:
    premiere = str(echec).strip().splitlines()[0] if str(echec).strip() else type(echec).__name__
    ERREURS.append(nom)
    print(f"ERREUR {nom} : {premiere}", flush=True)


def _barre(page, base: str, partie: dict) -> None:
    """Un écran en échec est noté et n'empêche pas les suivants."""
    for nom, fragment, attente, delai in ECRANS_BARRE:
        try:
            _aller(page, base, fragment(partie), attente, delai)
            m = page.evaluate(MESURE_BARRE)
            taille = _capture(page, f"barre-{nom}-bas")
            _mesure(f"barre-{nom}-bas", taille, " ; ".join(m["releves"])
                    + f" ; débordement horizontal de la page : {m['debord']} px"
                    + f" ; élément au-delà du bord droit : {m['depasse'] or 'aucun'}")
        except Exception as echec:  # noqa: BLE001 — relevé : on note et on passe à l'écran suivant
            _erreur(f"barre-{nom} {page.viewport_size['width']}x{page.viewport_size['height']}", echec)


def _missions(page, base: str, partie: dict) -> None:
    _aller(page, base, f"#/p/{partie['pid']}", ".campagne .lateral")
    m = page.evaluate(LIRE_EN_ENTIER, ".comment-jouer")
    if m["absent"]:
        raise RuntimeError("carte « Comment jouer » (.comment-jouer) absente")
    taille = _capture(page, "missions-comment-jouer")
    _mesure("missions-comment-jouer", taille,
            f"« Comment jouer » {'lu en entier' if m['lu'] else 'JAMAIS lu en entier'} à {m['y']} px de défilement "
            f"(fenêtre {m['fenetre']} px, max {m['max']} px) ; dans les deux premiers écrans : "
            f"{'oui' if m['lu'] and m['y'] <= m['fenetre'] else 'NON'} ; texte : « {m['texte']} »")

    tuile = page.locator(".tuile.indispo").first
    if not tuile.count():
        raise RuntimeError("aucune tuile indisponible (.tuile.indispo) sur la page des missions")
    tuile.evaluate("(e) => e.scrollIntoView({ block: 'center' })")
    page.wait_for_timeout(300)
    titre = tuile.locator("h3").inner_text().strip()
    raison = tuile.locator(".raison").inner_text().strip() if tuile.locator(".raison").count() else "ABSENTE"
    taille = _capture(page, "missions-indisponible")
    _mesure("missions-indisponible", taille, f"titre « {titre} » ; raison « {raison} » ; "
            f"aria-disabled {tuile.get_attribute('aria-disabled')}")


def _cours(page, base: str) -> None:
    _aller(page, base, "#/cours/nettoyer/pd.manquants", '[id="section-pd.manquants"]')
    page.evaluate("(h) => { const p = document.scrollingElement; "
                  "p.scrollTop = Math.min(p.scrollHeight - p.clientHeight, p.scrollTop + h); }",
                  round(page.viewport_size["height"] * 1.5))
    page.wait_for_timeout(500)
    taille = _capture(page, "cours-section-defilee")
    _mesure("cours-section-defilee", taille,
            f"défilement {page.evaluate('() => Math.round(scrollY)')} px ; "
            f"« ← Tous les cours » {page.evaluate(DANS_LA_FENETRE, '.sommaire .retour-cours')} ; "
            f"« Sections » {page.evaluate(DANS_LA_FENETRE, '.sommaire .bouton-sections')} ; "
            f"section affichée sur le bouton : « {page.locator('.sommaire .section-courante').inner_text().strip()} »")

    page.locator(".sommaire .bouton-sections").click()
    page.wait_for_timeout(400)
    liens = page.locator(".sommaire .liste-sections a")
    vus = sum(1 for k in range(liens.count()) if liens.nth(k).is_visible())
    taille = _capture(page, "cours-sections-ouvert")
    _mesure("cours-sections-ouvert", taille,
            f"aria-expanded {page.locator('.sommaire .bouton-sections').get_attribute('aria-expanded')} ; "
            f"liens de section visibles : {vus} sur {liens.count()}")
    page.keyboard.press("Escape")


def _copie(page, base: str, partie: dict) -> None:
    _aller(page, base, f"#/p/{partie['pid']}/m/{MISSION}", ".brief h1", DELAI_NOYAU)
    cellules = page.locator(".travail .liste-cellules").first.locator(".cellule")
    n_avant = cellules.count()
    page.locator('.brief [data-cours="pd.lecture"]').first.click()
    panneau = page.locator("aside.panneau-cours")
    expect(panneau.locator('[id="section-pd.lecture"] h2')).to_be_in_viewport()
    page.wait_for_timeout(400)
    panneau.get_by_role("button", name=re.compile("Copier dans mon carnet")).first.click()
    expect(cellules).to_have_count(n_avant + 1)
    message = page.locator(".toast").last
    expect(message).to_be_visible()
    taille = _capture(page, "cours-copie-confirmation")
    _mesure("cours-copie-confirmation", taille, f"message « {message.inner_text().strip()} »")

    etroite = page.viewport_size["width"] <= LARGEUR_VUE_DISTINCTE
    if etroite:
        panneau.locator(".retour-mission").click()
    else:
        page.keyboard.press("Escape")
    expect(panneau).to_have_count(0)
    derniere = cellules.last
    derniere.evaluate("(e) => e.scrollIntoView({ block: 'center' })")
    page.wait_for_timeout(400)
    lignes = derniere.locator(".cm-content").evaluate(TEXTE_CM).splitlines()[:3]
    taille = _capture(page, "cours-copie-cellule")
    _mesure("cours-copie-cellule", taille,
            f"retour par {'« ← Retour à la mission »' if etroite else 'Échap'} ; panneau fermé ; "
            f"cellules {n_avant} puis {cellules.count()} ; énoncé (.brief h1) présent : "
            f"{'oui' if page.locator('.brief h1').count() else 'NON'} ; premières lignes : "
            + " | ".join(f"« {x} »" for x in lignes))


def main() -> int:
    SORTIE.mkdir(parents=True, exist_ok=True)
    sauvegardes = COPIE / ".tmp" / "executo" / f"captures-jalon-{time.strftime('%Y%m%d-%H%M%S')}"
    sauvegardes.mkdir(parents=True)
    captures = _captures_de_la_copie()
    env = dict(os.environ, MISSION_DATA_SAUVEGARDES=str(sauvegardes), PYTHONUTF8="1")
    serveur, adresse = captures.lancer_serveur(captures.port_libre(), env)
    etapes = ([(f"barre {l}x{h}", (l, h), "barre") for l, h in TAILLES_BARRE]
              + [(f"missions {l}x{h}", (l, h), "missions") for l, h in TAILLES_MISSIONS]
              + [(f"cours {l}x{h}", (l, h), "cours") for l, h in TAILLES_COURS]
              + [(f"copie {l}x{h}", (l, h), "copie") for l, h in TAILLES_COPIE])
    try:
        with sync_playwright() as pw:
            # Barres de défilement affichées : Playwright passe `--hide-scrollbars` à Edge sans fenêtre.
            nav = pw.chromium.launch(channel="msedge", headless=True, ignore_default_args=["--hide-scrollbars"])
            page = nav.new_page(viewport={"width": 1280, "height": 900})
            page.set_default_timeout(DELAI)
            partie = _creer_partie(page, adresse)
            base = page.url.split("#")[0]
            for nom, (largeur, hauteur), quoi in etapes:
                page.set_viewport_size({"width": largeur, "height": hauteur})
                try:
                    if quoi == "barre":
                        _barre(page, base, partie)
                    elif quoi == "missions":
                        _missions(page, base, partie)
                    elif quoi == "cours":
                        _cours(page, base)
                    else:
                        _copie(page, base, partie)
                except Exception as echec:  # noqa: BLE001 — relevé : on note et on passe à l'étape suivante
                    _erreur(nom, echec)
            nav.close()
    finally:
        captures.signaler_erreurs_serveur(serveur)
    print(f"fin : {len(ERREURS)} erreur(s)", flush=True)
    return 1 if ERREURS else 0


if __name__ == "__main__":
    sys.exit(main())
