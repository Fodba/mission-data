"""Attente du noyau d'une partie dans les tests du navigateur : fin de l'état « preparation » (R-NO-14).

Depuis T12, ouvrir la première mission d'une partie démarre son noyau dans le bac à sable avant d'afficher la page.
Mesures du 2026-12-22 (Edge sans fenêtre, 1280 px, partie neuve) : ≈ 12 à 13 s quand l'installation est déjà
préparée ; au tout premier démarrage de la copie (copie de l'interpréteur, cache des polices, droits sur
`site-packages`, imports du préambule sur disque froid), plus de 90 s. Un délai d'écran fixe (15 s) ne peut pas
couvrir les deux : les tests attendent l'état du noyau que donne le serveur, puis gardent leur délai d'écran.
"""
from __future__ import annotations

import time

BORNE_NOYAU = 300.0
"""Secondes au-delà desquelles l'attente échoue : plus que les délais du serveur lui-même (`noyau.DELAI_DEMARRAGE`,
120 s, puis préambule, 120 s). L'attente s'arrête dès que le noyau est prêt : la borne ne compte qu'en cas de panne."""
SANS_DEMARRAGE = 15.0
"""Secondes d'état « arrete » tolérées avant le premier « preparation » : au-delà, rien n'a démarré le noyau."""

ETAT = """async (pid) => {
  const entetes = { 'X-Mission-Data': '1' };
  const jeton = localStorage.getItem('mission_data_jeton');
  if (jeton) entetes['X-Mission-Jeton'] = jeton;
  const r = await fetch(`/api/parties/${pid}/noyau`, { headers: entetes, cache: 'no-store' });
  return r.ok ? (await r.json()).etat : `HTTP ${r.status}`;
}"""
"""Lit `GET /api/parties/{pid}/noyau` depuis la page, avec la session du lancement (mêmes en-têtes que `api()`)."""


def attendre_noyau_pret(page, pid: str, borne: float = BORNE_NOYAU) -> None:
    """Attend que le noyau de la partie `pid` soit « pret ».

    `page` est déjà sur une page dont l'ouverture démarre le noyau (page de mission). Échoue tout de suite si le
    noyau repasse à « arrete » après sa préparation (démarrage en échec), si rien ne le démarre en `SANS_DEMARRAGE`
    secondes, ou au-delà de `borne` ; le message cite les états lus dans l'ordre.
    """
    debut = time.monotonic()
    vus: list[str] = []
    while True:
        etat = page.evaluate(ETAT, pid)
        if not vus or vus[-1] != etat:
            vus.append(etat)
        ecoule = time.monotonic() - debut
        if etat == "pret":
            return
        if etat.startswith("HTTP"):
            raise AssertionError(f"état du noyau illisible : {etat} (états lus : {vus})")
        if etat == "arrete" and "preparation" in vus:
            raise AssertionError(f"le démarrage du noyau a échoué (états lus : {vus})")
        if etat == "arrete" and ecoule > SANS_DEMARRAGE:
            raise AssertionError(f"aucun démarrage du noyau en {SANS_DEMARRAGE:.0f} s (états lus : {vus})")
        if ecoule > borne:
            raise AssertionError(f"noyau toujours en préparation après {borne:.0f} s (états lus : {vus})")
        page.wait_for_timeout(250)
