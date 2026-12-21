"""Format d'échange noyau → serveur sans pickle : le décodeur seul (R-NO-10, R-SEC-12, ADR-0003 n° 6).

Exigences : docs/specs/noyau.md (R-NO-10, « Interfaces de test proposées »), docs/securite/menaces.md (R-SEC-12, M-11).

Contrat fixé par ces tests pour le code (T11) :
- Module `mission_data/echange.py`, sans état, importable dans le serveur **et** dans le noyau :
  - `encoder(valeur)` → structure JSON (dict, list, str, int, float, bool, None) ; appelé dans le noyau ;
  - `decoder(donnee)` → valeur ; appelé dans le serveur sur la structure déjà lue par `json.loads` ;
  - `RefusEchange(Exception)`, avec l'attribut `type_objet` (nom de la classe refusée, `None` pour une donnée
    malformée). C'est la **seule** exception que lèvent `encoder` et `decoder`.
- Dictionnaires (décision de Piloto du 2026-12-21, R-NO-10) : clés **scalaires** `int`, `float`, `bool`, `str`,
  mélangées ou non, codées en liste de paires ; l'aller-retour garde le type de chaque clé et l'ordre d'insertion.
  Toute autre clé (tuple, objet, `None`, octets) : refus M-NO-06. Au décodage, des paires dont les clés se
  confondent en Python (`1`, `True`, `1.0`, ou la même clé deux fois) : `RefusEchange`, jamais une fusion silencieuse.
- Liste fermée (R-NO-10) : `None`, `bool`, `int`, `float`, `str`, `list`, `tuple`, `dict` (clés ci-dessus) ; scalaires et
  tableaux NumPy de type non objet ; `pd.Index`, `pd.Series`, `pd.DataFrame` dont les colonnes sont de ces types,
  texte (manquants compris), date ou catégorie. L'aller-retour est fidèle : même type, même valeur, mêmes `dtype`,
  noms et index (une `RangeIndex` peut revenir en `Index` d'entiers équivalent).
- Tout autre type est refusé par `encoder` (`RefusEchange`, `type_objet` = nom de la classe pour une valeur de
  premier niveau). Le décodeur n'emploie aucun mécanisme qui exécute du code (pickle, joblib, `allow_pickle`) ; sur
  une donnée forgée ou altérée, il lève `RefusEchange` ou rend une valeur de la liste, rien d'autre, et n'alloue rien
  d'après une taille forgée.
"""
from __future__ import annotations

import base64
import copy
import importlib
import io
import json
import math
import pickle
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest


@pytest.fixture(scope="module")
def ech():
    """Module du format d'échange (contrat ci-dessus)."""
    return importlib.import_module("mission_data.echange")


def aller_retour(ech, valeur):
    """Encode dans le « noyau », passe par du texte JSON comme sur le protocole, décode dans le « serveur »."""
    texte = json.dumps(ech.encoder(valeur), ensure_ascii=False, allow_nan=True)
    return ech.decoder(json.loads(texte))


def identiques(a, b) -> None:
    """Égalité stricte : même type, même valeur, mêmes dtypes, noms et index."""
    if isinstance(a, pd.DataFrame):
        assert type(b) is pd.DataFrame, type(b)
        pd.testing.assert_frame_equal(a, b, check_exact=True, check_index_type="equiv", check_column_type="equiv")
        return
    if isinstance(a, pd.Series):
        assert type(b) is pd.Series, type(b)
        pd.testing.assert_series_equal(a, b, check_exact=True, check_index_type="equiv")
        return
    if isinstance(a, pd.Index):
        assert isinstance(b, pd.Index), type(b)
        pd.testing.assert_index_equal(a, b, exact="equiv", check_exact=True)
        return
    assert type(a) is type(b), f"{type(a).__name__} revenu en {type(b).__name__}"
    if isinstance(a, np.ndarray):
        assert a.dtype == b.dtype and a.shape == b.shape, (a.dtype, b.dtype, a.shape, b.shape)
        assert np.array_equal(a, b, equal_nan=a.dtype.kind in "fcmM"), (a, b)
    elif isinstance(a, (float, np.floating)) and math.isnan(a):
        assert math.isnan(b)
    elif isinstance(a, dict):
        assert list(a) == list(b), (list(a), list(b))
        assert [type(k) for k in a] == [type(k) for k in b], "type d'une clé changé (1, True et 1.0 sont égaux)"
        for k in a:
            identiques(a[k], b[k])
    elif isinstance(a, (list, tuple)):
        assert len(a) == len(b)
        for x, y in zip(a, b):
            identiques(x, y)
    else:
        assert a == b, (a, b)


