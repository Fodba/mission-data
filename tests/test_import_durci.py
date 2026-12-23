"""T26 : import de fichier durci (`docs/securite/menaces.md` R-SEC-06, R-SEC-07 ; mineurs de Securo, revue de
sécurité de T16, `coordination/piloto.md` 2026-12-23 00:26).

Contrat fixé par ces tests (s'appuie sur T16 : identifiants `import-…`, `fichier_du_jeu`, messages M-ER) :
- R-SEC-06 : `/api/importer` refuse (413) un fichier de plus de `serveur.PLAFOND_IMPORT` octets, lu par blocs ; le
  fichier partiel est supprimé (rien ne reste dans `_imports/`). Le plafond vaut 100 Mo, compté comme l'explorateur
  de Windows les affiche : 100 × 1024 × 1024 octets (un fichier affiché « 100 Mo » est accepté). Le plafond est lu à
  chaque import (les tests le baissent pour éprouver la limite sans fabriquer 100 Mo).
- R-SEC-07 : le nom de stockage d'un import est généré par le serveur : deux imports du même nom donnent deux
  fichiers, aucun n'écrase l'autre ; un nom réservé de Windows (`CON.csv`, `nul.txt`, `Com1.tsv`, `LPT9.csv`,
  `aux.csv`, `PRN.csv`) est stocké sous un nom ordinaire ; un nom de 300 caractères ou avec des dossiers est stocké
  dans `_imports/` sous un nom sûr. Le joueur voit toujours le nom de son fichier (`nom` de l'analyse), pas le nom
  généré.
- Identifiants forgés (mineur 2 de Securo, régression de R-SEC-05) : `import-..\\x.csv`, `import-../x.csv`,
  `exemple-../x`, `import-C:x.csv`, `import-x.csv:flux`, `import-`, `exemple-` : 404 sur les trois routes qui
  prennent un fichier, aucune lecture, alors même qu'un fichier lisible existe à l'endroit visé.
- `verif.erreur_de` (mineur 1 de Securo, verif.py:54) : une exception du serveur dont le texte porte un chemin absolu
  (lecture d'un fichier qui échoue) donne une erreur sans ce chemin, ni le dossier personnel (« Message de Python »).
"""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from .test_erreurs_jeu import ROUTES, appeler, assert_sans_fuite, chaines, csv_valide, espion  # noqa: F401 (fixture)

MO = 1024 * 1024
RESERVES = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def contenu_csv(nombre: int = 40, entete: str = "a,b,c") -> bytes:
    """Un CSV lisible (`nombre` lignes, 3 colonnes)."""
    return (entete + "\n" + "".join(f"{i},{i * 2},x{i % 3}\n" for i in range(nombre))).encode("utf-8")


def importer(client, nom: str, contenu: bytes):
    return client.post("/api/importer", files={"fichier": (nom, contenu, "text/csv")})


def stockes(serveur) -> list[Path]:
    """Fichiers présents dans le dossier des imports (aucun si le dossier n'existe pas)."""
    return sorted(p for p in serveur.IMPORTS.iterdir()) if serveur.IMPORTS.exists() else []


def stocke(serveur, identifiant: str) -> Path:
    """Fichier désigné par l'identifiant rendu par l'import."""
    assert identifiant.startswith("import-"), identifiant
    return serveur.fichier_du_jeu(identifiant)


# ---------------------------------------------------------------------------
# R-SEC-06 : plafond de 100 Mo, lecture par blocs, fichier partiel supprimé
# ---------------------------------------------------------------------------
def test_rsec06_plafond_de_100_mo(serveur):
    """R-SEC-06 : le plafond de l'import est de 100 Mo (100 × 1024 × 1024 octets, validé par Fef)."""
    assert getattr(serveur, "PLAFOND_IMPORT", None) == 100 * MO, (
        f"R-SEC-06 : plafond de l'import absent ou faux : {getattr(serveur, 'PLAFOND_IMPORT', None)!r}")


def test_rsec06_100_mo_plus_un_octet_413_sans_fichier_restant(client, serveur):
    """R-SEC-06, recette de menaces.md : 100 Mo + 1 octet : 413, rien dans `_imports/`, réponse sans fuite."""
    r = importer(client, "enorme.csv", b"x" * (100 * MO + 1))
    assert r.status_code == 413, f"R-SEC-06 : 100 Mo + 1 octet accepté ({r.status_code}) : {r.text[:200]}"
    assert not stockes(serveur), f"R-SEC-06 : fichier partiel resté : {stockes(serveur)}"
    assert_sans_fuite(r)


