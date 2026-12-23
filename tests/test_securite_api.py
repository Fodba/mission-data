"""Durcissement de l'API locale : R-SEC-01 (Host), R-SEC-02 (secret de session), R-SEC-03 (requêtes intersites).

Exigences et tests attendus : docs/securite/menaces.md §5 (menaces M-01 à M-03, §4).

Contrat fixé par ces tests pour le code (T10) :
- `serveur.configurer(port=<port réel>, secret=<secret>)` vaut un lancement : il fixe le port permis dans `Host`
  et `Origin` et le secret de session ; un nouvel appel invalide les sessions du lancement précédent.
  `__main__.main()` l'appelle avant `uvicorn.run`, avec un secret tiré par le module `secrets`.
- Adresse ouverte au lancement : `http://127.0.0.1:<port>/?jeton=<secret>`, affichée dans la console ;
  `GET /?jeton=<secret>` (redirection permise) pose un cookie de session `HttpOnly`, `SameSite=Strict`.
- Refus : `Host` étranger → 400 ou 403, avant tout traitement ; `/api/*` sans session valide → 401 ;
  `/api/*` autre que `GET` sans `Origin` du serveur ou sans l'en-tête `X-Mission-Data` → 403 ;
  route à corps JSON avec un autre `Content-Type` → 4xx, sans effet.
- Les pages (`/`, `/static/…`) restent servies sans session, pour que la page explique quoi faire
  (docs/criteres-comprehension.md C-13).

Contrat ajouté (T15, revue Securo de T10, points mineurs 1 et 2) :
- R-SEC-02 renforcé : les cookies ne distinguent pas les ports, et un programme qui écoute sur un autre port
  local le reçoit dès que le navigateur du joueur charge une de ses pages. Le cookie seul ne suffit donc plus :
  toute requête hors des pages publiques doit porter **aussi** l'en-tête `X-Mission-Jeton: <jeton de session>`,
  sinon 401 (cookie sans en-tête, en-tête sans cookie, jeton faux, répété ou d'un lancement précédent).
- Le jeton n'est remis qu'en échange du secret de l'adresse de lancement, jamais en réponse au seul cookie
  (sinon le cookie volé donnerait le jeton) : la redirection de `GET /?jeton=<secret>` est
  `Location: /#session=<jeton>`. Le fragment ne part vers aucun serveur ; la page le range dans un stockage lié
  à son origine, port compris (`localStorage` ou `sessionStorage`), l'efface de la barre d'adresse
  (`history.replaceState`) et `api()` l'envoie. Le jeton est distinct du secret de l'adresse, et nouveau à
  chaque lancement. Secret faux : redirection sans jeton ni cookie. Preuve dans un vrai navigateur : recette.
- R-SEC-16 : `/docs`, `/redoc`, `/openapi.json` absents (404) même avec une session : Swagger UI et ReDoc
  chargent leurs fichiers depuis un CDN.
"""
from __future__ import annotations

import importlib
import json
import logging
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocket, WebSocketDisconnect

from .conftest import (ENTETE_APPLICATION, ENTETE_JETON, PORT, client_securise, jeton_de_redirection, origine,
                       ouvrir_session)

JEUX = Path(__file__).parent / "jeux"
RACINE = Path(__file__).resolve().parents[1]
PAQUET = RACINE / "mission_data"
REFUS_HOTE = (400, 403)


def envoyer_sans(c: TestClient, methode: str, url: str, sans: tuple[str, ...], **kw):
    """Envoie une requête du client en retirant certains de ses en-têtes par défaut."""
    req = c.build_request(methode, url, **kw)
    for nom in sans:
        if nom in req.headers:
            del req.headers[nom]
    return c.send(req)


def creer_partie(S):
    """Partie sur le Titanic, créée sans passer par l'API."""
    p = S.Partie.creer(JEUX / "titanic.csv", "Survived")
    S.registre.ajouter(p)
    return p


def imports_vides(S) -> bool:
    return not S.IMPORTS.exists() or not any(S.IMPORTS.iterdir())


def importer(c: TestClient, **kw):
    with (JEUX / "logements_fr.csv").open("rb") as f:
        return c.post("/api/importer", files={"fichier": ("logements_fr.csv", f, "text/csv")}, **kw)


