// Réglages de l'équipe en cours de projet (demande de Fef, 2026-12-22) : moteur de Grapho, nombre de Codo, budget,
// modèle et effort de Codex, cadrage, suggestions de message. Partagé par outils/reglage-projet.mjs, par le garde-fou, qui montre l'avant et
// l'après à Fef, et par le générateur du kit. La sécurité a son outil (revue.mjs securite), les modèles des agents
// Claude aussi (modele-agent.mjs).
//
// Tout est calculé avant la première écriture ; un seul empêchement, et rien n'est écrit. Un échec en route remet les
// fichiers comme ils étaient. L'outil ne commite pas : c'est à Piloto.

import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { brancheDeveloppement } from './branches.mjs';
import { ErreurModele, ecrireFichier, ficheModifiee, lignesHistorique, lireDefauts } from './modeles.mjs';
import { agentsActifs, estFait, ticketsDuPlan } from '../.claude/hooks/harnais.mjs';
import { dossierEtat } from '../.claude/hooks/garde-commun.mjs';

export const DEFAUT_CODEX = 'défaut du CLI Codex';
export const LIMITES = { codo: [1, 8], budget: [1, 200] };
/** Même contrôle à la création : ces valeurs vont telles quelles dans la commande de Codex. */
export const MODELE_CODEX = /^[\w.:/-]{1,60}$/;
export const EFFORTS_CODEX = ['minimal', 'low', 'medium', 'high', 'xhigh'];
const VARIANTES = 'outils/variantes-grapho.json';
const PROJET = 'configuration/projet.md';
const FICHE = 'configuration/agents/grapho.md';
const CODEX = 'configuration/codex.json';
const HISTORIQUE = '## Réglages changés en cours de projet';
const deux = (n) => String(n).padStart(2, '0');
const jour = (d = new Date()) => `${d.getFullYear()}-${deux(d.getMonth() + 1)}-${deux(d.getDate())}`;
const nomsCodo = (n) => Array.from({ length: n }, (_, i) => `Codo-${i + 1}`).join(', ');

/** Fichiers des deux moteurs de Grapho, marqueurs compris : un projet n'a sur place que ceux du sien. */
export function empaqueterVariantes(dossier) {
  const lister = (d, base = d) => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? lister(path.join(d, e.name), base) : [path.relative(base, path.join(d, e.name)).split(path.sep).join('/')])).sort();
  const lire = (nom) => Object.fromEntries(lister(path.join(dossier, nom)).map((f) => [f, fs.readFileSync(path.join(dossier, nom, f), 'utf8').replace(/\r\n/g, '\n')]));
  return `${JSON.stringify({ codex: lire('grapho-codex'), claude: lire('grapho-claude') }, null, 1)}\n`;
}
function variantes(racine) {
  // Lancé depuis le kit (ClaudeUI) : les fichiers du kit lui-même.
  const duKit = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'variantes');
  if (fs.existsSync(duKit)) return JSON.parse(empaqueterVariantes(duKit));
  const f = path.join(racine, VARIANTES);
  if (!fs.existsSync(f)) throw new ErreurModele(`${VARIANTES} absent : ce projet a été créé avant cet outil, mets d'abord son kit à jour`);
  return JSON.parse(fs.readFileSync(f, 'utf8'));
}

const lireTexte = (racine, f) => fs.readFileSync(path.join(racine, f), 'utf8');
const existe = (racine, f) => fs.existsSync(path.join(racine, f));
const motifLigne = (nom) => new RegExp(`^(\\|\\s*${nom}\\s*\\|)([^|\\r\\n]*)(\\|[ \\t]*\\r?)$`, 'gm');
function cellule(projet, nom) {
  const l = [...projet.matchAll(motifLigne(nom))];
  if (l.length !== 1) throw new ErreurModele(`${PROJET} : une ligne « ${nom} » attendue, ${l.length} trouvée(s)`);
  return l[0][2].trim();
}

