"""T34 : en-têtes de protection de la page (R-SEC-10) et dépendances du joueur séparées de celles des tests (R-SEC-15).

Exigences : docs/securite/menaces.md §5 (menaces M-08, M-14, M-15).

Contrat fixé par ces tests pour le code :
- **toute** réponse HTTP du jeu porte une seule fois `Content-Security-Policy` (directives de `POLITIQUE`, ni plus ni
  moins ; leur ordre est libre) et une seule fois `X-Content-Type-Options: nosniff` : pages, fichiers statiques, API,
  redirection de l'adresse de lancement, refus de la garde (400, 401, 403, 415), 404 et erreur imprévue (500). Le 500
  est à part : Starlette le fabrique (`ServerErrorMiddleware`) à l'extérieur des middlewares ajoutés à l'application,
  un `send` enveloppé dans `MiddlewareGarde` ne le voit donc pas ;
- le jeu fonctionne sous cette politique, sans une seule violation dans la console du navigateur ;
- `requirements.txt` ne contient que l'exécution ; `requirements-dev.txt` = `-r requirements.txt` + pytest, httpx et
  playwright, versions figées ; le README (« Vérifier ») dit d'installer le second, `lancer.bat` reste sur le premier.

Une violation relevée ici se corrige dans la page (ou dans le test, si c'est l'outil de test qui la cause), jamais en
élargissant la politique. Navigateur : Edge du système sans fenêtre, jeu lancé comme par `lancer.bat` (fixtures de
test_barre_haut) ; une seule partie, donc un seul noyau.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient

from .attente_noyau import attendre_noyau_pret
from .conftest import ENTETE_APPLICATION, PORT, client_securise, origine, ouvrir_session
from .test_barre_haut import DELAI, DELAI_PARTIE, _bouton, _nouvelle_page, _ouvrir, jeu, navigateur  # noqa: F401

RACINE = Path(__file__).resolve().parents[1]
WEB = RACINE / "mission_data" / "web"
CSP = "content-security-policy"
POLITIQUE = {
    "default-src": ["'self'"],
    "script-src": ["'self'"],
    "style-src": ["'self'", "'unsafe-inline'"],
    "img-src": ["'self'", "data:"],
    "connect-src": ["'self'"],
    "object-src": ["'none'"],
    "base-uri": ["'none'"],
    "frame-ancestors": ["'none'"],
    "form-action": ["'self'"],
}
"""Politique exacte de R-SEC-10 (sources triées)."""


def directives(valeur: str) -> dict[str, list[str]]:
    """Politique lue comme par le navigateur ; une directive répétée échoue (le navigateur ignore la seconde)."""
    res: dict[str, list[str]] = {}
    for morceau in filter(None, (m.strip() for m in valeur.split(";"))):
        nom, *sources = morceau.split()
        assert nom.lower() not in res, f"directive répétée : {nom}"
        res[nom.lower()] = sorted(sources)
    return res


def verifier_entetes(reponse, statut: int) -> None:
    """Statut attendu (le cas teste bien ce qu'il dit), puis les deux en-têtes de R-SEC-10, une fois chacun."""
    assert reponse.status_code == statut, (reponse.status_code, reponse.text[:200])
    politiques = reponse.headers.get_list(CSP)
    assert len(politiques) == 1, f"R-SEC-10 : {len(politiques)} en-tête CSP sur une réponse {statut}, 1 attendu"
    assert directives(politiques[0]) == POLITIQUE
    assert [v.lower() for v in reponse.headers.get_list("x-content-type-options")] == ["nosniff"]


# ---------------------------------------------------------------------------
# R-SEC-10 : les deux en-têtes sur chaque réponse
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("chemin", [
    "/",
    "/static/js/app.js",
    "/static/style.css",
    "/static/vendor/codemirror.js",
    "/static/cours/figures/schema-pipeline.png",
    "/api/parties",
    "/api/aide/bac-a-sable",
])
def test_rsec10_entetes_sur_les_pages_les_statiques_et_l_api(client, chemin):
    verifier_entetes(client.get(chemin), 200)


def test_rsec10_entetes_sur_la_redirection_de_l_adresse_de_lancement(client):
    verifier_entetes(client.get(f"/?jeton={client.secret}", follow_redirects=False), 303)


def test_rsec10_entetes_sur_un_fichier_statique_non_modifie(client):
    """304 : le navigateur garde son fichier en cache et met à jour ses en-têtes avec ceux de cette réponse."""
    etag = client.get("/static/js/app.js").headers["etag"]
    verifier_entetes(client.get("/static/js/app.js", headers={"If-None-Match": etag}), 304)


@pytest.mark.parametrize("chemin", ["/api/inexistante", "/api/parties/inconnue", "/static/js/absent.js", "/inconnu"])
def test_rsec10_entetes_sur_un_404(client, chemin):
    verifier_entetes(client.get(chemin), 404)


def test_rsec10_entetes_sur_les_refus_de_la_garde(client, serveur):
    """400 (hôte), 403 (origine étrangère), 415 (type de contenu), puis 401 (sans session)."""
    verifier_entetes(client.get("/", headers={"Host": f"evil.example:{PORT}"}), 400)
    verifier_entetes(client.post("/api/analyser", json={}, headers={"Origin": "http://evil.example"}), 403)
    verifier_entetes(client.post("/api/analyser", content="{}", headers={"Content-Type": "text/plain"}), 415)
    with client_securise(serveur, session=False) as c:
        verifier_entetes(c.get("/api/parties"), 401)


def test_rsec10_entetes_sur_une_erreur_imprevue(serveur):
    """500 (M-ER-09) : réponse fabriquée hors des middlewares ajoutés, voir l'en-tête du fichier."""
    @serveur.app.get("/api/panne-de-test")
    def panne():
        raise RuntimeError("panne de test")

    serveur.configurer(port=PORT, secret="secret-de-test")
    with TestClient(serveur.app, base_url=origine(), raise_server_exceptions=False) as c:
        c.headers.update({"Origin": origine(), ENTETE_APPLICATION: "1"})
        ouvrir_session(c, "secret-de-test")
        verifier_entetes(c.get("/api/panne-de-test"), 500)


# ---------------------------------------------------------------------------
# R-SEC-10 : la page n'a besoin d'aucune exception (garde : déjà vrai avant T34)
# ---------------------------------------------------------------------------
INTERDITS = {
    "gestionnaire on…= dans du HTML": re.compile(r"<[a-z][^<>]*\son[a-z]+\s*=\s*[\"'\\$]", re.I),
    "adresse javascript:": re.compile(r"[\"'`]\s*javascript:", re.I),
    "code en texte (eval, Function, setTimeout)": re.compile(
        r"(?<![\w.])eval\s*\(|\bnew\s+Function\s*\(|\bset(?:Timeout|Interval)\s*\(\s*[\"'`]"),
    "script en ligne": re.compile(r"<script(?![^>]*\ssrc=)[^>]*>", re.I),
}


def _interdits(texte: str) -> list[str]:
    return [nom for nom, motif in INTERDITS.items() if motif.search(texte)]


def test_rsec10_le_controle_des_sources_reconnait_chaque_ecart():
    """Témoin : le contrôle ci-dessous voit chaque forme interdite, et laisse passer le code courant."""
    for ecart in ('<img src=x onerror="f()">', "<a href='javascript:f()'>", "eval(code)", "new Function('a')",
                  "setTimeout('f()', 10)", "<script>f()</script>"):
        assert len(_interdits(ecart)) == 1, ecart
    for permis in ('<script type="module" src="/static/js/app.js"></script>', "setTimeout(() => f(), 10)",
                   "b.onclick = () => f();", '<p class="condition">'):
        assert not _interdits(permis), permis


def test_rsec10_aucun_script_en_ligne_dans_les_sources_de_la_page():
    fichiers = [WEB / "index.html", *sorted((WEB / "js").rglob("*.js"))]
    assert len(fichiers) > 5  # garde-fou : les sources sont bien trouvées
    ecarts = {f.relative_to(WEB).as_posix(): e for f in fichiers if (e := _interdits(f.read_text(encoding="utf-8")))}
    assert not ecarts


# ---------------------------------------------------------------------------
# R-SEC-10 : parcours dans le vrai navigateur, sans violation
# ---------------------------------------------------------------------------
MARQUE = "VIOLATION-CSP"
ECOUTE = """document.addEventListener('securitypolicyviolation', (e) => console.error(
  '%s ' + e.effectiveDirective + ' | ' + (e.blockedURI || 'en ligne') + ' | ' + e.sourceFile + ':' + e.lineNumber));
""" % MARQUE
CODE_FIGURE = "import matplotlib.pyplot as plt\nplt.plot([1, 2, 3])\nplt.show()"


@pytest.fixture()
def surveillee(jeu, navigateur):
    """`(page, violations)` : page neuve dont chaque violation de la politique, à tout moment, est relevée."""
    contexte, page = _nouvelle_page(navigateur, 1280)
    violations: list[str] = []
    page.add_init_script(ECOUTE)
    page.on("console", lambda m: violations.append(m.text)
            if MARQUE in m.text or "Content Security Policy" in m.text else None)
    yield page, violations
    contexte.close()


def _ouvrir_sous_politique(page, adresse: str) -> None:
    """Ouvre le jeu et vérifie que la politique est en service : sans elle, « aucune violation » ne prouverait rien."""
    reponse = page.goto(adresse)
    valeur = reponse.headers.get(CSP)
    assert valeur, "R-SEC-10 : la page est servie sans Content-Security-Policy"
    assert directives(valeur) == POLITIQUE
    page.wait_for_load_state("networkidle")


def _aller(page, route: str) -> None:
    """Change de page dans l'application (fragment) et attend son contenu : ni chargement en cours, ni page d'erreur."""
    from playwright.sync_api import expect

    page.goto(page.url.split("#")[0] + route)
    page.wait_for_load_state("networkidle")
    expect(page.locator("#app > *").first).to_be_visible()
    expect(page.locator("#app > .chargement")).to_have_count(0)
    expect(page.locator("#app .page-erreur")).to_have_count(0)


def _images_chargees(page, selecteur: str) -> int:
    """Nombre d'images du sélecteur ; échoue si l'une d'elles n'est pas affichée (bloquée ou absente)."""
    images = page.locator(selecteur)
    for k in range(images.count()):
        images.nth(k).scroll_into_view_if_needed()
    page.wait_for_load_state("networkidle")
    vides = images.evaluate_all("(l) => l.filter((e) => !(e.complete && e.naturalWidth > 0)).map((e) => e.src.slice(0, 90))")
    assert not vides, f"images non affichées : {vides}"
    return images.count()


def _passer_introduction(page) -> None:
    passer = _bouton(page, "Passer l'introduction")
    if passer.count() and passer.first.is_visible():
        passer.first.click()


def test_rsec10_le_navigateur_applique_la_politique(jeu, surveillee):
    """Témoin : script en ligne, attribut on…, eval et requête vers une autre origine sont bloqués et relevés. L'autre
    origine est un autre port de cette machine : le test ne sort pas sur le réseau."""
    page, violations = surveillee
    _ouvrir_sous_politique(page, jeu)
    assert not violations, violations
    port = urlsplit(page.url).port
    # setTimeout : le code tourne après l'appel de Playwright, dont l'évaluation échappe à la politique
    page.evaluate("""(autre) => { setTimeout(() => {
      const s = document.createElement('script'); s.textContent = 'window.__script = 1'; document.body.append(s);
      document.body.insertAdjacentHTML('beforeend', '<img src="data:," onerror="window.__attribut = 1">');
      try { window.eval('window.__eval = 1'); } catch { /* refus attendu */ }
      fetch(autre).then(() => { window.__fetch = 1; }, () => {});
    }, 0); }""", f"http://127.0.0.1:{port + 1}/")
    page.wait_for_timeout(1500)
    passes = page.evaluate("() => ['__script', '__attribut', '__eval', '__fetch'].filter((n) => window[n])")
    assert not passes, f"non bloqués par la politique : {passes}"
    relevees = " ".join(v for v in violations if MARQUE in v)
    for directive in ("script-src-elem", "script-src-attr", "script-src |", "connect-src"):
        assert directive in relevees, f"{directive} : aucune violation relevée ({violations})"


def test_rsec10_parcours_accueil_sans_violation(jeu, surveillee):
    """Introduction, accueil, lettre et cadrage d'un dossier, guide des erreurs, aide du bac à sable."""
    page, violations = surveillee
    _ouvrir_sous_politique(page, jeu)
    _aller(page, "#/introduction")
    _passer_introduction(page)
    page.locator("[data-chemin]").filter(has_text="Mutuelle Horizon Santé").click()
    _bouton(page, "Passer au cadrage").first.click()
    page.locator("#lancer").wait_for(state="visible")
    for route in ("#/guide-erreurs", "#/aide/bac-a-sable", "#/"):
        _aller(page, route)
    assert not violations, violations


def test_rsec10_parcours_cours_sans_violation(jeu, surveillee):
    """Bibliothèque, lexique et les vingt cours : schémas et figures affichés."""
    page, violations = surveillee
    _ouvrir_sous_politique(page, jeu)
    _aller(page, "#/cours")
    cours = page.locator("#app a[href^='#/cours/']").evaluate_all(
        "(l) => [...new Set(l.map((a) => a.getAttribute('href').split('/')[2].split('?')[0]))].filter((c) => c !== 'lexique')")
    assert len(cours) == 20, cours
    _aller(page, "#/cours/lexique")
    images = 0
    for cid in cours:
        _aller(page, f"#/cours/{cid}")
        images += _images_chargees(page, "#app .cours-lecture img")
    assert images >= 13, f"{images} images seulement dans les cours (4 schémas et 9 figures au moins)"
    assert not violations, violations


def test_rsec10_parcours_mission_sans_violation(jeu, surveillee):
    """Partie créée, mission : éditeur, figure exécutée et agrandie, réponse soumise ; puis les pages de la partie."""
    from playwright.sync_api import expect

    page, violations = surveillee
    _ouvrir_sous_politique(page, jeu)
    _passer_introduction(page)
    page.locator("[data-chemin]").filter(has_text="Mutuelle Horizon Santé").click()
    _bouton(page, "Passer au cadrage").first.click()
    page.locator("#lancer").click()
    commencer = _bouton(page, "Commencer la semaine 1")
    expect(commencer.first).to_be_visible(timeout=DELAI_PARTIE)
    commencer.first.click()
    page.wait_for_url(re.compile(r"#/p/[^/]+$"))
    pid = re.search(r"#/p/([^/]+)$", page.url).group(1)

    page.goto(page.url + "/m/s1.charger")
    attendre_noyau_pret(page, pid)
    cellule = page.locator(".cellule").first
    cellule.locator(".cm-content").click()
    page.keyboard.press("Control+A")
    page.keyboard.insert_text(CODE_FIGURE)
    expect(cellule.locator(".cm-line")).to_have_count(CODE_FIGURE.count("\n") + 1)
    page.keyboard.press("Control+Enter")
    expect(cellule.locator(".so-figure img")).to_be_visible(timeout=DELAI * 4)
    assert _images_chargees(page, ".cellule .so-figure img") == 1
    cellule.locator("[data-a=agrandir]").click()
    assert _images_chargees(page, ".zoom-figure img") == 1
    page.locator(".zoom-figure").click()
    expect(page.locator(".zoom-figure")).to_have_count(0)
    page.locator("[data-a=soumettre]").click()
    expect(page.locator(".verdict").first).to_be_visible(timeout=DELAI * 4)

    for sous_page in ("", "/donnees", "/competences", "/lettre", "/ordre", "/epilogue", "/cours"):
        _aller(page, f"#/p/{pid}{sous_page}")
    assert not violations, violations


def _attentes_en_expression(source: str) -> list[int]:
    """Lignes des `wait_for_function` dont le script n'est pas une fonction fléchée écrite en clair."""
    lignes = []
    for n in ast.walk(ast.parse(source)):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "wait_for_function":
            script = n.args[0] if n.args else None
            if not (isinstance(script, ast.Constant) and re.match(r"\s*(async\s*)?\(?[\w\s,]*\)?\s*=>", str(script.value))):
                lignes.append(n.lineno)
    return lignes


def test_rsec10_les_attentes_playwright_sont_des_fonctions():
    """Sous la politique, `page.wait_for_function("expression")` échoue (EvalError) dès que la condition n'est pas déjà
    vraie au premier essai ; la forme `"(arg) => …"` passe. Vaut pour les tests et pour les outils de captures."""
    assert _attentes_en_expression('page.wait_for_function("window.v === 1")\npage.wait_for_function(f"a[{i}]")') == [1, 2]
    assert not _attentes_en_expression('page.wait_for_function("(t) => window.v === t", arg=1)')
    fichiers = [*(RACINE / "tests").glob("*.py"), *(RACINE / "outils").glob("*.py")]
    ecarts = [f"{f.relative_to(RACINE).as_posix()}:{n}" for f in fichiers
              for n in _attentes_en_expression(f.read_text(encoding="utf-8"))]
    assert not ecarts, f"attentes à écrire sous forme de fonction : {ecarts}"


# ---------------------------------------------------------------------------
# R-SEC-15 : dépendances d'exécution et de test séparées, versions figées
# ---------------------------------------------------------------------------
OUTILS_DE_TEST = {"pytest", "httpx", "playwright"}
LIGNE_FIGEE = re.compile(r"([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[^\]]+\])?==([0-9][\w.!+-]*)")
MODULE_VERS_PAQUET = {"sklearn": "scikit-learn", "imblearn": "imbalanced-learn", "starlette": "fastapi",
                      "pydantic": "fastapi", "python_multipart": "python-multipart", "cycler": "matplotlib",
                      "threadpoolctl": "scikit-learn"}
"""Modules importés sous un autre nom que leur paquet, ou apportés par un paquet direct."""


def exigences(nom: str) -> tuple[set[str], list[str]]:
    """`(paquets, options)` d'un fichier d'exigences ; une ligne de paquet sans version figée (`==`) échoue."""
    fichier = RACINE / nom
    assert fichier.is_file(), f"R-SEC-15 : {nom} absent"
    paquets, options = set(), []
    for ligne in fichier.read_text(encoding="utf-8").splitlines():
        ligne = re.sub(r"(^|\s)#.*$", "", ligne).strip()
        if not ligne:
            continue
        if ligne.startswith("-"):
            options.append(" ".join(ligne.split()))
            continue
        m = LIGNE_FIGEE.fullmatch(ligne)
        assert m, f"R-SEC-15 : version non figée dans {nom} : {ligne}"
        paquets.add(re.sub(r"[-_.]+", "-", m.group(1)).lower())
    return paquets, options


def test_rsec15_aucun_outil_de_test_chez_le_joueur():
    paquets, options = exigences("requirements.txt")
    assert not paquets & OUTILS_DE_TEST, f"installés chez le joueur : {sorted(paquets & OUTILS_DE_TEST)}"
    assert not options, f"requirements.txt ne renvoie à aucun autre fichier : {options}"


def test_rsec15_les_outils_de_test_sont_dans_requirements_dev():
    paquets, options = exigences("requirements-dev.txt")
    assert options == ["-r requirements.txt"]
    assert paquets == OUTILS_DE_TEST


def test_rsec15_requirements_couvre_les_imports_du_jeu():
    """Garde : la séparation ne retire aucun paquet dont le jeu a besoin, et le jeu n'importe aucun outil de test."""
    paquets, _ = exigences("requirements.txt")
    importes = set()
    for f in (RACINE / "mission_data").rglob("*.py"):
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Import):
                importes |= {a.name.split(".")[0] for a in n.names}
            elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
                importes.add(n.module.split(".")[0])
    tiers = {MODULE_VERS_PAQUET.get(m, m) for m in importes - set(sys.stdlib_module_names) - {"mission_data"}}
    assert "pandas" in tiers  # garde-fou : le relevé des imports a bien fonctionné
    assert not tiers & OUTILS_DE_TEST
    assert not tiers - paquets, f"importés par le jeu, absents de requirements.txt : {sorted(tiers - paquets)}"


def _section(titre: str) -> str:
    """Texte d'une section `## …` du README."""
    texte = (RACINE / "README.md").read_text(encoding="utf-8")
    m = re.search(rf"^## {re.escape(titre)}\n(.*?)(?=^## |\Z)", texte, re.S | re.M)
    assert m, f"section « {titre} » absente du README"
    return m.group(1)


def test_rsec15_le_readme_et_le_lanceur_installent_le_bon_fichier():
    assert "-m pip install -r requirements-dev.txt" in _section("Vérifier")
    for texte in (_section("Lancer sans installation"), (RACINE / "lancer.bat").read_text(encoding="utf-8")):
        assert "-r requirements.txt" in texte and "requirements-dev" not in texte
