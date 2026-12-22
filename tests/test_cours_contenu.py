"""T09 : intégrité des cours, du lexique et des sorties pré-calculées (docs/specs/cours.md, A-CO-01 à A-CO-04,
`R-SEC-14` c). Contrat des fichiers : docstring de `tests/outils_cours.py`.

Chaque test parcourt les 20 cours et rend la liste complète des défauts, pour que la rédaction se corrige en une
passe. Tests de fichiers seulement : aucun noyau, aucun serveur.
"""
from __future__ import annotations

import re

import pytest

from . import outils_cours as oc
from .outils_cours import (DOSSIER, FIGURES, IDS, LEXIQUE, SORTIES, SOUS_COMPETENCE, SOUS_INTRO, TITRES,
                           COMPETENCES_DU_THEME, analyser, blocs_interdits, empreinte, lire_cours, lire_lexique,
                           lire_sorties, mots, normaliser, phrases, png_minimal, puces, texte_lisible)


def _cours() -> tuple[list[oc.Cours], list[str]]:
    """Les cours lisibles et les défauts d'accès (fichier absent)."""
    cours, defauts = [], []
    for cid in IDS:
        try:
            cours.append(lire_cours(cid))
        except AssertionError as exc:
            defauts.append(str(exc))
    return cours, defauts


def _verdict(defauts: list[str]) -> None:
    assert not defauts, f"{len(defauts)} défaut(s) :\n- " + "\n- ".join(defauts[:80])


def _sections_de_competence(c: oc.Cours) -> list[oc.Section]:
    return [s for s in c.sections if s.ancre in COMPETENCES_DU_THEME[c.id]]


# ---------------------------------------------------------------------------
# Thèmes et structure (R-CO-01 à R-CO-06)
# ---------------------------------------------------------------------------
def test_rco01_table_des_themes_couvre_les_93_competences_sans_doublon():
    """R-CO-01 : la table des thèmes (recopiée de la spec) range chaque compétence de `competences.py` une fois.
    Garde-fou de la table elle-même : il est vert dès aujourd'hui, les autres tests s'appuient sur elle."""
    from mission_data.competences import COMPETENCES

    toutes = [c for cs in COMPETENCES_DU_THEME.values() for c in cs]
    assert len(toutes) == 93 == len(set(toutes))
    assert set(toutes) == set(COMPETENCES)


def test_aco01_vingt_cours_un_par_theme_et_rien_d_autre():
    """A-CO-01, R-CO-01 : exactement les 20 fichiers `<id>.md` (plus `lexique.md`), titre de niveau 1 = titre
    affiché de la table."""
    assert DOSSIER.is_dir(), "dossier mission_data/cours/ absent (R-CO-01)"
    presents = {p.name for p in DOSSIER.glob("*.md")}
    attendus = {f"{cid}.md" for cid in IDS} | {"lexique.md"}
    defauts = [f"fichier manquant : {n}" for n in sorted(attendus - presents)]
    defauts += [f"fichier en trop : {n}" for n in sorted(presents - attendus)]
    cours, _ = _cours()
    defauts += [f"{c.id} : titre « {c.titre} » au lieu de « {TITRES[c.id]} »"
                for c in cours if normaliser(c.titre or "") != normaliser(TITRES[c.id])]
    _verdict(defauts)


def test_aco01_sections_intro_competences_sources_avec_ancres():
    """A-CO-01, R-CO-04, R-CO-05, R-CO-03 : analyse sans défaut ; `intro` en premier, `sources` en dernier, une
    section par compétence du thème (ancre = identifiant), aucune autre ; aucune ancre en double."""
    cours, defauts = _cours()
    for c in cours:
        defauts += [f"{c.id} : {e}" for e in c.erreurs]
        ancres = [s.ancre for s in c.sections]
        if not ancres or ancres[0] != "intro":
            defauts.append(f"{c.id} : la première section n'est pas {{#intro}} ({ancres[:1]})")
        if not ancres or ancres[-1] != "sources" or normaliser(c.sections[-1].titre) != "Sources":
            defauts.append(f"{c.id} : la dernière section n'est pas « ## Sources {{#sources}} »")
        doublons = sorted({a for a in ancres if ancres.count(a) > 1})
        if doublons:
            defauts.append(f"{c.id} : ancres en double {doublons}")
        attendues = set(COMPETENCES_DU_THEME[c.id])
        milieu = set(ancres[1:-1])
        if milieu != attendues:
            defauts.append(f"{c.id} : sections de compétence manquantes {sorted(attendues - milieu)}, "
                           f"en trop {sorted(milieu - attendues)}")
    _verdict(defauts)


