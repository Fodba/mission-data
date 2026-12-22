"""Canal noyau → serveur : corrections de la revue Securo de T11 (60a1d5b), points 1 à 6, et variantes de M-NO-06.

Exigences : docs/securite/menaces.md (R-SEC-22, R-SEC-23), docs/specs/noyau.md (R-NO-10, R-NO-12, R-NO-18, M-NO-06,
M-NO-08, M-NO-09, M-NO-18, A-NO-12, A-NO-14, A-NO-16) ; revue Securo dans coordination/codo-1.md (21:58).

Contrat fixé par ces tests pour le code :
1. (R-SEC-23, bloquant) `Noyau.executer` reconstruit `sorties` et `erreur` selon un schéma fermé avant de les rendre :
   genres de sortie connus (`texte`, `ligne`, `avertissement`, `objet`) ; champs `ligne`, `nombre`, `internes`,
   `colonne` entiers (jamais booléens) ou `None` (`nombre` d'un avertissement : entier) ; textes (`contenu`,
   `categorie`, `message`, `code`, `titre`, `type`, `trace`, `texte`, `legende`) en `str` (ou `None`, sauf `contenu`) ;
   `segments` et `lignes` : listes de dictionnaires. Tout écart est remplacé ou retiré, ou rompt le protocole (M-NO-08).
   La page (`web/js/sorties.js`) passe chaque champ inséré dans le HTML par `esc()`, numéros de ligne compris.
2. (R-SEC-22) Une ligne du protocole qui contient un entier de plus de `noyau.CHIFFRES_MAX_ENTIER` (4 300) chiffres
   est refusée sans conversion (`json.loads(…, parse_int=…)`) : M-NO-08, noyau redémarré, serveur jamais figé.
3. (R-SEC-22) Avant décodage, le lecteur compte les conteneurs (`[`, `{`) et les séparateurs (`,`) de la ligne et la
   refuse au-delà de `Noyau.conteneurs_max_ligne` et `Noyau.separateurs_max_ligne`, copiés des constantes
   `noyau.CONTENEURS_MAX_LIGNE` (1 000 000) et `noyau.SEPARATEURS_MAX_LIGNE` (10 000 000) et lus à chaque démarrage,
   comme `taille_max_ligne`. La ligne est décodée par `json.loads` du module `noyau` (nom `json`, que les tests
   remplacent pour simuler un manque de mémoire) ; `MemoryError` = ligne refusée : M-NO-08, jamais « délai dépassé ».
4. (R-SEC-22) `echange.decoder` refuse une `RangeIndex` dont la **longueur** dépasse sa borne (10 000 000 proposé) :
   `RefusEchange`, sans rien allouer d'après la taille déclarée.
5. (R-SEC-22, R-NO-12, R-NO-18, M-NO-18) Figures :
   - `echange.figure_png` lève `echange.FigureTropGrande`, sous-classe de `RefusEchange`, pour une figure hors plafond :
     côté au-delà de `COTE_MAX_FIGURE` (8 000), surface au-delà de `SURFACE_MAX_FIGURE` (16 000 000 pixels), poids
     au-delà de `TAILLE_MAX_FIGURE` (5 Mo ; un texte trop long est refusé ainsi, sans décodage). Une figure invalide
     lève `RefusEchange` mais **jamais** `FigureTropGrande`. Constantes lues à chaque appel.
   - `Noyau.executer` : constantes `noyau.NOMBRE_MAX_FIGURES` (50) et `noyau.TAILLE_MAX_FIGURES` (50 Mo, octets PNG
     décodés), lues à chaque appel. `res["figures"]`, dans l'ordre de la cellule : figure gardée = son texte base64 ;
     figure invalide = `{"ecartee": True, "message": M-NO-09}` à sa place ; figure trop grande, 51ᵉ figure valide et
     suivantes, figure qui porterait le total au-delà du plafond et toutes les suivantes : retirées, puis, à la fin
     de la liste, une seule mention par variante `{"ecartee": True, "message": <M-NO-18>}` avec leur nombre. Les
     nombres du message viennent des constantes (Mo = octets / 2²⁰).
6. (R-SEC-23) Le nom de classe d'un refus (`refus`) est contrôlé comme la clé : un caractère non imprimable (saut de
   ligne, tabulation, contrôle bidirectionnel) rompt le protocole (M-NO-08) ou est retiré du nom affiché.
Variantes de M-NO-06 (A-NO-14) : textes exacts de docs/specs/noyau.md, variante seulement quand la valeur elle-même
est le tableau objet ou le dictionnaire fautif.

Contre-vérification Securo (1591942, coordination/piloto.md 23:15), points 7 et 8 :
7. (R-SEC-22, R-NO-12, M-NO-09, M-NO-18, majeur) Une figure invalide compte dans `NOMBRE_MAX_FIGURES` comme une figure
   gardée : sa marque M-NO-09 reste à sa place (R-NO-12) tant que le plafond n'est pas atteint ; au-delà, les figures
   suivantes, valides ou non, ne sont plus examinées (`echange.figure_png` n'est plus appelée) et sont comptées dans
   M-NO-18 « trop de figures ». `res["figures"]` a donc au plus `NOMBRE_MAX_FIGURES` + 2 entrées. Une cellule dont la
   réponse porte 200 000 figures non textuelles : réponse de l'API en moins de 2 s, de moins de 200 Ko, et l'API
   répond aux autres requêtes pendant ce temps (aucune attente d'une seconde).
8. (R-SEC-23, mineur, décision de Piloto : corrigé dans T11) Une description de valeur forgée (`resultat`, `valeur`
   d'une sortie `objet` : `lignes` qui n'est pas une liste, `forme` absente, éléments nuls…) ne fait jamais lever
   `rendreSorties` : la page affiche les autres sorties de la cellule, sans « undefined » ni « [object Object] ».
   Exigé de la page seule (elle ne compte pas sur le serveur seul, comme au point 1) et de bout en bout (API puis page).

Revue Testo de T11 (1591942) :
R1. (R-SEC-23, R-NO-12) Un flottant non fini (`NaN`, `Infinity`) forgé par le noyau dans `duree`, `resultat`, la
    `valeur` d'une sortie ou le résumé des variables n'atteint jamais la réponse : l'API répond 200 en JSON strict
    (Starlette refuse de sérialiser un flottant non fini : HTTP 500 en 1591942).
R2. (R-NO-10, A-NO-05) `s3.pipeline` et `s3.sauvegarde` laissent remonter `ObjetNonTransmis` (prédictions hors liste)
    comme les autres vérifications, au lieu d'un verdict d'échec qui compterait l'essai.
"""
from __future__ import annotations

import functools
import io
import json
import struct
import textwrap
import threading
import time
import zlib

import numpy as np
import pandas as pd
import pytest

import mission_data.echange as ech
import mission_data.noyau as N
from mission_data.noyau import ABSENT, ErreurNoyau, Noyau

from .test_figures import IEND, SIGNATURE, TEXTES_REFUSES, b64, bloc, png, png_de_taille
from .test_noyau_echange import M_NO_06, M_NO_08, creer_partie, ecrire_sur_le_protocole
from .test_page_jeton import jeu, navigateur, ouvrir  # noqa: F401  (fixtures du vrai navigateur)

