#!/usr/bin/env node
// Harnais du cycle de développement : tests rouges, tests verts, revues, corrections, merge.
//
// Demande de Fef (2026-12-23) : rien de tout cela ne dépend de la bonne volonté d'un agent.
// L'outil lance lui-même les tests, fige le commit relu, choisit les relecteurs d'après les
// fichiers modifiés et tient la fiche du ticket (journaux/harnais/<ticket>.json). Le garde-fou
// (.claude/hooks/harnais.mjs) vérifie qui lance l'outil, et refuse le merge sans fiche acceptée.
//
// Usage : seul sur la ligne, écrit en clair, depuis la racine du projet (sinon l'outil refuse) :
//   node outils/revue.mjs tests    --ticket T07 --fichiers tests/a.test.js,tests/b.test.js   (Testo)
//        les fichiers sont commités dans le worktree ; l'outil les lance et exige qu'ils échouent.
//        --retirer <a>,<b> : tests abandonnés, à ne plus relancer
//        --sans-rouge "raison" : test ajusté ou ticket sans test possible (noté, visible de Fef)
//   node outils/revue.mjs demander --ticket T07 --agent codo|codo-renfort                      (Codo)
//        tout est commité ; tests et contrôles verts, lancés par l'outil ; fige le commit
//   node outils/revue.mjs verdict  --ticket T07 --agent testo|securo|concepto --fichier .tmp/<agent>/T07.json
//        { "defauts": [ { "gravite": "bloquant|majeur|mineur", "cause": "spécification|test|code|contenu|environnement",
//          "fichier": "src/a.js:12", "constat": "…", "correction": "…", "test": "…",
//          "non_automatisable": "raison, si aucun script ne peut vérifier la correction" } ] }
//        liste vide = accepté ; un bloquant ou un majeur = refusé (l'outil en décide, pas l'agent)
//   node outils/revue.mjs mineurs  --ticket T07           reporte les mineurs dans points-mineurs.md   (Piloto)
//   node outils/revue.mjs perimetre --figer | --ajouter T26 --raison "…"                     (Piloto, accord de Fef)
//   node outils/revue.mjs deroger  --ticket T07 --raison "…"                                 (Piloto, accord de Fef)
//   node outils/revue.mjs rouvrir  --ticket T07 --raison "…"  annule un tour coincé ; même relecteurs au suivant (Piloto)
//   node outils/revue.mjs regulariser --raison "…"        accepte le code non relu arrivé sur dev        (Piloto, accord de Fef)
//   node outils/revue.mjs liberer  --id <agent>            rend la place d'un sous-agent mort              (Piloto, accord de Fef)
//   node outils/revue.mjs bilan [--ticket T07]             refus, questions, réponses, temps, blocages répétés
//   node outils/revue.mjs signaler --raison "…" [--ticket T07]  note un blocage jugé à tort          (Piloto)
//   node outils/revue.mjs preparer                         projet déjà commencé : ce qu'adopter ferait, réglages proposés
//   node outils/revue.mjs adopter [--acceptes T14,T16]     met le harnais en route, une seule question     (Piloto, accord de Fef)
//   node outils/revue.mjs etat [--ticket T07]             où en est chaque ticket, qui lancer
//   node outils/revue.mjs estimer                         fourchette mesurée sur les tickets acceptés

import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { brancheDeveloppement } from './branches.mjs';
import {
  ACTIONS, CAUSES, DOSSIER_FICHES, GRAVITES, accepterDev, agentsActifs, avecVerrou, barrierePerimetre, cibleJeton, consommerJeton, controleDev, correspond, dansProjet, ecrireFiche, estFait, estSensible,
  fichiersEntre, git, graves, lireFiche, lireFiches, lireHarnais, mineursAReporter, surDeveloppement, testsManquants, ticketDeBranche, ticketsDeBranche, ticketsDuPlan, verifierNom, worktreeDe,
} from '../.claude/hooks/harnais.mjs';
import { dossierEtat, masquer } from '../.claude/hooks/garde-commun.mjs';
import { lignesBilan, noterEvenement } from '../.claude/hooks/harnais-bilan.mjs';

const RACINE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const dire = (t) => process.stdout.write(`${t}\n`);
class Refus extends Error {}
const refuser = (m) => {
  throw new Refus(m);
};
/** Travail courant, pas un coût du harnais : compté à part dans le bilan. */
const rouge = (m) => {
  throw Object.assign(new Refus(m), { rouge: true });
};
const maintenant = () => new Date().toISOString();

function options(argv) {
  const [action, ...reste] = argv;
  if (!Object.hasOwn(ACTIONS, action || '')) refuser(`action attendue : ${Object.keys(ACTIONS).join(', ')} (usage en tête de outils/revue.mjs)`);
  const o = { action };
  const permises = ['--ticket', '--agent', '--fichiers', '--sans-rouge', '--fichier', '--ajouter', '--raison', '--retirer', '--id', '--acceptes'];
  for (let i = 0; i < reste.length; i++) {
    if (reste[i] === '--figer') o.figer = true;
    else if (permises.includes(reste[i]) && i + 1 < reste.length) o[reste[i].slice(2).replace('-', '_')] = reste[++i];
    else refuser(`option inconnue ou sans valeur : ${reste[i]}`);
  }
  // Écrites dans des fiches versionnées.
  for (const k of ['raison', 'sans_rouge']) {
    if (!o[k] || masquer(o[k]) === o[k]) continue;
    o[k] = masquer(o[k]);
    dire(`⚠ --${k.replace('_', '-')} contenait ce qui ressemble à un secret, noté ainsi : ${o[k]}`);
  }
  return o;
}