def test_rco04_ouverture_du_theme():
    """R-CO-04 : « De quoi parle ce cours » (2 à 4 phrases), « Ce que vous saurez faire » (une ligne par
    compétence), « À lire avant » (liens vers des thèmes plus tôt dans l'ordre ; au moins un sauf pour le premier
    thème) ; « Dans le jeu » n'est pas écrit dans le fichier (R-CO-09)."""
    cours, defauts = _cours()
    for c in cours:
        intro = c.section("intro")
        if intro is None:
            defauts.append(f"{c.id} : pas d'ouverture {{#intro}}")
            continue
        titres = [normaliser(s.titre) for s in intro.sous]
        if titres != SOUS_INTRO:
            defauts.append(f"{c.id}/intro : sous-titres {titres} au lieu de {SOUS_INTRO}")
            continue
        quoi, savoir, avant = intro.sous
        n = phrases("\n".join(quoi.lignes))
        if not 2 <= n <= 4:
            defauts.append(f"{c.id}/intro : « De quoi parle ce cours » en {n} phrase(s) (2 à 4)")
        n_comp = len(COMPETENCES_DU_THEME[c.id])
        if len(puces(savoir.lignes)) != n_comp:
            defauts.append(f"{c.id}/intro : « Ce que vous saurez faire » a {len(puces(savoir.lignes))} ligne(s) "
                           f"pour {n_comp} compétence(s)")
        rang = IDS.index(c.id)
        cibles = [m.group(2) for m in oc.LIEN.finditer("\n".join(avant.lignes))]
        if rang > 0 and not cibles:
            defauts.append(f"{c.id}/intro : « À lire avant » sans lien vers un thème prérequis")
        for cible in cibles:
            m = re.match(r"^#/cours/([a-z]+)(?:/[^/]+)?$", cible)
            if not m or m.group(1) not in IDS or IDS.index(m.group(1)) >= rang:
                defauts.append(f"{c.id}/intro : « À lire avant » pointe vers « {cible} », pas un thème plus tôt")
    _verdict(defauts)


def test_rco05_section_de_competence_en_quatre_temps():
    """R-CO-05 : sous-titres L'essentiel, En pratique, Le piège, À retenir, dans cet ordre et seuls ; L'essentiel
    sans code, 60 à 150 mots ; En pratique : 1 à 4 cellules puis « Comment lire ce résultat » ; Le piège rédigé ;
    À retenir : 1 à 3 puces ; 450 mots au plus hors code."""
    cours, defauts = _cours()
    for c in cours:
        for s in _sections_de_competence(c):
            ou = f"{c.id}/{s.ancre}"
            if s.chapeau:
                defauts.append(f"{ou} : texte entre le titre et « L'essentiel »")
            titres = [normaliser(x.titre) for x in s.sous]
            if titres != SOUS_COMPETENCE:
                defauts.append(f"{ou} : sous-titres {titres} au lieu de {SOUS_COMPETENCE}")
                continue
            essentiel, pratique, piege, retenir = s.sous
            texte_essentiel = "\n".join(essentiel.lignes)
            if essentiel.cellules or "`" in texte_essentiel:
                defauts.append(f"{ou} : « L'essentiel » contient du code")
            n = mots(texte_essentiel)
            if not 60 <= n <= 150:
                defauts.append(f"{ou} : « L'essentiel » fait {n} mots (60 à 150)")
            if not 1 <= len(pratique.cellules) <= 4:
                defauts.append(f"{ou} : « En pratique » a {len(pratique.cellules)} cellule(s) (1 à 4)")
            else:
                derniere = max(k for k, l in enumerate(pratique.lignes) if l.startswith("\x00"))
                apres = "\n".join(pratique.lignes[derniere + 1:])
                if "Comment lire ce résultat" not in normaliser(apres):
                    defauts.append(f"{ou} : pas de « Comment lire ce résultat » après la dernière cellule")
            if mots("\n".join(piege.lignes)) < 15:
                defauts.append(f"{ou} : « Le piège » n'est pas rédigé (moins de 15 mots)")
            if not 1 <= len(puces(retenir.lignes)) <= 3 or retenir.cellules:
                defauts.append(f"{ou} : « À retenir » a {len(puces(retenir.lignes))} puce(s) (1 à 3, sans code)")
            n = mots(s.texte())
            if n > 450:
                defauts.append(f"{ou} : {n} mots hors code (450 au plus)")
    _verdict(defauts)


def test_rco06_cellules_courtes_et_commentees():
    """R-CO-06 : une cellule fait 12 lignes au plus, n'est pas vide et porte au moins un commentaire."""
    cours, defauts = _cours()
    for c in cours:
        for cel in c.cellules:
            lignes = cel.code.split("\n")
            ou = f"{c.id}.md ligne {cel.ligne}"
            if not cel.code.strip():
                defauts.append(f"{ou} : cellule vide")
            if len(lignes) > 12:
                defauts.append(f"{ou} : cellule de {len(lignes)} lignes (12 au plus)")
            if not any(l.strip().startswith("#") for l in lignes):
                defauts.append(f"{ou} : cellule sans commentaire")
    _verdict(defauts)