# ---------------------------------------------------------------------------
# R-SEC-01 : contrôle de l'en-tête Host (M-01, rebinding DNS)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("hote", [f"127.0.0.1:{PORT}", f"localhost:{PORT}"])
def test_rsec01_host_local_du_lancement_accepte(client, hote):
    r = client.get("/api/parties", headers={"Host": hote})
    assert r.status_code == 200, r.text


@pytest.mark.parametrize("hote", [
    f"evil.example:{PORT}",          # domaine de l'attaquant qui pointe vers 127.0.0.1
    "evil.example",
    f"127.0.0.1.evil.example:{PORT}",
    "127.0.0.1:9999",                # bon hôte, autre port que celui du lancement
    "localhost:9999",
    "127.0.0.1",                     # sans port
    "testserver",                    # hôte par défaut du client de test : aucune exception
])
def test_rsec01_host_etranger_refuse_sur_l_api(client, hote):
    """La session est valide : seul l'hôte est en cause."""
    r = client.get("/api/parties", headers={"Host": hote})
    assert r.status_code in REFUS_HOTE, (hote, r.status_code)


@pytest.mark.parametrize("chemin", ["/", "/static/js/app.js"])
def test_rsec01_host_etranger_refuse_sur_les_pages_statiques(serveur, chemin):
    with client_securise(serveur, session=False) as c:
        assert c.get(chemin).status_code == 200  # témoin : la page est servie au bon hôte
        r = c.get(chemin, headers={"Host": f"evil.example:{PORT}"})
    assert r.status_code in REFUS_HOTE, r.status_code


def test_rsec01_host_controle_avant_la_session(serveur):
    """Sans cookie et avec un hôte étranger : refus d'hôte (400/403), pas 401."""
    with client_securise(serveur, session=False) as c:
        r = c.get("/api/parties", headers={"Host": f"evil.example:{PORT}"})
    assert r.status_code in REFUS_HOTE, r.status_code


def test_rsec01_host_etranger_refuse_avant_tout_traitement(client, serveur):
    """Import complet (session, origine, en-tête) mais hôte étranger : rien n'est écrit."""
    r = importer(client, headers={"Host": f"evil.example:{PORT}", "Origin": f"http://evil.example:{PORT}"})
    assert r.status_code in REFUS_HOTE, r.status_code
    assert imports_vides(serveur)


# ---------------------------------------------------------------------------
# R-SEC-02 : secret de session tiré à chaque lancement (M-01, M-02)
# ---------------------------------------------------------------------------
def routes_api(S) -> list[tuple[str, str]]:
    """Toutes les routes /api/* déclarées, avec leurs méthodes ; paramètres de chemin remplacés par « x »."""
    res = []
    for route in S.app.routes:
        chemin = getattr(route, "path", "")
        if not chemin.startswith("/api/"):
            continue
        for methode in sorted(getattr(route, "methods", None) or ()):
            if methode != "HEAD":
                res.append((methode, re.sub(r"\{[^}]+\}", "x", chemin)))
    return res


def test_rsec02_toute_route_api_sans_secret_repond_401(serveur):
    routes = routes_api(serveur) + [("GET", "/api/inexistante"), ("POST", "/api/inexistante")]
    assert len(routes) >= 15  # garde-fou : l'inventaire des routes a bien fonctionné
    with client_securise(serveur, session=False) as c:
        codes = {(m, u): c.request(m, u, json={} if m != "GET" else None).status_code for m, u in routes}
    assert {k: v for k, v in codes.items() if v != 401} == {}


@pytest.mark.parametrize("faux", ["faux", "", "PREFIXE", "SUFFIXE"])
def test_rsec02_mauvais_secret_repond_401(serveur, faux):
    with client_securise(serveur, session=False) as c:
        jeton = {"PREFIXE": c.secret[:-1], "SUFFIXE": c.secret + "A"}.get(faux, faux)
        ouvrir_session(c, jeton)
        assert c.get("/api/parties").status_code == 401


def test_rsec02_cookie_altere_repond_401(client):
    assert client.get("/api/parties").status_code == 200  # témoin
    assert len(client.cookies.jar) >= 1
    for cookie in client.cookies.jar:
        cookie.value = (cookie.value or "")[::-1] + "A"
    assert client.get("/api/parties").status_code == 401


