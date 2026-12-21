"""Fixtures communes des tests d'API : serveur sur des sauvegardes temporaires, client muni de l'hôte et du secret.

Réglage de test exigé par docs/securite/menaces.md §5 (R-SEC-01 à 03) : les tests fournissent l'hôte et le
secret de session comme le ferait le navigateur, sans jamais désactiver les protections.
"""
from __future__ import annotations

import contextlib
import importlib
import secrets

import pytest
from fastapi.testclient import TestClient

PORT = 8765
ENTETE_APPLICATION = "X-Mission-Data"


def origine(port: int = PORT) -> str:
    """Origine du serveur vue par le navigateur."""
    return f"http://127.0.0.1:{port}"


@contextlib.contextmanager
def client_securise(serveur, port: int = PORT, secret: str | None = None, *, session: bool = True):
    """Client de test tel que le navigateur du joueur après le lancement.

    `serveur.configurer(port=…, secret=…)` vaut un lancement ; `GET /?jeton=<secret>` est l'adresse ouverte au
    lancement, échangée contre le cookie de session. Les requêtes portent l'origine du serveur et l'en-tête
    propre à l'application, comme `api()` dans `web/js/outils.js`. `session=False` : navigateur qui n'a pas
    l'adresse à secret (favori, autre compte).
    """
    secret = secret or secrets.token_urlsafe(32)
    serveur.configurer(port=port, secret=secret)
    with TestClient(serveur.app, base_url=origine(port)) as c:
        c.headers.update({"Origin": origine(port), ENTETE_APPLICATION: "1"})
        if session:
            r = c.get(f"/?jeton={secret}")
            assert r.status_code == 200, r.text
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
