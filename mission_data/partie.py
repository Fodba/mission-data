"""Une partie : un fichier client, une cible, la progression du joueur et son noyau Python.

Tout est sauvegardé dans `sauvegardes/<id>/` : copie du fichier source, export « sale »,
état de la partie (`partie.json`) et dossier de travail du noyau (`travail/`).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import threading
import time
import unicodedata
from datetime import datetime
from pathlib import Path

from .competences import COMPETENCES, DOMAINES
from .contexte import Contexte
from .missions import PAR_ID, TOUTES
from .missions.base import CHAPITRES
from .noyau import Noyau, ObjetNonTransmis
from .session import nouveau_noyau, preparer_mission

RACINE = Path(__file__).resolve().parent.parent
SAUVEGARDES = Path(os.environ.get("MISSION_DATA_SAUVEGARDES", RACINE / "sauvegardes"))

POINTS_BASE = 100
COUT_INDICE = 20
COUT_ESSAI = 10
PLANCHER = 30


def _slug(texte: str) -> str:
    t = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")[:30] or "fichier"


class Partie:
    def __init__(self, dossier: Path):
        self.dossier = Path(dossier)
        self.etat = json.loads((self.dossier / "partie.json").read_text(encoding="utf-8"))
        self._ctx: Contexte | None = None
        self._noyau: Noyau | None = None
        self.verrou = threading.RLock()  # accès au noyau et aux vérifications
        self._verrou_fichier = threading.Lock()  # écriture de partie.json

    # -- création et chargement --------------------------------------------
    @classmethod
    def creer(cls, source: Path, cible: str, nom: str | None = None) -> "Partie":
        source = Path(source)
        nom = nom or source.stem
        pid = f"{_slug(nom)}-{datetime.now():%Y%m%d-%H%M%S}"
        dossier = SAUVEGARDES / pid
        dossier.mkdir(parents=True)
        shutil.copy(source, dossier / "source.csv")
        etat = {"id": pid, "nom": nom, "fichier": source.name, "cible": cible,
                "cree": datetime.now().isoformat(timespec="seconds"), "modifie": None,
                "missions": {}, "derniere_mission": None}
        (dossier / "partie.json").write_text(json.dumps(etat, ensure_ascii=False, indent=2), encoding="utf-8")
        p = cls(dossier)
        try:
            p.ctx  # construit le contexte tout de suite : une cible inutilisable doit échouer ici
        except Exception:
            shutil.rmtree(dossier, ignore_errors=True)
            raise
        return p

    @property
    def id(self) -> str:
        return self.etat["id"]

    @property
    def ctx(self) -> Contexte:
        if self._ctx is None:
            self._ctx = Contexte(self.dossier / "source.csv", self.etat["cible"], self.dossier)
        return self._ctx

    @property
    def noyau(self) -> Noyau:
        if self._noyau is None or not self._noyau.vivant:
            self._noyau = nouveau_noyau(self.ctx)
        return self._noyau

    def redemarrer_noyau(self) -> None:
        if self._noyau:
            self._noyau.arreter()
        self._noyau = None
        _ = self.noyau

    def fermer(self) -> None:
        if self._noyau:
            self._noyau.arreter()

    def sauver(self) -> None:
        """Écrit l'état de façon atomique ; plusieurs requêtes peuvent sauver en même temps."""
        with self._verrou_fichier:
            self.etat["modifie"] = datetime.now().isoformat(timespec="seconds")
            texte = json.dumps(self.etat, ensure_ascii=False, indent=2, default=str)
            tmp = self.dossier / f"partie.json.{threading.get_ident()}.tmp"
            tmp.write_text(texte, encoding="utf-8")
            for essai in range(5):
                try:
                    tmp.replace(self.dossier / "partie.json")
                    return
                except PermissionError:  # Windows : le fichier est lu au même instant par un autre fil
                    time.sleep(0.05 * (essai + 1))
            tmp.replace(self.dossier / "partie.json")

    # -- état des missions ---------------------------------------------------
    def suivi(self, mid: str) -> dict:
        return self.etat["missions"].setdefault(mid, {"statut": "a_faire", "essais": 0, "indices": 0, "score": 0,
                                                      "cellules": None, "reponses": None, "resultat": None})

    def resultats(self) -> dict:
        return {mid: s.get("resultat") for mid, s in self.etat["missions"].items() if s.get("resultat") is not None}

    def ouvrir(self, mid: str) -> dict:
        m = PAR_ID[mid]
        ctx = self.ctx
        s = self.suivi(mid)
        if s["statut"] == "a_faire":
            s["statut"] = "en_cours"
        self.etat["derniere_mission"] = mid
        fournies = []
        if m.disponible(ctx) is None:
            with self.verrou:
                fournies = preparer_mission(m, ctx, self.noyau)
        self.sauver()
        d = m.description(ctx, self.resultats())
        d.update({"fournies": fournies, "suivi": self._suivi_public(mid),
                  "indices_vus": m.indices(ctx)[:s["indices"]] if d["disponible"] else [],
                  "bilan": m.bilan(ctx) if s["statut"] in ("reussie", "vue") else None,
                  "solution": self._solution_affichable(mid) if s["statut"] == "vue" else None,
                  "competences_detail": [COMPETENCES[c] for c in m.competences_pour(ctx) if c in COMPETENCES]})
        return d

    def _suivi_public(self, mid: str) -> dict:
        s = self.suivi(mid)
        return {k: s[k] for k in ("statut", "essais", "indices", "score", "cellules", "reponses")}

    def _solution_affichable(self, mid: str):
        m = PAR_ID[mid]
        sol = m.solution(self.ctx)
        if m.type == "code":
            return sol
        if m.type == "constats":
            return sol
        return sol

    def enregistrer_cellules(self, mid: str, cellules: list[str]) -> None:
        self.suivi(mid)["cellules"] = cellules
        self.sauver()

    def indice(self, mid: str) -> dict:
        m = PAR_ID[mid]
        s = self.suivi(mid)
        tous = m.indices(self.ctx)
        if s["indices"] < len(tous):
            s["indices"] += 1
            self.sauver()
        return {"indices_vus": tous[:s["indices"]], "restants": len(tous) - s["indices"]}

    def voir_solution(self, mid: str) -> dict:
        m = PAR_ID[mid]
        s = self.suivi(mid)
        if s["statut"] != "reussie":
            s["statut"] = "vue"
            s["score"] = 0
        self.sauver()
        return {"solution": self._solution_affichable(mid), "type": m.type, "bilan": m.bilan(self.ctx),
                "suivi": self._suivi_public(mid)}

    def soumettre(self, mid: str, reponses: dict | None = None) -> dict:
        """Vérifie la réponse du joueur, compte l'essai et met à jour le suivi de la mission.

        Une réponse que le jeu ne relit pas (objet hors de la liste d'échange : `ObjetNonTransmis`) donne M-NO-06
        sans compter l'essai : ni pénalité, ni changement de statut ou de score (R-NO-10).
        """
        m = PAR_ID[mid]
        ctx = self.ctx
        s = self.suivi(mid)
        with self.verrou:
            if m.type == "code":
                try:
                    verdict = m.verifier(ctx, self.noyau)
                except ObjetNonTransmis as refus:
                    return {"ok": False, "message": str(refus), "details": [], "gain": 0, "bilan": None,
                            "suivi": self._suivi_public(mid), "suivante": None}
            else:
                s["reponses"] = reponses
                verdict = m.verifier_decision(ctx, reponses or {}, self.resultats())
        deja = s["statut"] == "reussie"
        s["essais"] += 1
        gain = 0
        if verdict.ok:
            score = max(PLANCHER, POINTS_BASE - COUT_INDICE * s["indices"] - COUT_ESSAI * (s["essais"] - 1))
            if s["statut"] == "vue":
                score = 0
            if not deja or score > s["score"]:
                gain = max(0, score - s["score"])
                s["score"] = score
            if s["statut"] != "vue":
                s["statut"] = "reussie"
            s["resultat"] = _json_sur(verdict.resultat)
            s["date"] = datetime.now().isoformat(timespec="seconds")
        self.sauver()
        return {"ok": verdict.ok, "message": verdict.message, "details": verdict.details, "gain": gain,
                "bilan": m.bilan(ctx) if verdict.ok else None, "suivi": self._suivi_public(mid),
                "suivante": self.mission_suivante(mid) if verdict.ok else None}

    def mission_suivante(self, mid: str) -> str | None:
        ids = [m.id for m in TOUTES if m.disponible(self.ctx) is None]
        if mid not in ids:
            return None
        for autre in ids[ids.index(mid) + 1:]:
            if self.suivi(autre)["statut"] not in ("reussie", "vue"):
                return autre
        return None

    # -- vue d'ensemble -------------------------------------------------------
    def carte(self) -> dict:
        ctx = self.ctx
        chapitres = []
        for cid, nom, sous_titre in CHAPITRES:
            missions = []
            for m in TOUTES:
                if m.chapitre != cid:
                    continue
                raison = m.disponible(ctx)
                s = self.etat["missions"].get(m.id, {})
                missions.append({"id": m.id, "titre": m.titre, "type": m.type, "demandeur": m.demandeur,
                                 "disponible": raison is None, "raison": raison,
                                 "statut": s.get("statut", "a_faire"), "score": s.get("score", 0),
                                 "competences": list(m.competences_pour(ctx))})
            if missions:
                chapitres.append({"id": cid, "nom": nom, "sous_titre": sous_titre, "missions": missions})
        return {"partie": self.resume(), "chapitres": chapitres, "competences": self.maitrise(),
                "tache": {"cible": ctx.cible, "type": ctx.tache.type, "description": ctx.tache.description,
                          "annexe": ctx.annexe.description if ctx.annexe else None},
                "fichier": {"lignes": len(ctx.base), "lignes_source": ctx.lignes_source,
                            "colonnes": len(ctx.base.columns), "format": vars(ctx.fmt),
                            "pieges": ctx.pieges}}

    def resume(self) -> dict:
        jouables = self.etat.get("_jouables")
        faites = sum(1 for s in self.etat["missions"].values() if s.get("statut") in ("reussie", "vue"))
        reussies = sum(1 for s in self.etat["missions"].values() if s.get("statut") == "reussie")
        if self._ctx is not None:
            jouables = sum(1 for m in TOUTES if m.disponible(self._ctx) is None)
            if self.etat.get("_jouables") != jouables:
                self.etat["_jouables"] = jouables
        return {"id": self.id, "nom": self.etat["nom"], "fichier": self.etat["fichier"], "cible": self.etat["cible"],
                "cree": self.etat["cree"], "modifie": self.etat["modifie"], "xp": self.xp(),
                "faites": faites, "reussies": reussies, "jouables": jouables,
                "derniere_mission": self.etat.get("derniere_mission")}

    def xp(self) -> int:
        return int(sum(s.get("score", 0) for s in self.etat["missions"].values()))

    def maitrise(self) -> list[dict]:
        ctx = self.ctx
        par_comp: dict[str, list[tuple[str, float]]] = {}
        for m in TOUTES:
            if m.disponible(ctx) is not None:
                continue
            s = self.etat["missions"].get(m.id, {})
            for c in m.competences_pour(ctx):
                par_comp.setdefault(c, []).append((m.id, s.get("score", 0) / POINTS_BASE))
        domaines = []
        for did, nom, desc in DOMAINES:
            comps = []
            for cid, c in COMPETENCES.items():
                if c["domaine"] != did:
                    continue
                liste = par_comp.get(cid, [])
                niveau = sum(x for _, x in liste) / len(liste) if liste else None
                comps.append({**c, "niveau": niveau, "missions": [mid for mid, _ in liste]})
            couvertes = [c for c in comps if c["niveau"] is not None]
            niveau = sum(c["niveau"] for c in couvertes) / len(couvertes) if couvertes else 0
            domaines.append({"id": did, "nom": nom, "description": desc, "niveau": niveau, "competences": comps})
        return domaines


