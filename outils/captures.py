"""Parcours de l'application réelle dans un navigateur, avec captures d'écran.

Usage : python outils/captures.py [dossier_captures]
Le serveur est lancé avec un dossier de sauvegarde temporaire (aucune partie réelle touchée). Le parcours ouvre
l'adresse à secret que le serveur affiche au lancement (R-SEC-02), comme le navigateur du joueur.
"""
from __future__ import annotations

import json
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


LARGEURS = (1280, 900)
"""Largeurs (px) des captures des écrans du récit : bureau, et fenêtre étroite (la mise en page doit tenir)."""

HAUTEUR = 800


class Captures:
    """Prend les captures d'un parcours, numérotées dans l'ordre où elles sont prises (`01_nom.png`, `02_nom.png`…).

    La numérotation automatique évite de renuméroter à la main quand on insère un écran dans le parcours. Une
    capture à plusieurs largeurs donne `NN_nom.png` pour la première et `NN_nom_<largeur>.png` pour les autres.
    """

    def __init__(self, page, sortie: Path) -> None:
        self.page = page
        self.sortie = sortie
        self.numero = 0

    def __call__(self, nom: str, largeurs: tuple[int, ...] = LARGEURS[:1], plein: bool = False) -> None:
        """Photographie la page ; pour chaque largeur de `largeurs`, redimensionne la fenêtre puis la rétablit."""
        self.numero += 1
        initiale = self.page.viewport_size
        for k, largeur in enumerate(largeurs):
            self.page.set_viewport_size({"width": largeur, "height": HAUTEUR})
            self.page.wait_for_timeout(400)
            suffixe = "" if k == 0 else f"_{largeur}"
            self.page.screenshot(path=str(self.sortie / f"{self.numero:02d}_{nom}{suffixe}.png"), full_page=plein)
            print("capture", f"{self.numero:02d}_{nom}{suffixe}", flush=True)
        self.page.set_viewport_size(initiale)


def passer_introduction(page) -> None:
    """Passe l'introduction du premier lancement et attend l'accueil (R-SC-05)."""
    page.wait_for_selector(".intro")
    page.click("[data-passer]")
    page.wait_for_selector(".accueil")


def ouvrir_dossier(page, organisation: str, capture=None, cible: str | None = None) -> None:
    """De l'accueil à la carte : dossier de `organisation`, lettre, cadrage, ordre de mission, « Commencer ».

    `capture`, s'il est donné, photographie la lettre, le cadrage et l'ordre de mission ; `cible` choisit une colonne
    autre que celle que le jeu suggère. La partie est créée par le clic sur « Établir l'ordre de mission » : on
    attend donc l'ordre de mission, pas seulement le clic, avant de continuer.
    """
    page.click(f".dossier-carte:has-text('{organisation}')")
    page.wait_for_selector("[data-cadrage]")
    if capture:
        capture("lettre_client", LARGEURS)
    page.click("[data-cadrage]")
    page.wait_for_selector(".colonne")
    if cible:
        page.click(f".colonne[data-col='{cible}']")
    if capture:
        capture("cadrage", LARGEURS)
    page.click("#lancer")
    page.wait_for_selector(".ordre", timeout=120000)
    if capture:
        capture("ordre_mission", LARGEURS)
    page.click("[data-carte]")
    page.wait_for_selector(".tuile", timeout=120000)


def main() -> None:
    SORTIE.mkdir(parents=True, exist_ok=True)
    port = port_libre()
    env = dict(os.environ, MISSION_DATA_SAUVEGARDES=tempfile.mkdtemp(prefix="md_captures_"), PYTHONUTF8="1")
    serveur, adresse = lancer_serveur(port, env)
    url = f"http://127.0.0.1:{port}"
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch(channel="msedge")
            page = nav.new_page(viewport={"width": LARGEURS[0], "height": HAUTEUR})
            erreurs = []
            page.on("pageerror", lambda e: erreurs.append(str(e)))
            page.on("dialog", lambda d: d.accept())
            page.on("console", lambda m: erreurs.append(m.text) if m.type == "error" else None)
            capture = Captures(page, SORTIE)

            try:
                page.goto(adresse)  # ouvre la session ; la page range le jeton du fragment #session= (R-SEC-02), puis affiche l'introduction (premier lancement)
                parcours(page, url, capture)
                capture_session_expiree(nav, url, capture)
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