PREAMBULE = "import pandas as pd\nimport numpy as np"
M_NO_09 = "Figure illisible : elle n'a pas été affichée."
M_NO_06_TABLEAU_OBJET = ("« {nom} » est un tableau NumPy de textes ou d'objets (ndarray (dtype object)) que le jeu ne "
                         "relit pas : convertissez-le en liste (`.tolist()`), par exemple "
                         "`reponse = df[\"ville\"].unique().tolist()`. Cet essai n'est pas compté.")
M_NO_06_CLE = ("Le dictionnaire « {nom} » a une clé que le jeu ne relit pas ({cle}). Utilisez des clés nombres ou "
               "textes, toutes distinctes (1, 1.0 et True comptent pour la même clé). Cet essai n'est pas compté.")
BALISE_ACTIVE = '<img src=x onerror="window.__actif=1">'


def m_no_18_trop(n: int, max_figures: int = 50, max_mo: int = 50) -> str:
    """M-NO-18, variante « trop de figures » (docs/specs/noyau.md)."""
    debut = "1 figure n'a pas été affichée" if n == 1 else f"{n} figures n'ont pas été affichées"
    return (f"{debut} : une cellule en affiche {max_figures} au plus, et {max_mo} Mo en tout. Tracez moins de figures "
            "par cellule, par exemple en répartissant votre boucle sur plusieurs cellules.")


def m_no_18_grande(n: int) -> str:
    """M-NO-18, variante « figure trop grande »."""
    exemple = "par exemple `plt.figure(figsize=(10, 6), dpi=100)`."
    if n == 1:
        return f"1 figure trop grande n'a pas été affichée. Réduisez sa taille ou sa résolution, {exemple}"
    return f"{n} figures trop grandes n'ont pas été affichées. Réduisez leur taille ou leur résolution, {exemple}"


def mention(texte: str) -> dict:
    return {"ecartee": True, "message": texte}


def nouveau(tmp_path, **reglages) -> Noyau:
    """Noyau démarré dans un dossier de travail temporaire, réglages d'instance posés avant le démarrage."""
    n = Noyau(PREAMBULE, dossier_travail=tmp_path / "travail")
    for nom, valeur in reglages.items():
        setattr(n, nom, valeur)
    n.demarrer()
    return n


@pytest.fixture()
def noyau_jetable(tmp_path):
    n = nouveau(tmp_path)
    yield n
    n.arreter()


@pytest.fixture(scope="module")
def noyau(tmp_path_factory):
    n = nouveau(tmp_path_factory.mktemp("noyau"))
    yield n
    n.arreter()


def remplacer_execution(champs: dict) -> str:
    """Code de cellule : le noyau devient hostile ; pour chaque cellule suivante, les champs `champs` de sa réponse
    à `exec` sont remplacés (réponse forgée, comme si elle était écrite sur `_PROTO`)."""
    return textwrap.dedent(f"""
        import sys as _sys, json as _json
        _w = _sys.modules['__main__']
        _vrai = _w.traiter
        _CHAMPS = {json.dumps(champs)!r}
        def _traiter(requete):
            reponse = _vrai(requete)
            if requete.get('op') == 'exec':
                reponse.update(_json.loads(_CHAMPS))
            return reponse
        _w.traiter = _traiter
    """)


def remplacer_lecture(reponse: dict) -> str:
    """Code de cellule : chaque lecture suivante (`get`, `eval`) reçoit `reponse` (l'`id` est ajouté par le noyau)."""
    return textwrap.dedent(f"""
        import sys as _sys, json as _json
        _w = _sys.modules['__main__']
        _vrai = _w.traiter
        _REPONSE = {json.dumps(reponse)!r}
        def _traiter(requete):
            if requete.get('op') in ('get', 'eval'):
                return _json.loads(_REPONSE)
            return _vrai(requete)
        _w.traiter = _traiter
    """)


def figures_du_fichier() -> str:
    """Code de cellule : pour chaque cellule suivante, les figures de la réponse sont celles de `figures.json` (dans
    le dossier de travail du noyau), textes base64 écrits par le test."""
    return textwrap.dedent("""
        import sys as _sys, json as _json
        _w = _sys.modules['__main__']
        _vrai = _w.traiter
        with open('figures.json', encoding='utf-8') as _f:
            _FIGURES = _json.load(_f)
        def _traiter(requete):
            reponse = _vrai(requete)
            if requete.get('op') == 'exec':
                reponse['figures'] = list(_FIGURES)
            return reponse
        _w.traiter = _traiter
    """)


def executer_avec_figures(n: Noyau, figures: list) -> dict:
    """Le noyau `n` renvoie `figures` pour la cellule suivante ; rend la réponse de cette cellule (texte et
    variable témoins vérifiés : rien de bloquant, noyau gardé)."""
    (n.dossier_travail / "figures.json").write_text(json.dumps(figures), encoding="utf-8")
    assert n.executer("v = 5\n" + figures_du_fichier())["ok"]
    res = n.executer("print('sortie gardée')")
    assert res["ok"] and res["erreur"] is None and not res.get("redemarre"), {k: res.get(k) for k in ("ok", "erreur")}
    assert "sortie gardée" in res["stdout"]
    assert n.obtenir("v") == 5, "noyau redémarré pour des figures écartées"
    return res


def resume(figures: list) -> list:
    return [f if isinstance(f, dict) else f"<{len(f)} car.>" for f in figures]


# ---------------------------------------------------------------------------
# Point 1 (bloquant, R-SEC-23) : sorties et erreur reconstruites par schéma fermé ; la page échappe tout
# ---------------------------------------------------------------------------
NUMERIQUES = {"ligne", "nombre", "internes", "colonne"}
TEXTES = {"contenu", "categorie", "message", "code", "titre", "type", "trace", "texte", "legende"}
GENRES_SORTIE = {"texte", "ligne", "avertissement", "objet"}


def _ecarts_champs(x, lieu: str) -> list[str]:
    """Champs numériques ou textes d'un type faux, à toute profondeur (hors `valeur` des objets, déjà reconstruite
    par `rendu.completer` et couverte par tests/test_noyau_echange.py)."""
    ecarts = []
    pile = [(x, lieu)]
    while pile:
        v, ou = pile.pop()
        if isinstance(v, dict):
            for k, w in v.items():
                if k == "valeur":
                    continue
                if k in NUMERIQUES and not (w is None or type(w) is int):
                    ecarts.append(f"{ou}.{k} = {w!r:.60}")
                elif k in TEXTES and not (w is None or type(w) is str):
                    ecarts.append(f"{ou}.{k} = {w!r:.60}")
                pile.append((w, f"{ou}.{k}"))
        elif isinstance(v, list):
            pile.extend((w, f"{ou}[{i}]") for i, w in enumerate(v))
    return ecarts