def test_rco03_sources_adaptees_pour_mission_data():
    """R-CO-03 : « Sources » liste les fichiers utilisés (au moins une puce) et porte « adapté pour Mission Data »."""
    cours, defauts = _cours()
    for c in cours:
        s = c.section("sources")
        if s is None:
            defauts.append(f"{c.id} : pas de section Sources")
            continue
        texte = s.texte()
        if not puces(texte.split("\n")):
            defauts.append(f"{c.id} : Sources sans fichier listé")
        if "adapté pour mission data" not in texte.casefold():
            defauts.append(f"{c.id} : Sources sans la mention « adapté pour Mission Data »")
    _verdict(defauts)


# ---------------------------------------------------------------------------
# Sécurité du contenu (A-CO-01, R-CO-10, R-CO-14, R-CO-16, R-SEC-14)
# ---------------------------------------------------------------------------
CHEMIN = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]|[\\/]Users[\\/]|[\\/]home[\\/]|DevIA", re.IGNORECASE)
BALISE = re.compile(r"<\s*/?\s*[A-Za-z!][^>\n]*>")


def _prose(c: oc.Cours) -> str:
    """Tout le texte d'un cours hors cellules, code en ligne retiré."""
    lignes = [l for s in c.sections for l in [*s.chapeau, *(x for ss in s.sous for x in ss.lignes)]
              if not l.startswith("\x00")]
    lignes += [s.titre for s in c.sections] + [ss.titre for s in c.sections for ss in s.sous]
    return oc.CODE_EN_LIGNE.sub(" ", "\n".join(lignes))


def test_aco01_ni_html_ni_lien_externe_ni_chemin():
    """A-CO-01, `R-SEC-14`, R-CO-12 : aucune balise HTML dans le texte, aucune adresse `http(s)://` ni `www.`
    (cellules comprises), aucun chemin du poste (`C:`, `/Users`, `DevIA`) ; liens seulement vers un thème ou une
    section du jeu (`#/cours/<id>[/<ancre>]`, ancre existante)."""
    cours, defauts = _cours()
    ancres = {c.id: {s.ancre for s in c.sections} for c in cours}
    lexique_present = LEXIQUE.is_file()
    for c in cours:
        prose = _prose(c)
        for m in BALISE.finditer(prose):
            defauts.append(f"{c.id} : balise HTML « {m.group(0)} »")
        for m in re.finditer(r"https?://\S*|www\.\S*", c.source, re.IGNORECASE):
            defauts.append(f"{c.id} : adresse externe « {m.group(0)} »")
        for m in CHEMIN.finditer(c.source):
            defauts.append(f"{c.id} : chemin du poste « {c.source[max(0, m.start() - 10):m.end() + 10]} »")
        for m in oc.LIEN.finditer(prose):
            cible = m.group(2)
            v = re.match(r"^#/cours/([a-z]+)(?:/([^/]+))?$", cible)
            if not v:
                defauts.append(f"{c.id} : lien « {cible} » hors du jeu")
            elif v.group(1) == "lexique":
                if not lexique_present:
                    defauts.append(f"{c.id} : lien vers le lexique absent")
            elif v.group(1) not in ancres or (v.group(2) and v.group(2) not in ancres[v.group(1)]):
                defauts.append(f"{c.id} : lien « {cible} » vers un thème ou une section qui n'existe pas")
    _verdict(defauts)


def test_rco10_formules_sans_latex():
    """R-CO-10 : formules en texte Unicode, pas de LaTeX (`$$`, `\\frac`, `\\sum`…)."""
    cours, defauts = _cours()
    latex = re.compile(r"\$\$|\\(?:frac|sqrt|sum|hat|bar|mathrm|text|left|right|cdot|times|leq|geq|mu|sigma)\b")
    for c in cours:
        defauts += [f"{c.id} : LaTeX « {m.group(0)} »" for m in latex.finditer(_prose(c))]
    _verdict(defauts)


def test_aco01_images_locales_nommees_et_decrites():
    """A-CO-01, R-CO-14 : chaque image citée a un texte alternatif, un nom conforme à `^[a-z0-9][a-z0-9-]*\\.png$`
    et existe dans `mission_data/cours/figures/`."""
    cours, defauts = _cours()
    for c in cours:
        for m in oc.IMAGE.finditer(_prose(c)):
            alt, nom = m.group(1).strip(), m.group(2).strip()
            if not alt:
                defauts.append(f"{c.id} : image « {nom} » sans texte alternatif")
            if not oc.NOM_IMAGE.match(nom):
                defauts.append(f"{c.id} : nom d'image refusé « {nom} »")
            elif not (FIGURES / nom).is_file():
                defauts.append(f"{c.id} : image « {nom} » absente de figures/")
    _verdict(defauts)


