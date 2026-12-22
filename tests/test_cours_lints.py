"""Contrôles automatiques du fond des cours (A-CO-06 : exactitude ; R-CO-05, R-CO-11) : les défauts relevés par
Concepto à la relecture de T09 (majeurs M1 à M4, `coordination/piloto.md`, 2026-12-22 23:33) qu'un script peut
reconnaître, pour qu'ils soient vus avant la relecture et non après.

| Contrôle | Défaut de la relecture |
|---|---|
| outil de préparation appris hors de l'entraînement | M1 (`preparer`) |
| remplissage par une statistique hors de l'entraînement | M1 (`categorie`, `ensembles`) |
| modèle pénalisé sans mise à l'échelle dans sa chaîne | M1 (`nombre`, Ridge) |
| réglage ou arrêt décidé « sur le test » dans le texte | M2 (`nombre`, `ensembles`) |
| milliers séparés par une virgule (code et sorties) | M3 (`raconter`, `conclure`) |
| carte colorée par une colonne qu'elle a reçue | M4 (`simplifier`, t-SNE) |

Déjà contrôlés par `test_cours_contenu.py`, non répétés ici : cellule de plus de 12 lignes
(`test_rco06_cellules_courtes_et_commentees`), terme `[[…]]` absent du lexique
(`test_aco02_chaque_terme_marque_existe_dans_le_lexique`), adresse mémoire d'objet dans une sortie
(`test_rco05_aucune_adresse_memoire_d_objet_dans_les_sorties`).

Dossier contrôlé : `mission_data/cours/`, ou celui que désigne la variable `COURS_LINT_DOSSIER` (pour éprouver les
contrôles sur une autre version des cours).

Limites (le code est lu par `ast`, jamais exécuté) :
- un découpage n'est reconnu que par `train_test_split` (positions paires : entraînement ; impaires : test) ; une
  variable reste « d'entraînement » si elle en est tirée (`X_app.fillna(…)`, `app[["Age"]]`, `outil.transform(app)`) ;
- `groupes` et `simplifier` n'ont pas de jeu de test (méthodes sans cible) : la préparation y apprend sur tout le
  fichier, le premier contrôle ne s'y applique pas ;
- un modèle complet (chaîne qui finit par un modèle) appris sur tout le fichier n'est pas relevé : c'est le modèle
  final que l'on sauvegarde (`service`) ; seule l'évaluation honnête relève de `evaluer` ;
- le contrôle du texte cherche des tournures (« se choisit sur le test », « le test tranche », « … test … : on
  s'arrête », « dépasse le score d'entraînement : le gain est réel ») ; une phrase négative et la première phrase de
  « Le piège » (qui énonce l'erreur, R-CO-05) sont écartées ;
- non détectable par script, laissés à la relecture : un chiffre faux, un raisonnement faux exprimé autrement.
"""
from __future__ import annotations

import ast
import json
import os
import re
from functools import lru_cache
from pathlib import Path

import pytest

from .outils_cours import IDS, Cours, analyser, normaliser, texte_lisible

RACINE = Path(__file__).resolve().parents[1]
DOSSIER = Path(os.environ.get("COURS_LINT_DOSSIER") or RACINE / "mission_data" / "cours")

PREPARATIONS = {"SimpleImputer", "KNNImputer", "IterativeImputer", "StandardScaler", "MinMaxScaler", "RobustScaler",
                "MaxAbsScaler", "Normalizer", "OneHotEncoder", "OrdinalEncoder", "TargetEncoder", "KBinsDiscretizer",
                "PolynomialFeatures", "SelectKBest", "VarianceThreshold", "PCA"}
"""Outils qui apprennent une valeur sur les données (médiane, moyenne, modalités, axes…)."""
ECHELLES = {"StandardScaler", "MinMaxScaler", "RobustScaler", "MaxAbsScaler"}
COMPOSES = {"make_pipeline", "Pipeline", "ColumnTransformer", "make_column_transformer", "FeatureUnion", "make_union"}
MODELE = re.compile(r"Regression|Regressor|Classifier|Ridge|Lasso|ElasticNet|SVC|SVR|KMeans|DBSCAN|Clustering|"
                    r"NearestNeighbors|Forest|Boosting|GaussianNB|MultinomialNB|ARIMA|SARIMAX|LocalOutlierFactor")