def test_rsec06_limite_exacte_acceptee_un_octet_de_plus_refuse(client, serveur, monkeypatch):
    """R-SEC-06 : un fichier de exactement `PLAFOND_IMPORT` octets est accepté ; un octet de plus : 413, et le
    fichier partiel est supprimé (le premier import, lui, reste)."""
    contenu = contenu_csv()
    monkeypatch.setattr(serveur, "PLAFOND_IMPORT", len(contenu), raising=False)
    r = importer(client, "juste.csv", contenu)
    assert r.status_code == 200, f"R-SEC-06 : fichier à la limite refusé ({r.status_code}) : {r.text[:200]}"
    garde = stockes(serveur)
    assert len(garde) == 1 and garde[0].read_bytes() == contenu, garde

    r = importer(client, "trop.csv", contenu + b"9")
    assert r.status_code == 413, f"R-SEC-06 : un octet de trop accepté ({r.status_code}) : {r.text[:200]}"
    assert stockes(serveur) == garde, f"R-SEC-06 : fichier partiel resté : {stockes(serveur)}"
    assert_sans_fuite(r)


def envoyer_par_morceaux(client, app, nom: str, contenu: bytes, *, longueur_declaree: bool,
                         morceau: int = 64 * 1024) -> tuple[int | None, int]:
    """Envoie à `/api/importer` le fichier `contenu` par morceaux de `morceau` octets, en appelant l'application
    ASGI directement (le client de test lit tout le corps avant de l'envoyer) : rend le statut de la réponse et le
    nombre d'octets du corps que le serveur a pris. Mêmes en-têtes et cookie de session que `client`."""
    limite = "temoin-t26"
    debut = (f'--{limite}\r\nContent-Disposition: form-data; name="fichier"; filename="{nom}"\r\n'
             "Content-Type: text/csv\r\n\r\n").encode()
    fin = f"\r\n--{limite}--\r\n".encode()

    def morceaux():
        yield debut
        for i in range(0, len(contenu), morceau):
            yield contenu[i:i + morceau]
        yield fin

    entetes = [(k.lower().encode(), v.encode()) for k, v in client.headers.items()
               if k.lower() in ("origin", "x-mission-data", "x-mission-jeton")]
    entetes += [(b"host", client.base_url.netloc),
                (b"cookie", "; ".join(f"{k}={v}" for k, v in client.cookies.items()).encode()),
                (b"content-type", f"multipart/form-data; boundary={limite}".encode())]
    if longueur_declaree:
        entetes.append((b"content-length", str(len(debut) + len(contenu) + len(fin)).encode()))
    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST", "scheme": "http",
             "path": "/api/importer", "raw_path": b"/api/importer", "query_string": b"", "root_path": "",
             "headers": entetes, "client": ("127.0.0.1", 50000), "server": ("127.0.0.1", 8765)}
    etat = {"pris": 0, "statut": None}

    async def appeler():
        fini = asyncio.Event()
        source = morceaux()
        suivant = next(source)

        async def receive():
            nonlocal suivant
            if suivant is None:
                await fini.wait()
                return {"type": "http.disconnect"}
            corps, suivant = suivant, next(source, None)
            etat["pris"] += len(corps)
            return {"type": "http.request", "body": corps, "more_body": suivant is not None}

        async def send(message):
            if message["type"] == "http.response.start":
                etat["statut"] = message["status"]
            elif message["type"] == "http.response.body" and not message.get("more_body"):
                fini.set()

        await app(scope, receive, send)

    asyncio.run(appeler())
    return etat["statut"], etat["pris"] - len(debut)


@pytest.mark.parametrize("longueur_declaree", [True, False], ids=["longueur-declaree", "sans-longueur"])
def test_rsec06_envoi_trop_gros_arrete_au_plafond(client, serveur, monkeypatch, longueur_declaree):
    """R-SEC-06 (M-05 : disque ou mémoire remplis) : le serveur lit l'envoi par blocs et cesse de le prendre au
    plafond ; il ne reçoit pas un envoi de 16 fois le plafond en entier (ni en mémoire, ni dans un fichier
    temporaire) avant de le refuser. Avec une longueur déclarée trop grande, il peut refuser sans rien lire ; sans
    longueur (envoi par morceaux), il s'arrête au plus un bloc après le plafond. 413, rien dans `_imports/`."""
    plafond = 1024 * 1024
    monkeypatch.setattr(serveur, "PLAFOND_IMPORT", plafond, raising=False)
    statut, pris = envoyer_par_morceaux(client, serveur.app, "gros.csv", b"x" * (16 * plafond),
                                        longueur_declaree=longueur_declaree)
    assert statut == 413, f"R-SEC-06 : envoi de 16 Mo pour un plafond de 1 Mo : statut {statut}"
    assert pris <= 2 * plafond, f"R-SEC-06 : {pris} octets pris avant le refus (plafond {plafond})"
    assert not stockes(serveur), f"R-SEC-06 : fichier partiel resté : {stockes(serveur)}"