VALEURS_PERMISES = {
    "None": None,
    "vrai": True,
    "faux": False,
    "entier": -7,
    "grand_entier": 2**70,
    "flottant": 3.25,
    "nan": float("nan"),
    "infini": float("-inf"),
    "texte": "é ü 漢字\n\t\"'<td>",
    "texte_vide": "",
    "liste": [1, "a", None, [2.5, {"k": (1, 2)}]],
    "tuple": (1, 2.0, "x"),
    "dict": {"mae": 1.5, "colonnes": ["a", "b"], "imbrique": {"n": None}},
    # R-NO-10, clés scalaires (ns.coude, ns.silhouette, rc.factorisation rangent `d[k]` pour k entier)
    "dict_cles_entieres_ordre_garde": {8: 1.5, 2: 4.0, 5: None, -1: "x", 2**70: 0},
    "dict_cles_entieres_valeurs_numpy": {2: np.float64(0.61), 3: np.float64(0.48), 4: np.float64(0.52)},
    "dict_cles_flottantes": {0.5: "moitié", -2.25: 1, 1e300: [1]},
    "dict_cles_booleennes": {True: "oui", False: "non"},
    "dict_cles_melangees": {"a": 1, 2: "b", 1.5: None, False: [1, 2]},
    "dict_vide": {},
    "dict_imbrique_cles_entieres": {"inerties": {1: 120.5, 2: 60.25}, "k": [{3: (1, 2)}]},
    "np_int64": np.int64(5),
    "np_int32": np.int32(-3),
    "np_float64": np.float64(2.5),
    "np_float32": np.float32(1.5),
    "np_bool": np.bool_(True),
    "array_2d": np.arange(6, dtype=np.int64).reshape(2, 3),
    "array_non_contigu": np.arange(12, dtype=np.float64).reshape(3, 4)[:, ::2],
    "array_nan": np.array([1.5, np.nan, -0.0]),
    "array_bool": np.array([True, False]),
    "array_texte": np.array(["a", "bé"]),
    "array_vide": np.zeros((0, 3)),
    "array_dates": np.array(["2024-01-01", "NaT"], dtype="datetime64[ns]"),
    "array_float32": np.array([0.1, 0.2], dtype=np.float32),
    "index_texte": pd.Index(["a", "b"], name="k"),
    "range_index": pd.RangeIndex(5),
    "index_dates": pd.DatetimeIndex(["2024-01-01", "2024-02-01"], name="mois"),
    "series_entiers": pd.Series([1, 2, 3], name="s"),
    "series_texte_manquant": pd.Series(["a", np.nan, "c"], index=["x", "y", "z"], name="t"),
    "series_categorie": pd.Series(["b", "a", "b"], dtype="category", name="c"),
    "series_dates": pd.Series(pd.to_datetime(["2024-01-01", None]), name="d"),
    "series_bool": pd.Series([True, False]),
    "value_counts": pd.Series(["a", "b", "a"], name="sexe").value_counts(),
    "dataframe": pd.DataFrame(
        {
            "entier": [1, 2, 3],
            "flottant": [1.5, np.nan, 3.0],
            "texte": ["a", np.nan, "c"],
            "booleen": [True, False, True],
            "date": pd.to_datetime(["2024-01-01", None, "2024-03-01"]),
            "categorie": pd.Categorical(["x", "y", "x"]),
        },
        index=pd.Index(["l1", "l2", "l3"], name="ligne"),
    ),
    "dataframe_colonnes_entieres": pd.DataFrame(np.arange(6.0).reshape(3, 2)),
    "dataframe_vide": pd.DataFrame({"a": pd.Series([], dtype="float64")}),
    "describe": pd.DataFrame({"x": [1.0, 2.0, 4.0]}).describe(),
}


class Maison:
    """Objet d'une classe définie par le joueur."""


def _estimateur():
    from sklearn.linear_model import LinearRegression

    return LinearRegression().fit([[0.0], [1.0]], [0.0, 1.0])


VALEURS_REFUSEES = {
    "classe_du_joueur": (lambda: Maison(), "Maison"),
    "estimateur": (_estimateur, "LinearRegression"),
    "fonction": (lambda: (lambda x: x), "function"),
    "ensemble": (lambda: {1, 2}, "set"),
    "octets": (lambda: b"octets", "bytes"),
    "decimal": (lambda: Decimal("1.5"), "Decimal"),
    "complexe": (lambda: complex(1, 2), "complex"),
}

