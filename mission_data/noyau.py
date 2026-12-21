"""Gestion du processus Python qui exécute le code du joueur.

Un `Noyau` garde ses variables d'une cellule à l'autre, comme un notebook.
Si une cellule dépasse le délai, le processus est arrêté puis relancé : les
variables sont perdues, et le préambule (imports, chemins) est rejoué.

Le noyau exécute du code quelconque : ce qu'il renvoie est traité comme une donnée non fiable (R-SEC-12, 22, 23).
- Chaque ligne du protocole est lue avec un plafond (`TAILLE_MAX_LIGNE`), puis comptée (conteneurs, séparateurs)
  avant décodage, et décodée sans convertir d'entier géant ; une ligne refusée, du JSON invalide, un manque de
  mémoire ou une réponse d'un type inattendu font arrêter puis redémarrer le noyau, avec le message M-NO-08.
- Les valeurs relues (`obtenir`, `evaluer`) passent par le format d'échange sans pickle (`echange.decoder`) ; un objet
  hors de la liste fermée reste dans le noyau et lève `ObjetNonTransmis` (M-NO-06).
- Les sorties d'une cellule sont reprises par le serveur : sorties et erreur reconstruites selon un schéma fermé
  (`rendu.reprendre_sorties`, `rendu.reprendre_erreur`), HTML des tableaux construit ici (`rendu.completer`), tout
  HTML venu du noyau retiré, chaque figure vérifiée (`echange.figure_png`) et bornée en nombre et en poids (M-NO-09,
  M-NO-18).

Dans l'autre sens (valeurs placées dans le noyau par le jeu : `injecter`, injections d'`evaluer`), pickle reste
employé : ces valeurs viennent du serveur (jeux de données, pipelines de référence entraînés), et c'est le noyau,
qui exécute déjà le code du joueur, qui les relit.
"""
from __future__ import annotations

import ast
import base64
import json
import math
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

CHIFFRES_MAX_ENTIER = 4300
"""Chiffres d'un entier au-delà desquels une ligne du protocole est refusée sans le convertir (R-NO-12). Python 3.10.5
convertit un texte de chiffres en entier en temps quadratique, en tenant le GIL : un seul nombre de quelques millions
de chiffres figerait tout le serveur. 4 300 est la limite que Python s'impose lui-même à partir de 3.10.7. Lue à
chaque ligne."""

CONTENEURS_MAX_LIGNE = 1_000_000
SEPARATEURS_MAX_LIGNE = 10_000_000
"""Conteneurs (`[`, `{`) et séparateurs (`,`) au-delà desquels une ligne est refusée avant décodage (R-NO-12,
R-NO-18). Le plafond de la ligne borne les octets lus, pas la mémoire que `json.loads` alloue : jusqu'à 25 octets
par octet reçu pour `[],` répété, 9 pour `1e1,`. Avec ces plafonds, le pire cas reste sous 1 Go. Les caractères
comptés dans les textes surestiment la ligne, jamais l'inverse. Mesure (T11) : titanic relu entier par le format
d'échange tient en 38 conteneurs et 11 631 séparateurs, soit 860 fois moins que le plafond. Copiés dans
`Noyau.conteneurs_max_ligne` et `Noyau.separateurs_max_ligne`, lus à chaque démarrage du noyau."""

NOMBRE_MAX_FIGURES = 50
TAILLE_MAX_FIGURES = 50 * 1024 * 1024
"""Figures affichées par cellule au plus, et octets PNG décodés au plus pour l'ensemble (R-NO-18). Au-delà, les
figures sont écartées avec M-NO-18. Lues à chaque cellule."""

M_NO_06 = ("« {nom} » est un objet {type} que le jeu ne relit pas. Rangez-y un nombre, un texte, une liste, un "
           "tableau NumPy, une Series ou un DataFrame. Cet essai n'est pas compté.")
M_NO_06_TABLEAU_OBJET = ("« {nom} » est un tableau NumPy de textes ou d'objets ({type}) que le jeu ne relit pas : "
                         "convertissez-le en liste (`.tolist()`), par exemple "
                         "`reponse = df[\"ville\"].unique().tolist()`. Cet essai n'est pas compté.")
M_NO_06_CLE = ("Le dictionnaire « {nom} » a une clé que le jeu ne relit pas ({cle}). Utilisez des clés nombres ou "
               "textes, toutes distinctes (1, 1.0 et True comptent pour la même clé). Cet essai n'est pas compté.")