def ecarts_de_schema(res: dict) -> list[str]:
    """Écarts au schéma fermé de `sorties` et `erreur` (contrat, point 1)."""
    sorties = res.get("sorties")
    if type(sorties) is not list:
        return [f"sorties = {sorties!r:.60}"]
    ecarts = []
    for i, it in enumerate(sorties):
        if type(it) is not dict or it.get("type") not in GENRES_SORTIE:
            ecarts.append(f"sorties[{i}] de genre inconnu : {it!r:.60}")
            continue
        if it["type"] == "texte" and type(it.get("contenu")) is not str:
            ecarts.append(f"sorties[{i}].contenu = {it.get('contenu')!r:.60}")
        if it["type"] == "ligne" and not (type(it.get("segments")) is list
                                          and all(type(s) is dict for s in it["segments"])):
            ecarts.append(f"sorties[{i}].segments = {it.get('segments')!r:.60}")
        if it["type"] == "avertissement" and type(it.get("nombre")) is not int:
            ecarts.append(f"sorties[{i}].nombre = {it.get('nombre')!r:.60}")
        ecarts += _ecarts_champs(it, f"sorties[{i}]")
    erreur = res.get("erreur")
    if erreur is not None:
        if type(erreur) is not dict:
            return ecarts + [f"erreur = {erreur!r:.60}"]
        lignes = erreur.get("lignes", [])
        if not (type(lignes) is list and all(type(x) is dict for x in lignes)):
            ecarts.append(f"erreur.lignes = {lignes!r:.60}")
        ecarts += _ecarts_champs(erreur, "erreur")
    return ecarts


def test_temoin_schema_ferme_les_vraies_sorties_le_respectent(noyau):
    """Témoin du contrôle de schéma : les sorties réelles (texte, nombres, avertissement, objet, erreur avec pile,
    erreur de syntaxe) le respectent ; il ne refuse donc que des réponses forgées."""
    cellule = textwrap.dedent("""
        import warnings
        print('a', 1.5)
        print('texte')
        warnings.warn('attention')
        print(pd.DataFrame({'a': [1]}))
        def f():
            return 1 / 0
        f()
    """)
    res = noyau.executer(cellule)
    assert not res["ok"] and res["erreur"]["lignes"], res["erreur"]
    assert {it["type"] for it in res["sorties"]} == GENRES_SORTIE, res["sorties"]
    assert ecarts_de_schema(res) == []
    res = noyau.executer("x = (")
    assert not res["ok"] and ecarts_de_schema(res) == []


SORTIES_FORGEES = {
    "ok": False,
    "sorties": [
        {"type": "avertissement", "categorie": "UserWarning", "message": "avertissement forgé", "nombre": 1,
         "ligne": BALISE_ACTIVE, "technique": False},
        {"type": "texte", "contenu": 42},
        {"type": "ligne", "segments": "pas une liste"},
        {"type": "script", "contenu": BALISE_ACTIVE},
        {"type": "texte", "contenu": "texte gardé\n"},
    ],
    "erreur": {"type": "ValueError", "titre": "Erreur forgée", "message": "message forgé", "explication": None,
               "lignes": [{"ligne": BALISE_ACTIVE, "code": "x = 1", "colonne": None}], "objet": None,
               "suggestions": [], "colonnes": None, "df": None, "internes": "3" + BALISE_ACTIVE,
               "bibliotheque": None, "trace": "", "ligne": BALISE_ACTIVE},
}


def _rompu(res: dict) -> bool:
    return bool(res.get("redemarre")) and M_NO_08 in (res.get("erreur") or {}).get("message", "")


def test_rsec23_sorties_et_erreur_forgees_reconstruites_par_le_serveur(noyau_jetable):
    """Point 1 (a) : réponse forgée (numéro de ligne à balise active dans un avertissement et dans `erreur.lignes`,
    `contenu` non texte, segments qui ne sont pas une liste, genre inconnu) : le serveur ne la transmet pas telle
    quelle ; soit protocole rompu (M-NO-08), soit sorties et erreur conformes au schéma fermé."""
    assert noyau_jetable.executer(remplacer_execution(SORTIES_FORGEES))["ok"]
    res = noyau_jetable.executer("1 + 1")
    if _rompu(res):
        return
    assert ecarts_de_schema(res) == []
    assert BALISE_ACTIVE not in json.dumps(res, ensure_ascii=False), "balise forgée transmise dans un champ numérique"


RENDRE = """async (res) => {
    window.__actif = 0;
    const m = await import('/static/js/sorties.js');
    let r;
    try { r = m.rendreSorties(res); } catch (e) { return {exception: String(e)}; }
    const d = document.createElement('div');
    document.body.appendChild(d);
    d.innerHTML = r.html;
    await new Promise((ok) => setTimeout(ok, 300));
    const actifs = [...d.querySelectorAll('img, script, iframe, object, embed, [onerror], [onload]')]
        .map((e) => e.outerHTML.slice(0, 80));
    const texte = d.textContent;
    d.remove();
    return {exception: null, actifs, actif: window.__actif, texte};
}"""


def rendre_dans_la_page(jeu, navigateur, res: dict) -> dict:  # noqa: F811
    origine, _ = jeu
    page = navigateur.new_page()
    try:
        ouvrir(page, origine + "/")
        return page.evaluate(RENDRE, res)
    finally:
        page.close()


def test_rsec23_page_numeros_de_ligne_forges_affiches_en_texte(jeu, navigateur):  # noqa: F811
    """Point 1 (b), défense de la page seule (réponse qui ne passerait pas par le serveur) : numéros de ligne et
    nombre d'étapes internes à balise active → aucun nœud actif, page utilisable."""
    res = {"ok": False, "stdout": "", "resultat": None, "figures": [],
           "sorties": [SORTIES_FORGEES["sorties"][0], SORTIES_FORGEES["sorties"][4]],
           "erreur": SORTIES_FORGEES["erreur"]}
    rendu = rendre_dans_la_page(jeu, navigateur, res)
    assert rendu["exception"] is None, rendu["exception"]
    assert rendu["actifs"] == [] and rendu["actif"] == 0, rendu
    for attendu in ("avertissement forgé", "texte gardé", "message forgé"):
        assert attendu in rendu["texte"], (attendu, rendu["texte"][:300])


def test_rsec23_bout_a_bout_reponse_forgee_rendue_sans_noeud_actif(client, serveur, jeu, navigateur):  # noqa: F811
    """Point 1, test demandé par Securo : réponse forgée par le noyau, remise par l'API, rendue par la page :
    aucun nœud actif, aucune exception (page utilisable)."""
    p = creer_partie(serveur)
    url = f"/api/parties/{p.id}/executer"
    assert client.post(url, json={"code": remplacer_execution(SORTIES_FORGEES)}).json()["ok"]
    r = client.post(url, json={"code": "1 + 1"})
    assert r.status_code == 200, r.text
    rendu = rendre_dans_la_page(jeu, navigateur, r.json())
    assert rendu["exception"] is None, f"la page ne sait pas afficher la réponse remise par l'API : {rendu['exception']}"
    assert rendu["actifs"] == [] and rendu["actif"] == 0, rendu


