"""Captures de l'espace de code : les sorties typiques d'un joueur (print, dictionnaires, tableaux, erreurs, figures).

Usage : python outils/captures_code.py [dossier_captures]
Serveur lancé avec un dossier de sauvegarde temporaire, comme outils/captures.py.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

from captures import ouvrir_dossier, passer_introduction, lancer_serveur, port_libre, signaler_erreurs_serveur
from playwright.sync_api import sync_playwright

RACINE = Path(__file__).resolve().parent.parent
SORTIE = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "captures" / "code"

CELLULES = [
    # 1. ce qu'écrit un débutant : des print de tout
    "df_brut = pd.read_csv(CHEMIN)\n"
    "print('Nombre de lignes :', len(df_brut))\n"
    "print('Colonnes :', list(df_brut.columns))\n"
    "print(df_brut.dtypes)\n"
    "print(df_brut.isna().sum())",
    # 2. des nombres et des dictionnaires, en dernière expression
    "moyennes = df_brut.select_dtypes('number').mean()\n"
    "stats = {'moyenne_age': np.float64(moyennes.iloc[0]), 'ecart': np.float64(moyennes.iloc[0] / 7), 'n': np.int64(len(df_brut))}\n"
    "stats",
    # 3. un tableau
    "df_brut.describe()",
    # 4. une Series et un tableau NumPy en print
    "print(df_brut.select_dtypes('number').corr().iloc[0])\n"
    "print(np.linspace(0, 1, 12))\n"
    "df_brut.iloc[:, 0].value_counts().head(8)",
    # 5. une erreur classique
    "df_brut['colonne_inexistante'].mean()",
    # 6. un avertissement puis une figure
    "import warnings\n"
    "warnings.warn('ceci est un avertissement de bibliothèque')\n"
    "df_brut.select_dtypes('number').iloc[:, 0].plot(kind='hist', bins=30, title='Distribution')",
]


def main() -> None:
    SORTIE.mkdir(parents=True, exist_ok=True)
    port = port_libre()
    env = dict(os.environ, MISSION_DATA_SAUVEGARDES=tempfile.mkdtemp(prefix="md_code_"), PYTHONUTF8="1")
    serveur, adresse = lancer_serveur(port, env)  # adresse à secret du lancement (R-SEC-02), port ouvert
    url = f"http://127.0.0.1:{port}"
    erreurs = []
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch(channel="msedge")
            page = nav.new_page(viewport={"width": 1440, "height": 900})
            page.on("pageerror", lambda e: erreurs.append(str(e)))
            page.on("console", lambda m: erreurs.append(m.text) if m.type == "error" else None)
            page.on("dialog", lambda d: d.accept())

            def capture(nom, plein=False):
                page.wait_for_timeout(500)
                page.screenshot(path=str(SORTIE / f"{nom}.png"), full_page=plein)
                print("capture", nom, flush=True)

            page.goto(adresse)  # ouvre la session, puis affiche l'introduction du premier lancement
            passer_introduction(page)
            ouvrir_dossier(page, "Mutuelle Horizon Santé")  # lettre, cadrage, ordre de mission, carte
            pid = page.url.split("/p/")[1].split("/")[0]
            page.goto(f"{url}/#/p/{pid}/m/s1.charger")
            page.wait_for_selector(".bulle-ines")
            page.click(".bulle-ines [data-vu]")  # la bulle d'Inès, vue une fois, laisse voir la cellule vide
            page.wait_for_selector(".cm-editor")
            capture("01_mission_vide")

            for i, code in enumerate(CELLULES):
                if i:
                    page.click("[data-a=plus]")
                page.locator(".cellule").nth(i).locator(".cm-content").click()
                page.keyboard.press("Control+A")
                page.keyboard.insert_text(code)
                page.keyboard.press("Control+Enter")
                page.wait_for_function(  # une fonction : la CSP du jeu refuse une expression en texte (R-SEC-10)
                    "(i) => document.querySelectorAll('.cellule')[i].querySelector('.sortie').innerHTML.length > 0",
                    arg=i, timeout=120000)
            page.wait_for_timeout(800)
            travail = page.locator(".travail")
            hauteur = travail.evaluate("e => e.scrollHeight")
            for k, y in enumerate(range(0, hauteur, 800)):
                travail.evaluate(f"e => e.scrollTo(0, {y})")
                capture(f"02_sorties_{k + 1}")
            page.click("[data-a=soumettre]")
            page.wait_for_selector(".verdict", timeout=60000)
            travail.evaluate("e => e.scrollTo(0, 0)")
            capture("03_verdict")

            # cellule périmée : le code de la cellule 3 change après son exécution
            c3 = page.locator(".cellule").nth(2)
            c3.locator(".cm-content").click()
            page.keyboard.press("End")
            page.keyboard.insert_text(".T")
            c3.scroll_into_view_if_needed()
            capture("04_perimee")

            # cellule en cours d'exécution
            page.click(".ajout")
            derniere = page.locator(".cellule").last
            derniere.locator(".cm-content").click()
            page.keyboard.insert_text("import time\ntime.sleep(4)\n'fini'")
            page.keyboard.press("Control+Enter")
            page.wait_for_selector(".cellule.en-cours", timeout=10000)
            page.wait_for_timeout(1200)
            derniere.scroll_into_view_if_needed()
            capture("05_en_cours")
            page.wait_for_selector(".cellule.en-cours", state="detached", timeout=60000)
            nav.close()
    finally:
        signaler_erreurs_serveur(serveur)
    if erreurs:
        print("ERREURS NAVIGATEUR :", *erreurs, sep="\n  ")


if __name__ == "__main__":
    main()
