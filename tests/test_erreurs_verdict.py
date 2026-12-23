"""T16 : le code du joueur échoue pendant la vérification d'une mission (R-ER-17, A-ER-08).

Écrit par Codo-1, repris par Testo à la revue : A-ER-08 demande une `KeyError` de tableau (« Colonne introuvable »),
la version d'origine levait celle d'un dictionnaire (« Clé introuvable »). Mission `s2.metriques` : le jeu appelle les
fonctions du joueur sur des cas tirés au hasard ; ici elles lisent toutes une colonne absente d'un tableau du joueur.
Le verdict garde la phrase de la mission sans le texte de l'exception, joint l'erreur expliquée au contrat de R-ER-11,
et l'essai est compté (la cellule s'exécute, c'est la réponse qui échoue : à la différence de R-ER-15).
"""
from __future__ import annotations

MISSION = "s2.metriques"
NOMS = ("exactitude", "precision", "rappel", "f1")
CODE = 'import pandas as pd\ndonnees = pd.DataFrame({"y": [0, 1]})\n' + "\n".join(
    f'def {nom}(y, p):\n    return donnees["cle_secrete_du_joueur"].mean()' for nom in NOMS)
LIGNES_RETURN = {4 + 2 * i for i in range(len(NOMS))}
"""Lignes des `return` dans la cellule (la première fonction appelée dépend de la mission)."""


def test_a_er_08_fonction_du_joueur_qui_leve_pendant_la_verification(client):
    """A-ER-08 : `KeyError` sur un tableau dans une fonction du joueur : verdict sans texte d'exception,
    `erreur.titre` « Colonne introuvable », ligne du joueur désignée, essai compté."""
    accueil = client.get("/api/accueil").json()["exemples"]
    chemin = next(e["chemin"] for e in accueil if e["nom"] == "titanic")
    pid = client.post("/api/parties", json={"chemin": chemin, "cible": "Survived"}).json()["id"]
    assert client.get(f"/api/parties/{pid}/missions/{MISSION}").status_code == 200
    r = client.post(f"/api/parties/{pid}/executer", json={"code": CODE, "mission": MISSION, "cellules": [CODE]})
    assert r.json()["ok"], r.text[:300]

    r = client.post(f"/api/parties/{pid}/missions/{MISSION}/soumettre", json={})
    assert r.status_code == 200, r.text[:300]
    v = r.json()
    assert not v["ok"] and v["suivi"]["essais"] == 1, f"R-ER-17 : l'essai doit être compté : {v['suivi']}"
    textes = " | ".join([v["message"], *v["details"]])
    assert "KeyError" not in textes and "cle_secrete_du_joueur" not in textes, f"R-ER-17 : texte d'exception : {textes}"
    erreur = v["erreur"]
    assert erreur["titre"] == "Colonne introuvable", erreur
    assert "donnees" in erreur["quoi"], f"le tableau en cause doit être cité : {erreur['quoi']!r}"
    assert erreur["lignes"] and erreur["ligne"] in LIGNES_RETURN, f"la pile doit atteindre la cellule du joueur : {erreur}"
    for champ in ("quoi", "pourquoi", "que_faire"):
        assert erreur[champ].strip(), f"R-ER-11 : `{champ}` vide"
    assert any("Colonne introuvable" in d for d in v["details"]), f"R-ER-17 : titre dans les détails : {v['details']}"
