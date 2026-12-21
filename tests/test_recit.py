"""Scénario et introduction (T17, EF-18) : contrat de l'API, d'après docs/specs/scenario-intro.md (R-SC-01 à 18,
A-SC-01 à 04). Les écrans eux-mêmes sont essayés dans `test_parcours_recit.py` et jugés sur captures (A-SC-05).

Contrat fixé par ces tests pour le code (tout texte rendu est du texte brut : l'interface l'échappe, R-SEC-09) :

Contenu
- `mission_data/dossiers/<exemple>.json` (assurance, titanic, ventes ; R-SC-15) : `organisation`, `secteur`,
  `interlocuteur` {`nom`, `fonction`}, `ligne` (« un assuré »), `colonnes` {colonne du CSV: sens en mots simples,
  toutes les colonnes}, `question`, `decision`, `cible`, `lettre` (texte ou liste de paragraphes).
- Un fichier est un exemple s'il est dans `exemples/` (pas d'après son nom : un `assurance.csv` importé n'en est
  pas un, R-SC-16).

Préférences (R-SC-05, A-SC-01)
- `GET /api/preferences` → `{"introduction_vue": bool}` (faux au premier lancement).
- `POST /api/preferences` `{"introduction_vue": true}` → mêmes champs ; schéma fermé (clé inconnue, valeur non
  booléenne : 422) ; enregistré dans le dossier des sauvegardes, hors partie, gardé d'un lancement à l'autre.

Fiche du dossier (R-SC-07, fichier importé) : objet `fiche`, tout facultatif (absent, `null` ou `""`) :
  `client` (80 car. max), `secteur` (« santé », « assurance », « commerce », « industrie », « transport »,
  « énergie », « finance », « éducation », « sport », « public », « autre »), `ligne` (« un patient »),
  `decision` (« fixer un prix », « prévoir une demande », « repérer un risque », « cibler une action »,
  « comprendre un phénomène », « autre »), `decision_autre` (120 car. max). Hors liste, trop long ou clé
  inconnue : 422, rien n'est créé.

Lettre du client (R-SC-08) : objet `{"expediteur": {"nom", "fonction", "organisation"}, "objet": str,
  "paragraphes": [str], "note": [str]}` (`note` : la note d'Inès Garnier). Cabinet nommé (R-SC-01), délai de
  trois semaines, fichier brut annoncé (doublons, « c'est normal »). Sans fiche : formules neutres, aucun champ
  vide ni `{…}`, aucun fait inventé (R-SC-16).

Points d'accès
- `GET /api/accueil` : chaque exemple a `dossier` {`organisation`, `secteur`, `interlocuteur`, `ligne`,
  `question`, `decision`, `cible`} ; chaque partie a `client` et `question` (R-SC-06).
- `POST /api/analyser` et `POST /api/importer` : `dossier` (le dossier de l'exemple, `colonnes` comprises ;
  `null` pour un fichier importé). La cible suggérée au cadrage est `dossier.cible` (R-SC-09).
- `POST /api/lettre` `{"chemin", "fiche"?}` → `{"dossier", "lettre"}` : la lettre avant le cadrage.
- `POST /api/parties` accepte `fiche` (fichier importé) ; `PUT /api/parties/{pid}/fiche` (corps : la fiche) la
  modifie depuis la carte.
- `GET /api/parties/{pid}` (carte) ajoute : `dossier` (résolu : `organisation`, `interlocuteur`, `ligne`,
  `question`, `decision`, `cible` ; fichier importé sans fiche : « Votre client », « Direction métier ») ;
  `lettre` ; `ordre` (R-SC-10 : `client`, `question` (cible et sa nature en mots simples, « un nombre » en
  régression), `deductions` [str] (tâche, annexe, colonnes pièges nommées), `semaines` [{`numero`, `objectif`,
  `soutenance`}] × 3, `bareme` str) ; `semaine` (1 à 3 : première semaine dont la soutenance n'est pas réussie ;
  `null` ensuite) ; `epilogue` (`null` avant la soutenance finale réussie). Chaque chapitre ajoute `recit`
  (phrase de R-SC-14), `bulle` (2 ou 3 phrases d'Inès), `bulle_vue` (bool), `jury` (`null` tant que la
  soutenance du chapitre n'est pas réussie). Chaque mission ajoute `personne` {`nom`, `role`} (R-SC-18).
- `GET /api/parties/{pid}/missions/{mid}` ajoute `personne` (R-SC-18).
- `GET /api/parties/{pid}/donnees` ajoute `sens` {colonne: sens} (`{}` pour un fichier importé, R-SC-15).
- `POST /api/parties/{pid}/chapitres/{cid}/vu` : bulle vue (drapeau dans `partie.json`) ; chapitre inconnu : 404.
- `POST …/missions/<semaine>.soutenance/soumettre` réussie : `jury` = {`membres`: [{`nom`, `role`, `texte`}] ×
  3 (Inès Garnier, la data scientist senior, l'interlocuteur du client), `suite`: str} ; pour la soutenance
  finale, aussi `epilogue` = {`lettre` (forme ci-dessus), `bilan` {`missions`, `xp`, `competences`},
  `invitation`: str}. Les mêmes objets restent relisibles dans la carte.
- Une partie créée avant T17 (sans `dossier`) s'ouvre toujours, en formules neutres.
"""
from __future__ import annotations

