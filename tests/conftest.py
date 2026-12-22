"""Fixtures communes des tests d'API : serveur sur des sauvegardes temporaires, client muni de l'hôte et du secret.

Réglage de test exigé par docs/securite/menaces.md §5 (R-SEC-01 à 03) : les tests fournissent l'hôte et le
secret de session comme le ferait le navigateur, sans jamais désactiver les protections.
"""
from __future__ import annotations

import contextlib
import importlib
import secrets
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient

PORT = 8765
ENTETE_APPLICATION = "X-Mission-Data"
ENTETE_JETON = "X-Mission-Jeton"
"""En-tête qui porte le jeton de session (R-SEC-02 renforcé, revue Securo T10 point 1), envoyé par `api()`."""


def origine(port: int = PORT) -> str:
    """Origine du serveur vue par le navigateur."""
    return f"http://127.0.0.1:{port}"


def jeton_de_redirection(reponse) -> str | None:
    """Jeton de session transmis par la redirection de `/?jeton=<secret>` : fragment `#session=<jeton>`.

    Le fragment n'est jamais envoyé à un serveur : seule la page du jeu (son origine, port compris) le lit.
    """
    if not reponse.is_redirect:
        return None
    fragment = urlsplit(reponse.headers.get("location", "")).fragment
    return (parse_qs(fragment).get("session") or [None])[0]


def ouvrir_session(c: TestClient, secret: str):
    """Ouvre la session comme la page du jeu : échange l'adresse de lancement contre le cookie, puis range le
    jeton de session reçu dans le fragment de la redirection (la page le garde dans son stockage) dans
    l'en-tête `X-Mission-Jeton` des requêtes suivantes. Sans jeton reçu (secret faux), l'en-tête déjà rangé
    reste, comme le stockage de la page. Rend la réponse de l'échange, sans suivre la redirection."""
    r = c.get(f"/?jeton={secret}", follow_redirects=False)
    jeton = jeton_de_redirection(r)
    if jeton:
        c.headers[ENTETE_JETON] = jeton
    return r


@contextlib.contextmanager
def client_securise(serveur, port: int = PORT, secret: str | None = None, *, session: bool = True):
    """Client de test tel que le navigateur du joueur après le lancement.

    `serveur.configurer(port=…, secret=…)` vaut un lancement ; `GET /?jeton=<secret>` est l'adresse ouverte au
    lancement, échangée contre le cookie de session et le jeton de session (`ouvrir_session`). Les requêtes
    portent l'origine du serveur et les en-têtes propres à l'application, comme `api()` dans
    `web/js/outils.js`. `session=False` : navigateur qui n'a pas l'adresse à secret (favori, autre compte).
    """
    secret = secret or secrets.token_urlsafe(32)
    serveur.configurer(port=port, secret=secret)
    with TestClient(serveur.app, base_url=origine(port)) as c:
        c.headers.update({"Origin": origine(port), ENTETE_APPLICATION: "1"})
        if session:
            r = ouvrir_session(c, secret)
            assert r.status_code in (200, 302, 303, 307), r.text
        c.secret = secret
        yield c


@pytest.fixture()
def serveur(tmp_path, monkeypatch):
    """Module `mission_data.serveur` rechargé, avec ses sauvegardes dans un dossier temporaire."""
    monkeypatch.setenv("MISSION_DATA_SAUVEGARDES", str(tmp_path / "sauvegardes"))
    import mission_data.partie as P
    import mission_data.serveur as S
    importlib.reload(P)
    importlib.reload(S)
    yield S
    S.registre.fermer_tout()


@pytest.fixture()
def client(serveur):
    """Client du joueur, session ouverte."""
    with client_securise(serveur) as c:
        yield c


def pytest_configure(config):
    """Dossier temporaire des tests dans le projet (T12, R-NO-02 « emplacement des sauvegardes »).

    Les tests rangent parties et dossiers de travail sous `--basetemp` ; un noyau confiné ne démarre que sur des
    sauvegardes du dossier du projet (`noyau.RACINE`). Sans `--basetemp`, le dossier est `<projet>/.tmp/pytest` ;
    un `--basetemp` hors du projet est refusé ici, avec la raison, plutôt que par chaque test de noyau.
    """
    from pathlib import Path

    from mission_data.noyau import RACINE
    base = config.option.basetemp
    if not base:
        config.option.basetemp = base = str(RACINE / ".tmp" / "pytest")
    if Path(base).resolve().is_relative_to(RACINE.resolve()):
        Path(base).resolve().parent.mkdir(parents=True, exist_ok=True)  # pytest ne crée que le dernier niveau
    else:
        raise pytest.UsageError(f"--basetemp {base} est hors du projet ({RACINE}) : un noyau confiné n'y démarre pas "
                                "(R-NO-02). Donnez un dossier sous le projet, par exemple .tmp/<agent>/pytest.")