# ---------------------------------------------------------------------------
# Point 2 (majeur, R-SEC-22) : entier géant refusé avant conversion
# ---------------------------------------------------------------------------
def pendant(action):
    """Exécute `action` en mesurant le plus long intervalle pendant lequel un autre fil n'a pas pu tourner."""
    arret = threading.Event()
    plus_long = [0.0]

    def battre():
        t = time.perf_counter()
        while not arret.is_set():
            time.sleep(0.01)
            maintenant = time.perf_counter()
            plus_long[0] = max(plus_long[0], maintenant - t)
            t = maintenant

    fil = threading.Thread(target=battre, daemon=True)
    fil.start()
    try:
        return action(), plus_long
    finally:
        arret.set()
        fil.join()


def test_rsec22_plafonds_de_ligne_avant_decodage_definis(tmp_path):
    assert N.CHIFFRES_MAX_ENTIER == 4300
    assert (N.CONTENEURS_MAX_LIGNE, N.SEPARATEURS_MAX_LIGNE) == (1_000_000, 10_000_000)
    n = Noyau(PREAMBULE, dossier_travail=tmp_path / "travail")
    assert (n.conteneurs_max_ligne, n.separateurs_max_ligne) == (N.CONTENEURS_MAX_LIGNE, N.SEPARATEURS_MAX_LIGNE)


def test_rsec22_entier_geant_refuse_vite_serveur_jamais_fige(tmp_path):
    """Point 2 : une ligne `{"x": <1 000 000 chiffres>}` (conversion quadratique sous Python 3.10.5) : M-NO-08 en
    moins de 2 s (hors redémarrage du noyau, mesuré), et le serveur n'est jamais figé (aucun fil bloqué 1 s)."""
    n = nouveau(tmp_path)
    try:
        debut = time.perf_counter()
        n.demarrer()
        redemarrage = time.perf_counter() - debut
        assert n.executer("v = 5")["ok"]
        ligne = '{"id": 0, "x": ' + "9" * 1_000_000 + "}"
        debut = time.perf_counter()
        res, plus_long = pendant(lambda: n.executer(ecrire_sur_le_protocole(ligne)))
        duree = time.perf_counter() - debut
        assert _rompu(res), {k: res.get(k) for k in ("ok", "erreur", "redemarre")}
        assert duree < 2 + redemarrage, f"{duree:.1f} s (redémarrage seul : {redemarrage:.1f} s)"
        assert plus_long[0] < 1, f"serveur figé {plus_long[0]:.1f} s"
        assert n.obtenir("v") is ABSENT, "noyau non redémarré"
    finally:
        n.arreter()


def test_rsec22_entier_au_plafond_relu(noyau):
    """Témoin : un entier de 4 300 chiffres passe (le refus ne vise que les entiers plus longs)."""
    assert noyau.executer("grand = 10 ** 4299")["ok"]
    assert noyau.obtenir("grand") == 10 ** 4299


# ---------------------------------------------------------------------------
# Point 3 (majeur, R-SEC-22) : conteneurs et séparateurs comptés avant décodage ; MemoryError = ligne refusée
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("motif, nombre", [("[]", 150_000), ("{}", 150_000), ("1e1", 300_000)],
                         ids=["listes_vides", "objets_vides", "flottants"])
def test_rsec22_ligne_trop_riche_en_conteneurs_ou_separateurs_refusee(tmp_path, monkeypatch, motif, nombre):
    """Point 3 : plafonds réduits (100 000 conteneurs, 200 000 séparateurs) ; une ligne qui les dépasse (objet JSON
    valide, que le serveur ignorerait sinon) : M-NO-08, serveur vivant, et la ligne n'est jamais passée à
    `json.loads` (qui aurait alloué ≈ 9 à 25 octets par octet reçu).

    Revue Testo : la mesure par `tracemalloc` de 955dbc8 comptait aussi les allocations des autres fils du processus
    de test (serveur du navigateur, noyaux des tests précédents) et échouait selon l'ordre des tests ; l'espion
    vérifie directement que la ligne est refusée avant décodage."""
    tailles = []

    class _JsonEspion:
        def loads(self, brut, *args, **kwargs):
            tailles.append(len(brut))
            return json.loads(brut, *args, **kwargs)

        def __getattr__(self, nom):
            return getattr(json, nom)

    n = nouveau(tmp_path, conteneurs_max_ligne=100_000, separateurs_max_ligne=200_000)
    try:
        assert n.executer("v = 5")["ok"]
        cellule = textwrap.dedent(f"""
            import sys as _sys
            _p = _sys.modules['__main__']._PROTO
            _p.write('{{"x": [' + ','.join([{motif!r}] * {nombre}) + ']}}\\n')
            _p.flush()
        """)
        taille = len(motif) * nombre + nombre + 8
        monkeypatch.setattr(N, "json", _JsonEspion())
        res = n.executer(cellule)
        monkeypatch.undo()
        assert tailles and max(tailles) < taille / 2, f"ligne de {taille} octets passée à json.loads : {max(tailles)}"
        assert _rompu(res), {k: res.get(k) for k in ("ok", "erreur", "redemarre")}
        assert n.executer("1 + 1")["ok"] and n.obtenir("v") is ABSENT, "noyau non redémarré"
    finally:
        n.arreter()


def test_rsec22_sous_les_plafonds_de_conteneurs_la_lecture_marche(tmp_path):
    """Témoin : avec les mêmes plafonds réduits, une liste de 50 000 nombres et une liste de listes sont relues."""
    n = nouveau(tmp_path, conteneurs_max_ligne=100_000, separateurs_max_ligne=200_000)
    try:
        assert n.executer("a = list(range(50_000))\nb = [[i] for i in range(20_000)]")["ok"]
        assert n.obtenir("a") == list(range(50_000))
        assert n.obtenir("b") == [[i] for i in range(20_000)]
    finally:
        n.arreter()


class _JsonSansMemoire:
    """Module `json` dont `loads` manque de mémoire sur une ligne marquée (simulation de `MemoryError`)."""

    def __init__(self, vrai):
        self._vrai = vrai

    def loads(self, brut, *args, **kwargs):
        if b"manque-de-memoire" in (brut if isinstance(brut, bytes) else brut.encode()):
            raise MemoryError
        return self._vrai.loads(brut, *args, **kwargs)

    def __getattr__(self, nom):
        return getattr(self._vrai, nom)


def test_rsec22_memoryerror_au_decodage_mno08_et_non_delai_depasse(tmp_path, monkeypatch):
    """Point 3 : `MemoryError` pendant le décodage d'une ligne : M-NO-08, noyau redémarré, serveur vivant ; jamais
    « délai dépassé » (le fil lecteur ne meurt pas en silence)."""
    n = nouveau(tmp_path)
    try:
        assert n.executer("v = 5")["ok"]
        monkeypatch.setattr(N, "json", _JsonSansMemoire(json))
        debut = time.perf_counter()
        res = n.executer(ecrire_sur_le_protocole('{"marque": "manque-de-memoire"}'), delai=10)
        duree = time.perf_counter() - debut
        assert "délai" not in res["erreur"]["message"], res["erreur"]["message"]
        assert _rompu(res), {k: res.get(k) for k in ("ok", "erreur", "redemarre")}
        assert duree < 9
        assert n.executer("1 + 1")["ok"] and n.obtenir("v") is ABSENT
    finally:
        n.arreter()