import importlib
import json
import re
from pathlib import Path

import pytest

from mission_data.missions import PAR_ID
from mission_data.partie import COUT_ESSAI, COUT_INDICE, POINTS_BASE
from .conftest import client_securise

RACINE = Path(__file__).resolve().parents[1]
JEUX = Path(__file__).parent / "jeux"
DOSSIERS = RACINE / "mission_data" / "dossiers"

# R-SC-15 : tableau des dossiers d'exemple (fragments attendus, comparés en minuscules).
EXEMPLES = {
    "assurance": {"organisation": "Mutuelle Horizon Santé", "nom": "Marc Roussel", "fonction": "directeur technique",
                  "ligne": "assuré", "cible": "charges",
                  "lettre": ("frais médicaux", "tarif")},
    "titanic": {"organisation": "Fondation Mémoire de l'Atlantique", "nom": "Claire Vasseur",
                "fonction": "conservatrice", "ligne": "passager", "cible": "Survived",
                "lettre": ("survécu", "exposition")},
    "ventes": {"organisation": "Fournil Saint-Martin", "nom": "Julien Morel", "fonction": "gérant",
               "ligne": "journée", "cible": "ventes",
               "lettre": ("demain", "jeter")},
}

# R-SC-14 : phrase de chaque chapitre ; `{lignes}` pour le non supervisé.
RECITS = {
    "s1": "Le client veut d'abord savoir ce que contient son fichier et s'il est fiable.",
    "s2": "Le fichier est propre : préparons-le pour un modèle et posons une première prévision, simple et honnête.",
    "s3": "Améliorons le modèle, comparons les candidats et rendons une recommandation que le client peut défendre.",
    "annexe": "Le client a lu notre rapport ; il pose des questions plus pointues.",
    "atelier": "Le client veut pouvoir refaire le calcul lui-même : on lui livre un outil propre.",
    "nonsup": "Le client voudrait des groupes parmi ses {lignes} pour adapter son offre.",
    "prod": "Le modèle tourne chez le client depuis quelques mois : est-il toujours fiable ?",
    "temps": "Le client veut prévoir les prochaines semaines.",
    "reco": "Le client veut proposer à chacun ce qui lui conviendra le mieux.",
}

MOTS_DES_EXEMPLES = ("mutuelle", "horizon", "assuré", "titanic", "fondation", "fournil", "boulangerie",
                     "marc roussel", "claire vasseur", "julien morel")


# ---------------------------------------------------------------------------
# Aides
# ---------------------------------------------------------------------------
def norm(texte: str) -> str:
    """Apostrophes et espaces typographiques ramenées à leur forme simple, pour comparer des phrases."""
    return (texte.replace("\u2019", "'").replace("\u00a0", " ").replace("\u202f", " ")
            .replace("\u2009", " "))


def textes(obj) -> list[str]:
    """Toutes les chaînes d'un objet JSON (valeurs seulement), dans l'ordre."""
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        return [t for v in obj.values() for t in textes(v)]
    if isinstance(obj, list):
        return [t for v in obj for t in textes(v)]
    return []


def texte(obj) -> str:
    return norm(" ".join(textes(obj)))


def sans_trou(obj, quoi: str) -> None:
    """R-SC-16, A-SC-03 : aucun champ vide ni modèle non rempli dans un texte montré au joueur."""
    chaines = textes(obj)
    assert chaines, f"{quoi} : aucun texte"
    for s in chaines:
        s = norm(s)
        assert s.strip(), f"{quoi} : texte vide"
        assert "{" not in s and "}" not in s, f"{quoi} : modèle non rempli : {s!r}"
        assert not re.search(r"\b(None|null|undefined|NaN|nan)\b", s), f"{quoi} : valeur vide affichée : {s!r}"
        assert "  " not in s.strip() and " ," not in s and " ." not in s, f"{quoi} : trou dans la phrase : {s!r}"
        assert not re.search(r"«\s*»|\"\s*\"|\(\s*\)", s), f"{quoi} : guillemets vides : {s!r}"


