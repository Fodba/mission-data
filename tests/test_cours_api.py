"""T09 : API des cours en lecture seule (docs/specs/cours.md R-CO-09, R-CO-13, R-CO-22, R-CO-24, R-CO-25,
R-CO-30, R-CO-31 ; `R-SEC-14`).

Contrat fixé par ces tests (un changement passe par Piloto) :
- `GET /api/cours` (bibliothèque, R-CO-22) → `{"etapes": [{"nom", "themes": [{"id", "titre", "resume",
  "competences": [<id>…]}]}]}`, les 6 étapes et les 20 thèmes dans l'ordre de la spec ;
- `GET /api/lexique` → `{"termes": [{"terme", "definition", "analogie", "theme"}]}` (R-CO-07) ;
- `GET /api/cours/{id}` → `{"id", "titre", "texte" (Markdown du fichier, rendu par la page), "sorties" (liste
  `cellules` de `sorties/<id>.json`, `[]` si le fichier manque), "dans_le_jeu": {<compétence>: {"missions":
  [{"id", "titre"}]}}}` ; identifiant hors de la liste → 404, M-CO-02 ; cours illisible → erreur, M-CO-01 ;
  le fichier est lu à chaque requête (20 petits fichiers : pas de cache à invalider) ;
- images : `/static/cours/figures/<nom>` et `/static/cours/sorties/<id>/<nom>`, servies depuis
  `mission_data/cours/` ; rien d'autre de ce dossier n'est servi ;
- `/api/competences` : chaque compétence porte `cours` (id de son thème) et plus le chemin `fichier` d'un
  notebook hors du jeu.
"""
from __future__ import annotations

import builtins
import io
import os

import pytest

from .outils_cours import (COMPETENCES_DU_THEME, DOSSIER, ETAPES, FIGURES, IDS, M_CO, SORTIES, THEME_DE, TITRES,
                           normaliser)


def test_rco22_bibliotheque_six_etapes_vingt_themes_dans_l_ordre(client):
    """R-CO-22, R-CO-02, R-CO-01 : étapes et thèmes dans l'ordre, titre affiché, une phrase de présentation, la
    liste des compétences de chaque thème."""
    r = client.get("/api/cours")
    assert r.status_code == 200, r.text
    etapes = r.json()["etapes"]
    assert [e["nom"] for e in etapes] == [n for n, _ in ETAPES]
    for e, (_, ids) in zip(etapes, ETAPES):
        assert [t["id"] for t in e["themes"]] == ids
        for t in e["themes"]:
            assert normaliser(t["titre"]) == normaliser(TITRES[t["id"]])
            assert t["resume"].strip() and t["resume"].strip()[-1] in ".!?", f"{t['id']} : phrase de présentation"
            assert t["competences"] == COMPETENCES_DU_THEME[t["id"]]


def test_rco07_lexique_servi_par_l_api(client):
    """R-CO-07, R-CO-22 : le lexique (terme, définition, analogie, thème) est servi pour les infobulles et la
    recherche ; il contient au moins le terme de la fuite de données (A-CO-05 « fuite »)."""
    r = client.get("/api/lexique")
    assert r.status_code == 200, r.text
    termes = r.json()["termes"]
    assert termes and all(t["terme"].strip() and t["definition"].strip() and t["theme"] for t in termes)
    assert any("fuite" in t["terme"].casefold() for t in termes), "A-CO-05 : la recherche « fuite » vise le lexique"


@pytest.mark.parametrize("cid", IDS)
def test_rco31_chaque_cours_servi_avec_texte_sorties_et_dans_le_jeu(client, cid):
    """R-CO-31, R-CO-13, R-CO-09 : texte du fichier, sorties pré-calculées, bloc « Dans le jeu » calculé pour
    chaque compétence du thème."""
    r = client.get(f"/api/cours/{cid}")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["id"] == cid and normaliser(d["titre"]) == normaliser(TITRES[cid])
    assert d["texte"] == (DOSSIER / f"{cid}.md").read_text(encoding="utf-8")
    assert isinstance(d["sorties"], list) and d["sorties"], "sorties pré-calculées absentes"
    assert set(d["dans_le_jeu"]) == set(COMPETENCES_DU_THEME[cid])