# ---------------------------------------------------------------------------
# Point 4 (mineur, R-SEC-22) : longueur de RangeIndex bornée
# ---------------------------------------------------------------------------
def _range_index(debut, fin, pas=1):
    return {"t": "RangeIndex", "nom": None, "debut": debut, "fin": fin, "pas": pas}


@pytest.mark.parametrize("donnee", [
    _range_index(0, 10 ** 12),
    _range_index(10 ** 12, 0, -1),
    {"t": "DataFrame", "index": _range_index(0, 10 ** 12), "colonnes": _range_index(0, 0), "v": []},
], ids=["index", "index_descendant", "dataframe_sans_colonne"])
def test_rsec22_range_index_trop_long_refuse(donnee):
    with pytest.raises(ech.RefusEchange):
        ech.decoder(donnee)


@pytest.mark.parametrize("valeur", [pd.RangeIndex(0, 1000), pd.RangeIndex(5, -100, -3),
                                    pd.RangeIndex(0, 10 ** 12, 10 ** 9)], ids=["simple", "descendant", "grand_pas"])
def test_temoin_range_index_de_longueur_raisonnable_relu(valeur):
    """La borne porte sur la longueur, pas sur l'étendue : un grand pas reste permis."""
    rendu = ech.decoder(json.loads(json.dumps(ech.encoder(valeur))))
    assert list(rendu) == list(valeur)


# ---------------------------------------------------------------------------
# Point 5 (mineur, R-SEC-22, R-NO-18, M-NO-18) : surface, nombre et poids des figures
# ---------------------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def png_gris(largeur: int, hauteur: int) -> bytes:
    """PNG valide en niveaux de gris, uni (compressé par morceaux : quelques dizaines de Ko même pour 8000 × 8000)."""
    c = zlib.compressobj(6)
    ligne = b"\x00" * (largeur + 1)
    donnees = b"".join(c.compress(ligne) for _ in range(hauteur)) + c.flush()
    return (SIGNATURE + bloc(b"IHDR", struct.pack(">IIBBBBB", largeur, hauteur, 8, 0, 0, 0, 0))
            + bloc(b"IDAT", donnees) + IEND)


def test_temoin_png_gris_valides():
    from PIL import Image

    for largeur, hauteur in ((8000, 8000), (4000, 4000), (11, 10)):
        octets = png_gris(largeur, hauteur)
        with Image.open(io.BytesIO(octets)) as image:
            image.verify()
        with Image.open(io.BytesIO(octets)) as image:
            assert image.size == (largeur, hauteur)
    assert len(png_gris(8000, 8000)) < 500_000


def test_rsec22_plafonds_de_figures_definis():
    assert (ech.COTE_MAX_FIGURE, ech.SURFACE_MAX_FIGURE, ech.TAILLE_MAX_FIGURE) == (8000, 16_000_000, 5 * 1024 * 1024)
    assert (N.NOMBRE_MAX_FIGURES, N.TAILLE_MAX_FIGURES) == (50, 50 * 1024 * 1024)
    assert issubclass(ech.FigureTropGrande, ech.RefusEchange)


def test_rsec22_surface_au_plafond_acceptee_au_dela_trop_grande():
    assert ech.figure_png(b64(png_gris(4000, 4000))) == png_gris(4000, 4000)
    for largeur, hauteur in ((4000, 4001), (8000, 8000)):
        with pytest.raises(ech.FigureTropGrande):
            ech.figure_png(b64(png_gris(largeur, hauteur)))


def test_rsec22_surface_lue_a_chaque_appel(monkeypatch):
    monkeypatch.setattr(ech, "SURFACE_MAX_FIGURE", 100)
    assert ech.figure_png(b64(png())) == png()
    with pytest.raises(ech.FigureTropGrande):
        ech.figure_png(b64(png_gris(11, 10)))


def test_rsec22_cote_et_poids_au_dela_trop_grande(monkeypatch):
    with pytest.raises(ech.FigureTropGrande):
        ech.figure_png(b64(png_gris(8001, 1)))
    monkeypatch.setattr(ech, "TAILLE_MAX_FIGURE", 5000)
    with pytest.raises(ech.FigureTropGrande):
        ech.figure_png(b64(png_de_taille(5001)))
    with pytest.raises(ech.FigureTropGrande):
        ech.figure_png("A" * 40_000)  # texte trop long : refusé sans décodage


@pytest.mark.parametrize("cas", sorted(TEXTES_REFUSES))
def test_rsec22_figure_invalide_jamais_trop_grande(cas):
    """R-NO-12 : une figure invalide relève de M-NO-09, jamais de M-NO-18."""
    with pytest.raises(ech.RefusEchange) as refus:
        ech.figure_png(TEXTES_REFUSES[cas]())
    assert not isinstance(refus.value, ech.FigureTropGrande), cas


def test_ano16_51_figures_50_affichees_puis_mention(noyau_jetable):
    """A-NO-16 : 51 petites figures : les 50 premières, dans l'ordre, puis M-NO-18 « trop de figures » avec 1."""
    figures = [b64(png(bytes([i]))) for i in range(51)]
    res = executer_avec_figures(noyau_jetable, figures)
    assert res["figures"] == figures[:50] + [mention(m_no_18_trop(1))], resume(res["figures"])[-3:]


def test_ano16_nombre_du_message_egal_a_la_constante_reglee(noyau_jetable, monkeypatch):
    monkeypatch.setattr(N, "NOMBRE_MAX_FIGURES", 3)
    figures = [b64(png(bytes([i]))) for i in range(5)]
    res = executer_avec_figures(noyau_jetable, figures)
    assert res["figures"] == figures[:3] + [mention(m_no_18_trop(2, max_figures=3))], resume(res["figures"])


def test_ano16_trop_grandes_ecartees_invalide_a_sa_place(noyau_jetable, monkeypatch):
    """A-NO-16 : PNG valide de 8000 × 8000 (surface) et figure au-delà du poids par figure : écartés, une seule
    mention « trop grande » avec 2 ; PNG au CRC faux : M-NO-09 à sa place ; 4000 × 4000 (au plafond) gardé."""
    monkeypatch.setattr(ech, "TAILLE_MAX_FIGURE", 200_000)
    bonne, carre = b64(png()), b64(png_gris(4000, 4000))
    figures = [bonne, b64(png_gris(8000, 8000)), TEXTES_REFUSES["crc_faux"](), b64(png_de_taille(200_001)), carre]
    res = executer_avec_figures(noyau_jetable, figures)
    assert res["figures"] == [bonne, mention(M_NO_09), carre, mention(m_no_18_grande(2))], resume(res["figures"])