"""Variantes de M-NO-06 (docs/specs/noyau.md) : le cas général ne dit pas quoi faire d'un `.unique()` ni d'une clé
de dictionnaire refusée, les deux erreurs les plus probables chez un joueur qui débute."""
M_NO_06_FONCTION = ("Votre fonction « {fonction} » a rendu un résultat que le jeu ne relit pas. Faites-lui rendre un "
                    "nombre, un texte, une liste, un tableau NumPy, une Series ou un DataFrame. Cet essai n'est pas "
                    "compté.")
M_NO_06_MODELE = ("La mission n'a pas pu utiliser le modèle que vous avez préparé : ses prédictions ne sont pas des "
                  "valeurs que le jeu sait relire. Vérifiez que le modèle est bien entraîné (`.fit(...)`) et "
                  "enregistré comme le demande l'énoncé ; un modèle scikit-learn ordinaire convient. "
                  "Cet essai n'est pas compté.")
"""Variante « expression de la mission » de M-NO-06 (R-NO-11, D-43) : la valeur refusée vient d'une expression
écrite par la mission (`Noyau.evaluer`). Ni l'expression, ni ses noms internes (`_chemin`, `_X`…), ni le type ne
paraissent : ils ne disent rien au joueur, qui n'a écrit que sa fonction ou son modèle."""
M_NO_08 = ("Le noyau a renvoyé une réponse trop volumineuse ou invalide : il a été redémarré. Vos cellules sont "
           "conservées. Si la cellule affichait un gros objet, affichez-en un extrait (`df.head()`).")
M_NO_09 = "Figure illisible : elle n'a pas été affichée."


def m_no_18_trop(n: int) -> str:
    """M-NO-18 « trop de figures » pour `n` figures écartées ; plafonds tirés des constantes en service."""
    mo = f"{TAILLE_MAX_FIGURES / 2 ** 20:g}".replace(".", ",")
    debut = "1 figure n'a pas été affichée" if n == 1 else f"{n} figures n'ont pas été affichées"
    return (f"{debut} : une cellule en affiche {NOMBRE_MAX_FIGURES} au plus, et {mo} Mo en tout. Tracez moins de "
            "figures par cellule, par exemple en répartissant votre boucle sur plusieurs cellules.")


def m_no_18_grande(n: int) -> str:
    """M-NO-18 « figure trop grande » pour `n` figures écartées."""
    exemple = "par exemple `plt.figure(figsize=(10, 6), dpi=100)`."
    if n == 1:
        return f"1 figure trop grande n'a pas été affichée. Réduisez sa taille ou sa résolution, {exemple}"
    return f"{n} figures trop grandes n'ont pas été affichées. Réduisez leur taille ou leur résolution, {exemple}"


LONGUEUR_MAX_TYPE = 200
"""Longueur maximale du nom de classe annoncé par le noyau pour un objet refusé (il entre dans M-NO-06)."""


class ErreurNoyau(RuntimeError):
    """Le noyau n'a pas pu répondre (arrêt brutal, délai dépassé, transmission impossible)."""


class ObjetNonTransmis(ErreurNoyau):
    """Valeur hors de la liste d'échange (R-NO-10) : elle reste dans le noyau. Le texte est M-NO-06.

    `nom` : la variable lue, ou l'expression évaluée (gardée pour le journal du serveur) ; `type_objet` : le nom de
    sa classe ; `variante` et `cle` choisissent le texte (voir `echange.RefusEchange`). `expression` : la valeur vient
    d'une expression de la mission (`Noyau.evaluer`) ; le texte est alors la variante « expression de la mission »,
    quelle que soit la raison du refus : les autres variantes citent `nom`, qui ferait paraître l'expression
    (R-NO-11, D-43). Une vérification qui le reçoit s'arrête sans compter l'essai (`partie.Partie.soumettre`).
    """

    def __init__(self, nom: str, type_objet: str, variante: str | None = None, cle: str | None = None, *,
                 expression: bool = False):
        if expression:
            fonction = _fonction_du_joueur(nom)
            texte = M_NO_06_FONCTION.format(fonction=fonction) if fonction else M_NO_06_MODELE
        elif variante == echange.VARIANTE_TABLEAU_OBJET:
            texte = M_NO_06_TABLEAU_OBJET.format(nom=nom, type=type_objet)
        elif variante == echange.VARIANTE_CLE and cle is not None:
            texte = M_NO_06_CLE.format(nom=nom, cle=cle)
        else:
            texte = M_NO_06.format(nom=nom, type=type_objet)
        super().__init__(texte)
        self.nom = nom
        self.type_objet = type_objet