PENALISES = {"Ridge", "Lasso", "ElasticNet", "RidgeCV", "LassoCV", "ElasticNetCV"}
PROJECTIONS = {"TSNE", "PCA", "MDS", "Isomap", "UMAP", "TruncatedSVD", "LocallyLinearEmbedding"}
STATISTIQUES = {"median", "mean", "mode", "quantile"}
COURS_SANS_TEST = {"groupes", "simplifier"}
REGLES = ("preparation", "remplissage", "penalite", "carte", "milliers", "illisible")


def nom_appel(n: ast.AST) -> str | None:
    """Nom de la fonction ou de la classe appelée (`StandardScaler` pour `StandardScaler()` comme pour
    `preprocessing.StandardScaler()`), None si `n` n'est pas un appel nommé."""
    if isinstance(n, ast.Call):
        if isinstance(n.func, ast.Name):
            return n.func.id
        if isinstance(n.func, ast.Attribute):
            return n.func.attr
    return None


def racine(n: ast.AST) -> str | None:
    """Variable d'où viennent les données d'une expression : `app` pour `app[["Age"]]`, `X_app.fillna(…)`,
    `outil.fit_transform(app)` ; None pour une construction (`pd.DataFrame(…)` rend `pd`, qui n'est pas une
    partie d'un découpage)."""
    while True:
        if isinstance(n, ast.Name):
            return n.id
        if isinstance(n, (ast.Subscript, ast.Attribute)):
            n = n.value
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
            n = n.args[0] if n.func.attr in ("fit_transform", "transform") and n.args else n.func.value
        else:
            return None


def chaines(n: ast.AST) -> set[str] | None:
    """Colonnes nommées par un indice (`"age"` ou `["age", "bmi"]`), None si l'indice n'est pas fait de textes."""
    elts = n.elts if isinstance(n, (ast.List, ast.Tuple)) else [n]
    if elts and all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in elts):
        return {e.value for e in elts}
    return None