/**
 * Suggestions de message de Claude Code (texte gris proposé après une réponse ; demande de Fef, 2026-12-25). Chacune
 * coûte une requête absente des transcriptions. Seule source : la clé promptSuggestionEnabled de .claude/settings.json.
 * Une variable CLAUDE_CODE_ENABLE_PROMPT_SUGGESTION posée sur la machine passe avant elle.
 */
const REGLAGES_CLAUDE = '.claude/settings.json';
const CLE_SUGGESTIONS = 'promptSuggestionEnabled';
function lireSuggestions(racine) {
  try {
    const v = JSON.parse(lireTexte(racine, REGLAGES_CLAUDE))[CLE_SUGGESTIONS];
    return typeof v === 'boolean' ? (v ? 'oui' : 'non') : null;
  } catch {
    return null; // absent ou illisible : le vérificateur le dit, lire les autres réglages reste possible
  }
}
/** Le texte de settings.json avec les suggestions activées ou non ; aucun autre caractère ne change. */
export function poserSuggestions(texte, actives) {
  let avant;
  try {
    avant = JSON.parse(texte);
  } catch {
    throw new ErreurModele(`${REGLAGES_CLAUDE} illisible : à réparer d'abord`);
  }
  const nl = texte.includes('\r\n') ? '\r\n' : '\n';
  const nouveau = CLE_SUGGESTIONS in avant
    ? texte.replace(new RegExp(`("${CLE_SUGGESTIONS}"\\s*:\\s*)(true|false)`), `$1${actives}`)
    : texte.replace(/\{[ \t]*(\r?\n)?/, `{${nl}  "${CLE_SUGGESTIONS}": ${actives}${Object.keys(avant).length ? ',' : ''}${nl}`);
  // Une clé du même nom ailleurs dans le fichier tromperait le remplacement : on le vérifie au lieu de le supposer.
  const { [CLE_SUGGESTIONS]: pose, ...reste } = JSON.parse(nouveau);
  const { [CLE_SUGGESTIONS]: _, ...attendu } = avant;
  if (pose !== actives || JSON.stringify(reste) !== JSON.stringify(attendu)) throw new ErreurModele(`${REGLAGES_CLAUDE} : ${CLE_SUGGESTIONS} à changer à la main`);
  return nouveau;
}

/** Réglages en vigueur. */
export function lireReglages(racine) {
  const projet = lireTexte(racine, PROJET);
  const grapho = cellule(projet, 'Moteur de Grapho').toLowerCase();
  if (!['codex', 'claude'].includes(grapho)) throw new ErreurModele(`${PROJET} : « Moteur de Grapho » doit valoir Codex ou Claude`);
  const codo = Number(/^\d+/.exec(cellule(projet, 'Nombre de Codo'))?.[0]);
  if (!Number.isInteger(codo)) throw new ErreurModele(`${PROJET} : « Nombre de Codo » illisible`);
  const r = { grapho, codo, cadrage: cellule(projet, 'Mode de cadrage'), suggestions: lireSuggestions(racine) };
  if (grapho === 'codex') {
    const c = JSON.parse(lireTexte(racine, CODEX));
    Object.assign(r, { budget: c.budget_appels, appels: c.appels, 'codex-modele': c.modele, 'codex-effort': c.effort, appel_en_cours: c.appel_en_cours || null, releve: c.releve || null });
  }
  return r;
}

const TITRES = { grapho: 'Moteur de Grapho', codo: 'Nombre de Codo', budget: 'Budget Codex', 'codex-modele': 'Modèle de Codex', 'codex-effort': 'Effort de Codex', cadrage: 'Mode de cadrage', suggestions: 'Suggestions de message' };
export const SUGGESTIONS_SANS_CHOIX = 'réglage de Claude Code';
const montrer = (k, v) => (v === null || v === undefined ? (k.startsWith('codex') ? DEFAUT_CODEX : k === 'suggestions' ? SUGGESTIONS_SANS_CHOIX : 'sans objet') : k === 'grapho' ? { codex: 'Codex', claude: 'Claude' }[v] : k === 'budget' ? `${v} appels` : String(v));

/** Options → valeurs demandées, vérifiées ; lève ErreurModele. */
function lireDemande(o) {
  const d = {};
  const entier = (k, [min, max]) => {
    const n = Number(o[k]);
    if (!Number.isInteger(n) || n < min || n > max) throw new ErreurModele(`--${k === 'budget' ? 'budget-codex' : k} attend un entier de ${min} à ${max}`);
    return n;
  };
  const parmi = (k, l) => {
    if (!l.includes(o[k])) throw new ErreurModele(`--${k} vaut ${l.join(' ou ')}, pas « ${o[k]} »`);
    return o[k];
  };
  if (o.grapho !== undefined) d.grapho = parmi('grapho', ['codex', 'claude']);
  if (o.cadrage !== undefined) d.cadrage = parmi('cadrage', ['humain', 'autonome']);
  if (o.suggestions !== undefined) d.suggestions = parmi('suggestions', ['oui', 'non']);
  if (o.codo !== undefined) d.codo = entier('codo', LIMITES.codo);
  if (o.budget !== undefined) d.budget = entier('budget', LIMITES.budget);
  if (o['codex-modele'] !== undefined) {
    if (o['codex-modele'] !== 'defaut' && !MODELE_CODEX.test(o['codex-modele'])) throw new ErreurModele('--codex-modele : lettres, chiffres, . : / _ - seulement, ou « defaut »');
    d['codex-modele'] = o['codex-modele'] === 'defaut' ? null : o['codex-modele'];
  }
  if (o['codex-effort'] !== undefined) d['codex-effort'] = parmi('codex-effort', [...EFFORTS_CODEX, 'defaut']) === 'defaut' ? null : o['codex-effort'];
  return d;
}

const messagesOuverts = (racine, id) => (existe(racine, `coordination/${id}.md`) ? lireTexte(racine, `coordination/${id}.md`).match(/^Statut\s*:\s*(ouvert|pris|bloqué|en cours)(?![\p{L}])/gimu) || [] : []).length;
const enCours = (t) => !estFait(t) && !/^(à faire|bloqu|annul|report|abandon)/i.test((t['État'] || '').trim());
const sorti = (t) => estFait(t) || /^(annul|report|abandon)|version suivante/i.test((t['État'] || '').trim());
const aLui = (t, nom) => (t.Agent || '').split(/\s*[,+&]\s*/).some((x) => x.toLowerCase() === nom.toLowerCase());

/**
 * Ce qui retient un Codo qu'on retire. Pas ses messages : dans les vrais projets, une vingtaine reste « ouvert » une
 * fois le travail rendu ; ils sont signalés.
 */
function occupe(racine, i) {
  const [nom, id] = [`Codo-${i}`, `codo-${i}`];
  const tickets = ticketsDuPlan(racine).filter((t) => aLui(t, nom) && !sorti(t)).map((t) => t.Id);
  const journal = existe(racine, `journaux/${id}.md`) ? lireTexte(racine, `journaux/${id}.md`).split(/\r?\n/).filter((l) => /^- \d{2}:\d{2} · /.test(l)).at(-1) : null;
  return [
    ...(tickets.length ? [`${tickets.join(', ')} à son nom dans le plan (donne-les à un autre Codo)`] : []),
    ...(journal && !/· FIN\b/.test(journal) ? ['son journal ne se termine pas par FIN'] : []),
  ].map((x) => `${nom} : ${x}`);
}

/** Un sous-agent Grapho est-il au travail ? */
function graphoAuTravail(racine) {
  let connus = {};
  try {
    connus = JSON.parse(fs.readFileSync(path.join(dossierEtat(racine), 'journaux-agents.json'), 'utf8')).agents || {};
  } catch {
    /* aucun agent suivi */
  }
  return Object.keys(agentsActifs(racine)).some((id) => String(connus[id] || '').startsWith('grapho'));
}
const git = (racine, ...a) => {
  try {
    return execFileSync('git', ['-C', racine, ...a], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], env: { ...process.env, GIT_OPTIONAL_LOCKS: '0' } }).trim();
  } catch {
    return null;
  }
};