def test_aco01_aucun_svg_sous_les_cours():
    """A-CO-01, R-CO-14 : aucun fichier `.svg` sous `mission_data/cours/` ; `figures/` ne contient que des PNG
    à nom conforme."""
    assert DOSSIER.is_dir(), "dossier mission_data/cours/ absent (R-CO-01)"
    defauts = [f"SVG : {p.relative_to(DOSSIER)}" for p in DOSSIER.rglob("*") if p.suffix.lower() == ".svg"]
    if FIGURES.is_dir():
        defauts += [f"figures/ : fichier refusé « {p.name} »" for p in FIGURES.iterdir()
                    if not (p.is_file() and oc.NOM_IMAGE.match(p.name))]
    _verdict(defauts)


def test_rsec14_controle_des_png_sur_des_images_forgees():
    """`R-SEC-14` c : le contrôle des blocs refuse `tEXt` autre que `Software`, `iTXt`, `zTXt`, `eXIf`, une
    signature ou un CRC faux. Test du contrôle lui-même (vert d'emblée), qui fonde le test suivant."""
    assert blocs_interdits(png_minimal()) == []
    assert blocs_interdits(png_minimal((b"tEXt", b"Software\x00Matplotlib"))) == []
    assert blocs_interdits(png_minimal((b"tEXt", b"Author\x00fef"))) == ["tEXt « Author »"]
    assert blocs_interdits(png_minimal((b"iTXt", b"Comment\x00\x00\x00\x00\x00C:/Users"))) == ["iTXt « Comment »"]
    assert blocs_interdits(png_minimal((b"zTXt", b"Title\x00\x00x"))) == ["zTXt « Title »"]
    assert blocs_interdits(png_minimal((b"eXIf", b"MM\x00*"))) == ["eXIf"]
    with pytest.raises(ValueError):
        blocs_interdits(b"GIF89a" + png_minimal()[8:])
    abime = bytearray(png_minimal())
    abime[-5] ^= 0xFF  # CRC du bloc IEND
    with pytest.raises(ValueError):
        blocs_interdits(bytes(abime))


def test_rsec14_png_des_cours_valides_sans_metadonnees():
    """A-CO-01, `R-SEC-14` c : chaque PNG de `figures/` et `sorties/` a une signature et des blocs valides, sans
    `tEXt`, `iTXt`, `zTXt` (hors `Software`) ni `eXIf`. Il faut au moins une image : les cours en montrent."""
    pngs = [p for d in (FIGURES, SORTIES) if d.is_dir() for p in d.rglob("*") if p.is_file() and p.suffix == ".png"]
    assert pngs, "aucun PNG dans mission_data/cours/figures/ ni sorties/ (R-CO-13, R-CO-14)"
    defauts = []
    for p in pngs:
        try:
            refus = blocs_interdits(p.read_bytes())
        except ValueError as exc:
            refus = [str(exc)]
        defauts += [f"{p.relative_to(DOSSIER)} : {r}" for r in refus]
    _verdict(defauts)


PROCESSUS = re.compile(r"\bsubprocess\b|\bos\s*\.\s*(?:system|popen|startfile|exec\w*|spawn\w*)\b|\bstartfile\b"
                       r"|\bmultiprocessing\b")
RESEAU = re.compile(r"\b(?:import|from)\s+(?:requests|urllib\w*|socket|http|ftplib|smtplib|httpx|aiohttp)\b"
                    r"|\burlopen\b")


def test_rco16_cellules_sans_processus_ni_reseau():
    """A-CO-01, R-CO-16, R-NO-09 : aucune cellule n'appelle `subprocess`, `os.system`, `os.startfile`,
    `multiprocessing`, ni une bibliothèque réseau (cellules illustratives comprises : elles sont copiables)."""
    cours, defauts = _cours()
    for c in cours:
        for cel in c.cellules:
            for motif, quoi in ((PROCESSUS, "lancement de programme"), (RESEAU, "accès réseau")):
                defauts += [f"{c.id}.md ligne {cel.ligne} : {quoi} « {m.group(0)} »" for m in motif.finditer(cel.code)]
    _verdict(defauts)


EXEMPLES = {"assurance.csv", "titanic.csv", "ventes.csv"}
LECTURE = re.compile(r"\b(?:read_csv|read_json|read_excel|read_parquet|load|open)\(\s*[rf]?[\"']([^\"']+)[\"']")
ECRITURE = re.compile(r"\b(?:to_csv|to_json|to_excel|to_parquet|dump|savefig)\(\s*(?:[^,()]+,\s*)?[rf]?[\"']([^\"']+)[\"']")


