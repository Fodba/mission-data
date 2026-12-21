"""Gestion du processus Python qui exécute le code du joueur.

Un `Noyau` garde ses variables d'une cellule à l'autre, comme un notebook.
Si une cellule dépasse le délai, le processus est arrêté puis relancé : les
variables sont perdues, et le préambule (imports, chemins) est rejoué.

Le noyau exécute du code quelconque : ce qu'il renvoie est traité comme une donnée non fiable (R-SEC-12, 22, 23).
- Chaque ligne du protocole est lue avec un plafond (`TAILLE_MAX_LIGNE`) ; une ligne trop longue, du JSON invalide ou
  une réponse d'un type inattendu font arrêter puis redémarrer le noyau, avec le message M-NO-08.
- Les valeurs relues (`obtenir`, `evaluer`) passent par le format d'échange sans pickle (`echange.decoder`) ; un objet
  hors de la liste fermée reste dans le noyau et lève `ObjetNonTransmis` (M-NO-06).
- Les sorties d'une cellule sont reprises par le serveur : HTML des tableaux construit ici (`rendu.completer`), tout
  HTML venu du noyau retiré, chaque figure vérifiée (`echange.figure_png`) ou écartée avec M-NO-09.

Dans l'autre sens (valeurs placées dans le noyau par le jeu : `injecter`, injections d'`evaluer`), pickle reste
employé : ces valeurs viennent du serveur (jeux de données, pipelines de référence entraînés), et c'est le noyau,
qui exécute déjà le code du joueur, qui les relit.
"""
from __future__ import annotations

import base64
import json
import os
import pickle
import queue
import subprocess
import sys
import threading
from pathlib import Path

from . import echange, rendu

RACINE = Path(__file__).resolve().parent.parent

TAILLE_MAX_LIGNE = 256 * 1024 * 1024
"""Taille maximale d'une ligne du protocole noyau → serveur, en octets (R-SEC-22). Copiée dans
`Noyau.taille_max_ligne`, lue à chaque démarrage du noyau."""

M_NO_06 = ("« {nom} » est un objet {type} que le jeu ne relit pas. Rangez-y un nombre, un texte, une liste, un "
           "tableau NumPy, une Series ou un DataFrame. Cet essai n'est pas compté.")
M_NO_06_TABLEAU_OBJET = ("« {nom} » est un tableau NumPy de textes ou d'objets ({type}) que le jeu ne relit pas : "
                         "convertissez-le en liste (`.tolist()`), par exemple "
                         "`reponse = df[\"ville\"].unique().tolist()`. Cet essai n'est pas compté.")
M_NO_06_CLE = ("Le dictionnaire « {nom} » a une clé que le jeu ne relit pas ({cle}). Utilisez des clés nombres ou "
               "textes, toutes distinctes (1, 1.0 et True comptent pour la même clé). Cet essai n'est pas compté.")
"""Variantes de M-NO-06 (docs/specs/noyau.md) : le cas général ne dit pas quoi faire d'un `.unique()` ni d'une clé
de dictionnaire refusée, les deux erreurs les plus probables chez un joueur qui débute."""
M_NO_08 = ("Le noyau a renvoyé une réponse trop volumineuse ou invalide : il a été redémarré. Vos cellules sont "
           "conservées. Si la cellule affichait un gros objet, affichez-en un extrait (`df.head()`).")
M_NO_09 = "Figure illisible : elle n'a pas été affichée."

LONGUEUR_MAX_TYPE = 200
"""Longueur maximale du nom de classe annoncé par le noyau pour un objet refusé (il entre dans M-NO-06)."""


class ErreurNoyau(RuntimeError):
    """Le noyau n'a pas pu répondre (arrêt brutal, délai dépassé, transmission impossible)."""


