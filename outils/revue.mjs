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
//   node outils/revue.mjs demander --ticket T07 --agent codo|codo-renfort --docs "README.md,docs/guide.md" --docs-inchanges "raison"   (Codo)
//        tout est commité ; tests et contrôles verts, lancés par l'outil ; fige le commit
//        --docs : documents mis à jour avec le code (branche, ou docs/ de la copie principale par Concepto) ;
//        --docs-inchanges : pourquoi les autres restent exacts. L'un des deux au moins ; l'outil liste ceux qui citent le code changé
//   node outils/revue.mjs verdict  --ticket T07 --agent testo|securo|concepto --fichier .tmp/<agent>/T07.json
//        { "documents": "ce que tu as vérifié dans les documents et les commentaires" (Testo),
//          "defauts": [ { "gravite": "bloquant|majeur|mineur", "cause": "spécification|test|code|contenu|documentation|environnement",
//          "fichier": "src/a.js:12", "constat": "…", "correction": "…", "test": "…",
//          "non_automatisable": "raison, si aucun script ne peut vérifier la correction" } ] }
//        liste vide = accepté ; un bloquant ou un majeur = refusé (l'outil en décide, pas l'agent)
//   node outils/revue.mjs mineurs  --ticket T07           reporte les mineurs dans points-mineurs.md   (Piloto)
//   node outils/revue.mjs perimetre --figer | --ajouter T26,T27 --raison "…" [--origine T25|captures|audit]   (Piloto, accord de Fef)
//        --origine : la revue qui a trouvé les défauts ; dans la limite du mandat (autonomie.corrections_max), sans question
//   node outils/revue.mjs cloturer --version v1.0.0          version terminée : range ses fiches ; ensuite, perimetre --figer pour la suivante   (Piloto, accord de Fef)
//   node outils/revue.mjs deroger  --ticket T07 --raison "…"                                 (Piloto, accord de Fef)
//   node outils/revue.mjs rouvrir  --ticket T07 --raison "…"  annule un tour coincé ; même relecteurs au suivant (Piloto)
//   node outils/revue.mjs regulariser --raison "…"        accepte le code non relu arrivé sur dev        (Piloto, accord de Fef)
//   node outils/revue.mjs liberer  --id <agent>            rend la place d'un sous-agent mort              (Piloto, accord de Fef)
//   node outils/revue.mjs bilan [--ticket T07]             refus, questions, réponses, temps, blocages répétés
//   node outils/revue.mjs signaler --raison "…" [--ticket T07]  note un blocage jugé à tort          (Piloto)
//   node outils/revue.mjs preparer                         projet déjà commencé : ce qu'adopter ferait, réglages proposés
//   node outils/revue.mjs adopter [--acceptes T14,T16] [--fichier .tmp/piloto/securite.json]
//        met le harnais en route, avec la sécurité choisie : une seule question                          (Piloto, accord de Fef)
//   node outils/revue.mjs suite --agent executo|piloto     suite complète (commande_suite), partie par partie ; reprend où elle en était
//   node outils/revue.mjs captures --agent grapho --dossier recette/captures/<date> --fichier .tmp/grapho/captures.json
//        { "defauts": [ { "gravite", "fichier": "écran", "constat", "correction" } ] } (Grapho-Codex : outils/grapho-codex.mjs --captures)
//   node outils/revue.mjs audit --commit <lu> --fichier .tmp/securo/audit.json                                (Securo)
//   node outils/revue.mjs guides --commit <lu> --fichier .tmp/testo/guides.json    documents de l'utilisateur relus en entier  (Testo)
//   node outils/revue.mjs accepter --piece specs|maquettes|securite --agent testo|concepto|securo --fichier .tmp/<agent>/<piece>.json
//        juge une pièce de conception avant que le périmètre soit fixé ; même forme que captures. Securo peut y ajouter
//        "construites": [ { "exigence": "R-SEC-01", "preuve": "fichier:ligne" } ] : déjà construites, sans test
//   node outils/revue.mjs excepter [--piece specs] --raison "…"   bêta sans toutes ses preuves, ou pièce de conception manquante (Piloto, accord de Fef)
//   node outils/revue.mjs conseil [--reponses "usage=moi,internet=non,apports=code,garde=rien,perte=travail"]
//        sans réponses : les cinq questions ; avec : la sévérité de sécurité conseillée, ce qu'elle accepte et coûte
//        --projet : projet déjà commencé, état des lieux des exigences et demande à préparer
//   node outils/revue.mjs securite --fichier .tmp/piloto/securite.json     change la sécurité du projet (Piloto, accord de Fef)
//        { "raison", "reponses", "severite", "reglages": { "revue", "corriger", "tours", "audit", "audit_perime", "majeur_beta", "exigences_max" },
//          "attention": [ { "nom", "fichiers": ["motif"] } ], "accepter": [ { "quoi", "pourquoi", "classe", "jusqua", "exigence" } ], "retirer": ["RA-01"] } ; seule la raison est obligatoire ; severite ou reglages d'un côté, accepter de l'autre : deux demandes ; severite : aucune, essentielle, équilibrée ou stricte ; jusqua : version (v1.2.0) ou date (2027-01-31)
//   node outils/revue.mjs etat [--ticket T07]            où en est chaque ticket, qui lancer
//   node outils/revue.mjs estimer                         fourchette mesurée sur les tickets acceptés

import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { brancheDeveloppement } from './branches.mjs';
import {
  ACTIONS, DOSSIER_FICHES, GRAVITES, accepterDev, agentsActifs, avecVerrou, barrierePerimetre, cibleJeton, consommerJeton, controleDev, correspond, dansProjet, ecrireFiche, estFait, estSensible, correctifUrgent, etatHarnais, roleDe, vivant,
  fichiersEntre, git, graves, horsRevueRefuses, lireFiche, lireFiches, lireHarnais, mineursAReporter, refusPerimetre, rendrePlaces, surDeveloppement, testsManquants, ticketDeBranche, ticketsDeBranche, ticketsDuPlan, verifierNom, worktreeDe,
} from '../.claude/hooks/harnais.mjs';
import { codeChange, commandesSuite, enregistrerJugement, lignesRecette, manquesRecette, modifierRecette, texteManques, validerDefauts, verifierCaptures } from '../.claude/hooks/harnais-recette.mjs';
import { controlerDocuments, defautDuReglage, lignesDocuments, reglageDocuments } from '../.claude/hooks/harnais-documents.mjs';
import { autreSuite, commandePourNode, compterTests, perime, conseilsSuite, couvertureSuite, fichiersSuivis, nomPourLanceur, oubliesSuite, partiesFaites, rienJoue, texteIllisibles, texteOublies } from '../.claude/hooks/harnais-suite.mjs';
import { appliquerSecurite, attentionARegler, estAttention, etatDesLieux, lignesSecurite, lireDemande, lireReponses, reglagesSecurite, securoRelit, texteConseil, texteQuestions } from '../.claude/hooks/harnais-securite.mjs';
import { PIECES, accepterPiece, excepterPiece, lignesConception, mettreEnService } from '../.claude/hooks/harnais-conception.mjs';
import { cloturer as cloreVersion, fichesCloses, lignesVersion, refusCloture, ticketsAFiger } from '../.claude/hooks/harnais-version.mjs';
import { contradictionsRun, retardsPlan } from '../.claude/hooks/harnais-plan.mjs';
import { ajoutsSousMandat, autonomie, lignesAutonomie, sousMandat } from '../.claude/hooks/harnais-autonomie.mjs';
import { dossierEtat, masquer } from '../.claude/hooks/garde-commun.mjs';
import { lignesBilan, noterEvenement } from '../.claude/hooks/harnais-bilan.mjs';

