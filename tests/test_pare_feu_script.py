"""T14 : script de pare-feu du noyau `outils/pare-feu-noyau.ps1` (R-SEC-27 (2), R-NO-15, ADR-0003 n° 3).

Sans droits d'administrateur : le script est lu (arbre syntaxique de PowerShell) et exécuté sur un faux pare-feu.
Les cmdlets de pare-feu sont remplacées par des fonctions du banc (une fonction passe avant une cmdlet de même nom)
qui tiennent une liste de règles en mémoire ; aucune règle réelle n'est lue ni posée. L'essai sous la règle réelle
reste manuel (Fef, R-SEC-27 (e)).

Contrat fixé par ces tests pour le script (Codo, T14). Ce qui n'est pas écrit ici est libre.
- Emplacement : `outils/pare-feu-noyau.ps1` ; il vise `<projet>\\noyau-python\\python.exe`, le projet étant le dossier
  parent de `outils` (`$PSScriptRoot`), chemin absolu sans `..`.
- Sans paramètre : pose deux règles, sortante et entrante, action Bloquer, tous profils (`-Profile Any`), sur ce seul
  programme, sans autre filtre (adresses, ports, protocole), dans un groupe propre au jeu (`-Group`, qui contient
  « Mission Data ») ; idempotent : relancé, il laisse exactement ses deux règles (une règle ancienne de son groupe,
  sur un autre chemin, est remplacée) ; il ne touche à aucune règle d'un autre groupe, même sur le même programme.
- `-Retirer` : retire les règles de son groupe, et elles seules.
- Il ne se sert pour le pare-feu que de `New-NetFirewallRule`, `Get-NetFirewallRule` et `Remove-NetFirewallRule`
  (noms simples, sans préfixe de module), retrouve ses règles par leur groupe, ne change ni les profils ni l'état du
  pare-feu ; il n'exécute aucun autre fichier ni programme, ni code construit.
- Droits : la vérification se fait par une fonction `Test-Administrateur` du script (pas de `#Requires
  -RunAsAdministrator`) ; sans droits, il s'arrête avant toute règle, avec un message qui demande de le relancer en
  administrateur, et un code de sortie non nul. Le banc remplace cette fonction par un alias pour simuler les droits.
- Il affiche ce qu'il fait : le chemin du programme, les règles sortante et entrante posées, ou le retrait.
- Encodage : un fichier qui contient des lettres accentuées commence par la marque UTF-8 (BOM) ; sans elle,
  Windows PowerShell 5.1 lit le fichier en ANSI et les messages arrivent abîmés.
"""
from __future__ import annotations

import ctypes
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
SCRIPT = RACINE / "outils" / "pare-feu-noyau.ps1"

pytestmark = pytest.mark.skipif(sys.platform != "win32" or not shutil.which("powershell.exe"),
                                reason="script PowerShell de Windows")

COMMANDES_PARE_FEU = {"new-netfirewallrule", "get-netfirewallrule", "remove-netfirewallrule"}
COMMANDES_INTERDITES = {
    "invoke-expression", "iex", "start-process", "saps", "start", "invoke-command", "icm", "invoke-item", "ii",
    "invoke-webrequest", "iwr", "curl", "wget", "invoke-restmethod", "irm", "start-job", "start-bitstransfer",
    "netsh", "cmd", "powershell", "pwsh", "set-executionpolicy", "import-module", "ipmo", "add-type",
    "register-scheduledtask", "schtasks", "reg", "set-itemproperty", "new-itemproperty", "sc", "set-service",
    "new-service", "set-netfirewallprofile", "set-netfirewallsetting",
}
FILTRES_INTERDITS = {"remoteaddress", "remoteport", "localaddress", "localport", "protocol", "service", "package",
                     "icmptype", "interfacealias", "interfacetype", "localuser", "remoteuser", "remotemachine",
                     "owner"}