class Lecteur:
    """Lit les cellules exécutables d'un cours dans l'ordre (R-CO-11 : elles s'enchaînent comme dans un carnet) et
    relève, par règle de `REGLES`, les défauts du code (M1, M3, M4)."""

    def __init__(self, cid: str, decoupage: bool):
        self.cid = cid
        self.avec_test = cid not in COURS_SANS_TEST
        self.decoupage = decoupage
        """Le cours découpe ses données : un remplissage doit alors venir de l'entraînement."""
        self.valeurs: dict[str, ast.expr] = {}
        self.entrainement: set[str] = set()
        self.test: set[str] = set()
        self.outils: set[str] = set()
        self.echelles: set[str] = set()
        self.projections: dict[str, tuple[set[str], set[str], set[str] | None]] = {}
        self.defauts: dict[str, list[str]] = {r: [] for r in REGLES}
        self.code, self.ligne, self.parents = "", 0, {}

    # -- parcours ---------------------------------------------------------------------------------------------

    def lire(self, code: str, ligne: int) -> None:
        """Une cellule ; `ligne` = ligne de l'ouverture du bloc dans le fichier."""
        try:
            arbre = ast.parse(code)
        except SyntaxError as exc:
            self.defauts["illisible"].append(f"{self.cid}.md:{ligne + (exc.lineno or 0)} : cellule illisible ({exc.msg})")
            return
        self.code, self.ligne = code, ligne
        self.parents = {e: p for p in ast.walk(arbre) for e in ast.iter_child_nodes(p)}
        for s in arbre.body:
            self.instruction(s)

    def instruction(self, s: ast.stmt) -> None:
        if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return  # paramètres inconnus : le corps d'une fonction n'est pas lu
        if isinstance(s, (ast.For, ast.AsyncFor)):
            self.examiner(s.iter)
            corps = s.body + s.orelse
        elif isinstance(s, (ast.While, ast.If)):
            self.examiner(s.test)
            corps = s.body + s.orelse
        elif isinstance(s, (ast.With, ast.AsyncWith)):
            for it in s.items:
                self.examiner(it.context_expr)
            corps = s.body
        elif isinstance(s, ast.Try):
            corps = s.body + [x for h in s.handlers for x in h.body] + s.orelse + s.finalbody
        else:
            self.examiner(s)
            if isinstance(s, ast.Assign):
                for cible in s.targets:
                    self.lier(cible, s.value)
            elif isinstance(s, ast.AnnAssign) and s.value is not None:
                self.lier(s.target, s.value)
            return
        for x in corps:
            self.instruction(x)

    def examiner(self, n: ast.AST) -> None:
        for e in ast.walk(n):
            if isinstance(e, ast.Call):
                self.appel(e)
            elif isinstance(e, ast.JoinedStr):
                self.format_fstring(e)

    def ou(self, n: ast.AST) -> str:
        segment = (ast.get_source_segment(self.code, n) or "").replace("\n", " ")
        return f"{self.cid}.md:{self.ligne + getattr(n, 'lineno', 0)} « {segment[:90]} »"

    # -- état des variables -----------------------------------------------------------------------------------

    def lier(self, cible: ast.AST, v: ast.expr) -> None:
        if isinstance(cible, (ast.Tuple, ast.List)):
            if nom_appel(v) == "train_test_split":
                for i, e in enumerate(cible.elts):
                    if isinstance(e, ast.Name):
                        self.oublier(e.id)
                        self.valeurs[e.id] = v
                        (self.entrainement if i % 2 == 0 else self.test).add(e.id)
            elif isinstance(v, (ast.Tuple, ast.List)) and len(v.elts) == len(cible.elts):
                for c, w in zip(cible.elts, v.elts):
                    self.lier(c, w)
            else:
                for e in cible.elts:
                    if isinstance(e, ast.Name):
                        self.oublier(e.id)
            return
        if not isinstance(cible, ast.Name):
            return  # `df["a"] = …` : la variable garde son état
        nom = cible.id
        r = racine(v)
        noms = {x.id for x in ast.walk(v) if isinstance(x, ast.Name)}
        app = r in self.entrainement and not noms & self.test
        test = r in self.test
        outil = self.est_outil(v)
        echelle = outil and (any(nom_appel(x) in ECHELLES for x in ast.walk(v)) or bool(noms & self.echelles))
        projection = None
        if (isinstance(v, ast.Call) and isinstance(v.func, ast.Attribute) and v.func.attr == "fit_transform"
                and nom_appel(v.func.value) in PROJECTIONS and v.args):
            projection = self.entrees(v.args[0])
        self.oublier(nom)
        self.valeurs[nom] = v
        for ensemble, oui in ((self.entrainement, app), (self.test, test), (self.outils, outil),
                              (self.echelles, echelle)):
            if oui:
                ensemble.add(nom)
        if projection is not None:
            self.projections[nom] = projection

    def oublier(self, nom: str) -> None:
        for ensemble in (self.entrainement, self.test, self.outils, self.echelles):
            ensemble.discard(nom)
        self.projections.pop(nom, None)

    def est_outil(self, v: ast.AST) -> bool:
        """`v` désigne un outil de préparation seul (ou une chaîne d'outils de préparation, sans modèle)."""
        if isinstance(v, ast.Name):
            return v.id in self.outils
        nom = nom_appel(v)
        if nom in PREPARATIONS:
            return True
        if nom in COMPOSES:
            appels = [nom_appel(x) for x in ast.walk(v) if isinstance(x, ast.Call)]
            prep = any(a in PREPARATIONS for a in appels) or any(
                isinstance(x, ast.Name) and x.id in self.outils for x in ast.walk(v))
            return prep and not any(a and MODELE.search(a) for a in appels)
        return False

    def entrees(self, n: ast.AST) -> tuple[set[str], set[str], set[str] | None]:
        """Ce qu'une expression de données a reçu : variables traversées, colonnes retirées (`drop`), colonnes
        sélectionnées par la sélection la plus proche (None : toutes)."""
        noms: set[str] = set()
        retirees: set[str] = set()
        selection: set[str] | None = None
        pile, vus = [n], set()
        while pile:
            e = pile.pop()
            if isinstance(e, ast.Name):
                noms.add(e.id)
                if e.id in self.valeurs and e.id not in vus:
                    vus.add(e.id)
                    pile.append(self.valeurs[e.id])
            elif isinstance(e, ast.Subscript):
                cols = chaines(e.slice)
                if cols is not None and selection is None:
                    selection = cols
                pile.append(e.value)
            elif isinstance(e, ast.Attribute):
                pile.append(e.value)
            elif isinstance(e, ast.Call):
                if isinstance(e.func, ast.Attribute):
                    if e.func.attr == "drop":
                        for a in [*e.args, *(k.value for k in e.keywords)]:
                            retirees |= chaines(a) or set()
                    if e.func.attr in ("fit_transform", "transform") and e.args:
                        pile.append(e.args[0])
                    pile.append(e.func.value)
                elif nom_appel(e) in ("get_dummies", "DataFrame") and e.args:
                    pile.append(e.args[0])
        return noms, retirees, selection

    # -- règles -----------------------------------------------------------------------------------------------

    def appel(self, n: ast.Call) -> None:
        f = n.func
        if isinstance(f, ast.Attribute) and f.attr in ("fit", "fit_transform") and n.args and self.avec_test:
            if self.est_outil(f.value):
                r = racine(n.args[0])
                if r not in self.entrainement:
                    self.defauts["preparation"].append(
                        f"{self.ou(n)} : l'outil de préparation apprend sur « {r} », qui n'est pas la partie "
                        f"d'entraînement d'un `train_test_split` (M1)")
        if isinstance(f, ast.Attribute) and f.attr == "fillna" and self.decoupage:
            for stat in self.statistiques([*n.args, *(k.value for k in n.keywords)]):
                r = racine(stat.func.value)
                if r not in self.entrainement:
                    self.defauts["remplissage"].append(
                        f"{self.ou(n)} : la valeur de remplissage est calculée sur « {r} », pas sur "
                        f"l'entraînement seul (M1)")
        if nom_appel(n) in PENALISES and not self.dans_chaine_avec_echelle(n):
            self.defauts["penalite"].append(
                f"{self.ou(n)} : modèle pénalisé sans mise à l'échelle avant lui dans sa chaîne (M1, Le piège de "
                f"`reg.regularisation`)")
        if isinstance(f, ast.Attribute) and f.attr in ("scatter", "scatterplot", "plot"):
            self.carte(n)
        if nom_appel(n) == "format":
            gabarit = n.func.value if isinstance(f, ast.Attribute) else (n.args[1] if len(n.args) > 1 else None)
            if (isinstance(gabarit, ast.Constant) and isinstance(gabarit.value, str)
                    and re.search(r"(?:\{[^}]*:|^)[^}.]*[,_]", gabarit.value) and not self.remplace_virgule(n)):
                self.defauts["milliers"].append(f"{self.ou(n)} : milliers séparés à l'anglaise (M3)")

    def statistiques(self, exprs: list[ast.AST]) -> list[ast.Call]:
        """Appels `.median()`, `.mean()`… dont dépend une valeur, en suivant les variables."""
        trouves, pile, vus = [], list(exprs), set()
        while pile:
            for e in ast.walk(pile.pop()):
                if isinstance(e, ast.Call) and isinstance(e.func, ast.Attribute) and e.func.attr in STATISTIQUES:
                    trouves.append(e)
                elif isinstance(e, ast.Name) and e.id in self.valeurs and e.id not in vus:
                    vus.add(e.id)
                    pile.append(self.valeurs[e.id])
        return trouves

    def dans_chaine_avec_echelle(self, n: ast.AST) -> bool:
        p = self.parents.get(n)
        while p is not None:
            if nom_appel(p) in COMPOSES and (
                    any(nom_appel(x) in ECHELLES for x in ast.walk(p))
                    or any(isinstance(x, ast.Name) and x.id in self.echelles for x in ast.walk(p))):
                return True
            p = self.parents.get(p)
        return False

    def carte(self, n: ast.Call) -> None:
        couleur = next((k.value for k in n.keywords if k.arg in ("c", "hue", "color")), None)
        if couleur is None or not n.args or racine(n.args[0]) not in self.projections:
            return
        noms, retirees, selection = self.projections[racine(n.args[0])]
        pile, vus = [couleur], set()
        while pile:
            e = pile.pop()
            if isinstance(e, ast.Subscript) and (cols := chaines(e.slice)) is not None and len(cols) == 1:
                col = next(iter(cols))
                if (self.entrees(e.value)[0] & noms and col not in retirees
                        and (selection is None or col in selection)):
                    self.defauts["carte"].append(
                        f"{self.ou(n)} : la carte est colorée par « {col} », colonne qu'elle a reçue en entrée : "
                        f"les paquets de cette couleur ne prouvent rien (M4)")
                return
            if isinstance(e, ast.Name) and e.id in self.valeurs and e.id not in vus:
                vus.add(e.id)
                pile.append(self.valeurs[e.id])
            elif isinstance(e, (ast.Attribute, ast.Subscript)):
                pile.append(e.value)
            elif isinstance(e, ast.Call) and isinstance(e.func, ast.Attribute):
                pile.append(e.func.value)

    def format_fstring(self, j: ast.JoinedStr) -> None:
        for v in j.values:
            if isinstance(v, ast.FormattedValue) and v.format_spec is not None:
                spec = "".join(x.value for x in v.format_spec.values if isinstance(x, ast.Constant))
                if re.match(r"^[^.]*[,_]", spec) and not self.remplace_virgule(j):
                    self.defauts["milliers"].append(
                        f"{self.ou(j)} : `:{spec}` sépare les milliers par une virgule (9,382) ; en français, "
                        f"une espace (M3)")

    def remplace_virgule(self, n: ast.AST) -> bool:
        """`n` est suivi de `.replace(",", …)` : le séparateur anglais est remplacé aussitôt."""
        p = self.parents.get(n)
        q = self.parents.get(p) if p is not None else None
        return (isinstance(p, ast.Attribute) and p.attr == "replace" and isinstance(q, ast.Call) and bool(q.args)
                and isinstance(q.args[0], ast.Constant) and q.args[0].value in (",", "_"))