def test_rsec02_bon_secret_pose_un_cookie_httponly_samesite_strict(serveur):
    with client_securise(serveur, session=False) as c:
        r = ouvrir_session(c, c.secret)
        assert r.status_code in (200, 302, 303, 307), r.status_code
        poses = r.headers.get_list("set-cookie")
        assert poses, "aucun cookie de session posé"
        for p in poses:
            attributs = [a.strip().lower() for a in p.split(";")[1:]]
            assert "httponly" in attributs, p
            assert "samesite=strict" in attributs, p
        assert c.get("/api/parties").status_code == 200


def test_rsec02_session_d_un_lancement_precedent_refusee(serveur):
    """Un onglet ouvert avant un redémarrage du jeu ne fonctionne plus."""
    with client_securise(serveur) as c:
        ancien = c.secret
        assert c.get("/api/parties").status_code == 200
        serveur.configurer(port=PORT, secret="nouveau-secret-de-lancement-0123456789")
        assert c.get("/api/parties").status_code == 401
        ouvrir_session(c, ancien)
        assert c.get("/api/parties").status_code == 401
        ouvrir_session(c, "nouveau-secret-de-lancement-0123456789")
        assert c.get("/api/parties").status_code == 200


@pytest.mark.parametrize("chemin", ["/", "/static/js/outils.js"])
def test_rsec02_pages_servies_sans_session(serveur, chemin):
    """La page se charge sans secret pour pouvoir dire au joueur de relancer le jeu (C-13)."""
    with client_securise(serveur, session=False) as c:
        assert c.get(chemin).status_code == 200


PORT_LANCEMENT = 8799


def lancer(monkeypatch, capsys) -> tuple[str, str, object, dict]:
    """Lance `python -m mission_data --sans-navigateur` sans démarrer uvicorn.

    Rend la sortie console, le secret lu dans l'adresse affichée, l'application et les options passées à uvicorn.
    """
    import uvicorn

    import mission_data.__main__ as M
    appels = []
    monkeypatch.setattr(M, "port_libre", lambda depart: PORT_LANCEMENT)
    monkeypatch.setattr(sys, "argv", ["mission_data", "--sans-navigateur"])
    monkeypatch.setattr(uvicorn, "run", lambda app, **kw: appels.append((app, kw)))
    M.main()
    sortie = capsys.readouterr().out
    assert len(appels) == 1
    app, options = appels[0]
    if isinstance(app, str):
        module, nom = app.split(":")
        app = getattr(importlib.import_module(module), nom)
    trouve = re.search(rf"http://127\.0\.0\.1:{PORT_LANCEMENT}/\?jeton=([A-Za-z0-9_\-]+)", sortie)
    assert trouve, f"adresse à secret absente de la console : {sortie!r}"
    return sortie, trouve.group(1), app, options


CLIENT_DE_TEST = {"httpx", "httpcore"}
"""Journaux du client de test (il écrit chaque URL demandée, `GET /?jeton=…` compris) : ils ne sont pas ceux du jeu."""

NIVEAUX_SANS_ACCES = {"warning", "error", "critical"}
"""Niveaux d'uvicorn qui taisent son journal d'accès (INFO), lequel écrirait `GET /?jeton=<secret>`."""


def journaux_du_jeu(caplog) -> str:
    """Texte des enregistrements journalisés pendant le test, hors ceux du client de test (serveur, uvicorn…)."""
    return "\n".join(caplog.handler.format(r) for r in caplog.records
                     if r.name.split(".")[0] not in CLIENT_DE_TEST)


def journal_d_acces_coupe(options: dict) -> bool:
    """Vrai si les options passées à `uvicorn.run` empêchent le journal d'accès d'écrire les adresses demandées."""
    return options.get("access_log") is False or str(options.get("log_level", "info")).lower() in NIVEAUX_SANS_ACCES


