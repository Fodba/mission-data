#!/usr/bin/env node
// Questions pour Fef pendant un run lancé : une file, pour qu'aucune n'arrête tout (demande de Fef, 2026-12-23).
// Le garde-fou y met de lui-même les accords et les questions à choix posés en son absence.
//
// Usage :
//   node outils/questions.mjs                     la file : en attente, décidées par l'équipe, tranchées par Fef
//   node outils/questions.mjs ajouter --question "…" --conseil "…" --cout faible|eleve [--tickets T04,T05]
//        cout : ce que coûterait un changement d'avis. Forme du produit, architecture, organisation du contenu : eleve
//   node outils/questions.mjs decider --id Q07 --choix "…"      l'équipe tranche, si le coût est faible
//   node outils/questions.mjs repondre --id Q07 --reponse "…"   note la réponse de Fef
// Aucune de ces notes n'accorde quoi que ce soit : une commande refusée se relance, et repose sa question à Fef.

import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { decider, mettreEnFile, repondre, texteFile } from '../.claude/hooks/harnais-autonomie.mjs';

const RACINE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const dire = (t) => process.stdout.write(`${t}\n`);
const refuser = (m) => {
  throw new Error(m);
};

try {
  const [action = 'lister', ...reste] = process.argv.slice(2);
  const o = {};
  for (let i = 0; i < reste.length; i += 2) {
    const k = /^--(question|conseil|cout|tickets|id|choix|reponse)$/.exec(reste[i])?.[1];
    if (!k || reste[i + 1] === undefined) refuser(`option inconnue ou sans valeur : ${reste[i]}`);
    o[k] = reste[i + 1];
  }
  const exiger = (...l) => l.forEach((k) => o[k]?.trim() || refuser(`--${k} est obligatoire`));
  if (action === 'lister') texteFile(RACINE).forEach(dire);
  else if (action === 'ajouter') {
    exiger('question', 'conseil', 'cout');
    const cout = o.cout.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
    if (!['faible', 'eleve'].includes(cout)) refuser('--cout attend faible (se défait en peu de temps) ou eleve');
    const q = mettreEnFile(RACINE, { type: 'question', texte: o.question, conseil: o.conseil, cout, tickets: (o.tickets || '').split(',').map((x) => x.trim()).filter(Boolean) });
    dire(`✔ ${q.id} en file. ${cout === 'faible' ? `Si Fef ne répond pas, l'équipe peut trancher : decider --id ${q.id} --choix "…".` : 'Coûteux à défaire : la décision attend Fef, seuls les tickets qui en dépendent sont suspendus.'}`);
  } else if (action === 'decider') {
    exiger('id', 'choix');
    const q = decider(RACINE, o.id, o.choix);
    dire(`✔ ${q.id} décidée par l'équipe : ${q.choix}. ${q.tickets.length ? `En dépendent : ${q.tickets.join(', ')}.` : '⚠ aucun ticket cité : dis lesquels en dépendent, un refus de Fef devra être suivi d\'une reprise.'} À recopier dans docs/decisions-a-valider.md, « Décisions prises par l'équipe (pour information) » : Fef n'a pas à la confirmer.`);
  } else if (action === 'repondre') {
    exiger('id', 'reponse');
    const { q, avant } = repondre(RACINE, o.id, o.reponse);
    dire(`✔ ${q.id} : réponse de Fef notée.${avant ? ` L'équipe avait retenu « ${avant} » : si elle diffère, à reprendre : ${q.tickets.join(', ') || 'tickets non notés'}.` : ''}${q.type === 'accord' ? ' Cette note n\'accorde rien : relance la commande, le garde-fou posera la question.' : ''}`);
  } else refuser('action attendue : lister, ajouter, decider, repondre');
} catch (e) {
  process.stderr.write(`questions : ${e.message}\n`);
  process.exit(1);
}