def test_rco09_dans_le_jeu_liste_les_missions_de_chaque_competence(client):
    """R-CO-09 : « Dans le jeu » est calculé depuis le catalogue des missions : chaque mission dont les
    compétences citent la compétence y figure, avec son titre ; aucune mission inconnue."""
    from mission_data.missions import PAR_ID, TOUTES

    for cid in ("nettoyer", "evaluer"):
        d = client.get(f"/api/cours/{cid}").json()
        for comp, bloc in d["dans_le_jeu"].items():
            ids = [m["id"] for m in bloc["missions"]]
            attendues = {m.id for m in TOUTES if comp in m.competences}
            assert attendues <= set(ids), f"{comp} : missions oubliées {sorted(attendues - set(ids))}"
            for m in bloc["missions"]:
                assert m["id"] in PAR_ID and m["titre"] == PAR_ID[m["id"]].titre
    assert {"s1.manquants", "s1.nettoyer"} <= {m["id"] for m in
                                                 client.get("/api/cours/nettoyer").json()["dans_le_jeu"]
                                                 ["pd.manquants"]["missions"]}


@pytest.mark.parametrize("cid", ["inconnu", "pd.manquants", "Nettoyer", "lexique", "nettoyer.md", "nettoyer%00",
                                 "nettoyer%20"])
def test_rco31_identifiant_hors_liste_404_cours_introuvable(client, cid):
    """R-CO-31 : seul un identifiant de la liste R-CO-01 est servi ; sinon 404 et M-CO-02 (« Cours introuvable. »)."""
    r = client.get(f"/api/cours/{cid}")
    assert r.status_code == 404, r.text
    assert r.json().get("detail") == M_CO["02"]


@pytest.mark.parametrize("cid", ["..", "%2e%2e%2fserveur", "..%2F..%2Fserveur.py", "..%5Cserveur.py"])
def test_rco31_remontee_de_dossier_refusee(client, cid):
    """R-CO-31 : une remontée de dossier dans l'identifiant ne sert aucun fichier."""
    assert client.get(f"/api/cours/{cid}").status_code == 404


class _Espion:
    """Relève chaque chemin ouvert, consulté ou listé pendant une requête (open, os.stat, os.scandir, os.listdir)."""

    def __init__(self, monkeypatch):
        self.chemins: list[str] = []
        for module, nom in ((builtins, "open"), (io, "open"), (os, "stat"), (os, "scandir"), (os, "listdir")):
            vrai = getattr(module, nom)

            def espion(*a, _vrai=vrai, **k):
                if a:
                    self.chemins.append(str(a[0]))
                return _vrai(*a, **k)
            monkeypatch.setattr(module, nom, espion)


@pytest.mark.parametrize("cid", ["zzsonde", "zzsonde.md", "zzsonde%2Fx"])
def test_rco31_aucun_acces_disque_construit_a_partir_de_l_entree(client, cid):
    """R-CO-31 : un identifiant inconnu est refusé avant tout accès au disque : aucun chemin ouvert ou consulté
    ne contient le texte reçu."""
    with pytest.MonkeyPatch.context() as mp:
        espion = _Espion(mp)
        r = client.get(f"/api/cours/{cid}")
    assert r.status_code == 404
    assert not [c for c in espion.chemins if "zzsonde" in c], espion.chemins


def test_rco13_rco25_lire_un_cours_n_execute_rien(client, monkeypatch):
    """R-CO-13, R-CO-25 : le jeu n'exécute rien à la lecture : aucun noyau n'est créé ni démarré, sans partie."""
    import mission_data.noyau as N

    def refus(*a, **k):
        raise AssertionError("noyau démarré pour lire un cours")
    monkeypatch.setattr(N.Noyau, "__init__", refus)
    monkeypatch.setattr(N.Noyau, "demarrer", refus)
    for cid in ("nettoyer", "nombre"):
        assert client.get(f"/api/cours/{cid}").status_code == 200
    assert client.get("/api/cours").status_code == 200


def _ouverture_refusee(monkeypatch, fin: str):
    """Fait échouer la lecture des fichiers dont le chemin finit par `fin` (fichier absent ou illisible)."""
    for module in (builtins, io):
        vrai = module.open

        def faux(f, *a, _vrai=vrai, **k):
            if str(f).replace("\\", "/").endswith(fin):
                raise FileNotFoundError(f)
            return _vrai(f, *a, **k)
        monkeypatch.setattr(module, "open", faux)


