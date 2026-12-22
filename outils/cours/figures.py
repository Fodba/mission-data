"""Dessin des schémas des cours (docs/specs/cours.md R-CO-14) : `mission_data/cours/figures/*.png`.

Quatre schémas, aux couleurs de la charte (`graphisme/charte.md`) : découpage entraînement / test, validation
croisée, pipeline, arbre de décision. Les PNG ne portent que la mention `Software` de matplotlib (`R-SEC-14` c) et
aucun nom de compte ni de chemin. Rejouable : `python -X utf8 outils/cours/figures.py`. Les schémas sont à faire
juger par Grapho (charte, lisibilité).
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

SORTIE = Path(__file__).resolve().parents[2] / "mission_data" / "cours" / "figures"
ENCRE, ENCRE_2, ACCENT, ACCENT_CLAIR = "#1a1f26", "#48515d", "#1d6b66", "#e1efec"
AMBRE, AMBRE_CLAIR, TRAIT, PAPIER = "#a8681a", "#f7ecd9", "#cfcabe", "#ffffff"
plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "text.color": ENCRE})


def boite(ax, x, y, l, h, texte, fond, bord, taille=11, gras=False):
    """Rectangle arrondi avec un texte centré."""
    ax.add_patch(FancyBboxPatch((x, y), l, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fond, ec=bord, lw=1.4))
    ax.text(x + l / 2, y + h / 2, texte, ha="center", va="center", fontsize=taille, fontweight="bold" if gras else "normal")


def fleche(ax, x1, y1, x2, y2):
    """Flèche fine entre deux points."""
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=14, color=ENCRE_2, lw=1.4))


def toile(largeur, hauteur):
    """Figure vierge, sans axes, en coordonnées de 0 à `largeur` et de 0 à `hauteur`."""
    fig, ax = plt.subplots(figsize=(largeur, hauteur))
    ax.set_xlim(0, largeur)
    ax.set_ylim(0, hauteur)
    ax.axis("off")
    return fig, ax


def decoupage():
    """Un fichier coupé en deux : 80 % pour apprendre, 20 % mis de côté."""
    fig, ax = toile(8, 2.2)
    boite(ax, 0.2, 0.7, 6.0, 0.9, "Entraînement : le modèle apprend ici", ACCENT_CLAIR, ACCENT, gras=True)
    boite(ax, 6.3, 0.7, 1.5, 0.9, "Test : mis de côté", AMBRE_CLAIR, AMBRE, gras=True)
    ax.text(3.2, 0.3, "environ 80 % des lignes", ha="center", color=ENCRE_2, fontsize=10)
    ax.text(7.05, 0.3, "environ 20 %", ha="center", color=ENCRE_2, fontsize=10)
    ax.text(4.0, 1.95, "Le fichier du client, séparé une fois pour toutes", ha="center", fontsize=12, fontweight="bold")
    return fig


def validation_croisee():
    """Cinq tours : chaque cinquième des données sert une fois de test."""
    fig, ax = toile(8, 4.2)
    for tour in range(5):
        y = 3.2 - tour * 0.62
        ax.text(0.1, y + 0.2, f"Tour {tour + 1}", va="center", fontsize=10, color=ENCRE_2)
        for part in range(5):
            test = part == tour
            boite(ax, 1.2 + part * 1.3, y, 1.2, 0.45, "test" if test else "apprentissage",
                  AMBRE_CLAIR if test else ACCENT_CLAIR, AMBRE if test else ACCENT, taille=9, gras=test)
    ax.text(4.2, 3.95, "Chaque cinquième des données sert une fois de test", ha="center", fontsize=12, fontweight="bold")
    ax.text(4.2, 0.0, "On garde la moyenne des cinq scores et leur dispersion", ha="center", color=ENCRE_2, fontsize=10)
    return fig


def pipeline():
    """Les étapes d'un pipeline enchaînées dans un seul objet."""
    fig, ax = toile(9.5, 2.6)
    etapes = ["Cases vides\nremplies", "Colonnes mises\nà l'échelle", "Texte changé\nen nombres", "Modèle"]
    for i, e in enumerate(etapes):
        dernier = i == len(etapes) - 1
        boite(ax, 0.3 + i * 2.35, 0.7, 1.9, 1.0, e, AMBRE_CLAIR if dernier else ACCENT_CLAIR, AMBRE if dernier else ACCENT,
              gras=dernier)
        if not dernier:
            fleche(ax, 2.25 + i * 2.35, 1.2, 2.6 + i * 2.35, 1.2)
    ax.plot([0.2, 9.3], [0.45, 0.45], color=ENCRE_2, lw=1.2)
    ax.text(4.75, 0.15, "un seul objet : il apprend et se rejoue d'un bloc", ha="center", color=ENCRE_2, fontsize=10)
    ax.text(4.75, 2.25, "Un pipeline", ha="center", fontsize=12, fontweight="bold")
    return fig


def arbre():
    """Un arbre de décision à deux niveaux, pour lire la forme (les questions sont des exemples)."""
    fig, ax = toile(8.3, 4.2)
    boite(ax, 2.8, 3.0, 2.4, 0.7, "Est-ce une femme ?", ACCENT_CLAIR, ACCENT, gras=True)
    boite(ax, 0.6, 1.5, 2.4, 0.7, "Billet de 1re ou 2e classe ?", ACCENT_CLAIR, ACCENT)
    boite(ax, 5.0, 1.5, 2.4, 0.7, "Moins de 10 ans ?", ACCENT_CLAIR, ACCENT)
    for x, texte, fond, bord in ((0.0, "survit", ACCENT_CLAIR, ACCENT), (2.2, "incertain", AMBRE_CLAIR, AMBRE),
                                 (4.6, "incertain", AMBRE_CLAIR, AMBRE), (6.6, "survit", ACCENT_CLAIR, ACCENT)):
        boite(ax, x + 0.1, 0.2, 1.3, 0.6, texte, fond, bord, taille=10)
    for (x1, y1, x2, y2, t) in ((3.6, 3.0, 1.8, 2.2, "oui"), (4.4, 3.0, 6.2, 2.2, "non"), (1.4, 1.5, 0.75, 0.8, "oui"),
                                (2.2, 1.5, 2.85, 0.8, "non"), (5.8, 1.5, 5.25, 0.8, "non"), (6.6, 1.5, 7.25, 0.8, "oui")):
        fleche(ax, x1, y1, x2, y2)
        ax.text((x1 + x2) / 2 + (0.15 if x2 > x1 else -0.15), (y1 + y2) / 2, t, ha="center", fontsize=9, color=ENCRE_2)
    ax.text(4.15, 3.95, "Un arbre : une suite de questions oui ou non", ha="center", fontsize=12, fontweight="bold")
    return fig


def main() -> None:
    """Dessine les quatre schémas dans `figures/`."""
    SORTIE.mkdir(parents=True, exist_ok=True)
    for nom, f in (("schema-decoupage", decoupage), ("schema-validation-croisee", validation_croisee),
                   ("schema-pipeline", pipeline), ("schema-arbre-decision", arbre)):
        fig = f()
        fig.savefig(SORTIE / f"{nom}.png", dpi=144, facecolor=PAPIER, bbox_inches="tight", pad_inches=0.15)
        plt.close(fig)
        print(nom)


if __name__ == "__main__":
    main()