/** Ticket du plan, son worktree et la tête de sa branche. */
function situer(o) {
  const t = ticketsDuPlan(RACINE).find((x) => x.Id === verifierNom(o.ticket));
  if (!t) refuser(`${o.ticket} n'est pas dans configuration/plan.md`);
  const hors = ['tests', 'demander'].includes(o.action) ? barrierePerimetre(RACINE, t.Id) || controleDev(RACINE) : null;
  if (hors) refuser(hors);
  const branche = (t.Branche || '').trim();
  if (!branche || /^[—–-]$/.test(branche)) refuser(`${o.ticket} n'a pas de branche dans le plan`);
  const porteur = ticketDeBranche(RACINE, branche);
  if (porteur.Id !== t.Id) refuser(`${t.Id} partage ${branche} avec ${porteur.Id}, qui porte la fiche de la branche : relance avec --ticket ${porteur.Id}`);
  const wt = worktreeDe(RACINE, branche) || refuser(`aucun worktree ouvert sur ${branche}`);
  if (!dansProjet(RACINE, wt)) refuser(`le worktree de ${branche} est hors du projet (${wt}), les agents n'y ont pas accès : Piloto l'ouvre aussi dedans par « git worktree add --force .claude/worktrees/${branche.split('/').at(-1)} ${branche} »`);
  return { t, wt, tete: git(wt, 'rev-parse', 'HEAD') };
}

function reglages() {
  const c = lireHarnais(RACINE);
  if (!c) refuser('configuration/harnais.json absent');
  const manque = ['commande_tests', 'commande_controles', 'sensibles', 'contenu'].filter((k) => c[k] === null || c[k] === undefined);
  if (manque.length) refuser(`configuration/harnais.json pas encore réglé (${manque.join(', ')}) : Piloto le remplit en fin de phase 3, avec l'accord de Fef`);
  if (!c.commande_tests.includes('{fichiers}')) refuser('commande_tests doit contenir {fichiers}');
  return c;
}

function propre(wt, ...o) {
  const reste = git(wt, 'status', '--porcelain', ...o);
  if (reste) refuser(`tout doit être commité dans le worktree ; il reste :\n${reste.split('\n').slice(0, 8).join('\n')}`);
}

/** Lance une commande par lancer.mjs (dossier temporaire, durée bornée) ; un seul lancement à la fois. */
function lancer(c, role, wt, commande) {
  // Hérité d'un lancement de node --test, il ferait sauter les tests, comptés verts à tort.
  const { NODE_TEST_CONTEXT, ...env } = process.env;
  const r = avecVerrou(RACINE, 'tests', () => spawnSync(process.execPath, [path.join(RACINE, 'outils', 'lancer.mjs'), '--agent', role, '--dans', wt, '--duree', String(c.duree_max_minutes), '--lignes', '25', '--', commande], { cwd: RACINE, env, stdio: ['ignore', 'inherit', 'inherit'] }), { attente: 1000, age: (c.duree_max_minutes + 1) * 60000 });
  if (r.status === 124) refuser(`arrêté après ${c.duree_max_minutes} min : réduis les tests du ticket (duree_max_minutes de configuration/harnais.json)`);
  return r.status;
}

/** Fichiers donnés à la commande de tests : protégés s'ils portent autre chose que des lettres simples. */
const citer = (fichiers) => fichiers.map((x) => (/^[\w@./-]+$/.test(x) ? x : `"${x}"`)).join(' ');
const contenuDe = (wt, commit, f) => git(wt, 'rev-parse', '--verify', '--quiet', `${commit}:${f}`);

function lire(o) {
  const f = lireFiche(RACINE, o.ticket);
  return f;
}

// ---------------------------------------------------------------------------

