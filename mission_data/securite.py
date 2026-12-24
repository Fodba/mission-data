"""Protection de l'API locale : seul le navigateur ouvert par le lancement peut s'en servir.

L'API exécute le code Python qu'on lui envoie (c'est la fonction du jeu) ; une autre page web ou un autre
compte du poste qui l'atteindrait prendrait le contrôle de l'ordinateur. Exigences R-SEC-01 à 03 de
`docs/securite/menaces.md` (menaces M-01 à M-03).

Chaque requête HTTP passe trois contrôles, dans cet ordre, avant toute route :

1. **Hôte** (R-SEC-01, rebinding DNS) : `Host` doit être `127.0.0.1:<port>` ou `localhost:<port>`, port réel
   du lancement ; sinon 400, pages statiques comprises. Une page qui fait pointer son propre domaine vers
   127.0.0.1 envoie son nom de domaine dans `Host` : elle est arrêtée ici, avant toute lecture du corps.
2. **Session** (R-SEC-02) : hors des pages publiques (`/` et `/static/…` en lecture), la requête doit porter
   **à la fois** le cookie de session du lancement et, dans l'en-tête `X-Mission-Jeton`, le jeton de session ;
   sinon 401. Cookie et jeton s'obtiennent en échangeant le secret de l'adresse ouverte au lancement
   (`Garde.ouvrir_session`). Un autre compte du poste, qui ne voit pas cette adresse, ne les a pas. Le cookie
   seul ne suffit pas : les cookies ne distinguent pas les ports, donc un programme qui écoute sur un autre
   port local le reçoit dès que le navigateur du joueur charge une de ses pages. Le jeton, lui, n'est remis
   que dans le fragment (`#session=…`) de la redirection : le fragment ne part vers aucun serveur, et seule
   la page du jeu (son origine, port compris) le range dans son stockage et l'envoie.
3. **Requêtes intersites** (R-SEC-03) : toute requête qui n'est pas une lecture (`GET`, `HEAD`) doit venir de la
   page du jeu (`Origin` du serveur), porter l'en-tête `X-Mission-Data` (qu'une autre page ne peut ajouter sans
   préliminaire CORS, que le serveur n'accorde jamais) et, si elle a un corps, le type de contenu attendu par
   la route (JSON, sauf l'import en multipart) ; sinon 403 ou 415.

Toute réponse porte en plus `ENTETES_PROTECTION` (R-SEC-10) : si du HTML venu d'un CSV ou d'une cellule passait un
jour l'échappement de la page, le navigateur refuserait d'exécuter ce qu'il contient.

Les pages publiques restent servies sans session pour que la page puisse dire au joueur quoi faire quand sa
session a expiré (docs/criteres-comprehension.md, C-13).
"""
from __future__ import annotations

import secrets
from dataclasses import dataclass

from starlette.datastructures import MutableHeaders
from starlette.requests import cookie_parser
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

ENTETE_APPLICATION = "x-mission-data"
"""En-tête propre à l'application, ajouté par `api()` dans `web/js/outils.js` (nom en minuscules, comme en ASGI)."""

ENTETE_JETON = "x-mission-jeton"
"""En-tête qui porte le jeton de session, ajouté par `api()` (R-SEC-02 renforcé)."""

METHODES_SURES = frozenset({"GET", "HEAD"})
TYPE_PAR_DEFAUT = "application/json"
TYPES_PAR_ROUTE = {"/api/importer": "multipart/form-data"}
"""Routes dont le corps n'est pas du JSON. Toute autre route n'accepte qu'un corps JSON : une nouvelle route est
protégée sans qu'on ait à y penser."""

MESSAGE_SESSION = ("Cette page n'est plus reliée au jeu : relancez Mission Data, "
                   "qui ouvre une nouvelle adresse à chaque lancement.")
MESSAGE_INTERSITES = "Requête refusée : elle ne vient pas de la page du jeu."

ENTETES_PROTECTION = {
    "Content-Security-Policy": "; ".join((
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data:",
        "connect-src 'self'",
        "object-src 'none'",
        "base-uri 'none'",
        "frame-ancestors 'none'",
        "form-action 'self'",
    )),
    "X-Content-Type-Options": "nosniff",
}
"""En-têtes de chaque réponse (R-SEC-10). Deux sources sortent de `'self'` : les styles en ligne, que CodeMirror et la
page posent, et les images `data:`, forme sous laquelle arrivent les figures des cellules. Une violation se corrige dans
la page, jamais en élargissant cette politique."""


@dataclass(frozen=True)
class Refus:
    """Réponse d'erreur décidée par la garde : code HTTP et message lisible par le joueur."""

    statut: int
    message: str


