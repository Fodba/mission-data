"""Parcours de l'application réelle dans un navigateur, avec captures d'écran.

Usage : python outils/captures.py [dossier_captures]
Le serveur est lancé avec un dossier de sauvegarde temporaire (aucune partie réelle touchée). Le parcours ouvre
l'adresse à secret que le serveur affiche au lancement (R-SEC-02), comme le navigateur du joueur.
"""
from __future__ import annotations

import os
import queue
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
from collections import deque
from pathlib import Path

from playwright.sync_api import sync_playwright

RACINE = Path(__file__).resolve().parent.parent
SORTIE = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "captures"


def port_libre() -> int:
    """Port local libre choisi par le système, pour ne jamais gêner un jeu déjà lancé."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


DELAI_DEMARRAGE = 60.0
"""Secondes laissées au serveur pour afficher son adresse puis accepter les connexions."""

ADRESSE_LANCEMENT = re.compile(r"http://127\.0\.0\.1:\d+/\?jeton=[\w-]+")


class ServeurLance:
    """Jeu lancé en sous-processus pour un parcours : son adresse à secret, ses consoles, son arrêt.

    Les deux consoles du serveur sont lues en continu par des fils dédiés, du lancement à l'arrêt : un tube que
    personne ne vide finit par se remplir, et le serveur, bloqué sur son écriture, se figerait en pleine campagne.
    La sortie standard ne sert qu'à trouver l'adresse ; la sortie d'erreur est gardée (ses dernières lignes) pour
    signaler une trace d'erreur du serveur à la fin du parcours.
    """

    def __init__(self, processus: subprocess.Popen) -> None:
        self.processus = processus
        self._adresses: queue.Queue[str | None] = queue.Queue()
        self._erreurs: deque[str] = deque(maxlen=400)
        self._fils = [threading.Thread(target=self._lire_sortie, daemon=True),
                      threading.Thread(target=self._lire_erreurs, daemon=True)]
        for fil in self._fils:
            fil.start()

    def _lire_sortie(self) -> None:
        """Vide la sortie standard ; y repère l'adresse de lancement. `None` signale la fin de la sortie."""
        for ligne in self.processus.stdout:
            trouve = ADRESSE_LANCEMENT.search(ligne)
            if trouve:
                self._adresses.put(trouve.group(0))
        self._adresses.put(None)

    def _lire_erreurs(self) -> None:
        """Vide la sortie d'erreur en n'en gardant que les dernières lignes."""
        for ligne in self.processus.stderr:
            self._erreurs.append(ligne)

    def attendre_adresse(self, port: int) -> str:
        """Rend l'adresse à secret une fois le port ouvert ; lève `RuntimeError` au-delà de `DELAI_DEMARRAGE`.

        L'adresse est affichée avant que le serveur écoute : on attend ensuite que le port accepte une connexion.
        """
        fin = time.monotonic() + DELAI_DEMARRAGE
        try:
            adresse = self._adresses.get(timeout=DELAI_DEMARRAGE)
        except queue.Empty:
            raise RuntimeError(f"le serveur n'a pas donné son adresse en {DELAI_DEMARRAGE:.0f} s") from None
        if adresse is None:
            raise RuntimeError("le serveur s'est arrêté sans donner son adresse")
        while True:
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
                return adresse
            except OSError:
                if self.processus.poll() is not None:
                    raise RuntimeError("le serveur s'est arrêté avant d'écouter son port") from None
                if time.monotonic() > fin:
                    raise RuntimeError(f"le port {port} ne répond pas après {DELAI_DEMARRAGE:.0f} s") from None
                time.sleep(0.5)

    def arreter(self) -> str:
        """Arrête le serveur (de force s'il ne s'arrête pas en 10 s) et rend la fin de sa sortie d'erreur."""
        self.processus.terminate()
        try:
            self.processus.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.processus.kill()
            self.processus.wait()
        for fil in self._fils:
            fil.join(timeout=5)
        return "".join(self._erreurs)[-3000:]


def lancer_serveur(port: int, env: dict) -> tuple[ServeurLance, str]:
    """Lance le jeu sans navigateur ; rend le serveur et l'adresse à secret lue dans sa console, port ouvert.

    L'adresse `http://127.0.0.1:<port>/?jeton=<secret>` ouvre la session du lancement ; sans elle, l'API répond 401.
    En cas d'échec du démarrage, le serveur est arrêté et l'erreur cite la fin de sa sortie d'erreur.
    """
    serveur = ServeurLance(subprocess.Popen(
        [sys.executable, "-m", "mission_data", "--port", str(port), "--sans-navigateur"],
        cwd=RACINE, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, encoding="utf-8", errors="replace"))
    try:
        return serveur, serveur.attendre_adresse(port)
    except RuntimeError as echec:
        raise RuntimeError(f"{echec} :\n{serveur.arreter()}") from None


def signaler_erreurs_serveur(serveur: ServeurLance) -> None:
    """Arrête le serveur et affiche sa sortie d'erreur si elle contient une trace d'erreur Python."""
    err = serveur.arreter()
    if "Traceback" in err:
        print("ERREURS SERVEUR :\n", err)


def main() -> None:
    SORTIE.mkdir(parents=True, exist_ok=True)
    port = port_libre()
    env = dict(os.environ, MISSION_DATA_SAUVEGARDES=tempfile.mkdtemp(prefix="md_captures_"), PYTHONUTF8="1")
    serveur, adresse = lancer_serveur(port, env)
    url = f"http://127.0.0.1:{port}"
    try:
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
                page.goto(adresse)  # ouvre la session ; la page range le jeton du fragment #session= (R-SEC-02), puis affiche l'accueil
                parcours(page, url, capture)
                capture_session_expiree(nav, url)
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
        signaler_erreurs_serveur(serveur)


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
            page.wait_for_selector(".so-df-boite", timeout=60000)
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


def capture_session_expiree(nav, url: str) -> None:
    """C-13 : un onglet sans la session du lancement (favori, jeu redémarré) explique qu'il faut relancer le jeu."""
    contexte = nav.new_context(viewport={"width": 1440, "height": 900})  # cookies vierges
    page = contexte.new_page()
    page.goto(url)
    page.wait_for_selector(".session-expiree")
    page.wait_for_timeout(400)
    page.screenshot(path=str(SORTIE / "23_session_expiree.png"))
    print("capture 23_session_expiree")
    contexte.close()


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