VALEURS_REFUSEES_IMBRIQUEES = {
    "dict_cle_tuple": lambda: {("a", 1): 2.0},
    "dict_cle_objet": lambda: {Maison(): 1},
    "dict_cle_none": lambda: {None: 1},
    "dict_cle_octets": lambda: {b"a": 1},
    "dict_cle_tuple_parmi_cles_entieres": lambda: {1: "a", (2, 3): "b"},
    "dict_imbrique_cle_objet": lambda: {"ok": {1: 2, Maison(): 3}},
    "array_objet": lambda: np.array([1, "a", None], dtype=object),
    "liste_avec_estimateur": lambda: [1, _estimateur()],
    "dict_avec_objet": lambda: {"modele": Maison()},
    "series_d_objets": lambda: pd.Series([Maison(), Maison()]),
    "dataframe_colonne_d_objets": lambda: pd.DataFrame({"m": [Maison()], "x": [1]}),
    "dataframe_colonne_de_listes": lambda: pd.DataFrame({"l": [[1, 2]], "x": [1]}),
}


# ---------------------------------------------------------------------------
# R-NO-10 : liste fermée, aller-retour fidèle
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("nom", list(VALEURS_PERMISES))
def test_rno10_aller_retour_fidele_pour_chaque_type_de_la_liste(ech, nom):
    valeur = VALEURS_PERMISES[nom]
    identiques(valeur, aller_retour(ech, valeur))


def test_rno10_encodage_en_json_pur(ech):
    """Le protocole est du JSON : l'encodage ne contient que des types JSON (aucun objet, aucun octet brut)."""

    def json_pur(x):
        if isinstance(x, dict):
            return all(isinstance(k, str) and json_pur(v) for k, v in x.items())
        if isinstance(x, list):
            return all(json_pur(v) for v in x)
        return x is None or type(x) in (bool, int, float, str)

    for nom, valeur in VALEURS_PERMISES.items():
        assert json_pur(ech.encoder(valeur)), nom


@pytest.mark.parametrize("nom", list(VALEURS_REFUSEES))
def test_rno10_rsec12_type_hors_liste_refuse_avec_son_nom(ech, nom):
    fabrique, type_attendu = VALEURS_REFUSEES[nom]
    with pytest.raises(ech.RefusEchange) as refus:
        ech.encoder(fabrique())
    assert refus.value.type_objet == type_attendu


@pytest.mark.parametrize("nom", list(VALEURS_REFUSEES_IMBRIQUEES))
def test_rno10_rsec12_contenu_hors_liste_refuse(ech, nom):
    with pytest.raises(ech.RefusEchange):
        ech.encoder(VALEURS_REFUSEES_IMBRIQUEES[nom]())


# ---------------------------------------------------------------------------
# R-SEC-12 : décodeur face à une donnée forgée par un noyau hostile
# ---------------------------------------------------------------------------
class Piege:
    """Objet dont le chargement par pickle écrit un fichier témoin (M-11)."""

    def __init__(self, temoin):
        self.temoin = str(temoin)

    def __reduce__(self):
        return exec, (f"open({self.temoin!r}, 'w').write('code exécuté au décodage')",)


def charges_piegees(temoin) -> list[str]:
    """Textes qu'un décodeur imprudent chargerait : pickle en base64, fichier .npy d'objets (pickle dedans)."""
    brut = pickle.dumps(Piege(temoin), protocol=pickle.HIGHEST_PROTOCOL)
    npy = io.BytesIO()
    np.save(npy, np.array([Piege(temoin)], dtype=object), allow_pickle=True)
    return [base64.b64encode(brut).decode("ascii"), base64.b64encode(npy.getvalue()).decode("ascii"),
            brut.decode("latin-1")]


def _elements_simples(valeurs) -> bool:
    """Éléments d'une colonne ou d'un index de type objet (texte, catégorie) : texte, nombre ou manquant."""
    return all(x is None or type(x) in (str, bool, int, float) or (isinstance(x, np.generic) and x.dtype.kind != "O")
               for x in valeurs)


