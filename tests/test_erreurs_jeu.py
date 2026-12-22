"""T16 : erreurs du jeu expliquées (spec `docs/specs/erreurs-expliquees.md` §2 et §3) et fichiers désignés par
identifiant (`docs/securite/menaces.md` R-SEC-05, R-SEC-11).

Contrat fixé par ces tests :
- R-ER-20 : un message d'erreur du jeu porte ses trois phrases (Ce qui s'est passé / Pourquoi / Que faire), texte
  de la spec ; les tests cherchent chaque phrase dans les textes de la réponse, quelle que soit la forme du JSON
  (`detail` structuré ou non : au choix de Codo). Comparaison sans accents graves ni différence d'apostrophe.
- R-ER-21, R-SEC-11 : aucune réponse ne contient de trace, de texte d'exception, de chemin absolu ni le dossier
  personnel.
- R-SEC-05 : `/api/analyser`, `/api/lettre` (serveur.py:201-216) et `POST /api/parties` n'acceptent que les fichiers
  du jeu, désignés par identifiant : la valeur `chemin` donnée par `/api/accueil` (exemples) et par `/api/importer`
  est un identifiant, pas un chemin ; tout autre chemin (absolu, avec `..`, chemin absolu d'un exemple) : 404, sans
  ouvrir le fichier (ni `donnees.lire_csv`, ni `Partie.creer`).
- R-ER-15 : soumission sans `reponse` (M-ER-01) ou après une exécution en erreur (M-ER-02) : essai non compté.
"""
from __future__ import annotations

import io
import os
import re
import zipfile
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
MISSION_CODE = "s1.manquants"
"""Mission de code jouable sur titanic, qui lit la variable `reponse`."""

M_ER_01 = ("Le jeu n'a pas trouvé de réponse.",
           "Il lit la variable `reponse` après vos cellules, et elle n'existe pas.",
           "Rangez votre résultat dans `reponse` (`reponse = …`), exécutez la cellule, puis soumettez. "
           "Cet essai n'est pas compté.")
M_ER_02 = ("La dernière exécution s'est terminée par une erreur.",
           "Le jeu ne vérifie qu'un carnet qui s'exécute jusqu'au bout.",
           "Corrigez l'erreur signalée sous la cellule, puis soumettez. Cet essai n'est pas compté.")
M_ER_05 = ("Cette partie n'existe plus.", "Elle a été supprimée, ou son dossier a été déplacé.",
           "Revenez à l'accueil pour choisir une autre partie.")
M_ER_06 = ("Le fichier n'a pas pu être lu.",
           "Ses caractères ne sont dans aucun encodage reconnu (le fichier est peut-être un Excel renommé).",
           "Ouvrez-le dans votre tableur et enregistrez-le en « CSV UTF-8 ».")
M_ER_07 = ("Ce fichier est trop petit pour une mission.",
           "Il faut au moins 2 colonnes et 30 lignes pour explorer et entraîner un modèle.",
           "Choisissez un fichier plus complet ou un exemple.")
M_ER_08 = ("Cette colonne ne peut pas servir de cible",
           "Le jeu doit pouvoir prédire une valeur qui varie et qui a un sens.",
           "Choisissez une autre colonne ; les colonnes pièges sont signalées.")
M_ER_09 = ("Une erreur imprévue s'est produite dans le jeu.", "Ce n'est pas dû à votre code.",
           "Réessayez ; si elle revient, relancez le jeu. Votre partie est sauvegardée.")
M_ER_14 = ("Ce fichier est trop volumineux.",
           "Le jeu accepte les fichiers jusqu'à 100 Mo, pour rester fluide sur votre ordinateur.",
           "Choisissez un fichier plus petit, ou gardez seulement les lignes et les colonnes utiles.")
M_ER_15 = ("Ce fichier n'est pas un fichier CSV.",
           "Le jeu lit les tableaux enregistrés en texte (`.csv`, `.tsv` ou `.txt`) ; un classeur Excel (`.xlsx`, `.xls`) "
           "ou un autre document n'en est pas un.",
           "Ouvrez-le dans votre tableur, enregistrez-le en « CSV UTF-8 », puis importez ce nouveau fichier.")
M_ER_10 = ("Cette partie ne peut pas être ouverte.", "Son fichier de sauvegarde est abîmé.",
           "Vos autres parties ne sont pas touchées ; vous pouvez la supprimer depuis l'accueil.")