class ObjetNonTransmis(ErreurNoyau):
    """Valeur hors de la liste d'échange (R-NO-10) : elle reste dans le noyau. Le texte est M-NO-06.

    `nom` : la variable lue (ou l'expression évaluée) ; `type_objet` : le nom de sa classe ; `variante` et `cle`
    choisissent le texte (voir `echange.RefusEchange`). Une vérification qui le reçoit s'arrête sans compter l'essai
    (`partie.Partie.soumettre`).
    """

    def __init__(self, nom: str, type_objet: str, variante: str | None = None, cle: str | None = None):
        if variante == echange.VARIANTE_TABLEAU_OBJET:
            texte = M_NO_06_TABLEAU_OBJET.format(nom=nom, type=type_objet)
        elif variante == echange.VARIANTE_CLE and cle is not None:
            texte = M_NO_06_CLE.format(nom=nom, cle=cle)
        else:
            texte = M_NO_06.format(nom=nom, type=type_objet)
        super().__init__(texte)
        self.nom = nom
        self.type_objet = type_objet


class Absent:
    """Marque une variable que le joueur n'a pas définie."""

    def __repr__(self) -> str:
        return "<absent>"


ABSENT = Absent()


class _LigneRefusee:
    """Déposée dans la file des réponses par le lecteur quand une ligne viole le protocole."""

    def __init__(self, motif: str):
        self.motif = motif


class _ProtocoleRompu(Exception):
    """Le noyau a envoyé une ligne ou une réponse hors protocole : il faut le redémarrer (M-NO-08)."""


def _emballer(obj) -> str:
    """Valeur du serveur à placer dans le noyau, qui la relira (voir la docstring du module)."""
    return base64.b64encode(pickle.dumps(obj, protocol=pickle.HIGHEST_PROTOCOL)).decode("ascii")


# Champs d'une réponse à `exec`, avec leurs types : tout autre champ est ignoré, un type faux rompt le protocole.
_CHAMPS_EXECUTION = {"ok": (bool,), "stdout": (str,), "sorties": (list,), "resultat": (dict, type(None)),
                     "figures": (list,), "erreur": (dict, type(None)), "duree": (int, float)}


def _retirer_html(racine) -> None:
    """Retire toute clé `html` des dictionnaires de `racine` (parcours sans récursion : la profondeur est libre)."""
    pile = [racine]
    while pile:
        x = pile.pop()
        if isinstance(x, dict):
            x.pop("html", None)
            pile.extend(x.values())
        elif isinstance(x, list):
            pile.extend(x)


def _figure_verifiee(figure):
    """La figure telle quelle si c'est un PNG conforme (R-SEC-22), sinon la marque d'une figure écartée (M-NO-09)."""
    try:
        echange.figure_png(figure)
    except echange.RefusEchange:
        return {"ecartee": True, "message": M_NO_09}
    return figure