def test_rsec02_chaque_lancement_tire_un_nouveau_secret(serveur, monkeypatch, capsys, caplog, tmp_path):
    caplog.set_level(logging.DEBUG)
    debut = time.time() - 1
    _, s1, app, options = lancer(monkeypatch, capsys)
    _, s2, _, _ = lancer(monkeypatch, capsys)
    assert s1 != s2
    for s in (s1, s2):
        assert len(s) >= 22, "secret de moins de 128 bits"  # 16 octets en base64 urlsafe = 22 caractères
    assert options.get("host") == "127.0.0.1"  # R-SEC-16 : écoute locale seulement
    assert journal_d_acces_coupe(options), f"journal d'accès d'uvicorn actif : {options}"

    # le secret affiché est celui du serveur lancé, sur le port réel du lancement
    hote = f"http://127.0.0.1:{PORT_LANCEMENT}"
    with TestClient(app, base_url=hote) as c:
        ouvrir_session(c, s1)
        assert c.get("/api/parties").status_code == 401  # secret du lancement précédent
        ouvrir_session(c, s2)
        assert c.get("/api/parties").status_code == 200
        assert c.get("/api/parties", headers={"Host": f"127.0.0.1:{PORT}"}).status_code in REFUS_HOTE

    # ni journal du jeu ni fichier ne contient le secret
    journaux = journaux_du_jeu(caplog)
    assert s1 not in journaux and s2 not in journaux, "secret écrit dans un journal du jeu"
    exclus = {".git", ".venv", "node_modules", "__pycache__"}
    for dossier in {RACINE, tmp_path}:
        for racine, sous, fichiers in os.walk(dossier):
            sous[:] = [d for d in sous if d not in exclus]
            for nom in fichiers:
                f = Path(racine, nom)
                try:
                    if f.stat().st_mtime < debut:
                        continue
                    contenu = f.read_bytes()
                except OSError:
                    continue
                assert s1.encode() not in contenu and s2.encode() not in contenu, f"secret écrit dans {f}"


def test_rsec02_secret_tire_par_secrets_et_compare_a_temps_constant():
    """Contrôle statique, complété en revue : tirage par le module `secrets`, comparaison `compare_digest`."""
    sources = "\n".join(f.read_text(encoding="utf-8") for f in PAQUET.glob("*.py"))
    assert re.search(r"^\s*(import secrets|from secrets import)", sources, re.M), "module secrets non utilisé"
    assert "compare_digest" in sources, "comparaison du secret non faite à temps constant"


# ---------------------------------------------------------------------------
# R-SEC-02 renforcé (revue Securo T10, point 1) : jeton de session exigé dans un en-tête en plus du cookie
# ---------------------------------------------------------------------------
NOUVEAU_SECRET = "nouveau-secret-de-lancement-0123456789"


def test_rsec02_redirection_transmet_un_jeton_de_session_distinct_du_secret(serveur):
    with client_securise(serveur, session=False) as c:
        r = c.get(f"/?jeton={c.secret}", follow_redirects=False)
    assert r.status_code == 303, r.status_code
    location = r.headers["location"]
    cible = urlsplit(location)
    assert cible.path == "/" and not cible.query, f"la redirection garde une requête : {location}"
    assert c.secret not in location, "le secret de l'adresse est renvoyé à la page"
    jeton = jeton_de_redirection(r)
    assert jeton, f"pas de jeton de session dans le fragment de la redirection : {location!r}"
    assert len(jeton) >= 22, "jeton de session de moins de 128 bits"
    assert "no-store" in r.headers.get("cache-control", "")


def test_rsec02_secret_faux_ni_jeton_ni_cookie(serveur):
    with client_securise(serveur, session=False) as c:
        r = c.get("/?jeton=faux", follow_redirects=False)
    assert jeton_de_redirection(r) is None, r.headers.get("location")
    assert not r.headers.get_list("set-cookie")


def test_rsec02_cookie_sans_entete_jeton_repond_401_sur_toute_route_api(serveur):
    """Le cookie seul ne suffit plus, quelle que soit la route."""
    routes = routes_api(serveur) + [("GET", "/api/inexistante"), ("POST", "/api/inexistante")]
    assert len(routes) >= 15
    with client_securise(serveur) as c:
        assert len(c.cookies.jar) >= 1  # le cookie de session est bien là
        codes = {(m, u): envoyer_sans(c, m, u, (ENTETE_JETON,), json={} if m != "GET" else None).status_code
                 for m, u in routes}
    assert {k: v for k, v in codes.items() if v != 401} == {}