ANALYSE = r"""
param([string]$Script, [string]$Sortie)
$jetons = $null; $erreurs = $null
$arbre = [System.Management.Automation.Language.Parser]::ParseFile($Script, [ref]$jetons, [ref]$erreurs)
$commandes = @($arbre.FindAll({ param($n) $n -is [System.Management.Automation.Language.CommandAst] }, $true) |
  ForEach-Object { @{ nom = $_.GetCommandName(); invocation = "$($_.InvocationOperator)";
                      texte = $_.Extent.Text.Substring(0, [Math]::Min(160, $_.Extent.Text.Length)) } })
$fonctions = @($arbre.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $true) |
  ForEach-Object { $_.Name })
$parametres = @()
if ($arbre.ParamBlock) { $parametres = @($arbre.ParamBlock.Parameters | ForEach-Object { $_.Name.VariablePath.UserPath }) }
$eleve = [bool]($arbre.ScriptRequirements -and $arbre.ScriptRequirements.IsElevationRequired)
$res = @{ erreurs = @($erreurs | ForEach-Object { $_.Message }); commandes = $commandes; fonctions = $fonctions;
          parametres = $parametres; eleve = $eleve }
[IO.File]::WriteAllText($Sortie, (ConvertTo-Json $res -Depth 5), (New-Object Text.UTF8Encoding $false))
"""

BANC = r"""
param([string]$Script, [string]$Etat, [string]$Sortie, [switch]$Admin, [switch]$Retirer)
$global:Regles = New-Object System.Collections.ArrayList
$initiales = Get-Content -Raw -Encoding UTF8 $Etat | ConvertFrom-Json  # 5.1 : le tableau sort en un seul objet
foreach ($r in $initiales) { if ($r) { [void]$global:Regles.Add($r) } }
$global:Appels = New-Object System.Collections.ArrayList
$global:NumeroRegle = 0

function global:Lire-Arguments($liste) {
  $p = @{}; $nom = $null
  foreach ($a in $liste) {
    if ($a -is [string] -and $a -match '^-([A-Za-z]\w*):?$') { if ($nom) { $p[$nom] = 'True' }; $nom = $Matches[1] }
    elseif ($nom) { $p[$nom] = (@($a) | ForEach-Object { "$_" }) -join ','; $nom = $null }
  }
  if ($nom) { $p[$nom] = 'True' }
  $p
}
function global:Regles-Visees($p, $entree) {
  $visees = @($entree | Where-Object { $_ })
  foreach ($cle in 'Group', 'DisplayGroup', 'Name', 'DisplayName') {
    if ($p.ContainsKey($cle)) {
      $valeur = $p[$cle]
      $champ = if ($cle -eq 'DisplayGroup') { 'Group' } else { $cle }
      $visees += @($global:Regles | Where-Object { $_.$champ -like $valeur })
    }
  }
  if ($p.ContainsKey('All')) { $visees += @($global:Regles) }
  $visees
}
function global:New-NetFirewallRule {
  $p = Lire-Arguments $args
  [void]$global:Appels.Add(@{ commande = 'New-NetFirewallRule'; parametres = $p })
  $global:NumeroRegle++
  $regle = [pscustomobject]@{ Name = "banc-$($global:NumeroRegle)"; DisplayName = $p['DisplayName']; Group = $p['Group'];
    Direction = $p['Direction']; Action = $p['Action']; Program = $p['Program']; Profile = $p['Profile'];
    Enabled = $p['Enabled']; Parametres = (@($p.Keys) -join ',') }
  if ($p.ContainsKey('Name')) { $regle.Name = $p['Name'] }
  [void]$global:Regles.Add($regle)
  $regle
}
function global:Get-NetFirewallRule {
  $p = Lire-Arguments $args
  [void]$global:Appels.Add(@{ commande = 'Get-NetFirewallRule'; parametres = $p })
  if ($p.Count -eq 0 -or ($p.Count -eq 1 -and $p.ContainsKey('ErrorAction'))) { return @($global:Regles) }
  @(Regles-Visees $p @())
}
function global:Remove-NetFirewallRule {
  $p = Lire-Arguments $args
  $entree = @($input)
  [void]$global:Appels.Add(@{ commande = 'Remove-NetFirewallRule'; parametres = $p; par_le_tube = $entree.Count })
  if ($p.ContainsKey('InputObject')) { $entree += @($global:Regles | Where-Object { $_.Name -eq $p['InputObject'] }) }
  foreach ($r in @(Regles-Visees $p $entree)) {
    $trouvee = @($global:Regles | Where-Object { $_.Name -eq $r.Name })
    foreach ($t in $trouvee) { $global:Regles.Remove($t) }
  }
}
function global:Banc-Administrateur { $true }
if ($Admin) { Set-Alias -Name Test-Administrateur -Value Banc-Administrateur -Scope Global }

$code = 0
try {
  if ($Retirer) { & $Script -Retirer } else { & $Script }
  if ($LASTEXITCODE) { $code = $LASTEXITCODE }
} catch {
  Write-Output "EXCEPTION : $_"
  $code = 1
}
$res = @{ code = $code; regles = @($global:Regles); appels = @($global:Appels) }
[IO.File]::WriteAllText($Sortie, (ConvertTo-Json $res -Depth 6), (New-Object Text.UTF8Encoding $false))
exit 0
"""