def phrases(s: str) -> int:
    return len(re.findall(r"[.!?…](?=\s|$)", norm(s).strip()))


def exemple(client, nom: str) -> dict:
    r = client.get("/api/accueil")
    assert r.status_code == 200, r.text
    return next(x for x in r.json()["exemples"] if x["nom"] == nom)


def creer(client, chemin: str, cible: str, **extra) -> str:
    r = client.post("/api/parties", json={"chemin": chemin, "cible": cible, **extra})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def partie_exemple(client, nom: str, cible: str | None = None) -> str:
    x = exemple(client, nom)
    return creer(client, x["chemin"], cible or EXEMPLES[nom]["cible"])


def importer(client, fichier: str = "vins.csv") -> dict:
    with (JEUX / fichier).open("rb") as f:
        r = client.post("/api/importer", files={"fichier": (fichier, f, "text/csv")})
    assert r.status_code == 200, r.text
    return r.json()


def partie_importee(client, fiche: dict | None = None, fichier: str = "vins.csv") -> tuple[str, dict]:
    a = importer(client, fichier)
    extra = {"fiche": fiche} if fiche is not None else {}
    return creer(client, a["chemin"], a["cibles"][0]["nom"], **extra), a


def carte(client, pid: str) -> dict:
    r = client.get(f"/api/parties/{pid}")
    assert r.status_code == 200, r.text
    return r.json()


def chapitre(c: dict, cid: str) -> dict:
    return next(ch for ch in c["chapitres"] if ch["id"] == cid)


def _sans_calcul(ctx) -> None:
    """Remplace le préchauffage pendant ces tests."""


@pytest.fixture(autouse=True)
def sans_prechauffage(serveur, monkeypatch):
    """Le préchauffage (références calculées en arrière-plan à l'ouverture d'une partie) n'entre pas dans le
    récit ; laissé actif, chaque partie créée lance des calculs lourds qui s'empilent d'un test à l'autre, sur une
    machine qui a peu de mémoire. Les références restent calculées à la demande (soutenances comprises)."""
    monkeypatch.setattr(serveur, "prechauffer", _sans_calcul)


def relancer(serveur):
    """Second lancement du jeu sur les mêmes sauvegardes : modules rechargés, nouvelle session."""
    serveur.registre.fermer_tout()
    import mission_data.partie as P
    importlib.reload(P)
    importlib.reload(serveur)
    serveur.prechauffer = _sans_calcul  # le rechargement a rendu le vrai ; le monkeypatch le remettra à la fin
    return client_securise(serveur)


def reussir_soutenance(serveur, client, pid: str, mid: str) -> dict:
    """Soumet la solution officielle d'une soutenance (missions de décision : pas de noyau)."""
    ctx = serveur.registre.obtenir(pid).ctx
    reponses = PAR_ID[mid].solution(ctx)
    r = client.post(f"/api/parties/{pid}/missions/{mid}/soumettre", json={"reponses": reponses})
    assert r.status_code == 200, r.text
    v = r.json()
    assert v["ok"], v["message"]
    return v


# ---------------------------------------------------------------------------
# R-SC-05, A-SC-01 : introduction vue une fois par installation
# ---------------------------------------------------------------------------
def test_a_sc_01_premier_lancement_introduction_pas_encore_vue(client):
    r = client.get("/api/preferences")
    assert r.status_code == 200, r.text
    assert r.json() == {"introduction_vue": False}


def test_a_sc_01_introduction_vue_gardee_au_second_lancement(serveur, client, tmp_path):
    sauvegardes = tmp_path / "sauvegardes"
    avant = set(sauvegardes.rglob("*")) if sauvegardes.exists() else set()
    r = client.post("/api/preferences", json={"introduction_vue": True})
    assert r.status_code == 200, r.text
    assert r.json()["introduction_vue"] is True
    assert set(sauvegardes.rglob("*")) - avant, "R-SC-05 : la préférence doit être écrite dans sauvegardes/"
    with relancer(serveur) as c2:
        assert c2.get("/api/preferences").json() == {"introduction_vue": True}
        assert c2.get("/api/accueil").json()["parties"] == [], "la préférence n'est pas une partie"


