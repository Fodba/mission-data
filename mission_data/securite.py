"""Protection de l'API locale : seul le navigateur ouvert par le lancement peut s'en servir.

L'API exécute le code Python qu'on lui envoie (c'est la fonction du jeu) ; une autre page web ou un autre
compte du poste qui l'atteindrait prendrait le contrôle de l'ordinateur. Exigences R-SEC-01 à 03 de
`docs/securite/menaces.md` (menaces M-01 à M-03).

Chaque requête HTTP passe trois contrôles, dans cet ordre, avant toute route :

1. **Hôte** (R-SEC-01, rebinding DNS) : `Host` doit être `127.0.0.1:<port>` ou `localhost:<port>`, port réel
   du lancement ; sinon 400, pages statiques comprises. Une page qui fait pointer son propre domaine vers
   127.0.0.1 envoie son nom de domaine dans `Host` : elle est arrêtée ici, avant toute lecture du corps.
2. **Session** (R-SEC-02) : hors des pages publiques (`/` et `/static/…` en lecture), la requête doit porter le
   cookie de session du lancement ; sinon 401. Le cookie s'obtient en échangeant le secret de l'adresse ouverte
   au lancement (`Garde.ouvrir_session`). Un autre compte du poste, qui ne voit pas cette adresse, ne l'a pas.
3. **Requêtes intersites** (R-SEC-03) : toute requête qui n'est pas une lecture (`GET`, `HEAD`) doit venir de la
   page du jeu (`Origin` du serveur), porter l'en-tête `X-Mission-Data` (qu'une autre page ne peut ajouter sans
   préliminaire CORS, que le serveur n'accorde jamais) et, si elle a un corps, le type de contenu attendu par
   la route (JSON, sauf l'import en multipart) ; sinon 403 ou 415.

Les pages publiques restent servies sans session pour que la page puisse dire au joueur quoi faire quand sa
session a expiré (docs/criteres-comprehension.md, C-13).
"""
from __future__ import annotations

import secrets
from dataclasses import dataclass

from starlette.requests import cookie_parser
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

ENTETE_APPLICATION = "x-mission-data"
"""En-tête propre à l'application, ajouté par `api()` dans `web/js/outils.js` (nom en minuscules, comme en ASGI)."""

METHODES_SURES = frozenset({"GET", "HEAD"})
TYPE_PAR_DEFAUT = "application/json"
TYPES_PAR_ROUTE = {"/api/importer": "multipart/form-data"}
"""Routes dont le corps n'est pas du JSON. Toute autre route n'accepte qu'un corps JSON : une nouvelle route est
protégée sans qu'on ait à y penser."""

MESSAGE_SESSION = ("Cette page n'est plus reliée au jeu : relancez Mission Data, "
                   "qui ouvre une nouvelle adresse à chaque lancement.")
MESSAGE_INTERSITES = "Requête refusée : elle ne vient pas de la page du jeu."


@dataclass(frozen=True)
class Refus:
    """Réponse d'erreur décidée par la garde : code HTTP et message lisible par le joueur."""

    statut: int
    message: str


class _Lancement:
    """Paramètres de sécurité d'un lancement : port, secret de l'adresse, jeton de session.

    Le cookie ne transporte pas le secret de l'adresse mais un jeton distinct, tiré lui aussi au lancement :
    le secret n'est ainsi jamais conservé par le navigateur hors de l'adresse elle-même.
    Le nom du cookie porte le port, car les cookies ne distinguent pas les ports : deux jeux lancés en même
    temps sur deux ports ne s'écrasent pas leurs sessions.
    """

    __slots__ = ("port", "secret", "jeton_session", "nom_cookie", "hotes", "origines")

    def __init__(self, port: int, secret: str) -> None:
        self.port = port
        self.secret = secret.encode("utf-8")
        self.jeton_session = secrets.token_urlsafe(32).encode("ascii")
        self.nom_cookie = f"mission_data_{port}"
        self.hotes = frozenset({f"127.0.0.1:{port}", f"localhost:{port}"})
        self.origines = frozenset(f"http://{h}" for h in self.hotes)

    def __repr__(self) -> str:  # jamais le secret dans une trace ou un journal
        return f"<Lancement port={self.port}>"


