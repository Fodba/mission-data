// Plan et pointeur de reprise à jour avant d'ouvrir un worktree ou de lancer un agent (2026-12-23). Avant, ce n'était
// qu'une consigne : quatre tickets de Mission Data mergés étaient encore « à faire » au plan le jour même.
//
// Seuls les tickets qui ont une fiche sont comparés : ceux d'avant le harnais, aux états écrits librement, ne bloquent
// rien. Tout ce qui est demandé s'écrit dans deux fichiers que Piloto tient déjà : une coupure ne laisse rien de coincé.
// Limite : que le pointeur ait changé se vérifie, qu'il dise vrai reste un jugement.

import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { estFait, etatHarnais, git, lireFiches, lireHarnais, surDeveloppement, tableau, ticketsDuPlan } from './harnais.mjs';
import { brancheDeveloppement } from '../../outils/branches.mjs';

const MERGES_LUS = 20;
const A_FAIRE = /^à faire(?![^|]*(report|suivante|plus tard))/i;
const EN_REVUE = { revue: 'revue', corrections: 'corrections', code: 'code' };
const COMMENCE = /^(tests|code|sécurité|revue|corrections|en cours)(?![\p{L}])/iu;
const lire = (racine, ...f) => {
  try {
    return fs.readFileSync(path.join(racine, ...f), 'utf8');
  } catch {
    return '';
  }
};

/**
 * Lignes du plan qu'un lecteur (garde-fou, etat-run, ClaudeUI) comprend de travers : une phrase par défaut. Constat du
 * 2026-12-24 : trois tickets de ClaudeUI sans colonne Branche, « fait » lu comme leur agent, donc jamais comptés faits.
 * `genants` : sans les tickets lus comme terminés, qu'une case décalée plus loin ne trompe plus.
 */
export function defautsPlan(contenu, { genants = false } = {}) {
  const r = [];
  const cause = (d) => (d.colonnes < d.attendues ? 'une case manque, même vide (« | | »)' : 'une barre | de trop ; dans un texte, elle s\'écrit \\|');
  const relever = (titre, nom) => {
    const decalees = [];
    const rangs = tableau(contenu, titre, decalees);
    const termine = (d) => rangs.some((x) => Object.values(x)[0] === d.premiere && /^faite?(?![\p{L}])/iu.test((x['État'] || '').trim()));
    for (const d of decalees) if (!genants || !termine(d)) r.push(`plan, ${nom(d.premiere)} : ${d.colonnes} colonnes au lieu de ${d.attendues}, ${cause(d)}`);
    return rangs.filter((x) => !decalees.some((d) => d.premiere === Object.values(x)[0]));
  };
  relever('Phases', (p) => `phase ${p}`);
  for (const t of relever('Tickets', (id) => id || 'ligne sans identifiant')) {
    if (genants && estFait(t)) continue;
    if (/^(fait|faite|à faire|bloqué|annulé|reporté)(?![\p{L}])/iu.test(t.Agent || '')) r.push(`plan, ${t.Id} : « ${t.Agent.slice(0, 60)} » dans la colonne Agent, c'est un état : écris-le dans la colonne État`);
  }
  return r;
}

/**
 * Tickets « à faire » dont la branche a son worktree ouvert, si aucun autre ticket de cette branche n'est commencé ou
 * bloqué. Ne comptent pas : la copie principale (premier bloc), la branche de développement, un dossier effacé à la main.
 */
function ouvertsAFaire(racine, tickets) {
  const ouvertes = new Set();
  for (const bloc of (git(racine, 'worktree', 'list', '--porcelain') || '').split(/\r?\n\r?\n/).slice(1)) {
    const dossier = /^worktree (.+)$/m.exec(bloc)?.[1].trim();
    const branche = /^branch refs\/heads\/(.+)$/m.exec(bloc)?.[1].trim();
    if (dossier && branche && fs.existsSync(dossier)) ouvertes.add(branche);
  }
  ouvertes.delete(brancheDeveloppement(racine));
  const lancee = (t) => COMMENCE.test((t['État'] || '').trim()) || /(?<!\p{L})bloqué/iu.test(t['État'] || '');
  const vues = new Set();
  return tickets.filter((t) => {
    if (!ouvertes.has(t.Branche) || vues.has(t.Branche) || !A_FAIRE.test((t['État'] || '').trim())) return false;
    vues.add(t.Branche);
    return !tickets.some((a) => a.Branche === t.Branche && lancee(a));
  });
}