# ---------------------------------------------------------------------------
# Outils
# ---------------------------------------------------------------------------
def chaines(valeur):
    """Toutes les chaînes d'une valeur JSON (dictionnaires et listes parcourus)."""
    if isinstance(valeur, str):
        yield valeur
    elif isinstance(valeur, dict):
        for v in valeur.values():
            yield from chaines(v)
    elif isinstance(valeur, (list, tuple)):
        for v in valeur:
            yield from chaines(v)


def norme(texte: str) -> str:
    """Texte comparable : sans accents graves (rendus en code), apostrophes droites, espaces simples."""
    return re.sub(r"\s+", " ", texte.replace("`", "").replace("’", "'").replace("\u202f", " ")).strip()


def textes(r) -> str:
    """Tous les textes d'une réponse JSON, normalisés et mis bout à bout."""
    try:
        corps = r.json()
    except ValueError:
        return norme(r.text)
    return " | ".join(norme(t) for t in chaines(corps))


ACTIONS = (None, "reessayer", "relancer_noyau", "choisir_fichier", "accueil")


def assert_message(r, message: tuple[str, ...], ident: str) -> None:
    """R-ER-20 : les trois phrases du message `ident` figurent dans la réponse ; R-ER-24 (A-ER-09, ajouté à la revue
    après D-46) : il y est structuré, `{"id", "quoi", "pourquoi", "que_faire", "action", "code"}`, dans `detail`
    (réponse d'erreur) ou dans `message_jeu` (soumission non évaluée, R-ER-15)."""
    vus = textes(r)
    manquantes = [p for p in message if norme(p) not in vus]
    assert not manquantes, f"{ident} attendu (R-ER-20) ; phrases absentes : {manquantes} ; réponse : {vus[:400]}"
    corps = r.json()
    structure = next((corps[c] for c in ("detail", "message_jeu")
                      if isinstance(corps.get(c), dict) and corps[c].get("id") == ident), None)
    assert structure is not None, f"R-ER-24 : {ident} absent de `detail` et de `message_jeu` : {r.text[:300]}"
    for champ in ("quoi", "pourquoi", "que_faire"):
        assert isinstance(structure.get(champ), str) and structure[champ].strip(), f"R-ER-24, {ident} : `{champ}` vide"
    assert "action" in structure and structure["action"] in ACTIONS, f"R-ER-24, {ident} : action {structure.get('action')!r}"
    assert "code" in structure and (structure["code"] is None or re.fullmatch(r"E-[A-Z]+-\d{2}", structure["code"])), \
        f"R-ER-24, {ident} : code {structure.get('code')!r}"


def assert_sans_fuite(r, *interdits: str) -> None:
    """R-ER-21, R-SEC-11 : ni trace, ni chemin absolu, ni dossier personnel, ni texte d'exception témoin."""
    brut = r.text
    vus = textes(r)
    for motif in ("Traceback", "site-packages", str(Path.home()), str(RACINE), "\\\\Users\\\\", "C:\\\\", ".py\""):
        assert motif not in brut, f"R-SEC-11 : « {motif} » dans la réponse : {brut[:400]}"
    assert not re.search(r"(?<![A-Za-z])[A-Za-z]:[\\/]", vus), f"R-SEC-11 : chemin absolu dans la réponse : {vus[:400]}"
    for motif in interdits:
        assert motif not in vus, f"R-ER-21 : texte d'exception « {motif} » transmis au joueur : {vus[:400]}"


def exemple(client, nom: str = "titanic") -> str:
    """Valeur `chemin` d'un exemple, telle que l'accueil la donne (identifiant du fichier du jeu)."""
    r = client.get("/api/accueil")
    assert r.status_code == 200, r.text[:300]
    trouves = [e["chemin"] for e in r.json()["exemples"] if e["nom"] == nom]
    assert trouves, f"exemple {nom} absent de l'accueil"
    return trouves[0]


def csv_valide(dossier: Path, nom: str = "hors_du_jeu.csv") -> Path:
    """Un CSV lisible (40 lignes, 3 colonnes) hors des fichiers du jeu."""
    f = dossier / nom
    f.write_text("a,b,c\n" + "".join(f"{i},{i * 2},x{i % 3}\n" for i in range(40)), encoding="utf-8")
    return f


