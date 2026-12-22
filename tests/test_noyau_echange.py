"""Échange noyau → serveur : sans pickle, ligne bornée, HTML des tableaux construit hors du noyau (T11).

Exigences : docs/securite/menaces.md (R-SEC-12, R-SEC-22, R-SEC-23 et leur test demandé ; M-11, M-18, M-22),
docs/specs/noyau.md (R-NO-10, R-NO-11, R-NO-12, M-NO-06, M-NO-08, A-NO-05, A-NO-06), ADR-0003 n° 6 et 7.
Le décodeur seul est testé dans `tests/test_echange.py`.

Contrat fixé par ces tests pour le code (T11) :
- `Noyau.obtenir(nom)` et `Noyau.evaluer(expr, …)` ne rapatrient que des valeurs de la liste fermée, décodées par
  `mission_data.echange.decoder`. Une valeur d'un autre type (classe du joueur, estimateur, pipeline…) lève
  `noyau.ObjetNonTransmis`, sous-classe d'`ErreurNoyau`, avec les attributs `nom` (nom de la variable, ou
  l'expression pour `evaluer`) et `type_objet` (nom de la classe), et pour texte M-NO-06.
- Soumission dont la vérification lève `ObjetNonTransmis` : réponse `ok: false`, `message` = M-NO-06 exactement,
  essais, statut et score **inchangés** (R-NO-10, R-ER-15).
- Les vérifications interrogent les estimateurs dans le noyau (R-NO-11) : `s2.baseline`, `s3.pipeline`,
  `s3.sauvegarde` passent leur solution et refusent leur réponse fausse ; `s3.sauvegarde` ne recharge plus
  `modele.joblib` dans le serveur (le chargement, s'il a lieu, se fait dans le noyau).
- Aucun `pickle.load(s)`, `Unpickler`, `joblib.load`, `read_pickle`, `allow_pickle=True`, `marshal.load(s)`,
  `shelve`, `dill`, `cloudpickle` exécuté par le serveur : contrôle sur l'arbre syntaxique de `mission_data/`
  hors `noyau_worker.py` (le code envoyé au noyau sous forme de texte n'est pas concerné).
- Ligne du protocole bornée (R-SEC-22) : constante `noyau.TAILLE_MAX_LIGNE` (octets), recopiée dans l'attribut
  d'instance `Noyau.taille_max_ligne`, lu à chaque démarrage (les tests l'abaissent avant `demarrer()`). Le
  lecteur ne lit jamais plus que ce plafond pour une ligne. Ligne trop longue, JSON invalide, ligne qui n'est pas
  un objet JSON : noyau arrêté puis redémarré (variables perdues), serveur vivant, M-NO-08 dans le message
  (`executer` : `ok: false`, `redemarre: true`, `erreur.message` ; `obtenir`/`evaluer` : `ErreurNoyau`).
- HTML des tableaux (R-SEC-23) : aucun HTML produit dans le noyau n'atteint la page ; celui des tableaux est
  construit par le serveur, chaque texte échappé (`html.escape`).
- Pour simuler un noyau hostile depuis une cellule, les tests se servent de deux noms du module
  `mission_data.noyau_worker` (lancé comme `__main__`) : `traiter(requete) -> dict`, appelé par son nom depuis
  `main()` pour chaque requête, et `_PROTO`, flux texte du protocole. Les garder.
"""
from __future__ import annotations

import ast
import json
import os
import pickle
import textwrap
import tracemalloc
from pathlib import Path

import pytest

import mission_data.noyau as N
from mission_data.contexte import Contexte
from mission_data.missions import PAR_ID
from mission_data.noyau import ABSENT, ErreurNoyau, Noyau
from mission_data.session import nouveau_noyau, preparer_mission

RACINE = Path(__file__).resolve().parents[1]
PAQUET = RACINE / "mission_data"
JEUX = Path(__file__).parent / "jeux"

M_NO_06 = ("« {nom} » est un objet {type} que le jeu ne relit pas. Rangez-y un nombre, un texte, une liste, un "
           "tableau NumPy, une Series ou un DataFrame. Cet essai n'est pas compté.")
M_NO_08 = ("Le noyau a renvoyé une réponse trop volumineuse ou invalide : il a été redémarré. Vos cellules sont "
           "conservées. Si la cellule affichait un gros objet, affichez-en un extrait (`df.head()`).")
TABLEAU_ILLISIBLE = "Tableau illisible : il n'a pas été affiché."  # à porter dans docs/specs/noyau.md (signalé)

