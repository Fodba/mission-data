<#
.SYNOPSIS
Pare-feu du noyau de Mission Data : pose, ou retire, les deux règles qui bloquent le réseau du code des missions.

.DESCRIPTION
Le code que le joueur exécute dans Mission Data tourne sur une copie de l'interpréteur Python réservée à cet usage :
<dossier du jeu>\noyau-python\python.exe. Ce script pose deux règles du pare-feu Windows sur ce seul programme :
connexions sortantes bloquées et connexions entrantes bloquées (sans la seconde, Windows proposerait au joueur
d'autoriser le programme), pour tous les profils, dans le groupe « Mission Data - noyau ».
Références : R-SEC-27 (2), R-NO-15, ADR-0003 n° 3.

Ce qu'il fait, et rien d'autre :
- il retrouve ses règles par leur groupe : il ne lit, ne change et ne retire aucune autre règle, et ne touche ni aux
  profils ni à l'état du pare-feu ;
- relancé, il remplace ses règles : les deux nouvelles sont posées d'abord, les anciennes retirées ensuite, pour que
  le programme ne reste à aucun moment sans règle, même si une étape échoue ;
- il n'exécute aucun autre fichier ni programme ;
- sans droits d'administrateur, il s'arrête avant toute règle.

Le jeu ne lit jamais ces règles : à chaque démarrage du noyau, il tente une connexion et affiche ce qu'il constate
(« réseau ouvert » tant que cette connexion n'est pas refusée par le système). Ce script ne prouve donc rien à lui
seul : c'est l'indicateur du noyau, dans le jeu, qui dit si les règles sont en service.

Codes de sortie : 0, fait ; 1, droits d'administrateur absents (rien n'a changé) ; 2, échec du pare-feu.

.PARAMETER Retirer
Retire les règles du groupe « Mission Data - noyau », et elles seules.

.EXAMPLE
powershell -ExecutionPolicy Bypass -File "C:\chemin\du\jeu\outils\pare-feu-noyau.ps1"

.EXAMPLE
powershell -ExecutionPolicy Bypass -File "C:\chemin\du\jeu\outils\pare-feu-noyau.ps1" -Retirer
#>
[CmdletBinding()]
param(
  [switch]$Retirer
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# Groupe des règles du jeu : c'est par lui seul que le script retrouve ses règles. Sans caractère générique
# (* ? [ ]) : les commandes de pare-feu lisent le groupe comme un motif.
$Groupe = 'Mission Data - noyau'

# Le script est dans <dossier du jeu>\outils : le programme visé se déduit de son propre emplacement, en chemin
# absolu. Si le dossier du jeu est déplacé ou renommé, les règles visent l'ancien chemin : il faut relancer le script.
$Projet = Split-Path -Parent $PSScriptRoot
$Programme = Join-Path $Projet 'noyau-python\python.exe'

function Test-Administrateur {
  # Vrai si cette session PowerShell a les droits d'administrateur. Vérifié ici plutôt que par une exigence
  # d'élévation en tête de script, pour dire en français quoi faire quand ils manquent.
  $identite = [Security.Principal.WindowsIdentity]::GetCurrent()
  $principal = New-Object Security.Principal.WindowsPrincipal $identite
  $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Get-ReglesDuJeu {
  # Règles du groupe du jeu (aucune : rien n'est rendu, sans erreur).
  Get-NetFirewallRule -Group $Groupe -ErrorAction SilentlyContinue
}

function Add-RegleDuJeu {
  # Pose une règle de blocage sur le programme du noyau, dans le groupe du jeu, sans autre filtre (adresse, port,
  # protocole) : toute connexion du programme dans ce sens est refusée. Le nom, tiré au hasard comme le fait
  # Windows par défaut, distingue la nouvelle règle de celle qu'elle remplace.
  param([string]$Direction, [string]$Titre)
  $description = 'Mission Data : bloque le réseau du code exécuté dans les missions. ' +
    'Règle posée par outils\pare-feu-noyau.ps1 ; pour la retirer, relancer ce script avec -Retirer.'
  $null = New-NetFirewallRule -Name ([guid]::NewGuid().ToString()) -DisplayName $Titre -Description $description `
    -Group $Groupe -Direction $Direction -Action Block -Program $Programme -Profile Any -Enabled True
}

Write-Host ''
Write-Host 'Mission Data : pare-feu du noyau'
Write-Host 'Programme visé :'
Write-Host "  $Programme"
Write-Host ''

if (-not (Test-Administrateur)) {
  Write-Host 'Ce script modifie le pare-feu Windows : il doit être lancé en administrateur.' -ForegroundColor Yellow
  Write-Host "Aucune règle n'a été posée ni retirée."
  Write-Host 'Ouvrez le menu Démarrer, tapez « PowerShell », cliquez du bouton droit sur « Windows PowerShell »,'
  Write-Host "choisissez « Exécuter en tant qu'administrateur », puis relancez la même commande."
  exit 1
}

try {
  $anciennes = @(Get-ReglesDuJeu)

  if ($Retirer) {
    if ($anciennes.Count -eq 0) {
      Write-Host "Aucune règle du groupe « $Groupe » à retirer : rien n'a changé."
      exit 0
    }
    $anciennes | Remove-NetFirewallRule
    Write-Host "Règles retirées : $($anciennes.Count), toutes du groupe « $Groupe »." -ForegroundColor Green
    Write-Host 'Le code des missions peut de nouveau se connecter à Internet : le jeu affichera « réseau ouvert »'
    Write-Host 'au prochain démarrage du noyau.'
    exit 0
  }

  if (-not (Test-Path -LiteralPath $Programme)) {
    Write-Host "Ce fichier n'existe pas encore : le jeu le crée à son premier lancement." -ForegroundColor Yellow
    Write-Host "Les règles sont posées quand même ; elles s'appliqueront dès qu'il existera."
    Write-Host ''
  }

  Add-RegleDuJeu -Direction Outbound -Titre 'Mission Data - noyau (connexions sortantes)'
  Write-Host 'Règle sortante posée : les connexions du programme vers le réseau sont bloquées.'
  Add-RegleDuJeu -Direction Inbound -Titre 'Mission Data - noyau (connexions entrantes)'
  Write-Host 'Règle entrante posée : les connexions du réseau vers le programme sont bloquées.'

  if ($anciennes.Count -gt 0) {
    $anciennes | Remove-NetFirewallRule
    Write-Host "Anciennes règles du groupe remplacées : $($anciennes.Count)."
  }

  Write-Host ''
  Write-Host "Terminé : deux règles dans le groupe « $Groupe », pour tous les profils." -ForegroundColor Green
  Write-Host "Pour vérifier : dans le jeu, redémarrez le noyau d'une mission (« Redémarrer »), ou relancez le jeu."
  Write-Host "L'indicateur du noyau ne doit plus porter la mention « réseau ouvert »."
  Write-Host 'Si elle reste, les règles ne sont pas en service (pare-feu Windows désactivé, autre pare-feu,'
  Write-Host 'dossier du jeu déplacé) : le code des missions peut encore se connecter à Internet.'
  Write-Host 'Pour retirer les règles : relancez ce script avec -Retirer.'
  exit 0
}
catch {
  Write-Host ''
  Write-Host "Le pare-feu a refusé l'opération : $($_.Exception.Message)" -ForegroundColor Red
  Write-Host "Les règles du groupe « $Groupe » sont peut-être incomplètes. Relancez ce script : il remplace"
  Write-Host 'ses propres règles. Tant que le jeu affiche « réseau ouvert », le réseau du noyau est ouvert.'
  exit 2
}