def _json_sur(obj):
    """Rend un résultat sérialisable en JSON (types NumPy, clés non textuelles)."""
    try:
        return json.loads(json.dumps(obj, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
    except (TypeError, ValueError):
        return str(obj)


class Registre:
    """Parties ouvertes en mémoire (une par dossier de sauvegarde)."""

    def __init__(self):
        self._parties: dict[str, Partie] = {}
        self._verrou = threading.Lock()

    def obtenir(self, pid: str) -> Partie:
        with self._verrou:
            if pid not in self._parties:
                dossier = SAUVEGARDES / pid
                if not (dossier / "partie.json").exists() or "/" in pid or "\\" in pid or ".." in pid:
                    raise KeyError(pid)
                self._parties[pid] = Partie(dossier)
            return self._parties[pid]

    def ajouter(self, p: Partie) -> None:
        with self._verrou:
            self._parties[p.id] = p

    def lister(self) -> list[dict]:
        res = []
        if not SAUVEGARDES.exists():
            return res
        for d in SAUVEGARDES.iterdir():
            f = d / "partie.json"
            if not f.exists():
                continue
            try:
                etat = json.loads(f.read_text(encoding="utf-8"))
            except (ValueError, OSError):  # fichier en cours de remplacement
                continue
            p = self._parties.get(etat["id"])
            if p is not None:
                res.append(p.resume())
                continue
            faites = sum(1 for s in etat["missions"].values() if s.get("statut") in ("reussie", "vue"))
            res.append({"id": etat["id"], "nom": etat["nom"], "fichier": etat["fichier"], "cible": etat["cible"],
                        "cree": etat["cree"], "modifie": etat.get("modifie"),
                        "xp": int(sum(s.get("score", 0) for s in etat["missions"].values())),
                        "faites": faites, "reussies": sum(1 for s in etat["missions"].values() if s.get("statut") == "reussie"),
                        "jouables": etat.get("_jouables"), "derniere_mission": etat.get("derniere_mission")})
        return sorted(res, key=lambda r: r.get("modifie") or r["cree"], reverse=True)

    def supprimer(self, pid: str) -> None:
        p = self.obtenir(pid)
        p.fermer()
        with self._verrou:
            self._parties.pop(pid, None)
        shutil.rmtree(p.dossier, ignore_errors=True)

    def fermer_tout(self) -> None:
        for p in self._parties.values():
            p.fermer()
