"""Captures de T25 « panneaux latéraux atteignables » (tests/test_panneaux_lateraux.py) : pour chaque écran à
colonne latérale collée par `collerSansCouper` (outils.js) et pour la page d'un cours (sommaire collant et défilant),
le panneau à l'ouverture, puis défilé jusqu'à son dernier bloc, puis la page défilée plus loin (panneau collé par le
bas).

Usage : python -X utf8 recette/scripts/captures_panneaux_lateraux.py <racine_de_la_copie> <dossier_captures>
  racine_de_la_copie : copie du jeu à lancer (copie principale sur `dev`, T25 mergé). Sauvegardes neuves dans
                       `<copie>/.tmp/executo/captures-panneaux-<horodatage>/`.
Écrans (une partie Mutuelle Horizon Santé créée une fois, à 1280×900, sans noyau) :
  lettre             lettre du client avant le cadrage : `.cote` ;
  cadrage            cadrage, cible choisie : `.panneau-cible` ;
  missions           `#/p/<pid>` : `.lateral` (« Compétences », « Comment jouer ») ;
  guide-erreurs      `#/guide-erreurs` : liste de recherche `.guide > aside` ;
  cours-hors-partie  `#/cours/preparer` : `.sommaire` (défile lui-même, hauteur bornée).
Tailles : 900x600, 1280x720, 1920x1080. Thème clair (le jeu n'en a pas d'autre). Fenêtre entière, barres de
défilement affichées (Edge sans fenêtre les cache d'ordinaire : une seconde barre dans la colonne doit se voir).
Pour chaque écran et chaque taille, `panneau-<écran>-<état>-<l>x<h>.png` :
  debut   page en haut, à l'ouverture ;
  fin     défilement minimal (pas de 10 px) qui montre en entier le dernier bloc du panneau, zones défilantes du
          panneau amenées en bas ;
  suite   page défilée de 3/4 de fenêtre de plus (bornée au bas de page) : un panneau collant y reste collé par le
          bas, dernier bloc toujours visible. Sans objet (ligne `suite sans objet`) si le panneau n'est pas collant
          (`position` autre que `sticky`) ou si la page ne défile pas plus loin.
Une ligne `mesure …` par écran et taille : dernier bloc, défilement de page qui le montre, défilement maximal,
`position` du panneau, hauteur du panneau et de la fenêtre, barre de défilement propre au panneau ou à une zone
qu'il contient (`non`, ou `oui (<balise.classe>)` de la première trouvée ; ajout du 2026-12-23), dernier
bloc encore lu en entier dans l'état `suite`. Une erreur sur un écran est écrite (`ERREUR …`) et n'arrête pas les
autres ; le code de sortie vaut 1 s'il y en a eu. À lancer par `node outils/lancer.mjs` (le navigateur écrit dans le
temporaire du système).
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
TAILLES = ((900, 600), (1280, 720), (1920, 1080))
DELAI = 15_000
DELAI_PARTIE = 90_000
"""Création de la partie, ou analyse du cadrage."""
GUIDE = ".guide-erreurs .guide > aside"
COURS = "preparer"
"""Cours au sommaire le plus long parmi ceux des premières missions (test_panneaux_lateraux)."""

ECRANS = (
    # nom, fragment d'adresse (selon la partie), attente de l'écran, panneau, délai
    ("lettre", lambda p: p["lettre"], ".courrier-page .cote", ".cote", DELAI),
    ("cadrage", lambda p: p["cadrage"], ".panneau-cible #lancer", ".panneau-cible", DELAI_PARTIE),
    ("missions", lambda p: f"#/p/{p['pid']}", ".campagne .lateral", ".lateral", DELAI),
    ("guide-erreurs", lambda p: "#/guide-erreurs", f"{GUIDE} .liste-guide a", GUIDE, DELAI),
    ("cours-hors-partie", lambda p: f"#/cours/{COURS}", ".sommaire a", ".sommaire", DELAI),
)

AMENER_FIN = """(sel) => {
  const vu = (x) => { const s = getComputedStyle(x); return !x.hidden && s.display !== 'none' && s.visibility !== 'hidden' && x.getBoundingClientRect().height >= 1; };
  const panneau = [...document.querySelectorAll(sel)].find(vu);
  if (!panneau) return { absent: true };
  const blocs = [...panneau.children].filter(vu);
  const dernier = blocs[blocs.length - 1];
  const page = document.scrollingElement;
  const barre = document.getElementById('barre');
  const ancetres = [];
  for (let x = dernier.parentElement; x && x !== document.body && x !== document.documentElement; x = x.parentElement) ancetres.push(x);
  for (const x of ancetres) {
    if (/(auto|scroll)/.test(getComputedStyle(x).overflowY) && x.scrollHeight > x.clientHeight + 1) x.scrollTop = x.scrollHeight;
  }
  const luEnEntier = () => {
    const r = dernier.getBoundingClientRect();
    let haut = Math.max(0, barre ? barre.getBoundingClientRect().bottom : 0), bas = window.innerHeight;
    for (const x of ancetres) {
      if (getComputedStyle(x).overflowY !== 'visible') { const c = x.getBoundingClientRect(); haut = Math.max(haut, c.top); bas = Math.min(bas, c.bottom); }
    }
    return r.top >= haut - 2 && r.bottom <= bas + 2;
  };
  const max = Math.max(0, page.scrollHeight - page.clientHeight);
  let y = 0, lu = false;
  for (; y <= max; y += 10) { page.scrollTop = y; if ((lu = luEnEntier())) break; }
  if (!lu) { y = max; page.scrollTop = max; }
  const s = getComputedStyle(panneau);
  return {
    absent: false, y, max, lu, position: s.position,
    nom: (dernier.innerText || dernier.textContent || dernier.tagName).trim().replace(/\\s+/g, ' ').slice(0, 40),
    // le panneau, ou une zone qu'il contient (liste bornée…), a sa propre barre : rend « balise.classe » de la 1re
    barre: [panneau, ...panneau.querySelectorAll('*')].filter((x) => (x === panneau ? s.overflowY !== 'visible'
      : /(auto|scroll)/.test(getComputedStyle(x).overflowY)) && x.scrollHeight > x.clientHeight + 1)
      .map((x) => x.tagName.toLowerCase() + (x.classList.length ? '.' + [...x.classList].join('.') : ''))[0] || '',
    hauteurPanneau: Math.round(panneau.getBoundingClientRect().height), fenetre: window.innerHeight,
  };
}"""
"""Fait défiler la page (et les zones défilantes du panneau) juste assez pour montrer en entier le dernier bloc du
panneau `sel` ; rend la mesure."""

DERNIER_LU = """(sel) => {
  const vu = (x) => { const s = getComputedStyle(x); return !x.hidden && s.display !== 'none' && s.visibility !== 'hidden' && x.getBoundingClientRect().height >= 1; };
  const panneau = [...document.querySelectorAll(sel)].find(vu);
  const blocs = [...panneau.children].filter(vu);
  const r = blocs[blocs.length - 1].getBoundingClientRect();
  const barre = document.getElementById('barre');
  return r.top >= Math.max(0, barre ? barre.getBoundingClientRect().bottom : 0) - 2 && r.bottom <= window.innerHeight + 2;
}"""
"""Le dernier bloc du panneau `sel` est-il en entier dans la fenêtre, sous la barre du haut ?"""


def _captures_de_la_copie():
    spec = importlib.util.spec_from_file_location("captures_de_la_copie", COPIE / "outils" / "captures.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _bouton(page, debut: str):
    return page.get_by_role("button", name=re.compile("^\\s*" + re.escape(debut)))


def _capture(page, nom: str, largeur: int, hauteur: int) -> None:
    page.mouse.move(2, 2)
    page.wait_for_timeout(300)
    fichier = SORTIE / f"{nom}-{largeur}x{hauteur}.png"
    page.screenshot(path=str(fichier))
    print("capture", fichier.name, flush=True)


def _creer_partie(nav, adresse: str) -> dict:
    """Partie neuve (parcours de la fixture `partie` de test_panneaux_lateraux) : rend l'id de la partie et les
    fragments d'adresse de la lettre et du cadrage relevés au passage."""
    contexte = nav.new_context(viewport={"width": 1280, "height": 900})
    page = contexte.new_page()
    page.set_default_timeout(DELAI)
    try:
        page.goto(adresse)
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
    finally:
        contexte.close()


