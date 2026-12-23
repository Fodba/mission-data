// Plan et pointeur de reprise à jour avant d'ouvrir un worktree ou de lancer un agent (2026-12-23). Avant, ce n'était
// qu'une consigne : quatre tickets de Mission Data mergés étaient encore « à faire » au plan le jour même.
//
// Seuls les tickets qui ont une fiche sont comparés : ceux d'avant le harnais, aux états écrits librement, ne bloquent
// rien. Tout ce qui est demandé s'écrit dans deux fichiers que Piloto tient déjà : une coupure ne laisse rien de coincé.
// Limite : que le pointeur ait changé se vérifie, qu'il dise vrai reste un jugement.

import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { estFait, etatHarnais, git, lireFiche, lireFiches, lireHarnais, surDeveloppement, ticketsDuPlan } from './harnais.mjs';
import { brancheDeveloppement } from '../../outils/branches.mjs';

const MERGES_LUS = 20;
const A_FAIRE = /^à faire(?![^|]*(report|suivante|plus tard))/i;
const EN_REVUE = { revue: 'revue', corrections: 'corrections', code: 'code' };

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
  const r = [];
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
