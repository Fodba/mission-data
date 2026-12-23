"""Lecture des cours du jeu pour les tests de T09 (`docs/specs/cours.md`) : table des thèmes, analyse du Markdown
restreint, lexique, sorties pré-calculées, contrôle des PNG.

Contrat des fichiers fixé par ces tests (ADR-0002, R-CO-01 à R-CO-16) ; un point à changer passe par Piloto :
- `mission_data/cours/<id>.md`, un par thème de `THEMES`, dans l'ordre de la table :
  - 1re ligne non vide `# <titre affiché>` ; ensuite rien hors des sections ;
  - sections `## <titre> {#<ancre>}` : `intro` d'abord, une par compétence du thème (ancre = identifiant),
    `## Sources {#sources}` en dernier ; sous-titres `### …` (R-CO-04, R-CO-05) ;
  - cellules : bloc ```` ```python ```` (exécutable) ou ```` ```python illustratif ```` (R-CO-11) ; aucune autre
    langue de bloc ;
  - termes du lexique : `[[terme]]` ou `[[terme|forme affichée]]` (pluriel, élision) ; images `![alt](nom.png)`
    (fichier de `figures/`) ; liens internes seulement : `[texte](#/cours/<id>)` ou `(#/cours/<id>/<ancre>)`.
- `mission_data/cours/lexique.md` : `## <terme>` puis les lignes `Définition : …`, `Analogie : …` (facultative),
  `Thème : <id>` ou `Thème : <id>/<ancre>` (R-CO-07).
- `mission_data/cours/sorties/<id>.json` (R-CO-13) : `{"cours": "<id>", "cellules": [...]}`, une entrée par
  cellule **exécutable**, dans l'ordre du fichier : `empreinte` (= `empreinte(code)` ci-dessous) et les champs de
  la réponse du noyau (`sorties`, `resultat`, `figures`), sans `erreur` ; `figures` = noms de PNG rangés dans
  `sorties/<id>/`.
"""
from __future__ import annotations

import hashlib
import json
import re
import struct
import unicodedata
import zlib
from dataclasses import dataclass, field
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DOSSIER = RACINE / "mission_data" / "cours"
FIGURES = DOSSIER / "figures"
SORTIES = DOSSIER / "sorties"
LEXIQUE = DOSSIER / "lexique.md"

# Table de R-CO-01 (spec, recopiée ici pour que le test ne dépende pas du code qu'il contrôle).
THEMES = [
    ("mission", "Comprendre la demande du client", ["prep.roles"]),
    ("lire", "Ouvrir et parcourir un tableau", ["pd.lecture", "pd.apercu", "pd.selection"]),
    ("calculer", "Calculer sur des colonnes entières",
     ["np.tableaux", "np.masques", "np.vectorisation", "np.axes", "np.broadcasting", "np.algebre", "np.simulation"]),
    ("nettoyer", "Réparer un fichier abîmé", ["pd.manquants", "pd.doublons", "pd.types", "pd.textes"]),
    ("resumer", "Résumer, croiser, assembler", ["pd.groupby", "pd.pivot", "pd.fusion", "pd.export"]),
    ("decrire", "Décrire une colonne", ["eda.descriptif", "eda.aberrants", "eda.graph_univarie"]),
    ("liens", "Chercher des liens entre colonnes", ["eda.correlations", "eda.graph_bivarie"]),
    ("raconter", "Raconter ce que disent les données", ["eda.storytelling", "eda.constats", "metier.vulgarisation"]),
    ("preparer", "Préparer les données pour un modèle", ["prep.imputation", "prep.encodage", "prep.echelle", "prep.features"]),
    ("evaluer", "Juger un modèle honnêtement",
     ["prep.decoupage", "pipe.baseline", "pipe.surapprentissage", "pipe.cv", "pipe.fuite"]),
    ("nombre", "Prédire un nombre (régression)",
     ["reg.metriques", "reg.simple", "reg.multiple", "reg.coefficients", "reg.residus", "reg.regularisation",
      "reg.polynome", "reg.multicolinearite", "reg.hypotheses"]),
    ("categorie", "Prédire une catégorie (classification)",
     ["clf.logistique", "clf.metriques", "clf.confusion", "clf.arbres", "clf.desequilibre", "clf.roc"]),
    ("regler", "Assembler et régler un modèle",
     ["pipe.pipeline", "pipe.grille", "pipe.aleatoire", "pipe.selection", "pipe.importance"]),
    ("ensembles", "Faire travailler plusieurs modèles ensemble", ["ens.foret", "ens.boosting"]),
    ("conclure", "Conclure pour le client", ["metier.significatif", "metier.recommandation", "metier.limites"]),
    ("groupes", "Trouver des groupes", ["ns.kmeans", "ns.silhouette", "ns.cah", "ns.dbscan", "ns.segmentation"]),
    ("simplifier", "Simplifier et repérer l'inhabituel", ["ns.acp", "ns.tsne", "ns.anomalies"]),
    ("service", "Mettre un modèle en service et le surveiller",
     ["pipe.sauvegarde", "pipe.api", "pipe.suivi", "prod.qualite", "prod.ks", "prod.psi", "prod.prediction",
      "prod.tests", "prod.reentrainement", "prod.boucle"]),
    ("temps", "Prévoir dans le temps",
     ["ts.serie", "ts.decomposition", "ts.stationnarite", "ts.reference", "ts.arima", "ts.retards", "ts.validation"]),
    ("recommander", "Recommander",
     ["rc.matrice", "rc.metriques", "rc.popularite", "rc.collaboratif", "rc.contenu", "rc.factorisation", "rc.choix"]),
]
IDS = [t[0] for t in THEMES]
TITRES = {t[0]: t[1] for t in THEMES}
COMPETENCES_DU_THEME = {t[0]: t[2] for t in THEMES}
THEME_DE = {c: t[0] for t in THEMES for c in t[2]}

