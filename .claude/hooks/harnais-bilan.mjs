// Bilan du harnais (demande de Fef, 2026-12-23) : ce que les barrières ont coûté et ce qu'elles ont
// arrêté, compté par le garde-fou et par outils/revue.mjs, jamais par les agents. Un événement par
// ligne dans journaux/harnais/evenements.jsonl, versionné avec les fiches.
//
// type : `refus` et `question` (garde-fou), `accord` (la commande a tourné après une question : Fef a
// dit oui), `signale` (code non relu trouvé sur la branche de développement), `debut` et `outil` (appel
// de revue.mjs ou ouverture de worktree refusée ; `rouge` : tests ou contrôles qui ne passent pas),
// `a-tort` (blocage jugé à tort). Copie dans le dossier d'état : un git stash n'en fait pas disparaître.

import fs from 'node:fs';
import path from 'node:path';
import { ajouterAuProjet, dossierEtat, masquer } from './garde-commun.mjs';
import { DOSSIER_FICHES, etatHarnais, lireFiches, lireHarnais, ticketDeBranche, worktreeDe } from './harnais.mjs';
import { bilanSecurite } from './harnais-securite.mjs';

const FICHIER = `${DOSSIER_FICHES}/evenements.jsonl`;

/** Ticket visé par un appel, d'après --ticket, le worktree ou la branche qu'il cite ; null si rien ne le dit. */
function ticketDe(racine, texte) {
  const direct = /--(?:ticket|ajouter)[ =]["']?([A-Za-z][\w-]*)/.exec(texte)?.[1];
  if (direct) return direct;
  const branche = /\b((?:feature|fix)\/[\w.-]+)/.exec(texte)?.[1];
  const dossier = /\.claude[\\/]+worktrees[\\/]+([\w.-]+)/.exec(texte)?.[1];
  for (const b of [branche, dossier && `feature/${dossier}`, dossier && `fix/${dossier}`].filter(Boolean)) {
    const t = ticketDeBranche(racine, b);
    if (t) return t.Id;
  }
  // Worktree dont le dossier ne porte pas le nom de la branche (projet greffé).
  const f = dossier && lireFiches(racine).find((x) => path.basename(worktreeDe(racine, x.branche) || '') === dossier);
  return f ? f.ticket : null;
}

/** Note un événement. Un échec ici ne doit jamais gêner une barrière. */
export function noterEvenement(racine, evenement) {
  try {
    // Masqué champ par champ, avant l'échappement JSON qui cacherait un secret en début de ligne.
    const champs = Object.entries(evenement).map(([k, x]) => [k, typeof x === 'string' ? masquer(x) : x]);
    const ligne = masquer(`${JSON.stringify({ quand: new Date().toISOString(), ...Object.fromEntries(champs) })}\n`);
    fs.mkdirSync(etatHarnais(racine), { recursive: true });
    fs.appendFileSync(path.join(etatHarnais(racine), 'evenements.jsonl'), ligne);
    ajouterAuProjet(racine, FICHIER, ligne);
  } catch {
    /* bilan incomplet, barrière intacte */
  }
}

const fichierQuestion = (racine, id) => path.join(dossierEtat(racine), 'harnais-questions', String(id).replace(/[^\w-]/g, '_'));

/** Refus ou question du garde-fou. `regle` : identifiants de la table des règles. */
export function noterDecision(racine, { decision, agent, regle, raison, entree }) {
  try {
    if (!lireHarnais(racine)?.actif) return;
    const t = entree.tool_input || {};
    const ticket = ticketDe(racine, `${t.command || ''} ${t.file_path || ''} ${entree.cwd || ''}`);
    noterEvenement(racine, { type: decision === 'ask' ? 'question' : 'refus', agent, ticket, regle, texte: raison.replace(/\s+/g, ' ').slice(0, 160) });
    if (decision !== 'ask' || !entree.tool_use_id) return;
    const f = fichierQuestion(racine, entree.tool_use_id);
    fs.mkdirSync(path.dirname(f), { recursive: true });
    const net = (s, n) => masquer(String(s || '')).replace(/\s+/g, ' ').trim().slice(0, n);
    fs.writeFileSync(f, JSON.stringify({ agent, ticket, regle, motif: net(raison, 700), action: net(t.command || t.file_path || entree.tool_name, 300) }));
  } catch {
    /* bilan incomplet */
  }
}

/** Après une commande : si elle avait fait l'objet d'une question, Fef a dit oui. Rend true dans ce cas. */
export function noterReponse(racine, id) {
  if (!id) return false;
  const f = fichierQuestion(racine, id);
  if (!fs.existsSync(f)) return false;
  try {
    const { agent, ticket, regle } = JSON.parse(fs.readFileSync(f, 'utf8'));
    noterEvenement(racine, { type: 'accord', agent, ticket, regle });
    fs.rmSync(f, { force: true });
  } catch {
    /* bilan incomplet */
  }
  return true;
}

/**
 * Demandes posées à Fef et restées sans suite, avec leur motif exact, une seule fois chacune (games-d, 2026-12-24 :
 * Claude Code montre le motif à Fef seul ; Piloto, qui lisait « refusé », en avait inventé trois). La demande reste
 * notée : acceptée plus tard, elle compte toujours comme un accord.
 */
export function demandesSansSuite(racine, agent = 'piloto') {
  const dossier = path.join(dossierEtat(racine), 'harnais-questions');
  if (!fs.existsSync(dossier)) return [];
  return fs.readdirSync(dossier).map((n) => path.join(dossier, n)).map((f) => ({ f, t: fs.statSync(f).mtimeMs })).sort((a, b) => a.t - b.t).flatMap(({ f }) => {
    try {
      const { motif, action, ...reste } = JSON.parse(fs.readFileSync(f, 'utf8'));
      if (!motif || (reste.agent || 'piloto') !== agent) return []; // l'autre session l'attend
      fs.writeFileSync(f, JSON.stringify(reste));
      return [{ motif, action }];
    } catch {
      return [];
    }
  });
}

/** Code non relu trouvé sur la branche de développement : noté une fois, pas à chaque rappel ; null : tout est en ordre. */
export function noterSignal(racine, raison) {
  try {
    if (!lireHarnais(racine)?.actif) return;
    const f = path.join(etatHarnais(racine), 'signal');
    const texte = raison ? raison.replace(/ Rien d'autre n'avance[\s\S]*/, '').slice(0, 160) : null;
    const connu = fs.existsSync(f) ? fs.readFileSync(f, 'utf8') : null;
    if (texte === connu) return;
    if (texte === null) fs.rmSync(f, { force: true });
    else {
      fs.writeFileSync(f, texte);
      noterEvenement(racine, { type: 'signale', agent: 'piloto', ticket: null, texte });
    }
  } catch {
    /* bilan incomplet */
  }
}

/** Événements du projet, de l'archive et de sa copie, sans doublon ; une ligne illisible est sautée. */
export function lireEvenements(racine) {
  const vus = new Set();
  for (const f of [path.join(racine, FICHIER), path.join(etatHarnais(racine), 'evenements.jsonl')]) {
    if (fs.existsSync(f)) for (const l of fs.readFileSync(f, 'utf8').split(/\r?\n/)) if (l.trim()) vus.add(l);
  }
  return [...vus]
    .flatMap((l) => {
      try {
        return [JSON.parse(l)];
      } catch {
        return [];
      }
    })
    .sort((a, b) => String(a.quand).localeCompare(String(b.quand)));
}

const duree = (ms) => (ms < 90000 ? `${Math.round(ms / 1000)} s` : ms < 5400000 ? `${Math.round(ms / 60000)} min` : `${(ms / 3600000).toFixed(1).replace('.', ',')} h`);
const pluriel = (n, un, des = `${un}s`) => `${n} ${n > 1 ? des : un}`;

/** Lignes du bilan : par ticket, blocages signalés à tort, puis refus répétés. */
export function lignesBilan(racine, seul = null) {
  const tous = lireEvenements(racine).filter((e) => !seul || e.ticket === seul);
  const fiches = lireFiches(racine).filter((f) => !seul || f.ticket === seul);
  const res = [];
  const ids = [...new Set([...fiches.map((f) => f.ticket), ...tous.map((e) => e.ticket)])].filter(Boolean).sort();
  for (const id of [...ids, ...(tous.some((e) => !e.ticket) ? [null] : [])]) {
    const l = tous.filter((e) => e.ticket === id);
    const n = (type) => l.filter((e) => e.type === type).length;
    const f = fiches.find((x) => x.ticket === id);
    const outil = l.filter((e) => e.type === 'outil');
    const detail = [];
    const duHarnais = l.filter((e) => e.type === 'refus' && String(e.regle).split(',').includes('harnais')).length;
    const autres = n('refus') - duHarnais;
    const rouges = outil.filter((e) => !e.ok && e.rouge).length;
    const refusOutil = outil.filter((e) => !e.ok).length - rouges;
    const finis = new Set(outil.map((e) => e.id));
    const coupes = l.filter((e) => e.type === 'debut' && !finis.has(e.id)).length;
    if (duHarnais) detail.push(`${pluriel(duHarnais, 'refus', 'refus')} du harnais`);
    if (autres) detail.push(`${pluriel(autres, 'refus', 'refus')} d'autres règles`);
    if (refusOutil) detail.push(`${pluriel(refusOutil, 'demande refusée', 'demandes refusées')} par l'outil`);
    if (rouges) detail.push(`${rouges} fois tests ou contrôles rouges (travail normal)`);
    if (n('question')) detail.push(`${pluriel(n('question'), 'question')} à Fef : ${[n('accord') && pluriel(n('accord'), 'acceptée'), n('question') > n('accord') && `${n('question') - n('accord')} sans suite`].filter(Boolean).join(', ')}`);
    if (coupes) detail.push(`${pluriel(coupes, 'appel interrompu', 'appels interrompus')} ou en cours, durée inconnue`);
    if (!detail.length) detail.push('aucun refus, aucune question');
    if (f?.tour) detail.push(pluriel(f.tour, 'tour') + ' de revue');
    if (f?.derogation) detail.push(f.adopte && /avant la mise en route/.test(f.derogation.raison) ? 'accepté avant le harnais' : 'dérogation');
    if (f?.sans_rouge?.length) detail.push(`${pluriel(f.sans_rouge.length, 'enregistrement')} de tests sans rouge`);
    if (outil.length) detail.push(`${duree(outil.reduce((s, e) => s + (e.ms || 0), 0))} passés dans l'outil (tests compris)`);
    if (f?.debut && f.accepte) detail.push(`${duree(Date.parse(f.accepte) - Date.parse(f.debut))} des tests à l'acceptation, attentes comprises`);
    res.push(`${id || 'Hors ticket'} · ${detail.join(' · ')}`);
  }
  if (!res.length) return ['Aucun événement noté pour le moment.'];
  if (!seul) res.push(...bilanSecurite(racine));
  const signales = tous.filter((e) => e.type === 'signale');
  if (signales.length) res.push(`Code non relu arrivé sur la branche de développement, arrêté après coup : ${signales.length}`, ...signales.map((e) => `  ${e.texte}`));
  const tort = tous.filter((e) => e.type === 'a-tort');
  res.push(`Blocages signalés à tort par Piloto : ${tort.length}${tort.length ? '' : ' (0 veut dire : aucun signalé, pas : aucun)'}`, ...tort.map((e) => `  ${e.ticket || 'hors ticket'} : ${e.raison}`));
  // Même agent, même message (commits et chemins mis à part) : la consigne ne suffit pas, ou la barrière se trompe.
  const comptes = new Map();
  const commun = (t) => t.replace(/(?:[A-Za-z]:)?[^\s'"(),;]*[\\/][^\s'"(),;]*/g, '…').replace(/\b(?=[0-9a-f]*\d)[0-9a-f]{7,40}\b/g, '…');
  for (const e of tous) {
    const texte = e.type === 'refus' ? commun(e.texte) : e.type === 'outil' && !e.ok && !e.rouge ? `${e.action} : ${commun(e.texte || '')}` : null;
    if (texte) comptes.set(`${e.agent} · ${texte}`, (comptes.get(`${e.agent} · ${texte}`) || 0) + 1);
  }
  const repetes = [...comptes].filter(([, n]) => n >= 3).sort((a, b) => b[1] - a[1]);
  if (repetes.length) res.push('Répété 3 fois ou plus, à examiner (consigne insuffisante ou blocage à tort) :', ...repetes.map(([t, n]) => `  ${n} × ${t}`));
  return res;
}