def types_permis(v, profondeur: int = 0) -> bool:
    """Vrai si `v` n'est fait que de types de la liste fermée (R-NO-10)."""
    if profondeur > 200:
        return False
    if v is None or type(v) in (bool, int, float, str):
        return True
    if type(v) in (list, tuple):
        return all(types_permis(x, profondeur + 1) for x in v)
    if type(v) is dict:
        return all(type(k) in (str, int, float, bool) and types_permis(x, profondeur + 1) for k, x in v.items())
    if isinstance(v, np.generic) or type(v) is np.ndarray:
        return v.dtype.kind != "O"
    if isinstance(v, pd.Index):
        return not isinstance(v, pd.MultiIndex) and (v.dtype.kind != "O" or _elements_simples(v))
    if type(v) is pd.Series:
        return types_permis(v.index, profondeur + 1) and (v.dtype.kind != "O" or _elements_simples(v))
    if type(v) is pd.DataFrame:
        return (types_permis(v.index, profondeur + 1) and types_permis(v.columns, profondeur + 1)
                and all(types_permis(v.iloc[:, j], profondeur + 1) for j in range(v.shape[1])))
    return False


@pytest.fixture()
def sans_pickle(monkeypatch):
    """Tout appel à pickle ou joblib pendant le décodage fait échouer le test (capteur en plus du témoin)."""

    def interdit(*_a, **_k):
        raise AssertionError("le décodeur a appelé un mécanisme de désérialisation qui exécute du code")

    monkeypatch.setattr(pickle, "loads", interdit)
    monkeypatch.setattr(pickle, "load", interdit)
    monkeypatch.setattr(pickle, "Unpickler", interdit)
    try:
        import joblib
        monkeypatch.setattr(joblib, "load", interdit)
    except ImportError:  # joblib absent : rien à surveiller
        pass


def decoder_ou_refus(ech, donnee):
    """Décode ; rend la valeur, ou None si le décodeur a refusé. Toute autre exception fait échouer le test."""
    try:
        valeur = ech.decoder(donnee)
    except ech.RefusEchange:
        return None
    assert types_permis(valeur), f"le décodeur rend un {type(valeur).__name__}, hors de la liste fermée"
    return valeur


def chemins(x, prefixe=()):
    """Chemins de tous les nœuds d'une structure JSON (clés de dict, rangs de liste)."""
    yield prefixe
    if isinstance(x, dict):
        for k, v in x.items():
            yield from chemins(v, prefixe + (k,))
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from chemins(v, prefixe + (i,))


def remplacer(x, chemin, nouveau):
    if not chemin:
        return nouveau
    copie = copy.deepcopy(x)
    parent = copie
    for cle in chemin[:-1]:
        parent = parent[cle]
    parent[chemin[-1]] = nouveau
    return copie


def supprimer(x, chemin):
    copie = copy.deepcopy(x)
    parent = copie
    for cle in chemin[:-1]:
        parent = parent[cle]
    del parent[chemin[-1]]
    return copie


ECHANTILLON_ALTERE = ["dict", "dict_cles_melangees", "np_float64", "array_2d", "array_texte", "index_texte", "series_texte_manquant",
                      "series_categorie", "dataframe"]
REMPLACANTS = [None, -1, 10**12, 1.5, "x", "object", "O", "|O", [], {}, [10**12, 10**12], "tableau"]


@pytest.mark.parametrize("nom", ECHANTILLON_ALTERE)
def test_rsec12_donnee_alteree_refusee_proprement_ou_valeur_permise(ech, nom, sans_pickle):
    """Chaque nœud de l'encodage est supprimé ou remplacé (type faux, taille géante, dtype objet) : le décodeur
    lève `RefusEchange` ou rend une valeur de la liste ; jamais une autre exception, jamais d'allocation géante."""
    base = ech.encoder(VALEURS_PERMISES[nom])
    for chemin in list(chemins(base)):
        for nouveau in REMPLACANTS:
            decoder_ou_refus(ech, remplacer(base, chemin, nouveau))
        if chemin:
            decoder_ou_refus(ech, supprimer(base, chemin))


@pytest.mark.parametrize("nom", ECHANTILLON_ALTERE)
def test_rsec12_charge_pickle_glissee_dans_l_encodage_jamais_executee(ech, nom, tmp_path, sans_pickle):
    """M-11 : un noyau hostile met un pickle piégé à la place de chaque nœud de l'encodage : témoin absent."""
    temoin = tmp_path / "temoin.txt"
    base = ech.encoder(VALEURS_PERMISES[nom])
    for charge in charges_piegees(temoin):
        for chemin in list(chemins(base)):
            decoder_ou_refus(ech, remplacer(base, chemin, charge))
    assert not temoin.exists(), "code exécuté pendant le décodage"