def _ecran(page, base: str, partie: dict, ecran: tuple, largeur: int, hauteur: int) -> None:
    nom, fragment, attente, panneau, delai = ecran
    page.goto(base + fragment(partie))
    page.wait_for_selector(attente, timeout=delai)
    page.wait_for_load_state("networkidle")
    page.evaluate("() => { document.scrollingElement.scrollTop = 0; }")
    taille = f"{largeur}x{hauteur}"
    _capture(page, f"panneau-{nom}-debut", largeur, hauteur)

    m = page.evaluate(AMENER_FIN, panneau)
    if m["absent"]:
        raise RuntimeError(f"panneau {panneau} absent")
    _capture(page, f"panneau-{nom}-fin", largeur, hauteur)

    lu_suite = "sans objet"
    if m["position"] == "sticky" and m["y"] < m["max"]:
        y = min(m["max"], m["y"] + round(hauteur * 0.75))
        page.evaluate(f"() => {{ document.scrollingElement.scrollTop = {y}; }}")
        lu_suite = "oui" if page.evaluate(DERNIER_LU, panneau) else "non"
        _capture(page, f"panneau-{nom}-suite", largeur, hauteur)
    else:
        print(f"suite sans objet panneau-{nom}-suite-{taille} (position {m['position']}, "
              f"défilement {m['y']} / {m['max']} px)", flush=True)
    print(f"mesure {nom} {taille} : dernier bloc « {m['nom']} » "
          f"{'lu en entier' if m['lu'] else 'JAMAIS lu en entier'} à {m['y']} px de défilement (max {m['max']} px) ; "
          f"position {m['position']}, panneau {m['hauteurPanneau']} px, fenêtre {m['fenetre']} px ; "
          f"barre propre au panneau : {('oui (' + m['barre'] + ')') if m['barre'] else 'non'} ; "
          f"dernier bloc lu dans « suite » : "
          f"{lu_suite}", flush=True)