def parcours_introduction_et_accueil(page, capture) -> None:
    """Premier lancement : les trois volets de l'introduction (R-SC-05), puis l'accueil en dossiers clients (R-SC-06)."""
    page.wait_for_selector(".intro")
    for volet in ("introduction_1", "introduction_2", "introduction_3"):
        capture(volet, LARGEURS)
        page.click("[data-suivant]")
    page.wait_for_selector(".accueil")
    capture("accueil", LARGEURS)


def parcours_fichier_importe(page, capture) -> None:
    """Un CSV apporté par le joueur : fiche du dossier (R-SC-07) remplie, puis la lettre construite d'après elle."""
    page.locator("input[type=file]").set_input_files(str(RACINE / "tests" / "jeux" / "vins.csv"))
    page.wait_for_selector("#f-client", timeout=120000)
    capture("fiche_dossier", LARGEURS)
    page.fill("#f-client", "Domaine des Trois Chênes")
    page.select_option("#f-secteur", "commerce")
    page.fill("#f-ligne", "un vin")
    page.select_option("#f-decision", "fixer un prix")
    page.click("button[type=submit]")
    page.wait_for_selector("[data-cadrage]")
    capture("lettre_fichier_importe", LARGEURS)
    page.goto(page.url.split("#")[0] + "#/")
    page.wait_for_selector(".accueil")


def soumettre_soutenance(page, url: str, pid: str, mid: str) -> None:
    """Ouvre la soutenance `mid` et la soumet à l'écran avec la solution officielle : le jury répond.

    Les réponses d'une soutenance sont des choix et des nombres que seul le serveur connaît. `/solution` les donne
    (et ramène le score à 0 : sans importance pour une capture) ; la soumission du bouton « Soumettre » est
    interceptée pour y mettre ces réponses, ce qui évite de remplir tout le formulaire question par question.
    """
    page.goto(f"{url}/#/p/{pid}/m/{mid}")
    page.wait_for_selector(".jury-bande")
    reponses = page.evaluate("""async ([pid, mid]) => {
        const h = { "X-Mission-Data": "1", "Content-Type": "application/json" };
        const jeton = localStorage.getItem("mission_data_jeton");
        if (jeton) h["X-Mission-Jeton"] = jeton;
        const rep = await fetch(`/api/parties/${pid}/missions/${mid}/solution`, { method: "POST", headers: h, body: "{}" });
        return (await rep.json()).solution;
    }""", [pid, mid])
    motif = f"**/api/parties/{pid}/missions/{mid}/soumettre"
    page.route(motif, lambda route: route.continue_(post_data=json.dumps({"reponses": reponses})))
    page.click("[data-a=soumettre]")
    page.wait_for_selector(".jury-retour", timeout=60000)
    page.unroute(motif)