class Garde:
    """Décide, pour chaque requête, si elle est servie ; `configurer` vaut un lancement.

    Tant qu'aucun lancement n'est configuré, toute requête est refusée : on ne sert rien par défaut.
    """

    def __init__(self) -> None:
        self._lancement: _Lancement | None = None

    def configurer(self, port: int, secret: str) -> None:
        """Fixe le port permis dans `Host` et `Origin` et le secret de l'adresse de lancement.

        Un nouvel appel tire un nouveau jeton de session : les onglets du lancement précédent reçoivent 401.
        """
        if not secret:
            raise ValueError("secret de lancement vide")
        self._lancement = _Lancement(port, secret)

    def ouvrir_session(self, jeton: str) -> tuple[str, str] | None:
        """Échange le secret de l'adresse de lancement contre le cookie de session `(nom, valeur)`.

        Rend `None` si le secret est faux. Comparaison à temps constant : la durée de la réponse ne renseigne
        pas sur le nombre de caractères justes.
        """
        lancement = self._lancement
        if lancement is None or not secrets.compare_digest(jeton.encode("utf-8"), lancement.secret):
            return None
        return lancement.nom_cookie, lancement.jeton_session.decode("ascii")

    def examiner(self, methode: str, chemin: str, entetes: list[tuple[bytes, bytes]]) -> Refus | None:
        """Rend le refus à opposer à la requête, ou `None` si elle peut être servie.

        `entetes` est la liste ASGI (noms en minuscules, octets). Un en-tête de contrôle répété (`Host`,
        `Origin`) est refusé : sa valeur serait ambiguë.
        """
        lancement = self._lancement
        valeurs = _regrouper(entetes)
        hotes = valeurs.get("host", [])
        if lancement is None or len(hotes) != 1 or hotes[0].lower() not in lancement.hotes:
            return Refus(400, "Hôte non autorisé.")
        sure = methode in METHODES_SURES
        if sure and _publique(chemin):
            return None
        if not self._session_valide(lancement, valeurs.get("cookie", [])):
            return Refus(401, MESSAGE_SESSION)
        if sure:
            return None
        origines = valeurs.get("origin", [])
        if len(origines) != 1 or origines[0] not in lancement.origines or not valeurs.get(ENTETE_APPLICATION):
            return Refus(403, MESSAGE_INTERSITES)
        if _a_un_corps(valeurs) and _type_contenu(valeurs) != TYPES_PAR_ROUTE.get(chemin, TYPE_PAR_DEFAUT):
            return Refus(415, "Type de contenu non accepté.")
        return None

    @staticmethod
    def _session_valide(lancement: _Lancement, cookies: list[str]) -> bool:
        """Vrai si les en-têtes `Cookie` portent le jeton de session de ce lancement.

        Les en-têtes `Cookie` répétés sont réunis avant lecture, comme le ferait un navigateur ; la comparaison
        est à temps constant, comme pour le secret de l'adresse.
        """
        valeur = cookie_parser("; ".join(cookies)).get(lancement.nom_cookie)
        return valeur is not None and secrets.compare_digest(valeur.encode("utf-8"), lancement.jeton_session)


class MiddlewareGarde:
    """Middleware ASGI qui applique `Garde.examiner` à chaque requête HTTP, avant le routage.

    Écrit en ASGI pur (et non en `BaseHTTPMiddleware`) : il ne touche pas au corps de la requête, qui n'est donc
    ni lu ni écrit sur le disque quand la requête est refusée.

    Toute connexion websocket est fermée avant d'atteindre une route (code 1008, violation de règle) : une page
    étrangère en ouvre une vers n'importe quel hôte sans préliminaire CORS ni en-tête propre, et la page du jeu
    n'en utilise aucune. Le refus est total plutôt que soumis aux trois contrôles, pour qu'une route websocket
    ajoutée un jour ne soit pas servie sans qu'on ait décidé comment la protéger. Les autres portées (`lifespan`)
    passent : elles ne viennent pas du réseau.
    """

    def __init__(self, app: ASGIApp, garde: Garde) -> None:
        self.app = app
        self.garde = garde

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
            return
        if scope["type"] == "http":
            refus = self.garde.examiner(scope["method"], scope["path"], scope["headers"])
            if refus is not None:
                await JSONResponse({"detail": refus.message}, status_code=refus.statut)(scope, receive, send)
                return
        await self.app(scope, receive, send)


def _publique(chemin: str) -> bool:
    """Pages servies sans session : la page d'accueil de l'interface et ses fichiers statiques."""
    return chemin == "/" or chemin.startswith("/static/")


def _regrouper(entetes: list[tuple[bytes, bytes]]) -> dict[str, list[str]]:
    """En-têtes ASGI regroupés par nom (minuscules) : chaque valeur est gardée, pour repérer les répétitions."""
    res: dict[str, list[str]] = {}
    for nom, valeur in entetes:
        res.setdefault(nom.decode("latin-1").lower(), []).append(valeur.decode("latin-1"))
    return res


def _a_un_corps(valeurs: dict[str, list[str]]) -> bool:
    """Vrai si la requête annonce un corps (longueur non nulle ou envoi par morceaux)."""
    return "transfer-encoding" in valeurs or any(v.strip() != "0" for v in valeurs.get("content-length", []))


def _type_contenu(valeurs: dict[str, list[str]]) -> str:
    """Type de contenu sans ses paramètres (`charset`, `boundary`), en minuscules ; vide s'il manque."""
    types = valeurs.get("content-type", [])
    return types[0].split(";")[0].strip().lower() if len(types) == 1 else ""