@pytest.mark.parametrize("corps", [{"introduction_vue": "oui"}, {"introduction_vue": True, "theme": "sombre"}, {}])
def test_r_sc_05_preferences_schema_ferme(client, corps):
    r = client.post("/api/preferences", json=corps)
    assert r.status_code == 422, r.text
    assert client.get("/api/preferences").json() == {"introduction_vue": False}


# ---------------------------------------------------------------------------
# R-SC-15 : dossiers rédigés des exemples
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("nom", sorted(EXEMPLES))
def test_r_sc_15_dossier_de_l_exemple_complet(nom):
    chemin = DOSSIERS / f"{nom}.json"
    assert chemin.exists(), f"R-SC-15 : {chemin.relative_to(RACINE)} manque"
    d = json.loads(chemin.read_text(encoding="utf-8"))
    attendu = EXEMPLES[nom]
    assert d["organisation"] == attendu["organisation"]
    assert d["interlocuteur"]["nom"] == attendu["nom"]
    assert attendu["fonction"] in d["interlocuteur"]["fonction"].lower()
    assert attendu["ligne"] in d["ligne"].lower()
    assert d["cible"] == attendu["cible"]
    for champ in ("secteur", "question", "decision"):
        assert isinstance(d[champ], str) and d[champ].strip(), f"{nom} : champ {champ} vide"
    assert texte(d["lettre"]).strip(), f"{nom} : lettre vide"
    colonnes = (RACINE / "exemples" / f"{nom}.csv").read_text(encoding="utf-8").splitlines()[0].split(",")
    assert sorted(d["colonnes"]) == sorted(colonnes), "R-SC-15 : le sens de chaque colonne, et rien d'autre"
    for col, sens in d["colonnes"].items():
        assert isinstance(sens, str) and sens.strip(), f"{nom} : sens de {col} vide"


# ---------------------------------------------------------------------------
# R-SC-06 : accueil en dossiers clients
# ---------------------------------------------------------------------------
def test_r_sc_06_accueil_presente_les_exemples_en_dossiers_clients(client):
    exemples = {x["nom"]: x for x in client.get("/api/accueil").json()["exemples"]}
    assert set(EXEMPLES) <= set(exemples)
    for nom, attendu in EXEMPLES.items():
        x = exemples[nom]
        d = x["dossier"]
        assert d["organisation"] == attendu["organisation"]
        assert d["interlocuteur"]["nom"] == attendu["nom"]
        assert attendu["ligne"] in d["ligne"].lower()
        assert d["question"].strip() and d["secteur"].strip() and d["decision"].strip()
        assert d["cible"] == attendu["cible"]
        assert x["lignes"] > 0 and x["colonnes"] > 0, "taille réelle du fichier (lignes, colonnes)"


def test_r_sc_06_parties_en_cours_affichent_client_et_question(client):
    partie_exemple(client, "assurance")
    pid_import, a = partie_importee(client)
    parties = {p["id"]: p for p in client.get("/api/accueil").json()["parties"]}
    assurance = next(p for pid, p in parties.items() if pid != pid_import)
    assert assurance["client"] == "Mutuelle Horizon Santé"
    assert assurance["question"].strip()
    importee = parties[pid_import]
    assert importee["client"] == "Votre client", "R-SC-03 : fichier importé sans fiche"
    assert a["cibles"][0]["nom"] in importee["question"], "R-SC-16 : « mieux comprendre et prévoir {cible} »"
    sans_trou([importee["client"], importee["question"]], "partie importée à l'accueil")


# ---------------------------------------------------------------------------
# R-SC-08, R-SC-09, A-SC-02 : exemples — lettre, cible suggérée, ordre de mission
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("nom", sorted(EXEMPLES))
def test_a_sc_02_lettre_du_client_de_l_exemple(client, nom):
    attendu = EXEMPLES[nom]
    x = exemple(client, nom)
    r = client.post("/api/lettre", json={"chemin": x["chemin"]})
    assert r.status_code == 200, r.text
    lettre = r.json()["lettre"]
    assert lettre["expediteur"]["nom"] == attendu["nom"]
    assert lettre["expediteur"]["organisation"] == attendu["organisation"]
    assert attendu["fonction"] in lettre["expediteur"]["fonction"].lower()
    corps = texte(lettre).lower()
    for fragment in (attendu["organisation"].lower(), attendu["nom"].lower(), attendu["ligne"], *attendu["lettre"]):
        assert norm(fragment) in corps, f"R-SC-08 : « {fragment} » absent de la lettre de {nom}"
    assert "clairval conseil" in corps, "R-SC-01 : le cabinet apparaît dans la lettre"
    assert "trois semaines" in corps, "R-SC-08 : le délai"
    note = texte(lettre["note"]).lower()
    assert "doublons" in note and "normal" in note, "R-SC-08 : la note d'Inès annonce le fichier brut"
    sans_trou(lettre, f"lettre de {nom}")