class _Lancement:
    """Paramètres de sécurité d'un lancement : port, secret de l'adresse, valeur du cookie, jeton de session.

    Trois valeurs distinctes, tirées au lancement : le secret (dans l'adresse ouverte, seulement), la valeur du
    cookie (que le navigateur renvoie seul, y compris à un autre port) et le jeton de session (que seule la page
    du jeu envoie, en en-tête). Le jeton ne doit pas valoir la valeur du cookie, sinon un cookie reçu par un
    autre port suffirait à le fabriquer.
    Le nom du cookie porte le port, car les cookies ne distinguent pas les ports : deux jeux lancés en même
    temps sur deux ports ne s'écrasent pas leurs sessions.
    """

    __slots__ = ("port", "secret", "valeur_cookie", "jeton_session", "nom_cookie", "hotes", "origines")

    def __init__(self, port: int, secret: str) -> None:
        self.port = port
        self.secret = secret.encode("utf-8")
        self.valeur_cookie = secrets.token_urlsafe(32).encode("ascii")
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

        Un nouvel appel tire un nouveau cookie et un nouveau jeton : les onglets du lancement précédent reçoivent 401.
        """
        if not secret:
            raise ValueError("secret de lancement vide")
        self._lancement = _Lancement(port, secret)

    def ouvrir_session(self, jeton: str) -> tuple[str, str, str] | None:
        """Échange le secret de l'adresse de lancement contre `(nom du cookie, valeur du cookie, jeton de session)`.

        Rend `None` si le secret est faux. Comparaison à temps constant : la durée de la réponse ne renseigne
        pas sur le nombre de caractères justes.
        """
        lancement = self._lancement
        if lancement is None or not secrets.compare_digest(jeton.encode("utf-8"), lancement.secret):
            return None
        return lancement.nom_cookie, lancement.valeur_cookie.decode("ascii"), lancement.jeton_session.decode("ascii")

    def examiner(self, methode: str, chemin: str, entetes: list[tuple[bytes, bytes]]) -> Refus | None:
        """Rend le refus à opposer à la requête, ou `None` si elle peut être servie.

        `entetes` est la liste ASGI (noms en minuscules, octets). Un en-tête de contrôle répété (`Host`,
        `Origin`, `X-Mission-Jeton`) est refusé : sa valeur serait ambiguë.
        """
        lancement = self._lancement
        valeurs = _regrouper(entetes)
        hotes = valeurs.get("host", [])
        if lancement is None or len(hotes) != 1 or hotes[0].lower() not in lancement.hotes:
            return Refus(400, "Hôte non autorisé.")
        sure = methode in METHODES_SURES
        if sure and _publique(chemin):
            return None
        if not self._session_valide(lancement, valeurs.get("cookie", []), valeurs.get(ENTETE_JETON, [])):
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
    def _session_valide(lancement: _Lancement, cookies: list[str], jetons: list[str]) -> bool:
        """Vrai si la requête porte le cookie de ce lancement ET un seul en-tête `X-Mission-Jeton` exact.

        Les en-têtes `Cookie` répétés sont réunis avant lecture, comme le ferait un navigateur ; l'en-tête de
        jeton répété est refusé (valeur ambiguë). Les deux comparaisons sont faites, à temps constant, avant de
        conclure : le refus ne dit pas laquelle des deux a échoué.
        """
        valeur = cookie_parser("; ".join(cookies)).get(lancement.nom_cookie)
        cookie_bon = valeur is not None and secrets.compare_digest(valeur.encode("utf-8"), lancement.valeur_cookie)
        jeton_bon = len(jetons) == 1 and secrets.compare_digest(jetons[0].encode("utf-8"), lancement.jeton_session)
        return cookie_bon and jeton_bon


class MiddlewareGarde:
    """Middleware ASGI qui applique `Garde.examiner` à chaque requête HTTP, avant le routage, et pose
    `ENTETES_PROTECTION` sur chaque réponse qui le traverse, refus compris.

    Une seule réponse ne le traverse pas : le 500 d'une exception imprévue, que Starlette fabrique à l'extérieur des
    middlewares ajoutés. `serveur._erreur_imprevue` y pose les mêmes en-têtes.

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
            send = _avec_protection(send)
            refus = self.garde.examiner(scope["method"], scope["path"], scope["headers"])
            if refus is not None:
                await JSONResponse({"detail": refus.message}, status_code=refus.statut)(scope, receive, send)
                return
        await self.app(scope, receive, send)


def _avec_protection(send: Send) -> Send:
    """`send` qui ajoute `ENTETES_PROTECTION` au départ de la réponse. Un en-tête déjà posé est remplacé : deux
    politiques sur une réponse se cumuleraient dans le navigateur."""
    async def envoyer(message: Message) -> None:
        if message["type"] == "http.response.start":
            MutableHeaders(scope=message).update(ENTETES_PROTECTION)
        await send(message)

    return envoyer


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