/**
 * État du run et phases qui contredisent les tickets : une phrase par point. Signalé, jamais bloquant : changer l'état du
 * run est un choix (« lancé » laisse Piloto avancer seul). ClaudeUI affichait « le run attend ta validation » pendant
 * qu'une équipe corrigeait un défaut.
 */
export function contradictionsRun(racine) {
  const contenu = lire(racine, 'configuration', 'plan.md');
  const tickets = tableau(contenu, 'Tickets').filter((t) => t.Id);
  const etatPhase = new Map(tableau(contenu, 'Phases').map((p) => [p.Phase, (p['État'] || '').toLowerCase()]));
  const run = /^\|\s*État du run\s*\|\s*([^|]*?)\s*\|/m.exec(lire(racine, 'configuration', 'projet.md'))?.[1] || '';
  const enCours = tickets.filter((t) => COMMENCE.test((t['État'] || '').trim()) && t.Branche && git(racine, 'rev-parse', '--verify', '--quiet', `refs/heads/${t.Branche}`));
  const r = [];
  const attente = /^(en attente de validation|livré)/i.test(run);
  if (attente && enCours.length) r.push(`configuration/projet.md, État du run : « ${run.slice(0, 60)} » alors que ${enCours.map((t) => t.Id).join(', ')} avance ; écris l'état réel (« lancé » si Fef a demandé la suite)`);
  for (const [n, e] of etatPhase) {
    const ici = enCours.filter((t) => t.Phase === n);
    if (ici.length && !e.startsWith('en cours')) r.push(`plan, phase ${n} : « ${e} » alors que ${ici.map((t) => t.Id).join(', ')} avance ; écris « en cours »`);
  }
  if (/^(en attente de validation|livré)/i.test(run) && etatPhase.get('5') === 'à faire') r.push(`plan, phase 5 : « à faire » alors que le run est « ${run.slice(0, 60)} » ; écris où en est la recette`);
  return r;
}