def test_rco12_cellules_lisent_les_exemples_du_jeu_ou_leurs_propres_fichiers():
    """R-CO-12, R-CO-16 : une cellule ne lit que `assurance.csv`, `titanic.csv`, `ventes.csv` (par leur nom seul)
    ou un fichier écrit plus haut dans le même cours ; écriture par chemin relatif sans remonter (`..`)."""
    cours, defauts = _cours()
    for c in cours:
        ecrits: set[str] = set()
        for cel in c.cellules:
            for m in LECTURE.finditer(cel.code):
                nom = m.group(1)
                if nom not in EXEMPLES and nom not in ecrits:
                    defauts.append(f"{c.id}.md ligne {cel.ligne} : lecture de « {nom} » (ni exemple, ni écrit avant)")
            for m in ECRITURE.finditer(cel.code):
                nom = m.group(1)
                if ".." in nom or nom.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", nom):
                    defauts.append(f"{c.id}.md ligne {cel.ligne} : écriture hors du dossier de travail « {nom} »")
                ecrits.add(nom)
    _verdict(defauts)


def test_rco09_dans_le_jeu_n_est_pas_ecrit_dans_les_cours():
    """R-CO-09 : le bloc « Dans le jeu » est calculé par le jeu, jamais écrit dans un fichier de cours."""
    cours, defauts = _cours()
    for c in cours:
        titres = [s.titre for s in c.sections] + [x.titre for s in c.sections for x in s.sous]
        defauts += [f"{c.id} : titre « {t} » écrit dans le fichier" for t in titres if "dans le jeu" in t.casefold()]
    _verdict(defauts)


# ---------------------------------------------------------------------------
# Lexique (A-CO-02, R-CO-07)
# ---------------------------------------------------------------------------
def test_aco02_chaque_terme_marque_existe_dans_le_lexique():
    """A-CO-02 : chaque `[[terme]]` (ou `[[terme|forme]]`) des cours et du lexique désigne une entrée du lexique."""
    lexique = lire_lexique()
    cours, defauts = _cours()
    for c in cours:
        for m in oc.MARQUE.finditer(_prose(c)):
            if m.group(1).strip().casefold() not in lexique:
                defauts.append(f"{c.id} : [[{m.group(1)}]] absent du lexique")
    for t in lexique.values():
        for m in oc.MARQUE.finditer(f"{t.definition}\n{t.analogie}"):
            if m.group(1).strip().casefold() not in lexique:
                defauts.append(f"lexique « {t.terme} » : [[{m.group(1)}]] absent du lexique")
    _verdict(defauts)


def test_aco02_premiere_occurrence_marquee_dans_chaque_section():
    """A-CO-02, R-CO-07 : dans chaque section (ouverture et compétences), un terme du lexique présent dans le texte
    est marqué à sa **première** occurrence, et une seule fois. Les titres et le code ne comptent pas."""
    lexique = lire_lexique()
    cours, defauts = _cours()
    for c in cours:
        for s in c.sections:
            if s.ancre == "sources":
                continue
            texte = oc.CODE_EN_LIGNE.sub(lambda m: " " * len(m.group(0)), s.texte())
            libre = oc.masquer_marques(texte)
            marques: dict[str, list[int]] = {}
            for m in oc.MARQUE.finditer(texte):
                marques.setdefault(m.group(1).strip().casefold(), []).append(m.start())
            for cle, t in lexique.items():
                ou = f"{c.id}/{s.ancre} : « {t.terme} »"
                pos = marques.get(cle, [])
                if len(pos) > 1:
                    defauts.append(f"{ou} marqué {len(pos)} fois (seulement la première occurrence)")
                libre_m = oc.motif_terme(t.terme).search(libre)
                if libre_m and (not pos or pos[0] > libre_m.start()):
                    defauts.append(f"{ou} employé sans être marqué à sa première occurrence")
    _verdict(defauts)


def test_aco02_definitions_du_lexique():
    """A-CO-02, R-CO-07 : définition en une ou deux phrases ; thème existant (`<id>` ou `<id>/<ancre>`) ; une
    définition (ou analogie) n'emploie un autre terme du lexique que marqué."""
    lexique = lire_lexique()
    assert lexique, "lexique vide"
    cours, defauts = _cours()
    ancres = {c.id: {s.ancre for s in c.sections} for c in cours}
    for cle, t in lexique.items():
        n = phrases(t.definition)
        if not 1 <= n <= 2:
            defauts.append(f"« {t.terme} » : définition en {n} phrase(s) (1 ou 2)")
        m = re.match(r"^([a-z]+)(?:/(\S+))?$", t.theme)
        if not m or m.group(1) not in IDS:
            defauts.append(f"« {t.terme} » : thème « {t.theme} » inconnu")
        elif m.group(2) and m.group(2) not in ancres.get(m.group(1), set()):
            defauts.append(f"« {t.terme} » : section « {t.theme} » inconnue")
        libre = oc.masquer_marques(f"{t.definition}\n{t.analogie}")
        for autre_cle, autre in lexique.items():
            if autre_cle != cle and oc.motif_terme(autre.terme).search(libre):
                defauts.append(f"« {t.terme} » : emploie « {autre.terme} » sans le marquer")
    _verdict(defauts)