@pytest.mark.parametrize("forge", ["charge_seule", "enveloppe_pickle", "array_objet", "dataframe_objet"])
def test_rsec12_enveloppes_forgees_jamais_executees(ech, forge, tmp_path, sans_pickle):
    temoin = tmp_path / "temoin.txt"
    for charge in charges_piegees(temoin):
        donnee = {
            "charge_seule": charge,
            "enveloppe_pickle": {"type": "pickle", "donnees": charge, "valeur": charge},
            "array_objet": {"type": "ndarray", "genre": "ndarray", "dtype": "object", "forme": [1], "shape": [1],
                            "donnees": charge, "octets": charge},
            "dataframe_objet": {"type": "DataFrame", "genre": "DataFrame", "colonnes": [
                {"nom": "m", "dtype": "object", "donnees": charge, "valeurs": charge}]},
        }[forge]
        decoder_ou_refus(ech, donnee)
    assert not temoin.exists(), "code exécuté pendant le décodage"


def noeud_different(a, b, chemin=()):
    """Plus petit nœud de la structure JSON `a` qui contient toutes ses différences avec `b` (None si égales).
    Les types comptent : `1`, `True` et `1.0` diffèrent."""
    if type(a) is not type(b):
        return chemin
    if isinstance(a, dict):
        if a.keys() != b.keys():
            return chemin
        enfants = [(k, a[k], b[k]) for k in a]
    elif isinstance(a, list):
        if len(a) != len(b):
            return chemin
        enfants = list(zip(range(len(a)), a, b))
    else:
        return None if a == b else chemin
    differents = [(k, x, y) for k, x, y in enfants if noeud_different(x, y) is not None]
    if not differents:
        return None
    if len(differents) > 1:
        return chemin
    k, x, y = differents[0]
    return noeud_different(x, y, chemin + (k,))


def lire(x, chemin):
    for cle in chemin:
        x = x[cle]
    return x


def forger_paires(ech, k1, k2):
    """Encodage forgé du dictionnaire {k1: "a", k2: "b"}, construit à partir des encodages du vrai encodeur sans
    supposer leur forme : la clé témoin du second couple est remplacée par l'encodage de `k2`. Si `k1 == k2` en
    Python (1, True, 1.0), aucun dictionnaire ne peut produire cet encodage : seul un noyau hostile l'envoie.
    Clés témoins entières : les trois dictionnaires comparés sont tous à clés non textuelles (même codage)."""
    temoin, premiere = 987654321, -55555
    base = ech.encoder({k1: "a", temoin: "b"})
    avec_k2 = ech.encoder({premiere: "a", k2: "b"})
    chemin = noeud_different(avec_k2, ech.encoder({premiere: "a", temoin: "b"}))
    assert chemin is not None
    return json.loads(json.dumps(remplacer(base, chemin, lire(avec_k2, chemin))))


def test_rno10_forge_de_paires_temoin_cles_distinctes_decodees(ech):
    """Témoin du mécanisme de forge du test suivant : avec deux clés distinctes, l'encodage forgé se décode bien
    en {k1: "a", k2: "b"}, types de clés gardés. Le refus du test suivant tient donc à la collision seule."""
    for k1, k2 in [(1, 2), (1, False), (1, 2.5), (True, 0.5), (3, "3")]:
        identiques({k1: "a", k2: "b"}, ech.decoder(forger_paires(ech, k1, k2)))


@pytest.mark.parametrize("k1,k2", [(1, True), (1, 1.0), (True, 1.0), (0, False), (1, 1), (2.5, 2.5), (False, False)],
                         ids=["1_True", "1_1.0", "True_1.0", "0_False", "1_1", "2.5_2.5", "False_False"])
def test_rno10_rsec12_paires_a_cles_confondues_refusees(ech, k1, k2):
    """Des paires forgées dont les clés se confondent en Python : `RefusEchange`, jamais une fusion silencieuse
    (le serveur relirait une autre valeur que celle que montre le noyau)."""
    forge = forger_paires(ech, k1, k2)  # hors du `raises` : un refus de l'encodeur ne doit pas passer pour le bon
    with pytest.raises(ech.RefusEchange):
        ech.decoder(forge)


def test_rsec12_imbrication_profonde_refusee_proprement(ech):
    """Une structure forgée aussi profonde que `json.loads` l'accepte ne fait pas déborder la pile du serveur :
    le décodeur la refuse (`RefusEchange`) ou la rend, sans `RecursionError`."""
    donnee: object = 1
    for _ in range(990):
        donnee = [donnee]
    try:
        ech.decoder(donnee)
    except ech.RefusEchange:
        pass