def lire_code(cid: str, cellules: list[tuple[str, int]]) -> dict[str, list[str]]:
    """Défauts du code d'un cours, par règle ; `cellules` = (code, ligne d'ouverture) des cellules exécutables."""
    lecteur = Lecteur(cid, any("train_test_split(" in code for code, _ in cellules))
    for code, ligne in cellules:
        lecteur.lire(code, ligne)
    return lecteur.defauts


MILLIERS_ANGLAIS = re.compile(r"(?<![\d.,])[1-9]\d{0,2}(?:,\d{3})+(?![\d,])(?=\s*(?:€|[^\W\d_]{2,}))")
"""Nombre groupé à l'anglaise suivi d'un mot (« 9,382 euros ») ; « 0,348 » (décimale française) ne commence pas
par un chiffre non nul suivi de trois chiffres groupés et n'est donc pas pris, « 1,234 euros » l'est."""

NEGATION = re.compile(r"\b(?:ne|n['’])\s*\w*(?:\s+\w+){0,3}\s+(?:pas|jamais|plus|qu['’])|\bjamais\b", re.IGNORECASE)
VERBE_CHOIX = (r"\b(?:se\s+)?(?:chois(?:ir|it|issent|issez|is|i)|tranch(?:e|ent|er)|d[ée]cid(?:e|ent|er)"
               r"|s[ée]lectionn(?:e|ent|er)|r[èe]gl(?:e|ent|er))\b")