def test_rsec06_envoi_par_morceaux_temoin_sous_le_plafond(client, serveur):
    """Témoin de l'envoi par morceaux : un CSV ordinaire envoyé ainsi est importé (statut 200) ; la mesure de
    `test_rsec06_envoi_trop_gros_arrete_au_plafond` passe donc bien par la vraie route, session comprise."""
    contenu = contenu_csv(2000)
    statut, pris = envoyer_par_morceaux(client, serveur.app, "petit.csv", contenu, longueur_declaree=False,
                                        morceau=4096)
    assert statut == 200, f"témoin : import par morceaux refusé ({statut})"
    assert len(stockes(serveur)) == 1 and stockes(serveur)[0].read_bytes() == contenu


# ---------------------------------------------------------------------------
# R-SEC-07 : nom de stockage généré, jamais d'écrasement, noms réservés
# ---------------------------------------------------------------------------
def test_rsec07_deux_imports_du_meme_nom_deux_fichiers(client, serveur):
    """R-SEC-07 : deux imports de « ventes.csv » : deux identifiants, deux fichiers, chacun avec son contenu."""
    premier, second = contenu_csv(entete="a,b,c"), contenu_csv(entete="d,e,f")
    r1, r2 = importer(client, "ventes.csv", premier), importer(client, "ventes.csv", second)
    assert r1.status_code == 200 and r2.status_code == 200, (r1.text[:200], r2.text[:200])
    i1, i2 = r1.json()["chemin"], r2.json()["chemin"]
    assert i1 != i2, f"R-SEC-07 : même identifiant pour deux imports : {i1}"
    assert stocke(serveur, i1).read_bytes() == premier, "R-SEC-07 : le second import a écrasé le premier"
    assert stocke(serveur, i2).read_bytes() == second
    assert len(stockes(serveur)) == 2, stockes(serveur)
    analyse = client.post("/api/analyser", json={"chemin": i1}).json()
    assert analyse["colonnes"] == ["a", "b", "c"], f"R-SEC-07 : le premier import ne se relit plus : {analyse['colonnes']}"


@pytest.mark.parametrize("nom", ["CON.csv", "nul.txt", "Com1.tsv", "LPT9.csv", "aux.csv", "PRN.csv", "con.data.csv"])
def test_rsec07_nom_reserve_de_windows_stocke_sous_un_nom_ordinaire(client, serveur, nom):
    """R-SEC-07 (M-06) : un nom réservé ne vise pas un périphérique : le fichier est stocké dans `_imports/` sous un
    nom ordinaire, se relit, et l'import aboutit."""
    contenu = contenu_csv()
    r = importer(client, nom, contenu)
    assert r.status_code == 200, f"R-SEC-07 : import de {nom} : {r.status_code} : {r.text[:200]}"
    f = stocke(serveur, r.json()["chemin"])
    assert f.parent == serveur.IMPORTS and f.is_file(), f
    assert f.name.split(".")[0].upper() not in RESERVES, f"R-SEC-07 : nom réservé gardé : {f.name}"
    assert f.read_bytes() == contenu


@pytest.mark.parametrize("nom", ["x" * 296 + ".csv", "..\\..\\x.csv", "../dossier/x.csv", "a .csv", "C:x.csv"])
def test_rsec07_nom_long_ou_avec_dossiers_stocke_dans_les_imports(client, serveur, nom):
    """R-SEC-07 : nom de 300 caractères, dossiers, espace final, lecteur : l'import aboutit, le fichier est
    dans `_imports/` (premier niveau), sous un nom sûr d'au plus 100 caractères."""
    r = importer(client, nom, contenu_csv())
    assert r.status_code == 200, f"R-SEC-07 : import de {nom[:40]!r} : {r.status_code} : {r.text[:200]}"
    f = stocke(serveur, r.json()["chemin"])
    assert f.parent == serveur.IMPORTS and f.is_file(), f
    assert len(f.name) <= 100 and not f.name.endswith((".", " ")), f.name
    assert_sans_fuite(r)


