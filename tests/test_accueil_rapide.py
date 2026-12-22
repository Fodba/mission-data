"""T18 : l'accueil répond vite juste après la création d'une partie, sans changer le nombre de missions jouables.

Défaut mesuré à la revue de T11 (2026-12-21) : le premier `GET /api/parties` d'une partie neuve prend ~12,5 s,
parce que `Partie.resume` calcule les missions jouables (`m.disponible(ctx)` sur toutes les missions) pendant la
requête. `GET /api/accueil` passe par le même `registre.lister()` : premier affichage de l'accueil aussi lent.

Contrat fixé par ces tests (cache, calcul différé ou en tâche de fond : au choix de Codo) :
- sur une partie créée par `POST /api/parties` (parcours réel : préchauffage lancé), le premier `GET /api/parties`
  et le premier `GET /api/accueil` répondent sous `BORNE` secondes, la partie neuve figurant dans la liste ;
- `jouables` vaut toujours soit `None` (pas encore calculé : l'accueil affiche alors « n missions » sans total),
  soit le nombre de référence, jamais une autre valeur ; il atteint la référence sous `ATTENTE_CALCUL` secondes ;
  chaque `GET /api/parties` pendant cette attente reste aussi sous la borne ;
- la carte (`GET /api/parties/{pid}`, qui affiche « faites / jouables ») donne toujours la référence.
Référence : la définition actuelle, nombre de missions de `TOUTES` dont `disponible(ctx)` est `None`.

Borne réglable par la variable d'environnement `MISSION_DATA_BORNE_ACCUEIL` (secondes, 2 par défaut : la liste
sans calcul répond en quelques dizaines de millisecondes, la marge couvre une machine chargée).
"""
from __future__ import annotations

import os
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
EXEMPLE = RACINE / "exemples" / "titanic.csv"
CIBLE = "Survived"
BORNE = float(os.environ.get("MISSION_DATA_BORNE_ACCUEIL", "2.0"))
"""Durée maximale (s) d'un `GET /api/parties` ou `GET /api/accueil` juste après la création d'une partie."""
ATTENTE_CALCUL = 120.0
"""Délai (s) laissé au calcul différé des missions jouables pour aboutir."""


def creer(client) -> str:
    """Crée la partie par l'API, comme le cadrage (`cadrage.js`) : préchauffage lancé par le serveur."""
    r = client.post("/api/parties", json={"chemin": str(EXEMPLE), "cible": CIBLE})
    assert r.status_code == 200, r.text[:300]
    return r.json()["id"]


def chrono(client, url: str):
    """Rend la durée (s) et la réponse d'un `GET`."""
    debut = time.perf_counter()
    r = client.get(url)
    return time.perf_counter() - debut, r


def reference(serveur, pid: str) -> int:
    """Nombre de missions jouables selon la définition d'avant T18 (contexte de la partie ouverte)."""
    from mission_data.missions import TOUTES

    p = serveur.registre.obtenir(pid)
    return sum(1 for m in TOUTES if m.disponible(p.ctx) is None)


def jouables_liste(liste: list[dict], pid: str):
    """Valeur `jouables` de la partie `pid` dans une liste de parties (elle doit y figurer)."""
    trouvees = [p for p in liste if p["id"] == pid]
    assert trouvees, f"la partie neuve {pid} manque dans la liste des parties"
    return trouvees[0]["jouables"]


def test_t18_premier_get_parties_partie_neuve_sous_la_borne(client, serveur):
    """T18 : premier `GET /api/parties` après la création, sous la borne (~12,5 s avant T18)."""
    pid = creer(client)
    duree, r = chrono(client, "/api/parties")
    assert r.status_code == 200, r.text[:300]
    jouables_liste(r.json(), pid)
    assert duree < BORNE, f"T18 : premier GET /api/parties d'une partie neuve en {duree:.1f} s (borne {BORNE} s)"


def test_t18_premier_get_accueil_partie_neuve_sous_la_borne(client, serveur):
    """T18 : premier affichage de l'accueil (`GET /api/accueil`) après la création, sous la borne."""
    pid = creer(client)
    duree, r = chrono(client, "/api/accueil")
    assert r.status_code == 200, r.text[:300]
    jouables_liste(r.json()["parties"], pid)
    assert duree < BORNE, f"T18 : premier GET /api/accueil après création en {duree:.1f} s (borne {BORNE} s)"


def test_t18_missions_jouables_inchangees_et_liste_toujours_rapide(client, serveur):
    """T18 : `jouables` n'est jamais faux (None ou la référence), atteint la référence, et la liste reste rapide
    pendant le calcul ; la carte donne la référence."""
    pid = creer(client)
    vues, lentes = [], []
    fin = time.perf_counter() + ATTENTE_CALCUL
    while True:
        duree, r = chrono(client, "/api/parties")
        assert r.status_code == 200, r.text[:300]
        if duree >= BORNE:
            lentes.append(round(duree, 1))
        valeur = jouables_liste(r.json(), pid)
        vues.append(valeur)
        if valeur is not None or time.perf_counter() > fin:
            break
        time.sleep(0.2)
    attendu = reference(serveur, pid)
    assert attendu > 0, "référence nulle : la partie de test n'a aucune mission jouable"
    assert not lentes, f"T18 : GET /api/parties au-delà de la borne ({BORNE} s) pendant le calcul : {lentes} s"
    assert vues[-1] == attendu, (
        f"T18 : jouables = {vues[-1]!r} dans la liste (attendu {attendu}) ; valeurs vues : {vues}")
    carte = client.get(f"/api/parties/{pid}")
    assert carte.status_code == 200, carte.text[:300]
    assert carte.json()["partie"]["jouables"] == attendu, "T18 : la carte doit donner le nombre de référence"
    assert jouables_liste(client.get("/api/parties").json(), pid) == attendu