SUR_LE_TEST = r"(?:sur|selon|d['’]après|en regardant)\s+(?:le|les)\s+(?:scores?\s+)?(?:(?:du|de|sur le)\s+)?(?:jeu de\s+)?test\b"
TOURNURES_TEST = [
    re.compile(VERBE_CHOIX + r"[^.;:]*?" + SUR_LE_TEST, re.IGNORECASE),
    re.compile(r"\btest\b[^.;]*\bqui\s+tranche|\btest\s+tranche", re.IGNORECASE),
    re.compile(r"\btest\b[^.]*?:\s*on\s+(?:s['’])?arr[êe]te", re.IGNORECASE),
    re.compile(r"d[ée]passe\w*[^.]*\bscore d['’]entra[iî]nement\b[^.]*\b(?:gain|progrès)\b[^.]*\br[ée]el",
               re.IGNORECASE),
]
"""M2 : le test choisit un réglage, décide d'un arrêt, ou un score de test au-dessus de l'entraînement est lu comme
un gain réel."""


def phrases_choix_sur_le_test(c: Cours) -> list[str]:
    """Phrases du texte d'un cours où le test sert à décider (M2), hors première phrase de « Le piège »."""
    defauts = []
    for section in c.sections:
        blocs = [("", section.chapeau)] + [(s.titre, [l for l in s.lignes if not l.startswith("\x00")])
                                          for s in section.sous]
        for titre, lignes in blocs:
            texte = texte_lisible(" ".join(lignes))
            morceaux = [p for p in re.split(r"(?<=[.!?…])\s+", texte) if p.strip()]
            if normaliser(titre) == "Le piège":
                morceaux = morceaux[1:]
            for p in morceaux:
                if not NEGATION.search(p) and any(t.search(p) for t in TOURNURES_TEST):
                    defauts.append(f"{c.id}.md, section {section.ancre}, « {titre or 'chapeau'} » : « {p[:160]} » (M2)")
    return defauts