/** Section « Pointeur de reprise » d'un journal de run, ou null. */
function pointeur(texte) {
  const l = (texte || '').split(/\r?\n/);
  const debut = l.findIndex((x) => /^## Pointeur de reprise/i.test(x));
  if (debut === -1) return null;
  const fin = l.findIndex((x, i) => i > debut && /^## /.test(x));
  return l.slice(debut + 1, fin === -1 ? undefined : fin).join('\n').trim();
}

/** Dernier merge d'un ticket relu sur la branche de développement : { sha, ticket, quand }, ou null. */
function dernierMerge(racine, dev, fiches) {
  const relus = new Map(fiches.flatMap((f) => (f.acceptes || []).map((a) => [a, f.ticket])));
  if (!relus.size) return null;
  for (const l of (git(racine, 'log', '--first-parent', '--merges', `-n${MERGES_LUS}`, '--date=format:%d/%m %H:%M', '--format=%H %cd|%P', `refs/heads/${dev}`) || '').split('\n').filter(Boolean)) {
    const [tete, parents] = l.split('|');
    const [avant, apporte] = parents.split(' ');
    const sha = tete.slice(0, tete.indexOf(' '));
    // Le commit accepté lui-même, ou suivi de merges de la branche de développement.
    const id = (git(racine, 'rev-list', `${avant}..${apporte}`) || '').split('\n').find((c) => relus.has(c));
    if (id) return { sha, ticket: relus.get(id), quand: tete.slice(tete.indexOf(' ') + 1) };
  }
  return null;
}

/** Texte du pointeur au dernier contrôle réussi, et merge d'alors : { merge, empreinte }. */
const fichierVu = (racine) => path.join(etatHarnais(racine), 'pointeur-vu.json');
function lireVu(racine) {
  try {
    return JSON.parse(fs.readFileSync(fichierVu(racine), 'utf8'));
  } catch {
    return {};
  }
}
const empreinte = (t) => crypto.createHash('sha256').update(t).digest('hex');

/** Pointeur du journal de run le plus récent, face au dernier merge de ticket : { run, m, texte, perime }, ou null. */
function etatPointeur(racine, dev, fiches) {
  const m = dernierMerge(racine, dev, fiches);
  const dossier = path.join(racine, 'journaux');
  const run = m && fs.readdirSync(dossier).filter((x) => /^run-\d{4}-\d{2}-\d{2}.*\.md$/.test(x)).sort().at(-1);
  const texte = run ? pointeur(fs.readFileSync(path.join(dossier, run), 'utf8')) : null;
  if (texte === null) return null;
  // Même texte que dans le commit du merge, ou qu'au contrôle d'avant ce merge (il n'était pas encore commité) : il ne
  // peut pas en parler.
  const vu = lireVu(racine);
  return { run, m, texte, perime: texte === pointeur(git(racine, 'show', `${m.sha}:journaux/${run}`)) || (vu.merge !== m.sha && vu.empreinte === empreinte(texte)) };
}

/** Ce qui contredit les fiches dans le plan et le journal de run : une phrase par point, avec ce qu'il faut écrire. */
export function retardsPlan(racine, { retenir = false } = {}) {
  if (!lireHarnais(racine)?.actif || !surDeveloppement(racine)) return [];
  const dev = brancheDeveloppement(racine);
  const dansDev = (x) => git(racine, 'merge-base', '--is-ancestor', x, `refs/heads/${dev}`) !== null;
  const plan = new Map(ticketsDuPlan(racine).map((t) => [t.Id, t]));
  const fiches = lireFiches(racine);
  const r = defautsPlan(lire(racine, 'configuration', 'plan.md'), { genants: true });
  // Avant la première revue, un ticket n'a pas de fiche : son worktree ouvert dit qu'il est commencé.
  const commences = fiches.filter((f) => EN_REVUE[f.etat]).map((f) => f.ticket);
  for (const t of ouvertsAFaire(racine, [...plan.values()])) if (!commences.includes(t.Id)) r.push(`plan, colonne État de ${t.Id} : son worktree est ouvert, écris « tests » (aujourd'hui « ${t['État'].slice(0, 60)} »), ou « bloqué » s'il attend`);
  for (const f of fiches) {
    const t = plan.get(f.ticket);
    if (t?.['État'] === undefined) continue; // retiré du plan, ou tableau sans colonne État
    const ecrit = `(aujourd'hui « ${t['État'].slice(0, 60)} »)`;
    if (f.etat === 'accepte') {
      if (!estFait(t) && f.commit && dansDev(f.commit)) r.push(`plan, colonne État de ${f.ticket} : il est mergé, écris « fait (mergé ${f.commit.slice(0, 7)}) » ${ecrit}`);
    } else if (EN_REVUE[f.etat]) {
      if (A_FAIRE.test(t['État'].trim())) r.push(`plan, colonne État de ${f.ticket} : il est commencé, écris « ${EN_REVUE[f.etat]} » ${ecrit}`);
      // « fait » sans revue acceptée ; branche disparue ou déjà mergée (code accepté par Fef) : rien à redire.
      else if (estFait(t) && git(racine, 'rev-parse', '--verify', '--quiet', `refs/heads/${f.branche}`) && !dansDev(`refs/heads/${f.branche}`)) r.push(`plan, colonne État de ${f.ticket} : sa revue n'est pas finie et ${f.branche} n'est pas mergée, écris « ${EN_REVUE[f.etat]} » ${ecrit}`);
    }
  }
  const p = etatPointeur(racine, dev, fiches);
  if (p?.perime) r.push(`journaux/${p.run}, « Pointeur de reprise » : inchangé depuis le merge de ${p.m.ticket} (${p.m.quand}), écris ce qui est fait, ce qui est en cours et la prochaine action`);
  // Tout est à jour : ce texte ne pourra plus servir pour le merge suivant.
  else if (p && !r.length && retenir) {
    const vu = { merge: p.m.sha, empreinte: empreinte(p.texte) };
    if (JSON.stringify(vu) !== JSON.stringify(lireVu(racine))) {
      fs.mkdirSync(etatHarnais(racine), { recursive: true });
      fs.writeFileSync(fichierVu(racine), JSON.stringify(vu));
    }
  }
  return r;
}

/** Raison de ne rien ouvrir ni lancer, ou null. */
export function barrierePlan(racine) {
  const r = retardsPlan(racine, { retenir: true });
  return r.length ? `Harnais : le plan (configuration/plan.md) ou le journal de run n'est pas à jour, une coupure maintenant ferait perdre le fil. ${r.join(' · ')}. Écris-le, puis relance la même commande.` : null;
}

const EN_TETE = /^### (\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2})(?::\d{2})? · (.+?) → (.+?) · (.+)$/;
const OUVERT = /^(Statut\s*:\s*)(ouvert|pris|à faire|à lire|à traiter|nouveau|en cours)\s*$/i;
const JOUR = 24 * 3600 * 1000;

/**
 * Passe à « fait » les messages dont tous les tickets cités dans l'objet sont terminés ; rend leur nombre. Appelé à la
 * fermeture d'un worktree mergé. Personne ne le faisait à la main : 360 messages « ouverts » dans la boîte de Piloto
 * (ClaudeUI). Restent tels quels : les messages de Fef, à Fef (même parmi d'autres) ou du garde-fou, ceux « bloqués »,
 * et ceux de moins d'un jour, peut-être pas lus : ticket d'une autre branche, ou destinataire autre que Piloto.
 * `echecs` reçoit les boîtes qui n'ont pas pu être traitées : elles n'arrêtent pas les autres.
 * Écriture sur place, à la même longueur : un message ajouté au même moment par un agent n'est jamais écrasé.
 */
export function cloreMessages(racine, { branche, maintenant = new Date(), echecs = [] } = {}) {
  const dev = brancheDeveloppement(racine);
  const tickets = ticketsDuPlan(racine);
  const finis = new Set(tickets.filter(estFait).map((t) => t.Id));
  for (const f of lireFiches(racine)) if (!finis.has(f.ticket) && f.etat === 'accepte' && f.commit && git(racine, 'merge-base', '--is-ancestor', f.commit, `refs/heads/${dev}`) !== null) finis.add(f.ticket);
  const deLaBranche = new Set(tickets.filter((t) => t.Branche === branche).map((t) => t.Id));
  const ids = tickets.map((t) => t.Id);
  const cites = (objet) => ids.filter((id) => new RegExp(`(?<![\\w-])${id.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?![\\w-])`).test(objet));
  const dossier = path.join(racine, 'coordination');
  let n = 0;
  const clore = (fichier) => {
    const octets = fs.readFileSync(fichier);
    const aEcrire = [];
    let attendu = false; // un en-tête à clore vient d'être lu : sa ligne Statut est la première ligne non vide
    let cloture = false;
    // Ligne par ligne sur les octets : un caractère mal encodé ne décale pas les positions.
    for (let debut = 0, fin; debut < octets.length; debut = fin + 1) {
      fin = octets.indexOf(10, debut);
      if (fin === -1) fin = octets.length;
      const ligne = octets.toString('utf8', debut, fin).replace(/\r$/, '');
      if (/^\s*(```|~~~)/.test(ligne)) cloture = !cloture;
      const m = cloture ? null : EN_TETE.exec(ligne);
      const s = attendu ? OUVERT.exec(ligne) : null;
      if (m) {
        const [, a, mo, j, h, mi, de, vers, objet] = m;
        const t = cites(objet);
        const recent = maintenant - new Date(a, mo - 1, j, h, mi) < JOUR;
        const luParPiloto = /^Piloto$/i.test(vers.trim());
        attendu = !/\b(Fef|Garde-fou)\b/i.test(de) && !/\bFef\b/i.test(vers) && t.length > 0 && t.every((id) => finis.has(id) && (!recent || (luParPiloto && deLaBranche.has(id))));
      } else if (s) {
        aEcrire.push([debut + Buffer.byteLength(s[1]), s[2]]);
        attendu = false;
      } else if (ligne.trim()) attendu = false;
    }
    if (!aEcrire.length) return;
    const fd = fs.openSync(fichier, 'r+');
    try {
      for (const [ou, valeur] of aEcrire) {
        const long = Buffer.byteLength(valeur);
        const lu = Buffer.alloc(long);
        fs.readSync(fd, lu, 0, long, ou);
        if (lu.toString('utf8') !== valeur) continue; // fichier changé entre-temps
        fs.writeSync(fd, 'fait'.padEnd(long), ou);
        n++;
      }
    } finally {
      fs.closeSync(fd);
    }
  };
  for (const e of fs.existsSync(dossier) ? fs.readdirSync(dossier, { withFileTypes: true }) : []) {
    if (!e.isFile() || !e.name.endsWith('.md') || e.name === 'PROTOCOLE.md') continue;
    try {
      clore(path.join(dossier, e.name));
    } catch (x) {
      echecs.push(`coordination/${e.name} (${x.code || x.message})`);
    }
  }
  return n;
}