# ---------------------------------------------------------------------------
# Sorties pré-calculées (A-CO-03, R-CO-11, R-CO-13)
# ---------------------------------------------------------------------------
def test_aco03_chaque_cellule_executable_a_sa_sortie_a_jour():
    """A-CO-03, R-CO-13 : `sorties/<id>.json` porte une entrée par cellule exécutable, dans l'ordre, dont
    l'empreinte est celle du code actuel ; une cellule modifiée sans régénération (sortie périmée) est un défaut.
    Les cellules illustratives n'ont pas de sortie (R-CO-11)."""
    cours, defauts = _cours()
    for c in cours:
        try:
            donnees = lire_sorties(c.id)
        except AssertionError as exc:
            defauts.append(str(exc))
            continue
        if donnees.get("cours") != c.id:
            defauts.append(f"{c.id} : sorties/{c.id}.json annonce le cours « {donnees.get('cours')} »")
        executables = [cel for cel in c.cellules if not cel.illustratif]
        entrees = donnees.get("cellules") or []
        if len(entrees) != len(executables):
            defauts.append(f"{c.id} : {len(entrees)} sortie(s) pour {len(executables)} cellule(s) exécutable(s)")
        for cel, e in zip(executables, entrees):
            if e.get("empreinte") != empreinte(cel.code):
                defauts.append(f"{c.id}.md ligne {cel.ligne} : sortie périmée (empreinte différente du code)")
    _verdict(defauts)


def _cles(valeur, chemin="") -> list[str]:
    """Chemins de toutes les clés `html` d'une valeur JSON (parcours sans récursion)."""
    trouvees, pile = [], [(valeur, chemin)]
    while pile:
        v, ch = pile.pop()
        if isinstance(v, dict):
            for k, x in v.items():
                if k == "html":
                    trouvees.append(f"{ch}.{k}")
                pile.append((x, f"{ch}.{k}"))
        elif isinstance(v, list):
            pile.extend((x, f"{ch}[{i}]") for i, x in enumerate(v))
    return trouvees


def test_aco03_sorties_sans_erreur_ni_html():
    """A-CO-03, `R-SEC-23` : aucune sortie enregistrée ne porte d'erreur (les 20 cours s'exécutent sans erreur) ni
    de HTML produit dans le noyau (clé `html`)."""
    defauts = []
    for cid in IDS:
        try:
            donnees = lire_sorties(cid)
        except AssertionError as exc:
            defauts.append(str(exc))
            continue
        for k, e in enumerate(donnees.get("cellules") or []):
            if e.get("erreur"):
                defauts.append(f"{cid} : cellule exécutable n° {k + 1} en erreur ({e['erreur'].get('type')})")
        defauts += [f"{cid} : clé HTML {ch}" for ch in _cles(donnees)]
    _verdict(defauts)


ADRESSE_OBJET = re.compile(r"<[\w.]+ object at 0x[0-9A-Fa-f]+>")
"""Représentation par défaut d'un objet Python (« <….ConfusionMatrixDisplay object at 0x…> »)."""


def test_rco05_aucune_adresse_memoire_d_objet_dans_les_sorties():
    """R-CO-05, R-CO-13 (revue Testo, relecture de T09) : une sortie ne montre jamais au lecteur la représentation
    par défaut d'un objet (nom de classe et adresse mémoire) : la cellule finit par une instruction qui ne rend rien
    (affectation, `plt.show()`) ou affiche une valeur lisible."""
    defauts = []
    for cid in IDS:
        try:
            donnees = lire_sorties(cid)
        except AssertionError as exc:
            defauts.append(str(exc))
            continue
        pile = [(donnees.get("cellules") or [], "")]
        while pile:
            v, ch = pile.pop()
            if isinstance(v, dict):
                pile.extend((x, f"{ch}.{k}") for k, x in v.items())
            elif isinstance(v, list):
                pile.extend((x, f"{ch}[{i}]") for i, x in enumerate(v))
            elif isinstance(v, str) and ADRESSE_OBJET.search(v):
                defauts.append(f"{cid} : sortie {ch} : « {ADRESSE_OBJET.search(v).group(0)} »")
    _verdict(defauts)