def milliers_dans_les_sorties(cid: str) -> list[str]:
    chemin = DOSSIER / "sorties" / f"{cid}.json"
    if not chemin.is_file():
        return []
    defauts = []
    for i, cel in enumerate(json.loads(chemin.read_text(encoding="utf-8")).get("cellules", []), 1):
        for s in cel.get("sorties") or []:
            if s.get("type") == "texte":
                for m in MILLIERS_ANGLAIS.finditer(s.get("contenu") or ""):
                    defauts.append(f"sorties/{cid}.json, cellule exécutable n° {i} : « {m.group(0)} » (M3)")
    return defauts


@lru_cache(maxsize=1)
def les_cours() -> tuple[Cours, ...]:
    cours = tuple(analyser(cid, (DOSSIER / f"{cid}.md").read_text(encoding="utf-8"))
                  for cid in IDS if (DOSSIER / f"{cid}.md").is_file())
    assert cours, f"aucun cours dans {DOSSIER}"
    return cours


@lru_cache(maxsize=1)
def releve() -> dict[str, list[str]]:
    tout: dict[str, list[str]] = {r: [] for r in REGLES}
    for c in les_cours():
        for regle, defauts in lire_code(c.id, [(x.code, x.ligne) for x in c.cellules if not x.illustratif]).items():
            tout[regle] += defauts
    return tout


def _verdict(defauts: list[str]) -> None:
    assert not defauts, f"{len(defauts)} défaut(s) :\n- " + "\n- ".join(defauts[:80])


# ---------------------------------------------------------------------------
# Les cours
# ---------------------------------------------------------------------------

def test_rco11_cellules_executables_lisibles():
    """R-CO-11 : chaque cellule exécutable est du Python valide (sinon les contrôles suivants ne la voient pas)."""
    _verdict(releve()["illisible"])


def test_aco06_m1_outil_de_preparation_appris_sur_l_entrainement_seul():
    """A-CO-06, M1 : un imputeur, une mise à l'échelle, un encodage… n'apprennent que sur la partie d'entraînement
    d'un découpage (hors `groupes` et `simplifier`, sans jeu de test)."""
    _verdict(releve()["preparation"])


def test_aco06_m1_remplissage_par_une_statistique_de_l_entrainement():
    """A-CO-06, M1 : dans un cours qui découpe ses données, `fillna` avec une médiane, une moyenne… calculée sur
    l'entraînement seul, après le découpage."""
    _verdict(releve()["remplissage"])


def test_aco06_m1_modele_penalise_apres_une_mise_a_l_echelle():
    """A-CO-06, M1 : Ridge, Lasso, ElasticNet sont dans une chaîne qui met les colonnes à l'échelle avant eux."""
    _verdict(releve()["penalite"])


def test_aco06_m2_aucun_reglage_choisi_sur_le_test():
    """A-CO-06, M2 (contre `evaluer`, Le piège, et `regler`, `pipe.grille`) : le texte ne fait jamais choisir un
    réglage, ni arrêter un apprentissage, d'après le test."""
    _verdict([d for c in les_cours() for d in phrases_choix_sur_le_test(c)])