PREAMBULE = "import pandas as pd\nimport numpy as np"


def nouveau(tmp_path, taille_max_ligne: int | None = None) -> Noyau:
    """Noyau démarré dans un dossier de travail temporaire ; plafond de ligne abaissé si demandé."""
    n = Noyau(PREAMBULE, dossier_travail=tmp_path / "travail")
    if taille_max_ligne is not None:
        n.taille_max_ligne = taille_max_ligne
    n.demarrer()
    return n


@pytest.fixture(scope="module")
def noyau(tmp_path_factory):
    n = nouveau(tmp_path_factory.mktemp("noyau"))
    yield n
    n.arreter()


@pytest.fixture()
def noyau_jetable(tmp_path):
    """Noyau propre au test : les tests qui le rendent hostile ou le font redémarrer ne gênent pas les autres."""
    n = nouveau(tmp_path)
    yield n
    n.arreter()


def piege(temoin: Path) -> str:
    """Code de cellule : classe dont le chargement par pickle (dans le serveur) écrit le fichier témoin."""
    code = f"open({str(temoin)!r}, 'w').write('code du noyau exécuté par le serveur')"
    return textwrap.dedent(f"""
        class Piege:
            def __reduce__(self):
                return exec, ({code!r},)
        piege = Piege()
    """)


def forger_reponses(charge: str, mode: str) -> str:
    """Code de cellule : le noyau devient hostile. Ses réponses aux lectures (`get`, `eval`) sont celles du vrai
    noyau, chaque texte (mode « feuilles ») ou chaque valeur hors `id` (mode « valeurs ») remplacé par `charge`."""
    return textwrap.dedent(f"""
        import sys as _sys
        _w = _sys.modules['__main__']
        _vrai = _w.traiter
        _CHARGE = {charge!r}
        def _forger(x):
            if isinstance(x, str):
                return _CHARGE
            if isinstance(x, list):
                return [_forger(e) for e in x]
            if isinstance(x, dict):
                return {{k: _forger(v) for k, v in x.items()}}
            return x
        def _traiter(requete):
            reponse = _vrai(requete)
            if requete.get('op') not in ('get', 'eval'):
                return reponse
            if {mode!r} == 'feuilles':
                return _forger(reponse)
            return {{k: (v if k in ('id', 'ok', 'absent') else _CHARGE) for k, v in reponse.items()}}
        _w.traiter = _traiter
    """)


def refus_objet(lire) -> ErreurNoyau:
    """Appelle `lire` et rend l'`ObjetNonTransmis` levé ; sinon fait échouer le test en disant ce qui est revenu."""
    try:
        valeur = lire()
    except ErreurNoyau as exc:
        attendue = getattr(N, "ObjetNonTransmis", None)
        assert attendue is not None and isinstance(exc, attendue), f"refus d'un autre genre : {type(exc).__name__}: {exc}"
        return exc
    pytest.fail(f"objet rapatrié dans le serveur : {type(valeur).__name__}")


def ecrire_sur_le_protocole(ligne: str) -> str:
    """Code de cellule : écrit une ligne brute sur le flux du protocole, avant la réponse de la cellule."""
    return textwrap.dedent(f"""
        import sys as _sys
        _p = _sys.modules['__main__']._PROTO
        _p.write({ligne!r} + "\\n")
        _p.flush()
    """)


# ---------------------------------------------------------------------------
# R-SEC-12 / R-NO-10 / R-NO-11 : rien n'est désérialisé par pickle dans le serveur
# ---------------------------------------------------------------------------
INTERDITS_ATTR = {("pickle", "load"), ("pickle", "loads"), ("pickle", "Unpickler"), ("_pickle", "loads"),
                  ("joblib", "load"), ("marshal", "load"), ("marshal", "loads"), ("shelve", "open"),
                  ("dill", "load"), ("dill", "loads"), ("cloudpickle", "load"), ("cloudpickle", "loads")}
MODULES_INTERDITS = {"dill", "cloudpickle", "shelve"}


