// Passer à la version suivante (2026-12-23). Le périmètre d'une version était fixé pour toujours : un projet livré ne
// pouvait plus en ouvrir une autre. La clôture, sur accord de Fef, range dans journaux/harnais/<version>/ ce qui
// appartient à la version (périmètre, recette, fiches des tickets finis, listes de corrections) et laisse le reste :
//   - `dev` : le contrôle de la branche de développement continue, la clôture lui sert de point de départ sûr ;
//   - la fiche d'un ticket reporté mais commencé : ses tests et ses tours restent valables ;
//   - `conception` : les pièces acceptées le restent tant qu'elles ne changent pas. Barrière de phase « auto » : elle
//     garde son état, en service ou en préparation ; clore une version ne la durcit pas à l'insu de Fef ;
//   - la sécurité, les questions en file et les événements du bilan.

import fs from 'node:fs';
import path from 'node:path';
import {
  CLOTURE, DOSSIER_FICHES, RESERVEES, accepterDev, avecVerrou, controleDev, ecrireFiche, estFait, etatHarnais, git, lireCloture, lireFiche, lireFiches, mineursAReporter, surDeveloppement, ticketsDuPlan,
} from './harnais.mjs';
import { brancheDeveloppement, branchePrincipale } from '../../outils/branches.mjs';

const VERSION = /^v\d+\.\d+\.\d+$/;
/** États des vrais plans qui sortent un ticket de la version : annulé, reporté, abandonné, « à faire (version suivante…) ». */
const REPORTE = /^(annul|report|abandon)|report[ée]|version suivante/i;
const estReporte = (t) => !estFait(t) && REPORTE.test((t['État'] || '').trim());
/** « accepté par Testo ; mergé sur dev » : fini, écrit autrement. */
const estFini = (t) => estFait(t) || (!estReporte(t) && /\bmergé/i.test(t['État'] || '') && !/(?:\b(?:pas|non|jamais|reste)|(?<!\p{L})à)\s+(?:(?:encore|être|à)\s+)*merg/iu.test(t['État']));
const s = (n) => (n > 1 ? 's' : '');
const dossierDe = (racine, version) => path.join(racine, DOSSIER_FICHES, version);
const lireJson = (f) => {
  try {
    return JSON.parse(fs.readFileSync(f, 'utf8'));
  } catch {
    return null;
  }
};

/** Versions closes, de la plus ancienne à la plus récente : [{ version, quand }]. */
export function versionsCloses(racine) {
  const d = path.join(racine, DOSSIER_FICHES);
  if (!fs.existsSync(d)) return [];
  return fs.readdirSync(d).filter((v) => VERSION.test(v)).map((v) => ({ version: v, quand: lireJson(path.join(d, v, 'perimetre.json'))?.close?.quand })).filter((x) => x.quand).sort((a, b) => a.quand.localeCompare(b.quand));
}

/** Fiches des tickets des versions closes : les durées mesurées servent encore aux estimations. */
export const fichesCloses = (racine) => versionsCloses(racine).flatMap(({ version }) => fs.readdirSync(dossierDe(racine, version)).filter((f) => f.endsWith('.json') && !RESERVEES.includes(f.slice(0, -5))).map((f) => lireJson(path.join(dossierDe(racine, version), f))).filter(Boolean));

/** Tickets que prendrait un nouveau périmètre : tous pour la première version, seulement ceux à faire ensuite. */
export function ticketsAFiger(racine) {
  const plan = ticketsDuPlan(racine);
  return versionsCloses(racine).length ? plan.filter((t) => !estFini(t) && !estReporte(t)) : plan;
}
/** Raison de ne pas fixer un nouveau périmètre, ou null. */
export function refusVersion(racine) {
  if (lireFiche(racine, 'perimetre') || ticketsAFiger(racine).length) return null;
  const reportes = ticketsDuPlan(racine).filter(estReporte).map((t) => t.Id);
  return `aucun ticket à faire dans le plan pour la nouvelle version : écris ceux que Fef a retenus${reportes.length ? `, ou repasse à « à faire » ceux qui étaient reportés (${reportes.join(', ')})` : ''}`;
}

/** La version a-t-elle été livrée ? Dit à Fef dans la question : clore avant la livraison ferait refaire la recette. */
function livraison(racine, version) {
  if (git(racine, 'rev-parse', '--verify', '--quiet', `refs/tags/${version}`)) return `livrée (tag ${version})`;
  const beta = (git(racine, 'tag', '--list', `${version}-beta.*`, '--sort=-v:refname') || '').split(/\r?\n/)[0];
  return `${beta ? `bêta seulement (${beta})` : `aucun tag ${version}`} : une livraison sur ${branchePrincipale(racine)} après la clôture demanderait une nouvelle recette`;
}

/** Tickets de la version : { faits, reportes, ouverts } (lignes du plan). Un ticket retiré du plan ne retient rien. */
function trier(racine, p) {
  const tickets = ticketsDuPlan(racine).filter((t) => p.tickets.includes(t.Id));
  return { faits: tickets.filter(estFini), reportes: tickets.filter(estReporte), ouverts: tickets.filter((t) => !estFini(t) && !estReporte(t)) };
}

/** Le code de cette fiche est-il sur la branche de développement (ou sa branche disparue) ? */
function mergee(racine, f) {
  const dev = `refs/heads/${brancheDeveloppement(racine)}`;
  const tete = git(racine, 'rev-parse', '--verify', '--quiet', `refs/heads/${f.branche}`);
  return !tete || git(racine, 'merge-base', '--is-ancestor', tete, dev) !== null;
}