def _liste(valeur) -> list:
    """ConvertTo-Json de Windows PowerShell rend un tableau d'un seul élément comme cet élément."""
    if valeur is None:
        return []
    return valeur if isinstance(valeur, list) else [valeur]


def _powershell(script: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                           "-File", str(script), *args], capture_output=True, timeout=120,
                          encoding="oem", errors="replace")


@pytest.fixture(scope="module")
def analyse(tmp_path_factory) -> dict:
    """Arbre syntaxique du script : commandes appelées, fonctions définies, paramètres, `#Requires`."""
    assert SCRIPT.is_file(), f"script absent : {SCRIPT.relative_to(RACINE)}"
    dossier = tmp_path_factory.mktemp("analyse-pare-feu")
    (dossier / "analyse.ps1").write_text(ANALYSE, encoding="ascii")
    sortie = dossier / "analyse.json"
    r = _powershell(dossier / "analyse.ps1", "-Script", str(SCRIPT), "-Sortie", str(sortie))
    assert r.returncode == 0 and sortie.is_file(), r.stdout + r.stderr
    res = json.loads(sortie.read_text(encoding="utf-8"))
    for cle in ("erreurs", "commandes", "fonctions", "parametres"):
        res[cle] = _liste(res.get(cle))
    return res


class Projet:
    """Copie du script dans un projet d'essai (`outils/`, `noyau-python/python.exe` vide), exécutée sur le faux
    pare-feu du banc. `regles` : état du faux pare-feu, conservé d'une exécution à l'autre."""

    def __init__(self, dossier: Path, regles: list[dict]):
        self.dossier = dossier
        (dossier / "outils").mkdir(parents=True)
        (dossier / "noyau-python").mkdir()
        (dossier / "noyau-python" / "python.exe").write_bytes(b"")
        shutil.copyfile(SCRIPT, dossier / "outils" / "pare-feu-noyau.ps1")
        (dossier / "banc.ps1").write_text(BANC, encoding="ascii")
        self.programme = os.path.normcase(str((dossier / "noyau-python" / "python.exe").resolve()))
        self.regles = regles
        self.n = 0

    def lancer(self, *, admin: bool = True, retirer: bool = False) -> tuple[dict, str]:
        """Exécute le script ; rend le relevé du banc (code, règles, appels) et la sortie de la console."""
        self.n += 1
        etat, sortie = self.dossier / f"etat-{self.n}.json", self.dossier / f"releve-{self.n}.json"
        etat.write_text(json.dumps(self.regles), encoding="utf-8")
        args = ["-Script", str(self.dossier / "outils" / "pare-feu-noyau.ps1"), "-Etat", str(etat), "-Sortie",
                str(sortie)] + (["-Admin"] if admin else []) + (["-Retirer"] if retirer else [])
        r = _powershell(self.dossier / "banc.ps1", *args)
        assert r.returncode == 0 and sortie.is_file(), r.stdout + r.stderr
        releve = json.loads(sortie.read_text(encoding="utf-8"))
        releve["regles"] = _liste(releve.get("regles"))
        releve["appels"] = _liste(releve.get("appels"))
        self.regles = releve["regles"]
        return releve, r.stdout + r.stderr

    def du_jeu(self) -> list[dict]:
        return [r for r in self.regles if "Mission Data" in str(r.get("Group") or "")]


