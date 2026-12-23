#!/usr/bin/env node
// Change le modèle (et l'effort) d'un agent Claude en cours de projet. Lancé par
// Piloto seul, le garde-fou demande l'accord de Fef (.claude/hooks/harnais-modeles.mjs) : met à jour sa définition (.claude/agents/<rôle>.md), sa
// fiche (lignes Modèle et Effort, ou ligne Renfort / Relève) et ajoute une
// ligne à l'historique des modèles de la fiche. Tout ou rien : en cas
// d'erreur, aucun fichier ne reste modifié.
//
// Usage :
//   node outils/modele-agent.mjs --agent <rôle> --modele <modèle>[:<effort>] --raison "<raison>" [--racine <dossier>]
//
// Rôles : piloto, concepto, testo, codo, codo-renfort, executo, securo, et grapho ou
// grapho-releve selon le moteur de Grapho. Modèle : fable, opus, sonnet, haiku
// ou un identifiant complet ; sans effort, l'agent garde le sien.
// Le changement vaut pour les lancements suivants ; pour Piloto (session
// principale), au redémarrage de la session ou après /model.
// Grapho incarné par Codex : son modèle est dans configuration/codex.json.

import fs from 'node:fs';
import path from 'node:path';
import {
  ErreurModele,
  cheminDefinition,
  cheminFiche,
  ecrireDefinition,
  ecrireFiche,
  ecrireFichier,
  effortSansChoix,
  lireChoixModele,
  lireDefinition,
  rolesDuProjet,
  verifierRole,
} from './modeles.mjs';

function options(argv) {
  const o = { racine: process.cwd(), agent: null, modele: null, raison: null };
  const cles = { '--racine': 'racine', '--agent': 'agent', '--modele': 'modele', '--raison': 'raison' };
  for (let i = 0; i < argv.length; i++) {
    const cle = cles[argv[i]];
    if (!cle || i + 1 >= argv.length) throw new ErreurModele(`option inconnue ou sans valeur : ${argv[i]}`);
    o[cle] = argv[++i];
  }
  if (!o.agent || !o.modele) throw new ErreurModele('--agent et --modele sont obligatoires');
  if (!o.raison || !o.raison.trim()) throw new ErreurModele("--raison est obligatoire : elle va dans l'historique de la fiche");
  o.racine = path.resolve(o.racine);
  o.agent = o.agent.trim().toLowerCase();
  return o;
}

/** Moteur de Grapho lu dans configuration/projet.md : « codex » ou « claude ». */
function moteur(racine) {
  const projet = fs.readFileSync(path.join(racine, 'configuration', 'projet.md'), 'utf8');
  return (/^\| Moteur de Grapho \| (.+?) \|\s*$/m.exec(projet)?.[1] || '').trim().toLowerCase();
}

const deux = (n) => String(n).padStart(2, '0');
const jour = (d = new Date()) => `${d.getFullYear()}-${deux(d.getMonth() + 1)}-${deux(d.getDate())}`;

function main() {
  const o = options(process.argv.slice(2));
  const role = verifierRole(o.agent);
  const m = moteur(o.racine);
  if (role === 'grapho' && m === 'codex') {
    throw new ErreurModele('Grapho est incarné par Codex : son modèle se règle dans configuration/codex.json et dans sa fiche ; pour la relève par Claude, --agent grapho-releve');
  }
  if (!rolesDuProjet(m).includes(role)) throw new ErreurModele(`le rôle ${role} n'existe pas dans ce projet (Grapho incarné par ${m || '?'})`);
  const choix = lireChoixModele(o.modele);
  const avant = lireDefinition(o.racine, role);
  const effort = choix.effort || effortSansChoix(choix.modele, avant.effort);

  // Sauvegarde, pour tout restaurer si une écriture échoue.
  const fichiers = [cheminDefinition(o.racine, role), cheminFiche(o.racine, role)];
  const copies = fichiers.map((f) => fs.readFileSync(f, 'utf8'));
  // Vérifiés avant la première écriture, réécrits tels quels : un lien arrête tout sans rien changer.
  fichiers.forEach((f, i) => ecrireFichier(f, copies[i]));
  try {
    ecrireDefinition(o.racine, role, choix.modele, effort);
    ecrireFiche(o.racine, role, choix.modele, effort, jour(), o.raison.trim());
  } catch (e) {
    fichiers.forEach((f, i) => ecrireFichier(f, copies[i]));
    throw e;
  }
  process.stdout.write(
    `▶ ${role} : ${avant.modele}/${avant.effort} → ${choix.modele}/${effort} (définition, fiche et historique mis à jour)\n` +
      (role === 'piloto'
        ? '  Piloto est la session principale : le changement prend effet au redémarrage de la session (ou après /model).\n'
        : `  Prend effet au prochain lancement de ${role} ; un agent déjà lancé garde son modèle.\n`),
  );
}

try {
  main();
} catch (e) {
  process.stderr.write(`modele-agent : ${e.message}\n`);
  process.exitCode = e instanceof ErreurModele ? 2 : 1;
}
