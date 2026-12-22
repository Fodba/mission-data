"""T14 : aide « Ce que le bac à sable protège » et `README.md` (R-NO-13, R-SEC-26, A-NO-07, A-NO-08).

Contrat fixé par ces tests pour le code (Codo, T14). Ce qui n'est pas écrit ici est libre.

`mission_data.aide_bac` : seul module des textes T-1 à T-H de `docs/specs/noyau.md` (section « Textes de l'aide et du
`README.md` »), mise en forme comprise (gras, puces `- `, code entre accents graves).
- `TITRE = "Ce que le bac à sable protège"` ;
- `composer(*, windows, avec_users, fenetres_protegees, reseau) -> list[str]` : fonction pure, identifiants des blocs
  de la page d'aide dans l'ordre (composition de la spec) ; `reseau` : « bloque », « ouvert » ou None (aucune sonde
  depuis le lancement : T-RN) ; aucun autre paramètre (D-47 : plus d'option de lancement sans confinement) ;
- `markdown(ids) -> str` : texte des blocs `ids`, dans l'ordre ; T-F s'ajoute en dernière puce de T-2 et T-U en
  dernière puce de T-3, la puce précédente finissant alors par « ; » ;
- `blocs_en_service(reseau, *, windows=None) -> list[str]` : `composer` avec `avec_users` et
  `fenetres_protegees` lus dans les constantes qui construisent le jeton et le bureau (`bac_a_sable.SID_LECTURE_GENERALE`
  égal à Users, `bac_a_sable.BUREAU_PROPRE`), au moment de l'appel ; `windows=None` : `bac_a_sable.est_windows()` ;
- `markdown_readme() -> str` : la section « Ce que le bac à sable protège » du `README.md` (sans son titre) : T-1,
  T-2 (+ T-F), T-3 (+ T-U), la ligne « Selon le pare-feu du noyau : », T-RB, T-RO, T-C, T-H, mêmes constantes.

Le `README.md` reprend `markdown_readme()` mot pour mot et documente le script de pare-feu dans une section
« Pare-feu du noyau » (lancement en administrateur, retrait par `-Retirer`), celle que T-RO désigne.

Aucune sonde encore (aucun noyau démarré depuis le lancement) : T-RN, page seulement (décision de Piloto, spec à jour).
"""
from __future__ import annotations

import itertools
import re
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
SPEC = RACINE / "docs" / "specs" / "noyau.md"
README = RACINE / "README.md"
IDS = ("T-1", "T-2", "T-F", "T-3", "T-U", "T-RB", "T-RO", "T-RN", "T-C", "T-H")


def aide():
    from mission_data import aide_bac
    return aide_bac


def _fragments(texte: str) -> list[str]:
    """Passages entre guillemets « » de premier niveau (les guillemets imbriqués restent dans le passage)."""
    res, profondeur, courant = [], 0, []
    for c in texte:
        if c == "«":
            if profondeur:
                courant.append(c)
            profondeur += 1
        elif c == "»" and profondeur:
            profondeur -= 1
            if profondeur:
                courant.append(c)
            else:
                res.append("".join(courant).strip())
                courant = []
        elif profondeur:
            courant.append(c)
    return res


def textes_de_la_spec() -> dict[str, list[str]]:
    """Pour chaque bloc T-…, les passages cités dans la colonne « Texte » de la spec."""
    blocs = {}
    for ligne in SPEC.read_text(encoding="utf-8").splitlines():
        cellules = [c.strip() for c in ligne.strip().strip("|").split("|")]
        if len(cellules) == 3 and cellules[0] in IDS:
            blocs[cellules[0]] = _fragments(cellules[2])
    return blocs


def _normaliser(texte: str) -> str:
    """Fins de ligne sans espaces, lignes vides consécutives réduites à une, bords retirés."""
    lignes = []
    for l in texte.strip().splitlines():
        l = l.rstrip()
        if not (l == "" and lignes and lignes[-1] == ""):
            lignes.append(l)
    return "\n".join(lignes)


def section_readme(titre: str) -> str | None:
    """Corps de la section `## <titre>` (ou `### <titre>`) du README, jusqu'au titre suivant de même niveau ou plus."""
    lignes = README.read_text(encoding="utf-8").splitlines()
    for i, l in enumerate(lignes):
        m = re.match(r"^(#{2,3}) (.+?)\s*$", l)
        if m and m.group(2) == titre:
            niveau = len(m.group(1))
            fin = next((j for j in range(i + 1, len(lignes))
                        if re.match(r"^#{2,%d} " % niveau, lignes[j])), len(lignes))
            return "\n".join(lignes[i + 1:fin])
    return None


def puces(texte: str) -> list[str]:
    return [l for l in texte.splitlines() if l.startswith("- ")]