/**
 * Tout ce que la demande changerait, sans rien écrire :
 * { reglages: [{ nom, avant, apres }], fichiers: Map(chemin → texte, ou null pour retirer), aFaire: [phrase], refus: [phrase] }.
 */
export function prevoir(racine, o) {
  const demande = lireDemande(o);
  const actuels = lireReglages(racine);
  const change = Object.keys(demande).filter((k) => demande[k] !== (actuels[k] ?? (k.startsWith('codex') ? null : undefined)));
  if (!Object.keys(demande).length) throw new ErreurModele('aucun réglage demandé (--grapho, --codo, --budget-codex, --codex-modele, --codex-effort, --cadrage, --suggestions)');
  if (!change.length) throw new ErreurModele('ces réglages sont déjà en vigueur : rien à changer');
  const apres = { ...actuels, ...demande };
  const p = { reglages: [], fichiers: new Map(), aFaire: [], refus: [] };
  const lire = (f) => (p.fichiers.has(f) ? p.fichiers.get(f) : lireTexte(racine, f));
  const ligne = (nom, valeur) => {
    const t = lire(PROJET);
    cellule(t, nom);
    p.fichiers.set(PROJET, t.replace(motifLigne(nom), (_, a, __, c) => `${a} ${valeur} ${c}`));
  };
  /** Phrase d'un document : remplacée si elle est comme le kit l'a écrite, sinon laissée à Piloto. */
  const phrase = (f, motif, remplace, quoi) => {
    const t = lire(f);
    if (motif.test(t)) p.fichiers.set(f, t.replace(motif, remplace));
    else p.aFaire.push(`${f} : ${quoi}, texte modifié par le projet, à mettre à jour à la main`);
  };
  const raison = String(o.raison || '').replace(/[\s\p{Cc}]+/gu, ' ').replace(/\|/g, '/').trim();
  const date = jour();

  const dev = brancheDeveloppement(racine);
  const branche = git(racine, 'rev-parse', '--abbrev-ref', 'HEAD');
  if (branche !== dev) p.refus.push(`la copie principale est sur ${branche || 'aucune branche'}, pas sur ${dev}`);
  const versClaude = change.includes('grapho') && apres.grapho === 'claude';
  const versCodex = change.includes('grapho') && apres.grapho === 'codex';
  const deCodex = change.filter((k) => ['budget', 'codex-modele', 'codex-effort'].includes(k));
  if (apres.grapho === 'claude' && ['budget', 'codex-modele', 'codex-effort'].some((k) => k in demande)) throw new ErreurModele('Grapho est incarné par Claude : les réglages de Codex sont sans objet');
  if (actuels.grapho === 'codex' && (deCodex.length || versClaude)) {
    // Seul le prochain appel de Grapho clôt un appel resté en cours : on ne sait pas d'ici si Codex tourne encore.
    if (actuels.appel_en_cours) p.refus.push(`l'appel Codex n° ${actuels.appel_en_cours.numero} (${actuels.appel_en_cours.debut}) est en cours, ou a été coupé : il sera clos par le prochain appel de Grapho`);
    if (actuels.releve) p.refus.push(`Grapho est relevé par Claude depuis le ${actuels.releve.depuis} : termine d'abord la relève (node outils/releve-grapho.mjs --fin)`);
  }
  if ('budget' in demande && !versCodex && demande.budget < actuels.appels) p.refus.push(`budget de ${demande.budget} appels, ${actuels.appels} déjà faits`);

  if (change.includes('grapho')) {
    if (graphoAuTravail(racine)) p.refus.push('un sous-agent Grapho est au travail');
    const ouverts = ticketsDuPlan(racine).filter((t) => (t.Agent || '').split(/\s*[,+&]\s*/).some((x) => /^grapho/i.test(x)) && enCours(t)).map((t) => t.Id);
    if (ouverts.length) p.refus.push(`tickets de Grapho en cours : ${ouverts.join(', ')}`);
  }
  if (demande.codo < actuels.codo) for (let i = demande.codo + 1; i <= actuels.codo; i++) p.refus.push(...occupe(racine, i));

  // --- Moteur de Grapho -------------------------------------------------------
  if (change.includes('grapho')) {
    const v = variantes(racine);
    if (versCodex) Object.assign(apres, { budget: demande.budget ?? 6, 'codex-modele': demande['codex-modele'] ?? null, 'codex-effort': demande['codex-effort'] ?? null });
    const defauts = lireDefauts(path.join(racine, 'configuration', 'modeles-par-defaut.json'));
    const marqueurs = {
      DATE: date, BUDGET_CODEX: String(apres.budget ?? ''), ORIGINE_GRAPHO: 'répartition par défaut du kit',
      CODEX_MODELE: apres['codex-modele'] || DEFAUT_CODEX, CODEX_EFFORT: apres['codex-effort'] || DEFAUT_CODEX,
      CODEX_MODELE_JSON: JSON.stringify(apres['codex-modele'] ?? null), CODEX_EFFORT_JSON: JSON.stringify(apres['codex-effort'] ?? null),
      MODELE_GRAPHO: defauts.grapho.modele, EFFORT_GRAPHO: defauts.grapho.effort, MODELE_GRAPHO_RELEVE: defauts['grapho-releve'].modele, EFFORT_GRAPHO_RELEVE: defauts['grapho-releve'].effort,
    };
    const rendre = (t) => {
      const r = t.replace(/\{\{([A-Z_]+)\}\}/g, (m, k) => marqueurs[k] ?? m);
      const reste = /\{\{[A-Z_]+\}\}/.exec(r);
      if (reste) throw new Error(`marqueur inconnu ${reste[0]}`);
      return r;
    };
    const historique = lignesHistorique(lireTexte(racine, FICHE));
    for (const f of Object.keys(v[actuels.grapho])) {
      if (f === FICHE || !existe(racine, f)) continue;
      // Retiré, mais retrouvable : git le garde, à condition qu'il soit commité tel qu'il est (codex.json est archivé).
      if (f !== CODEX && (git(racine, 'status', '--porcelain', '--', f) !== '' || git(racine, 'ls-files', '--', f) === '')) p.refus.push(`${f} serait retiré alors qu'il n'est pas commité tel quel : commite-le d'abord`);
      if (f === 'AGENTS.md' && lireTexte(racine, f).replace(/\r\n/g, '\n') !== v.codex[f]) p.aFaire.push('AGENTS.md gardé : il diffère de celui du kit et peut porter des consignes propres au projet, à trier');
      else p.fichiers.set(f, null);
    }
    if (versClaude) p.fichiers.set(`configuration/archives/codex-${date}-${crypto.createHash('sha256').update(lireTexte(racine, CODEX)).digest('hex').slice(0, 6)}.json`, lireTexte(racine, CODEX));
    for (const [f, texte] of Object.entries(v[apres.grapho])) {
      if (f === FICHE) continue;
      const rendu = rendre(texte);
      if (existe(racine, f) && !p.fichiers.has(f) && lireTexte(racine, f).replace(/\r\n/g, '\n') !== rendu) {
        p.fichiers.set(`${f}.kit`, rendu);
        p.aFaire.push(`${f} existe déjà dans le projet : version du kit posée à côté (${f}.kit), à fusionner puis à supprimer`);
      } else p.fichiers.set(f, rendu);
    }
    const nom = { codex: 'Codex', claude: 'Claude' };
    const [mo, ef] = versCodex ? [marqueurs.CODEX_MODELE, marqueurs.CODEX_EFFORT] : [marqueurs.MODELE_GRAPHO, marqueurs.EFFORT_GRAPHO];
    const fiche = rendre(v[apres.grapho][FICHE]);
    // Historique d'avant, puis le passage : la ligne « création du projet » du modèle serait fausse.
    p.fichiers.set(FICHE, fiche.replace(/(\n## Historique des modèles\n\n(?:\|.*\n){2})[\s\S]*$/, (_, tete) => `${tete}${[...historique, `| ${date} | \`${mo}\` | \`${ef}\` | passage de ${nom[actuels.grapho]} à ${nom[apres.grapho]} : ${raison || 'sans raison'} |`].join('\n')}\n`));
    if (versClaude && !existe(racine, 'journaux/grapho.md')) p.fichiers.set('journaux/grapho.md', enteteJournal('Grapho'));
    ligne('Moteur de Grapho', nom[apres.grapho]);
    if (versCodex) p.aFaire.push('Grapho repart avec un compteur d\'appels à zéro et une session neuve : le premier brief désigne la charte et les maquettes existantes');
  } else if (deCodex.length) {
    const c = JSON.parse(lireTexte(racine, CODEX));
    Object.assign(c, { modele: apres['codex-modele'] ?? null, effort: apres['codex-effort'] ?? null, budget_appels: apres.budget });
    p.fichiers.set(CODEX, `${JSON.stringify(c, null, 2)}\n`);
    if (deCodex.some((k) => k !== 'budget')) p.fichiers.set(FICHE, ficheModifiee(lire(FICHE), 'grapho', apres['codex-modele'] || DEFAUT_CODEX, apres['codex-effort'] || DEFAUT_CODEX, date, raison || 'sans raison', 'grapho.md'));
  }
  if (change.includes('budget') || change.includes('grapho')) {
    const texte = apres.grapho === 'codex' ? `${apres.budget} appels` : 'sans objet (Grapho incarné par Claude)';
    ligne('Budget Codex', texte);
    phrase('configuration/phases.md', /(Le budget du projet \()[^,\n]*(, dans `configuration\/codex\.json`\))/, (_, a, b) => `${a}${texte}${b}`, 'budget de Codex');
    if (apres.grapho === 'codex' && !versCodex) phrase(FICHE, /(budget de )\d+( appels pour le projet)/, (_, a, b) => `${a}${apres.budget}${b}`, 'ligne Économie');
    if (apres.grapho === 'codex' && apres.budget !== 6) p.aFaire.push('configuration/phases.md : répartition des appels, écrite pour 6, à adapter');
  }

  // --- Nombre de Codo ---------------------------------------------------------
  if (change.includes('codo')) {
    const n = apres.codo;
    ligne('Nombre de Codo', `${n} (${nomsCodo(n)})`);
    phrase('configuration/agents/codo.md', /en \d+ instances? \([^)\n]*\)/, () => `en ${n} instance${n > 1 ? 's' : ''} (${nomsCodo(n)})`, 'nombre d\'instances');
    for (let i = actuels.codo + 1; i <= n; i++) {
      // Un Codo déjà venu puis retiré retrouve sa boîte et son journal.
      if (!existe(racine, `coordination/codo-${i}.md`)) p.fichiers.set(`coordination/codo-${i}.md`, enteteBoite(`Codo-${i}`));
      if (!existe(racine, `journaux/codo-${i}.md`)) p.fichiers.set(`journaux/codo-${i}.md`, enteteJournal(`Codo-${i}`));
    }
    for (let i = n + 1; i <= actuels.codo; i++) if (messagesOuverts(racine, `codo-${i}`)) p.aFaire.push(`coordination/codo-${i}.md : ${messagesOuverts(racine, `codo-${i}`)} message(s) jamais marqué(s) « fait », vérifie que rien n'attend`);
    if (n < actuels.codo) p.aFaire.push(`boîtes et journaux des Codo retirés gardés en archive (${Array.from({ length: actuels.codo - n }, (_, i) => `codo-${n + 1 + i}.md`).join(', ')})`);
    if (n > actuels.codo) p.aFaire.push('le nombre d\'agents qui travaillent en même temps ne change pas (agents_paralleles de configuration/harnais.json)');
  }
  if (change.includes('cadrage')) ligne('Mode de cadrage', apres.cadrage);
  if (change.includes('suggestions')) {
    p.fichiers.set(REGLAGES_CLAUDE, poserSuggestions(lire(REGLAGES_CLAUDE), apres.suggestions === 'oui'));
    p.aFaire.push('suggestions de message : le changement vaut à la prochaine session ouverte dans le projet');
  }

  // Un changement de moteur emporte les réglages de Codex : dits seulement s'ils ont été demandés.
  p.reglages = change.map((k) => ({ nom: TITRES[k], cle: k, avant: montrer(k, actuels[k]), apres: montrer(k, apres[k]) }));
  p.fichiers.set(PROJET, ajouterHistorique(lire(PROJET), p.reglages.map((r) => `| ${date} | ${r.nom} | ${r.avant} | ${r.apres} | ${raison || 'sans raison'} |`)));
  return p;
}

export const enteteBoite = (nom) => `# Boîte de ${nom}\n\nMessages adressés à ${nom}. Format : \`coordination/PROTOCOLE.md\`.\n`;
export const enteteJournal = (nom) => `# Journal de ${nom}\n\nTenu en temps réel par ${nom} : une ligne « - HH:MM · action » par étape, « - HH:MM · FIN : … » en fin de tâche (voir \`coordination/PROTOCOLE.md\`).\n\n`;

/** Lignes ajoutées au tableau des réglages changés de projet.md, créé avant « Besoin » s'il manque. */
function ajouterHistorique(texte, lignes) {
  const nl = texte.includes('\r\n') ? '\r\n' : '\n';
  const l = texte.split(/\r?\n/);
  let i = l.indexOf(HISTORIQUE);
  if (i === -1) {
    const besoin = l.findIndex((x) => /^## Besoin\s*$/.test(x));
    i = besoin === -1 ? l.length : besoin;
    l.splice(i, 0, HISTORIQUE, '', '| Date | Réglage | Avant | Après | Raison |', '|---|---|---|---|---|', '');
  }
  while (!l[i].startsWith('|')) i++;
  while (l[i]?.startsWith('|')) i++;
  l.splice(i, 0, ...lignes);
  return l.join(nl);
}

/** Aucun élément du chemin n'est un lien : une écriture sortirait du projet. */
function sansLien(racine, f) {
  const parties = f.split('/');
  for (let i = 1; i <= parties.length; i++) {
    const s = fs.lstatSync(path.join(racine, ...parties.slice(0, i)), { throwIfNoEntry: false });
    if (s?.isSymbolicLink() || (s?.isFile() && s.nlink > 1)) throw new ErreurModele(`${parties.slice(0, i).join('/')} est un lien : rien n'est écrit`);
  }
}

/** Écrit ce que `prevoir` a calculé, tout ou rien. */
export function appliquer(racine, p) {
  if (p.refus.length) throw new ErreurModele(p.refus.join(' ; '));
  const chemins = [...p.fichiers.keys()];
  chemins.forEach((f) => sansLien(racine, f));
  const avant = new Map(chemins.map((f) => [f, existe(racine, f) ? fs.readFileSync(path.join(racine, f)) : null]));
  const poser = (f, contenu) => {
    const cible = path.join(racine, f);
    if (contenu === null) return fs.rmSync(cible, { force: true });
    fs.mkdirSync(path.dirname(cible), { recursive: true });
    if (!fs.existsSync(cible)) fs.writeFileSync(cible, contenu, { flag: 'wx' });
    else ecrireFichier(cible, contenu);
  };
  const faits = [];
  try {
    // Retraits en dernier : une coupure laisse des fichiers en trop, jamais un fichier manquant.
    for (const f of [...chemins.filter((x) => p.fichiers.get(x) !== null), ...chemins.filter((x) => p.fichiers.get(x) === null)]) {
      faits.push(f);
      poser(f, p.fichiers.get(f));
    }
  } catch (e) {
    for (const f of faits.reverse()) poser(f, avant.get(f));
    throw e;
  }
}