def _fonction_du_joueur(expr: str) -> str | None:
    """Nom de la fonction du joueur qu'appelle `expr` à sa racine (`psi(_r, _c)` → `psi`), sinon `None`.

    Seul l'appel d'un nom simple compte ; un nom en `_` est un nom injecté par la mission, pas une fonction du
    joueur. Tout le reste (méthode d'un modèle, `__import__(...)`) relève de la sous-variante « modèle »."""
    try:
        racine = ast.parse(expr, mode="eval").body
    except SyntaxError:
        return None
    if isinstance(racine, ast.Call) and isinstance(racine.func, ast.Name) and not racine.func.id.startswith("_"):
        return racine.func.id
    return None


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


class _EntierTropLong(ValueError):
    """Entier de plus de `CHIFFRES_MAX_ENTIER` chiffres dans une ligne du protocole."""


def _entier_borne(texte: str) -> int:
    """`parse_int` de `json.loads` : refuse un entier trop long avant de le convertir (voir `CHIFFRES_MAX_ENTIER`)."""
    if len(texte) - texte.startswith("-") > CHIFFRES_MAX_ENTIER:
        raise _EntierTropLong
    return int(texte)


# Champs d'une réponse à `exec`, avec leurs types : tout autre champ est ignoré, un type faux rompt le protocole.
# `sorties` et `erreur` sont ensuite reconstruits champ par champ (`rendu.reprendre_sorties`, `rendu.reprendre_erreur`).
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


def _figures_verifiees(figures: list) -> list:
    """Figures d'une cellule prêtes pour la page, dans l'ordre de la cellule (R-NO-12, R-NO-18, R-SEC-22).

    Pour chaque figure : invalide → marque M-NO-09 à sa place ; valide mais hors plafond par figure → retirée
    (« trop grande »). Une figure gardée et une marque M-NO-09 occupent chacune une des `NOMBRE_MAX_FIGURES` places :
    une fois les places prises, ou dès qu'une figure porterait le total des figures gardées au-delà de
    `TAILLE_MAX_FIGURES`, elle et toutes les suivantes sont retirées sans être examinées (« trop de figures »). Les
    figures retirées n'occupent pas de place et ne comptent pas dans le total. Une mention M-NO-18 par variante, avec
    son nombre, clôt la liste : `NOMBRE_MAX_FIGURES` + 2 entrées au plus.

    Compter les marques M-NO-09 parmi les places borne la réponse et le travail du serveur : sans cela, un noyau
    altéré qui envoie des centaines de milliers de figures invalides (deux octets chacune sur la ligne) ferait
    examiner chacune et renverrait autant de marques à la page (contre-vérification Securo de T11, point 7).
    """
    nombre_max, total_max = NOMBRE_MAX_FIGURES, TAILLE_MAX_FIGURES
    rendues, places, total, trop_grandes, en_trop = [], 0, 0, 0, 0
    for rang, figure in enumerate(figures):
        if places >= nombre_max:
            en_trop = len(figures) - rang
            break
        try:
            octets = echange.figure_png(figure)
        except echange.FigureTropGrande:
            trop_grandes += 1
            continue
        except echange.RefusEchange:
            rendues.append({"ecartee": True, "message": M_NO_09})
            places += 1
            continue
        if total + len(octets) > total_max:
            en_trop = len(figures) - rang
            break
        places += 1
        total += len(octets)
        rendues.append(figure)
    if trop_grandes:
        rendues.append({"ecartee": True, "message": m_no_18_grande(trop_grandes)})
    if en_trop:
        rendues.append({"ecartee": True, "message": m_no_18_trop(en_trop)})
    return rendues


