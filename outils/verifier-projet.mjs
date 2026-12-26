#!/usr/bin/env node
// Vérificateur de cohérence d'un projet agentique.
//
// Contrôle ce que la mission exige et ce que le kit suppose :
//   - structure : README, coordination, configuration (fiches, phases, plan),
//     journaux, garde-fou, outils ;
//   - concordance entre la fiche de chaque agent et sa définition réelle
//     (modèle et effort), écarts avec la répartition par défaut
//     (configuration/modeles-par-defaut.json), consignes de codo-renfort
//     identiques à celles de codo ;
//   - incarnation de Grapho conforme à configuration/projet.md ;
//   - niveau de sécurité (aucun, léger, complet) et agent Securo ;
//   - aucun marqueur {{…}} du modèle oublié ;
//   - avec --livraison : README sans section « à compléter ».
//
// Sortie : une ligne par contrôle (✓ réussi, ✗ erreur, ⚠ avertissement,
// ℹ information). Code de sortie 1 s'il y a au moins une erreur.
//
// Usage : node outils/verifier-projet.mjs [--racine <dossier>] [--livraison]

import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { correspond, lireFiche as lireFicheHarnais, lireHarnais } from '../.claude/hooks/harnais.mjs';
import { defautDuReglage, reglageDocuments } from '../.claude/hooks/harnais-documents.mjs';
import { contradictionsRun, defautsPlan } from '../.claude/hooks/harnais-plan.mjs';
import { DOSSIER_MEMOIRE, memoireReglee } from './memoire.mjs';
import { commandesDe, conseilsSuite, couvertureSuite, fichiersSuivis, oubliesSuite, texteIllisibles, texteOublies } from '../.claude/hooks/harnais-suite.mjs';
import { LIGNE_SEVERITE, niveauEcrit, reglagesSecurite } from '../.claude/hooks/harnais-securite.mjs';
import { ROLES, decouperDefinition, lireDefauts, lireDefinition, lireFiche, rolesDuProjet } from './modeles.mjs';

/**
 * Fichiers du projet, chemins relatifs avec « / » : suivis, ou nouveaux et pas ignorés. Pourquoi git : parcourir
 * les environnements Python et .tmp/ prenait plus de deux minutes chez ClaudeUI (2026-12-23). Sans dépôt git, parcours.
 */
function fichiersDuProjet(racine) {
  const r = spawnSync('git', ['-C', racine, 'ls-files', '-z', '--cached', '--others', '--exclude-standard'], { encoding: 'utf8', maxBuffer: 1e8 });
  if (r.status === 0) return [...new Set(r.stdout.split('\0'))].filter((p) => p && !p.startsWith('.claude/worktrees/') && fs.statSync(path.join(racine, p), { throwIfNoEntry: false })?.isFile());
  const res = [];
  const parcourir = (rel) => {
    for (const e of fs.readdirSync(path.join(racine, rel), { withFileTypes: true })) {
      const p = rel ? `${rel}/${e.name}` : e.name;
      if (!e.isDirectory()) res.push(p);
      else if (!['.git', 'node_modules'].includes(e.name) && p !== '.claude/worktrees') parcourir(p);
    }
  };
  parcourir('');
  return res;
}

const DEFAUT_CODEX = 'défaut du CLI Codex';

function options(argv) {
  const o = { racine: process.cwd(), livraison: false };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === '--racine') o.racine = argv[++i];
    else if (argv[i] === '--livraison') o.livraison = true;
    else throw new Error(`option inconnue : ${argv[i]}`);
  }
  o.racine = path.resolve(o.racine);
  return o;
}