def test_rsec02_cookie_recu_par_un_autre_port_ne_pilote_pas_l_api(client, serveur):
    """Scénario de Securo : un programme qui écoute sur un autre port local reçoit le cookie du joueur (les
    cookies ne distinguent pas les ports), puis le rejoue avec l'hôte, l'origine et l'en-tête de la page du jeu.
    Il n'a pas le jeton, que seule la page du jeu détient : rien n'est lu, aucun code n'est exécuté.
    Le marqueur est écrit par un chemin relatif, dans `travail/` : le noyau confiné (T12, R-SEC-25) refuse toute
    écriture ailleurs, et le témoin final doit prouver que le même code s'exécute bien par la page du jeu."""
    p = creer_partie(serveur)
    marqueur = p.dossier / "travail" / "intrusion.txt"
    code = "open('intrusion.txt', 'w').write('x')"
    url = f"/api/parties/{p.id}/executer"
    cookie = "; ".join(f"{nom}={valeur}" for nom, valeur in client.cookies.items())
    assert cookie, "témoin : le joueur a un cookie de session"
    pirate = TestClient(serveur.app, base_url=origine())  # sans `with` : ne relance pas le cycle de vie
    entetes = {"Cookie": cookie, "Origin": origine(), ENTETE_APPLICATION: "1"}
    assert pirate.get("/api/parties", headers=entetes).status_code == 401
    assert pirate.post(url, json={"code": code}, headers=entetes).status_code == 401
    assert not marqueur.exists(), "code exécuté avec le seul cookie"
    r = client.post(url, json={"code": code})  # témoin : la page du jeu, elle, exécute
    assert r.status_code == 200 and r.json()["ok"], r.text


def test_rsec02_entete_jeton_sans_cookie_repond_401(client):
    """Le jeton complète le cookie, il ne le remplace pas."""
    assert client.headers.get(ENTETE_JETON), "jeton de session non transmis par la redirection de /?jeton="
    assert client.get("/api/parties").status_code == 200  # témoin
    client.cookies.clear()
    assert client.get("/api/parties").status_code == 401


@pytest.mark.parametrize("faux", ["faux", "", "PREFIXE", "SUFFIXE", "SECRET_DE_L_ADRESSE"])
def test_rsec02_mauvais_jeton_dans_l_entete_repond_401(client, faux):
    vrai = client.headers.get(ENTETE_JETON)
    assert vrai, "jeton de session non transmis par la redirection de /?jeton="
    valeur = {"PREFIXE": vrai[:-1], "SUFFIXE": vrai + "A", "SECRET_DE_L_ADRESSE": client.secret}.get(faux, faux)
    assert client.get("/api/parties", headers={ENTETE_JETON: valeur}).status_code == 401


@pytest.mark.parametrize("ordre", ["vrai_puis_faux", "faux_puis_vrai"])
def test_rsec02_entete_jeton_repete_repond_401(client, ordre):
    """Valeur ambiguë, comme pour `Host` et `Origin` : refusée."""
    vrai = client.headers.get(ENTETE_JETON)
    assert vrai, "jeton de session non transmis par la redirection de /?jeton="
    valeurs = [vrai, "faux"] if ordre == "vrai_puis_faux" else ["faux", vrai]
    r = client.get("/api/parties", headers=[(ENTETE_JETON, v) for v in valeurs])
    assert r.status_code == 401, r.status_code


def test_rsec02_jeton_d_un_lancement_precedent_refuse_meme_avec_le_nouveau_cookie(serveur):
    with client_securise(serveur) as c:
        ancien = c.headers.get(ENTETE_JETON)
        assert ancien, "jeton de session non transmis par la redirection de /?jeton="
        serveur.configurer(port=PORT, secret=NOUVEAU_SECRET)
        ouvrir_session(c, NOUVEAU_SECRET)
        nouveau = c.headers.get(ENTETE_JETON)
        assert nouveau != ancien, "même jeton de session d'un lancement à l'autre"
        assert c.get("/api/parties").status_code == 200  # témoin
        assert c.get("/api/parties", headers={ENTETE_JETON: ancien}).status_code == 401


def test_rsec02_le_client_web_garde_le_jeton_et_l_envoie():
    """Contrôle statique ; la preuve dans un vrai navigateur est faite en recette (parcours et captures).

    `api()` envoie `X-Mission-Jeton` ; le jeton vient d'un stockage lié à l'origine ; le fragment
    `#session=…` est effacé de la barre d'adresse ; le jeton n'est jamais mis dans un cookie lisible par script.
    """
    dossier = PAQUET / "web" / "js"
    outils = (dossier / "outils.js").read_text(encoding="utf-8")
    api = outils[outils.index("export async function api"):]
    api = api[:api.index("\n}\n")]
    assert ENTETE_JETON in api, "api() n'envoie pas l'en-tête X-Mission-Jeton"
    scripts = "\n".join(f.read_text(encoding="utf-8") for f in sorted(dossier.glob("*.js")))
    lues = set(re.findall(r"(?:localStorage|sessionStorage)\.getItem\(\s*([^,)]+?)\s*\)", outils))
    rangees = set(re.findall(r"(?:localStorage|sessionStorage)\.setItem\(\s*([^,)]+?)\s*,", scripts))
    assert lues & rangees, f"aucune clé rangée par la page et relue dans outils.js : lues {lues}, rangées {rangees}"
    assert "replaceState" in scripts, "le fragment #session= reste dans la barre d'adresse"
    assert "document.cookie" not in scripts


