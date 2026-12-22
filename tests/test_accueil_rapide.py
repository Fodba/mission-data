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
    r = client.post("/api/parties", json={"chemin": "exemple-titanic", "cible": CIBLE})  # identifiant (R-SEC-05)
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


def test_t18_premiere_carte_apres_creation_sous_la_borne(client, serveur):
    """T18 (revue Testo) : après « Créer la partie », le cadrage mène à la page d'ordre de mission, qui lit la carte
    (`GET /api/parties/{pid}`, `pageOrdre` de `recit.js`) : c'est le vrai premier écran du joueur sur une partie
    neuve. Mesuré sur dfbeb39 : ~8 à 10 s, tout entier dans le calcul des missions jouables (`resume(calculer=True)`),
    que la page d'ordre n'affiche même pas. `jouables` y vaut `None` ou la référence.

    La carte coûte par elle-même 0,7 à 2,7 s sur une machine chargée (mesuré sur dev, cartes suivantes, à la relecture
    de 6af36f6) : la borne porte donc sur le **surcoût** de la première carte par rapport aux deux suivantes (la plus
    lente des deux, pour ne pas compter un pic de charge comme un défaut), et non sur sa durée absolue.
    """
    pid = creer(client)
    surcout, premiere, suivantes, jouables = surcout_premiere_carte(client, pid)
    assert surcout < BORNE, (f"T18 : première carte d'une partie neuve en {premiere:.1f} s, cartes suivantes {suivantes} s "
                             f"(surcoût {surcout:.1f} s, borne {BORNE} s)")
    assert jouables is None or jouables == reference(serveur, pid), f"T18 : jouables faux sur la carte : {jouables}"


def surcout_premiere_carte(client, pid: str):
    """Surcoût (s) de la première carte d'une partie sur la plus lente des deux suivantes ; rend aussi les durées
    mesurées et la valeur `jouables` de la première carte."""
    premiere, r = chrono(client, f"/api/parties/{pid}")
    assert r.status_code == 200, r.text[:300]
    suivantes = [round(chrono(client, f"/api/parties/{pid}")[0], 2) for _ in range(2)]
    return premiere - max(suivantes), premiere, suivantes, r.json()["partie"]["jouables"]


def test_t18_calcul_en_arriere_plan_n_ecrit_pas_l_etat_pendant_une_sauvegarde(serveur):
    """T18 (revue Testo) : le calcul en arrière-plan n'ajoute pas `_jouables` à `etat` pendant qu'une sauvegarde
    le sérialise (`sauver` tient `_verrou_fichier` le temps de `json.dumps(self.etat)`).

    Sur une partie neuve, la clé `_jouables` n'existe pas encore : l'ajouter pendant `json.dumps` change la taille
    du dictionnaire en cours de parcours (« dictionary changed size during iteration ») et la sauvegarde échoue.
    Le fil de calcul finit à un moment quelconque, pendant que le joueur travaille et sauve : il doit attendre la
    fin de la sauvegarde en cours. On tient ici le verrou de sauvegarde comme le ferait `sauver`.
    """
    import threading

    p = serveur.Partie.creer(EXEMPLE, CIBLE)
    serveur.registre.ajouter(p)
    p.ctx  # contexte construit, comme après le préchauffage
    assert "_jouables" not in p.etat, "partie neuve : `_jouables` ne devrait pas encore être dans l'état"
    fil = threading.Thread(target=p.calculer_jouables, daemon=True)
    with p._verrou_fichier:
        fil.start()
        fin = time.perf_counter() + 60
        while p._jouables is None and fil.is_alive() and time.perf_counter() < fin:
            time.sleep(0.1)
        time.sleep(0.3)  # laisse au fil le temps d'écrire l'état s'il le fait sans attendre le verrou
        assert "_jouables" not in p.etat, (
            "T18 : le calcul en arrière-plan a écrit `etat['_jouables']` pendant une sauvegarde en cours")
    fil.join(ATTENTE_CALCUL)
    assert not fil.is_alive(), "T18 : le calcul ne se termine pas une fois la sauvegarde finie"
    assert p.etat.get("_jouables") == p._jouables and p._jouables, "T18 : `_jouables` absent de l'état après le calcul"