const RACINE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const dire = (t) => process.stdout.write(`${t}\n`);
// `etat | head -N` ferme la sortie avant la fin : l'action, elle, va à son terme.
process.stdout.on('error', (e) => {
  if (e.code !== 'EPIPE') throw e;
});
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
  const permises = ['--ticket', '--agent', '--fichiers', '--sans-rouge', '--fichier', '--ajouter', '--raison', '--retirer', '--id', '--acceptes', '--dossier', '--commit', '--reponses', '--piece', '--origine', '--version', '--docs', '--docs-inchanges'];
  for (let i = 0; i < reste.length; i++) {
    if (reste[i] === '--figer') o.figer = true;
    else if (reste[i] === '--projet') o.projet = true;
    else if (permises.includes(reste[i]) && i + 1 < reste.length) o[reste[i].slice(2).replace('-', '_')] = reste[++i];
    else refuser(`option inconnue ou sans valeur : ${reste[i]}`);
  }
  // Écrites dans des fiches versionnées.
  for (const k of ['raison', 'sans_rouge', 'docs_inchanges']) {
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
  const points = attentionARegler(reglagesSecurite(RACINE));
  if (points.length) refuser(`points d'attention sans fichiers dans configuration/harnais.json (securite.attention) : ${points.join(' ; ')}. Piloto écrit leurs motifs, avec l'accord de Fef ; sans eux, Securo ne relirait rien`);
  return c;
}

function propre(wt, ...o) {
  const reste = git(wt, 'status', '--porcelain', ...o);
  if (reste) refuser(`tout doit être commité dans le worktree ; il reste :\n${reste.split('\n').slice(0, 8).join('\n')}`);
}

/** Deux revues en même temps : la seconde attend son tour. Derrière une suite complète, elle attendrait trop : refusée. */
function attenteTests() {
  if (o?.action === 'suite' || (lireSuivi() && vivant(lireSuivi().pid))) return 1000;
  if (fs.existsSync(path.join(etatHarnais(RACINE), 'tests.verrou'))) dire('… un autre agent lance des tests du harnais : j\'attends mon tour (4 min au plus)');
  return 240000;
}