@pytest.fixture()
def espion(serveur, monkeypatch):
    """Relève toute lecture de fichier par `donnees.lire_csv` et toute création de partie."""
    vus = []
    lire = serveur.D.lire_csv
    creer = serveur.Partie.creer

    def lire_espion(chemin, *a, **k):
        vus.append(("lire_csv", str(chemin)))
        return lire(chemin, *a, **k)

    def creer_espion(chemin, *a, **k):
        vus.append(("creer", str(chemin)))
        return creer(chemin, *a, **k)

    monkeypatch.setattr(serveur.D, "lire_csv", lire_espion)
    monkeypatch.setattr(serveur.Partie, "creer", staticmethod(creer_espion))
    return vus


def appeler(client, route: str, chemin: str):
    """Appelle une des trois routes qui reçoivent un fichier."""
    corps = {"chemin": chemin}
    if route == "/api/parties":
        corps["cible"] = "a"
    return client.post(route, json=corps)


ROUTES = ("/api/analyser", "/api/lettre", "/api/parties")


# ---------------------------------------------------------------------------
# R-SEC-05 : fichiers du jeu désignés par identifiant
# ---------------------------------------------------------------------------
def test_rsec05_accueil_et_import_designent_les_fichiers_par_identifiant(client):
    """R-SEC-05 : la valeur `chemin` d'un exemple et d'un import n'est pas un chemin du disque."""
    for e in client.get("/api/accueil").json()["exemples"]:
        v = e["chemin"]
        assert not Path(v).is_absolute() and "/" not in v and "\\" not in v and ".." not in v, (
            f"R-SEC-05 : l'accueil désigne l'exemple {e['nom']} par un chemin : {v}")
    contenu = "a,b,c\n" + "".join(f"{i},{i * 2},x{i % 3}\n" for i in range(40))
    r = client.post("/api/importer", files={"fichier": ("mes ventes.csv", contenu.encode("utf-8"), "text/csv")})
    assert r.status_code == 200, r.text[:300]
    v = r.json()["chemin"]
    assert not Path(v).is_absolute() and "/" not in v and "\\" not in v and ".." not in v, (
        f"R-SEC-05 : l'import est désigné par un chemin : {v}")
    assert_sans_fuite(r)


@pytest.mark.parametrize("route", ROUTES)
def test_rsec05_identifiant_d_un_exemple_accepte(client, route):
    """R-SEC-05 (témoin) : l'identifiant donné par l'accueil est accepté par les trois routes."""
    corps = {"chemin": exemple(client)}
    if route == "/api/parties":
        corps["cible"] = "Survived"
    r = client.post(route, json=corps)
    assert r.status_code == 200, f"R-SEC-05 : {route} refuse l'identifiant d'un exemple : {r.text[:300]}"


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("sorte", ["absolu-hors-du-jeu", "relatif-avec-points", "absolu-d-un-exemple"])
def test_rsec05_autre_chemin_refuse_sans_lecture(client, espion, tmp_path, route, sorte):
    """R-SEC-05 : tout chemin qui n'est pas un identifiant du jeu : 404, fichier jamais ouvert."""
    dehors = csv_valide(tmp_path)
    chemin = {"absolu-hors-du-jeu": str(dehors),
              # « .. » quel que soit l'emplacement de `--basetemp` (sous le dossier courant, relpath n'en a pas)
              "relatif-avec-points": os.path.join("mission_data", "..", os.path.relpath(dehors, Path.cwd())),
              "absolu-d-un-exemple": str(RACINE / "exemples" / "titanic.csv")}[sorte]
    if sorte == "relatif-avec-points":
        assert ".." in chemin, f"témoin : chemin relatif sans « .. » : {chemin}"
    r = appeler(client, route, chemin)
    assert r.status_code == 404, f"R-SEC-05 : {route} accepte {sorte} ({r.status_code}) : {r.text[:200]}"
    assert not espion, f"R-SEC-05 : {route} a ouvert le fichier ({sorte}) : {espion}"
    assert_sans_fuite(r)


# ---------------------------------------------------------------------------
# R-ER-21, R-SEC-11 : erreurs du jeu classées et expliquées
# ---------------------------------------------------------------------------
def _excel_renomme() -> bytes:
    """Un classeur (archive zip, comme un .xlsx) : binaire, avec octets nuls."""
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as z:
        z.writestr("xl/workbook.xml", "<workbook>" + "x" * 2000 + "</workbook>")
        z.writestr("xl/worksheets/sheet1.xml", bytes(range(256)) * 20)
    return tampon.getvalue()