def main() -> int:
    SORTIE.mkdir(parents=True, exist_ok=True)
    sauvegardes = COPIE / ".tmp" / "executo" / f"captures-panneaux-{time.strftime('%Y%m%d-%H%M%S')}"
    sauvegardes.mkdir(parents=True)
    captures = _captures_de_la_copie()
    env = dict(os.environ, MISSION_DATA_SAUVEGARDES=str(sauvegardes), PYTHONUTF8="1")
    serveur, adresse = captures.lancer_serveur(captures.port_libre(), env)
    erreurs = 0
    try:
        with sync_playwright() as pw:
            # Barres de défilement affichées : Playwright passe `--hide-scrollbars` à Edge sans fenêtre.
            nav = pw.chromium.launch(channel="msedge", headless=True, ignore_default_args=["--hide-scrollbars"])
            partie = _creer_partie(nav, adresse)
            for largeur, hauteur in TAILLES:
                contexte = nav.new_context(viewport={"width": largeur, "height": hauteur})
                page = contexte.new_page()
                page.set_default_timeout(DELAI)
                page.goto(adresse)  # échange du secret de lancement contre le jeton de session
                page.wait_for_load_state("networkidle")
                base = page.url.split("#")[0]
                for ecran in ECRANS:
                    try:
                        _ecran(page, base, partie, ecran, largeur, hauteur)
                    except Exception as echec:  # noqa: BLE001 — relevé : on note et on passe à l'écran suivant
                        erreurs += 1
                        premiere = str(echec).strip().splitlines()[0] if str(echec).strip() else type(echec).__name__
                        print(f"ERREUR {ecran[0]} {largeur}x{hauteur} : {premiere}", flush=True)
                contexte.close()
            nav.close()
    finally:
        captures.signaler_erreurs_serveur(serveur)
    print(f"fin : {erreurs} erreur(s)", flush=True)
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