def test_ano16_total_par_cellule_depasse_figure_fautive_et_suivantes_ecartees(noyau_jetable, monkeypatch):
    """A-NO-16 : total réduit à 1 Mo ; trois figures de 350 000 octets puis une petite : la troisième porterait le
    total au-delà, elle et la suivante (plus petite) sont écartées ; M-NO-18 « trop de figures » avec 2."""
    monkeypatch.setattr(N, "TAILLE_MAX_FIGURES", 1024 * 1024)
    figures = [b64(png_de_taille(350_000 + i)) for i in range(3)] + [b64(png(b"petite"))]
    res = executer_avec_figures(noyau_jetable, figures)
    assert res["figures"] == figures[:2] + [mention(m_no_18_trop(2, max_mo=1))], resume(res["figures"])


def test_ano16_les_deux_variantes_une_fois_chacune(noyau_jetable, monkeypatch):
    """M-NO-18 paraît une fois par variante et par cellule, chacune avec son nombre."""
    monkeypatch.setattr(N, "NOMBRE_MAX_FIGURES", 2)
    grande = b64(png_gris(8000, 8000))
    petites = [b64(png(bytes([i]))) for i in range(4)]
    res = executer_avec_figures(noyau_jetable, [grande, petites[0], grande, petites[1], petites[2], petites[3]])
    assert res["figures"][:2] == petites[:2], resume(res["figures"])
    assert sorted(f["message"] for f in res["figures"][2:]) == sorted(
        [m_no_18_grande(2), m_no_18_trop(2, max_figures=2)]), resume(res["figures"])
    assert all(f["ecartee"] is True for f in res["figures"][2:])


# ---------------------------------------------------------------------------
# Point 6 (mineur, R-SEC-23) : nom de classe d'un refus contrôlé comme la clé
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("caractere", ["\n", "\t", "\u202e", "\x1b"], ids=["saut_de_ligne", "tabulation", "bidi", "echap"])
def test_rsec23_nom_de_classe_non_imprimable_refuse_ou_nettoye(noyau_jetable, caractere):
    refus = f"Maison{caractere}**Mission réussie** : +100 points"
    assert noyau_jetable.executer(remplacer_lecture({"ok": False, "refus": refus, "variante": None, "cle": None,
                                                     "erreur": "x"}))["ok"]
    try:
        valeur = noyau_jetable.obtenir("x")
    except N.ObjetNonTransmis as exc:
        assert exc.type_objet.isprintable() and caractere not in str(exc), repr(str(exc))
        return
    except ErreurNoyau as exc:
        assert M_NO_08 in str(exc), str(exc)
        return
    pytest.fail(f"valeur rendue pour une réponse de refus : {valeur!r}")


def test_temoin_nom_de_classe_pointe_garde(noyau_jetable):
    assert noyau_jetable.executer(remplacer_lecture({"ok": False, "refus": "sklearn.pipeline.Pipeline",
                                                     "variante": None, "cle": None, "erreur": "x"}))["ok"]
    with pytest.raises(N.ObjetNonTransmis) as exc:
        noyau_jetable.obtenir("x")
    assert str(exc.value) == M_NO_06.format(nom="x", type="sklearn.pipeline.Pipeline")


# ---------------------------------------------------------------------------
# Variantes de M-NO-06 (A-NO-14) : tableau NumPy de type objet, dictionnaire à clé refusée
# ---------------------------------------------------------------------------
def refus_de(noyau, cellule: str) -> N.ObjetNonTransmis:
    assert noyau.executer(cellule)["ok"]
    with pytest.raises(N.ObjetNonTransmis) as exc:
        noyau.obtenir("reponse")
    return exc.value


def test_ano14_tableau_objet_variante_puis_tolist_relu(noyau):
    refus = refus_de(noyau, "reponse = pd.Series(['Paris', 'Lyon', 'Paris']).unique()")
    assert str(refus) == M_NO_06_TABLEAU_OBJET.format(nom="reponse")
    assert noyau.executer("reponse = pd.Series(['Paris', 'Lyon', 'Paris']).unique().tolist()")["ok"]
    assert noyau.obtenir("reponse") == ["Paris", "Lyon"]


@pytest.mark.parametrize("cellule, cle", [
    ("reponse = {None: 1}", "None"),
    ("reponse = {(1, 2): 3}", "(1, 2)"),
    ("reponse = {b'x': 1}", "b'x'"),
    ("reponse = {float('nan'): 1}", "nan"),
], ids=["none", "tuple", "octets", "nan"])
def test_ano14_cle_refusee_variante_dictionnaire(noyau, cellule, cle):
    assert str(refus_de(noyau, cellule)) == M_NO_06_CLE.format(nom="reponse", cle=cle)


def test_ano14_cle_objet_repr_sur_une_ligne_tronque_a_40(noyau):
    cellule = "class K:\n    def __repr__(self):\n        return 'K\\n' + 'x' * 80\nreponse = {K(): 1}"
    texte = str(refus_de(noyau, cellule))
    debut, fin = M_NO_06_CLE.split("{cle}")
    debut = debut.format(nom="reponse")
    assert texte.startswith(debut) and texte.endswith(fin), texte
    cle = texte[len(debut):-len(fin)]
    assert cle.startswith("K") and cle.isprintable() and len(cle) <= 40, repr(cle)


def test_ano14_refus_plus_profond_cas_general(noyau):
    """La variante ne vaut que si la valeur elle-même est fautive : une clé refusée dans une liste = cas général."""
    texte = str(refus_de(noyau, "reponse = [{(1, 2): 3}]"))
    debut, fin = M_NO_06.split("{type}")
    assert texte.startswith(debut.format(nom="reponse")) and texte.endswith(fin), texte


def test_ano14_soumission_tableau_objet_variante_essai_non_compte(client, serveur):
    """A-NO-14 + R-ER-15 : soumission d'un tableau NumPy de textes : variante « tableau objet », essai non compté."""
    p = creer_partie(serveur)
    base = f"/api/parties/{p.id}"
    assert client.get(f"{base}/missions/s1.types").status_code == 200
    assert client.post(f"{base}/executer", json={"code": "reponse = ['colonne_inexistante']"}).json()["ok"]
    premier = client.post(f"{base}/missions/s1.types/soumettre", json={}).json()
    assert premier["ok"] is False and premier["suivi"]["essais"] == 1
    cellule = "import numpy as np\nreponse = np.array(['Age', 'Fare'], dtype=object)"
    assert client.post(f"{base}/executer", json={"code": cellule}).json()["ok"]
    corps = client.post(f"{base}/missions/s1.types/soumettre", json={}).json()
    assert corps["ok"] is False
    assert corps["message"].strip() == M_NO_06_TABLEAU_OBJET.format(nom="reponse"), corps["message"]
    assert corps["suivi"]["essais"] == 1 and corps["suivi"]["statut"] == premier["suivi"]["statut"], corps["suivi"]


def test_ano14_tableau_numpy_non_objet_relu(noyau):
    """Témoin : un tableau NumPy de nombres reste relu (la variante ne vise que le type objet)."""
    assert noyau.executer("reponse = np.array([1.5, 2.5])")["ok"]
    assert noyau.obtenir("reponse").tolist() == [1.5, 2.5]
    assert isinstance(noyau.obtenir("reponse"), np.ndarray)