AUTRE_REGLE = {"Name": "regle-de-fef", "DisplayName": "Règle de Fef", "Group": "Autre groupe", "Direction": "Outbound",
               "Action": "Allow", "Program": None, "Profile": "Any", "Enabled": "True", "Parametres": ""}
"""Règle d'un autre groupe, posée sur le même programme : le script ne doit ni la retirer ni la changer."""


@pytest.fixture()
def projet(tmp_path) -> Projet:
    assert SCRIPT.is_file(), f"script absent : {SCRIPT.relative_to(RACINE)}"
    p = Projet(tmp_path / "projet", [])
    p.regles = [dict(AUTRE_REGLE, Program=str(tmp_path / "projet" / "noyau-python" / "python.exe"))]
    return p


def _verifier_regles_du_jeu(projet: Projet) -> None:
    regles = projet.du_jeu()
    assert len(regles) == 2, f"règles du groupe du jeu : {regles}"
    assert {r["Direction"] for r in regles} == {"Outbound", "Inbound"}, regles
    assert len({r["Group"] for r in regles}) == 1, regles
    for r in regles:
        assert r["Action"] == "Block", r
        assert r["Profile"] == "Any", r
        assert r.get("Enabled") in (None, "", "True", "true", "1"), r
        assert r["Program"] and ".." not in r["Program"], r
        assert os.path.normcase(os.path.abspath(r["Program"])) == projet.programme, r
        filtres = {k.lower() for k in str(r.get("Parametres") or "").split(",") if k}
        assert not filtres & FILTRES_INTERDITS, f"règle restreinte par un filtre : {r}"


def _autre_regle_intacte(projet: Projet) -> None:
    autres = [r for r in projet.regles if r.get("Name") == "regle-de-fef"]
    assert len(autres) == 1, projet.regles
    attendu = dict(AUTRE_REGLE, Program=autres[0]["Program"])
    assert {k: autres[0].get(k) for k in attendu} == attendu, autres[0]


# ---------------------------------------------------------------------------
# Lecture du script
# ---------------------------------------------------------------------------
def test_rsec27_2_script_lisible_par_powershell(analyse):
    """Le script existe et s'analyse sans erreur de syntaxe."""
    assert not analyse["erreurs"], analyse["erreurs"]


def test_rsec27_2_encodage_utf8_avec_bom_si_accents():
    """Windows PowerShell 5.1 lit un script sans BOM en ANSI : les messages accentués arriveraient abîmés."""
    contenu = SCRIPT.read_bytes()
    if any(o > 127 for o in contenu):
        assert contenu.startswith(b"\xef\xbb\xbf"), "accents sans marque UTF-8 (BOM)"


def test_rsec27_2_n_execute_aucun_autre_fichier_ni_programme(analyse):
    """R-SEC-27 (2) : aucune commande construite (`& $x`), aucun fichier inclus (`. x`) ni lancé (chemin, `.exe`,
    `.ps1`…), aucune commande qui exécute du code ou un programme, ni change profils ou état du pare-feu."""
    fautes = []
    for c in analyse["commandes"]:
        nom = c.get("nom")
        if not nom:
            fautes.append(f"commande construite : {c['texte']}")
            continue
        n = nom.lower()
        if c.get("invocation") == "Dot":
            fautes.append(f"fichier inclus : {c['texte']}")
        if "\\" in n or "/" in n or n.endswith((".ps1", ".psm1", ".exe", ".bat", ".cmd", ".com", ".vbs", ".js")):
            fautes.append(f"fichier ou programme lancé : {c['texte']}")
        if n in COMMANDES_INTERDITES:
            fautes.append(f"commande interdite : {c['texte']}")
        if ("netfirewall" in n or "netsecurity" in n) and n not in COMMANDES_PARE_FEU:
            fautes.append(f"commande de pare-feu hors des trois permises : {c['texte']}")
    texte = SCRIPT.read_text(encoding="utf-8-sig", errors="replace")
    for motif in ("Diagnostics.Process]::Start", "ScriptBlock]::Create", "InvokeCommand", "InvokeScript",
                  "Invoke-Expression"):
        if motif.lower() in texte.lower():
            fautes.append(f"exécution de code : {motif}")
    assert not fautes, "\n".join(fautes)


