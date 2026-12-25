#!/usr/bin/env node
// Règle l'équipe en cours de projet : moteur de Grapho (Codex ou Claude), nombre de Codo, budget, modèle et effort de
// Codex, cadrage, suggestions de message de Claude Code. Tout ou rien, avec une ligne d'historique dans configuration/projet.md. Lancé par Piloto, le
// garde-fou montre l'avant et l'après à Fef et demande son accord (.claude/hooks/harnais-modeles.mjs).
//
// Usage :
//   node outils/reglage-projet.mjs                          réglages en vigueur
//   node outils/reglage-projet.mjs --raison "…" [--grapho codex|claude] [--codo 1 à 8] [--budget-codex 1 à 200]
//        [--codex-modele <id>|defaut] [--codex-effort minimal|low|medium|high|xhigh|defaut] [--cadrage humain|autonome]
//        [--suggestions oui|non]
//   --essai   dit ce qui changerait, ou ce qui l'empêche, sans rien écrire
//   --json    sortie lisible par un programme (ClaudeUI) ; --racine <dossier> : projet visé, l'outil lancé depuis le kit
//
// Sortie --json : { version: 1, reglages } sans demande ; sinon { version: 1, ok, applique, reglages: [{ nom, cle, avant,
// apres }], fichiers: [{ chemin, action: ecrit|cree|retire }], a_faire: [], refus: [] }. Une demande mal écrite :
// { version: 1, ok: false, erreur }. Codes : 0 fait ou possible, 2 refusé ou mal écrit, 1 panne.
//
// Autres réglages : sécurité par « revue.mjs securite », modèle d'un agent Claude par « modele-agent.mjs ».

import fs from 'node:fs';
import path from 'node:path';
import { ErreurModele } from './modeles.mjs';
import { SUGGESTIONS_SANS_CHOIX, appliquer, lireReglages, prevoir } from './reglages.mjs';

const CLES = { '--racine': 'racine', '--raison': 'raison', '--grapho': 'grapho', '--codo': 'codo', '--budget-codex': 'budget', '--codex-modele': 'codex-modele', '--codex-effort': 'codex-effort', '--cadrage': 'cadrage', '--suggestions': 'suggestions' };
/** Arguments → options ; partagé avec le garde-fou. */
export function options(argv) {
  const o = {};
  for (let i = 0; i < argv.length; i++) {
    if (['--essai', '--json'].includes(argv[i])) o[argv[i].slice(2)] = true;
    else if (CLES[argv[i]] && i + 1 < argv.length) o[CLES[argv[i]]] = argv[++i];
    else throw new ErreurModele(`option inconnue ou sans valeur : ${argv[i]}`);
  }
  o.demande = Object.keys(o).some((k) => !['racine', 'raison', 'essai', 'json', 'demande'].includes(k));
  return o;
}

function main(argv) {
  const o = options(argv);
  const racine = path.resolve(o.racine || process.cwd());
  if (!fs.existsSync(path.join(racine, 'configuration', 'projet.md'))) throw new ErreurModele(`${racine} n'est pas un projet du kit (configuration/projet.md absent)`);
  const dire = (texte, objet) => process.stdout.write(`${o.json ? JSON.stringify({ version: 1, ...objet }) : texte}\n`);
  if (!o.demande) {
    const r = lireReglages(racine);
    const codex = r.grapho === 'codex' ? `\n  Codex : ${r.appels} appels sur ${r.budget}, modèle ${r['codex-modele'] || 'par défaut'}, effort ${r['codex-effort'] || 'par défaut'}${r.appel_en_cours ? `, appel n° ${r.appel_en_cours.numero} en cours` : ''}` : '';
    return dire(`Réglages en vigueur :\n  Grapho : ${r.grapho}\n  Codo : ${r.codo}\n  Cadrage : ${r.cadrage}\n  Suggestions de message : ${r.suggestions || SUGGESTIONS_SANS_CHOIX}${codex}`, { reglages: r });
  }
  if (!o.essai && !o.raison?.trim()) throw new ErreurModele("--raison est obligatoire : elle va dans l'historique de configuration/projet.md");
  const p = prevoir(racine, o);
  const fichiers = [...p.fichiers].map(([chemin, t]) => ({ chemin, action: t === null ? 'retire' : fs.existsSync(path.join(racine, chemin)) ? 'ecrit' : 'cree' }));
  const ok = !p.refus.length;
  if (ok && !o.essai) appliquer(racine, p);
  const mots = { ecrit: 'modifié', cree: 'créé', retire: 'retiré' };
  dire([
    ok ? (o.essai ? 'Possible, rien n\'est écrit :' : '✔ Réglages changés :') : 'Refusé, rien n\'est écrit :',
    ...p.reglages.map((r) => `  ${r.nom} : ${r.avant} → ${r.apres}`),
    ...p.refus.map((r) => `  ✗ ${r}`),
    ...(ok ? [`  Fichiers : ${fichiers.map((f) => `${f.chemin} (${mots[f.action]})`).join(', ')}`, ...p.aFaire.map((x) => `  À savoir : ${x}`)] : []),
    ...(ok && !o.essai ? ['  Commite ces fichiers, puis node outils/verifier-projet.mjs. Un agent déjà lancé garde ses anciennes consignes.'] : []),
  ].join('\n'), { ok, applique: ok && !o.essai, reglages: p.reglages, fichiers, a_faire: p.aFaire, refus: p.refus });
  if (!ok) process.exitCode = 2;
}

if (process.argv[1] && /reglage-projet\.mjs$/i.test(process.argv[1])) {
  const argv = process.argv.slice(2);
  try {
    main(argv);
  } catch (e) {
    if (argv.includes('--json')) process.stdout.write(`${JSON.stringify({ version: 1, ok: false, erreur: e.message })}\n`);
    else process.stderr.write(`reglage-projet : ${e.message}\n`);
    process.exitCode = e instanceof ErreurModele ? 2 : 1;
  }
}
