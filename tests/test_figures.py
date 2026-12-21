"""Figures vérifiées par le serveur : base64 strict, PNG valide, taille bornée, M-NO-09 (R-SEC-22, ticket T11).

Exigences : docs/securite/menaces.md (R-SEC-22 et son test demandé « figure non PNG : écartée (M-NO-09) » ; M-22),
docs/specs/noyau.md (R-NO-12, M-NO-09), docs/specs/cours.md (R-CO-13 : figure PNG vérifiée dans l'outil des cours).

Contrat fixé par ces tests pour le code (T11) :
- `mission_data.echange.figure_png(texte) -> bytes` : rend les octets du PNG si, et seulement si :
  - `texte` est un `str` en base64 **strict** : alphabet standard (`A-Z a-z 0-9 + /`), remplissage `=` exact,
    aucun espace, saut de ligne ni préfixe (`data:`…) ;
  - les octets décodés ne dépassent pas `echange.TAILLE_MAX_FIGURE` (octets), **lu à chaque appel** (les tests
    l'abaissent) ; un texte trop long pour tenir sous ce plafond est refusé **avant** décodage ;
  - c'est un PNG bien formé : signature, premier bloc `IHDR` de 13 octets (largeur et hauteur non nulles), au moins
    un `IDAT`, dernier bloc `IEND`, **rien après**, chaque bloc entier et de CRC exact.
  Sinon `RefusEchange` (seule exception, comme `encoder` et `decoder`).
- `Noyau.executer` (côté serveur, donc aussi pour l'outil `outils/cours/generer.py`, qui doit s'en servir pour
  écrire `sorties/<id>/<cellule>.png`) vérifie chaque figure reçue du noyau. `res["figures"]` garde l'ordre : une
  figure valide reste son texte base64 inchangé ; une figure invalide devient exactement
  `{"ecartee": True, "message": M_NO_09}` à sa place ; une figure valide hors plafond est retirée et comptée dans
  M-NO-18 (révision T11 ter, contrat complet dans tests/test_canal_noyau.py). Rien de bloquant : `ok`, `erreur`,
  sorties et variables inchangés, pas de redémarrage du noyau.
- Page (`web/js/sorties.js`, `rendreSorties`) : une figure écartée s'affiche comme le texte M-NO-09 à sa place, sans
  image ; le nombre de figures rendu (`figures`) ne compte que les figures affichées.
"""
from __future__ import annotations

import base64
import importlib
import io
import json
import struct
import textwrap
import tracemalloc
import zlib

import pytest

from mission_data.noyau import Noyau

from .test_noyau_echange import creer_partie, textes
from .test_page_jeton import jeu, navigateur, ouvrir  # noqa: F401  (fixtures du vrai navigateur)

M_NO_09 = "Figure illisible : elle n'a pas été affichée."
ECARTEE = {"ecartee": True, "message": M_NO_09}
SIGNATURE = b"\x89PNG\r\n\x1a\n"
PREAMBULE = "import pandas as pd\nimport numpy as np\nimport matplotlib.pyplot as plt"


@pytest.fixture(scope="module")
def ech():
    """Module du format d'échange (contrat ci-dessus et dans tests/test_echange.py)."""
    return importlib.import_module("mission_data.echange")


# ---------------------------------------------------------------------------
# Fabrication de PNG (valides ou altérés), sans dépendre du code testé
# ---------------------------------------------------------------------------
def bloc(genre: bytes, donnees: bytes, crc: int | None = None) -> bytes:
    """Bloc PNG : longueur, type, données, CRC (exact sauf si `crc` est imposé)."""
    if crc is None:
        crc = zlib.crc32(genre + donnees) & 0xFFFFFFFF
    return struct.pack(">I", len(donnees)) + genre + donnees + struct.pack(">I", crc)


def ihdr(largeur: int = 2, hauteur: int = 2) -> bytes:
    return bloc(b"IHDR", struct.pack(">IIBBBBB", largeur, hauteur, 8, 2, 0, 0, 0))


def idat(largeur: int = 2, hauteur: int = 2) -> bytes:
    brut = b"".join(b"\x00" + b"\xff\x80\x00" * largeur for _ in range(hauteur))
    return bloc(b"IDAT", zlib.compress(brut))


IEND = bloc(b"IEND", b"")


def png(extra: bytes = b"") -> bytes:
    """PNG 2 × 2 valide ; `extra` va dans un bloc auxiliaire privé (`prVt`), permis par la norme."""
    return SIGNATURE + ihdr() + (bloc(b"prVt", extra) if extra else b"") + idat() + IEND