def test_rer21_binaire_renomme_csv_m_er_06(client):
    """A-ER-05 : un classeur renommé `.csv`, importé : M-ER-06, sans texte d'exception ni chemin."""
    r = client.post("/api/importer", files={"fichier": ("classeur.csv", _excel_renomme(), "text/csv")})
    assert r.status_code >= 400, f"un binaire est accepté comme CSV : {r.text[:200]}"
    assert_message(r, M_ER_06, "M-ER-06")
    assert_sans_fuite(r, "Lecture impossible", "Error", "codec", "decode")


def test_rer21_classeur_excel_depose_m_er_15(client):
    """M-ER-15 (revue T16, décision de Concepto) : un classeur `.xlsx` glissé sur l'accueil (le dépôt ne filtre pas
    l'extension, `accueil.js:90`) : M-ER-15, code `E-LECTURE-04`, bouton « Choisir un autre fichier » ; pas M-ER-12,
    dont le « Pourquoi » (lignes de longueurs différentes, séparateur) est faux pour un classeur."""
    r = client.post("/api/importer", files={"fichier": ("ventes.xlsx", _excel_renomme(), "application/octet-stream")})
    assert r.status_code == 400, r.text[:200]
    assert_message(r, M_ER_15, "M-ER-15")
    detail = r.json()["detail"]
    assert detail["code"] == "E-LECTURE-04" and detail["action"] == "choisir_fichier", detail


def test_m_er_14_texte_du_client_conforme_a_la_spec():
    """M-ER-14 (413, R-SEC-06), message propre au client (R-ER-23) : ses trois phrases sont celles de la spec
    (contrôle du texte de `outils.js` ; l'affichage est jugé sur captures)."""
    source = norme((RACINE / "mission_data" / "web" / "js" / "outils.js").read_text(encoding="utf-8"))
    absentes = [p for p in M_ER_14 if norme(p) not in source]
    assert not absentes, f"M-ER-14 : phrases absentes de outils.js : {absentes}"


def test_rer21_csv_trop_petit_m_er_07(client):
    """R-ER-20 : un CSV de 5 lignes : M-ER-07 (trois phrases)."""
    contenu = "a,b\n" + "".join(f"{i},{i}\n" for i in range(5))
    r = client.post("/api/importer", files={"fichier": ("petit.csv", contenu.encode("utf-8"), "text/csv")})
    assert r.status_code >= 400, r.text[:200]
    assert_message(r, M_ER_07, "M-ER-07")
    assert_sans_fuite(r)


def test_rsec11_creation_qui_echoue_m_er_08_sans_exception(client):
    """R-SEC-11 (serveur.py:233) : une création de partie qui échoue (cible absente du fichier) : M-ER-08, sans le
    texte de l'exception (« Impossible de créer la partie : … »)."""
    r = client.post("/api/parties", json={"chemin": exemple(client), "cible": "colonne_absente_xyz"})
    assert r.status_code >= 400, r.text[:200]
    assert_message(r, M_ER_08, "M-ER-08")
    assert_sans_fuite(r, "Impossible de créer la partie :", "KeyError", "Error")


def test_rsec11_verification_qui_plante_m_er_09_sans_exception(client, serveur, monkeypatch):
    """R-SEC-11 (serveur.py:339) : une vérification qui plante : M-ER-09, sans le texte de l'exception ; essai non
    compté."""
    pid = client.post("/api/parties", json={"chemin": exemple(client), "cible": "Survived"}).json()["id"]
    assert client.get(f"/api/parties/{pid}/missions/{MISSION_CODE}").status_code == 200
    temoin = f"panne interne {Path.home() / 'secret' / 'module.py'}"

    def planter(self, *a, **k):
        raise RuntimeError(temoin)

    monkeypatch.setattr(serveur.Partie, "soumettre", planter)
    r = client.post(f"/api/parties/{pid}/missions/{MISSION_CODE}/soumettre", json={})
    assert_message(r, M_ER_09, "M-ER-09")
    assert_sans_fuite(r, "panne interne", "RuntimeError", "La vérification n'a pas pu aboutir :")


def test_rer23_partie_introuvable_m_er_05(client):
    """R-ER-23 : partie inconnue : 404 avec M-ER-05."""
    r = client.get("/api/parties/partie-qui-n-existe-pas")
    assert r.status_code == 404, r.text[:200]
    assert_message(r, M_ER_05, "M-ER-05")


