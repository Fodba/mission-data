"""Aide « Ce que le bac à sable protège » : ses textes et leur composition (R-NO-13, R-SEC-26).

Seul module des textes T-1 à T-H de `docs/specs/noyau.md` (section « Textes de l'aide et du `README.md` ») : la page
d'aide (`GET /api/aide/bac-a-sable`) et la section du `README.md` en sortent, mot pour mot. Les textes sont du
Markdown restreint : gras, puces `- `, code entre accents graves.

La page dit ce qui est **mesuré**, jamais ce qui est supposé :
- le bloc du réseau suit la sonde du dernier noyau démarré (`noyau.derniere_sonde`) ; tant qu'aucun noyau n'a
  démarré, il n'y a pas de mesure, et la page le dit (T-RN) au lieu de promettre un état ;
- T-F (fenêtres et clavier) et T-U (fichiers hors du dossier personnel) se lisent dans les constantes qui
  construisent le bureau et le jeton du noyau (`bac_a_sable.BUREAU_PROPRE`, `bac_a_sable.SID_LECTURE_GENERALE`), au
  moment de l'appel : une seule source, pas de copie qui pourrait s'en écarter.
"""
from __future__ import annotations

from . import bac_a_sable

TITRE = "Ce que le bac à sable protège"

T_1 = ("Le code que vous exécutez dans les missions, l'entraînement et les cours tourne à part du jeu, avec des droits "
       "réduits.")

T_2 = "**Il ne peut pas :**"
PUCES_T_2 = (
    "modifier ni effacer vos fichiers, ceux du jeu ni ceux de Windows : il n'écrit que dans le dossier de travail "
    "de la partie",
    "lire votre dossier personnel (Documents, Bureau, Images, Téléchargements…), vos autres parties ni les réglages "
    "de votre compte",
    "lancer d'autres programmes (les calculs `n_jobs` passent par des fils, à l'intérieur du noyau)",
    "agir sur le jeu ni sur vos autres programmes, ni rester actif après la fermeture du jeu",
)
"""Puces de T-2, sans leur ponctuation finale : `sections` écrit « ; » après chaque puce et un point après la
dernière, que T-F s'ajoute ou non."""
T_F = "voir vos autres fenêtres ni ce que vous tapez au clavier"

T_3 = "**Il peut encore :**"
PUCES_T_3 = (
    "lire ce que Windows laisse lire à tous les comptes de l'ordinateur : les fichiers de Windows et des programmes "
    "installés, et des informations générales sur l'ordinateur (programmes installés, nom de l'ordinateur, réseaux "
    "Wi-Fi connus)",
)
T_U = ("lire les fichiers rangés hors de votre dossier personnel : sur un autre disque, dans un dossier créé "
       "directement à la racine de C: (par exemple C:\\Projets), ou dans les données que certains programmes gardent "
       "dans C:\\ProgramData")

T_RB = ("**Réseau : connexions directes bloquées.** Le code ne peut pas ouvrir de connexion vers Internet. Certains "
        "services de Windows restent joignables : la résolution de noms (DNS), les dossiers partagés "
        "(`\\\\serveur\\partage`) et les services qui tournent sur cet ordinateur.")
T_RO = ("**Réseau : ouvert.** La règle de pare-feu du noyau n'est pas en service : le code peut se connecter à "
        "Internet. Pour la poser (une fois, en administrateur), suivez la section « Pare-feu du noyau » du fichier "
        "`README.md` du jeu.")
T_RN = ("**Réseau : pas encore vérifié.** Le jeu mesure l'état du réseau à chaque démarrage du noyau, et aucun noyau "
        "n'a encore démarré depuis le lancement du jeu. Ouvrez une mission, puis revenez à cette page. D'ici là, "
        "considérez que le code peut se connecter à Internet.")
"""Bloc du réseau quand aucune sonde n'a encore eu lieu (décision de Piloto, T14 ; absent de la spec, qui ne dit pas
ce cas). Il ne paraît que dans la page : le `README.md` décrit les deux états mesurés."""

T_C = ("Exécutez seulement du code que vous comprenez ou dont vous connaissez l'origine : le bac à sable limite les "
       "dégâts possibles, il ne les rend pas impossibles.")
T_H = ("**Sans bac à sable.** Le bac à sable n'existe que sous Windows. Ailleurs, le jeu n'exécute aucun code, sauf "
       "s'il est lancé avec l'option `--noyau-non-isole` : le code a alors les mêmes droits que vous sur cet "
       "ordinateur, et un bandeau le rappelle en haut de chaque écran.")

LIGNE_PARE_FEU = "Selon le pare-feu du noyau :"
"""Dans le `README.md`, annonce les deux états du réseau (T-RB puis T-RO), qu'un texte imprimé ne peut pas choisir."""