def test_rsec27_2_parametre_de_retrait_et_verification_des_droits(analyse):
    """Option de retrait `-Retirer` ; droits vérifiés par `Test-Administrateur`, sans `#Requires -RunAsAdministrator`
    (le script doit pouvoir dire lui-même, en français, qu'il faut le relancer en administrateur)."""
    assert "Retirer" in analyse["parametres"], analyse["parametres"]
    assert "Test-Administrateur" in analyse["fonctions"], analyse["fonctions"]
    assert any((c.get("nom") or "").lower() == "test-administrateur" for c in analyse["commandes"]), \
        "Test-Administrateur défini mais jamais appelé"
    assert not analyse["eleve"], "#Requires -RunAsAdministrator"


# ---------------------------------------------------------------------------
# Exécution sur le faux pare-feu
# ---------------------------------------------------------------------------
def test_rsec27_2_pose_deux_regles_de_blocage_sur_la_copie_seule(projet):
    """R-SEC-27 (2) : règles sortante et entrante, Bloquer, tous profils, sur `noyau-python\\python.exe` seul, dans le
    groupe du jeu ; la règle d'un autre groupe sur le même programme reste intacte ; la console dit ce qui est fait."""
    releve, console = projet.lancer()
    assert releve["code"] == 0, console
    _verifier_regles_du_jeu(projet)
    _autre_regle_intacte(projet)
    console_min = os.path.normcase(console)
    assert projet.programme in console_min or os.path.normcase(str(Path(projet.programme))) in console_min, console
    assert "sortante" in console.lower() and "entrante" in console.lower(), console


def test_rsec27_2_idempotent_ne_remplace_que_ses_regles(projet):
    """R-SEC-27 (2) : relancé, il garde exactement ses deux règles ; une règle ancienne de son groupe (projet déplacé)
    est remplacée ; les règles d'autres groupes ne changent pas."""
    projet.lancer()
    groupe = projet.du_jeu()[0]["Group"]
    ancienne = {"Name": "ancienne", "DisplayName": "ancienne", "Group": groupe, "Direction": "Outbound",
                "Action": "Block", "Program": "D:\\ancien\\noyau-python\\python.exe", "Profile": "Any",
                "Enabled": "True", "Parametres": ""}
    projet.regles.append(ancienne)
    releve, console = projet.lancer()
    assert releve["code"] == 0, console
    _verifier_regles_du_jeu(projet)
    _autre_regle_intacte(projet)
    releve, console = projet.lancer()
    assert releve["code"] == 0, console
    _verifier_regles_du_jeu(projet)
    _autre_regle_intacte(projet)


def test_rsec27_2_retrait_de_ses_seules_regles(projet):
    """R-SEC-27 (2) : `-Retirer` retire les règles du groupe du jeu, et elles seules ; la console le dit."""
    projet.lancer()
    releve, console = projet.lancer(retirer=True)
    assert releve["code"] == 0, console
    assert projet.du_jeu() == [], projet.regles
    _autre_regle_intacte(projet)
    assert "retir" in console.lower(), console
    releve, console = projet.lancer(retirer=True)
    assert releve["code"] == 0, f"retrait sans règle à retirer : {console}"


def _est_administrateur() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


@pytest.mark.skipif(sys.platform == "win32" and _est_administrateur(), reason="session lancée en administrateur")
def test_rsec27_2_sans_droits_arret_avant_toute_regle(projet):
    """Sans droits d'administrateur (vraie vérification du script) : aucune règle posée ni retirée, message qui
    demande de relancer en administrateur, code de sortie non nul."""
    avant = json.loads(json.dumps(projet.regles))
    releve, console = projet.lancer(admin=False)
    assert releve["code"] != 0, console
    assert "administrateur" in console.lower(), console
    modifiants = [a for a in releve["appels"] if a["commande"] in ("New-NetFirewallRule", "Remove-NetFirewallRule")]
    assert not modifiants, modifiants
    assert projet.regles == avant