# ---------------------------------------------------------------------------
# Point 7 de la contre-vérification (majeur, R-SEC-22, R-NO-12) : figures invalides comptées et plafonnées
# ---------------------------------------------------------------------------
# Figures invalides de toutes sortes (non textuelles, texte vide, texte qui n'est pas du base64).
INVALIDES = [0, None, 1.5, True, [], {}, "", "pas du base64"]


def figures_non_textuelles(nombre: int) -> str:
    """Code de cellule : pour chaque cellule suivante, la réponse porte `nombre` figures `0` (deux octets chacune
    sur la ligne, aucun conteneur : la ligne passe les plafonds du point 3) ; scénario du point 7 de Securo."""
    return textwrap.dedent(f"""
        import sys as _sys
        _w = _sys.modules['__main__']
        _vrai = _w.traiter
        def _traiter(requete):
            reponse = _vrai(requete)
            if requete.get('op') == 'exec':
                reponse['figures'] = [0] * {nombre}
            return reponse
        _w.traiter = _traiter
    """)


def espionner_figure_png(monkeypatch) -> list:
    """Compte les appels à `echange.figure_png` (figures examinées par le serveur)."""
    vraie, appels = ech.figure_png, [0]

    def espion(figure):
        appels[0] += 1
        return vraie(figure)

    monkeypatch.setattr(ech, "figure_png", espion)
    return appels


def test_rsec22_mille_figures_invalides_bornees_et_suivantes_non_examinees(noyau_jetable, monkeypatch):
    """Point 7 : plafond réduit à 3 ; 1 000 figures invalides : au plus 3 + 2 entrées, toutes des mentions, dont au
    moins une M-NO-09 ; le serveur cesse d'examiner les figures une fois le plafond atteint."""
    monkeypatch.setattr(N, "NOMBRE_MAX_FIGURES", 3)
    appels = espionner_figure_png(monkeypatch)
    res = executer_avec_figures(noyau_jetable, INVALIDES * 125)
    figures = res["figures"]
    assert len(figures) <= 3 + 2, f"{len(figures)} entrées pour un plafond de 3 : {resume(figures)[:4]}…"
    assert all(type(f) is dict and f.get("ecartee") is True and type(f.get("message")) is str for f in figures)
    assert mention(M_NO_09) in figures, resume(figures)
    assert appels[0] <= 2 * 3 + 2, f"{appels[0]} figures examinées après le plafond de 3"


def test_rsec22_figures_invalides_comptees_comme_gardees_mno09_puis_mno18(noyau_jetable, monkeypatch):
    """Point 7, forme exacte (R-NO-12 : M-NO-09 à sa place ; M-NO-18 « trop de figures ») : plafond 3 ; une valide,
    deux invalides, puis 7 figures (valides et invalides) : les trois premières à leur place, puis une mention
    « trop de figures » avec 7. Une mention M-NO-09 unique avec son nombre demanderait un texte que la spécification
    n'a pas (M-NO-09 n'a pas de nombre)."""
    monkeypatch.setattr(N, "NOMBRE_MAX_FIGURES", 3)
    bonne = b64(png())
    suite = [b64(png(b"apres")), 0, "", b64(png(b"encore")), None, b64(png(b"fin")), 1.5]
    res = executer_avec_figures(noyau_jetable, [bonne, 0, "pas du base64"] + suite)
    attendu = [bonne, mention(M_NO_09), mention(M_NO_09), mention(m_no_18_trop(7, max_figures=3))]
    assert res["figures"] == attendu, resume(res["figures"])


def test_temoin_quelques_figures_invalides_sous_le_plafond_a_leur_place(noyau_jetable):
    """Témoin (R-NO-12) : sous le plafond, chaque figure invalide garde sa marque M-NO-09 à sa place."""
    bonne = b64(png())
    res = executer_avec_figures(noyau_jetable, [0, bonne, None, bonne])
    assert res["figures"] == [mention(M_NO_09), bonne, mention(M_NO_09), bonne], resume(res["figures"])


def test_rsec22_200000_figures_non_textuelles_reponse_bornee_rapide_api_vivante(client, serveur):
    """Point 7, test demandé par Securo : réponse forgée par `_PROTO` avec 200 000 figures non textuelles :
    `figures` a au plus `NOMBRE_MAX_FIGURES` + 2 entrées, la réponse arrive en moins de 2 s, pèse moins de 200 Ko,
    et l'API répond pendant ce temps (chaque requête concurrente en moins d'une seconde).

    Un premier `GET /api/parties` de chauffe précède la mesure (décision de Piloto, 2026-12-21) : le premier appel
    d'une partie neuve calcule ses missions jouables (`Partie.resume`, ~12 s), lenteur sans rapport avec les figures,
    suivie à part."""
    p = creer_partie(serveur)
    url = f"/api/parties/{p.id}/executer"
    assert client.post(url, json={"code": figures_non_textuelles(200_000)}).json()["ok"]
    assert client.get("/api/parties").status_code == 200  # chauffe : missions jouables calculées hors mesure
    resultat = {}

    def executer():
        debut = time.perf_counter()
        resultat["reponse"] = client.post(url, json={"code": "print('sortie gardée')"})
        resultat["duree"] = time.perf_counter() - debut

    fil = threading.Thread(target=executer, daemon=True)
    fil.start()
    attentes = []
    while fil.is_alive():
        debut = time.perf_counter()
        assert client.get("/api/parties").status_code == 200
        attentes.append(time.perf_counter() - debut)
        time.sleep(0.05)
    fil.join()
    r = resultat["reponse"]
    assert r.status_code == 200, r.text[:300]
    corps = r.json()
    assert corps["ok"] and "sortie gardée" in corps["stdout"], {k: corps.get(k) for k in ("ok", "erreur")}
    assert len(corps["figures"]) <= N.NOMBRE_MAX_FIGURES + 2, f"{len(corps['figures'])} entrées dans figures"
    assert resultat["duree"] < 2, f"réponse en {resultat['duree']:.1f} s"
    assert len(r.content) < 200_000, f"{len(r.content) / 1e6:.1f} Mo envoyés à la page"
    assert max(attentes, default=0) < 1, f"API figée {max(attentes):.1f} s pendant la cellule"


# ---------------------------------------------------------------------------
# Point 8 de la contre-vérification (mineur, R-SEC-23) : valeur forgée, page utilisable
# ---------------------------------------------------------------------------
# Descriptions de valeur forgées qui font lever `rendreValeur` (sorties.js) en 1591942.
VALEURS_FORGEES = {
    "dict_lignes_nombre": {"genre": "dict", "lignes": 5},
    "dict_ligne_nulle": {"genre": "dict", "lignes": [None]},
    "liste_elements_texte": {"genre": "liste", "type": "list", "elements": 5},
    "liste_element_nul": {"genre": "liste", "type": "list", "elements": [None]},
    "array_sans_forme": {"genre": "array", "dtype": "int64", "elements": []},
    "array_elements_nombre": {"genre": "array", "dtype": "int64", "forme": [2], "elements": 5},
    "tableau_forme_nombre": {"genre": "tableau", "sorte": "DataFrame", "forme": 5, "html": ""},
    "serie_sans_forme": {"genre": "tableau", "sorte": "Series", "forme": None, "html": ""},
}