_PARAGRAPHES = {"T-1": T_1, "T-RB": T_RB, "T-RO": T_RO, "T-RN": T_RN, "T-C": T_C, "T-H": T_H}
_LISTES = {"T-2": (T_2, PUCES_T_2, "T-F"), "T-3": (T_3, PUCES_T_3, "T-U")}
"""Blocs à puces : phrase d'annonce, puces, identifiant de la puce qui peut s'y ajouter."""
_AJOUTS = {"T-F": T_F, "T-U": T_U}
_BLOCS_RESEAU = {"bloque": "T-RB", "ouvert": "T-RO", None: "T-RN"}


def _confinement(avec_users: bool, fenetres_protegees: bool) -> list[str]:
    """Blocs qui décrivent le noyau confiné, hors réseau : T-1, T-2 (+ T-F), T-3 (+ T-U)."""
    return ["T-1", "T-2", *(["T-F"] if fenetres_protegees else []), "T-3", *(["T-U"] if avec_users else [])]


def composer(*, windows: bool, non_isole: bool, avec_users: bool, fenetres_protegees: bool,
             reseau: str | None) -> list[str]:
    """Identifiants des blocs de la page d'aide, dans l'ordre (fonction pure, composition de la spec).

    Noyau confiné (Windows, sans l'option `--noyau-non-isole`) : T-1, T-2 (+ T-F si `fenetres_protegees`), T-3
    (+ T-U si `avec_users`), le bloc du réseau, T-C. Sinon : T-H, T-C. `reseau` est l'état de la dernière sonde :
    « bloque » (T-RB), « ouvert » (T-RO) ou None, aucune sonde encore (T-RN) ; jamais T-RB et T-RO ensemble. Toute
    autre valeur est une faute de l'appelant (`ValueError`) : la page ne devine pas un état.
    """
    if not windows or non_isole:
        return ["T-H", "T-C"]
    if reseau not in _BLOCS_RESEAU:
        raise ValueError(f"état de la sonde réseau inconnu : {reseau!r}")
    return [*_confinement(avec_users, fenetres_protegees), _BLOCS_RESEAU[reseau], "T-C"]


def _avec_users() -> bool:
    """Vrai si le jeton du noyau garde Users parmi ses SID restreignants (R-SEC-25) : la réserve T-U est due."""
    return bac_a_sable.SID_LECTURE_GENERALE == bac_a_sable.SID_USERS


def _fenetres_protegees() -> bool:
    """Vrai si le noyau tourne sur un bureau propre (R-SEC-20 c) : la garantie T-F est tenue."""
    return bool(bac_a_sable.BUREAU_PROPRE)


def blocs_en_service(reseau: str | None, *, windows: bool | None = None, non_isole: bool = False) -> list[str]:
    """Blocs de la page pour l'installation telle qu'elle est : `composer` avec les conditions de T-F et de T-U lues
    dans `bac_a_sable` au moment de l'appel. `windows=None` : le système réel (`bac_a_sable.est_windows()`)."""
    return composer(windows=bac_a_sable.est_windows() if windows is None else windows, non_isole=non_isole,
                    avec_users=_avec_users(), fenetres_protegees=_fenetres_protegees(), reseau=reseau)


def sections(ids) -> list[dict]:
    """Texte Markdown de chaque bloc de `ids`, dans l'ordre : `[{"id", "texte"}, …]`.

    T-F et T-U n'ont pas de section : chacun est la dernière puce du bloc qui le précède (T-2, T-3). Les puces
    finissent par « ; », la dernière par un point. Un identifiant inconnu, ou T-F ou T-U ailleurs que juste après
    son bloc, lève `ValueError`.
    """
    ids = list(ids)
    res, i = [], 0
    while i < len(ids):
        ident = ids[i]
        if ident in _PARAGRAPHES:
            texte = _PARAGRAPHES[ident]
        elif ident in _LISTES:
            annonce, puces, ajout = _LISTES[ident]
            puces = list(puces)
            if ids[i + 1:i + 2] == [ajout]:
                puces.append(_AJOUTS[ajout])
                i += 1
            lignes = [f"- {p} ;" for p in puces[:-1]] + [f"- {puces[-1]}."]
            texte = annonce + "\n\n" + "\n".join(lignes)
        else:
            raise ValueError(f"bloc d'aide inconnu ou mal placé : {ident!r}")
        res.append({"id": ident, "texte": texte})
        i += 1
    return res


def markdown(ids) -> str:
    """Texte Markdown des blocs `ids`, dans l'ordre, séparés par une ligne vide (voir `sections`)."""
    return "\n\n".join(s["texte"] for s in sections(ids))


def markdown_readme() -> str:
    """Section « Ce que le bac à sable protège » du `README.md`, sans son titre : T-1, T-2 (+ T-F), T-3 (+ T-U),
    « Selon le pare-feu du noyau : », T-RB, T-RO, T-C, T-H. Mêmes constantes et mêmes conditions que la page ; un
    test compare le `README.md` à ce texte."""
    return "\n\n".join([markdown(_confinement(_avec_users(), _fenetres_protegees())), LIGNE_PARE_FEU,
                        markdown(["T-RB", "T-RO", "T-C", "T-H"])])