def png_de_taille(taille: int) -> bytes:
    """PNG valide d'exactement `taille` octets."""
    base = len(png(b"x"))
    assert taille >= base
    p = png(b"x" * (taille - base + 1))
    assert len(p) == taille
    return p


def b64(octets: bytes) -> str:
    return base64.b64encode(octets).decode("ascii")


def png_matplotlib(points: int = 200) -> bytes:
    """Vraie figure, rendue comme dans le noyau (Agg, 144 dpi)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    rng = np.random.default_rng(0)
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    axes[0].scatter(rng.normal(size=points), rng.normal(size=points), s=4, alpha=0.4)
    axes[1].hist(rng.normal(size=points), bins=40)
    tampon = io.BytesIO()
    fig.savefig(tampon, format="png", dpi=144, bbox_inches="tight", pad_inches=0.15, facecolor="white")
    plt.close(fig)
    return tampon.getvalue()


def test_temoin_les_png_fabriques_sont_valides():
    """Témoin des aides : Pillow lit et vérifie chaque PNG dit valide (sans quoi les refus ne prouveraient rien)."""
    from PIL import Image

    for octets in (png(), png(b"\xfb\xef\xff" * 10), png_de_taille(5000)):
        with Image.open(io.BytesIO(octets)) as image:
            image.verify()
        with Image.open(io.BytesIO(octets)) as image:
            assert image.size == (2, 2)
            image.load()


# ---------------------------------------------------------------------------
# R-SEC-22 : `figure_png`, la vérification seule
# ---------------------------------------------------------------------------
def test_rsec22_plafond_de_figure_defini(ech):
    assert isinstance(ech.TAILLE_MAX_FIGURE, int) and ech.TAILLE_MAX_FIGURE > 0


def test_rsec22_figure_valide_acceptee_octets_rendus(ech):
    p = png()
    assert ech.figure_png(b64(p)) == p


def test_rsec22_vraie_figure_matplotlib_acceptee_avec_le_plafond_par_defaut(ech):
    """Le plafond par défaut laisse passer une figure chargée (50 000 points, deux graphiques, 144 dpi)."""
    p = png_matplotlib(50_000)
    assert ech.figure_png(b64(p)) == p


def test_rsec22_taille_au_plafond_acceptee_au_dela_refusee(ech, monkeypatch):
    monkeypatch.setattr(ech, "TAILLE_MAX_FIGURE", 5000)
    assert ech.figure_png(b64(png_de_taille(5000))) == png_de_taille(5000)
    with pytest.raises(ech.RefusEchange):
        ech.figure_png(b64(png_de_taille(5001)))


def test_rsec22_texte_trop_long_refuse_sans_le_decoder(ech, monkeypatch):
    """Un texte base64 bien au-delà du plafond est refusé avant décodage : pic de mémoire très inférieur à sa taille."""
    plafond = 1_000_000
    monkeypatch.setattr(ech, "TAILLE_MAX_FIGURE", plafond)
    texte = "A" * 40_000_000  # base64 valide de 30 Mo
    tracemalloc.start()
    try:
        with pytest.raises(ech.RefusEchange):
            ech.figure_png(texte)
        _, pic = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert pic < 5 * plafond, f"{pic / 1e6:.0f} Mo alloués pour refuser un texte de 40 Mo (plafond 1 Mo)"


def _sans_remplissage() -> str:
    t = next(t for k in (1, 2, 3) if (t := b64(png(b"a" * k))).endswith("="))  # PNG qui a besoin de remplissage
    return t.rstrip("=")


def _alphabet_url() -> str:
    # octets qui donnent « ++// » en base64 une fois alignés sur 3 ; on décale jusqu'à l'alignement
    t = next(t for j in (0, 1, 2) if "+" in (t := b64(png(b"\0" * j + b"\xfb\xef\xff" * 10))) and "/" in t)
    return t.replace("+", "-").replace("/", "_")


def _crc_faux() -> bytes:
    p = png()
    i = p.index(b"IDAT") + 6  # un octet des données compressées
    return p[:i] + bytes([p[i] ^ 0xFF]) + p[i + 1:]


TEXTES_REFUSES = {
    # base64 non strict
    "vide": lambda: "",
    "injection_d_attribut": lambda: '" onerror="alert(1)',
    "sauts_de_ligne_mime": lambda: base64.encodebytes(png(b"z" * 100)).decode("ascii"),
    "espace_en_tete": lambda: " " + b64(png()),
    "prefixe_data": lambda: "data:image/png;base64," + b64(png()),
    "alphabet_url": _alphabet_url,
    "sans_remplissage": _sans_remplissage,
    "caractere_hors_alphabet": lambda: b64(png())[:-4] + "*" + b64(png())[-3:],
    # base64 strict, mais pas un PNG
    "svg": lambda: b64(b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>'),
    "html": lambda: b64(b"<script>alert(1)</script>"),
    "gif": lambda: b64(b"GIF89a\x01\x00\x01\x00\x00\x00\x00;"),
    "jpeg": lambda: b64(b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01"),
    "signature_seule": lambda: b64(SIGNATURE),
    # PNG mal formé
    "tronque_dans_idat": lambda: b64(png()[:len(SIGNATURE) + 25 + 10]),
    "sans_iend": lambda: b64(SIGNATURE + ihdr() + idat()),
    "crc_faux": lambda: b64(_crc_faux()),
    "polyglotte_html_apres_iend": lambda: b64(png() + b"<script>alert(1)</script>"),
    "premier_bloc_pas_ihdr": lambda: b64(SIGNATURE + idat() + ihdr() + IEND),
    "sans_idat": lambda: b64(SIGNATURE + ihdr() + IEND),
    "largeur_nulle": lambda: b64(SIGNATURE + ihdr(0, 2) + idat() + IEND),
    "longueur_de_bloc_forgee": lambda: b64(SIGNATURE + ihdr() + struct.pack(">I", 0x7FFFFFFF) + b"IDAT" + b"\0" * 8),
}


@pytest.mark.parametrize("cas", sorted(TEXTES_REFUSES))
def test_rsec22_figure_non_conforme_refusee(ech, cas):
    with pytest.raises(ech.RefusEchange):
        ech.figure_png(TEXTES_REFUSES[cas]())


@pytest.mark.parametrize("valeur", [None, 42, 1.5, True, b64(png()).encode("ascii"), [b64(png())], {"png": b64(png())}],
                         ids=["None", "int", "float", "bool", "bytes", "liste", "dict"])
def test_rsec22_figure_qui_n_est_pas_un_texte_refusee(ech, valeur):
    with pytest.raises(ech.RefusEchange):
        ech.figure_png(valeur)


# ---------------------------------------------------------------------------
# R-SEC-22, R-NO-12 : le serveur vérifie chaque figure reçue du noyau
# ---------------------------------------------------------------------------
def forger_figures(figures: list) -> str:
    """Code de cellule : le noyau devient hostile et remplace, pour chaque cellule suivante, ses figures par
    `figures` (M-22 : une « figure » qui n'est pas une image)."""
    return textwrap.dedent(f"""
        import sys as _sys, json as _json
        _w = _sys.modules['__main__']
        _vrai = _w.traiter
        _FIGURES = {json.dumps(figures)!r}
        def _traiter(requete):
            reponse = _vrai(requete)
            if requete.get('op') == 'exec':
                reponse['figures'] = _json.loads(_FIGURES)
            return reponse
        _w.traiter = _traiter
    """)


@pytest.fixture()
def noyau_jetable(tmp_path):
    n = Noyau(PREAMBULE, dossier_travail=tmp_path / "travail")
    n.demarrer()
    yield n
    n.arreter()


def test_rsec22_vraies_figures_du_noyau_transmises_et_valides(noyau_jetable, ech):
    """Non-régression : deux figures d'une cellule arrivent, chacune un PNG accepté par `figure_png`."""
    res = noyau_jetable.executer("plt.plot([1, 2, 3])\nplt.figure()\nplt.bar(['a', 'b'], [3, 1])")
    assert res["ok"], res["erreur"]
    assert len(res["figures"]) == 2
    for f in res["figures"]:
        assert isinstance(f, str) and ech.figure_png(f).startswith(SIGNATURE)


@pytest.mark.parametrize("cas", ["injection_d_attribut", "svg", "polyglotte_html_apres_iend", "crc_faux",
                                 "sauts_de_ligne_mime", "entier", "objet"])
def test_rsec22_figure_forgee_ecartee_a_sa_place_sans_blocage(noyau_jetable, cas):
    """Test demandé par R-SEC-22 : figure non PNG écartée (M-NO-09) à sa place ; les figures valides restent,
    inchangées ; la cellule n'est ni en erreur ni redémarrée."""
    mauvaise = {"entier": 42, "objet": {"src": "x"}}.get(cas) or TEXTES_REFUSES[cas]()
    bonne1, bonne2 = b64(png()), b64(png(b"deuxieme"))
    assert noyau_jetable.executer("v = 5\n" + forger_figures([bonne1, mauvaise, bonne2]))["ok"]
    res = noyau_jetable.executer("print('sortie gardée')")
    assert res["figures"] == [bonne1, ECARTEE, bonne2], res["figures"]
    assert res["ok"] and res["erreur"] is None and not res.get("redemarre"), res
    assert "sortie gardée" in res["stdout"]
    assert noyau_jetable.obtenir("v") == 5, "noyau redémarré pour une figure écartée"


def test_rsec22_figure_au_dela_du_plafond_ecartee_par_le_serveur(noyau_jetable, ech, monkeypatch):
    """Le plafond est appliqué côté serveur (le noyau, autre processus, n'est pas abaissé par ce test). Révision
    T11 ter (R-NO-12) : une figure valide hors plafond n'est pas « illisible » : M-NO-18 « trop grande », pas M-NO-09
    (détail et autres plafonds : tests/test_canal_noyau.py)."""
    monkeypatch.setattr(ech, "TAILLE_MAX_FIGURE", 2000)
    res = noyau_jetable.executer("plt.plot(np.random.default_rng(0).normal(size=500))")
    assert res["ok"], res["erreur"]
    trop_grande = ("1 figure trop grande n'a pas été affichée. Réduisez sa taille ou sa résolution, par exemple "
                   "`plt.figure(figsize=(10, 6), dpi=100)`.")
    assert res["figures"] == [{"ecartee": True, "message": trop_grande}], \
        [f if isinstance(f, dict) else f"<{len(f)} car.>" for f in res["figures"]]


def test_rsec22_api_aucune_figure_forgee_ne_parvient_a_la_page(client, serveur):
    """Bout à bout de l'API : la réponse remise à la page ne contient aucun morceau des figures forgées, et M-NO-09
    une fois par figure écartée."""
    injection = TEXTES_REFUSES["injection_d_attribut"]()
    polyglotte = TEXTES_REFUSES["polyglotte_html_apres_iend"]()
    bonne = b64(png())
    p = creer_partie(serveur)
    url = f"/api/parties/{p.id}/executer"
    assert client.post(url, json={"code": forger_figures([injection, bonne, polyglotte])}).json()["ok"]
    r = client.post(url, json={"code": "1 + 1"})
    assert r.status_code == 200, r.text
    corps = r.json()
    assert corps["figures"] == [ECARTEE, bonne, ECARTEE], corps["figures"]
    tous = list(textes(corps))
    queue = polyglotte[-40:]  # base64 de la fin du polyglotte, qui porte le <script> (le début est celui de `bonne`)
    assert queue not in bonne, "témoin : la queue du polyglotte ne figure pas dans la bonne figure"
    fautifs = [t for t in tous if "onerror" in t or queue in t or t in (injection, polyglotte)]
    assert not fautifs, f"figure forgée transmise à la page : {[t[:60] for t in fautifs]}"
    assert tous.count(M_NO_09) == 2


# ---------------------------------------------------------------------------
# M-NO-09 dans la page (vrai navigateur, comme tests/test_page_jeton.py)
# ---------------------------------------------------------------------------
def test_mno09_page_affiche_le_message_a_la_place_de_la_figure_ecartee(jeu, navigateur):  # noqa: F811
    origine, _ = jeu
    page = navigateur.new_page()
    try:
        ouvrir(page, origine + "/")
        rendu = page.evaluate("""async (res) => {
            const m = await import('/static/js/sorties.js');
            const r = m.rendreSorties(res);
            const d = document.createElement('div');
            d.innerHTML = r.html;
            return {figures: r.figures, html: r.html, texte: d.textContent,
                    images: [...d.querySelectorAll('img')].map((i) => i.getAttribute('src'))};
        }""", {"ok": True, "stdout": "", "sorties": [], "resultat": None, "erreur": None,
               "figures": [b64(png()), ECARTEE, b64(png(b"deuxieme"))]})
    finally:
        page.close()
    assert rendu["images"] == [f"data:image/png;base64,{b64(png())}", f"data:image/png;base64,{b64(png(b'deuxieme'))}"]
    assert M_NO_09 in rendu["texte"], rendu["texte"]
    assert "[object Object]" not in rendu["html"]
    assert rendu["figures"] == 2
    debut, milieu, fin = (rendu["html"].find(x) for x in (b64(png()), "Figure illisible", b64(png(b"deuxieme"))))
    assert debut < milieu < fin, "M-NO-09 n'est pas à la place de la figure écartée"