function main() {
  const o = options(process.argv.slice(2));
  const R = o.racine;
  const lignes = [];
  let erreurs = 0;
  let avertissements = 0;
  const ok = (t) => lignes.push(`✓ ${t}`);
  const ko = (t) => {
    lignes.push(`✗ ${t}`);
    erreurs++;
  };
  const att = (t) => {
    lignes.push(`⚠ ${t}`);
    avertissements++;
  };
  const info = (t) => lignes.push(`ℹ ${t}`);
  const existe = (p) => fs.existsSync(path.join(R, p));
  const lire = (p) => fs.readFileSync(path.join(R, p), 'utf8');

  // --- Configuration de lancement -----------------------------------------
  const valeur = (contenu, cle) => new RegExp(`^\\| ${cle} \\| (.+?) \\|\\s*$`, 'm').exec(contenu)?.[1]?.trim() ?? null;
  const projet = existe('configuration/projet.md') ? lire('configuration/projet.md') : '';
  const moteur = (valeur(projet, 'Moteur de Grapho') || '').toLowerCase();
  const nbCodo = Number(/^(\d+)/.exec(valeur(projet, 'Nombre de Codo') || '')?.[1] || 0);
  const codex = moteur === 'codex';

  // --- Structure -----------------------------------------------------------
  const obligatoires = [
    'README.md',
    'CLAUDE.md',
    '.claude/settings.json',
    '.claude/hooks/garde.mjs',
    '.claude/hooks/garde-commun.mjs',
    '.claude/hooks/garde-git.mjs',
    '.claude/hooks/garde-suivi.mjs',
    '.claude/hooks/journal-agents.mjs',
    '.claude/hooks/garde-heures.mjs',
    '.claude/hooks/heures-lues.mjs',
    '.claude/hooks/fiche-garde-fou.mjs',
    '.claude/hooks/regles-garde-fou.json',
    '.claude/hooks/zones.json',
    '.claude/agents/piloto.md',
    '.claude/agents/libre.md',
    'outils/barre.mjs',
    '.claude/agents/concepto.md',
    '.claude/agents/testo.md',
    '.claude/agents/codo.md',
    '.claude/agents/codo-renfort.md',
    '.claude/agents/executo.md',
    '.claude/agents/securo.md',
    'configuration/projet.md',
    'configuration/modeles-par-defaut.json',
    'configuration/phases.md',
    'configuration/plan.md',
    'configuration/agents/piloto.md',
    'configuration/agents/concepto.md',
    'configuration/agents/grapho.md',
    'configuration/agents/testo.md',
    'configuration/agents/codo.md',
    'configuration/agents/executo.md',
    'configuration/agents/securo.md',
    'coordination/PROTOCOLE.md',
    'coordination/commun.md',
    'coordination/piloto.md',
    'coordination/concepto.md',
    'coordination/grapho.md',
    'coordination/testo.md',
    'coordination/executo.md',
    'coordination/securo.md',
    ...Array.from({ length: nbCodo }, (_, i) => `coordination/codo-${i + 1}.md`),
    'outils/veille-coordination.mjs',
    'outils/etat-run.mjs',
    'outils/verifier-projet.mjs',
    'outils/attendre-fef.mjs',
    'outils/modeles.mjs',
    'outils/modele-agent.mjs',
    'outils/reglages.mjs',
    'outils/reglage-projet.mjs',
    'outils/variantes-grapho.json',
    'outils/worktree.mjs',
    'outils/branches.mjs',
    'outils/memoire.mjs',
    'outils/lancer.mjs',
    'outils/journal-global.mjs',
    'outils/revue.mjs',
    '.claude/hooks/harnais.mjs',
    '.claude/hooks/harnais-recette.mjs',
    '.claude/hooks/harnais-suite.mjs',
    '.claude/hooks/harnais-documents.mjs',
    '.claude/hooks/harnais-securite.mjs',
    '.claude/hooks/harnais-exigences.mjs',
    '.claude/hooks/harnais-conception.mjs',
    '.claude/hooks/harnais-autonomie.mjs',
    '.claude/hooks/harnais-modeles.mjs',
    '.claude/hooks/harnais-plan.mjs',
    '.claude/hooks/harnais-version.mjs',
    '.claude/hooks/questions-en-file.mjs',
    '.claude/hooks/message-puis-fenetre.mjs',
    'outils/questions.mjs',
    'configuration/harnais.json',
    'configuration/points-mineurs.md',
    ...(codex
      ? ['AGENTS.md', 'configuration/codex.json', 'outils/grapho-codex.mjs', 'outils/releve-grapho.mjs', '.claude/agents/grapho-releve.md']
      : ['.claude/agents/grapho.md']),
  ];
  const manquants = obligatoires.filter((p) => !existe(p));
  manquants.forEach((p) => ko(`manquant : ${p}`));
  if (!manquants.length) ok(`structure : ${obligatoires.length} fichiers obligatoires présents`);

  // Greffe sur un projet existant : les versions du kit posées à côté (<fichier>.kit) doivent être fusionnées puis supprimées.
  const aFusionner = fichiersDuProjet(R).filter((p) => p.endsWith('.kit'));
  aFusionner.forEach((p) => ko(`greffe : ${p} à fusionner dans ${p.slice(0, -4)}, puis à supprimer`));

  if (!['codex', 'claude'].includes(moteur)) ko('configuration/projet.md : « Moteur de Grapho » doit valoir Codex ou Claude');
  // Sécurité : en vigueur dans harnais.json ; un projet d'avant garde son niveau (configuration/phases.md).
  try {
    const s = reglagesSecurite(R);
    if (!s.ancien) {
      const affichee = LIGNE_SEVERITE.exec(projet)?.[1].trim() || 'absente';
      if (affichee.startsWith(`${s.severite} `) || affichee === s.severite) info(`sécurité : ${s.severite}${s.ajustee ? ', ajustée' : ''}, ${s.risques.length} risque(s) accepté(s)`);
      else ko(`configuration/projet.md : « Sévérité de sécurité » affiche « ${affichee} », en vigueur : ${s.severite}`);
    } else if (niveauEcrit(R)) info(`niveau de sécurité : ${s.niveau} (d'avant la sévérité ajustable : node outils/revue.mjs conseil)`);
    else ko('configuration/projet.md : « Niveau de sécurité » doit valoir aucun, léger ou complet');
  } catch (e) {
    ko(`sécurité : ${e.message}`);
  }
  if (!existe('journaux') || !fs.readdirSync(path.join(R, 'journaux')).some((f) => /^run-.*\.md$/.test(f))) {
    ko('manquant : journal de run (journaux/run-<date>.md)');
  }
  if (codex && existe('.claude/agents/grapho.md')) {
    ko('Grapho est incarné par Codex : .claude/agents/grapho.md ne doit pas exister (son travail ne passe à Claude que par la relève, sous-agent grapho-releve)');
  }
  if (nbCodo < 2) att('moins de 2 Codo : la mission en demande au moins 2 si le projet prévoit beaucoup de code');

  // --- Réglages : Piloto et garde-fou -----------------------------------------
  if (existe('.claude/settings.json')) {
    let s = {};
    try {
      s = JSON.parse(lire('.claude/settings.json'));
    } catch {
      ko('.claude/settings.json illisible');
    }
    const garde = JSON.stringify(s.hooks?.PreToolUse || []).includes('garde.mjs');
    if (s.agent !== 'piloto') ko('.claude/settings.json : "agent" doit valoir "piloto" (la session principale est Piloto)');
    // Absente : projet d'avant l'option, le réglage de Claude Code s'applique.
    if (!['boolean', 'undefined'].includes(typeof s.promptSuggestionEnabled)) ko('.claude/settings.json : promptSuggestionEnabled doit valoir true ou false (node outils/reglage-projet.mjs --suggestions oui|non)');
    if (!garde) ko('.claude/settings.json : le garde-fou n\'est pas branché sur PreToolUse');
    if (s.agent === 'piloto' && garde) ok('session principale = Piloto, garde-fou branché');
    const pre = s.hooks?.PreToolUse?.find((h) => JSON.stringify(h).includes('garde.mjs'));
    if (pre) {
      const couvre = (outil) => { try { return new RegExp(`^(${pre.matcher})$`).test(outil); } catch { return false; } };
      const manquants = ['Read', 'Write', 'Edit', 'NotebookEdit', 'Glob', 'Grep', 'Bash', 'PowerShell', 'Monitor', 'EnterWorktree', 'ExitWorktree', 'Agent', 'Task'].filter((x) => !couvre(x));
      if (manquants.length) ko(`.claude/settings.json : le garde-fou ne couvre pas ${manquants.join(', ')}`);
      if (!couvre('mcp__serveur__outil')) ko('.claude/settings.json : le garde-fou ne couvre pas les outils MCP (mcp__.*)');
      if (!pre.hooks?.some((h) => h.onFailure === 'block')) ko('.claude/settings.json : le garde-fou doit bloquer l\'action s\'il échoue (onFailure: "block")');
    }
    for (const evenement of ['PostToolUse', 'PostToolUseFailure']) {
      const h = s.hooks?.[evenement]?.find((x) => JSON.stringify(x).includes('garde.mjs'));
      let couvreShell = false;
      try { couvreShell = !!h && ['Bash', 'PowerShell'].every((o) => new RegExp(`^(${h.matcher})$`).test(o)); } catch { /* matcher invalide */ }
      if (!couvreShell) ko(`.claude/settings.json : le contrôle après coup du garde-fou n'est pas branché sur ${evenement} (Bash et PowerShell)`);
    }
    // Marques DÉBUT / FIN des journaux : elles arrêtent et réarment l'alerte de silence de la veille.
    for (const evenement of ['SubagentStart', 'SubagentStop']) {
      const h = s.hooks?.[evenement]?.find((x) => JSON.stringify(x).includes('journal-agents.mjs'));
      let couvre = false;
      try { couvre = !!h && ['codo', 'testo', 'concepto', 'executo', 'securo', 'Explore'].every((r) => new RegExp(h.matcher).test(r)); } catch { /* matcher invalide */ }
      if (!couvre) ko(`.claude/settings.json : les marques DÉBUT/FIN des journaux ne sont pas branchées sur ${evenement}`);
    }
    // Le garde-fou compte aussi les reprises d'agents (agents_paralleles).
    if (!s.hooks?.PreToolUse?.some((x) => JSON.stringify(x).includes('garde.mjs') && ['Agent', 'SendMessage'].every((o) => new RegExp(`^(${x.matcher})$`).test(o)))) ko(".claude/settings.json : garde.mjs doit examiner Agent et SendMessage (nombre d'agents en parallèle)");
    if (!JSON.stringify(s.hooks?.Stop || []).includes('message-puis-fenetre.mjs')) ko('.claude/settings.json : message-puis-fenetre.mjs doit suivre la fin de chaque réponse (Stop), sinon Fef devrait répondre avant chaque fenêtre');
    // Fiche du garde-fou : donnée à Piloto au démarrage, à la reprise et après
    // compactage, et à chaque sous-agent à son lancement.
    for (const [evenement, valeurs] of [['SessionStart', ['startup', 'resume', 'clear', 'compact']], ['SubagentStart', ['codo', 'codo-renfort', 'testo', 'concepto', 'executo', 'securo', 'grapho']]]) {
      const h = s.hooks?.[evenement]?.find((x) => JSON.stringify(x).includes('fiche-garde-fou.mjs'));
      let couvre = false;
      try { couvre = !!h && valeurs.every((x) => new RegExp(`^(${h.matcher})$`).test(x)); } catch { /* matcher invalide */ }
      if (!couvre) ko(`.claude/settings.json : la fiche du garde-fou n'est pas donnée sur ${evenement} (${valeurs.join(', ')})`);
    }
    if (!JSON.stringify(s.hooks?.PreToolUse || []).includes('journal-agents.mjs')) ko('.claude/settings.json : journal-agents.mjs doit suivre les lancements d\'agents (PreToolUse, outil Agent)');
    // Agents arrêtés sans rendre la main (TaskStop de Piloto, session relancée) :
    // sans ces marques FIN, l'alerte de silence revient pour un agent arrêté.
    for (const [evenement, valeur] of [['PostToolUse', 'TaskStop'], ['SessionStart', 'startup']]) {
      const h = s.hooks?.[evenement]?.find((x) => JSON.stringify(x).includes('journal-agents.mjs'));
      let couvre = false;
      try { couvre = !!h && new RegExp(`^(${h.matcher})$`).test(valeur); } catch { /* matcher invalide */ }
      if (!couvre) ko(`.claude/settings.json : journal-agents.mjs doit poser FIN aux agents arrêtés (${evenement}, ${valeur})`);
    }
  }

  // --- Modèles : définitions, fiches, répartition par défaut -------------------
  // Chaque rôle Claude : la définition (.claude/agents/) et la fiche
  // (configuration/agents/) doivent concorder ; un écart avec la répartition
  // par défaut est une information (choix de Fef, raison dans l'historique).
  const defauts = existe('configuration/modeles-par-defaut.json') ? lireDefauts(path.join(R, 'configuration/modeles-par-defaut.json')) : {};
  let concordants = 0;
  for (const role of rolesDuProjet(codex ? 'codex' : 'claude')) {
    const def = `.claude/agents/${role}.md`;
    const fic = `configuration/agents/${ROLES[role].fiche}.md`;
    if (!existe(def) || !existe(fic)) continue;
    const d = lireDefinition(R, role);
    const f = lireFiche(R, role);
    let bon = true;
    for (const [k, nom] of [['modele', 'modèle'], ['effort', 'effort']]) {
      if (d[k] !== f[k]) {
        ko(`${role} : ${nom} ${d[k] ?? 'absent'} dans ${def}, ${f[k] ?? 'absent'} dans la fiche ${fic}`);
        bon = false;
      }
    }
    if (bon) concordants++;
    const p = defauts[role];
    if (p && (p.modele !== d.modele || p.effort !== d.effort)) {
      info(`${role} : ${d.modele}/${d.effort} au lieu de ${p.modele}/${p.effort} (répartition par défaut) ; raison dans l'historique de ${fic}`);
    }
    // Consigne de Fef (2026-11-11) : un agent sur Fable travaille en effort
    // medium (ou low) pour économiser les jetons.
    if (/^claude-fable-/.test(d.modele || '') && !['medium', 'low'].includes(d.effort)) {
      att(`${role} : effort ${d.effort ?? 'absent'} ; la consigne de Fef demande medium pour les agents Fable (économie de jetons)`);
    }
  }
  if (!memoireReglee(R)) att(`mémoire de projet (${DOSSIER_MEMOIRE}/) pas réglée pour ce dossier : projet créé avant elle, déplacé ou cloné. Fef lance, projet à l'arrêt : node <kit>/outils/memoire-projet.mjs "${R}"`);
  if (existe('configuration/harnais.json')) {
    try {
      const h = lireHarnais(R);
      const n = JSON.parse(fs.readFileSync(path.join(R, 'configuration', 'harnais.json'), 'utf8')).agents_paralleles;
      if (!Number.isInteger(n) || n < 1) ko('configuration/harnais.json : agents_paralleles doit être un entier positif');
      if (h.actif) ok(`harnais actif, ${h.agents_paralleles} agent(s) en parallèle au plus`);
      else info('harnais désactivé (configuration/harnais.json) : tests, revues et merges ne sont pas contrôlés');
      if (h.actif && !existe('configuration/lancer.json')) info("configuration/lancer.json absent : aucune variable d'isolement. Si le produit lit ou écrit un dossier de la machine (réglages, documents, archives), déclare-le avant tout essai");
      const docs = reglageDocuments(h);
      if (defautDuReglage(h)) ko(defautDuReglage(h));
      if (h.documents === undefined || h.documents === null) info('configuration/harnais.json : réglage « documents » absent, rien ne vérifie que README, docs et commentaires suivent le code');
      for (const [k, l] of Object.entries(docs || {})) for (const m of l) if (k !== 'archives' && !fichiersSuivis(R).some((f) => correspond(f, [m]))) att(`configuration/harnais.json : documents.${k}, « ${m} » ne désigne aucun fichier`);
      const oublies = oubliesSuite(R, h);
      if (oublies.length) att(`configuration/harnais.json : ${texteOublies(oublies)}`);
      const sansControle = commandesDe(h).length && texteIllisibles(couvertureSuite(commandesDe(h), fichiersSuivis(R), h.hors_suite || []));
      if (sansControle) info(sansControle);
      for (const l of conseilsSuite(h, fichiersSuivis(R), undefined, lireFicheHarnais(R, 'recette')?.suite?.faites)) att(`configuration/harnais.json : ${l}`);
    } catch (e) {
      ko(e.message);
    }
  }
  if (existe('configuration/plan.md')) for (const l of [...defautsPlan(lire('configuration/plan.md')), ...contradictionsRun(R)]) att(l);
  if (existe('.claude/agents/codo.md') && existe('.claude/agents/codo-renfort.md')) {
    const corps = (p) => decouperDefinition(lire(p)).corps;
    if (corps('.claude/agents/codo.md') !== corps('.claude/agents/codo-renfort.md')) {
      ko('codo-renfort : consignes différentes de celles de codo (.claude/agents/) ; les deux définitions doivent avoir le même corps, seul l\'en-tête change');
    }
  }
  if (codex && existe('configuration/codex.json') && existe('configuration/agents/grapho.md')) {
    let c = {};
    try {
      c = JSON.parse(lire('configuration/codex.json'));
    } catch {
      ko('configuration/codex.json illisible');
    }
    const texteGrapho = lire('configuration/agents/grapho.md');
    const f = {
      modele: /\*\*Modèle\*\* : `([^`]+)`/.exec(texteGrapho)?.[1] ?? null,
      effort: /\*\*Effort\*\* : `([^`]+)`/.exec(texteGrapho)?.[1] ?? null,
    };
    let bon = true;
    for (const [k, nom] of [['modele', 'modèle'], ['effort', 'effort']]) {
      const reel = c[k] ?? DEFAUT_CODEX;
      if (reel !== f[k]) {
        ko(`grapho : ${nom} ${reel} dans configuration/codex.json, ${f[k] ?? 'absent'} dans la fiche configuration/agents/grapho.md`);
        bon = false;
      }
    }
    if (bon) concordants++;
    if (typeof c.budget_appels === 'number' && c.appels >= c.budget_appels) att(`Codex : budget atteint (${c.appels}/${c.budget_appels})`);
    if (c.appel_en_cours) att(`Codex : appel n° ${c.appel_en_cours.numero} resté en cours (coupure ?) — voir outils/etat-run.mjs`);

    // Une relève active est un changement de modèle, donc inscrite dans
    // l'historique de la fiche (la concordance de grapho-releve est contrôlée
    // plus haut, avec les autres rôles).
    const texteFiche = texteGrapho;
    if (c.releve) {
      att(`Grapho relevé par Claude depuis le ${c.releve.depuis} (${c.releve.raison})`);
      if (!/relève de Codex/.test(texteFiche)) {
        ko(`grapho : relève active depuis le ${c.releve.depuis} mais absente de l'historique de la fiche (passer par outils/releve-grapho.mjs --debut)`);
      }
    }
  }
  if (concordants) ok(`modèles : fiches et définitions concordent (${concordants} agents)`);

  // --- Marqueurs oubliés ---------------------------------------------------
  const restes = fichiersDuProjet(R).filter((p) => {
    if (/(^|\/)(worktrees|sessions)\//.test(p) || p === 'outils/variantes-grapho.json') return false; // les deux moteurs de Grapho, tels que le kit les livre
    const nom = path.basename(p);
    if (/\{\{[A-Z_]+\}\}/.test(nom)) return true;
    if (!/\.(md|mjs|js|json|css|html|txt)$/i.test(nom)) return false;
    // Documents écrits par le projet : un marqueur cité entre accents graves n'est pas un oubli (ClaudeUI).
    const texte = fs.readFileSync(path.join(R, p), 'utf8');
    return /\{\{[A-Z_]+\}\}/.test(/^(docs|journaux|coordination|recette|graphisme)\/.*\.md$/i.test(p) ? texte.replace(/`[^`\n]*`/g, '') : texte);
  });
  restes.forEach((p) => ko(`marqueur du modèle non remplacé dans ${p}`));
  if (!restes.length) ok('aucun marqueur du modèle oublié');

  // --- README ---------------------------------------------------------------
  if (existe('README.md')) {
    const readme = lire('README.md');
    if (!/^#{2,3} Lancer sans installation\s*$/m.test(readme)) ko('README.md : section « Lancer sans installation » absente (exigence de la mission)');
    const aCompleter = (readme.match(/\*À compléter/g) || []).length;
    if (aCompleter) {
      const texte = `README.md : ${aCompleter} ${aCompleter > 1 ? 'sections' : 'section'} encore « à compléter »`;
      if (o.livraison) ko(texte);
      else info(texte);
    } else {
      ok('README.md complet');
    }
  }

  lignes.push(`Vérification : ${erreurs} ${erreurs > 1 ? 'erreurs' : 'erreur'}, ${avertissements} ${avertissements > 1 ? 'avertissements' : 'avertissement'}.`);
  process.stdout.write(lignes.join('\n') + '\n');
  process.exitCode = erreurs ? 1 : 0;
}

try {
  main();
} catch (e) {
  process.stderr.write(`verifier-projet : ${e.message}\n`);
  process.exitCode = 2;
}
