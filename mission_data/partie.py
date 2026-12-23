"""Une partie : un fichier client, une cible, la progression du joueur et son noyau Python.

Tout est sauvegardé dans `sauvegardes/<id>/` : copie du fichier source, export « sale »,
état de la partie (`partie.json`) et dossier de travail du noyau (`travail/`).

Le récit de la partie (EF-18) tient dans deux champs de `partie.json` : `dossier` (`exemple` : nom de l'exemple
rédigé, ou `fiche` : la fiche saisie pour un fichier importé) et `recit` (`bulles_vues` : chapitres dont la bulle
d'Inès a été vue). Une partie créée avant ces champs s'ouvre en formules neutres. Les textes eux-mêmes viennent
de `recit.py` et sont recalculés à chaque lecture : retour du jury et épilogue suivent les résultats enregistrés.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import threading
import time
import unicodedata
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from . import messages as MSG
from . import recit as R
from .competences import COMPETENCES, DOMAINES
from .contexte import Contexte
from .missions import PAR_ID, TOUTES
from .missions.base import CHAPITRES
from .noyau import ErreurNoyau, Noyau, ObjetNonTransmis
from .session import creer_noyau, preparer_mission

RACINE = Path(__file__).resolve().parent.parent
SAUVEGARDES = Path(os.environ.get("MISSION_DATA_SAUVEGARDES", RACINE / "sauvegardes"))

POINTS_BASE = 100
COUT_INDICE = 20
COUT_ESSAI = 10
PLANCHER = 30


class PartieSupprimee(LookupError):
    """La partie a été supprimée pendant la requête : son dossier ne reçoit plus rien (le serveur répond 404)."""


def _slug(texte: str) -> str:
    t = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")[:30] or "fichier"


class Partie:
    """Une partie ouverte : son état (`partie.json`), son contexte de fichier et son noyau Python."""

    def __init__(self, dossier: Path):
        self.dossier = Path(dossier)
        self.etat = json.loads((self.dossier / "partie.json").read_text(encoding="utf-8"))
        self._ctx: Contexte | None = None
        self._noyau: Noyau | None = None
        self.verrou = threading.RLock()  # accès au noyau et aux vérifications
        self._verrou_fichier = threading.Lock()  # écriture de partie.json
        # Construction du contexte : le préchauffage (fil d'arrière-plan lancé à l'ouverture) et la première
        # requête la demandent en même temps ; sans verrou, chacun réécrit l'export abîmé pendant que l'autre le
        # relit, et la lecture d'un fichier vide échoue (EmptyDataError, vu sur test_recit après un relancement).
        self._verrou_ctx = threading.Lock()
        self._jouables: int | None = None  # missions jouables, calculé une fois (`calculer_jouables`)
        self._verrou_jouables = threading.Lock()
        self._calcul_lance = False  # le calcul en arrière-plan de l'accueil est déjà parti
        # Préchauffage demandé (`prechauffer_noyau`) : une fois par partie, tant qu'il n'est pas retiré par
        # `liberer_noyau_prechauffe` (une autre partie est préchauffée) ; lu et écrit sous `_verrou_prechauffage`.
        self._prechauffage_lance = False
        self._verrou_prechauffage = threading.Lock()
        # Le noyau a servi à une action du joueur (mission, cellule, variables, redémarrage) : il porte ses variables
        # et n'est plus arrêté quand une autre partie se préchauffe.
        self._noyau_sert = False
        # Posé par `fermer` (partie supprimée, serveur arrêté) : plus aucun noyau ne démarre pour cette partie.
        self._fermee = False
        # Posé par `supprimer`, lu par `sauver` sous `_verrou_fichier` : plus rien ne s'écrit dans le dossier.
        self._supprimee = False
        # La dernière cellule exécutée dans la partie a-t-elle réussi (`noter_execution`) ? En mémoire seulement : après
        # un relancement, le carnet n'a pas été réexécuté, et rien n'empêche de soumettre (R-ER-15). Remis à vrai à
        # l'ouverture d'une mission : l'erreur d'un autre carnet ne bloque pas celui-ci.
        self._execution_reussie = True

    # -- création et chargement --------------------------------------------
    @classmethod
    def creer(cls, source: Path, cible: str, nom: str | None = None, fiche: dict | None = None, *,
              fichier: str | None = None) -> "Partie":
        """Crée la partie sur une copie de `source`. Un exemple garde son dossier rédigé (la fiche est ignorée) ;
        un fichier importé garde la fiche saisie (`recit.Fiche.propre()`, vide si « Plus tard »).

        `fichier` : nom du fichier tel que le joueur le connaît, montré dans la partie ; celui de `source` par défaut
        (un import est stocké sous un nom généré, R-SEC-07 : le serveur passe le nom du joueur)."""
        source = Path(source)
        fichier = fichier or source.name
        nom = nom or Path(fichier).stem
        exemple = R.nom_exemple(source)
        pid = f"{_slug(nom)}-{datetime.now():%Y%m%d-%H%M%S}"
        dossier = SAUVEGARDES / pid
        dossier.mkdir(parents=True)
        shutil.copy(source, dossier / "source.csv")
        etat = {"id": pid, "nom": nom, "fichier": fichier, "cible": cible,
                "cree": datetime.now().isoformat(timespec="seconds"), "modifie": None,
                "missions": {}, "derniere_mission": None,
                "dossier": {"exemple": exemple, "fiche": {} if exemple else dict(fiche or {})},
                "recit": {"bulles_vues": []}}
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
        """Contexte du fichier, construit une seule fois, même si plusieurs fils le demandent ensemble."""
        if self._ctx is None:
            with self._verrou_ctx:
                if self._ctx is None:
                    self._ctx = Contexte(self.dossier / "source.csv", self.etat["cible"], self.dossier)
        return self._ctx

    @property
    def noyau(self) -> Noyau:
        """Noyau de la partie pour une action du joueur, démarré si besoin (appelant : sous `verrou`). Le même objet
        sert d'un redémarrage à l'autre : il garde son SID, donc ses droits (R-SEC-25). Un bac à sable impossible à
        mettre en place lève `EchecBacASable` (M-NO-01) ; une partie fermée, `ErreurNoyau` (`_demarrer_noyau`).

        Toute demande passe ici, sauf le préchauffage : elle marque le noyau comme ayant servi (`_noyau_sert`)."""
        self._noyau_sert = True
        return self._demarrer_noyau()

    def _demarrer_noyau(self) -> Noyau:
        """Crée et démarre le noyau s'il n'est pas en marche (appelant : sous `verrou`).

        Une partie fermée n'en démarre plus : la suppression attend la fin d'un démarrage en cours (`fermer`), mais
        une ouverture de mission ou une cellule qui attendait le verrou l'obtient ensuite ; sans ce refus, elle
        démarrerait pour une partie supprimée un noyau orphelin qui tiendrait ses fichiers jusqu'à l'arrêt du jeu
        (revue de Securo, T23)."""
        if self._fermee:
            raise ErreurNoyau("Cette partie est fermée : son noyau Python ne démarre plus.")
        if self._noyau is None:
            self._noyau = creer_noyau(self.ctx)
        if not self._noyau.vivant:
            self._noyau.demarrer()
        return self._noyau

    def noyau_pour_cellule(self, mid: str | None) -> Noyau:
        """Noyau qui va exécuter une cellule de la mission `mid` (appelant : sous `verrou`).

        S'il n'était pas en marche (mission ouverte sur un M-NO-01 puis « Réessayez », ou processus arrêté depuis),
        il démarre ici, vierge : les variables fournies par la mission sont alors posées avant la cellule, comme à
        l'ouverture et après « Redémarrer ». Un échec du démarrage lève `ErreurNoyau` (M-NO-01)."""
        en_marche = self._noyau is not None and self._noyau.vivant
        noyau = self.noyau
        if not en_marche and mid in PAR_ID:
            preparer_mission(PAR_ID[mid], self.ctx, noyau)
        return noyau

    def prechauffer_noyau(self, liberer: "Partie | None" = None,
                          derniere: Callable[[], "Partie | None"] = lambda: None) -> None:
        """Démarre le noyau de la partie en arrière-plan, une fois par partie ouverte, ou de nouveau si une autre
        partie préchauffée depuis l'a libéré (`liberer_noyau_prechauffe`) (T23).

        Le démarrage d'un noyau est fait à 95 % des imports de numpy, pandas et matplotlib (mesures de T23) ; payé
        pendant que le joueur lit la lettre, l'ordre ou la carte, il ne s'ajoute plus à l'ouverture de sa première
        mission. Le fil tient `verrou`, comme une ouverture de mission : celle qui arrive pendant le préchauffage
        l'attend, l'indicateur affiche « Préparation du bac à sable… » (R-NO-14), puis elle trouve le noyau prêt. Un
        échec du bac à sable (M-NO-01) n'est pas affiché ici : l'ouverture de la mission redémarre le noyau et le dit
        (« Réessayez »).

        `liberer` : partie préchauffée juste avant celle-ci (`Registre.prechauffer`). Son noyau, s'il n'a servi à
        rien, est arrêté dans le même fil, avant que celui-ci démarre : un seul noyau préchauffé à la fois, et la
        mémoire est rendue avant d'en reprendre (M-18).

        `derniere` : partie dont la carte a été lue en dernier, relue au moment de libérer (`Registre.prechauffer`).
        La libération est décidée à la lecture de la carte mais exécutée plus tard, une fois `liberer.verrou` obtenu
        (jusqu'à ~10 s si `liberer` démarre encore) ; si le joueur est revenu à `liberer` entre-temps, elle n'a plus
        lieu d'être (revue de Testo, T23)."""
        with self._verrou_prechauffage:
            lancer = not (self._prechauffage_lance or self._fermee)
            if lancer:
                self._prechauffage_lance = True
        if lancer or liberer is not None:
            threading.Thread(target=self._prechauffer, args=(liberer, derniere, lancer),
                             name=f"prechauffage-{self.id}", daemon=True).start()

    def _prechauffer(self, liberer: "Partie | None", derniere: Callable[[], "Partie | None"], lancer: bool) -> None:
        """Corps du fil de `prechauffer_noyau` : arrête le noyau inutilisé de `liberer`, puis démarre celui de la
        partie si `lancer`. Le fil ne tient jamais le verrou de deux parties à la fois (pas d'interblocage entre deux
        préchauffages croisés). La demande est relue sous `verrou`, que `fermer` et `liberer_noyau_prechauffe`
        prennent aussi : une partie fermée ou libérée pendant que ce fil attendait ne démarre aucun noyau."""
        if liberer is not None:
            liberer.liberer_noyau_prechauffe(derniere)
        if not lancer:
            return
        with self.verrou:
            with self._verrou_prechauffage:
                voulu = self._prechauffage_lance
            if not voulu or self._fermee or (self._noyau is not None and self._noyau.vivant):
                return
            try:
                self._demarrer_noyau()
            except ErreurNoyau:
                pass  # M-NO-01 : redit par l'ouverture de la mission, qui relance le démarrage (docstring ci-dessus)

    def liberer_noyau_prechauffe(self, derniere: Callable[[], "Partie | None"] = lambda: None) -> None:
        """Arrête le noyau préchauffé de la partie s'il n'a servi à aucune action du joueur, et retire la demande de
        préchauffage : revenir à cette partie la préchauffera de nouveau. Appelé quand une autre partie se
        préchauffe (`prechauffer_noyau`, argument `liberer`).

        Un noyau qui a servi (`_noyau_sert`) porte les variables du joueur : il reste en vie, comme avant T23. Ce
        drapeau ne repasse jamais à faux : il est lu une première fois avant `verrou`, pour ne pas attendre la fin
        d'une cellule longue du joueur sur cette partie avant de préchauffer l'autre (remarque de Testo, T23).

        Rien n'est libéré si la partie est redevenue `derniere()`, la dernière carte lue. Ce contrôle et le retrait
        de la demande se font d'un seul tenant sous `_verrou_prechauffage`, que `prechauffer_noyau` prend aussi
        après que le registre a désigné la partie : soit le retour du joueur est vu ici et rien n'est arrêté, soit
        il voit la demande retirée et relance le préchauffage."""
        if self._noyau_sert:
            return
        with self.verrou:
            if self._noyau_sert:
                return
            with self._verrou_prechauffage:
                if derniere() is self:
                    return
                self._prechauffage_lance = False
            if self._noyau is not None and self._noyau.vivant:
                self._noyau.arreter()

    def etat_noyau(self) -> str:
        """État du noyau pour la page (`Noyau.etat`), sans le démarrer ni prendre `verrou` : la requête qui le
        démarre tient ce verrou pendant toute la préparation. « arrete » tant qu'aucun noyau n'a été créé."""
        noyau = self._noyau
        return noyau.etat if noyau is not None else "arrete"

    def reseau_noyau(self) -> str | None:
        """État du réseau mesuré par la sonde du noyau à son dernier démarrage (`Noyau.reseau` : « bloque » ou
        « ouvert »), None tant qu'aucun noyau n'a démarré ou pendant un démarrage. Comme `etat_noyau` : sans
        démarrer le noyau ni prendre `verrou` (R-NO-15)."""
        noyau = self._noyau
        return noyau.reseau if noyau is not None else None

    # -- récit (EF-18) ---------------------------------------------------------
    def dossier_client(self) -> dict:
        """Dossier résolu de la partie (`recit.resoudre`), avec la cible retenue au cadrage."""
        return dossier_de(self.etat)

    def fiche(self) -> dict | None:
        """Fiche saisie (fichier importé, ou partie d'avant le récit), `None` pour un exemple."""
        d = self.etat.get("dossier") or {}
        return None if d.get("exemple") else dict(d.get("fiche") or {})

    def modifier_fiche(self, fiche: dict) -> None:
        """Remplace la fiche d'un fichier importé (R-SC-07, depuis la carte) ; un exemple n'en a pas."""
        if self.fiche() is None:
            raise ValueError("Ce dossier d'exemple a déjà sa fiche rédigée.")
        self.etat["dossier"] = {"exemple": None, "fiche": dict(fiche)}
        self.sauver()

    def marquer_bulle_vue(self, cid: str) -> None:
        """Retient que la bulle d'Inès du chapitre `cid` a été vue (R-SC-12, A-SC-04)."""
        vues = self.etat.setdefault("recit", {}).setdefault("bulles_vues", [])
        if cid not in vues:
            vues.append(cid)
            self.sauver()

    def _fichier(self) -> dict:
        """Nom et dimensions du fichier de la partie, cités par la lettre et l'ordre de mission (lignes du
        fichier entier, même si le jeu n'en garde qu'un extrait)."""
        ctx = self.ctx
        return {"nom": self.etat["fichier"], "lignes": ctx.lignes_source, "colonnes": len(ctx.base.columns)}

    def lettre(self) -> dict:
        """Lettre du client (R-SC-08), relisible depuis la carte."""
        return R.lettre(self.dossier_client(), self._fichier(), self.fiche())

    def ordre(self) -> dict:
        """Ordre de mission (R-SC-10), relisible depuis la carte."""
        return R.ordre(self.dossier_client(), self.ctx, R.bareme(POINTS_BASE, COUT_INDICE, COUT_ESSAI, PLANCHER))

    def jury(self, cid: str) -> dict | None:
        """Retour du jury du chapitre `cid`, ou `None` tant que sa soutenance n'est pas passée."""
        mid = SOUTENANCE_DU_CHAPITRE.get(cid)
        if mid is None or not R.soutenance_passee(self.etat["missions"], mid):
            return None
        return R.jury(cid, self.dossier_client(), self.resultats())

    def epilogue(self) -> dict | None:
        """Épilogue (R-SC-13) une fois la soutenance finale passée, sinon `None`."""
        if not R.soutenance_passee(self.etat["missions"], R.SOUTENANCES[-1]):
            return None
        reussies = sum(1 for s in self.etat["missions"].values() if s.get("statut") == "reussie")
        competences = sum(1 for d in self.maitrise() for c in d["competences"] if (c["niveau"] or 0) > 0)
        return R.epilogue(self.dossier_client(), self.resultats(), {"missions": reussies, "xp": self.xp(),
                                                              "competences": competences})

    def redemarrer_noyau(self) -> None:
        """Repart d'un noyau vierge (variables perdues), même SID ; droits rétablis au démarrage."""
        if self._noyau:
            self._noyau.arreter()
        _ = self.noyau

    def fermer(self) -> None:
        """Arrête le noyau de la partie (suppression, arrêt du serveur) et annule un préchauffage qui n'a pas encore
        démarré. Sous `verrou` : un démarrage en cours (préchauffage, ouverture) se termine d'abord, puis est arrêté."""
        self._fermee = True
        with self.verrou:
            if self._noyau:
                self._noyau.arreter()

    def supprimer(self) -> None:
        """Ferme la partie, puis efface son dossier de sauvegarde (R-SEC-13). Appelant : `Registre.supprimer`.

        La partie est marquée supprimée avant `fermer`, qui peut attendre la fin d'un démarrage : une requête qui
        obtient le verrou de la partie entre-temps ne sauve plus rien (`PartieSupprimee`). L'effacement se fait sous
        `_verrou_fichier` : une sauvegarde déjà commencée finit avant lui, au lieu de laisser un fichier temporaire
        dans un dossier en cours d'effacement, qui l'empêcherait de disparaître."""
        self._supprimee = True
        self.fermer()
        with self._verrou_fichier:
            shutil.rmtree(self.dossier, ignore_errors=True)

    def sauver(self) -> None:
        """Écrit l'état de façon atomique ; plusieurs requêtes peuvent sauver en même temps. Une partie supprimée
        pendant la requête lève `PartieSupprimee` (le serveur répond 404) : rien ne s'écrit plus dans son dossier."""
        with self._verrou_fichier:
            if self._supprimee:
                raise PartieSupprimee(self.id)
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
        """Ouvre une mission : énoncé calculé sur le fichier, variables fournies, suivi, et qui la demande."""
        m = PAR_ID[mid]
        ctx = self.ctx
        s = self.suivi(mid)
        self._execution_reussie = True
        jouable = m.disponible(ctx) is None
        if jouable:  # une mission injouable sur ce fichier ne se joue pas : ni « en cours », ni « dernière mission »
            if s["statut"] == "a_faire":
                s["statut"] = "en_cours"
            self.etat["derniere_mission"] = mid
        fournies = []
        if jouable:
            with self.verrou:
                try:
                    noyau = self.noyau
                except ErreurNoyau:
                    # Seul l'échec du démarrage (bac à sable, M-NO-01) est absorbé : la mission s'ouvre quand même, la
                    # première cellule affiche le message, et le démarrage qu'elle relance pose les variables
                    # fournies (`noyau_pour_cellule`). Une erreur pendant la pose elle-même remonte : une mission
                    # ouverte sans ses variables, sans rien dire, finirait en NameError incompréhensible.
                    noyau = None
                if noyau is not None:
                    fournies = preparer_mission(m, ctx, noyau)
        self.sauver()
        d = m.description(ctx, self.resultats())
        d.update({"fournies": fournies, "suivi": self._suivi_public(mid),
                  "indices_vus": m.indices(ctx)[:s["indices"]] if d["disponible"] else [],
                  "bilan": m.bilan(ctx) if s["statut"] in ("reussie", "vue") else None,
                  "solution": self._solution_affichable(mid) if s["statut"] == "vue" else None,
                  "competences_detail": [COMPETENCES[c] for c in m.competences_pour(ctx) if c in COMPETENCES],
                  "personne": R.personne(m.demandeur, self.dossier_client())})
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
        """Vérifie une mission et met le score à jour ; une soutenance réussie ajoute le retour du jury, la
        soutenance finale l'épilogue (R-SC-12, R-SC-13).

        Une réponse que le jeu ne relit pas (objet hors de la liste d'échange : `ObjetNonTransmis`) donne M-NO-06
        sans compter l'essai : ni pénalité, ni changement de statut ou de score (R-NO-10).
        """
        m = PAR_ID[mid]
        ctx = self.ctx
        s = self.suivi(mid)
        with self.verrou:
            if m.type == "code":
                if not self._execution_reussie:
                    return self._non_evalue(mid, "M-ER-02")
                try:
                    verdict = m.verifier(ctx, self.noyau)
                except ObjetNonTransmis as refus:
                    return {"ok": False, "message": refus.texte, "details": [], "gain": 0, "bilan": None,
                            "suivi": self._suivi_public(mid), "suivante": None,
                            "message_jeu": {"id": "M-NO-06", "quoi": refus.texte, "action": None, "code": None,
                                            "pourquoi": "Le jeu ne relit que des valeurs simples, pour ne jamais "
                                                        "exécuter de code venu du noyau.",
                                            "que_faire": "Cet essai n'est pas compté."}}
            else:
                s["reponses"] = reponses
                verdict = m.verifier_decision(ctx, reponses or {}, self.resultats())
        if verdict.non_evalue:  # `reponse` absente : ni essai, ni changement de score (R-ER-15)
            return self._non_evalue(mid, verdict.non_evalue)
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
        res = {"ok": verdict.ok, "message": verdict.message, "details": verdict.details, "gain": gain,
               "erreur": verdict.erreur,
               "bilan": m.bilan(ctx) if verdict.ok else None, "suivi": self._suivi_public(mid),
               "suivante": self.mission_suivante(mid) if verdict.ok else None,
               "jury": self.jury(m.chapitre) if verdict.ok and m.demandeur == "jury" else None}
        if verdict.ok and mid == R.SOUTENANCES[-1]:
            res["epilogue"] = self.epilogue()
        return res

    def noter_execution(self, reussie: bool) -> None:
        """Retient que la dernière cellule exécutée a réussi ou non : une soumission après une exécution en erreur est
        impossible à évaluer (M-ER-02, R-ER-15)."""
        self._execution_reussie = reussie

    def _non_evalue(self, mid: str, ident: str) -> dict:
        """Réponse d'une soumission impossible à évaluer (R-ER-15) : le message M-ER, ni essai, ni score, ni statut."""
        message = MSG.detail(ident)
        return {"ok": False, "message": message["quoi"], "details": [], "gain": 0, "bilan": None,
                "suivi": self._suivi_public(mid), "suivante": None, "message_jeu": message}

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
        """Vue d'ensemble de la partie : chapitres et missions, maîtrise, tâche, fichier, et le récit (R-SC-10 à 14,
        R-SC-18) : dossier, lettre, ordre de mission, semaine en cours, épilogue."""
        ctx = self.ctx
        dossier = self.dossier_client()
        vues = set((self.etat.get("recit") or {}).get("bulles_vues") or [])
        personnes = {qui: R.personne(qui, dossier) for qui in ("cheffe", "client", "jury")}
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
                                 "competences": list(m.competences_pour(ctx)),
                                 "personne": personnes.get(m.demandeur, personnes["cheffe"])})
            if missions:
                chapitres.append({"id": cid, "nom": nom, "sous_titre": sous_titre, "missions": missions,
                                  "recit": R.recit(cid, dossier), "bulle": R.bulle(cid, dossier),
                                  "bulle_vue": cid in vues, "jury": self.jury(cid)})
        return {"partie": self.resume(), "chapitres": chapitres, "competences": self.maitrise(),
                "dossier": R.public(dossier), "fiche": self.fiche(), "lettre": self.lettre(), "ordre": self.ordre(),
                "semaine": R.semaine(self.etat["missions"]), "epilogue": self.epilogue(),
                "tache": {"cible": ctx.cible, "type": ctx.tache.type, "description": ctx.tache.description,
                          "annexe": ctx.annexe.description if ctx.annexe else None},
                "fichier": {"lignes": len(ctx.base), "lignes_source": ctx.lignes_source,
                            "colonnes": len(ctx.base.columns), "format": vars(ctx.fmt),
                            "pieges": ctx.pieges}}

    def calculer_jouables(self) -> int:
        """Nombre de missions jouables sur le fichier de la partie (`disponible(ctx)` est `None`), mémorisé.

        Le calcul parcourt toutes les missions sur le contexte : il prend plusieurs secondes sur une partie neuve.
        Il se fait donc une fois par ouverture (verrou) : en arrière-plan, lancé par `resume` pour l'accueil et la
        carte, ou sur place à la création de la partie (serveur), pendant « Préparation du dossier… ».
        """
        with self._verrou_jouables:
            if self._jouables is None:
                ctx = self.ctx
                self._jouables = sum(1 for m in TOUTES if m.disponible(ctx) is None)
                # L'état s'écrit sous le verrou de sauvegarde : `sauver` sérialise `etat` sous ce verrou, et ajouter
                # la clé pendant `json.dumps` ferait échouer la sauvegarde (dictionnaire modifié pendant le parcours).
                with self._verrou_fichier:
                    if self.etat.get("_jouables") != self._jouables:
                        self.etat["_jouables"] = self._jouables
            return self._jouables

    def resume(self) -> dict:
        """Résumé de la partie pour l'accueil et la barre : avancement, XP, client, question, semaine.

        `jouables` : valeur déjà calculée si elle existe. Sinon `resume`, appelée à chaque affichage de l'accueil et de
        la carte, ne bloque jamais : elle lance le calcul en arrière-plan et rend la dernière valeur sauvegardée, ou
        `None` (l'accueil affiche alors « n missions » sans total) ; la valeur est juste dès l'appel suivant.
        """
        jouables = self.etat.get("_jouables")
        faites = sum(1 for s in self.etat["missions"].values() if s.get("statut") in ("reussie", "vue"))
        reussies = sum(1 for s in self.etat["missions"].values() if s.get("statut") == "reussie")
        if self._jouables is not None:
            jouables = self._jouables
        elif self._ctx is not None and not self._calcul_lance:
            # `_calcul_lance` est lu puis posé hors verrou : deux appels simultanés peuvent lancer deux fils, sans
            # effet faux (le second attend `_verrou_jouables` puis rend la valeur mémorisée).
            self._calcul_lance = True
            threading.Thread(target=self.calculer_jouables, daemon=True).start()
        return {"id": self.id, "nom": self.etat["nom"], "fichier": self.etat["fichier"], "cible": self.etat["cible"],
                "cree": self.etat["cree"], "modifie": self.etat["modifie"], "xp": self.xp(),
                "faites": faites, "reussies": reussies, "jouables": jouables,
                "derniere_mission": self.etat.get("derniere_mission"), **resume_recit(self.etat)}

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