# R-CO-02 : les 6 étapes de la bibliothèque.
ETAPES = [
    ("Comprendre", ["mission"]),
    ("Explorer", ["lire", "calculer", "nettoyer", "resumer", "decrire", "liens", "raconter"]),
    ("Préparer", ["preparer"]),
    ("Modéliser", ["evaluer", "nombre", "categorie", "regler", "ensembles"]),
    ("Conclure", ["conclure"]),
    ("Aller plus loin", ["groupes", "simplifier", "service", "temps", "recommander"]),
]

SOUS_INTRO = ["De quoi parle ce cours", "Ce que vous saurez faire", "À lire avant"]
SOUS_COMPETENCE = ["L'essentiel", "En pratique", "Le piège", "À retenir"]
NOM_IMAGE = re.compile(r"^[a-z0-9][a-z0-9-]*\.png$")
"""Nom d'image admis (R-CO-14, `R-SEC-14`)."""

MARQUE = re.compile(r"\[\[([^\[\]|]+?)(?:\|([^\[\]]+?))?\]\]")
IMAGE = re.compile(r"!\[([^\]]*)\]\(([^)]*)\)")
LIEN = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)]*)\)")
CODE_EN_LIGNE = re.compile(r"`[^`\n]*`")
TITRE_SECTION = re.compile(r"^## (.+?) \{#([^}\s]+)\}\s*$")
OUVERTURE = re.compile(r"^```python( illustratif)?\s*$")

M_CO = {
    "01": "Ce cours n'est pas disponible. Les missions restent jouables.",
    "02": "Cours introuvable.",
    "03": "Code copié.",
    "05": "Exemple ajouté à la fin de votre carnet. Il travaille sur les données du cours : adaptez les noms de "
          "colonnes avant de l'exécuter.",
    "06": "Résultat de cet exemple indisponible.",
}


def m_co_04(texte: str) -> str:
    """M-CO-04 pour une recherche sans résultat."""
    return f"Aucune section ni aucun mot du lexique ne parle de « {texte} »."


def empreinte(code: str) -> str:
    """Empreinte d'une cellule (R-CO-13) : SHA-256 hexadécimal du code en UTF-8, lignes jointes par `\\n`, sans
    `\\r` ni saut de ligne final (le texte entre les deux clôtures du bloc)."""
    return hashlib.sha256(code.replace("\r", "").rstrip("\n").encode("utf-8")).hexdigest()


def normaliser(t: str) -> str:
    """Apostrophe droite, espaces simples : pour comparer des titres saisis à la main."""
    return re.sub(r"\s+", " ", t.replace("’", "'").replace("\u00a0", " ")).strip()