# ---------------------------------------------------------------------------
# Composition (fonction pure, A-NO-07)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("reglage, attendu", [
    (dict(windows=True, avec_users=True, fenetres_protegees=True, reseau="bloque"),
     ["T-1", "T-2", "T-F", "T-3", "T-U", "T-RB", "T-C"]),
    (dict(windows=True, avec_users=True, fenetres_protegees=True, reseau="ouvert"),
     ["T-1", "T-2", "T-F", "T-3", "T-U", "T-RO", "T-C"]),
    (dict(windows=True, avec_users=False, fenetres_protegees=False, reseau="ouvert"),
     ["T-1", "T-2", "T-3", "T-RO", "T-C"]),
    (dict(windows=True, avec_users=False, fenetres_protegees=True, reseau="bloque"),
     ["T-1", "T-2", "T-F", "T-3", "T-RB", "T-C"]),
    (dict(windows=True, avec_users=False, fenetres_protegees=True, reseau=None),
     ["T-1", "T-2", "T-F", "T-3", "T-RN", "T-C"]),
    (dict(windows=False, avec_users=True, fenetres_protegees=True, reseau="ouvert"), ["T-H", "T-C"]),
    (dict(windows=False, avec_users=True, fenetres_protegees=True, reseau=None), ["T-H", "T-C"]),
])
def test_rno13_composition_de_l_aide(reglage, attendu):
    """R-NO-13, composition de la spec : Windows confiné T-1, T-2 (+ T-F), T-3 (+ T-U), un seul bloc réseau (T-RB,
    T-RO, ou T-RN sans sonde), T-C ; hors Windows : T-H, T-C (R-NO-03, A-NO-03)."""
    assert aide().composer(**reglage) == attendu


def test_rno04_d47_composer_sans_reglage_de_confinement():
    """R-NO-04 (D-47) : aucun mode sans confinement ; la composition ne prend que la plateforme, le jeton, le bureau
    et la sonde, et `blocs_en_service` que la sonde et la plateforme."""
    import inspect
    A = aide()
    assert list(inspect.signature(A.composer).parameters) == ["windows", "avec_users", "fenetres_protegees", "reseau"]
    assert list(inspect.signature(A.blocs_en_service).parameters) == ["reseau", "windows"]


def test_ano07_jamais_t_rb_et_t_ro_ensemble():
    """A-NO-07 : quel que soit l'état, un seul bloc réseau (T-RB, T-RO ou T-RN ; aucun hors bac à sable) ; T-U si et
    seulement si le jeton contient Users ; T-F si et seulement si les fenêtres sont protégées."""
    for w, u, f, r in itertools.product((True, False), (True, False), (True, False), ("bloque", "ouvert", None)):
        ids = aide().composer(windows=w, avec_users=u, fenetres_protegees=f, reseau=r)
        reseau = [i for i in ids if i in ("T-RB", "T-RO", "T-RN")]
        assert len(reseau) == (1 if w else 0), ids
        assert ("T-U" in ids) == (w and u), ids
        assert ("T-F" in ids) == (w and f), ids
        assert ("T-RB" in ids) == (w and r == "bloque") and ("T-RO" in ids) == (w and r == "ouvert"), ids
        assert ("T-RN" in ids) == (w and r is None), ids
        assert ("T-H" in ids) == (not w), ids


def test_rno13_conditions_lues_dans_les_constantes_du_jeton_et_du_bureau(monkeypatch):
    """R-NO-13 : T-F et T-U suivent `BUREAU_PROPRE` et `SID_LECTURE_GENERALE` (jamais deux sources), dans la page
    comme dans le texte du `README.md`."""
    from mission_data import bac_a_sable as B
    A = aide()
    assert "T-F" in A.blocs_en_service("ouvert", windows=True) and "T-U" in A.blocs_en_service("ouvert", windows=True)
    t_f = textes_de_la_spec()["T-F"][0]
    t_u = textes_de_la_spec()["T-U"][0]
    assert t_f in A.markdown_readme() and t_u in A.markdown_readme()
    monkeypatch.setattr(B, "BUREAU_PROPRE", False)
    monkeypatch.setattr(B, "SID_LECTURE_GENERALE", B.SID_PAQUETS)
    assert "T-F" not in A.blocs_en_service("ouvert", windows=True)
    assert "T-U" not in A.blocs_en_service("ouvert", windows=True)
    assert t_f not in A.markdown_readme() and t_u not in A.markdown_readme()


# ---------------------------------------------------------------------------
# Textes : ceux de la spec, mot pour mot (R-NO-13 « exactement »)
# ---------------------------------------------------------------------------
def test_rno13_la_spec_cite_chaque_bloc():
    """Garde du test suivant : la lecture de la spec trouve les dix blocs et leurs passages."""
    blocs = textes_de_la_spec()
    assert set(blocs) == set(IDS), sorted(blocs)
    assert all(blocs[i] for i in IDS)