def parcours(page, url, capture):
    parcours_introduction_et_accueil(page, capture)
    parcours_fichier_importe(page, capture)

    ouvrir_dossier(page, "Mutuelle Horizon Santé", capture)
    capture("carte_recit", LARGEURS)

    page.click(".tuile >> nth=0")
    page.wait_for_selector(".bulle-ines")
    capture("bulle_ines", LARGEURS)
    page.click(".bulle-ines [data-vu]")
    page.wait_for_selector(".cm-editor")
    capture("mission_charger")

    # mauvaise réponse
    ed = page.locator(".cm-content").first
    ed.click()
    page.keyboard.press("Control+A")
    page.keyboard.type("df_brut = pd.read_csv(CHEMIN, nrows=50)\ndf_brut.head()")
    page.keyboard.press("Shift+Enter")
    page.wait_for_selector(".so-df-boite", timeout=60000)
    page.click("[data-a=soumettre]")
    page.wait_for_selector(".verdict.ko", timeout=60000)
    capture("mission_echec")

    page.click("[data-a=indice]")
    page.wait_for_selector(".indice")
    ed.click()
    page.keyboard.press("Control+A")
    page.keyboard.type("df_brut = pd.read_csv(CHEMIN)\ndf_brut.head()")
    page.keyboard.press("Control+Enter")
    page.wait_for_timeout(1500)
    page.click("[data-a=soumettre]")
    page.wait_for_selector(".verdict.ok", timeout=60000)
    capture("mission_reussie")

    pid = page.url.split("/p/")[1].split("/")[0]
    page.goto(f"{url}/#/p/{pid}/m/s1.graph_distribution")
    page.wait_for_selector(".cm-editor")
    page.click("[data-a=solution]")
    page.wait_for_selector(".modale")
    capture("solution")
    page.click("[data-a=inserer]")
    page.locator(".cellule").last.locator(".cm-content").click()
    page.keyboard.press("Shift+Enter")
    page.wait_for_selector(".sortie img", timeout=60000)
    page.click("[data-a=vars]")
    page.wait_for_selector(".variable")
    capture("figure_variables")

    page.goto(f"{url}/#/p/{pid}/m/s1.constats")
    page.wait_for_selector(".constat-ligne")
    capture("constats")

    page.goto(f"{url}/#/p/{pid}/m/s2.roles")
    page.wait_for_selector(".table-roles")
    capture("roles")

    page.goto(f"{url}/#/p/{pid}/m/s1.soutenance")
    page.wait_for_selector(".jury-bande")
    capture("soutenance")
    soumettre_soutenance(page, url, pid, "s1.soutenance")
    capture("retour_jury", LARGEURS)
    page.click(".modale [data-fermer] >> text=Continuer")

    page.goto(f"{url}/#/p/{pid}/competences")
    page.wait_for_selector(".domaine-carte")
    capture("competences")

    page.goto(f"{url}/#/p/{pid}/donnees?vue=brut")
    page.wait_for_selector("table.donnees")
    capture("donnees")

    page.goto(f"{url}/#/p/{pid}")
    page.wait_for_selector(".tuile")
    capture("carte_apres", LARGEURS)

    # sans colonne de dates, le chapitre Séries temporelles explique pourquoi il est fermé
    page.goto(f"{url}/#/p/{pid}/m/ts.serie")
    page.wait_for_selector(".indispo-page")
    capture("serie_indisponible")

    # soutenance finale : le jury répond, puis la lettre de livraison du client (R-SC-13)
    soumettre_soutenance(page, url, pid, "s3.soutenance")
    capture("retour_jury_final", LARGEURS)
    page.click(".modale a:has-text('Lire la lettre du client')")
    page.wait_for_selector(".epilogue")
    capture("epilogue", LARGEURS, plein=True)

    parcours_cours_009_013(page, url, capture)


def capture_session_expiree(nav, url: str, capture) -> None:
    """C-13 : un onglet sans la session du lancement (favori, jeu redémarré) explique qu'il faut relancer le jeu."""
    contexte = nav.new_context(viewport={"width": LARGEURS[0], "height": HAUTEUR})  # cookies vierges
    page = contexte.new_page()
    page.goto(url)
    page.wait_for_selector(".session-expiree")
    suite = Captures(page, SORTIE)
    suite.numero = capture.numero
    suite("session_expiree")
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
    page.wait_for_selector(".accueil")
    ouvrir_dossier(page, "Fournil Saint-Martin", cible="ventes")
    page.locator(".chapitre", has_text="Non supervisé").scroll_into_view_if_needed()
    page.mouse.wheel(0, 250)
    capture("carte_nouveaux_chapitres")
    pid = page.url.split("/p/")[1].split("/")[0]

    executer_solution(page, "ns.coude", url, pid)
    capture("coude")

    page.goto(f"{url}/#/p/{pid}/m/ns.segmentation")
    page.wait_for_selector("table")
    capture("segmentation")

    page.goto(f"{url}/#/p/{pid}/m/prod.psi")
    page.wait_for_selector(".cm-editor")
    capture("psi")

    executer_solution(page, "ts.decomposition", url, pid)
    capture("decomposition")

    page.goto(f"{url}/#/p/{pid}/m/rc.choix")
    page.wait_for_selector("table", timeout=240000)
    capture("reco_choix")

    page.goto(f"{url}/#/p/{pid}/competences")
    page.wait_for_selector(".domaine-carte")
    page.locator(".domaine-carte", has_text="Séries temporelles").scroll_into_view_if_needed()
    capture("competences_nouvelles")


if __name__ == "__main__":
    main()