def appels_interdits(fichier: Path) -> list[str]:
    """Désérialisations qui exécutent du code, trouvées dans l'arbre syntaxique (pas dans les textes)."""
    arbre = ast.parse(fichier.read_text(encoding="utf-8"), filename=str(fichier))
    lieu = fichier.relative_to(RACINE).as_posix() if fichier.is_relative_to(RACINE) else fichier.name
    trouves = []

    def noter(forme: str, noeud) -> None:
        trouves.append(f"{forme} ({lieu}:{getattr(noeud, 'lineno', '?')})")

    for n in ast.walk(arbre):
        if isinstance(n, ast.Attribute):
            if isinstance(n.value, ast.Name) and (n.value.id, n.attr) in INTERDITS_ATTR:
                noter(f"{n.value.id}.{n.attr}", n)
            elif n.attr == "read_pickle":
                noter("read_pickle", n)
        elif isinstance(n, ast.Call):
            for k in n.keywords:
                if k.arg == "allow_pickle" and not (isinstance(k.value, ast.Constant) and k.value.value is False):
                    noter("allow_pickle=…", n)
        elif isinstance(n, ast.ImportFrom) and n.module:
            racine = n.module.split(".")[0]
            for a in n.names:
                if (racine, a.name) in INTERDITS_ATTR or a.name == "read_pickle" or racine in MODULES_INTERDITS:
                    noter(f"from {n.module} import {a.name}", n)
        elif isinstance(n, ast.Import):
            for a in n.names:
                if a.name.split(".")[0] in MODULES_INTERDITS:
                    noter(f"import {a.name}", n)
    return trouves


def test_rsec12_a_aucune_desserialisation_executable_dans_le_serveur():
    """R-SEC-12 (a), A-NO-06 : seul `noyau_worker.py` (qui tourne dans le noyau) peut en contenir."""
    fichiers = [f for f in PAQUET.rglob("*.py") if f.name != "noyau_worker.py"]
    assert len(fichiers) > 20
    trouves = [t for f in fichiers for t in appels_interdits(f)]
    assert trouves == [], trouves


def test_rsec12_le_controle_statique_detecte_bien(tmp_path):
    """Témoin du contrôle précédent : il voit chaque forme interdite, et ignore le code passé au noyau en texte."""
    f = tmp_path / "exemple.py"
    f.write_text(textwrap.dedent("""
        import pickle, joblib, numpy as np, pandas as pd
        from pickle import loads
        pickle.loads(b"")
        joblib.load("m.joblib")
        pd.read_pickle("x")
        np.load("x.npy", allow_pickle=True)
        noyau.evaluer("__import__('joblib').load('modeles/modele.joblib')")
    """), encoding="utf-8")
    vus = " ".join(appels_interdits(f))
    for forme in ("from pickle import loads", "pickle.loads", "joblib.load", "read_pickle", "allow_pickle"):
        assert forme in vus, (forme, vus)
    assert vus.count("joblib.load") == 1, "le code envoyé au noyau en texte est compté"


def test_rsec12_b_variable_piegee_refusee_temoin_absent(noyau, tmp_path):
    """R-SEC-12 (b) : une variable dont le chargement par pickle exécute du code est refusée par `obtenir` et
    par `evaluer`, avec M-NO-06 ; le fichier témoin n'est pas écrit."""
    temoin = tmp_path / "temoin.txt"
    assert noyau.executer(piege(temoin))["ok"]
    refus = refus_objet(lambda: noyau.obtenir("piege"))
    assert not temoin.exists(), "code du noyau exécuté dans le serveur"
    assert (refus.nom, refus.type_objet) == ("piege", "Piege")
    assert str(refus) == M_NO_06.format(nom="piege", type="Piege")
    refus_objet(lambda: noyau.evaluer("piege"))
    assert not temoin.exists(), "code du noyau exécuté dans le serveur"


@pytest.mark.parametrize("mode", ["feuilles", "valeurs"])
def test_rsec12_noyau_hostile_qui_forge_un_pickle_temoin_absent(noyau_jetable, tmp_path, mode):
    """M-11 : le noyau (code d'une cellule) remplace ses réponses par un pickle piégé. Le serveur ne l'exécute
    pas : il refuse (ErreurNoyau, noyau éventuellement redémarré) ou rend une valeur de la liste ; témoin absent."""
    temoin = tmp_path / "temoin.txt"

    class Piege:
        def __reduce__(self):
            return exec, (f"open({str(temoin)!r}, 'w').write('x')",)

    import base64
    charge = base64.b64encode(pickle.dumps(Piege(), protocol=pickle.HIGHEST_PROTOCOL)).decode("ascii")
    assert noyau_jetable.executer("x = [1, 2]\ns = 'texte'\n" + forger_reponses(charge, mode))["ok"]
    for lire in (lambda: noyau_jetable.obtenir("x"), lambda: noyau_jetable.obtenir("s"),
                 lambda: noyau_jetable.evaluer("x")):
        try:
            valeur = lire()
        except ErreurNoyau:
            continue
        assert valeur is ABSENT or type(valeur) in (list, str, int, float, bool, type(None)), type(valeur)
    assert not temoin.exists(), "pickle forgé par le noyau exécuté dans le serveur"