# ---------------------------------------------------------------------------
# R-SEC-03 : requêtes intersites refusées (M-03)
# ---------------------------------------------------------------------------
def test_rsec03_get_sans_origine_ni_entete_accepte(client):
    r = envoyer_sans(client, "GET", "/api/parties", ("origin", ENTETE_APPLICATION))
    assert r.status_code == 200, r.text


@pytest.mark.parametrize("autre", [
    "http://evil.example",
    "null",                                  # iframe isolée, fichier local
    "http://127.0.0.1:9999",                 # autre serveur local
    f"https://127.0.0.1:{PORT}",
    f"http://127.0.0.1:{PORT}.evil.example",
])
def test_rsec03_post_d_une_autre_origine_refuse(client, autre):
    r = client.post("/api/parties", json={"chemin": "x", "cible": "y"}, headers={"Origin": autre})
    assert r.status_code == 403, (autre, r.status_code)


@pytest.mark.parametrize("retire", ["origin", ENTETE_APPLICATION])
def test_rsec03_post_sans_origine_ou_sans_entete_application_refuse(client, retire):
    r = envoyer_sans(client, "POST", "/api/parties", (retire,), json={"chemin": "x", "cible": "y"})
    assert r.status_code == 403, (retire, r.status_code)


def test_rsec03_delete_sans_entete_application_refuse_partie_gardee(client, serveur):
    p = creer_partie(serveur)
    r = envoyer_sans(client, "DELETE", f"/api/parties/{p.id}", (ENTETE_APPLICATION,))
    assert r.status_code == 403, r.status_code
    assert (p.dossier / "partie.json").exists()


@pytest.mark.parametrize("cas", ["sans_entete", "origine_etrangere"])
def test_rsec03_import_multipart_intersites_refuse(client, serveur, cas):
    """Formulaire multipart envoyé par une autre page : requête simple, sans préliminaire CORS."""
    if cas == "sans_entete":
        with (JEUX / "logements_fr.csv").open("rb") as f:
            r = envoyer_sans(client, "POST", "/api/importer", (ENTETE_APPLICATION,),
                             files={"fichier": ("logements_fr.csv", f, "text/csv")})
    else:
        r = importer(client, headers={"Origin": "http://evil.example"})
    assert r.status_code == 403, r.status_code
    assert imports_vides(serveur)
    assert importer(client).status_code == 200  # témoin : le jeu, lui, importe
    assert not imports_vides(serveur)


def test_rsec03_solution_intersites_refusee_score_inchange(client, serveur):
    p = creer_partie(serveur)
    etat = p.dossier / "partie.json"
    avant = etat.read_bytes()
    url = f"/api/parties/{p.id}/missions/s1.charger/solution"
    r = envoyer_sans(client, "POST", url, (ENTETE_APPLICATION,), headers={"Origin": "http://evil.example"})
    assert r.status_code == 403, r.status_code
    assert etat.read_bytes() == avant
    r = client.post(url)  # témoin : le joueur, lui, voit la solution
    assert r.status_code == 200, r.text
    assert r.json()["suivi"]["statut"] == "vue"


@pytest.mark.parametrize("route", ["missions/s1.charger/indice", "redemarrer"])
def test_rsec03_post_sans_corps_intersites_refuse(client, serveur, route):
    p = creer_partie(serveur)
    r = envoyer_sans(client, "POST", f"/api/parties/{p.id}/{route}", (ENTETE_APPLICATION,),
                     headers={"Origin": "http://evil.example"})
    assert r.status_code == 403, r.status_code