def test_aco03_figures_des_sorties_rangees_et_toutes_citees():
    """R-CO-13, `R-SEC-14` : les figures d'une sortie sont des noms conformes, présents dans `sorties/<id>/` ;
    chaque PNG de `sorties/<id>/` est cité ; `sorties/` ne contient que `<id>.json` et `<id>/` des 20 thèmes."""
    assert SORTIES.is_dir(), "dossier mission_data/cours/sorties/ absent (R-CO-13)"
    admis = {f"{cid}.json" for cid in IDS} | set(IDS)
    defauts = [f"sorties/ : « {p.name} » en trop" for p in SORTIES.iterdir() if p.name not in admis]
    for cid in IDS:
        try:
            donnees = lire_sorties(cid)
        except AssertionError as exc:
            defauts.append(str(exc))
            continue
        cites = set()
        for e in donnees.get("cellules") or []:
            for f in e.get("figures") or []:
                if not isinstance(f, str) or not oc.NOM_IMAGE.match(f):
                    defauts.append(f"{cid} : figure refusée {f!r}")
                    continue
                cites.add(f)
                if not (SORTIES / cid / f).is_file():
                    defauts.append(f"{cid} : figure « {f} » absente de sorties/{cid}/")
        dossier = SORTIES / cid
        if dossier.is_dir():
            defauts += [f"{cid} : « {p.name} » dans sorties/{cid}/ sans être cité" for p in dossier.iterdir()
                        if p.name not in cites]
    _verdict(defauts)


def test_aco03_au_plus_dix_pour_cent_de_cellules_illustratives():
    """A-CO-03, R-CO-11 : au plus 10 % de cellules illustratives par cours ; chaque cours a au moins une cellule
    exécutable par section de compétence (« En pratique » montre un résultat)."""
    cours, defauts = _cours()
    for c in cours:
        n = len(c.cellules)
        illustratives = sum(cel.illustratif for cel in c.cellules)
        if n and illustratives > 0.10 * n:
            defauts.append(f"{c.id} : {illustratives} cellule(s) illustrative(s) sur {n} (10 % au plus)")
        for s in _sections_de_competence(c):
            if s.cellules and all(cel.illustratif for cel in s.cellules):
                defauts.append(f"{c.id}/{s.ancre} : aucune cellule exécutable")
    _verdict(defauts)


DECIMAL_CITE = re.compile(r"(?:\b(plus|moins) de )?(?<![\w.,])(-?\d+),(\d+)(?!\w)")
NOMBRE_BRUT = re.compile(r"-?\d+(?:\.\d+)?(?:e[-+]?\d+)?")
DECIMAUX_NON_AFFICHES = {
    ("categorie", "clf.roc", "0,82"): "lu dans la légende de la figure (« AUC = 0.82 »), vérifié à la revue de T09",
    ("conclure", "metier.significatif", "0,05"): "seuil usuel de la valeur p, pas un résultat",
}
"""Décimaux cités sans être affichés en texte, chacun justifié : toute nouvelle entrée passe par Testo."""


def _nombres(valeur) -> list[float]:
    """Tous les nombres d'une valeur JSON de sortie (textes, segments, grilles de tableaux), parcours sans récursion."""
    trouves, pile = [], [valeur]
    while pile:
        v = pile.pop()
        if isinstance(v, dict):
            pile.extend(v.values())
        elif isinstance(v, list):
            pile.extend(v)
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            trouves.append(float(v))
        elif isinstance(v, str):
            trouves += [float(x) for x in NOMBRE_BRUT.findall(v.replace(",", "."))]
    return trouves