@pytest.mark.parametrize("nom", sorted(EXEMPLES))
def test_r_sc_09_cible_suggeree_et_sens_des_colonnes_au_cadrage(client, nom):
    x = exemple(client, nom)
    a = client.post("/api/analyser", json={"chemin": x["chemin"]}).json()
    d = a["dossier"]
    assert d["cible"] == EXEMPLES[nom]["cible"]
    assert a["taches"][d["cible"]]["utilisable"], "la cible suggérée doit être jouable"
    assert set(d["colonnes"]) == set(a["colonnes"]), "R-SC-15 : infobulle de sens sur chaque en-tête"


def test_a_sc_02_ordre_de_mission_reprend_la_cible_choisie(client):
    x = exemple(client, "assurance")
    a = client.post("/api/analyser", json={"chemin": x["chemin"]}).json()
    autre = next(c["nom"] for c in a["cibles"] if c["nom"] != "charges" and a["taches"][c["nom"]]["utilisable"])
    pid = creer(client, x["chemin"], autre)
    ordre = carte(client, pid)["ordre"]
    assert autre in ordre["question"], "R-SC-10 : la question reformulée avec la cible choisie"
    assert "charges" not in ordre["question"]
    assert ordre["client"] == "Mutuelle Horizon Santé"


def test_r_sc_10_ordre_de_mission_complet(client):
    pid = partie_exemple(client, "assurance")
    c = carte(client, pid)
    ordre = c["ordre"]
    assert "charges" in ordre["question"] and "un nombre" in ordre["question"].lower(), \
        "R-SC-10 : « Prévoir charges — un nombre — … »"
    assert ordre["deductions"], "R-SC-10 : ce que le jeu a déduit (tâche, annexe, pièges)"
    assert [s["numero"] for s in ordre["semaines"]] == [1, 2, 3]
    for s in ordre["semaines"]:
        assert s["objectif"].strip() and s["soutenance"].strip()
    for valeur in (POINTS_BASE, COUT_INDICE, COUT_ESSAI):
        assert str(valeur) in ordre["bareme"], f"R-SC-10 : barème, {valeur} absent"
    assert "clairval conseil" in texte(ordre).lower() or "clairval conseil" in texte(c["lettre"]).lower()
    sans_trou(ordre, "ordre de mission")


def test_r_sc_10_ordre_de_mission_nomme_les_colonnes_pieges(client):
    pid = partie_exemple(client, "titanic")
    c = carte(client, pid)
    pieges = [p["colonne"] for p in c["fichier"]["pieges"]]
    assert pieges, "le Titanic a des colonnes pièges (identifiant, nom, billet)"
    deductions = texte(c["ordre"]["deductions"])
    for col in pieges:
        assert col in deductions, f"R-SC-10 : colonne piège {col} non nommée dans l'ordre de mission"


def test_r_sc_08_r_sc_10_lettre_et_ordre_relisibles_depuis_la_carte(client):
    pid = partie_exemple(client, "ventes")
    c = carte(client, pid)
    assert c["lettre"]["expediteur"]["nom"] == "Julien Morel"
    assert c["ordre"]["client"] == "Fournil Saint-Martin"
    assert c["dossier"]["organisation"] == "Fournil Saint-Martin"
    assert c["dossier"]["cible"] == "ventes"


# ---------------------------------------------------------------------------
# R-SC-03, R-SC-07, R-SC-16 à 18, A-SC-03 : fichier importé
# ---------------------------------------------------------------------------
def test_r_sc_16_fichier_importe_n_est_pas_un_exemple_meme_s_il_en_porte_le_nom(client):
    a = importer(client, "assurance.csv")
    assert a["dossier"] is None, "un CSV importé n'hérite pas du dossier de l'exemple qui porte son nom"
    r = client.post("/api/lettre", json={"chemin": a["chemin"]})
    assert r.status_code == 200, r.text
    corps = texte(r.json()["lettre"]).lower()
    assert "mutuelle" not in corps and "marc roussel" not in corps