def test_rsec07_le_joueur_voit_le_nom_de_son_fichier(client):
    """R-SEC-07 sans perte pour le joueur : le cadrage montre le nom de son fichier (`nom` de l'analyse), pas le nom
    généré pour le stockage."""
    r = importer(client, "mes ventes 2024.csv", contenu_csv())
    assert r.status_code == 200, r.text[:200]
    assert r.json()["nom"] == "mes ventes 2024", f"nom montré au joueur : {r.json()['nom']!r}"
    r = client.post("/api/analyser", json={"chemin": r.json()["chemin"]})
    assert r.json()["nom"] == "mes ventes 2024", f"nom montré au joueur après relecture : {r.json()['nom']!r}"


# ---------------------------------------------------------------------------
# Identifiants forgés (régression de R-SEC-05)
# ---------------------------------------------------------------------------
FORGES = ["import-..\\x.csv", "import-../x.csv", "exemple-../x", "exemple-..\\x", "import-C:x.csv",
          "import-x.csv:flux", "import-", "exemple-", "import-.", "import-..", "exemple-titanic\x00"]


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("identifiant", FORGES)
def test_identifiant_forge_404_sans_lecture(client, serveur, espion, tmp_path, monkeypatch, route, identifiant):
    """R-SEC-05 (mineur 2 de Securo) : un identifiant forgé donne 404 et rien n'est lu, alors qu'un CSV lisible
    existe là où il mène (`..` depuis `_imports/` ou `exemples/`, avec ou sans extension)."""
    exemples = tmp_path / "jeu" / "exemples"
    exemples.mkdir(parents=True)
    monkeypatch.setattr(serveur, "EXEMPLES", exemples)
    serveur.IMPORTS.mkdir(parents=True, exist_ok=True)
    for dossier in (serveur.IMPORTS.parent, exemples.parent):
        csv_valide(dossier, "x.csv")
        csv_valide(dossier, "x")
    r = appeler(client, route, identifiant)
    assert r.status_code == 404, f"R-SEC-05 : {route} accepte {identifiant!r} ({r.status_code}) : {r.text[:200]}"
    assert not espion, f"R-SEC-05 : {route} a ouvert un fichier pour {identifiant!r} : {espion}"
    assert_sans_fuite(r)


def test_identifiant_forge_temoin_un_import_reel_est_lu(client, serveur, espion):
    """Témoin : le même montage accepte un identifiant rendu par l'import (l'espion voit la lecture)."""
    r = importer(client, "vrai.csv", contenu_csv())
    assert r.status_code == 200, r.text[:200]
    espion.clear()
    r = appeler(client, "/api/analyser", r.json()["chemin"])
    assert r.status_code == 200, r.text[:200]
    assert espion, "témoin : l'espion ne voit pas la lecture d'un import réel"


# ---------------------------------------------------------------------------
# verif.erreur_de : pas de chemin absolu dans le message d'une exception du serveur (mineur 1 de Securo)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("sorte", ["FileNotFoundError", "PermissionError", "OSError-texte", "ValueError-texte"])
def test_erreur_de_exception_du_serveur_sans_chemin_absolu(sorte):
    """verif.py:54 : l'erreur rendue pour une exception du serveur (affichée sous « Message de Python ») ne porte ni
    le chemin absolu du fichier, ni le dossier personnel ; elle reste une erreur expliquée (titre, quoi)."""
    from mission_data import verif

    chemin = str(Path.home() / "Documents" / "clients secrets" / "export.csv")
    exc = {"FileNotFoundError": FileNotFoundError(2, "No such file or directory", chemin),
           "PermissionError": PermissionError(13, "Permission denied", chemin),
           "OSError-texte": OSError(f"lecture impossible de {chemin}"),
           "ValueError-texte": ValueError(f"Could not parse {chemin} at line 3")}[sorte]
    erreur = verif.erreur_de(exc)
    assert erreur is not None and erreur.get("titre") and erreur.get("quoi"), erreur
    textes = list(chaines(erreur))
    fuites = [t for t in textes if str(Path.home()) in t or "clients secrets" in t or ":\\" in t]
    assert not fuites, f"verif.erreur_de ({sorte}) : chemin du serveur rendu au joueur : {fuites}"