def test_rsec03_executer_en_text_plain_refuse_code_non_execute(client, serveur):
    """Marqueur écrit par un chemin relatif, dans `travail/` (seul dossier inscriptible du noyau confiné, T12)."""
    p = creer_partie(serveur)
    marqueur = p.dossier / "travail" / "intrusion.txt"
    code = "open('intrusion.txt', 'w').write('x')"
    url = f"/api/parties/{p.id}/executer"
    r = client.post(url, content=json.dumps({"code": code}), headers={"Content-Type": "text/plain"})
    assert 400 <= r.status_code < 500, r.status_code
    assert not marqueur.exists(), "code exécuté malgré le type de contenu"
    r = client.post(url, json={"code": code})  # témoin : le même code, envoyé par le jeu, s'exécute
    assert r.status_code == 200 and r.json()["ok"], r.text
    assert marqueur.exists()


@pytest.mark.parametrize("type_contenu", ["text/plain", "application/x-www-form-urlencoded",
                                          "multipart/form-data; boundary=x"])
@pytest.mark.parametrize("route", ["/api/analyser", "/api/parties"])
def test_rsec03_route_json_refuse_un_autre_type_de_contenu(client, serveur, route, type_contenu):
    corps = {"chemin": "exemple-titanic", "cible": "Survived"}  # identifiant (R-SEC-05)
    r = client.post(route, content=json.dumps(corps), headers={"Content-Type": type_contenu})
    assert 400 <= r.status_code < 500, (route, type_contenu, r.status_code)
    assert serveur.registre.lister() == []


@pytest.mark.parametrize("cas", ["page_etrangere", "page_du_jeu"])
def test_rsec01_03_websocket_refuse_meme_sur_une_route_declaree(client, serveur, cas):
    """Une page web ouvre un websocket vers tout hôte sans préliminaire CORS ni en-tête propre : le jeu n'en
    sert aucun, et une route websocket ajoutée un jour ne doit pas échapper à la garde (M-01, M-03)."""
    atteinte = []

    @serveur.app.websocket("/api/ws-temoin")
    async def temoin(ws: WebSocket):
        atteinte.append(True)
        await ws.accept()
        await ws.send_text("ouvert")
        await ws.close()

    entetes = {"page_etrangere": {"Host": f"evil.example:{PORT}", "Origin": "http://evil.example"},
               "page_du_jeu": {}}[cas]
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/ws-temoin", headers=entetes) as ws:
            ws.receive_text()
    assert not atteinte, "la route websocket a été atteinte"


def test_rsec03_le_client_web_envoie_l_entete_application():
    """Toutes les requêtes de l'interface passent par `api()`, qui ajoute l'en-tête propre à l'application."""
    scripts = sorted((PAQUET / "web" / "js").glob("*.js"))
    avec_fetch = [f.name for f in scripts if "fetch(" in f.read_text(encoding="utf-8")]
    assert avec_fetch == ["outils.js"], avec_fetch
    outils = (PAQUET / "web" / "js" / "outils.js").read_text(encoding="utf-8")
    api = outils[outils.index("export async function api"):]
    api = api[:api.index("\n}\n")]
    assert ENTETE_APPLICATION in api, "api() n'ajoute pas l'en-tête X-Mission-Data"


# ---------------------------------------------------------------------------
# R-SEC-16 : aucune requête hors de 127.0.0.1 (revue Securo T10, point 2)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("chemin", ["/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"])
def test_rsec16_documentation_d_api_absente_meme_avec_session(client, chemin):
    """Swagger UI et ReDoc chargent leurs fichiers depuis un CDN ; `/openapi.json` décrit toute l'API."""
    assert client.get("/api/parties").status_code == 200  # témoin : la session est valide
    r = client.get(chemin)
    assert r.status_code == 404, (chemin, r.status_code)


# ---------------------------------------------------------------------------
# Non-régression demandée par Securo (revue T10, « utiles mais non exigés ») : verts dès l'écriture
# ---------------------------------------------------------------------------
def test_rsec01_host_repete_refuse(client):
    r = client.get("/api/parties", headers=[("Host", f"127.0.0.1:{PORT}"), ("Host", f"127.0.0.1:{PORT}")])
    assert r.status_code in REFUS_HOTE, r.status_code


def test_rsec03_preliminaire_cors_d_une_autre_origine_sans_autorisation(client):
    r = client.options("/api/parties", headers={
        "Origin": "http://evil.example", "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type, x-mission-data, x-mission-jeton"})
    autorisations = [n for n in r.headers if n.lower().startswith("access-control-allow-")]
    assert autorisations == [], autorisations