@pytest.mark.parametrize("cellule, type_objet", [
    ("class Maison:\n    pass\nobjet = Maison()", "Maison"),
    ("from sklearn.linear_model import LinearRegression\nobjet = LinearRegression().fit([[0], [1]], [0, 1])",
     "LinearRegression"),
    ("from sklearn.pipeline import Pipeline\nfrom sklearn.preprocessing import StandardScaler\n"
     "objet = Pipeline([('s', StandardScaler())])", "Pipeline"),
])
def test_rno11_estimateur_et_objet_du_joueur_restent_dans_le_noyau(noyau, cellule, type_objet):
    """R-NO-11 : ni `obtenir` ni `evaluer` ne rapatrient un objet hors liste ; on l'interroge sur place."""
    assert noyau.executer(cellule)["ok"]
    assert refus_objet(lambda: noyau.obtenir("objet")).type_objet == type_objet
    refus_objet(lambda: noyau.evaluer("objet"))
    assert noyau.evaluer("type(objet).__name__") == type_objet  # interrogé sur place : une valeur simple revient


def test_rno10_valeurs_de_la_liste_transmises_fidelement(noyau):
    """Le chemin réel (noyau → protocole → serveur) garde types et valeurs des types de la liste."""
    import numpy as np
    import pandas as pd

    cellule = textwrap.dedent("""
        df = pd.DataFrame({'n': [1, 2], 'f': [1.5, np.nan], 't': ['a', np.nan],
                           'd': pd.to_datetime(['2024-01-01', None]), 'c': pd.Categorical(['x', 'y'])},
                          index=pd.Index(['l1', 'l2'], name='ligne'))
        r = {'mae': np.float64(1.25), 'liste': [1, 'a', None], 'tuple': (1, 2)}
        a = np.arange(6).reshape(2, 3)
    """)
    assert noyau.executer(cellule)["ok"]
    attendu = pd.DataFrame({"n": [1, 2], "f": [1.5, np.nan], "t": ["a", np.nan],
                            "d": pd.to_datetime(["2024-01-01", None]), "c": pd.Categorical(["x", "y"])},
                           index=pd.Index(["l1", "l2"], name="ligne"))
    pd.testing.assert_frame_equal(noyau.obtenir("df"), attendu)
    r = noyau.obtenir("r")
    assert r == {"mae": 1.25, "liste": [1, "a", None], "tuple": (1, 2)} and type(r["mae"]) is np.float64
    a = noyau.evaluer("a * 2")
    assert type(a) is np.ndarray and a.tolist() == [[0, 2, 4], [6, 8, 10]]
    assert noyau.obtenir("inexistante") is ABSENT


# ---------------------------------------------------------------------------
# R-SEC-22 : ligne du protocole bornée, canal non fiable
# ---------------------------------------------------------------------------
def test_rsec22_plafond_de_ligne_defini(tmp_path):
    assert isinstance(N.TAILLE_MAX_LIGNE, int) and N.TAILLE_MAX_LIGNE > 0
    assert Noyau(PREAMBULE, dossier_travail=tmp_path / "travail").taille_max_ligne == N.TAILLE_MAX_LIGNE


def test_rsec22_ligne_trop_longue_noyau_redemarre_serveur_vivant_memoire_bornee(tmp_path):
    """Une valeur dont la ligne dépasse le plafond : M-NO-08, noyau redémarré, serveur vivant, et le serveur n'a
    pas lu la ligne entière (pic de mémoire très inférieur à sa taille)."""
    plafond = 1_000_000
    n = nouveau(tmp_path, taille_max_ligne=plafond)
    try:
        assert n.executer("gros = 'x' * 30_000_000\nv = 5")["ok"]
        tracemalloc.start()
        try:
            with pytest.raises(ErreurNoyau) as erreur:
                n.obtenir("gros")
            _, pic = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        assert M_NO_08 in str(erreur.value)
        assert pic < 10 * plafond, f"le serveur a gardé {pic / 1e6:.0f} Mo pour une ligne plafonnée à 1 Mo"
        assert n.executer("1 + 1")["ok"], "noyau non redémarré"
        assert n.obtenir("v") is ABSENT, "noyau non redémarré : variables encore là"
    finally:
        n.arreter()