/** Lance une commande par lancer.mjs (dossier temporaire, durée bornée) ; un seul lancement à la fois. Rend son code. */
let sortie = null; // sortie du dernier lancement, null si elle ne se lit pas
const etapes = []; // durée de chaque lancement, notée au bilan : dit où passe le temps d'une demande de revue
function executer(role, wt, commande, duree, stdio = 'inherit') {
  const t0 = Date.now();
  const code = lancerSeul(role, wt, commande, duree, stdio);
  etapes.push({ s: Math.round((Date.now() - t0) / 1000), code, commande: commande.slice(0, 120) });
  return code;
}
function lancerSeul(role, wt, commande, duree, stdio) {
  // Hérité d'un lancement de node --test, il ferait sauter les tests, comptés verts à tort.
  const { NODE_TEST_CONTEXT, ...env } = process.env;
  const verrou = path.join(etatHarnais(RACINE), 'tests.verrou');
  sortie = null;
  return avecVerrou(RACINE, 'tests', () => {
    const r = spawnSync(process.execPath, [path.join(RACINE, 'outils', 'lancer.mjs'), '--agent', role, '--dans', wt, '--duree', String(duree), '--lignes', '25', '--', commande], { cwd: RACINE, env: { ...env, HARNAIS_VERROU: verrou }, stdio: ['ignore', stdio, stdio] });
    try {
      sortie = fs.readFileSync(path.join(RACINE, fs.readFileSync(path.join(verrou, 'sortie'), 'utf8')), 'utf8').replace(/^\$ .*\n# dossier.*\n# TEMP.*\n/, '');
    } catch {
      /* sortie illisible : on ne sait pas, le code de retour décide comme avant */
    }
    return r;
  }, { attente: attenteTests(), age: (duree + 1) * 60000 }).status;
}
function lancer(c, role, wt, commande, duree = c.duree_max_minutes, conseil = 'réduis les tests du ticket (duree_max_minutes de configuration/harnais.json)') {
  const code = executer(role, wt, commande, duree);
  if (code === 124) refuser(`arrêté après ${duree} min : ${conseil}`);
  return code;
}

// --- Tests voisins (ClaudeUI, T59-d mergé avec cinq fichiers de tests rouges, 2026-12-23) ---

const TEST_LANCABLE = /(^|\/)test_[^/]*\.py$|_test\.\w+$|\.(test|spec)\.\w+$/;
const GENERIQUE = /^(index|main|__init__|__main__|mod|utils?|types|config)\.\w+$/i;
const pourMotif = (t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
/** Un texte de test cite-t-il ce fichier : par son nom, ou par le module Python ? */
function cite(texte, f) {
  const base = path.posix.basename(f);
  // « index.js » ne dit rien seul : son dossier doit suivre.
  const nom = GENERIQUE.test(base) ? f.split('/').slice(-2).join('/') : base;
  if (new RegExp(`(?<![\\w-])${pourMotif(nom)}(?!\\w)`).test(texte)) return true;
  if (!f.endsWith('.py')) return false;
  const [module, ...parents] = f.slice(0, -3).split('/').reverse();
  const paquet = parents.reverse().join('.');
  return new RegExp(`\\b${pourMotif([paquet, module].filter(Boolean).join('.'))}\\b`).test(texte) || (!!paquet && new RegExp(`from\\s+${pourMotif(paquet)}\\s+import[^\\n]*\\b${pourMotif(module)}\\b`).test(texte));
}

/** Tests suivis, pas enregistrés pour ce ticket, qui ont changé avec lui ou qui citent un fichier qu'il change ; les plus concernés d'abord. */
function testsVoisins(wt, touches, enregistres) {
  const produits = touches.filter((f) => !TEST_LANCABLE.test(f) && !/\.(md|txt)$/i.test(f));
  return (git(wt, '-c', 'core.quotepath=off', 'ls-files') || '').split(/\r?\n/).filter((f) => TEST_LANCABLE.test(f) && !enregistres.includes(f) && fs.existsSync(path.join(wt, f))).map((f) => {
    const texte = fs.readFileSync(path.join(wt, f), 'utf8');
    return { f, n: (touches.includes(f) ? 1000 : 0) + produits.filter((x) => cite(texte, x)).length };
  }).filter((x) => x.n).sort((a, b) => b.n - a.n || a.f.localeCompare(b.f)).map((x) => x.f);
}

/**
 * Lance les tests voisins avant d'ouvrir la revue. Un rouge arrête le ticket s'il est vert sur la branche de
 * développement ; déjà rouge là-bas, il est signalé aux relecteurs. Rend ce que la fiche en garde.
 */
function verifierVoisins(c, o, wt, touches, enregistres) {
  const tous = testsVoisins(wt, touches, enregistres);
  const liste = tous.slice(0, c.voisins_max);
  if (!liste.length) return null;
  const commande = (l) => commandeTests(c, l);
  const dev = brancheDeveloppement(RACINE);
  const reste = tous.length - liste.length;
  dire(`▶ ${liste.length} fichier(s) de tests voisins, qui citent ce que le ticket change${reste ? ` (${reste} autre(s) laissé(s) à la suite complète)` : ''} : ${liste.join(', ')}`);
  const code = executer(o.agent, wt, commande(liste), c.duree_max_minutes);
  if (rienJoue(code, sortie)) {
    dire(`  ⚠ ${AUCUN_TEST} : rien n'est prouvé pour les tests voisins, la suite complète les lancera.`);
    return { lances: [], inacheves: liste };
  }
  if (code === 0) return { lances: liste };
  if (code === 124) {
    dire(`  ⚠ tests voisins arrêtés après ${c.duree_max_minutes} min, rien n'est prouvé pour eux : la suite complète les lancera.`);
    return { lances: [], inacheves: liste };
  }
  // Un par un, pour dire lesquels, et s'ils l'étaient déjà.
  const rouges = liste.filter((f) => executer(o.agent, wt, commande([f]), c.duree_max_minutes, 'ignore') !== 0);
  const avant = rouges.filter((f) => fs.existsSync(path.join(RACINE, f)) && executer(o.agent, RACINE, commande([f]), c.duree_max_minutes, 'ignore') !== 0);
  const siens = rouges.filter((f) => !avant.includes(f));
  if (siens.length) rouge(`tests voisins rouges à cause de ce ticket (verts sur ${dev}) : ${siens.join(', ')}. Corrige le code, ou fais adapter ces tests par Testo s'ils sont périmés (il les enregistre)`);
  if (avant.length) dire(`  ⚠ tests voisins déjà rouges sur ${dev}, avant ce ticket : ${avant.join(', ')}. À signaler à Piloto : un ticket à part.`);
  return { lances: liste, deja_rouges: avant };
}

/** Fichiers donnés à la commande de tests : protégés s'ils portent autre chose que des lettres simples. */
const citer = (fichiers) => fichiers.map((x) => (/^[\w@./-]+$/.test(x) ? x : `"${x}"`)).join(' ');
const commandeTests = (c, fichiers) => c.commande_tests.replace('{fichiers}', () => citer(fichiers.map((f) => nomPourLanceur(f, c.commande_tests))));
const AUCUN_TEST = "aucun test n'a été joué (fichier que le lanceur ne reconnaît pas, ou argument refusé)";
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
  // La règle des documents vaut pour les tickets commencés avec elle : un travail en cours n'est pas arrêté.
  reglageLisible(c);
  if (f.documents_exiges === undefined) f.documents_exiges = !f.tests && !!reglageDocuments(c);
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
    code = lancer(c, 'testo', wt, commandeTests(c, fichiers));
    if (rienJoue(code, sortie)) refuser(`${AUCUN_TEST} : ce n'est ni un rouge, ni un vert. Lis la sortie ci-dessus ; --fichiers ne prend que des fichiers de tests, pas leurs fichiers d'aide`);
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

/** Sécurité en vigueur ; un projet d'avant doit avoir un niveau lisible. */
function securiteEnVigueur() {
  const s = reglagesSecurite(RACINE);
  if (s.ancien && !s.niveau) refuser('niveau de sécurité illisible dans configuration/projet.md : aucun, léger ou complet, seul dans la cellule');
  return s;
}

/** Relecteurs du tour, d'après les fichiers réellement modifiés (et le marquage du plan). */
function relecteurs(c, t, f, wt, tete) {
  const securite = securiteEnVigueur();
  // Commit du tour précédent introuvable (historique refait) : comparaison entière, comme au premier tour.
  const premier = !f.tour || git(wt, 'cat-file', '-e', `${f.commit}^{commit}`) === null;
  // --no-renames : un fichier sorti d'un dossier sensible compte sous ses deux noms.
  const touches = premier ? fichiersEntre(wt, brancheDeveloppement(RACINE), tete, '--no-renames', '--merge-base') : fichiersEntre(wt, f.commit, tete, '--no-renames');
  // Tour annulé : ses relecteurs n'ont pas tous vu ce commit, ils reviennent.
  const demandeurs = premier ? [] : f.annule ? f.relecteurs : Object.entries(f.verdicts).filter(([, v]) => graves(v.defauts).length).map(([r]) => r);
  const r = new Set(['testo', ...demandeurs]);
  const groupe = ticketsDeBranche(RACINE, t.Branche);
  const p = lireFiche(RACINE, 'perimetre');
  // Le marquage vaut au premier tour ; ensuite, seulement si la branche porte plusieurs tickets.
  const marque = (est, liste) => (premier || groupe.length > 1) && [t, ...groupe].some((x) => est(x) || (p?.[liste] || []).includes(x.Id));
  if (securoRelit(securite, c, touches, horsRevueRefuses(c, touches).length > 0, { sensible: marque(estSensible, 'sensibles'), attention: marque(estAttention, 'attention') })) r.add('securo');
  if (correspond2(touches, c.contenu)) r.add('concepto');
  return { liste: ['testo', 'securo', 'concepto'].filter((x) => r.has(x)), touches };
}
const correspond2 = (fichiers, motifs) => fichiers.some((x) => correspond(x, motifs));

const contenusNouveaux = (c, wt, dev, tete) => fichiersEntre(wt, dev, tete, '--merge-base', '--diff-filter=A').filter((x) => correspond(x, c.contenu));

/** Réglage « documents » mal écrit : refusé partout où il sert, sinon la règle serait coupée sans que personne le sache. */
function reglageLisible(c) {
  const defaut = defautDuReglage(c);
  if (defaut) refuser(`${defaut}. Piloto le corrige, avec l'accord de Fef`);
}

/** Documents et commentaires du ticket : refus en une fois, avant de lancer les tests. Rend ce que garde la fiche, ou null. */
function verifierDocuments(c, o, f, wt, dev, tete) {
  reglageLisible(c);
  const d = reglageDocuments(c);
  if (!d) return null;
  const code = horsRevueRefuses(c, fichiersEntre(wt, dev, tete, '--no-renames', '--merge-base')).filter((x) => !correspond(x, TESTS_USUELS));
  if (!code.length) return null;
  const { refus, note } = controlerDocuments({ racine: RACINE, wt, dev, tete, d, code, docs: o.docs, inchanges: o.docs_inchanges });
  if (!refus.length) return note;
  if (f.documents_exiges) refuser(`documents pas à jour (demande de Fef : dans le ticket, pas après) :\n${refus.map((r) => `  - ${r}.`).join('\n')}`);
  dire(`⚠ Documents, demandé dès le prochain ticket : ${refus.join(' ; ')}.`);
  return null;
}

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
  const documents = verifierDocuments(c, o, f, wt, dev, tete);
  const nouveaux = contenusNouveaux(c, wt, dev, tete);
  if (nouveaux.length > c.exemplaire_max && !f.exemplaire) {
    // Exemplaire : un autre ticket accepté qui a produit du contenu, dans la limite.
    if (!lireFiches(RACINE).some((x) => x.ticket !== t.Id && x.etat === 'accepte' && x.contenu_nouveau > 0 && x.contenu_nouveau <= c.exemplaire_max)) {
      refuser(`${nouveaux.length} contenus nouveaux d'un coup : un exemplaire (${c.exemplaire_max} au plus) doit d'abord être accepté dans un ticket à part`);
    }
  }
  if (fichiersTests.length) {
    const code = lancer(c, o.agent, wt, commandeTests(c, fichiersTests));
    if (rienJoue(code, sortie)) refuser(`${AUCUN_TEST} : rien ne prouve ce ticket. Vérifie commande_tests et les noms enregistrés par Testo`);
    if (code !== 0) rouge('les tests du ticket ne passent pas');
  }
  const change = fichiersEntre(wt, dev, tete, '--no-renames', '--merge-base');
  if (o.agent === 'testo') {
    // Ticket qui ne change que des tests (ClaudeUI, T61) : pas de Codo à lancer pour une seule commande.
    const code = horsRevueRefuses(c, change).filter((x) => !correspond(x, TESTS_USUELS));
    if (code.length) refuser(`ce ticket change aussi ${code.slice(0, 4).join(', ')} : c'est à Codo de demander la revue`);
  }
  const voisins = verifierVoisins(c, o, wt, change, fichiersTests);
  if (c.commande_controles && lancer(c, o.agent, wt, c.commande_controles) !== 0) rouge('les contrôles automatiques ne passent pas');
  if (git(wt, 'rev-parse', 'HEAD') !== tete) refuser('la branche a bougé pendant les tests : recommence');
  const { liste: prevus } = relecteurs(c, t, f, wt, tete);
  // Testo ne relit pas ses propres tests : Concepto les compare aux spécifications.
  const liste = o.agent === 'testo' ? ['concepto', ...prevus.filter((r) => r === 'securo')] : prevus;
  if (f.tour && !f.annule) f.historique.push({ tour: f.tour, commit: f.commit, relecteurs: f.relecteurs, verdicts: f.verdicts, demande: f.demande });
  Object.assign(f, { etat: 'revue', tour: f.tour + 1, commit: tete, relecteurs: liste, verdicts: {}, demande: maintenant(), contenu_nouveau: nouveaux.length, documents });
  const s = securiteEnVigueur();
  f.regles_securite = s.ancien ? null : { corriger: s.corriger, tours: s.tours };
  f.voisins = voisins;
  delete f.derogation;
  delete f.annule;
  ecrireFiche(RACINE, t.Id, f);
  dire(`✔ ${t.Id} : revue du tour ${f.tour} ouverte sur ${tete.slice(0, 7)}, branche figée. Relecteurs : ${liste.join(', ')}.`);
  for (const l of lignesDocuments(documents)) dire(`  ${l}`);
  if (etapes.length) dire(`  Durées : ${etapes.map((e) => `${e.s} s`).join(' + ')} de tests (détail au bilan).`);
  const suivis = (git(wt, '-c', 'core.quotepath=off', 'ls-files') || '').split(/\r?\n/);
  const vides = [...c.sensibles, ...c.contenu].filter((m) => !suivis.some((x) => correspond(x, [m])));
  if (vides.length) dire(`  ⚠ Motifs de configuration/harnais.json qui ne désignent aucun fichier : ${vides.join(', ')}.`);
}

/** `securite` : règles selon lesquelles Securo classe ses défauts ; null = gravité donnée telle quelle. */
function lireDefauts(fichier, { recette = false, securite = null, tours = 0 } = {}) {
  const p = path.resolve(RACINE, fichier || '');
  if (!fichier || !p.startsWith(path.join(RACINE, '.tmp') + path.sep)) refuser('--fichier attend un fichier JSON de .tmp/');
  let v;
  try {
    v = JSON.parse(fs.readFileSync(p, 'utf8'));
  } catch (e) {
    refuser(`verdict illisible : ${e.message}`);
  }
  return validerDefauts(v, { recette, tours, securite });
}

/** Ce que le relecteur dit avoir vérifié dans les documents ; obligatoire pour celui qui juge le ticket. */
function lireDocumentsLus(fichier) {
  const t = JSON.parse(fs.readFileSync(path.resolve(RACINE, fichier), 'utf8')).documents;
  return typeof t === 'string' && t.trim().length >= 15 ? masquer(t.trim()).slice(0, 600) : null;
}

function verdict(o) {
  // Règles figées à l'ouverture du tour : un changement de sévérité ne vaut que pour le suivant.
  const ouverte = o.agent === 'securo' ? lire(o) : null;
  const defauts = lireDefauts(o.fichier, { securite: ouverte?.regles_securite || null, tours: (ouverte?.historique || []).filter((x) => x.verdicts.securo).length });
  avecVerrou(RACINE, `fiche-${verifierNom(o.ticket)}`, () => {
    const { t, wt, tete } = situer(o);
    const f = lire(o);
    if (f?.etat !== 'revue') refuser(`aucune revue ouverte pour ${t.Id}`);
    if (!f.relecteurs.includes(o.agent)) refuser(`${o.agent} n'est pas relecteur de ce tour (${f.relecteurs.join(', ')})`);
    if (f.verdicts[o.agent]) refuser('ton verdict est déjà rendu pour ce tour');
    if (tete !== f.commit) refuser(`la branche a bougé pendant la revue (${tete.slice(0, 7)} au lieu de ${f.commit.slice(0, 7)}) : préviens Piloto (« revue.mjs rouvrir »)`);
    // Le verdict porte sur le commit relu : un test que Testo ajoute ou corrige en relisant peut rester dans le worktree
    // (Mission Data, T32 : il devait le sortir, rendre son verdict, puis le remettre). Tout autre fichier modifié refuse.
    const modifies = (git(wt, '-c', 'core.quotepath=off', 'diff', '--name-only', 'HEAD') || '').split(/\r?\n/).filter(Boolean);
    if (modifies.some((x) => !correspond(x, TESTS_USUELS))) propre(wt, '--untracked-files=no');
    const lus = lireDocumentsLus(o.fichier);
    if (f.documents && !lus && o.agent === (f.relecteurs.includes('testo') ? 'testo' : f.relecteurs[0])) refuser(`« documents » attendu dans ton verdict : ce que tu as vérifié, en une phrase. ${lignesDocuments(f.documents).join(' ')} Un document ou un commentaire devenu faux est un défaut du ticket (cause « documentation »)`);
    f.verdicts[o.agent] = { defauts, ...(lus ? { documents: lus } : {}), commit: f.commit, quand: maintenant() };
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
    if (modifies.length) dire(`  Tests modifiés, pas encore commités : ${modifies.join(', ')}. Quand tous les verdicts sont rendus, commite-les puis « revue.mjs tests » ; si le ticket est accepté, ils demandent un nouveau tour ou un autre ticket.`);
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
  if (!ticketsDuPlan(RACINE).length) refuser('aucun ticket dans le plan');
  const plan = ticketsAFiger(RACINE);
  ecrireFiche(RACINE, 'perimetre', { tickets: plan.map((t) => t.Id), sensibles: plan.filter(estSensible).map((t) => t.Id), attention: plan.filter(estAttention).map((t) => t.Id), fixe: maintenant(), ajouts: [] });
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
  const suiteUsuelle = scripts.test ? 'npm test' : (c.commande_tests || p.commande_tests)?.includes('pytest') ? (c.commande_tests || p.commande_tests).replace(/\s*\{fichiers\}/, '') : null;
  if (suiteUsuelle && (c.commande_suite === null || c.commande_suite === undefined)) p.commande_suite = suiteUsuelle;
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

/** En route : un périmètre, ou entre deux versions (le contrôle de la branche de développement continue). */
const enRoute = () => !!lireHarnais(RACINE)?.actif && !!(lireFiche(RACINE, 'perimetre') || lireFiche(RACINE, 'dev'));

/** Ce qui ferait échouer la suite plus tard, dit dès le réglage. */
function remarquesSuite(c) {
  const oublies = oubliesSuite(RACINE, c);
  return [...(oublies.length ? [texteOublies(oublies)] : []), ...conseilsSuite(c, fichiersSuivis(RACINE), undefined, lireFiche(RACINE, 'recette')?.suite?.faites)];
}

function preparer(o) {
  const c = lireHarnais(RACINE) || {};
  if (enRoute()) return dire('Le harnais est déjà en route sur ce projet.');
  const p = propositions(c);
  dire('Réglages de configuration/harnais.json (à valider par Fef) :');
  for (const k of ['commande_tests', 'commande_controles', 'sensibles', 'contenu']) dire(`  ${k} : ${c[k] !== null && c[k] !== undefined ? `${JSON.stringify(c[k])} (réglé)` : k in p ? `proposé ${JSON.stringify(p[k])}` : 'à remplir'}`);
  for (const k of ['commande_suite', 'interface']) dire(`  ${k} (avant la première bêta) : ${c[k] !== null && c[k] !== undefined ? `${JSON.stringify(c[k])} (réglé)` : k in p ? `proposé ${JSON.stringify(p[k])}` : 'à remplir'}`);
  const regles = { ...p, ...Object.fromEntries(Object.entries(c).filter(([, v]) => v !== null && v !== undefined)) };
  for (const l of remarquesSuite(regles)) dire(`  ⚠ ${l}`);
  dire(`  agents_paralleles : ${c.agents_paralleles ?? 1}`);
  const ouverts = ticketsOuverts(listeAcceptes(o));
  dire(`Tickets ouverts : ${ouverts.length}`);
  decrire(ouverts);
  dire('Tickets que leurs relecteurs ont déjà acceptés : à nommer dans --acceptes, pour ne pas refaire leur revue.');
  dire('Ensuite : node outils/revue.mjs adopter [--acceptes <a>,<b>] (une seule question à Fef).');
}

/** Met le harnais en route sur un projet déjà commencé : rien n'est refait, rien n'est perdu. */
function adopter(o) {
  const reprise = !!(lireFiche(RACINE, 'perimetre') || lireFiche(RACINE, 'dev'));
  if (enRoute()) refuser('le harnais est déjà en route sur ce projet');
  reglages();
  // Lue avant toute écriture : une demande refusée laisse le projet comme il était.
  const changement = o.fichier ? lireDemande(RACINE, o.fichier) : null;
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
  if (changement) {
    appliquerSecurite(RACINE, changement.apres);
    dire(`✔ sécurité du projet : ${changement.apres.severite}.`);
  }
  dire('  Commite maintenant configuration/harnais.json et journaux/harnais/ : tant qu\'ils ne le sont pas, un git stash remettrait le harnais à l\'arrêt.');
  decrire(ouverts);
}

function perimetre(o) {
  let p = lireFiche(RACINE, 'perimetre');
  const ids = ticketsDuPlan(RACINE).map((t) => t.Id);
  const sensibles = ticketsDuPlan(RACINE).filter(estSensible).map((t) => t.Id);
  if (o.figer) {
    if (p) refuser('le périmètre est déjà fixé : --ajouter <ticket> --raison "…"');
    const bloque = refusPerimetre(RACINE);
    if (bloque) refuser(bloque);
    return dire(`✔ périmètre fixé : ${fixerPerimetre()} tickets.`);
  }
  const urgent = !p && correctifUrgent(RACINE, o.ajouter || '');
  if (!p && !urgent) refuser('fixe d\'abord le périmètre : --figer');
  if (urgent) p = { tickets: [], sensibles: [], attention: [], ajouts: [], fixe: maintenant(), correctif: true };
  // Plusieurs tickets, une seule question à Fef ; tous ou aucun.
  const nouveaux = [...new Set((o.ajouter || '').split(',').map((x) => x.trim()).filter(Boolean))];
  if (!nouveaux.length) refuser('--ajouter attend un ou plusieurs tickets, séparés par des virgules');
  for (const id of nouveaux) {
    if (!ids.includes(id)) refuser(`${id} n'est pas dans le plan`);
    if (p.tickets.includes(id)) refuser(`${id} est déjà dans le périmètre`);
  }
  if (!o.raison) refuser('--raison est obligatoire');
  const bloque = refusPerimetre(RACINE, o.ajouter);
  if (bloque) refuser(bloque);
  const mandat = sousMandat(RACINE, nouveaux, o.origine);
  const marquesAttention = ticketsDuPlan(RACINE).filter(estAttention).map((t) => t.Id);
  for (const id of nouveaux) {
    p.tickets.push(id);
    if (sensibles.includes(id)) p.sensibles = [...(p.sensibles || []), id];
    if (marquesAttention.includes(id)) p.attention = [...(p.attention || []), id];
    p.ajouts.push({ ticket: id, raison: o.raison, ...(o.origine ? { origine: o.origine } : {}), ...(mandat ? { mandat: true } : {}), quand: maintenant() });
  }
  ecrireFiche(RACINE, 'perimetre', p);
  const s = nouveaux.length > 1 ? 's' : '';
  dire(`✔ ${nouveaux.join(', ')} ajouté${s} au périmètre (${p.ajouts.length} ajout(s) depuis qu'il est fixé)${mandat ? `, sous mandat de Fef : corrections nées de ${o.origine}, ${ajoutsSousMandat(p).length} sur ${autonomie(RACINE).corrections_max}. Dis-le-lui à son retour` : ''}.`);
  if (urgent) dire('  Version de correction : ce périmètre ne contient qu\'elle. Une fois livrée, clos-la (revue.mjs cloturer --version vX.Y.Z), puis fixe celui de la version suivante.');
}

/** Version terminée : ses fiches sont rangées, le périmètre de la suivante peut être fixé. */
function cloturer(o) {
  const bloque = refusCloture(RACINE, o.version);
  if (bloque) refuser(bloque);
  const { faits, reportes, gardees } = cloreVersion(RACINE, o.version);
  dire(`✔ version ${o.version} close : ${faits.length} ticket(s) fait(s), ${reportes.length} reporté(s) ; fiches rangées dans ${DOSSIER_FICHES}/${o.version}/.`);
  if (gardees.length) dire(`  ${gardees.join(', ')} : commencé(s), pas mergé(s) ; fiche gardée, le travail reprendra où il en est.`);
  dire(`  Commite maintenant ${DOSSIER_FICHES}/, puis suis « Passer à la version suivante » de tes consignes.`);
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
  if (!o.id || !(o.id in agentsActifs(RACINE))) refuser(`aucun agent actif « ${o.id} » (actifs : ${Object.keys(agentsActifs(RACINE)).join(', ') || 'aucun'})`);
  rendrePlaces(RACINE, [o.id]);
  dire(`✔ place de ${o.id} libérée.`);
}

/** Blocage jugé à tort, par Fef ou par Piloto : seul ce jugement ne peut pas se compter tout seul. */
function signaler(o) {
  if (!o.raison) refuser('--raison est obligatoire');
  noterEvenement(RACINE, { type: 'a-tort', agent: o.agent, ticket: o.ticket || null, raison: o.raison });
  dire('✔ blocage à tort noté.');
}

// --- Recette : ce qu'une bêta doit prouver (harnais-recette.mjs) --------------

/** Fichiers qui feraient tourner la suite sur autre chose que le commit. Une image ou un document posé à la racine n'y change rien. */
function pasCommites(c, nouveaux) {
  const l = (...a) => (git(RACINE, '-c', 'core.quotepath=off', ...a) || '').split(/\r?\n/).filter(Boolean);
  const inconnus = nouveaux ? l('ls-files', '--others', '--exclude-standard').filter((x) => !/^[^/]+\.(jpe?g|png|gif|webp|pdf|md|txt|docx?)$/i.test(x)) : [];
  return horsRevueRefuses(c, [...l('diff', '--name-only', 'HEAD'), ...inconnus]);
}

const SUIVI = () => path.join(etatHarnais(RACINE), 'suite-en-cours.json');
function lireSuivi() {
  try {
    return JSON.parse(fs.readFileSync(SUIVI(), 'utf8'));
  } catch {
    return null; // aucune suite notée
  }
}
/** Avancement lu par la veille, pour que la console bouge ; effacé à la fin, laissé si le processus est tué. */
const suivreSuite = (etat) => {
  const f = SUIVI();
  const suivi = lireSuivi();
  const autre = suivi && !perime(f, suivi) ? suivi.pid : null;
  // Suite d'un autre processus encore vivant : celle-ci va être refusée par le verrou, elle n'y touche pas.
  if (autre && autre !== process.pid && vivant(autre)) return;
  if (!etat) return fs.rmSync(f, { force: true });
  fs.mkdirSync(path.dirname(f), { recursive: true });
  fs.writeFileSync(f, JSON.stringify(etat));
};

/** Laisse finir la suite d'un autre projet avant de commencer, 3 h au plus. Une suite commencée, elle, ne s'interrompt pas. */
function attendreSonTour(agent, total) {
  const debut = Date.now();
  let dit = 0;
  while (autreSuite(RACINE) && Date.now() - debut < 3 * 3600000) {
    suivreSuite({ pid: process.pid, agent, partie: 0, total, faites: 0, debut, depuis: debut, attente: true });
    if (Date.now() - dit > 600000) {
      dit = Date.now();
      dire('… une suite complète tourne dans un autre projet : celle-ci commence dès qu\'elle est finie, 3 h au plus. Rien à faire ; ne la relance pas');
    }
    Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 2000);
  }
}

function suite(o) {
  const c = lireHarnais(RACINE) || refuser('configuration/harnais.json absent');
  const commandes = commandesSuite(c);
  if (!commandes.length) refuser("commande_suite n'est pas réglée dans configuration/harnais.json : la commande de la suite complète, parcours de bout en bout compris, ou une liste de commandes (accord de Fef)");
  attendreSonTour(o.agent, commandes.length); // avant de lire le commit à prouver : il peut changer pendant l'attente
  const tete = git(RACINE, 'rev-parse', 'HEAD');
  const s0 = lireFiche(RACINE, 'recette')?.suite;
  const oublies = oubliesSuite(RACINE, c);
  if (oublies.length) refuser(texteOublies(oublies));
  const sansControle = texteIllisibles(couvertureSuite(commandes, fichiersSuivis(RACINE), c.hors_suite || []));
  if (sansControle) dire(`  ⚠ ${sansControle}`);
  // Même code : les parties déjà vertes restent acquises, même si la liste a changé autour d'elles.
  const reprise = s0 && codeChange(RACINE, c, s0.commit, tete)?.length === 0;
  const faites = reprise ? partiesFaites(s0.faites, commandes) : [];
  if (reprise && s0.ok && JSON.stringify(s0.commandes) === JSON.stringify(commandes)) return dire(`✔ suite complète déjà verte sur ce code (${s0.commit.slice(0, 7)}, ${s0.quand}).`);
  const sales = pasCommites(c, !faites.length);
  if (sales.length) refuser(`la suite prouve un commit, et du code n'est pas commité : ${sales.slice(0, 8).join(', ')}. Commite-le par un ticket, retire-le, ou ajoute-le à .gitignore`);
  const s = { ...(reprise ? s0 : { commit: tete, echecs: 0 }), commandes, faites, ok: false };
  const garder = () => modifierRecette(RACINE, (f) => {
    f.suite = { ...s, quand: maintenant() };
  });
  garder();
  // Un dossier ne se lance plus tel quel depuis Node 21, un motif pas avant : la liste des fichiers marche partout.
  let lancees;
  try {
    lancees = commandes.map((x) => commandePourNode(x, RACINE));
  } catch (e) {
    refuser(e.message);
  }
  const limite = c.duree_suite_minutes ?? 9;
  const debut = Date.now();
  for (let i = 0; i < commandes.length; i++) {
    if (s.faites.some((f) => f.commande === commandes[i])) continue;
    dire(`▶ suite complète, partie ${i + 1} sur ${commandes.length}${/\bnode\b/.test(commandes[i]) ? ` (Node ${process.versions.node})` : ''}`);
    const t0 = Date.now();
    suivreSuite({ pid: process.pid, agent: o.agent, partie: i + 1, total: commandes.length, faites: s.faites.length, debut, depuis: t0, limite });
    const code = lancer(c, o.agent, RACINE, lancees[i], c.duree_suite_minutes, `c'est la limite d'une partie (partie ${i + 1} sur ${commandes.length}), pas de toute la suite. Découpe cette partie en plusieurs dans commande_suite (accord de Fef) : les parties déjà vertes sont gardées. À défaut, augmente duree_suite_minutes et laisse Piloto la lancer en tâche de fond`);
    const bouge = [...(codeChange(RACINE, c, tete, 'HEAD') || ['historique réécrit']), ...pasCommites(c, false)];
    if (git(RACINE, 'rev-parse', 'HEAD') !== tete && !bouge.length) dire('  (des documents ont été commités entre-temps : sans effet)');
    if (bouge.length) refuser(`le code a changé pendant la suite (${bouge.slice(0, 5).join(', ')}) : cette partie ne prouve rien, relance`);
    if (code === 0 && compterTests(sortie) === 0) refuser(`partie ${i + 1} sur ${commandes.length} : ${AUCUN_TEST}, elle ne prouve rien. Corrige-la dans commande_suite (accord de Fef)`);
    if (code !== 0) {
      s.echecs += 1;
      garder();
      rouge(`suite complète rouge, partie ${i + 1} sur ${commandes.length}. Corrige par un ticket ; la relance reprend à cette partie si le code n'a pas changé`);
    }
    s.faites.push({ commande: commandes[i], ms: Date.now() - t0, quand: maintenant() });
    garder();
    if (Date.now() - t0 > limite * 45000) dire(`  ⚠ partie ${i + 1} : ${Math.round((Date.now() - t0) / 6000) / 10} min, proche de la limite de ${limite} min par partie. Propose de la découper avant qu'elle soit arrêtée`);
  }
  s.ok = true;
  garder();
  dire(`✔ suite complète verte sur ${tete.slice(0, 7)}, ${commandes.length} partie(s).`);
}

const compterDefauts = (l) => GRAVITES.map((g) => `${l.filter((d) => d.gravite === g).length} ${g}(s)`).join(', ');

function captures(o) {
  const images = verifierCaptures(RACINE, o.dossier);
  const defauts = lireDefauts(o.fichier, { recette: true });
  enregistrerJugement(RACINE, 'captures', { defauts, commit: git(RACINE, 'rev-parse', 'HEAD'), par: o.agent, dossier: o.dossier });
  dire(`✔ jugement de ${images.length} capture(s) enregistré : ${compterDefauts(defauts)}.`);
}

function audit(o) {
  const sha = o.commit && /^[0-9a-f]{7,40}$/i.test(o.commit) && git(RACINE, 'rev-parse', '--verify', '--quiet', `${o.commit}^{commit}`);
  if (!sha || git(RACINE, 'merge-base', '--is-ancestor', sha, 'HEAD') === null) refuser(`--commit attend le commit de ${brancheDeveloppement(RACINE)} que tu as audité (git rev-parse HEAD, lu au début de l'audit)`);
  const s = securiteEnVigueur();
  const defauts = lireDefauts(o.fichier, { recette: true, securite: s.ancien ? null : s });
  enregistrerJugement(RACINE, 'audit', { defauts, commit: sha, par: o.agent, severite: s.severite });
  dire(`✔ audit enregistré sur ${sha.slice(0, 7)} : ${compterDefauts(defauts)}.`);
}

/** Documents de l'utilisateur, relus en entier face au produit avant une bêta. */
function guides(o) {
  const c = lireHarnais(RACINE);
  reglageLisible(c);
  if (!reglageDocuments(c)?.guides.length) refuser('aucun guide déclaré (réglage « documents.guides » de configuration/harnais.json)');
  if (!fichiersSuivis(RACINE).some((f) => correspond(f, reglageDocuments(c).guides))) refuser('« documents.guides » de configuration/harnais.json ne désigne aucun fichier : rien à relire');
  const sha = o.commit && /^[0-9a-f]{7,40}$/i.test(o.commit) && git(RACINE, 'rev-parse', '--verify', '--quiet', `${o.commit}^{commit}`);
  if (!sha || git(RACINE, 'merge-base', '--is-ancestor', sha, 'HEAD') === null) refuser(`--commit attend le commit de ${brancheDeveloppement(RACINE)} que tu as lu (git rev-parse HEAD, au début de la relecture)`);
  const defauts = lireDefauts(o.fichier, { recette: true });
  enregistrerJugement(RACINE, 'guides', { defauts, commit: sha, par: o.agent });
  dire(`✔ relecture des guides enregistrée sur ${sha.slice(0, 7)} : ${compterDefauts(defauts)}.`);
}

/** Pièce de conception jugée par un autre que son auteur ; sans elles, aucun ticket ne s'ouvre. */
function accepter(o) {
  if (PIECES[o.piece]?.role !== o.agent) refuser(`--piece attend ${Object.entries(PIECES).map(([k, p]) => `${k} (${p.role})`).join(', ')}`);
  const defauts = lireDefauts(o.fichier, { recette: true });
  const { construites } = JSON.parse(fs.readFileSync(path.resolve(RACINE, o.fichier), 'utf8'));
  const refuses = accepterPiece(RACINE, o.piece, defauts, maintenant(), construites);
  const { titre, pluriel } = PIECES[o.piece];
  dire(`✔ ${titre} : ${refuses ? 'refusée' : 'acceptée'}${pluriel ? 's' : ''}${refuses ? `, ${refuses} à corriger` : ''}${defauts.length - refuses ? `, ${defauts.length - refuses} mineur(s) noté(s)` : ''}.`);
}

function excepter(o) {
  if (!o.raison) refuser('--raison est obligatoire');
  if (o.piece) {
    if (!Object.hasOwn(PIECES, o.piece)) refuser(`--piece attend ${Object.keys(PIECES).join(', ')}`);
    excepterPiece(RACINE, o.piece, o.raison, maintenant());
    return dire(`✔ exception de Fef notée pour : ${PIECES[o.piece].titre}. Elle ne vaut que pour cette pièce, telle qu'elle est maintenant.`);
  }
  const commit = git(RACINE, 'rev-parse', 'HEAD');
  const m = manquesRecette(RACINE, commit);
  if (!m.refus.length) refuser('rien à excepter : aucune preuve ne manque');
  modifierRecette(RACINE, (f) => {
    // Celles déjà accordées sur ce code restent.
    f.exceptions = [...(f.exceptions || []), { commit, cles: [...(m.exception?.cles || []), ...m.refus.map((r) => r.cle)], raison: o.raison, manques: texteManques({ ...m, questions: [] }), quand: maintenant() }];
  });
  dire(`✔ exception de Fef notée sur ${commit.slice(0, 7)} : ${o.raison}. Elle ne vaut que pour ce code et ce qui manquait.`);
}

/** Les cinq questions, ou la sévérité conseillée ; `--projet` : d'abord l'état des lieux d'un projet commencé. N'écrit rien. */
function conseil(o) {
  if (o.projet) {
    dire('État des lieux de la sécurité (rien n\'est écrit) :');
    etatDesLieux(RACINE, o.reponses && lireReponses(o.reponses)).forEach(dire);
  }
  if (!o.reponses) {
    dire('Cinq questions à poser à Fef, dans ses mots (« inconnu » s\'il ne sait pas) :');
    texteQuestions().forEach(dire);
    return dire('Ensuite : node outils/revue.mjs conseil --reponses "usage=…,internet=…,apports=…,garde=…,perte=…"');
  }
  texteConseil(lireReponses(o.reponses)).forEach(dire);
  dire('Pour l\'appliquer : node outils/revue.mjs securite --fichier .tmp/piloto/securite.json (accord de Fef).');
}

function securite(o) {
  const { apres, lignes } = lireDemande(RACINE, o.fichier);
  appliquerSecurite(RACINE, apres);
  dire(`✔ sécurité du projet : ${apres.severite}.`);
  lignes.forEach((l) => dire(`  ${l}`));
  dire('  Vaut pour les prochains tours de revue ; une revue ouverte se termine comme elle a commencé. Commite configuration/.');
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
  if (!o.ticket) for (const r of retardsPlan(RACINE)) dire(`⚠ À écrire avant tout lancement : ${r}`);
  if (!o.ticket) for (const r of contradictionsRun(RACINE)) dire(`⚠ ${r}`);
  const p = lireFiche(RACINE, 'perimetre');
  dire(p ? `Périmètre : ${p.tickets.length} tickets, dont ${p.ajouts.length} ajouté(s) depuis.` : 'Périmètre : pas encore fixé.');
  if (!o.ticket) lignesVersion(RACINE).forEach(dire);
  if (!o.ticket) lignesAutonomie(RACINE).forEach(dire);
  if (!o.ticket) lignesConception(RACINE).forEach(dire);
  if (!o.ticket) lignesSecurite(RACINE).forEach(dire);
  if (p && !o.ticket) lignesRecette(RACINE, 'HEAD').forEach(dire);
  for (const f of lireFiches(RACINE).filter((x) => !o.ticket || x.ticket === o.ticket)) {
    const alerte = f.integrite === 'sans-copie' ? ' (copie de contrôle absente)' : '';
    if (f.etat === 'revue') {
      const restent = f.relecteurs.filter((r) => !f.verdicts[r]);
      dire(`${f.ticket} · revue, tour ${f.tour}, ${f.commit.slice(0, 7)} · attend ${restent.join(', ')}${alerte}`);
      dire(`   → ${libres ? `lancer : ${restent.slice(0, libres).join(', ')}` : 'aucune place libre'}${restent.length > libres ? ` ; ensuite : ${restent.slice(libres).join(', ')}` : ''} (même commit figé, en parallèle ou l'un après l'autre)`);
      if (o.ticket) for (const l of lignesDocuments(f.documents)) dire(`   ${l}`);
    } else if (f.etat === 'corrections') dire(`${f.ticket} · corrections du tour ${f.tour} · ${testsManquants(f) ? 'Testo enregistre les tests demandés' : 'Codo corrige, puis redemande la revue'} (${DOSSIER_FICHES}/${f.ticket}-corrections-${f.tour}.md)${alerte}`);
    else if (f.etat === 'accepte') dire(`${f.ticket} · accepté sur ${f.commit.slice(0, 7)}${f.derogation ? ` par dérogation (${f.derogation.raison})` : ` en ${f.tour} tour(s)`}${alerte}`);
    else dire(`${f.ticket} · tests enregistrés${f.tests.raison ? ` sans rouge (${f.tests.raison})` : ', vus rouges'} · Codo code${alerte}`);
  }
}

/** Fourchette tirée des durées mesurées : quart et trois quarts des tickets déjà acceptés. */
function estimer() {
  // Versions closes comprises : l'équipe et le projet sont les mêmes.
  const durees = [...fichesCloses(RACINE), ...lireFiches(RACINE)].filter((f) => f.etat === 'accepte' && f.debut && f.accepte && !f.derogation).map((f) => ({ min: (Date.parse(f.accepte) - Date.parse(f.debut)) / 60000, tour: f.tour }));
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
  if (o && !ACTIONS[o.action].libre && o.action !== 'signaler') noterEvenement(RACINE, { type: 'outil', id, action: o.action, ok, ...(rouge ? { rouge } : {}), ms: Date.now() - debut, ...(etapes.length ? { etapes } : {}), agent: o.agent || null, ticket: o.ticket || null, ...(texte ? { texte: texte.replace(/\s+/g, ' ').slice(0, 160) } : {}) });
};
if (process.argv.length < 3 || /^(--?aide|aide|--help|-h)$/.test(process.argv[2])) {
  // L'usage est l'en-tête de ce fichier.
  const lignes = fs.readFileSync(fileURLToPath(import.meta.url), 'utf8').split(/\r?\n/);
  const debutUsage = lignes.findIndex((l) => /^\/\/\s+node outils\/revue\.mjs/.test(l));
  dire('Usage de outils/revue.mjs (seul sur la ligne ; `cd <projet> &&` devant et `| tail -N` derrière sont admis) :');
  for (const l of lignes.slice(debutUsage, lignes.findIndex((x, i) => i > debutUsage && !x.startsWith('//')))) dire(l.replace(/^\/\/ ?/, ''));
  process.exit(0);
}
try {
  o = options(process.argv.slice(2));
  const regle = ACTIONS[o.action];
  o.agent = roleDe(o.agent);
  if (!regle.libre) {
    if (!o.agent && regle.roles.length === 1) o.agent = regle.roles[0];
    if (!regle.roles.includes(o.agent)) refuser(`--agent attend : ${regle.roles.join(', ')}`);
    // Plan, réglages et fiches sont ceux de la branche de développement.
    if (o.action !== 'liberer' && !surDeveloppement(RACINE)) refuser(`la copie principale n'est pas sur ${brancheDeveloppement(RACINE)} : reviens-y d'abord (git switch ${brancheDeveloppement(RACINE)})`);
    const cible = cibleJeton(o.action, o.ticket);
    if (cible !== null) verifierNom(o.ticket);
    if (!consommerJeton(RACINE, o.action, cible, o.agent, process.argv.slice(2))) refuser('appel non reconnu par le garde-fou : lance l\'outil seul sur la ligne, écrit en clair, depuis la racine du projet, en ton propre nom. Si une autre commande est partie entre-temps, ou si la branche visée a bougé, relance l\'appel, seul');
  }
  // Branche partagée par plusieurs tickets : une seule fiche, à laquelle mène chacun d'eux.
  if (o.ticket) {
    const branche = (ticketsDuPlan(RACINE).find((x) => x.Id === o.ticket)?.Branche || '').trim();
    const porteur = branche && !/^[—–-]$/.test(branche) ? ticketDeBranche(RACINE, branche)?.Id : null;
    if (porteur && porteur !== o.ticket) {
      dire(`  ${o.ticket} partage ${branche} avec ${porteur}, qui porte la fiche de la branche : c'est elle qui sert.`);
      o.ticket = porteur;
    }
  }
  // Un lancement de tests peut être arrêté par le délai du shell : son début est noté.
  if (['tests', 'demander', 'suite'].includes(o.action)) noterEvenement(RACINE, { type: 'debut', id, action: o.action, agent: o.agent, ticket: o.ticket });
  ({ tests, demander, verdict, mineurs, perimetre, cloturer, deroger, rouvrir, regulariser, liberer, preparer, adopter, signaler, suite, captures, audit, guides, accepter, excepter, securite, conseil, bilan, etat, estimer })[o.action](o);
  const service = ACTIONS[o.action].libre ? null : mettreEnService(RACINE);
  if (service) dire(`✔ ${service}`);
  compter(true);
  if (o.action === 'suite') suivreSuite(null);
} catch (e) {
  if (o?.action === 'suite') suivreSuite(null);
  compter(false, e.message, e.rouge);
  process.stderr.write(`revue : ${e.message}\n`);
  process.exit(1);
}
