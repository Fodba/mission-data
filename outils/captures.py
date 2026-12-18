"""Parcours de l'application réelle dans un navigateur, avec captures d'écran.

Usage : python outils/captures.py [dossier_captures]
Le serveur est lancé avec un dossier de sauvegarde temporaire (aucune partie réelle touchée).
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

RACINE = Path(__file__).resolve().parent.parent
SORTIE = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "captures"


def port_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main() -> None:
    SORTIE.mkdir(parents=True, exist_ok=True)
    port = port_libre()
    env = dict(os.environ, MISSION_DATA_SAUVEGARDES=tempfile.mkdtemp(prefix="md_captures_"), PYTHONUTF8="1")
    serveur = subprocess.Popen([sys.executable, "-m", "mission_data", "--port", str(port), "--sans-navigateur"],
                               cwd=RACINE, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(60):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        with sync_playwright() as pw:
            nav = pw.chromium.launch(channel="msedge")
            page = nav.new_page(viewport={"width": 1440, "height": 900})
            erreurs = []
            page.on("pageerror", lambda e: erreurs.append(str(e)))
            page.on("dialog", lambda d: d.accept())
            page.on("console", lambda m: erreurs.append(m.text) if m.type == "error" else None)

            def capture(nom):
                page.wait_for_timeout(400)
                page.screenshot(path=str(SORTIE / f"{nom}.png"), full_page=False)
                print("capture", nom)

            try:
                parcours(page, url, capture)
            except Exception:
                page.screenshot(path=str(SORTIE / "erreur.png"))
                print("ÉCHEC du parcours ; erreurs navigateur :", erreurs)
                raise
            nav.close()
            if erreurs:
                print("ERREURS NAVIGATEUR :")
                for e in erreurs:
                    print("  ", e)
    finally:
        serveur.terminate()
        try:
            _, err = serveur.communicate(timeout=10)
            if err and b"Traceback" in err:
                print("ERREURS SERVEUR :\n", err.decode("utf-8", "replace")[-3000:])
        except subprocess.TimeoutExpired:
            serveur.kill()


def parcours(page, url, capture):
    if True:
        if True:
            page.goto(url)
            page.wait_for_selector(".hero")
            capture("01_accueil")

            page.click(".exemple >> text=assurance.csv")
            page.wait_for_selector(".colonne")
            capture("02_cadrage")

            page.click("#lancer")
            page.wait_for_selector(".tuile", timeout=120000)
            capture("03_carte")

            page.click(".tuile >> nth=0")
            page.wait_for_selector(".cm-editor")
            capture("04_mission_charger")

            # mauvaise réponse
            ed = page.locator(".cm-content").first
            ed.click()
            page.keyboard.press("Control+A")
            page.keyboard.type("df_brut = pd.read_csv(CHEMIN, nrows=50)\ndf_brut.head()")
            page.keyboard.press("Shift+Enter")
            page.wait_for_selector(".tableau-df-boite", timeout=60000)
            page.click("[data-a=soumettre]")
            page.wait_for_selector(".verdict.ko", timeout=60000)
            capture("05_mission_echec")

            page.click("[data-a=indice]")
            page.wait_for_selector(".indice")
            ed.click()
            page.keyboard.press("Control+A")
            page.keyboard.type("df_brut = pd.read_csv(CHEMIN)\ndf_brut.head()")
            page.keyboard.press("Control+Enter")
            page.wait_for_timeout(1500)
            page.click("[data-a=soumettre]")
            page.wait_for_selector(".verdict.ok", timeout=60000)
            capture("06_mission_reussie")

            pid = page.url.split("/p/")[1].split("/")[0]
            page.goto(f"{url}/#/p/{pid}/m/s1.graph_distribution")
            page.wait_for_selector(".cm-editor")
            page.click("[data-a=solution]")
            page.wait_for_selector(".modale")
            capture("07_solution")
            page.click("[data-a=inserer]")
            page.locator(".cellule").last.locator(".cm-content").click()
            page.keyboard.press("Shift+Enter")
            page.wait_for_selector(".sortie img", timeout=60000)
            page.click("[data-a=vars]")
            page.wait_for_selector(".variable")
            capture("08_figure_variables")

            page.goto(f"{url}/#/p/{pid}/m/s1.constats")
            page.wait_for_selector(".constat-ligne")
            capture("09_constats")

            page.goto(f"{url}/#/p/{pid}/m/s2.roles")
            page.wait_for_selector(".table-roles")
            capture("10_roles")

            page.goto(f"{url}/#/p/{pid}/m/s1.soutenance")
            page.wait_for_selector(".jury-bande")
            capture("11_soutenance")

            page.goto(f"{url}/#/p/{pid}/competences")
            page.wait_for_selector(".domaine-carte")
            capture("12_competences")

            page.goto(f"{url}/#/p/{pid}/donnees?vue=brut")
            page.wait_for_selector("table.donnees")
            capture("13_donnees")

            page.goto(f"{url}/#/p/{pid}")
            page.wait_for_selector(".tuile")
            capture("14_carte_apres")

            # sans colonne de dates, le chapitre Séries temporelles explique pourquoi il est fermé
            page.goto(f"{url}/#/p/{pid}/m/ts.serie")
            page.wait_for_selector(".indispo-msg")
            capture("15_serie_indisponible")

            parcours_cours_009_013(page, url, capture)


def executer_solution(page, mid: str, url: str, pid: str, attente: str = ".sortie img") -> None:
    """Ouvre une mission de code, insère la solution officielle et l'exécute."""
    page.goto(f"{url}/#/p/{pid}/m/{mid}")
    page.wait_for_selector(".cm-editor")
    page.click("[data-a=solution]")
    page.wait_for_selector(".modale")
    page.click("[data-a=inserer]")
    page.locator(".cellule").last.locator(".cm-content").click()
    page.keyboard.press("Shift+Enter")
    page.wait_for_selector(attente, timeout=240000)


def parcours_cours_009_013(page, url, capture):
    """Les chapitres des cours 009 à 013, sur l'exemple ventes.csv (le seul qui a une date)."""
    page.goto(url)
    page.wait_for_selector(".hero")
    page.click(".exemple >> text=ventes.csv")
    page.wait_for_selector(".colonne")
    page.click(".colonne[data-col='ventes']")
    page.click("#lancer")
    page.wait_for_selector(".tuile", timeout=120000)
    page.locator(".chapitre", has_text="Non supervisé").scroll_into_view_if_needed()
    page.mouse.wheel(0, 250)
    capture("16_carte_nouveaux_chapitres")
    pid = page.url.split("/p/")[1].split("/")[0]

    executer_solution(page, "ns.coude", url, pid)
    capture("17_coude")

    page.goto(f"{url}/#/p/{pid}/m/ns.segmentation")
    page.wait_for_selector("table")
    capture("18_segmentation")

    page.goto(f"{url}/#/p/{pid}/m/prod.psi")
    page.wait_for_selector(".cm-editor")
    capture("19_psi")

    executer_solution(page, "ts.decomposition", url, pid)
    capture("20_decomposition")

    page.goto(f"{url}/#/p/{pid}/m/rc.choix")
    page.wait_for_selector("table", timeout=240000)
    capture("21_reco_choix")

    page.goto(f"{url}/#/p/{pid}/competences")
    page.wait_for_selector(".domaine-carte")
    page.locator(".domaine-carte", has_text="Séries temporelles").scroll_into_view_if_needed()
    capture("22_competences_nouvelles")


if __name__ == "__main__":
    main()
