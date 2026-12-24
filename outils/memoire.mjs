// Mémoire de projet : où elle est, et si Claude Code est bien réglé pour s'en servir (décision de Fef, 2026-12-24).
// Le réglage lui-même est posé par le kit (_kit/outils/memoire-projet.mjs), jamais par un agent.
import fs from 'node:fs';
import path from 'node:path';

export const DOSSIER_MEMOIRE = 'memoire-projet';

/** Le réglage local désigne-t-il le dossier de ce projet, à sa place actuelle ? */
export function memoireReglee(racine) {
  try {
    const c = JSON.parse(fs.readFileSync(path.join(racine, '.claude', 'settings.local.json'), 'utf8'));
    const f = (p) => (process.platform === 'win32' ? path.resolve(p).toLowerCase() : path.resolve(p));
    return c.autoMemoryEnabled !== false && f(c.autoMemoryDirectory) === f(path.join(racine, DOSSIER_MEMOIRE));
  } catch {
    return false;
  }
}