def test_rer21_partie_illisible_m_er_10(client, serveur):
    """R-ER-21 : une sauvegarde abîmée (`partie.json` illisible) : M-ER-10, sans trace ni chemin."""
    pid = client.post("/api/parties", json={"chemin": exemple(client), "cible": "Survived"}).json()["id"]
    p = serveur.registre.obtenir(pid)
    p.fermer()
    serveur.registre._parties.pop(pid, None)  # partie refermée : elle sera relue depuis le disque
    (p.dossier / "partie.json").write_text('{"id": "abime", "missions": {', encoding="utf-8")
    try:
        r = client.get(f"/api/parties/{pid}")
    except Exception as exc:  # le client de test relaie l'exception non traitée du serveur
        pytest.fail(f"M-ER-10 : sauvegarde abîmée non traitée par le serveur ({type(exc).__name__})")
    assert r.status_code >= 400, r.text[:200]
    assert_message(r, M_ER_10, "M-ER-10")
    assert_sans_fuite(r, "JSONDecodeError", "Expecting")


SOURCES_PERMISES = {
    ("noyau_worker.py", '"message": str(exc)'): "message de Python de la cellule, montré replié (R-ER-02)",
    ("rendu.py", "message = str(exc)"): "lu pour classer l'erreur, jamais envoyé tel quel",
    ("rendu.py", "<repr impossible"): "représentation d'un objet du joueur dont `__repr__` lève",
}
"""Occurrences de texte d'exception permises : (fichier, extrait de la ligne) → raison."""


def test_a_er_05_aucun_texte_d_exception_envoye_au_client():
    """A-ER-05, R-SEC-11 : dans `mission_data/`, aucun `{exc}`, `str(exc)` ni `repr(exc)` dans un message, hors des
    occurrences permises (`SOURCES_PERMISES`). Couvre serveur, partie, noyau et les verdicts des missions."""
    motif = re.compile(r"\{exc(![rs])?\}|\bstr\(exc\)|\brepr\(exc\)")
    trouves = []
    for f in sorted((RACINE / "mission_data").rglob("*.py")):
        for n, ligne in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if motif.search(ligne) and not any(f.name == nom and extrait in ligne
                                               for nom, extrait in SOURCES_PERMISES):
                trouves.append(f"{f.relative_to(RACINE)}:{n}: {ligne.strip()[:110]}")
    assert not trouves, "A-ER-05 : textes d'exception envoyés au joueur :\n" + "\n".join(trouves)


# ---------------------------------------------------------------------------
# R-ER-15 : soumissions impossibles à évaluer, non comptées
# ---------------------------------------------------------------------------
def test_a_er_04_soumission_sans_reponse_puis_apres_erreur(client):
    """A-ER-04 : sans `reponse` : M-ER-01 ; après une cellule en erreur : M-ER-02 ; essais et score inchangés."""
    pid = client.post("/api/parties", json={"chemin": exemple(client), "cible": "Survived"}).json()["id"]
    base = f"/api/parties/{pid}/missions/{MISSION_CODE}"
    assert client.get(base).status_code == 200
    executer = f"/api/parties/{pid}/executer"

    assert client.post(executer, json={"code": "total = 1", "mission": MISSION_CODE, "cellules": ["total = 1"]}
                       ).json()["ok"]
    r = client.post(f"{base}/soumettre", json={})
    assert r.status_code == 200, r.text[:300]
    assert_message(r, M_ER_01, "M-ER-01")
    assert r.json()["suivi"]["essais"] == 0 and r.json()["suivi"]["score"] == 0, f"R-ER-15 : {r.json()['suivi']}"

    cellules = ["reponse = 1", "1 / 0"]
    assert client.post(executer, json={"code": cellules[0], "mission": MISSION_CODE, "cellules": cellules}).json()["ok"]
    assert not client.post(executer, json={"code": cellules[1], "mission": MISSION_CODE, "cellules": cellules}
                           ).json()["ok"]
    r = client.post(f"{base}/soumettre", json={})
    assert r.status_code == 200, r.text[:300]
    assert_message(r, M_ER_02, "M-ER-02")
    assert r.json()["suivi"]["essais"] == 0 and r.json()["suivi"]["score"] == 0, f"R-ER-15 : {r.json()['suivi']}"