@pytest.mark.parametrize("ids, cite", [
    (["T-1"], "T-1"), (["T-2"], "T-2"), (["T-2", "T-F"], "T-F"), (["T-3"], "T-3"), (["T-3", "T-U"], "T-U"),
    (["T-RB"], "T-RB"), (["T-RO"], "T-RO"), (["T-RN"], "T-RN"), (["T-C"], "T-C"), (["T-H"], "T-H"),
])
def test_rno13_textes_mot_pour_mot_de_la_spec(ids, cite):
    """R-NO-13 : chaque passage cité par la spec pour le bloc se retrouve tel quel dans son texte."""
    texte = aide().markdown(ids)
    for passage in textes_de_la_spec()[cite]:
        assert passage in texte, f"{cite} : « {passage} » absent de :\n{texte}"


@pytest.mark.parametrize("ids", [["T-2", "T-F"], ["T-3", "T-U"]])
def test_rno13_puce_ajoutee_en_dernier_la_precedente_finit_par_point_virgule(ids):
    """T-F (dernière puce de T-2) et T-U (dernière puce de T-3) : la puce précédente finit par « ; », la dernière par
    un point ; sans ajout, la dernière puce du bloc finit par un point."""
    A = aide()
    avec = puces(A.markdown(ids))
    ajout = textes_de_la_spec()[ids[1]][0]
    assert ajout in avec[-1], avec
    assert avec[-1].endswith(".") and avec[-2].rstrip().endswith(";"), avec
    assert all(p.rstrip().endswith(";") for p in avec[:-1]), avec
    seul = puces(A.markdown(ids[:1]))
    assert seul[-1].endswith(".") and all(p.rstrip().endswith(";") for p in seul[:-1]), seul


# ---------------------------------------------------------------------------
# README.md
# ---------------------------------------------------------------------------
def test_rno13_readme_reprend_les_blocs_mot_pour_mot():
    """R-NO-13, A-NO-07 : la section « Ce que le bac à sable protège » du `README.md` est `markdown_readme()`."""
    section = section_readme("Ce que le bac à sable protège")
    assert section is not None, "section absente du README"
    assert _normaliser(section) == _normaliser(aide().markdown_readme())


def test_rno13_readme_ordre_t_rb_t_ro_t_c_t_h():
    """Composition du `README.md` : « Selon le pare-feu du noyau : », T-RB, T-RO, puis T-C et T-H (T-H manquait)."""
    section = section_readme("Ce que le bac à sable protège") or ""
    spec = textes_de_la_spec()
    reperes = ["Selon le pare-feu du noyau :", spec["T-RB"][0], spec["T-RO"][0], spec["T-C"][0], spec["T-H"][0]]
    positions = [section.find(r) for r in reperes]
    assert all(p >= 0 for p in positions), dict(zip(reperes, positions))
    assert positions == sorted(positions), dict(zip(reperes, positions))


def test_rsec27_2_readme_section_pare_feu_du_noyau():
    """R-NO-15, R-SEC-27 (2), T-RO : section « Pare-feu du noyau » : script `outils/pare-feu-noyau.ps1`, lancé une fois
    en administrateur, et son retrait (`-Retirer`)."""
    section = section_readme("Pare-feu du noyau")
    assert section is not None, "section « Pare-feu du noyau » absente du README (T-RO y renvoie)"
    assert "outils/pare-feu-noyau.ps1" in section or "outils\\pare-feu-noyau.ps1" in section
    assert "administrateur" in section
    assert "-Retirer" in section


# ---------------------------------------------------------------------------
# Mots interdits (R-SEC-26, A-NO-08)
# ---------------------------------------------------------------------------
INTERDITS_PARTOUT = ("isolé du système", "isolé du reste", "réseau coupé")
INTERDITS_PRES_DU_BAC = re.compile(r"totalement|sécuris[ée]", re.IGNORECASE)
SUJET_BAC = re.compile(r"bac à sable|noyau|réseau|isol|pare-feu|sandbox", re.IGNORECASE)


def _fichiers_a_lire():
    yield README
    for dossier in (RACINE / "mission_data" / "web", RACINE / "mission_data" / "cours"):
        if dossier.is_dir():
            for f in dossier.rglob("*"):
                if f.is_file() and "vendor" not in f.parts and f.suffix in {".html", ".js", ".css", ".md", ".json",
                                                                             ".ipynb", ".txt", ".py"}:
                    yield f


def test_rsec26_mots_interdits_absents():
    """R-SEC-26 : « isolé du système », « isolé du reste », « réseau coupé » nulle part ; « totalement » et
    « sécurisé » dans aucune phrase qui parle du bac à sable, du noyau ou du réseau (`README.md`, `mission_data/web/`,
    `mission_data/cours/`). Garde : vert dès l'écriture, il protège les textes que T14 ajoute."""
    fautes = []
    for f in _fichiers_a_lire():
        texte = f.read_text(encoding="utf-8", errors="replace")
        for mot in INTERDITS_PARTOUT:
            if mot.lower() in texte.lower():
                fautes.append(f"{f.relative_to(RACINE)} : « {mot} »")
        for phrase in re.split(r"[.!?\n]", texte):
            if SUJET_BAC.search(phrase) and INTERDITS_PRES_DU_BAC.search(phrase):
                fautes.append(f"{f.relative_to(RACINE)} : « {phrase.strip()[:120]} »")
    assert not fautes, "\n".join(fautes)