def sans_accents(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn").casefold()


@dataclass
class Cellule:
    code: str
    illustratif: bool
    ligne: int
    """Numéro de ligne de l'ouverture du bloc dans le fichier (1 = première)."""


@dataclass
class SousSection:
    titre: str
    lignes: list[str] = field(default_factory=list)
    """Lignes de texte, hors cellules ; une cellule y laisse la marque `\\x00<rang dans la section>`."""
    cellules: list[Cellule] = field(default_factory=list)


@dataclass
class Section:
    ancre: str
    titre: str
    chapeau: list[str] = field(default_factory=list)
    """Lignes non vides entre le titre de section et le premier `###`."""
    sous: list[SousSection] = field(default_factory=list)

    @property
    def cellules(self) -> list[Cellule]:
        return [c for s in self.sous for c in s.cellules]

    def sous_section(self, titre: str) -> SousSection | None:
        return next((s for s in self.sous if normaliser(s.titre) == normaliser(titre)), None)

    def texte(self) -> str:
        """Texte courant de la section (chapeau et sous-sections), sans cellules ni titres."""
        return "\n".join([*self.chapeau, *(l for s in self.sous for l in s.lignes if not l.startswith("\x00"))])


@dataclass
class Cours:
    id: str
    titre: str | None
    sections: list[Section]
    erreurs: list[str]
    """Défauts de structure relevés pendant l'analyse (bloc non fermé, titre sans ancre, texte hors section…)."""
    source: str

    @property
    def cellules(self) -> list[Cellule]:
        return [c for s in self.sections for c in s.cellules]

    def section(self, ancre: str) -> Section | None:
        return next((s for s in self.sections if s.ancre == ancre), None)


def analyser(cid: str, texte: str) -> Cours:
    """Analyse un cours en Markdown restreint selon le contrat du module."""
    lignes = texte.replace("\r", "").split("\n")
    titre = None
    sections: list[Section] = []
    erreurs: list[str] = []
    i = 0
    while i < len(lignes):
        l = lignes[i]
        n = i + 1
        if l.startswith("```"):
            m = OUVERTURE.match(l)
            bloc = []
            i += 1
            while i < len(lignes) and not re.match(r"^```\s*$", lignes[i]):
                bloc.append(lignes[i])
                i += 1
            if i >= len(lignes):
                erreurs.append(f"ligne {n} : bloc de code jamais fermé")
            i += 1
            if not m:
                erreurs.append(f"ligne {n} : bloc « {l} » : seuls ```python et ```python illustratif sont admis")
                continue
            if not sections or not sections[-1].sous:
                erreurs.append(f"ligne {n} : cellule hors d'une sous-section ###")
                continue
            cel = Cellule("\n".join(bloc), bool(m.group(1)), n)
            sous = sections[-1].sous[-1]
            sous.lignes.append(f"\x00{len(sections[-1].cellules)}")
            sous.cellules.append(cel)
            continue
        i += 1
        if l.startswith("# "):
            if titre is not None or sections:
                erreurs.append(f"ligne {n} : second titre de niveau 1")
            titre = l[2:].strip()
        elif l.startswith("## "):
            m = TITRE_SECTION.match(l)
            if not m:
                erreurs.append(f"ligne {n} : titre de section sans ancre {{#…}} : « {l} »")
                continue
            sections.append(Section(m.group(2), m.group(1).strip()))
        elif l.startswith("### "):
            if not sections:
                erreurs.append(f"ligne {n} : sous-titre hors section")
                continue
            sections[-1].sous.append(SousSection(l[4:].strip()))
        elif re.match(r"^#{4,} ", l):
            erreurs.append(f"ligne {n} : titre de niveau 4 ou plus")
        elif l.strip():
            if not sections:
                if titre is None:
                    erreurs.append(f"ligne {n} : texte avant le titre « # … »")
                else:
                    erreurs.append(f"ligne {n} : texte hors section")
            elif sections[-1].sous:
                sections[-1].sous[-1].lignes.append(l)
            else:
                sections[-1].chapeau.append(l)
    return Cours(cid, titre, sections, erreurs, texte)


def lire_cours(cid: str) -> Cours:
    chemin = DOSSIER / f"{cid}.md"
    assert chemin.is_file(), f"cours absent : mission_data/cours/{cid}.md (R-CO-01)"
    return analyser(cid, chemin.read_text(encoding="utf-8"))


def texte_lisible(t: str) -> str:
    """Texte tel qu'on le lit : termes marqués remplacés par leur forme affichée, liens par leur texte, code en
    ligne retiré, images par leur texte alternatif."""
    t = CODE_EN_LIGNE.sub(" ", t)
    t = IMAGE.sub(lambda m: m.group(1), t)
    t = LIEN.sub(lambda m: m.group(1), t)
    return MARQUE.sub(lambda m: m.group(2) or m.group(1), t)


def mots(t: str) -> int:
    """Nombre de mots d'un texte lisible (R-CO-05 : 60 à 150, 450 au plus)."""
    return len(re.findall(r"\w+(?:['’-]\w+)*", texte_lisible(t)))


def phrases(t: str) -> int:
    return len(re.findall(r"[.!?…](?=\s|$)", texte_lisible(t).strip()))


def puces(lignes: list[str]) -> list[str]:
    return [l for l in lignes if re.match(r"^\s*(?:[-*]|\d+\.) ", l)]


@dataclass
class Terme:
    terme: str
    definition: str
    analogie: str
    theme: str


def lire_lexique() -> dict[str, Terme]:
    """Lexique du joueur, clé = terme en minuscules. Une entrée mal formée lève `AssertionError`."""
    assert LEXIQUE.is_file(), "lexique absent : mission_data/cours/lexique.md (R-CO-07)"
    entrees: dict[str, Terme] = {}
    courant: dict | None = None

    def fermer():
        if courant is None:
            return
        nom = courant["terme"]
        assert courant.get("definition"), f"lexique : « {nom} » sans ligne « Définition : »"
        assert courant.get("theme"), f"lexique : « {nom} » sans ligne « Thème : »"
        cle = nom.casefold()
        assert cle not in entrees, f"lexique : « {nom} » défini deux fois"
        entrees[cle] = Terme(nom, courant["definition"], courant.get("analogie", ""), courant["theme"])

    for l in LEXIQUE.read_text(encoding="utf-8").replace("\r", "").split("\n"):
        if l.startswith("## "):
            fermer()
            courant = {"terme": l[3:].strip()}
        elif courant is not None:
            for etiquette, cle in (("Définition", "definition"), ("Analogie", "analogie"), ("Thème", "theme")):
                m = re.match(rf"^{etiquette}\s*:\s*(.+)$", l.strip())
                if m:
                    courant[cle] = m.group(1).strip()
    fermer()
    return entrees


def motif_terme(terme: str) -> re.Pattern:
    """Occurrence d'un terme comme mot entier, sans tenir compte de la casse."""
    return re.compile(rf"(?<!\w){re.escape(terme)}(?!\w)", re.IGNORECASE)


def masquer_marques(t: str) -> str:
    """Remplace chaque `[[…]]` par des espaces de même longueur (les positions restent comparables)."""
    return MARQUE.sub(lambda m: " " * len(m.group(0)), t)


def lire_sorties(cid: str) -> dict:
    chemin = SORTIES / f"{cid}.json"
    assert chemin.is_file(), f"sorties absentes : mission_data/cours/sorties/{cid}.json (R-CO-13)"
    return json.loads(chemin.read_text(encoding="utf-8"))


def blocs_png(donnees: bytes) -> list[tuple[bytes, bytes]]:
    """Blocs (type, contenu) d'un PNG ; lève `ValueError` si la signature, une longueur ou un CRC est faux, ou si
    le fichier ne finit pas par `IEND`."""
    if donnees[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("signature PNG absente")
    blocs = []
    pos = 8
    while pos < len(donnees):
        if pos + 8 > len(donnees):
            raise ValueError("bloc tronqué")
        longueur, = struct.unpack(">I", donnees[pos:pos + 4])
        genre = donnees[pos + 4:pos + 8]
        contenu = donnees[pos + 8:pos + 8 + longueur]
        crc = donnees[pos + 8 + longueur:pos + 12 + longueur]
        if len(contenu) != longueur or len(crc) != 4:
            raise ValueError(f"bloc {genre!r} tronqué")
        if zlib.crc32(genre + contenu) != struct.unpack(">I", crc)[0]:
            raise ValueError(f"CRC faux sur le bloc {genre!r}")
        blocs.append((genre, contenu))
        pos += 12 + longueur
        if genre == b"IEND":
            break
    if not blocs or blocs[-1][0] != b"IEND":
        raise ValueError("bloc IEND absent")
    if blocs[0][0] != b"IHDR":
        raise ValueError("le premier bloc n'est pas IHDR")
    return blocs


def blocs_interdits(donnees: bytes) -> list[str]:
    """Blocs refusés par `R-SEC-14` c : `eXIf`, et `tEXt`, `iTXt`, `zTXt` dont le mot-clé n'est pas `Software`."""
    refus = []
    for genre, contenu in blocs_png(donnees):
        if genre == b"eXIf":
            refus.append("eXIf")
        elif genre in (b"tEXt", b"iTXt", b"zTXt"):
            cle = contenu.split(b"\x00", 1)[0]
            if cle != b"Software":
                refus.append(f"{genre.decode()} « {cle.decode('latin-1')} »")
    return refus


def png_minimal(*blocs: tuple[bytes, bytes]) -> bytes:
    """PNG valide d'un pixel, avec des blocs ajoutés avant `IDAT` (pour éprouver `blocs_interdits`)."""
    def bloc(genre: bytes, contenu: bytes) -> bytes:
        return struct.pack(">I", len(contenu)) + genre + contenu + struct.pack(">I", zlib.crc32(genre + contenu))
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)
    idat = zlib.compress(b"\x00\x00")
    return (b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", ihdr) + b"".join(bloc(g, c) for g, c in blocs)
            + bloc(b"IDAT", idat) + bloc(b"IEND", b""))