def test_aco06_m3_milliers_a_la_francaise_dans_le_code():
    """A-CO-06, M3, `metier.vulgarisation` : aucun format `:,` (ou `:_`) qui ne soit aussitôt remplacé par une
    espace."""
    _verdict(releve()["milliers"])


def test_aco06_m3_milliers_a_la_francaise_dans_les_sorties():
    """A-CO-06, M3 : aucune sortie texte ne montre un nombre groupé à l'anglaise devant un mot (« 9,382 euros »)."""
    _verdict([d for c in les_cours() for d in milliers_dans_les_sorties(c.id)])


def test_aco06_m4_carte_coloree_par_une_colonne_qu_elle_n_a_pas_recue():
    """A-CO-06, M4 : une carte (t-SNE, ACP…) colorée par une colonne ne doit pas avoir reçu cette colonne en
    entrée ; sinon les paquets de couleur sont mécaniques."""
    _verdict(releve()["carte"])


# ---------------------------------------------------------------------------
# Les contrôles eux-mêmes : chacun reconnaît le défaut et accepte sa correction
# ---------------------------------------------------------------------------

ENTETE = "import pandas as pd\nfrom sklearn.model_selection import train_test_split\ndf = pd.read_csv('titanic.csv')\n"
DECOUPE = ENTETE + "X_app, X_test, y_app, y_test = train_test_split(df[['Age']], df['Survived'], random_state=0)\n"

CAS_CODE = [
    ("preparation", "nombre", ENTETE + "from sklearn.preprocessing import StandardScaler\n"
     "z = StandardScaler().fit_transform(df[['Age']])", 1),
    ("preparation", "nombre", ENTETE + "from sklearn.impute import SimpleImputer\nimp = SimpleImputer()\n"
     "df[['Age']] = imp.fit_transform(df[['Age']])", 1),
    ("preparation", "nombre", DECOUPE + "from sklearn.impute import SimpleImputer\nimp = SimpleImputer()\n"
     "imp.fit(X_test)", 1),
    ("preparation", "nombre", DECOUPE + "from sklearn.impute import SimpleImputer\nimp = SimpleImputer()\n"
     "a = imp.fit_transform(X_app[['Age']])\nb = imp.transform(X_test[['Age']])", 0),
    ("preparation", "groupes", ENTETE + "from sklearn.preprocessing import StandardScaler\n"
     "z = StandardScaler().fit_transform(df[['Age']])", 0),
    ("preparation", "service", ENTETE + "from sklearn.pipeline import make_pipeline\n"
     "m = make_pipeline(SimpleImputer(), RandomForestClassifier()).fit(df[['Age']], df['Survived'])", 0),
    ("remplissage", "categorie", "df = pd.read_csv('t.csv')\ndf['Age'] = df['Age'].fillna(df['Age'].median())\n"
     "a, b = train_test_split(df)", 1),
    ("remplissage", "categorie", DECOUPE + "m = X_app['Age'].median()\nX_app = X_app.fillna({'Age': m})\n"
     "X_test = X_test.fillna({'Age': m})", 0),
    ("remplissage", "categorie", DECOUPE + "X_test = X_test.fillna(X_test['Age'].mean())", 1),
    ("remplissage", "nettoyer", "df = pd.read_csv('t.csv')\ndf['Age'] = df['Age'].fillna(df['Age'].median())", 0),
    ("penalite", "nombre", DECOUPE + "from sklearn.linear_model import Ridge\nr = Ridge(alpha=10).fit(X_app, y_app)", 1),
    ("penalite", "nombre", DECOUPE + "r = make_pipeline(StandardScaler(), Ridge(alpha=10)).fit(X_app, y_app)", 0),
    ("carte", "simplifier", ENTETE + "X = pd.get_dummies(df)\ne = X.sample(60)\n"
     "carte = TSNE().fit_transform(StandardScaler().fit_transform(e))\ncouleurs = e['Sex_male'].map({1: 'r'})\n"
     "plt.scatter(carte[:, 0], carte[:, 1], c=couleurs)", 1),
    ("carte", "simplifier", ENTETE + "X = pd.get_dummies(df)\ne = X.sample(60)\n"
     "carte = TSNE().fit_transform(StandardScaler().fit_transform(e.drop(columns=['Sex_male'])))\n"
     "couleurs = e['Sex_male'].map({1: 'r'})\nplt.scatter(carte[:, 0], carte[:, 1], c=couleurs)", 0),
    ("carte", "simplifier", ENTETE + "X = pd.get_dummies(df)\ne = X.sample(60)\nentrees = e.drop(columns='Sex_male')\n"
     "carte = TSNE().fit_transform(StandardScaler().fit_transform(entrees))\n"
     "plt.scatter(carte[:, 0], carte[:, 1], c=e['Sex_male'].map({1: 'r'}))", 0),
    ("carte", "simplifier", ENTETE + "carte = TSNE().fit_transform(df[['Age', 'Fare']])\n"
     "plt.scatter(carte[:, 0], carte[:, 1], c=df['Survived'])", 0),
    ("milliers", "raconter", "x = 9382.2\nprint(f'moins de {x:,.0f} euros')", 1),
    ("milliers", "raconter", "x = 9382.2\nprint('moins de {:,.0f} euros'.format(x))", 1),
    ("milliers", "raconter", "x = 9382.2\nt = f'{x:,.0f}'.replace(',', ' ')\nprint(f'moins de {t} euros, {x:.2f}')", 0),
]