def test_a_sc_03_fiche_vide_lettre_neutre_sans_trou_ni_fait_invente(client):
    a = importer(client)
    for corps in ({"chemin": a["chemin"]}, {"chemin": a["chemin"], "fiche": None},
                  {"chemin": a["chemin"], "fiche": {"client": "", "secteur": "", "ligne": "", "decision": ""}}):
        r = client.post("/api/lettre", json=corps)
        assert r.status_code == 200, r.text
        lettre = r.json()["lettre"]
        sans_trou(lettre, "lettre sans fiche")
        assert lettre["expediteur"]["nom"] == "Votre client", "R-SC-03"
        assert lettre["expediteur"]["fonction"] == "Direction métier", "R-SC-03"
        corps_l = texte(lettre).lower()
        assert "vins" in corps_l, "R-SC-16 : la lettre cite le fichier"
        assert str(a["lignes"]) in re.sub(r"\s", "", corps_l), "R-SC-16 : la lettre donne le nombre de lignes"
        for mot in MOTS_DES_EXEMPLES:
            assert mot not in corps_l, f"R-SC-16 : fait inventé ({mot})"
        assert "clairval conseil" in corps_l


def test_a_sc_03_fiche_vide_ordre_et_carte_sans_trou(client):
    pid, a = partie_importee(client)
    c = carte(client, pid)
    cible = a["cibles"][0]["nom"]
    assert c["dossier"]["organisation"] == "Votre client"
    assert c["dossier"]["interlocuteur"] == {"nom": "Votre client", "fonction": "Direction métier"}
    assert cible in c["ordre"]["question"]
    for quoi in ("lettre", "ordre"):
        sans_trou(c[quoi], f"{quoi} sans fiche")
        for mot in MOTS_DES_EXEMPLES:
            assert mot not in texte(c[quoi]).lower(), f"R-SC-16 : fait inventé ({mot}) dans {quoi}"
    nonsup = norm(chapitre(c, "nonsup")["recit"])
    assert nonsup == RECITS["nonsup"].format(lignes="observations"), "R-SC-14 : « observations » sans fiche"


def test_a_sc_03_fiche_remplie_nom_du_client_partout(client):
    fiche = {"client": "Brasserie du Port", "secteur": "commerce", "ligne": "un patient",
             "decision": "fixer un prix"}
    a = importer(client)
    lettre = client.post("/api/lettre", json={"chemin": a["chemin"], "fiche": fiche}).json()["lettre"]
    assert "Brasserie du Port" in texte(lettre)
    assert "fixer un prix" in texte(lettre).lower(), "R-SC-08 : la décision que la question éclairera"
    assert "patient" in texte(lettre).lower(), "R-SC-08 : ce que représente une ligne"
    sans_trou(lettre, "lettre avec fiche")

    pid = creer(client, a["chemin"], a["cibles"][0]["nom"], fiche=fiche)
    c = carte(client, pid)
    assert c["dossier"]["organisation"] == "Brasserie du Port", "R-SC-11 : en-tête de la carte"
    assert "Brasserie du Port" in texte(c["lettre"])
    assert "Brasserie du Port" in texte(c["ordre"])
    assert norm(chapitre(c, "nonsup")["recit"]) == RECITS["nonsup"].format(lignes="patients")
    missions = [m for ch in c["chapitres"] for m in ch["missions"]]
    for m in missions:
        if m["demandeur"] == "client":
            assert "Brasserie du Port" in texte(m["personne"]), f"R-SC-18 : demande du client ({m['id']})"
        if m["demandeur"] == "jury":
            assert "Brasserie du Port" in texte(m["personne"]), f"R-SC-18 : soutenance ({m['id']})"
        if m["demandeur"] == "cheffe":
            assert m["personne"]["nom"] == "Inès Garnier"
    accueil = {p["id"]: p for p in client.get("/api/accueil").json()["parties"]}
    assert accueil[pid]["client"] == "Brasserie du Port", "R-SC-06"


def test_r_sc_07_decision_autre_texte_libre(client):
    a = importer(client)
    fiche = {"decision": "autre", "decision_autre": "organiser les tournées de livraison"}
    lettre = client.post("/api/lettre", json={"chemin": a["chemin"], "fiche": fiche}).json()["lettre"]
    assert "organiser les tournées de livraison" in texte(lettre)
    sans_trou(lettre, "lettre, décision « autre »")


def test_a_sc_03_balise_saisie_rendue_telle_quelle_par_l_api(client):
    """R-SEC-09 : l'API ne transforme pas le texte saisi (ni exécuté ni doublement échappé) ; l'interface
    l'échappe à l'affichage (essayé dans test_parcours_recit.py)."""
    balise = '<img src=x onerror="alert(1)">Client'
    pid, _ = partie_importee(client, fiche={"client": balise})
    c = carte(client, pid)
    assert c["dossier"]["organisation"] == balise
    assert "&lt;" not in texte(c)