@pytest.mark.parametrize("ligne", ["ceci n'est pas du JSON", "[1, 2, 3]", '"texte"', "42"])
def test_rsec22_ligne_invalide_noyau_arrete_message_serveur_vivant(noyau_jetable, ligne):
    """JSON invalide ou ligne qui n'est pas un objet : noyau arrêté puis redémarré, M-NO-08, serveur vivant."""
    assert noyau_jetable.executer("v = 5")["ok"]
    res = noyau_jetable.executer(ecrire_sur_le_protocole(ligne))
    assert not res["ok"] and res.get("redemarre"), res
    assert M_NO_08 in res["erreur"]["message"], res["erreur"]
    assert noyau_jetable.executer("1 + 1")["ok"], "serveur ou noyau hors d'usage après la ligne invalide"
    assert noyau_jetable.obtenir("v") is ABSENT, "noyau non redémarré"


# ---------------------------------------------------------------------------
# A-NO-06, R-SEC-12 (c) : les missions interrogent le modèle dans le noyau
# ---------------------------------------------------------------------------
def test_rsec12_c_modele_joblib_piege_echec_propre_sans_chargement_par_le_serveur(tmp_path):
    """Un `modeles/modele.joblib` piégé : la vérification échoue proprement, et le piège ne s'exécute pas dans le
    serveur (il ne s'exécuterait que dans le noyau, qui exécute déjà le code du joueur)."""
    from mission_data.verif import Verdict

    ctx = Contexte(JEUX / "titanic.csv", "Survived", tmp_path / "partie")
    mission = PAR_ID["s3.sauvegarde"]
    temoin = tmp_path / "temoin.txt"
    serveur = os.getpid()
    n = nouveau_noyau(ctx)
    try:
        preparer_mission(mission, ctx, n)
        code = f"import os\nif os.getpid() == {serveur}: open({str(temoin)!r}, 'w').write('x')"
        cellule = textwrap.dedent(f"""
            import joblib, json, os
            class Piege:
                def __reduce__(self):
                    return exec, ({code!r},)
            os.makedirs('modeles', exist_ok=True)
            joblib.dump(Piege(), 'modeles/modele.joblib')
            meta = {{'date': '2026-12-21', 'colonnes': list(X_test.columns), 'metriques': metriques_test}}
            with open('modeles/modele.json', 'w', encoding='utf-8') as f:
                json.dump(meta, f)
        """)
        res = n.executer(cellule)
        assert res["ok"], res["erreur"]
        verdict = mission.verifier(ctx, n)
    finally:
        n.arreter()
    assert isinstance(verdict, Verdict) and not verdict.ok
    assert not temoin.exists(), "modele.joblib chargé par le serveur"


def test_ano06_missions_a_modele_solution_acceptee_fausse_refusee(tmp_path):
    """A-NO-06 : avec des objets qui ne quittent plus le noyau, les missions qui vérifiaient un modèle passent
    leur solution officielle et refusent leur réponse fausse (banc ciblé, un seul jeu)."""
    from .banc import banc

    echecs = banc("titanic", ["s2.baseline", "s3.pipeline", "s3.sauvegarde"], dossier=tmp_path / "banc")
    assert echecs == [], "\n".join(echecs)


# ---------------------------------------------------------------------------
# A-NO-05 : soumission d'un objet hors liste : M-NO-06, essai non compté
# ---------------------------------------------------------------------------
def creer_partie(S):
    p = S.Partie.creer(JEUX / "titanic.csv", "Survived")
    S.registre.ajouter(p)
    return p


@pytest.mark.parametrize("cellule, type_objet", [
    ("class Maison:\n    pass\nreponse = Maison()", "Maison"),
    ("from sklearn.linear_model import LogisticRegression\nreponse = LogisticRegression()", "LogisticRegression"),
])
def test_ano05_reponse_hors_liste_message_mno06_essai_non_compte(client, serveur, cellule, type_objet):
    p = creer_partie(serveur)
    base = f"/api/parties/{p.id}"
    assert client.get(f"{base}/missions/s1.types").status_code == 200
    assert client.post(f"{base}/executer", json={"code": "reponse = ['colonne_inexistante']"}).json()["ok"]
    premier = client.post(f"{base}/missions/s1.types/soumettre", json={}).json()
    assert premier["ok"] is False and premier["suivi"]["essais"] == 1  # témoin : un essai faux compte
    assert client.post(f"{base}/executer", json={"code": cellule}).json()["ok"]
    r = client.post(f"{base}/missions/s1.types/soumettre", json={})
    assert r.status_code == 200, r.text
    corps = r.json()
    assert corps["ok"] is False
    assert corps["message"].strip() == M_NO_06.format(nom="reponse", type=type_objet), corps["message"]
    suivi = corps["suivi"]
    assert (suivi["essais"], suivi["statut"], suivi["score"]) == (1, premier["suivi"]["statut"],
                                                                  premier["suivi"]["score"]), suivi