@pytest.mark.parametrize("regle, cid, code, attendus", CAS_CODE,
                         ids=[f"{r}-{cid}-{'defaut' if n else 'correct'}-{i}" for i, (r, cid, _, n) in enumerate(CAS_CODE)])
def test_controle_du_code_sur_des_cellules_types(regle, cid, code, attendus):
    defauts = lire_code(cid, [(code, 1)])
    assert len(defauts[regle]) == attendus, defauts
    assert not defauts["illisible"], defauts["illisible"]


@pytest.mark.parametrize("phrase, defaut", [
    ("Le degré se choisit sur le test, pas sur l'entraînement.", True),
    ("Là encore, c'est le score sur le test qui tranche.", True),
    ("Le score d'entraînement monte alors que celui du test redescend : on s'arrête à ce moment-là.", True),
    ("Il dépasse même le score d'entraînement (0,84) : le gain est réel.", True),
    ("On choisit par validation croisée sur l'entraînement ; le test ne sert qu'à la fin.", False),
    ("Le degré ne se choisit jamais sur le test.", False),
    ("Le choix des réglages se confirme par les prévisions sur le test.", False),
    ("Le score sur le test est le seul à annoncer au client.", False),
])
def test_controle_du_texte_sur_des_phrases_types(phrase, defaut):
    cours = analyser("nombre", f"# T\n\n## Titre {{#reg.polynome}}\n### L'essentiel\n{phrase}\n")
    assert bool(phrases_choix_sur_le_test(cours)) is defaut


def test_controle_du_texte_ecarte_la_premiere_phrase_du_piege():
    """R-CO-05 : la première phrase de « Le piège » énonce l'erreur ; la suivante, qui dit quoi faire, est lue."""
    piege = "Choisir le degré sur le test. Le score est alors trop beau."
    assert phrases_choix_sur_le_test(analyser("nombre", f"# T\n\n## T {{#a}}\n### Le piège\n{piege}\n")) == []
    piege = "Augmenter sans fin le nombre d'arbres. Le test finit par redescendre : on s'arrête là."
    assert len(phrases_choix_sur_le_test(analyser("nombre", f"# T\n\n## T {{#a}}\n### Le piège\n{piege}\n"))) == 1


@pytest.mark.parametrize("sortie, defauts", [
    ("La moitié coûte moins de 9,382 euros par an.", 1),
    ("Un fumeur coûte 23,616 euros de plus, 1,234,567 € en tout.", 2),
    ("La moitié coûte moins de 9 382 euros par an.", 0),
    ("silhouette 0,348 pour 3 groupes", 0),
    ("[1,234]\n(0.81, 0.79)", 0),
])
def test_controle_des_sorties_sur_des_textes_types(sortie, defauts):
    assert len(MILLIERS_ANGLAIS.findall(sortie)) == defauts