def test_rco05_decimaux_de_comment_lire_ce_resultat_affiches_par_les_sorties():
    """R-CO-05 (« Comment lire ce résultat » commente les chiffres affichés), R-CO-13 : chaque nombre **décimal**
    cité dans une ligne « Comment lire ce résultat » (« 0,80 ») est affiché par une sortie d'une cellule exécutable
    du cours qui la précède, à l'arrondi cité près, ou figure comme seuil dans le code du cours (`< 0.25`).

    Garde contre la dérive des textes quand les sorties sont régénérées. Portée limitée aux décimaux : les entiers
    des commentaires sont souvent arrondis à dessein (« environ 34 490 » pour 34 489), dérivés (« un peu plus de
    10 % ») ou lus sur une figure ; mesuré à la revue de T09 : 29 sur 148, tous légitimes. Une valeur lue sur une
    figure seulement n'est pas vérifiable : la cellule doit l'afficher aussi."""
    defauts = []
    for cid in IDS:
        c = oc.lire_cours(cid)
        try:
            entrees = lire_sorties(cid).get("cellules") or []
        except AssertionError as exc:
            defauts.append(str(exc))
            continue
        seuils = [float(x) for cel in c.cellules for x in NOMBRE_BRUT.findall(cel.code) if "." in x]
        affiches: list[float] = []
        rang = 0
        for s in c.sections:
            for sous in s.sous:
                for ligne in sous.lignes:
                    if ligne.startswith("\x00"):
                        if not s.cellules[int(ligne[1:])].illustratif:
                            if rang < len(entrees):
                                e = entrees[rang]
                                affiches += _nombres([e.get("sorties"), e.get("resultat")])
                            rang += 1
                        continue
                    if not ligne.startswith("Comment lire ce résultat"):
                        continue
                    for m in DECIMAL_CITE.finditer(oc.texte_lisible(ligne)):
                        borne, cite = m.group(1), f"{m.group(2)},{m.group(3)}"
                        v, n = float(f"{m.group(2)}.{m.group(3)}"), len(m.group(3))
                        pas, eps = 10 ** -n, 1e-9
                        # « plus de 0,99 » : une valeur affichée qui, tronquée au rang cité, vaut 0,99 (0,999).
                        if borne == "plus":
                            juste = [x for x in affiches if v - eps <= x < v + pas]
                        elif borne == "moins":
                            juste = [x for x in affiches if v - pas < x <= v + eps]
                        else:
                            juste = [x for x in affiches if abs(x - v) <= pas / 2 + eps]
                        if not juste and v not in seuils and (cid, s.ancre, cite) not in DECIMAUX_NON_AFFICHES:
                            defauts.append(f"{cid}/{s.ancre} : « {m.group(0)} » n'est affiché par aucune sortie "
                                           f"qui précède (ni seuil du code)")
    _verdict(defauts)


# ---------------------------------------------------------------------------
# Retraits (A-CO-04, R-CO-30)
# ---------------------------------------------------------------------------
INTERDITS = ("DevIA", "MISSION_DATA_COURS", "startfile", "xdg-open", "chemin_cours", "DOSSIER_ML")
TEXTES_RETIRES = ("ouvert dans votre application", "notebook de cours ouvert")


def test_aco04_plus_aucun_acces_aux_notebooks_hors_du_jeu():
    """A-CO-04, R-CO-30, `R-SEC-14` a : `DevIA`, `MISSION_DATA_COURS`, `startfile`, `xdg-open`, `chemin_cours`,
    `DOSSIER_ML` absents de `mission_data/` ; les textes « notebook ouvert… » retirés de l'interface.
    Exception : `preambule_noyau.py` remplace `os.startfile` dans le noyau pour le refuser (R-NO-09) ; c'est le
    contraire d'une ouverture, A-CO-04 ne le vise pas (signalé à Piloto)."""
    racine = DOSSIER.parent
    defauts = []
    for p in racine.rglob("*"):
        if not p.is_file() or p.suffix not in (".py", ".js", ".html", ".css", ".md", ".json") or "vendor" in p.parts:
            continue
        texte = p.read_text(encoding="utf-8", errors="replace")
        for mot in INTERDITS:
            if mot == "startfile" and p.name == "preambule_noyau.py":
                continue
            if mot in texte:
                defauts.append(f"{p.relative_to(racine.parent)} : « {mot} »")
        if p.suffix in (".js", ".html"):
            defauts += [f"{p.relative_to(racine.parent)} : texte retiré « {t} »" for t in TEXTES_RETIRES
                        if t in texte.casefold()]
    _verdict(defauts)


def test_outils_cours_analyse_un_cours_au_gabarit():
    """Garde-fou de l'analyseur des tests (vert d'emblée) : le gabarit de la spec se lit sans défaut, et les défauts
    typiques (bloc d'une autre langue, titre sans ancre, texte hors section) sont relevés."""
    bon = ("# Réparer un fichier abîmé\n\n## Ouverture {#intro}\n### De quoi parle ce cours\nUn texte.\n"
           "## Repérer et traiter les cases vides {#pd.manquants}\n### En pratique\n```python\n# combien ?\n"
           "df.isna().sum()\n```\nComment lire ce résultat : […]\n```python illustratif\n# api\n```\n"
           "## Sources {#sources}\n- 002, adapté pour Mission Data\n")
    c = analyser("nettoyer", bon)
    assert c.erreurs == [] and [s.ancre for s in c.sections] == ["intro", "pd.manquants", "sources"]
    assert [(x.code, x.illustratif) for x in c.cellules] == [("# combien ?\ndf.isna().sum()", False), ("# api", True)]
    assert texte_lisible("une [[valeur manquante|valeurs manquantes]] et `df`") == "une valeurs manquantes et  "
    mauvais = analyser("x", "texte\n# T\n## Sans ancre\n```js\nx\n```\n")
    assert len(mauvais.erreurs) == 3, mauvais.erreurs