function tests(o) {
  const c = reglages();
  const { t, wt, tete } = situer(o);
  const f = lire(o) || { ticket: t.Id, branche: t.Branche, tour: 0, historique: [], debut: maintenant() };
  if (f.etat === 'revue') refuser('la revue est en cours : la branche est figée');
  const fichiers = (o.fichiers || '').split(',').map((x) => x.trim()).filter(Boolean);
  if (!fichiers.length && !o.sans_rouge) refuser('--fichiers attend les fichiers de tests, séparés par des virgules');
  for (const x of fichiers) {
    if (!/^[\p{L}\p{N}_@([.][\p{L}\p{N}_@./()[\] +=-]*$/u.test(x) || x.split('/').includes('..')) refuser(`chemin de test invalide : ${x} (relatif au worktree, sans caractère spécial du shell)`);
    if (!contenuDe(wt, tete, x)) refuser(`${x} n'est pas commité dans ${t.Branche}`);
  }
  propre(wt);
  const retires = (o.retirer || '').split(',').map((x) => x.trim()).filter(Boolean);
  const connus = Object.fromEntries(Object.entries(f.tests?.empreintes || {}).filter(([x]) => !retires.includes(x)));
  const touches = Object.keys(connus).filter((x) => !fichiers.includes(x) && contenuDe(wt, tete, x) !== connus[x]);
  if (touches.length) refuser(`tests déjà enregistrés, modifiés ou supprimés depuis : ${touches.join(', ')}. Rétablis-les, redonne-les dans --fichiers, ou abandonne-les par --retirer`);
  let code = null;
  if (!o.sans_rouge) {
    code = lancer(c, 'testo', wt, c.commande_tests.replace('{fichiers}', () => citer(fichiers)));
    if (code === 0) refuser("ces tests passent déjà : un test se voit échouer avant le code. S'il s'agit d'un ajustement, --sans-rouge \"raison\"");
  }
  // Les fichiers déjà enregistrés restent dans la liste : la revue suivante les relance tous.
  const empreintes = { ...connus, ...Object.fromEntries(fichiers.map((x) => [x, contenuDe(wt, tete, x)])) };
  f.tests = { empreintes, commit: tete, tour: f.tour, rouge: code !== null, raison: o.sans_rouge || null, quand: maintenant() };
  if (o.sans_rouge) f.sans_rouge = [...(f.sans_rouge || []), { raison: o.sans_rouge, tour: f.tour, quand: maintenant() }];
  f.etat = f.etat === 'corrections' ? 'corrections' : 'code';
  ecrireFiche(RACINE, t.Id, f);
  dire(`✔ ${t.Id} : ${fichiers.length} fichier(s) de tests ${code !== null ? 'vus rouges' : `enregistrés sans rouge (${o.sans_rouge})`} sur ${tete.slice(0, 7)}. Codo peut coder.`);
}

/** Relecteurs du tour, d'après les fichiers réellement modifiés (et le marquage du plan). */
function relecteurs(c, t, f, wt, tete) {
  const niveau = (/^\|\s*Niveau de sécurité\s*\|([^|]*)\|/m.exec(fs.readFileSync(path.join(RACINE, 'configuration', 'projet.md'), 'utf8'))?.[1] || '').replace(/[*`]/g, '').trim().toLowerCase();
  if (!['aucun', 'léger', 'complet'].includes(niveau)) refuser(`niveau de sécurité illisible dans configuration/projet.md (« ${niveau} ») : aucun, léger ou complet, seul dans la cellule`);
  // Commit du tour précédent introuvable (historique refait) : comparaison entière, comme au premier tour.
  const premier = !f.tour || git(wt, 'cat-file', '-e', `${f.commit}^{commit}`) === null;
  // --no-renames : un fichier sorti d'un dossier sensible compte sous ses deux noms.
  const touches = premier ? fichiersEntre(wt, brancheDeveloppement(RACINE), tete, '--no-renames', '--merge-base') : fichiersEntre(wt, f.commit, tete, '--no-renames');
  // Tour annulé : ses relecteurs n'ont pas tous vu ce commit, ils reviennent.
  const demandeurs = premier ? [] : f.annule ? f.relecteurs : Object.entries(f.verdicts).filter(([, v]) => graves(v.defauts).length).map(([r]) => r);
  const r = new Set(['testo', ...demandeurs]);
  const groupe = ticketsDeBranche(RACINE, t.Branche);
  const marque = [t, ...groupe].some((x) => estSensible(x) || (lireFiche(RACINE, 'perimetre')?.sensibles || []).includes(x.Id));
  if (niveau === 'complet' && (correspond2(touches, c.sensibles) || ((premier || groupe.length > 1) && marque))) r.add('securo');
  if (correspond2(touches, c.contenu)) r.add('concepto');
  return { liste: ['testo', 'securo', 'concepto'].filter((x) => r.has(x)), touches };
}
const correspond2 = (fichiers, motifs) => fichiers.some((x) => correspond(x, motifs));

const contenusNouveaux = (c, wt, dev, tete) => fichiersEntre(wt, dev, tete, '--merge-base', '--diff-filter=A').filter((x) => correspond(x, c.contenu));

function demander(o) {
  const c = reglages();
  const { t, wt, tete } = situer(o);
  const f = lire(o);
  if (!f?.tests) refuser(`Testo n'a pas enregistré les tests de ${t.Id}`);
  if (f.etat === 'revue') refuser('la revue est déjà en cours');
  if (testsManquants(f)) refuser(`le tour ${f.tour} demande des tests avant la correction : Testo les enregistre par « revue.mjs tests »`);
  if (f.etat === 'accepte' && f.commit === tete) refuser('ce commit est déjà accepté');
  if (f.etat === 'corrections' && f.commit === tete) refuser('aucun commit depuis le tour refusé');
  propre(wt);
  const fichiersTests = Object.keys(f.tests.empreintes);
  const changes = fichiersTests.filter((x) => contenuDe(wt, tete, x) !== f.tests.empreintes[x]);
  if (changes.length) refuser(`tests modifiés depuis leur enregistrement par Testo : ${changes.join(', ')}. Rétablis-les, ou demande à Testo de les enregistrer à nouveau`);
  const dev = brancheDeveloppement(RACINE);
  const nouveaux = contenusNouveaux(c, wt, dev, tete);
  if (nouveaux.length > c.exemplaire_max && !f.exemplaire) {
    // Exemplaire : un autre ticket accepté qui a produit du contenu, dans la limite.
    if (!lireFiches(RACINE).some((x) => x.ticket !== t.Id && x.etat === 'accepte' && x.contenu_nouveau > 0 && x.contenu_nouveau <= c.exemplaire_max)) {
      refuser(`${nouveaux.length} contenus nouveaux d'un coup : un exemplaire (${c.exemplaire_max} au plus) doit d'abord être accepté dans un ticket à part`);
    }
  }
  if (fichiersTests.length && lancer(c, o.agent, wt, c.commande_tests.replace('{fichiers}', () => citer(fichiersTests))) !== 0) rouge('les tests du ticket ne passent pas');
  if (c.commande_controles && lancer(c, o.agent, wt, c.commande_controles) !== 0) rouge('les contrôles automatiques ne passent pas');
  if (git(wt, 'rev-parse', 'HEAD') !== tete) refuser('la branche a bougé pendant les tests : recommence');
  const { liste } = relecteurs(c, t, f, wt, tete);
  if (f.tour && !f.annule) f.historique.push({ tour: f.tour, commit: f.commit, relecteurs: f.relecteurs, verdicts: f.verdicts, demande: f.demande });
  Object.assign(f, { etat: 'revue', tour: f.tour + 1, commit: tete, relecteurs: liste, verdicts: {}, demande: maintenant(), contenu_nouveau: nouveaux.length });
  delete f.derogation;
  delete f.annule;
  ecrireFiche(RACINE, t.Id, f);
  dire(`✔ ${t.Id} : revue du tour ${f.tour} ouverte sur ${tete.slice(0, 7)}, branche figée. Relecteurs : ${liste.join(', ')}.`);
  const suivis = (git(wt, '-c', 'core.quotepath=off', 'ls-files') || '').split(/\r?\n/);
  const vides = [...c.sensibles, ...c.contenu].filter((m) => !suivis.some((x) => correspond(x, [m])));
  if (vides.length) dire(`  ⚠ Motifs de configuration/harnais.json qui ne désignent aucun fichier : ${vides.join(', ')}.`);
}

function lireDefauts(fichier) {
  const p = path.resolve(RACINE, fichier || '');
  if (!fichier || !p.startsWith(path.join(RACINE, '.tmp') + path.sep)) refuser('--fichier attend un fichier JSON de .tmp/');
  let v;
  try {
    v = JSON.parse(fs.readFileSync(p, 'utf8'));
  } catch (e) {
    refuser(`verdict illisible : ${e.message}`);
  }
  if (!Array.isArray(v?.defauts)) refuser('le verdict attend « defauts », une liste (vide = accepté)');
  return v.defauts.map((d, i) => {
    const manque = (m) => refuser(`défaut ${i + 1} : ${m}`);
    if (!GRAVITES.includes(d?.gravite)) manque(`gravite attendue : ${GRAVITES.join(', ')}`);
    if (!CAUSES.includes(d.cause)) manque(`cause attendue : ${CAUSES.join(', ')}`);
    for (const k of ['fichier', 'constat', 'correction']) if (typeof d[k] !== 'string' || !d[k].trim()) manque(`« ${k} » est obligatoire`);
    if (d.gravite !== 'mineur' && !String(d.test || '').trim() && !String(d.non_automatisable || '').trim()) manque('« test » (ce que le test ou le contrôle vérifiera) ou « non_automatisable » (raison) est obligatoire');
    const r = { gravite: d.gravite, cause: d.cause, fichier: d.fichier, constat: d.constat, correction: d.correction };
    if (String(d.test || '').trim()) r.test = String(d.test);
    else if (String(d.non_automatisable || '').trim()) r.non_automatisable = String(d.non_automatisable);
    // Ces textes partent dans des fichiers versionnés, et sont la consigne de Codo : jamais de secret, et jamais
    // de texte changé en silence. Le relecteur voit ce qui serait caché et reformule.
    for (const [k, x] of Object.entries(r)) if (masquer(x) !== x) manque(`« ${k} » contient ce qui ressemble à un secret (caché ici : ${masquer(x).replace(/\s+/g, ' ').slice(0, 300)}). Cite l'emplacement, jamais la valeur, puis relance ; si ce n'en est pas un, écris-le autrement`);
    return r;
  });
}

function verdict(o) {
  const defauts = lireDefauts(o.fichier);
  avecVerrou(RACINE, `fiche-${verifierNom(o.ticket)}`, () => {
    const { t, wt, tete } = situer(o);
    const f = lire(o);
    if (f?.etat !== 'revue') refuser(`aucune revue ouverte pour ${t.Id}`);
    if (!f.relecteurs.includes(o.agent)) refuser(`${o.agent} n'est pas relecteur de ce tour (${f.relecteurs.join(', ')})`);
    if (f.verdicts[o.agent]) refuser('ton verdict est déjà rendu pour ce tour');
    if (tete !== f.commit) refuser(`la branche a bougé pendant la revue (${tete.slice(0, 7)} au lieu de ${f.commit.slice(0, 7)}) : préviens Piloto (« revue.mjs rouvrir »)`);
    propre(wt, '--untracked-files=no');
    f.verdicts[o.agent] = { defauts, commit: f.commit, quand: maintenant() };
    dire(`✔ ${t.Id} : verdict de ${o.agent} enregistré, ${graves(defauts).length ? `refusé (${graves(defauts).length} à corriger)` : 'accepté'}${defauts.length - graves(defauts).length ? `, ${defauts.length - graves(defauts).length} mineur(s) noté(s)` : ''}.`);
    const restent = f.relecteurs.filter((r) => !f.verdicts[r]);
    if (restent.length) dire(`  Verdicts attendus : ${restent.join(', ')}. La liste des corrections part quand tous sont rendus.`);
    else {
      const aCorriger = f.relecteurs.flatMap((r) => graves(f.verdicts[r].defauts).map((d) => ({ ...d, r })));
      f.etat = aCorriger.length ? 'corrections' : 'accepte';
      if (!aCorriger.length) {
        f.accepte = maintenant();
        f.acceptes = [...(f.acceptes || []), f.commit];
      }
      else {
        const liste = `${DOSSIER_FICHES}/${t.Id}-corrections-${f.tour}.md`;
        const ligne = (d, i) => `${i + 1}. **${d.gravite}** · ${d.fichier} · ${d.r} (cause : ${d.cause})\n   - Constat : ${d.constat}\n   - Correction : ${d.correction}\n   - ${d.test ? `Test : ${d.test}` : `Pas de test : ${d.non_automatisable}`}`;
        fs.mkdirSync(path.join(RACINE, DOSSIER_FICHES), { recursive: true });
        fs.writeFileSync(path.join(RACINE, liste), `# ${t.Id} · corrections du tour ${f.tour}\n\nCommit relu : ${f.commit}. Liste unique de tous les relecteurs (${f.relecteurs.join(', ')}).\n\n${aCorriger.map(ligne).join('\n')}\n`);
        dire(`  Tous les verdicts sont rendus : ${aCorriger.length} correction(s), liste unique dans ${liste}.`);
      }
      if (!aCorriger.length) dire('  Tous les relecteurs acceptent : le merge est ouvert.');
    }
    ecrireFiche(RACINE, t.Id, f);
  });
}

function mineurs(o) {
  const f = lire(o) || refuser(`aucune fiche pour ${o.ticket}`);
  if (f.etat !== 'accepte') refuser('les mineurs se reportent une fois le ticket accepté');
  const points = mineursAReporter(f);
  if (!points.length) refuser('aucun point mineur à reporter');
  const liste = points.map(({ d, r }) => ({ ...d, r }));
  const fichier = path.join(RACINE, 'configuration', 'points-mineurs.md');
  if (!fs.existsSync(fichier)) fs.writeFileSync(fichier, '# Points mineurs\n\n## Points\n\n| # | Ticket | Origine | Fichier | Constat | Correction attendue | Test attendu | Statut |\n|---|---|---|---|---|---|---|---|\n');
  const texte = fs.readFileSync(fichier, 'utf8');
  const nl = texte.includes('\r\n') ? '\r\n' : '\n';
  const l = texte.split(/\r?\n/);
  const titre = l.findIndex((x) => /^## Points\s*$/.test(x));
  let i = l.findIndex((x, k) => k > titre && /^\|\s*#\s*\|/.test(x));
  if (i === -1) refuser('configuration/points-mineurs.md : tableau « ## Points » introuvable');
  while (/^\|/.test(l[i] || '')) i++;
  let n = Math.max(0, ...l.map((x) => Number(/^\|\s*M(\d+)\s*\|/.exec(x)?.[1] || 0)));
  const cellule = (x) => String(x || '—').replace(/\s+/g, ' ').replace(/\|/g, '/');
  l.splice(i, 0, ...liste.map((d) => `| M${++n} | ${f.ticket} | ${d.r} | \`${cellule(d.fichier)}\` | ${cellule(d.constat)} | ${cellule(d.correction)} | ${cellule(d.test)} | noté |`));
  fs.writeFileSync(fichier, l.join(nl));
  for (const { d } of points) d.reporte = true;
  ecrireFiche(RACINE, f.ticket, f);
  dire(`✔ ${f.ticket} : ${liste.length} point(s) mineur(s) reporté(s) dans configuration/points-mineurs.md.`);
}

/** Périmètre de la version (tickets du plan) et point de départ du contrôle de la branche de développement. */
function fixerPerimetre() {
  const plan = ticketsDuPlan(RACINE);
  if (!plan.length) refuser('aucun ticket dans le plan');
  ecrireFiche(RACINE, 'perimetre', { tickets: plan.map((t) => t.Id), sensibles: plan.filter(estSensible).map((t) => t.Id), fixe: maintenant(), ajouts: [] });
  const branche = brancheDeveloppement(RACINE);
  if (!lireFiche(RACINE, 'dev')) ecrireFiche(RACINE, 'dev', { branche, base: git(RACINE, 'rev-parse', `refs/heads/${branche}`), acceptes: [] });
  return plan.length;
}

// --- Projet déjà commencé ----------------------------------------------------

const TESTS_USUELS = ['tests/**', 'test/**', '**/__tests__/**', '**/*.test.*', '**/*.spec.*', '**/test_*.py', '**/*_test.*'];

/** Réglages absents, avec une proposition tirée du projet : à valider, jamais posée d'office. */
function propositions(c) {
  const a = (f) => fs.existsSync(path.join(RACINE, f));
  const p = {};
  let scripts = {};
  let deps = {};
  try {
    const j = JSON.parse(fs.readFileSync(path.join(RACINE, 'package.json'), 'utf8'));
    scripts = j.scripts || {};
    deps = { ...j.dependencies, ...j.devDependencies };
  } catch {
    /* pas de package.json lisible */
  }
  const python = ['.venv/Scripts/python.exe', '.venv/bin/python'].find(a);
  if (!c.commande_tests) {
    if (deps.vitest) p.commande_tests = 'npx vitest run {fichiers}';
    else if (deps.jest) p.commande_tests = 'npx jest {fichiers}';
    else if (/node --test/.test(scripts.test || '')) p.commande_tests = 'node --test {fichiers}';
    else if (a('pytest.ini') || a('pyproject.toml') || a('tests/conftest.py') || a('requirements.txt')) p.commande_tests = `${python ? python.replaceAll('/', path.sep) : 'python'} -m pytest {fichiers}`;
  }
  if (c.commande_controles === null || c.commande_controles === undefined) p.commande_controles = scripts.lint ? 'npm run lint' : '';
  return p;
}

/** Tickets ouverts du plan (branche existante, pas encore dans la branche de développement), et ce qu'ils deviennent. */
function ticketsOuverts(acceptes) {
  const dev = brancheDeveloppement(RACINE);
  return ticketsDuPlan(RACINE).filter((t) => !estFait(t)).flatMap((t) => {
    const branche = (t.Branche || '').trim();
    const tete = branche && !/^[—–-]$/.test(branche) ? git(RACINE, 'rev-parse', '--verify', '--quiet', `refs/heads/${branche}`) : null;
    if (!tete || lireFiche(RACINE, t.Id) || ticketDeBranche(RACINE, branche).Id !== t.Id) return [];
    const avec = ticketsDeBranche(RACINE, branche).filter((x) => x.Id !== t.Id && !estFait(x)).map((x) => x.Id);
    const wt = worktreeDe(RACINE, branche);
    const changes = fichiersEntre(RACINE, dev, tete, '--no-renames', '--merge-base').filter((x) => git(RACINE, 'cat-file', '-e', `${tete}:${x}`) !== null);
    return [{ t, avec, branche, tete, wt, tests: changes.filter((x) => correspond(x, TESTS_USUELS)), accepte: [t.Id, ...avec].every((id) => acceptes.includes(id)), partiel: [t.Id, ...avec].filter((id) => !acceptes.includes(id)), sales: wt ? (git(wt, 'status', '--porcelain') || '').split(/\r?\n/).filter(Boolean).length : 0, vide: !changes.length }];
  });
}

const listeAcceptes = (o) => (o.acceptes || '').split(',').map((x) => x.trim()).filter(Boolean);

function decrire(ouverts) {
  for (const x of ouverts) {
    const suite = x.accepte ? `déjà accepté : mergeable sur ${x.tete.slice(0, 7)}` : x.vide ? 'rien de codé : cycle normal' : `repris en l'état, ${x.tests.length} fichier(s) de tests enregistré(s) ; une revue avant le merge`;
    dire(`  ${x.t.Id} · ${x.branche} · ${suite}${x.sales ? ` · ${x.sales} fichier(s) non commité(s), gardés` : ''}${x.avec.length ? ` · branche partagée avec ${x.avec.join(', ')} : une seule fiche, une seule revue` : ''}${x.wt ? '' : ' · aucun worktree ouvert'}${x.wt && !dansProjet(RACINE, x.wt) ? ` · worktree hors du projet : git worktree add --force .claude/worktrees/${x.branche.split('/').at(-1)} ${x.branche}` : ''}`);
  }
}

function preparer(o) {
  const c = lireHarnais(RACINE) || {};
  if (c.actif && lireFiche(RACINE, 'perimetre')) return dire('Le harnais est déjà en route sur ce projet.');
  const p = propositions(c);
  dire('Réglages de configuration/harnais.json (à valider par Fef) :');
  for (const k of ['commande_tests', 'commande_controles', 'sensibles', 'contenu']) dire(`  ${k} : ${c[k] !== null && c[k] !== undefined ? `${JSON.stringify(c[k])} (réglé)` : k in p ? `proposé ${JSON.stringify(p[k])}` : 'à remplir'}`);
  dire(`  agents_paralleles : ${c.agents_paralleles ?? 1}`);
  const ouverts = ticketsOuverts(listeAcceptes(o));
  dire(`Tickets ouverts : ${ouverts.length}`);
  decrire(ouverts);
  dire('Tickets que leurs relecteurs ont déjà acceptés : à nommer dans --acceptes, pour ne pas refaire leur revue.');
  dire('Ensuite : node outils/revue.mjs adopter [--acceptes <a>,<b>] (une seule question à Fef).');
}

/** Met le harnais en route sur un projet déjà commencé : rien n'est refait, rien n'est perdu. */
function adopter(o) {
  const reprise = !!lireFiche(RACINE, 'perimetre');
  if (reprise && lireHarnais(RACINE)?.actif) refuser('le harnais est déjà en route sur ce projet');
  reglages();
  const acceptes = listeAcceptes(o);
  const ouverts = ticketsOuverts(acceptes);
  const inconnus = acceptes.filter((x) => !ouverts.some((y) => y.t.Id === x || y.avec.includes(x)));
  if (inconnus.length) refuser(`--acceptes : pas de ticket ouvert avec une branche pour ${inconnus.join(', ')}`);
  const incomplet = ouverts.find((x) => !x.accepte && [x.t.Id, ...x.avec].some((id) => acceptes.includes(id)));
  if (incomplet) refuser(`--acceptes : ${incomplet.branche} est partagée et se merge d'un bloc ; ${incomplet.partiel.join(', ')} n'y est pas : nomme tous ses tickets, ou aucun`);
  const n = fixerPerimetre();
  // Réactivation : ce qui est arrivé pendant l'arrêt du harnais est accepté avec la même question.
  if (reprise) accepterDev(RACINE, 'harnais remis en route');
  for (const x of ouverts.filter((y) => !y.vide)) {
    const f = { ticket: x.t.Id, branche: x.branche, tour: 0, historique: [], relecteurs: [], verdicts: {}, adopte: maintenant() };
    if (x.accepte) Object.assign(f, { etat: 'accepte', commit: x.tete, acceptes: [x.tete], derogation: { raison: 'accepté par ses relecteurs avant la mise en route du harnais', quand: maintenant() } });
    else Object.assign(f, { etat: 'code', tests: { empreintes: Object.fromEntries(x.tests.map((y) => [y, contenuDe(RACINE, x.tete, y)])), commit: x.tete, tour: 0, rouge: false, raison: 'commencé avant le harnais', quand: maintenant() }, sans_rouge: [{ raison: 'commencé avant le harnais', tour: 0, quand: maintenant() }] });
    ecrireFiche(RACINE, x.t.Id, f);
  }
  // En dernier : si une étape échoue avant, le projet continue comme avant.
  const fichier = path.join(RACINE, 'configuration', 'harnais.json');
  fs.writeFileSync(fichier, JSON.stringify({ ...JSON.parse(fs.readFileSync(fichier, 'utf8')), actif: true }, null, 2) + '\n');
  dire(`✔ harnais en route : ${n} tickets dans la version, ${ouverts.length} ouvert(s).`);
  dire('  Commite maintenant configuration/harnais.json et journaux/harnais/ : tant qu\'ils ne le sont pas, un git stash remettrait le harnais à l\'arrêt.');
  decrire(ouverts);
}

function perimetre(o) {
  const p = lireFiche(RACINE, 'perimetre');
  const ids = ticketsDuPlan(RACINE).map((t) => t.Id);
  const sensibles = ticketsDuPlan(RACINE).filter(estSensible).map((t) => t.Id);
  if (o.figer) {
    if (p) refuser('le périmètre est déjà fixé : --ajouter <ticket> --raison "…"');
    return dire(`✔ périmètre fixé : ${fixerPerimetre()} tickets.`);
  }
  if (!p) refuser('fixe d\'abord le périmètre : --figer');
  if (!ids.includes(o.ajouter)) refuser(`${o.ajouter} n'est pas dans le plan`);
  if (p.tickets.includes(o.ajouter)) refuser(`${o.ajouter} est déjà dans le périmètre`);
  if (!o.raison) refuser('--raison est obligatoire');
  p.tickets.push(o.ajouter);
  if (sensibles.includes(o.ajouter)) p.sensibles = [...(p.sensibles || []), o.ajouter];
  p.ajouts.push({ ticket: o.ajouter, raison: o.raison, quand: maintenant() });
  ecrireFiche(RACINE, 'perimetre', p);
  dire(`✔ ${o.ajouter} ajouté au périmètre (${p.ajouts.length} ajout(s) depuis qu'il est fixé).`);
}

function deroger(o) {
  if (!o.raison) refuser('--raison est obligatoire');
  const { t, wt, tete } = situer(o);
  const f = lireFiche(RACINE, o.ticket) || { ticket: t.Id, branche: t.Branche, tour: 0, historique: [], relecteurs: [], verdicts: {} };
  Object.assign(f, { etat: 'accepte', commit: tete, derogation: { raison: o.raison, quand: maintenant() }, integrite: 'ok' });
  delete f.non_verifiee;
  delete f.annule;
  f.acceptes = [...(f.acceptes || []), tete];
  f.contenu_nouveau = contenusNouveaux(lireHarnais(RACINE), wt, brancheDeveloppement(RACINE), tete).length;
  ecrireFiche(RACINE, t.Id, f);
  dire(`✔ ${t.Id} accepté par dérogation de Fef sur ${tete.slice(0, 7)} : ${o.raison}`);
}

/** Tour coincé (branche déplacée, relecteur indisponible) : annulé, avec sa trace ; il faudra une nouvelle revue. */
function rouvrir(o) {
  if (!o.raison) refuser('--raison est obligatoire');
  const f = lire(o);
  if (f?.etat !== 'revue') refuser(`aucune revue ouverte pour ${o.ticket}`);
  f.historique.push({ tour: f.tour, commit: f.commit, relecteurs: f.relecteurs, verdicts: f.verdicts, demande: f.demande, annule: o.raison });
  const refus = Object.entries(f.verdicts).filter(([, v]) => graves(v.defauts).length).map(([r]) => r);
  Object.assign(f, { etat: 'code', verdicts: {}, annule: true });
  ecrireFiche(RACINE, o.ticket, f);
  dire(`✔ ${o.ticket} : tour ${f.tour} annulé (${o.raison}). Codo redemande la revue ; les mêmes relecteurs reviennent.${refus.length ? ` Défauts déjà signalés par ${refus.join(', ')} : à corriger, ils sont dans la fiche.` : ''}`);
}

function regulariser(o) {
  if (!o.raison) refuser('--raison est obligatoire');
  if (!controleDev(RACINE, { budget: Infinity })) refuser('rien à régulariser : tout ce qui est sur la branche de développement est prouvé');
  accepterDev(RACINE, o.raison);
  dire(`✔ branche de développement acceptée par Fef dans son état actuel : ${o.raison}`);
}

function liberer(o) {
  const f = path.join(dossierEtat(RACINE), 'journaux-agents.json');
  if (!o.id || !(o.id in agentsActifs(RACINE))) refuser(`aucun agent actif « ${o.id} » (actifs : ${Object.keys(agentsActifs(RACINE)).join(', ') || 'aucun'})`);
  const e = JSON.parse(fs.readFileSync(f, 'utf8'));
  delete e.actifs[o.id];
  e.arrets = { ...e.arrets, [o.id]: Date.now() };
  fs.writeFileSync(f, JSON.stringify(e));
  dire(`✔ place de ${o.id} libérée.`);
}

/** Blocage jugé à tort, par Fef ou par Piloto : seul ce jugement ne peut pas se compter tout seul. */
function signaler(o) {
  if (!o.raison) refuser('--raison est obligatoire');
  noterEvenement(RACINE, { type: 'a-tort', agent: o.agent, ticket: o.ticket || null, raison: o.raison });
  dire('✔ blocage à tort noté.');
}

function bilan(o) {
  for (const l of lignesBilan(RACINE, o.ticket)) dire(l);
}

function etat(o) {
  const c = lireHarnais(RACINE) || refuser('configuration/harnais.json absent');
  const actifs = Object.keys(agentsActifs(RACINE)).length;
  const libres = Math.max(0, c.agents_paralleles - actifs);
  dire(`Agents en parallèle : ${actifs} au travail sur ${c.agents_paralleles} autorisé${c.agents_paralleles > 1 ? 's' : ''}.`);
  const suspecte = controleDev(RACINE);
  if (suspecte) dire(`⚠ ${suspecte}`);
  const p = lireFiche(RACINE, 'perimetre');
  dire(p ? `Périmètre : ${p.tickets.length} tickets, dont ${p.ajouts.length} ajouté(s) depuis.` : 'Périmètre : pas encore fixé.');
  for (const f of lireFiches(RACINE).filter((x) => !o.ticket || x.ticket === o.ticket)) {
    const alerte = f.integrite === 'sans-copie' ? ' (copie de contrôle absente)' : '';
    if (f.etat === 'revue') {
      const restent = f.relecteurs.filter((r) => !f.verdicts[r]);
      dire(`${f.ticket} · revue, tour ${f.tour}, ${f.commit.slice(0, 7)} · attend ${restent.join(', ')}${alerte}`);
      dire(`   → ${libres ? `lancer : ${restent.slice(0, libres).join(', ')}` : 'aucune place libre'}${restent.length > libres ? ` ; ensuite : ${restent.slice(libres).join(', ')}` : ''} (même commit figé, en parallèle ou l'un après l'autre)`);
    } else if (f.etat === 'corrections') dire(`${f.ticket} · corrections du tour ${f.tour} · ${testsManquants(f) ? 'Testo enregistre les tests demandés' : 'Codo corrige, puis redemande la revue'} (${DOSSIER_FICHES}/${f.ticket}-corrections-${f.tour}.md)${alerte}`);
    else if (f.etat === 'accepte') dire(`${f.ticket} · accepté sur ${f.commit.slice(0, 7)}${f.derogation ? ` par dérogation (${f.derogation.raison})` : ` en ${f.tour} tour(s)`}${alerte}`);
    else dire(`${f.ticket} · tests enregistrés${f.tests.raison ? ` sans rouge (${f.tests.raison})` : ', vus rouges'} · Codo code${alerte}`);
  }
}

/** Fourchette tirée des durées mesurées : quart et trois quarts des tickets déjà acceptés. */
function estimer() {
  const durees = lireFiches(RACINE).filter((f) => f.etat === 'accepte' && f.debut && f.accepte && !f.derogation).map((f) => ({ min: (Date.parse(f.accepte) - Date.parse(f.debut)) / 60000, tour: f.tour }));
  const p = lireFiche(RACINE, 'perimetre');
  const reste = p ? ticketsDuPlan(RACINE).filter((t) => p.tickets.includes(t.Id) && !estFait(t)).length : null;
  if (reste === null) refuser('périmètre pas encore fixé');
  if (durees.length < 3) return dire(`Pas de mesure suffisante : ${durees.length} ticket(s) accepté(s) mesuré(s), il en faut 3. ${reste} tickets restants ; n'annonce pas de durée.`);
  const tri = durees.map((d) => d.min).sort((a, b) => a - b);
  const q = (x) => tri[Math.round((tri.length - 1) * x)];
  const h = (m) => (m < 90 ? `${Math.round(m)} min` : `${(m / 60).toFixed(1).replace('.', ',')} h`);
  dire(`Estimation (mesurée sur ${tri.length} tickets, ${(durees.reduce((s, d) => s + d.tour, 0) / durees.length).toFixed(1).replace('.', ',')} tours de revue en moyenne) : ${reste} tickets restants, de ${h(q(0.25) * reste)} à ${h(q(0.75) * reste)}, l'un après l'autre, attente de Fef non comprise.`);
}

const debut = Date.now();
let o = null;
/** Appel compté au bilan (les actions de lecture n'y sont pas). */
const id = `${debut}-${process.pid}`;
const compter = (ok, texte, rouge) => {
  if (o && !ACTIONS[o.action].libre && o.action !== 'signaler') noterEvenement(RACINE, { type: 'outil', id, action: o.action, ok, ...(rouge ? { rouge } : {}), ms: Date.now() - debut, agent: o.agent || null, ticket: o.ticket || null, ...(texte ? { texte: texte.replace(/\s+/g, ' ').slice(0, 160) } : {}) });
};
try {
  o = options(process.argv.slice(2));
  const regle = ACTIONS[o.action];
  if (!regle.libre) {
    if (!o.agent && regle.roles.length === 1) o.agent = regle.roles[0];
    if (!regle.roles.includes(o.agent)) refuser(`--agent attend : ${regle.roles.join(', ')}`);
    // Plan, réglages et fiches sont ceux de la branche de développement.
    if (o.action !== 'liberer' && !surDeveloppement(RACINE)) refuser(`la copie principale n'est pas sur ${brancheDeveloppement(RACINE)} : reviens-y d'abord (git switch ${brancheDeveloppement(RACINE)})`);
    const cible = cibleJeton(o.action, o.ticket);
    if (cible !== null) verifierNom(o.ticket);
    if (!consommerJeton(RACINE, o.action, cible, o.agent, process.argv.slice(2))) refuser('appel non reconnu par le garde-fou : lance l\'outil seul sur la ligne, écrit en clair, depuis la racine du projet, en ton propre nom. Si une autre commande est partie entre-temps, ou si la branche visée a bougé, relance l\'appel, seul');
  }
  // Un lancement de tests peut être arrêté par le délai du shell : son début est noté.
  if (['tests', 'demander'].includes(o.action)) noterEvenement(RACINE, { type: 'debut', id, action: o.action, agent: o.agent, ticket: o.ticket });
  ({ tests, demander, verdict, mineurs, perimetre, deroger, rouvrir, regulariser, liberer, preparer, adopter, signaler, bilan, etat, estimer })[o.action](o);
  compter(true);
} catch (e) {
  compter(false, e.message, e.rouge);
  process.stderr.write(`revue : ${e.message}\n`);
  process.exit(1);
}
