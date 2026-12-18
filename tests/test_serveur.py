"""Parcours de l'API : import d'un CSV « à la française », partie, cellule, soumission."""
import importlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

JEUX = Path(__file__).parent / "jeux"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("MISSION_DATA_SAUVEGARDES", str(tmp_path))
    import mission_data.partie as P
    import mission_data.serveur as S
    importlib.reload(P)
    importlib.reload(S)
    with TestClient(S.app) as c:
        yield c
    S.registre.fermer_tout()


def test_import_cadrage_et_mission(client):
    with (JEUX / "logements_fr.csv").open("rb") as f:
        r = client.post("/api/importer", files={"fichier": ("logements_fr.csv", f, "text/csv")})
    assert r.status_code == 200, r.text
    a = r.json()
    assert a["format"] == {"encodage": "cp1252", "separateur": ";", "decimal": ","}
    assert a["cibles"][0]["nom"] == "prix_eur"
    genres = {c["nom"]: c["genre"] for c in a["profil"]}
    assert genres["ref_annonce"] == "identifiant" and genres["pays"] == "constante"

    r = client.post("/api/parties", json={"chemin": a["chemin"], "cible": "prix_eur", "nom": "logements"})
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    carte = client.get(f"/api/parties/{pid}").json()
    assert carte["tache"]["type"] == "regression"
    ids = [m["id"] for ch in carte["chapitres"] for m in ch["missions"]]
    assert ids[0] == "s1.charger"

    m = client.get(f"/api/parties/{pid}/missions/s1.charger").json()
    assert m["disponible"] and m["type"] == "code"
    r = client.post(f"/api/parties/{pid}/executer", json={"code": "df_brut = pd.read_csv(CHEMIN)", "mission": "s1.charger",
                                                          "cellules": ["df_brut = pd.read_csv(CHEMIN)"]}).json()
    assert not r["ok"] and r["erreur"]["type"] == "UnicodeDecodeError"  # le joueur doit trouver l'encodage
    client.post(f"/api/parties/{pid}/executer", json={"code": "df_brut = pd.read_csv(CHEMIN, encoding='cp1252')"})
    v = client.post(f"/api/parties/{pid}/missions/s1.charger/soumettre", json={}).json()
    assert not v["ok"] and "séparateur" in v["message"]

    code = "df_brut = pd.read_csv(CHEMIN, sep=';', decimal=',', encoding='cp1252')"
    client.post(f"/api/parties/{pid}/executer", json={"code": code})
    v = client.post(f"/api/parties/{pid}/missions/s1.charger/soumettre", json={}).json()
    assert v["ok"] and v["gain"] == 90 and v["suivante"] == "s1.types"

    # les cellules sont gardées avec la partie
    m = client.get(f"/api/parties/{pid}/missions/s1.charger").json()
    assert m["suivi"]["cellules"] == ["df_brut = pd.read_csv(CHEMIN)"]
    assert client.get("/api/parties").json()[0]["xp"] == 90


def test_mission_de_decision(client):
    r = client.post("/api/analyser", json={"chemin": str(JEUX / "titanic.csv")}).json()
    pid = client.post("/api/parties", json={"chemin": r["chemin"], "cible": "Survived"}).json()["id"]
    m = client.get(f"/api/parties/{pid}/missions/s2.roles").json()
    lignes = m["formulaire"][0]["lignes"]
    roles = {c: "Variable explicative" for c in lignes}
    v = client.post(f"/api/parties/{pid}/missions/s2.roles/soumettre", json={"reponses": {"roles": roles}}).json()
    assert not v["ok"]
    roles["Survived"] = "Cible"
    for c in ("PassengerId", "Name", "Ticket", "Cabin"):
        roles[c] = "À écarter"
    v = client.post(f"/api/parties/{pid}/missions/s2.roles/soumettre", json={"reponses": {"roles": roles}}).json()
    assert v["ok"], v


def test_fichier_trop_petit_refuse(client, tmp_path):
    f = tmp_path / "petit.csv"
    f.write_text("a,b\n1,2\n3,4\n", encoding="utf-8")
    r = client.post("/api/analyser", json={"chemin": str(f)})
    assert r.status_code == 400