class Noyau:
    """Processus Python d'une partie : exécute les cellules, garde les variables, répond aux vérifications."""

    def __init__(self, preambule: str = "", dossier_travail: Path | None = None):
        self.preambule = preambule
        self.dossier_travail = Path(dossier_travail) if dossier_travail else RACINE
        self.taille_max_ligne = TAILLE_MAX_LIGNE
        self.conteneurs_max_ligne = CONTENEURS_MAX_LIGNE
        self.separateurs_max_ligne = SEPARATEURS_MAX_LIGNE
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
            plafonds = (self.taille_max_ligne, self.conteneurs_max_ligne, self.separateurs_max_ligne)
            threading.Thread(target=self._lire, args=(proc, self._reponses, *plafonds), daemon=True).start()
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
    def _lire(proc: subprocess.Popen, file: queue.Queue, plafond: int, conteneurs_max: int,
              separateurs_max: int) -> None:
        """Lit les réponses du noyau, une ligne JSON chacune, sans jamais lire plus de `plafond` octets par ligne.

        Avant de décoder une ligne, compte ses conteneurs et ses séparateurs (mémoire que `json.loads` allouerait) ;
        pendant le décodage, refuse tout entier trop long (temps de conversion). Un manque de mémoire au décodage est
        une ligne refusée : le fil ne meurt jamais sans rien déposer. À la première ligne hors protocole, dépose
        `_LigneRefusee` et cesse de lire : le noyau sera redémarré par celui qui attend la réponse (M-NO-08).
        """
        while True:
            brut = proc.stdout.readline(plafond + 1)
            if not brut:
                break
            if len(brut) > plafond and not brut.endswith(b"\n"):  # plafond + 1 octets sans fin de ligne
                file.put(_LigneRefusee("ligne trop longue"))
                return
            if (brut.count(b"[") + brut.count(b"{") > conteneurs_max
                    or brut.count(b",") > separateurs_max):
                file.put(_LigneRefusee("ligne trop riche en conteneurs ou en séparateurs"))
                return
            try:
                reponse = json.loads(brut, parse_int=_entier_borne)
            except _EntierTropLong:
                file.put(_LigneRefusee("entier trop long"))
                return
            except MemoryError:
                file.put(_LigneRefusee("mémoire insuffisante au décodage"))
                return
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

    def _valeur(self, rep: dict, nom: str, expression: bool = False):
        """Valeur transmise par une réponse à `get` ou `eval`, décodée sans pickle.

        Refus du noyau (objet hors liste) : `ObjetNonTransmis` (`expression` : `nom` est une expression de la
        mission, voir sa docstring). Erreur du noyau (expression qui lève) : `ErreurNoyau` avec son texte. Réponse
        malformée ou valeur indécodable : protocole rompu (M-NO-08).
        """
        refus = rep.get("refus")
        if refus is not None:
            variante, cle = rep.get("variante"), rep.get("cle")
            # Le nom de classe entre dans M-NO-06, rendu en Markdown : contrôlé comme la clé (un saut de ligne y
            # glisserait un faux texte du jeu).
            if (type(refus) is not str or not 0 < len(refus) <= LONGUEUR_MAX_TYPE or not refus.isprintable()
                    or variante not in (None, *echange.VARIANTES)
                    or not (cle is None or (type(cle) is str and len(cle) <= echange.LONGUEUR_MAX_CLE
                                            and cle.isprintable()))):
                self._rompre()
            raise ObjetNonTransmis(nom, refus, variante, cle, expression=expression)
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
            if not math.isfinite(rep["duree"]):
                # `json.loads` accepte NaN et Infinity, que la réponse JSON de l'API refuse (R-SEC-23) : une durée
                # non finie ne vient que d'un noyau altéré, elle rompt le protocole comme un type faux.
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

        Tout HTML venu du noyau est retiré, celui des tableaux est construit ici ; `sorties` et `erreur` sont
        reconstruites selon un schéma fermé (R-SEC-23) ; les figures sont vérifiées et bornées (`_figures_verifiees`,
        R-SEC-22, R-NO-18), sans bloquer la cellule.
        """
        _retirer_html(res)
        res["resultat"] = rendu.completer(res["resultat"])
        res["sorties"] = rendu.reprendre_sorties(res["sorties"])
        res["erreur"] = rendu.reprendre_erreur(res["erreur"])
        res["figures"] = _figures_verifiees(res["figures"])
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

        Lève `ErreurNoyau` si l'expression échoue, `ObjetNonTransmis` si son résultat sort de la liste d'échange
        (variante « expression de la mission ») : pour un estimateur, on évalue ce qu'on veut en savoir
        (`modele.predict(X).tolist()`, `type(m).__name__`). Pour qu'un refus cite la fonction du joueur, une
        expression qui l'interroge doit être l'appel de cette fonction (`predire(dict(_profil))`, R-NO-11).
        """
        rep = self._requete({"op": "eval", "expr": expr, "injecter": {k: _emballer(v) for k, v in injections.items()}},
                            delai)
        return self._valeur(rep, expr, expression=True)

    def variables(self) -> list[dict]:
        """Résumé des variables du joueur (panneau Variables), calculé dans le noyau, reconstruit par le serveur
        selon un schéma fermé (`rendu.reprendre_variables`, R-SEC-23) avant d'aller à la page."""
        variables = self._requete({"op": "vars"}, 30).get("variables")
        if type(variables) is not list:
            self._rompre()
        return rendu.reprendre_variables(variables)

    def figures(self) -> list[dict]:
        """Description des figures de la dernière cellule, pour vérifier un graphique demandé."""
        figures = self._requete({"op": "figures"}, 30).get("figures")
        if type(figures) is not list:
            self._rompre()
        return figures
