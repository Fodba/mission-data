"""Gestion du processus Python qui exécute le code du joueur.

Un `Noyau` garde ses variables d'une cellule à l'autre, comme un notebook.
Si une cellule dépasse le délai, le processus est arrêté puis relancé : les
variables sont perdues, et le préambule (imports, chemins) est rejoué.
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

RACINE = Path(__file__).resolve().parent.parent


class ErreurNoyau(RuntimeError):
    """Le noyau n'a pas pu répondre (arrêt brutal, délai dépassé, transmission impossible)."""


class Absent:
    """Marque une variable que le joueur n'a pas définie."""

    def __repr__(self) -> str:
        return "<absent>"


ABSENT = Absent()


def _encoder(obj) -> str:
    return base64.b64encode(pickle.dumps(obj, protocol=pickle.HIGHEST_PROTOCOL)).decode("ascii")


def _decoder(texte: str):
    return pickle.loads(base64.b64decode(texte))


class Noyau:
    def __init__(self, preambule: str = "", dossier_travail: Path | None = None):
        self.preambule = preambule
        self.dossier_travail = Path(dossier_travail) if dossier_travail else RACINE
        self._verrou = threading.RLock()
        self._proc: subprocess.Popen | None = None
        self._reponses: queue.Queue = queue.Queue()
        self._compteur = 0
        self.redemarrages = 0

    # -- cycle de vie -------------------------------------------------------
    def demarrer(self) -> None:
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
            threading.Thread(target=self._lire, args=(proc, self._reponses), daemon=True).start()
            threading.Thread(target=self._vider_erreurs, args=(proc,), daemon=True).start()
            pret = self._attendre(60)
            if not pret.get("pret"):
                raise ErreurNoyau("le noyau Python n'a pas démarré")
            if self.preambule:
                res = self.executer(self.preambule, delai=120)
                if not res["ok"]:
                    raise ErreurNoyau(f"préambule en échec : {res['erreur']}")

    def arreter(self) -> None:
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
        return self._proc is not None and self._proc.poll() is None

    @staticmethod
    def _lire(proc: subprocess.Popen, file: queue.Queue) -> None:
        for brut in proc.stdout:
            try:
                file.put(json.loads(brut.decode("utf-8")))
            except ValueError:
                continue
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
        return rep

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
                if rep.get("id") == requete["id"]:
                    return rep

    # -- opérations ---------------------------------------------------------
    def executer(self, code: str, delai: float = 90) -> dict:
        try:
            return self._requete({"op": "exec", "code": code}, delai)
        except ErreurNoyau as exc:
            return {
                "ok": False,
                "stdout": "",
                "resultat": None,
                "figures": [],
                "erreur": {"type": "Noyau", "message": str(exc), "trace": "", "ligne": None},
                "redemarre": True,
            }

    def obtenir(self, nom: str):
        rep = self._requete({"op": "get", "nom": nom}, 60)
        if not rep["ok"]:
            raise ErreurNoyau(rep["erreur"])
        if rep["absent"]:
            return ABSENT
        return _decoder(rep["valeur"])

    def injecter(self, **valeurs) -> None:
        rep = self._requete({"op": "set", "valeurs": {k: _encoder(v) for k, v in valeurs.items()}}, 60)
        if not rep["ok"]:
            raise ErreurNoyau(rep["erreur"])

    def evaluer(self, expr: str, delai: float = 120, **injections):
        """Évalue `expr` dans l'espace du joueur ; lève ErreurNoyau si l'expression échoue."""
        rep = self._requete(
            {"op": "eval", "expr": expr, "injecter": {k: _encoder(v) for k, v in injections.items()}}, delai
        )
        if not rep["ok"]:
            raise ErreurNoyau(rep["erreur"])
        return _decoder(rep["valeur"])

    def variables(self) -> list[dict]:
        return self._requete({"op": "vars"}, 30)["variables"]

    def figures(self) -> list[dict]:
        return self._requete({"op": "figures"}, 30)["figures"]