SOUTENANCE_DU_CHAPITRE = {m.chapitre: m.id for m in TOUTES if m.demandeur == "jury"}
"""Mission de soutenance de chaque chapitre qui en a une (semaines 1 à 3, production)."""


def dossier_de(etat: dict) -> dict:
    """Dossier résolu d'après `partie.json`, sans charger la partie (accueil) ; formules neutres sans `dossier`."""
    d = etat.get("dossier") or {}
    return R.resoudre(d.get("exemple"), d.get("fiche"), etat.get("cible"))


def resume_recit(etat: dict) -> dict:
    """Ce que l'accueil montre du récit d'une partie (R-SC-06) : son client, sa question, la semaine en cours."""
    d = dossier_de(etat)
    return {"client": d["organisation"], "question": d["question"], "semaine": R.semaine(etat.get("missions") or {})}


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
        # Parties en cours de suppression : plus rouvertes depuis leur dossier, encore présent tant que `fermer`
        # attend la fin d'un démarrage de leur noyau. Gardées si l'effacement n'a pas tout retiré.
        self._en_suppression: set[str] = set()
        self._prechauffee: Partie | None = None  # dernière partie préchauffée (`prechauffer`)

    def obtenir(self, pid: str) -> Partie:
        """Partie `pid`, ouverte depuis son dossier si besoin ; `KeyError` si elle n'existe pas ou se supprime."""
        with self._verrou:
            return self._obtenir(pid)

    def _obtenir(self, pid: str) -> Partie:
        """Corps d'`obtenir` (appelant : sous `_verrou`)."""
        if pid not in self._parties:
            dossier = SAUVEGARDES / pid
            if (pid in self._en_suppression or not (dossier / "partie.json").exists()
                    or "/" in pid or "\\" in pid or ".." in pid):
                raise KeyError(pid)
            self._parties[pid] = Partie(dossier)
        return self._parties[pid]

    def ajouter(self, p: Partie) -> None:
        with self._verrou:
            self._parties[p.id] = p

    def prechauffer(self, p: Partie) -> None:
        """Préchauffe le noyau de `p` (`Partie.prechauffer_noyau`), la partie dont le joueur lit la carte, et libère
        celui de la partie préchauffée avant elle s'il n'a pas servi : parcourir les écrans de plusieurs parties
        ne laisse en vie qu'un noyau préchauffé (M-18, revue de Securo et de Testo, T23)."""
        with self._verrou:
            precedente, self._prechauffee = self._prechauffee, p
        p.prechauffer_noyau(liberer=precedente if precedente is not p else None, derniere=lambda: self._prechauffee)

    def lister(self) -> list[dict]:
        """Toutes les parties sauvegardées, la plus récente d'abord, sans charger celles qui ne sont pas ouvertes."""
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
                        "jouables": etat.get("_jouables"), "derniere_mission": etat.get("derniere_mission"),
                        **resume_recit(etat)})
        return sorted(res, key=lambda r: r.get("modifie") or r["cree"], reverse=True)

    def supprimer(self, pid: str) -> None:
        """Supprime la partie `pid` : retirée du registre et marquée en suppression d'un seul tenant (une carte lue
        pendant la suppression répond 404 au lieu de la rouvrir), puis fermée et effacée (`Partie.supprimer`)."""
        with self._verrou:
            p = self._obtenir(pid)
            self._en_suppression.add(pid)
            self._parties.pop(pid, None)
            if self._prechauffee is p:
                self._prechauffee = None
        try:
            p.supprimer()
        finally:
            if not p.dossier.exists():
                with self._verrou:
                    self._en_suppression.discard(pid)

    def fermer_tout(self) -> None:
        """Ferme toutes les parties ouvertes (arrêt du serveur)."""
        with self._verrou:
            parties = list(self._parties.values())
        for p in parties:
            p.fermer()