@pytest.mark.parametrize("fiche", [
    {"client": "x" * 81},
    {"decision": "autre", "decision_autre": "y" * 121},
    {"secteur": "agriculture"},
    {"decision": "tout optimiser"},
    {"client": "Brasserie", "couleur": "rouge"},
])
def test_r_sc_07_fiche_hors_limites_refusee_sans_rien_creer(client, fiche):
    a = importer(client)
    r = client.post("/api/parties", json={"chemin": a["chemin"], "cible": a["cibles"][0]["nom"], "fiche": fiche})
    assert r.status_code == 422, r.text
    assert client.get("/api/parties").json() == []
    assert client.post("/api/lettre", json={"chemin": a["chemin"], "fiche": fiche}).status_code == 422


def test_r_sc_07_fiche_aux_limites_acceptee(client):
    fiche = {"client": "c" * 80, "secteur": "énergie", "ligne": "un compteur", "decision": "autre",
             "decision_autre": "d" * 120}
    pid, _ = partie_importee(client, fiche=fiche)
    assert carte(client, pid)["dossier"]["organisation"] == "c" * 80


def test_r_sc_07_fiche_modifiable_depuis_la_carte(serveur, client):
    pid, _ = partie_importee(client)
    r = client.put(f"/api/parties/{pid}/fiche", json={"client": "Coopérative des Vignes", "ligne": "un vin"})
    assert r.status_code == 200, r.text
    c = carte(client, pid)
    assert c["dossier"]["organisation"] == "Coopérative des Vignes"
    assert "Coopérative des Vignes" in texte(c["lettre"])
    assert norm(chapitre(c, "nonsup")["recit"]) == RECITS["nonsup"].format(lignes="vins")
    assert client.put(f"/api/parties/{pid}/fiche", json={"secteur": "agriculture"}).status_code == 422
    with relancer(serveur) as c2:
        assert carte(c2, pid)["dossier"]["organisation"] == "Coopérative des Vignes", "fiche gardée dans partie.json"


def test_r_sc_15_sens_des_colonnes_dans_l_onglet_donnees(client):
    pid = partie_exemple(client, "assurance")
    d = client.get(f"/api/parties/{pid}/donnees").json()
    assert {"age", "smoker", "charges"} <= set(d["sens"])
    assert all(isinstance(s, str) and s.strip() for s in d["sens"].values())
    pid2, _ = partie_importee(client)
    assert client.get(f"/api/parties/{pid2}/donnees").json()["sens"] == {}, "le jeu n'invente pas le sens"


def test_partie_creee_avant_t17_s_ouvre_en_formules_neutres(serveur, client, tmp_path):
    pid = partie_exemple(client, "assurance")
    f = tmp_path / "sauvegardes" / pid / "partie.json"
    etat = json.loads(f.read_text(encoding="utf-8"))
    ancien = {k: etat[k] for k in ("id", "nom", "fichier", "cible", "cree", "modifie", "missions",
                                   "derniere_mission")}
    f.write_text(json.dumps(ancien, ensure_ascii=False), encoding="utf-8")
    with relancer(serveur) as c2:
        c = carte(c2, pid)
        for quoi in ("dossier", "lettre", "ordre"):
            sans_trou(c[quoi], f"{quoi} d'une partie ancienne")
        p = next(p for p in c2.get("/api/accueil").json()["parties"] if p["id"] == pid)
        assert p["client"].strip() and p["question"].strip()


# ---------------------------------------------------------------------------
# R-SC-11, R-SC-12, R-SC-14, A-SC-04 : carte, récit des chapitres, transitions
# ---------------------------------------------------------------------------
def test_r_sc_14_phrase_de_recit_de_chaque_chapitre(client):
    pid = partie_exemple(client, "assurance")
    c = carte(client, pid)
    vus = {ch["id"]: norm(ch["recit"]) for ch in c["chapitres"]}
    assert set(vus) == set(RECITS)
    for cid, phrase in RECITS.items():
        attendu = phrase.format(lignes="assurés") if cid == "nonsup" else phrase
        assert vus[cid] == attendu, f"R-SC-14 : chapitre {cid}"


def test_r_sc_11_en_tete_de_la_carte_client_question_semaine(client):
    pid = partie_exemple(client, "assurance")
    c = carte(client, pid)
    assert c["dossier"]["organisation"] == "Mutuelle Horizon Santé"
    assert c["dossier"]["question"].strip()
    assert c["semaine"] == 1
    assert c["epilogue"] is None


