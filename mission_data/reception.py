"""Réception d'un fichier envoyé par la page (formulaire `multipart/form-data`), par blocs et sous plafond (R-SEC-06).

Le formulaire de FastAPI (`UploadFile`) reçoit tout l'envoi avant que la route ne s'exécute : un fichier de plusieurs
Go remplirait la mémoire puis le dossier temporaire du système avant le moindre contrôle (menace M-05). Ici, le corps
de la requête est lu bloc par bloc, découpé au fil de l'eau (`python_multipart`, le découpeur qu'utilise Starlette), et
le contenu du fichier est écrit directement à sa place définitive : rien ne passe par un fichier temporaire.

La réception s'arrête :
- avant de rien lire, si la longueur annoncée (`Content-Length`) dépasse déjà le plafond et sa marge d'enveloppe ;
- au premier bloc qui fait dépasser le plafond au contenu du fichier (ou à l'envoi entier, enveloppe comprise).
Le fichier partiel est alors supprimé, comme après tout autre échec (envoi coupé, formulaire mal formé).
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import BinaryIO

from python_multipart.exceptions import MultipartParseError
from python_multipart.multipart import MultipartParser, parse_options_header
from starlette.requests import Request

MARGE_ENVELOPPE = 64 * 1024
"""Octets permis au-delà du plafond pour l'enveloppe du formulaire (séparateurs, en-têtes des parties, nom du
fichier) : un fichier de exactement le plafond doit passer, enveloppe comprise. Rien de ce surplus n'est écrit."""


class EnvoiRefuse(Exception):
    """L'envoi est refusé ; `raison` dit pourquoi, la route en fait sa réponse :
    - `trop_gros` : le plafond est dépassé (413) ;
    - `mal_forme` : ce n'est pas un formulaire lisible, ou il s'arrête avant sa fin ;
    - `absent` : le formulaire ne porte pas de fichier dans le champ attendu ;
    - toute autre raison levée par la fonction `ouvrir` de l'appelant (une extension refusée, par exemple)."""

    def __init__(self, raison: str):
        super().__init__(raison)
        self.raison = raison


class _Formulaire:
    """État du découpage d'un formulaire : la partie en cours, le fichier reçu, les octets comptés.

    Les méthodes `on_…` sont les rappels de `python_multipart.MultipartParser` ; elles s'exécutent pendant
    `MultipartParser.write`, et une `EnvoiRefuse` levée ici arrête la lecture de l'envoi."""

    def __init__(self, champ: str, plafond: int, ouvrir: Callable[[str], BinaryIO]):
        self.champ, self.plafond, self.ouvrir = champ, plafond, ouvrir
        self.fichier: BinaryIO | None = None  # fichier en cours d'écriture, puis fichier reçu (fermé)
        self.nom_envoye: str | None = None
        self.taille = 0
        self.fini = False
        self._ecrire = False  # la partie en cours est le fichier attendu (les autres parties sont ignorées)
        self._nom_entete, self._valeur_entete, self._disposition = b"", b"", b""

    def on_part_begin(self) -> None:
        """Nouvelle partie : ses en-têtes restent à lire."""
        self._ecrire, self._disposition = False, b""

    def on_header_field(self, data: bytes, start: int, end: int) -> None:
        """Morceau du nom d'un en-tête de la partie."""
        self._nom_entete += data[start:end]

    def on_header_value(self, data: bytes, start: int, end: int) -> None:
        """Morceau de la valeur d'un en-tête de la partie."""
        self._valeur_entete += data[start:end]

    def on_header_end(self) -> None:
        """Fin d'un en-tête : seul `Content-Disposition` compte (nom du champ, nom du fichier)."""
        if self._nom_entete.lower() == b"content-disposition":
            self._disposition = self._valeur_entete
        self._nom_entete, self._valeur_entete = b"", b""

    def on_headers_finished(self) -> None:
        """En-têtes lus : si c'est le premier fichier du champ attendu, l'appelant ouvre sa destination (il peut
        refuser le nom par une `EnvoiRefuse`). Un second fichier dans ce champ est ignoré, comme les autres champs."""
        _, options = parse_options_header(self._disposition)
        nom_champ = options.get(b"name", b"").decode("utf-8", "replace")
        if nom_champ != self.champ or b"filename" not in options or self.nom_envoye is not None:
            return
        self.nom_envoye = options[b"filename"].decode("utf-8", "replace")
        self.fichier = self.ouvrir(self.nom_envoye)
        self._ecrire = True

    def on_part_data(self, data: bytes, start: int, end: int) -> None:
        """Contenu de la partie : écrit s'il s'agit du fichier attendu, jusqu'au plafond et pas un octet au-delà."""
        if not self._ecrire:
            return
        self.taille += end - start
        if self.taille > self.plafond:
            raise EnvoiRefuse("trop_gros")
        self.fichier.write(data[start:end])

    def on_part_end(self) -> None:
        """Fin de la partie : le fichier attendu est complet."""
        self._ecrire = False

    def on_end(self) -> None:
        """Séparateur final lu : le formulaire est complet."""
        self.fini = True


async def recevoir(requete: Request, *, champ: str, plafond: int,
                   ouvrir: Callable[[str], BinaryIO]) -> tuple[str, Path]:
    """Reçoit le fichier du champ `champ` du formulaire de `requete`, sans dépasser `plafond` octets de contenu.

    `ouvrir(nom_envoye)` reçoit le nom du fichier tel que la page l'a envoyé, choisit la destination et rend le fichier
    ouvert en écriture binaire, créé par elle (son attribut `name` est son chemin) ; elle peut lever `EnvoiRefuse`.
    Rend `(nom_envoye, chemin)` du fichier complet. Lève `EnvoiRefuse` sinon ; dans tous les cas d'échec (y compris un
    envoi coupé par la page), le fichier partiel est supprimé avant que l'exception ne remonte.

    Les écritures sont faites dans la boucle de l'application, bloc par bloc (64 Ko au plus par bloc reçu) : chacune
    est brève, et aucune ne porte sur plus qu'un bloc."""
    type_contenu, options = parse_options_header(requete.headers.get("content-type", ""))
    limite = options.get(b"boundary")
    if type_contenu != b"multipart/form-data" or not limite:
        raise EnvoiRefuse("mal_forme")
    plafond_envoi = plafond + MARGE_ENVELOPPE
    annonce = requete.headers.get("content-length", "")
    if annonce.isdigit() and int(annonce) > plafond_envoi:  # refus sans rien lire du corps
        raise EnvoiRefuse("trop_gros")

    formulaire = _Formulaire(champ, plafond, ouvrir)
    rappels = {nom: getattr(formulaire, nom) for nom in (
        "on_part_begin", "on_header_field", "on_header_value", "on_header_end", "on_headers_finished",
        "on_part_data", "on_part_end", "on_end")}
    decoupeur = MultipartParser(limite, rappels)
    recu = 0
    try:
        try:
            async for bloc in requete.stream():
                recu += len(bloc)
                if recu > plafond_envoi:
                    raise EnvoiRefuse("trop_gros")
                decoupeur.write(bloc)
            decoupeur.finalize()
        except MultipartParseError:
            raise EnvoiRefuse("mal_forme") from None
        if formulaire.fichier is None:
            raise EnvoiRefuse("absent")
        if not formulaire.fini:
            raise EnvoiRefuse("mal_forme")
        formulaire.fichier.close()
    except BaseException:
        if formulaire.fichier is not None:
            formulaire.fichier.close()
            Path(formulaire.fichier.name).unlink(missing_ok=True)
        raise
    return formulaire.nom_envoye, Path(formulaire.fichier.name)