# ---------------------------------------------------------------------------
# R-SEC-23 : aucun HTML produit dans le noyau n'atteint la page
# ---------------------------------------------------------------------------
BALISE = '<img src=x onerror="alert(1)">'
MARQUE = '<b data-marque="html-du-noyau">'


def textes(x):
    """Toutes les chaînes d'une réponse JSON décodée."""
    if isinstance(x, str):
        yield x
    elif isinstance(x, list):
        for e in x:
            yield from textes(e)
    elif isinstance(x, dict):
        for k, v in x.items():
            yield k
            yield from textes(v)


def forger_html() -> str:
    """Code de cellule : le noyau devient hostile et renvoie, pour chaque cellule suivante, un « tableau » dont le
    HTML contient une balise active (fonction de rendu remplacée, M-22)."""
    tableau = {"genre": "tableau", "sorte": "DataFrame", "forme": [1, 1], "coupe": 0, "nom": None, "dtype": None,
               "html": f"<table><tbody><tr><td>{BALISE}{MARQUE}</td></tr></tbody></table>"}
    return textwrap.dedent(f"""
        import sys as _sys
        _w = _sys.modules['__main__']
        _vrai = _w.traiter
        _TABLEAU = {json.dumps(tableau)!r}
        def _traiter(requete):
            import json as _json
            reponse = _vrai(requete)
            if requete.get('op') == 'exec':
                reponse['resultat'] = _json.loads(_TABLEAU)
                reponse['sorties'] = [{{'type': 'objet', 'legende': '', 'valeur': _json.loads(_TABLEAU)}}]
            return reponse
        _w.traiter = _traiter
    """)


def test_rsec23_html_forge_par_le_noyau_n_atteint_pas_la_page(client, serveur):
    """Test demandé par R-SEC-23 : fonction de rendu remplacée depuis une cellule pour placer une balise active.
    La réponse remise à la page ne contient ni la balise active ni aucun HTML venu du noyau ; le tableau forgé est
    remplacé par « Tableau illisible : il n'a pas été affiché. »"""
    p = creer_partie(serveur)
    url = f"/api/parties/{p.id}/executer"
    assert client.post(url, json={"code": forger_html()}).json()["ok"]
    r = client.post(url, json={"code": "1 + 1"})
    assert r.status_code == 200, r.text
    tous = list(textes(r.json()))
    fautifs = [t for t in tous if "<img" in t or MARQUE in t]
    assert fautifs == [], f"HTML du noyau transmis à la page : {fautifs[:2]}"
    assert any(TABLEAU_ILLISIBLE in t for t in tous), "le tableau forgé n'est pas signalé à sa place"


def test_rsec23_tableau_a_textes_balises_rendu_echappe(client, serveur):
    """Garde-fou de non-régression : un DataFrame et une Series dont noms, index et valeurs contiennent une balise
    s'affichent en texte ; le HTML des tableaux (construit par le serveur) ne contient que la forme échappée."""
    p = creer_partie(serveur)
    url = f"/api/parties/{p.id}/executer"
    b = BALISE.replace('"', "'")
    cellule = (f"df = pd.DataFrame({{{b!r}: [{b!r}]}}, index=pd.Index([{b!r}], name={b!r}))\n"
               f"print(pd.Series([{b!r}], index=[{b!r}], name={b!r}))\ndf")
    r = client.post(url, json={"code": cellule})
    assert r.status_code == 200 and r.json()["ok"], r.text
    html_tableaux = [t for t in textes(r.json()) if "<td" in t or "<th" in t]
    assert len(html_tableaux) >= 2, "témoin : le DataFrame et la Series sont rendus en tableau"
    assert all("<img" not in t for t in html_tableaux), html_tableaux
    assert all("&lt;img" in t for t in html_tableaux), "la balise n'est pas affichée en texte"