def res_avec_valeur(valeur) -> dict:
    """Réponse d'exécution : texte, objet à la valeur forgée, texte ; même valeur en résultat de la cellule."""
    return {"ok": True, "stdout": "", "figures": [], "erreur": None, "resultat": valeur,
            "sorties": [{"type": "texte", "contenu": "avant la valeur\n"},
                        {"type": "objet", "legende": "", "valeur": valeur},
                        {"type": "texte", "contenu": "après la valeur\n"}]}


def assert_page_utilisable(rendu: dict) -> None:
    assert rendu["exception"] is None, f"la page ne sait pas afficher la cellule : {rendu['exception']}"
    assert rendu["actifs"] == [] and rendu["actif"] == 0, rendu
    for attendu in ("avant la valeur", "après la valeur"):
        assert attendu in rendu["texte"], (attendu, rendu["texte"][:300])
    for brut in ("undefined", "[object Object]"):
        assert brut not in rendu["texte"], (brut, rendu["texte"][:300])


@pytest.mark.parametrize("cas", sorted(VALEURS_FORGEES))
def test_rsec23_page_valeur_forgee_rendu_sobre_sans_exception(jeu, navigateur, cas):  # noqa: F811
    """Point 8, défense de la page seule : une valeur forgée ne fait pas lever `rendreSorties` ; les autres
    sorties de la cellule restent affichées."""
    assert_page_utilisable(rendre_dans_la_page(jeu, navigateur, res_avec_valeur(VALEURS_FORGEES[cas])))


def test_rsec23_bout_a_bout_valeur_forgee_page_utilisable(client, serveur, jeu, navigateur):  # noqa: F811
    """Point 8, test demandé par Securo : `valeur` forgée `{"genre": "dict", "lignes": 5}` (et les autres formes de
    `VALEURS_FORGEES`, en sorties et en résultat), remise par l'API, rendue par la page : page utilisable."""
    p = creer_partie(serveur)
    url = f"/api/parties/{p.id}/executer"
    forge = res_avec_valeur(VALEURS_FORGEES["dict_lignes_nombre"])
    forge["sorties"][1:1] = [{"type": "objet", "legende": "", "valeur": v} for v in VALEURS_FORGEES.values()]
    assert client.post(url, json={"code": remplacer_execution(forge)}).json()["ok"]
    r = client.post(url, json={"code": "1 + 1"})
    assert r.status_code == 200, r.text[:300]
    assert_page_utilisable(rendre_dans_la_page(jeu, navigateur, r.json()))


# ---------------------------------------------------------------------------
# Revue Testo de T11 (1591942) : flottant non fini forgé ; prédictions hors liste comptées comme un échec
# ---------------------------------------------------------------------------
def forger_reponse(op: str, instruction: str) -> str:
    """Code de cellule : pour chaque requête `op` suivante, `instruction` modifie la réponse (`reponse`) du noyau."""
    return textwrap.dedent(f"""
        import sys as _sys
        _w = _sys.modules['__main__']
        _vrai = _w.traiter
        def _traiter(requete):
            reponse = _vrai(requete)
            if requete.get('op') == {op!r}:
                {instruction}
            return reponse
        _w.traiter = _traiter
    """)


def json_strict(texte: str):
    """JSON tel que le lit `JSON.parse` du navigateur : `NaN`, `Infinity` et `-Infinity` refusés."""
    def refuser(constante):
        raise ValueError(f"constante hors JSON : {constante}")
    return json.loads(texte, parse_constant=refuser)


NOMBRE_INFINI = "{'genre': 'nombre', 'texte': '1', 'exact': '1', 'type': 'float', 'x': float('inf')}"
FORGES_NON_FINIES = {
    "duree": ("exec", "reponse['duree'] = float('nan')"),
    "resultat": ("exec", f"reponse['resultat'] = {NOMBRE_INFINI}"),
    "valeur": ("exec", "reponse['sorties'] = [{'type': 'objet', 'legende': '', 'valeur': {'genre': 'dict', "
                       f"'lignes': [{{'cle': 'a', 'valeur': {NOMBRE_INFINI}}}]}}}}]"),
    "variables": ("vars", "reponse['variables'] = [{'nom': 'x', 'type': 'float', 'forme': None, 'apercu': 'nan', "
                          "'v': float('nan')}]"),
}


@pytest.mark.parametrize("cas", sorted(FORGES_NON_FINIES))
def test_rsec23_flottant_non_fini_forge_api_repond_en_json_strict(client, serveur, cas):
    """R-SEC-23, R-NO-12 : le noyau écrit `NaN` ou `Infinity` (que `json.loads` du serveur accepte) dans `duree`,
    `resultat`, la `valeur` d'une sortie ou le résumé des variables : l'API répond 200 en JSON strict (jamais
    l'erreur « Out of range float values are not JSON compliant », HTTP 500 pour la page)."""
    op, instruction = FORGES_NON_FINIES[cas]
    p = creer_partie(serveur)
    base = f"/api/parties/{p.id}"
    assert client.post(f"{base}/executer", json={"code": forger_reponse(op, instruction)}).json()["ok"]
    try:
        r = (client.post(f"{base}/executer", json={"code": "1 + 1"}) if op == "exec"
             else client.get(f"{base}/variables"))
    except ValueError as exc:
        pytest.fail(f"erreur du serveur, HTTP 500 pour la page : {exc}")
    assert r.status_code == 200, r.text[:300]
    json_strict(r.text)


class _NoyauPredictionsHorsListe:
    """Noyau factice : le pipeline (ou le modèle rechargé) existe et est entraîné, mais ses prédictions sortent de la
    liste d'échange (`predict(...).tolist()` d'un estimateur qui rend des objets du joueur)."""

    def evaluer(self, expr, delai=120, **injections):
        if "predict(_X).tolist()" in expr:
            raise N.ObjetNonTransmis(expr, "Prediction")
        if "__name__" in expr:
            return "Pipeline"
        return True


@pytest.mark.parametrize("mid", ["s3.pipeline", "s3.sauvegarde"])
def test_rno10_predictions_hors_liste_essai_non_compte(tmp_path, mid):
    """R-NO-10, A-NO-05 : comme pour les autres vérifications (psi, controler, predire…), `ObjetNonTransmis` remonte
    jusqu'à `Partie.soumettre` (M-NO-06, essai non compté) ; il n'est pas pris pour un échec de prédiction, qui
    compterait l'essai alors que le message dit « Cet essai n'est pas compté »."""
    from types import SimpleNamespace

    from mission_data.missions import PAR_ID

    (tmp_path / "travail" / "modeles").mkdir(parents=True)
    (tmp_path / "travail" / "modeles" / "modele.joblib").write_bytes(b"factice")
    ctx = SimpleNamespace(dossier=tmp_path, decoupage=(None, None, None, None), regression=False)
    with pytest.raises(N.ObjetNonTransmis):
        verdict = PAR_ID[mid].verifier(ctx, _NoyauPredictionsHorsListe())
        pytest.fail(f"verdict rendu au lieu de M-NO-06 : {getattr(verdict, 'message', verdict)!r:.200}")