def test_rco24_cours_absent_m_co_01_et_les_autres_restent_lisibles(client, monkeypatch):
    """R-CO-24 : un cours absent ou illisible donne M-CO-01 (« Ce cours n'est pas disponible. Les missions restent
    jouables. »), pas une erreur interne ; la bibliothèque et les autres cours restent servis."""
    _ouverture_refusee(monkeypatch, "cours/nettoyer.md")
    r = client.get("/api/cours/nettoyer")
    assert r.status_code in (404, 503) and r.json()["detail"] == M_CO["01"], r.text
    assert client.get("/api/cours/lire").status_code == 200
    assert client.get("/api/cours").status_code == 200


def test_rco24_sorties_absentes_cours_servi_sans_sorties(client, monkeypatch):
    """R-CO-24 : sans `sorties/<id>.json`, le cours est servi avec `sorties: []` (la page affiche M-CO-06 à la
    place de chaque résultat)."""
    _ouverture_refusee(monkeypatch, "sorties/nettoyer.json")
    r = client.get("/api/cours/nettoyer")
    assert r.status_code == 200, r.text
    assert r.json()["sorties"] == [] and r.json()["texte"]


def test_rco30_ouverture_par_l_application_par_defaut_supprimee(client, monkeypatch):
    """R-CO-30, `R-SEC-14` a : `POST /api/cours/{cid}` n'existe plus ; aucune application n'est lancée."""
    import subprocess

    lances = []
    vrai_popen = subprocess.Popen

    def popen(args, *a, **k):
        texte = " ".join(map(str, args)) if isinstance(args, (list, tuple)) else str(args)
        if "xdg-open" in texte or "ipynb" in texte or texte.split(" ")[0] == "open":
            lances.append(texte)
            return None
        return vrai_popen(args, *a, **k)
    monkeypatch.setattr(os, "startfile", lambda *a, **k: lances.append(a), raising=False)
    monkeypatch.setattr(subprocess, "Popen", popen)
    for cid in ("pd.manquants", "nettoyer"):
        r = client.post(f"/api/cours/{cid}", json={})
        assert r.status_code in (404, 405), r.text
    assert lances == []


def test_rco20_competences_rattachees_a_leur_theme(client):
    """R-CO-20, R-CO-30 : chaque compétence de `/api/competences` porte l'id de son thème (`cours`), pour ouvrir
    la bonne section ; plus de chemin de notebook (`fichier`)."""
    comps = client.get("/api/competences").json()["competences"]
    assert len(comps) == 93
    for c in comps:
        assert c.get("cours") == THEME_DE[c["id"]], c["id"]
        assert "fichier" not in c, f"{c['id']} : chemin de notebook hors du jeu"


def _une_figure() -> str:
    noms = sorted(p.name for p in FIGURES.glob("*.png")) if FIGURES.is_dir() else []
    assert noms, "aucun schéma dans mission_data/cours/figures/ (R-CO-14)"
    return noms[0]


def test_rsec14_images_des_cours_servies_en_png(client):
    """`R-SEC-14`, R-CO-31 : un schéma de `figures/` et une figure de `sorties/<id>/` sont servis sous
    `/static/cours/…`, en `image/png`."""
    nom = _une_figure()
    r = client.get(f"/static/cours/figures/{nom}")
    assert r.status_code == 200 and r.headers["content-type"].startswith("image/png")
    sortie = next(((d.name, p.name) for d in sorted(SORTIES.iterdir()) if d.is_dir() for p in sorted(d.glob("*.png"))),
                  None) if SORTIES.is_dir() else None
    assert sortie, "aucune figure de sortie (les cours montrent des graphiques)"
    r = client.get(f"/static/cours/sorties/{sortie[0]}/{sortie[1]}")
    assert r.status_code == 200 and r.headers["content-type"].startswith("image/png")


@pytest.mark.parametrize("chemin", ["/static/cours/nettoyer.md", "/static/cours/lexique.md",
                                    "/static/cours/sorties/nettoyer.json", "/static/cours/figures/../nettoyer.md",
                                    "/static/cours/figures/..%2F..%2Fserveur.py", "/static/cours/../serveur.py",
                                    "/static/cours/sorties/../../serveur.py"])
def test_rco31_rien_d_autre_que_les_images_n_est_servi(client, chemin):
    """R-CO-31 : seuls les PNG de `figures/` et `sorties/` sont servis ; ni Markdown, ni JSON, ni remontée hors du
    dossier."""
    assert DOSSIER.is_dir(), "dossier mission_data/cours/ absent"
    _une_figure()  # le service des images existe : sinon ce test serait vert pour une mauvaise raison
    r = client.get(chemin)
    assert r.status_code == 404, f"{chemin} : {r.status_code}"