def test_r_sc_12_bulle_d_ines_par_chapitre_non_vue_au_depart(client):
    pid = partie_exemple(client, "assurance")
    for ch in carte(client, pid)["chapitres"]:
        assert ch["bulle_vue"] is False, ch["id"]
        assert 2 <= phrases(ch["bulle"]) <= 3, f"R-SC-12 : 2 ou 3 phrases ({ch['id']}) : {ch['bulle']!r}"
        sans_trou(ch["bulle"], f"bulle {ch['id']}")
        assert ch["jury"] is None


def test_a_sc_04_bulle_a_la_premiere_ouverture_seulement(serveur, client):
    pid = partie_exemple(client, "assurance")
    r = client.post(f"/api/parties/{pid}/chapitres/s2/vu")
    assert r.status_code == 200, r.text
    vues = {ch["id"]: ch["bulle_vue"] for ch in carte(client, pid)["chapitres"]}
    assert vues["s2"] is True
    assert not any(v for cid, v in vues.items() if cid != "s2")
    with relancer(serveur) as c2:
        vues = {ch["id"]: ch["bulle_vue"] for ch in carte(c2, pid)["chapitres"]}
        assert vues["s2"] is True, "drapeau gardé dans partie.json"
        assert vues["s1"] is False


def test_r_sc_12_chapitre_inconnu_refuse(client):
    pid = partie_exemple(client, "assurance")
    assert client.post(f"/api/parties/{pid}/chapitres/s1/vu").status_code == 200, "témoin : la route existe"
    assert client.post(f"/api/parties/{pid}/chapitres/s9/vu").status_code == 404


def test_r_sc_12_retour_du_jury_apres_soutenance_reussie(serveur, client):
    pid = partie_exemple(client, "assurance")
    faux = client.post(f"/api/parties/{pid}/missions/s1.soutenance/soumettre", json={"reponses": {}}).json()
    assert not faux["ok"] and faux.get("jury") is None, "pas de retour du jury sur une soutenance ratée"
    assert chapitre(carte(client, pid), "s1")["jury"] is None

    v = reussir_soutenance(serveur, client, pid, "s1.soutenance")
    jury = v["jury"]
    membres = jury["membres"]
    assert [m["nom"] for m in membres][0] == "Inès Garnier"
    assert "data scientist" in membres[1]["role"].lower()
    assert membres[2]["nom"] == "Marc Roussel", "R-SC-04 : le client du dossier siège au jury"
    assert len(membres) == 3
    assert jury["suite"].strip(), "R-SC-12 : annonce de la suite"
    sans_trou(jury, "retour du jury")
    assert v.get("epilogue") is None, "l'épilogue ne vient qu'après la soutenance finale"

    c = carte(client, pid)
    assert chapitre(c, "s1")["jury"] == jury, "R-SC-12 : relisible depuis le chapitre"
    assert chapitre(c, "s2")["jury"] is None
    assert c["semaine"] == 2, "R-SC-11 : semaine en cours"
    assert c["epilogue"] is None


def test_a_sc_04_epilogue_apres_la_soutenance_finale(serveur, client):
    pid = partie_exemple(client, "assurance")
    v = reussir_soutenance(serveur, client, pid, "s3.soutenance")
    e = v["epilogue"]
    assert e is not None, "R-SC-13 : épilogue après la soutenance de semaine 3 réussie"
    assert e["lettre"]["expediteur"]["organisation"] == "Mutuelle Horizon Santé"
    assert e["lettre"]["expediteur"]["nom"] == "Marc Roussel"
    assert "clairval conseil" in texte(e["lettre"]).lower(), "R-SC-01 : le cabinet apparaît dans l'épilogue"
    assert e["invitation"].strip(), "R-SC-13 : invitation aux chapitres d'approfondissement"
    c = carte(client, pid)
    assert e["bilan"]["xp"] == c["partie"]["xp"]
    assert e["bilan"]["missions"] >= 1 and e["bilan"]["competences"] >= 0
    sans_trou(e, "épilogue")
    assert c["epilogue"] == e, "relisible depuis la carte"
    assert v["jury"]["membres"][2]["nom"] == "Marc Roussel"


# ---------------------------------------------------------------------------
# R-SC-18 : le personnage qui formule la demande, à l'ouverture d'une mission
# ---------------------------------------------------------------------------
def test_r_sc_18_personne_de_la_mission_ouverte(client):
    pid = partie_exemple(client, "titanic")
    m = client.get(f"/api/parties/{pid}/missions/s1.charger").json()
    assert m["demandeur"] == "client"
    assert m["personne"]["nom"] == "Claire Vasseur"
    assert "Fondation Mémoire de l'Atlantique" in texte(m["personne"])