class Noyau:
    """Processus Python d'une partie : exécute les cellules, garde les variables, répond aux vérifications."""

    def __init__(self, preambule: str = "", dossier_travail: Path | None = None):
        self.preambule = preambule
        self.dossier_travail = Path(dossier_travail) if dossier_travail else RACINE
        self.taille_max_ligne = TAILLE_MAX_LIGNE
        self._verrou = threading.RLock()
        self._proc: subprocess.Popen | None = None
        self._reponses: queue.Queue = queue.Queue()
        self._compteur = 0
        self.redemarrages = 0

    # -- cycle de vie -------------------------------------------------------
    def demarrer(self) -> None:
        """(Re)lance le processus, attend qu'il soit prêt, puis rejoue le préambule."""
        with self._verrou:
            self.arreter()
            env = dict(os.environ)
            env["PYTHONIOENCODING"] = "utf-8"
            env["PYTHONUTF8"] = "1"
            env["MPLBACKEND"] = "Agg"
            env["PYTHONPATH"] = str(RACINE) + os.pathsep + env.get("PYTHONPATH", "")
            self.dossier_travail.mkdir(parents=True, exist_ok=True)
            options = {}
            if sys.platform == "win32":
                options["creationflags"] = subprocess.CREATE_NO_WINDOW
            self._proc = subprocess.Popen(
                [sys.executable, "-u", "-m", "mission_data.noyau_worker"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=str(self.dossier_travail),
                env=env,
                **options,
            )
            self._reponses = queue.Queue()
            proc = self._proc
            threading.Thread(target=self._lire, args=(proc, self._reponses, self.taille_max_ligne), daemon=True).start()
            threading.Thread(target=self._vider_erreurs, args=(proc,), daemon=True).start()
            try:
                pret = self._attendre(60)
            except (TimeoutError, _ProtocoleRompu):
                pret = {}
            if not pret.get("pret"):
                raise ErreurNoyau("le noyau Python n'a pas démarré")
            if self.preambule:
                res = self.executer(self.preambule, delai=120)
                if not res["ok"]:
                    raise ErreurNoyau(f"préambule en échec : {res['erreur']}")

    def arreter(self) -> None:
        """Tue le processus s'il tourne (ses variables sont perdues)."""
        with self._verrou:
            if self._proc and self._proc.poll() is None:
                self._proc.kill()
                try:
                    self._proc.wait(5)
                except subprocess.TimeoutExpired:
                    pass
            self._proc = None

    @property
    def vivant(self) -> bool:
        """Vrai si le processus du noyau tourne."""
        return self._proc is not None and self._proc.poll() is None

    @staticmethod
    def _lire(proc: subprocess.Popen, file: queue.Queue, plafond: int) -> None:
        """Lit les réponses du noyau, une ligne JSON chacune, sans jamais lire plus de `plafond` octets par ligne.

        À la première ligne hors protocole (trop longue, JSON invalide, autre chose qu'un objet), dépose
        `_LigneRefusee` et cesse de lire : le noyau sera redémarré par celui qui attend la réponse.
        """
        while True:
            brut = proc.stdout.readline(plafond + 1)
            if not brut:
                break
            if len(brut) > plafond and not brut.endswith(b"\n"):  # plafond + 1 octets sans fin de ligne
                file.put(_LigneRefusee("ligne trop longue"))
                return
            try:
                reponse = json.loads(brut)
            except (ValueError, RecursionError):
                file.put(_LigneRefusee("JSON invalide"))
                return
            if type(reponse) is not dict:
                file.put(_LigneRefusee("réponse qui n'est pas un objet JSON"))
                return
            file.put(reponse)
        file.put(None)  # fin du processus

    @staticmethod
    def _vider_erreurs(proc: subprocess.Popen) -> None:
        for _ in proc.stderr:  # messages des bibliothèques C : ignorés, mais lus pour ne pas bloquer
            pass

    def _attendre(self, delai: float) -> dict:
        try:
            rep = self._reponses.get(timeout=delai)
        except queue.Empty:
            raise TimeoutError from None
        if rep is None:
            raise ErreurNoyau("le processus Python s'est arrêté")
        if isinstance(rep, _LigneRefusee):
            raise _ProtocoleRompu(rep.motif)
        return rep

    def _rompre(self):
        """Réponse hors protocole : noyau arrêté puis relancé (variables perdues), ErreurNoyau avec M-NO-08."""
        with self._verrou:
            self.redemarrages += 1
            self.demarrer()
        raise ErreurNoyau(M_NO_08)

    def _requete(self, requete: dict, delai: float) -> dict:
        with self._verrou:
            if not self.vivant:
                self.demarrer()
            self._compteur += 1
            requete["id"] = self._compteur
            self._proc.stdin.write((json.dumps(requete) + "\n").encode("utf-8"))
            self._proc.stdin.flush()
            while True:
                try:
                    rep = self._attendre(delai)
                except TimeoutError:
                    self.redemarrages += 1
                    self.demarrer()
                    raise ErreurNoyau(
                        f"délai de {delai:.0f} s dépassé : le noyau a été redémarré, les variables sont perdues"
                    ) from None
                except _ProtocoleRompu:
                    self._rompre()
                if rep.get("id") == requete["id"]:
                    return rep

    def _valeur(self, rep: dict, nom: str):
        """Valeur transmise par une réponse à `get` ou `eval`, décodée sans pickle.

        Refus du noyau (objet hors liste) : `ObjetNonTransmis`. Erreur du noyau (expression qui lève) : `ErreurNoyau`
        avec son texte. Réponse malformée ou valeur indécodable : protocole rompu (M-NO-08).
        """
        refus = rep.get("refus")
        if refus is not None:
            variante, cle = rep.get("variante"), rep.get("cle")
            if (type(refus) is not str or not 0 < len(refus) <= LONGUEUR_MAX_TYPE
                    or variante not in (None, *echange.VARIANTES)
                    or not (cle is None or (type(cle) is str and len(cle) <= echange.LONGUEUR_MAX_CLE
                                            and cle.isprintable()))):
                self._rompre()
            raise ObjetNonTransmis(nom, refus, variante, cle)
        if rep.get("ok") is not True:
            erreur = rep.get("erreur")
            if type(erreur) is not str:
                self._rompre()
            raise ErreurNoyau(erreur)
        if "valeur" not in rep:
            self._rompre()
        try:
            return echange.decoder(rep["valeur"])
        except echange.RefusEchange:
            self._rompre()

    # -- opérations ---------------------------------------------------------
    def executer(self, code: str, delai: float = 90) -> dict:
        """Exécute une cellule ; rend ses sorties prêtes pour la page (voir `_preparer_execution`)."""
        try:
            rep = self._requete({"op": "exec", "code": code}, delai)
            if any(type(rep.get(cle)) not in types for cle, types in _CHAMPS_EXECUTION.items()):
                self._rompre()
        except ErreurNoyau as exc:
            return {
                "ok": False,
                "stdout": "",
                "resultat": None,
                "figures": [],
                "erreur": {"type": "Noyau", "message": str(exc), "trace": "", "ligne": None},
                "redemarre": True,
            }
        return self._preparer_execution({cle: rep[cle] for cle in _CHAMPS_EXECUTION})

    @staticmethod
    def _preparer_execution(res: dict) -> dict:
        """Sorties d'une cellule, reprises par le serveur avant d'aller à la page.

        Tout HTML venu du noyau est retiré, celui des tableaux est construit ici (R-SEC-23) ; chaque figure est
        vérifiée, une figure non conforme est remplacée à sa place par M-NO-09 (R-SEC-22, sans bloquer la cellule).
        """
        _retirer_html(res)
        res["resultat"] = rendu.completer(res["resultat"])
        for item in res["sorties"]:
            if type(item) is dict and item.get("type") == "objet":
                item["valeur"] = rendu.completer(item.get("valeur"))
        res["figures"] = [_figure_verifiee(f) for f in res["figures"]]
        return res

    def obtenir(self, nom: str):
        """Valeur de la variable `nom` du joueur, `ABSENT` si elle n'existe pas ; `ObjetNonTransmis` hors liste."""
        rep = self._requete({"op": "get", "nom": nom}, 60)
        if rep.get("absent") is True and rep.get("ok") is True:
            return ABSENT
        return self._valeur(rep, nom)

    def injecter(self, **valeurs) -> None:
        """Place des valeurs du serveur dans l'espace du joueur (variables fournies par une mission)."""
        rep = self._requete({"op": "set", "valeurs": {k: _emballer(v) for k, v in valeurs.items()}}, 60)
        if rep.get("ok") is not True:
            raise ErreurNoyau(str(rep.get("erreur")))

    def evaluer(self, expr: str, delai: float = 120, **injections):
        """Évalue `expr` dans l'espace du joueur, avec `injections` en plus, sans rien y ajouter.

        Lève `ErreurNoyau` si l'expression échoue, `ObjetNonTransmis` si son résultat sort de la liste d'échange :
        pour un estimateur, on évalue ce qu'on veut en savoir (`modele.predict(X).tolist()`, `type(m).__name__`).
        """
        rep = self._requete({"op": "eval", "expr": expr, "injecter": {k: _emballer(v) for k, v in injections.items()}},
                            delai)
        return self._valeur(rep, expr)

    def variables(self) -> list[dict]:
        """Résumé des variables du joueur (panneau Variables), calculé dans le noyau."""
        variables = self._requete({"op": "vars"}, 30).get("variables")
        if type(variables) is not list:
            self._rompre()
        return variables

    def figures(self) -> list[dict]:
        """Description des figures de la dernière cellule, pour vérifier un graphique demandé."""
        figures = self._requete({"op": "figures"}, 30).get("figures")
        if type(figures) is not list:
            self._rompre()
        return figures
