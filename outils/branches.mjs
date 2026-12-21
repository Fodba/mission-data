// Noms des branches principale et de développement du projet, pour les outils.
//
// « dev » par défaut ; un projet greffé sur un dépôt existant peut en avoir une
// autre (« develop »…), inscrite par le générateur dans .claude/hooks/zones.json
// (clé branche_developpement, demande de Fef du 2026-12-18). Le garde-fou lit la
// même clé (.claude/hooks/garde.mjs).

import fs from 'node:fs';
import path from 'node:path';

function zones(racine) {
  try {
    return JSON.parse(fs.readFileSync(path.join(racine, '.claude', 'hooks', 'zones.json'), 'utf8'));
  } catch {
    return {};
  }
}

const nom = (v, defaut) => (typeof v === 'string' && v ? v : defaut);

/** Branche principale du projet (main, ou branche_principale de zones.json pour un projet greffé). */
export function branchePrincipale(racine) {
  return nom(zones(racine).branche_principale, 'main');
}

/** Branche de développement du projet dont `racine` est la racine. */
export function brancheDeveloppement(racine) {
  return nom(zones(racine).branche_developpement, 'dev');
}