def test_rsec02_chemin_static_point_point_ne_contourne_pas_la_session(serveur):
    """`/static/…` est servi sans session : un `..` ne doit pas mener à une route de l'API.

    Points encodés (`%2E%2E`) : httpx normalise `..` mais pas sa forme encodée, que Starlette décode ; un
    programme qui n'est pas un navigateur peut envoyer l'une ou l'autre."""
    creer_partie(serveur)
    with client_securise(serveur, session=False) as c:
        req = c.build_request("GET", "/static/%2E%2E/api/parties")
        assert req.url.path == "/static/../api/parties"  # chemin reçu par le serveur, après décodage
        r = c.send(req)
    assert r.status_code != 200 or "parties" not in r.text, r.text


# ---------------------------------------------------------------------------
# Revue Securo de T15, points mineurs (ticket T11) ; comportement de la page : tests/test_page_jeton.py
# ---------------------------------------------------------------------------
def test_rsec02_secret_faux_redirige_vers_le_fragment_explicite(serveur):
    """Mineur (a) : la redirection d'un secret faux mène à `/#/`, sans jeton ni cookie (la page n'a rien à ranger,
    et un éventuel fragment `#session=` de l'adresse d'origine ne survit pas à la redirection)."""
    with client_securise(serveur, session=False) as c:
        r = c.get("/?jeton=faux", follow_redirects=False)
    assert r.status_code == 303, r.status_code
    assert r.headers["location"] == "/#/", r.headers["location"]
    assert not r.headers.get_list("set-cookie")


def test_rsec02_ni_jeton_ni_cookie_ni_secret_dans_aucune_reponse(serveur):
    """Mineur (b) : le jeton de session et la valeur du cookie ne paraissent que dans les en-têtes de l'échange
    (`Location`, `Set-Cookie`) ; le secret de l'adresse dans aucune réponse. Toutes les routes de l'API (sauf
    l'ouverture d'un cours, qui lance une application, et la suppression), les pages, les refus (400, 401, 403,
    404, 422), une erreur dans une cellule, et l'environnement que voit le noyau. Garde-fou de non-régression :
    vert dès l'écriture ; les témoins prouvent que les valeurs cherchées sont les bonnes."""
    with client_securise(serveur, session=False) as c:
        echange = c.get(f"/?jeton={c.secret}", follow_redirects=False)
        jeton = jeton_de_redirection(echange)
        cookies = [ck.value for ck in c.cookies.jar]
        assert jeton and jeton in echange.headers["location"], "témoin : jeton reçu dans l'échange"
        assert cookies and all(v in " ".join(echange.headers.get_list("set-cookie")) for v in cookies), "témoin"
        c.headers[ENTETE_JETON] = jeton
        p = creer_partie(serveur)
        reponses = []

        def envoyer(methode, url, sans=(), suivre=False, **kw):
            req = c.build_request(methode, url, **kw)
            for nom in sans:
                del req.headers[nom]
            reponses.append((f"{methode} {url}", c.send(req, follow_redirects=suivre)))

        for methode, url in routes_api(serveur):
            if "/cours/" in url or methode == "DELETE":
                continue
            url = url.replace("/parties/x", f"/parties/{p.id}").replace("/missions/x", "/missions/s1.types")
            envoyer(methode, url, json={} if methode != "GET" else None)
        executer = f"/api/parties/{p.id}/executer"
        envoyer("POST", executer, json={"code": "import os\ndict(os.environ)"})
        envoyer("POST", executer, json={"code": "1 / 0"})
        for url in ["/", "/static/js/app.js", "/static/js/outils.js", "/static/inexistant.js", "/api/inexistante",
                    "/docs", "/?jeton=faux"]:
            envoyer("GET", url)
        envoyer("GET", "/api/parties", sans=(ENTETE_JETON,))
        envoyer("POST", executer, sans=(ENTETE_APPLICATION,), json={"code": "1"})
        envoyer("GET", "/api/parties", headers={"Host": "evil.example"})
    assert len(reponses) >= 25
    codes = {r.status_code for _, r in reponses}
    assert {200, 400, 401, 403, 404}.issubset(codes), codes
    fuites = []
    for route, r in reponses:
        tout = r.text + "\n" + "\n".join(f"{n}: {v}" for n, v in r.headers.multi_items())
        fuites += [f"{route} ({r.status_code}) : {nom}" for nom, valeur in
                   [("jeton", jeton), ("secret", c.secret)] + [("cookie", v) for v in cookies] if valeur in tout]
    assert fuites == [], fuites