/** Pourquoi la version ne peut pas être close, ou null. Vérifié avant de poser la question à Fef. */
export function refusCloture(racine, version) {
  if (/^v\d+\.\d+\.\d+-/.test(version || '')) return `${version} est une bêta, elle ne se clôt pas : la version ${version.split('-')[0]} reste en cours jusqu'à sa livraison. Pour la bêta suivante, ajoute ses tickets (node outils/revue.mjs perimetre --ajouter <Id>,<Id> --raison "…")`;
  if (!VERSION.test(version || '')) return '--version attend le numéro de la version qui se termine, sous la forme v1.0.0';
  const p = lireFiche(racine, 'perimetre');
  if (!p) return "aucune version en cours : son périmètre n'est pas fixé, ou elle est déjà close";
  const deja = lireJson(path.join(dossierDe(racine, version), 'perimetre.json'));
  // Même périmètre dans l'archive : clôture coupée en route, elle se reprend.
  if (deja && deja.fixe !== p.fixe) return `${version} est déjà close : donne le numéro de la version en cours`;
  const suspecte = controleDev(racine, { budget: Infinity });
  if (suspecte) return suspecte.replace(/^Harnais : /, '');
  const { faits, ouverts } = trier(racine, p);
  if (ouverts.length) return `${ouverts.map((t) => `${t.Id} (« ${(t['État'] || 'sans état').slice(0, 40)} »)`).join(', ')} : ni fait, ni reporté. Termine-les, ou écris « reporté » et la raison dans la colonne État du plan (à décider avec Fef s'il attend ce ticket)`;
  const fiches = lireFiches(racine);
  const pasMerges = fiches.filter((f) => faits.some((t) => t.Id === f.ticket) && !mergee(racine, f)).map((f) => f.ticket);
  if (pasMerges.length) return `${pasMerges.join(', ')} : fait au plan, mais sa branche a du code pas encore mergé. Merge-le, ou écris « reporté »`;
  const mineurs = fiches.filter((f) => f.etat === 'accepte' && mineursAReporter(f).length).map((f) => f.ticket);
  if (mineurs.length) return `points mineurs pas encore reportés : ${mineurs.map((id) => `node outils/revue.mjs mineurs --ticket ${id}`).join(' ; ')}`;
  return null;
}

/** Ce que Fef voit dans la question. */
export function resumeCloture(racine, version) {
  const { faits, reportes } = trier(racine, lireFiche(racine, 'perimetre'));
  return `${version} : ${faits.length} ticket${s(faits.length)} fait${s(faits.length)}${reportes.length ? `, ${reportes.length} reporté${s(reportes.length)} (${reportes.map((t) => t.Id).join(', ')})` : ''} ; ${livraison(racine, version)}`;
}

/** Clôt la version : archive d'abord, retire ensuite ; coupée entre les deux, elle se relance. Rend { faits, gardees }. */
export function cloturer(racine, version, quand = new Date().toISOString()) {
  if (!surDeveloppement(racine)) throw new Error(`la copie principale n'est pas sur ${brancheDeveloppement(racine)}`);
  return avecVerrou(racine, 'cloture', () => {
    const p = lireFiche(racine, 'perimetre');
    const { faits, reportes } = trier(racine, p);
    const fiches = lireFiches(racine);
    const gardees = fiches.filter((f) => !mergee(racine, f)).map((f) => f.ticket);
    const noms = ['perimetre', ...(lireFiche(racine, 'recette') ? ['recette'] : []), ...fiches.map((f) => f.ticket).filter((id) => !gardees.includes(id))];
    const source = path.join(racine, DOSSIER_FICHES);
    const cible = dossierDe(racine, version);
    fs.mkdirSync(cible, { recursive: true });
    for (const nom of noms) {
      const { integrite, ...fiche } = lireFiche(racine, nom);
      const contenu = nom === 'perimetre' ? { ...fiche, close: { quand, version, faits: faits.map((t) => t.Id), reportes: reportes.map((t) => t.Id) } } : fiche;
      fs.writeFileSync(path.join(cible, `${nom}.json`), `${JSON.stringify(contenu, null, 2)}\n`);
    }
    const corrections = fs.readdirSync(source).filter((f) => noms.some((n) => f.startsWith(`${n}-corrections-`)));
    for (const f of corrections) fs.copyFileSync(path.join(source, f), path.join(cible, f));
    // Sans les fiches, les merges de la version ne seraient plus prouvés : tout ce qui est là a été contrôlé.
    accepterDev(racine, `version ${version} close`);
    // Une archive remise par un git stash ou un checkout ne fait pas revenir une fiche close.
    fs.writeFileSync(path.join(etatHarnais(racine), CLOTURE), JSON.stringify({ version, noms: [...new Set([...lireCloture(racine), ...noms])] }));
    // Le périmètre en dernier : tant qu'il est là, une clôture coupée se relance.
    for (const nom of noms.toReversed()) {
      fs.rmSync(path.join(etatHarnais(racine), 'fiches', `${nom}.json`), { force: true });
      fs.rmSync(path.join(source, `${nom}.json`), { force: true });
    }
    for (const f of corrections) fs.rmSync(path.join(source, f), { force: true });
    return { faits, reportes, gardees };
  });
}

/** Ligne d'état entre deux versions. */
export function lignesVersion(racine) {
  const v = versionsCloses(racine).at(-1);
  if (!v) return [];
  if (lireFiche(racine, 'perimetre')) return [`Version précédente : ${v.version}, close le ${v.quand.slice(0, 10)}.`];
  return [`Version ${v.version} close le ${v.quand.slice(0, 10)}. Pour la suivante : tickets retenus par Fef « à faire » dans le plan, pièces de conception relues si elles changent, puis node outils/revue.mjs perimetre --figer (${ticketsAFiger(racine).length} ticket(s) à faire pour l'instant).`];
}
