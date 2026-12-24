// Garde-fou des projets agentiques : outils communs (chemins, découpage des
// commandes shell, verdict). Utilisé par garde.mjs, garde-git.mjs et
// garde-suivi.mjs.

import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';

export const WINDOWS = process.platform === 'win32';
const SEVERITE = { aucune: 0, ask: 1, deny: 2 };

// ---------------------------------------------------------------------------
// Verdict
// ---------------------------------------------------------------------------

export class Verdict {
  constructor() {
    this.decision = 'aucune';
    this.raisons = [];
  }
  ajouter(decision, raison) {
    // Premier segment fautif (verdict d'un script : pour nommer sa ligne).
    if (decision !== 'aucune' && this.premierSegment === undefined) this.premierSegment = this.segment;
    if (SEVERITE[decision] > SEVERITE[this.decision]) this.decision = decision;
    if (decision !== 'aucune' && !this.raisons.includes(raison)) this.raisons.push(raison);
  }
}

// ---------------------------------------------------------------------------
// Chemins
// ---------------------------------------------------------------------------

/** Forme comparable d'un chemin absolu (casse ignorée sous Windows). */
export function cle(p) {
  const n = path.resolve(p);
  return WINDOWS ? n.toLowerCase() : n;
}

/**
 * Dossier d'état du garde-fou pour un projet (registre d'activité, copie du
 * journal) : hors du projet, dans le dossier temporaire du système.
 */
export function dossierEtat(racine) {
  const h = crypto.createHash('sha1').update(cle(racine)).digest('hex').slice(0, 12);
  return path.join(os.tmpdir(), 'garde-fou-agents', h);
}

/** Journal du garde-fou, relatif à la racine : le garde-fou seul y écrit (R-GARDE-17). */
export const JOURNAL_GARDE = 'journaux/garde-fou.md';

/** La copie principale est-elle ouverte sur la branche principale (livraison en cours) ? */
function surPrincipale(racine) {
  try {
    const tete = fs.readFileSync(path.join(racine, '.git', 'HEAD'), 'utf8').trim();
    let principale = 'main';
    try {
      principale = JSON.parse(fs.readFileSync(path.join(racine, '.claude', 'hooks', 'zones.json'), 'utf8')).branche_principale || principale;
    } catch {
      /* main par défaut */
    }
    return tete === `ref: refs/heads/${principale}`;
  } catch {
    return false;
  }
}
/** Suite longue mais lisible (nom de fichier, de branche, de composant) : des mots, pas des caractères tirés au hasard. */
const enMots = (x) => {
  const morceaux = x.match(/[A-Z]?[a-z]+|[A-Z]+|\d+/g) || [];
  return morceaux.join('').length / morceaux.length >= 2.9 && morceaux.some((m) => /[a-z]{4,}$/.test(m));
};
const MOTS_SECRETS = new Set(['password', 'passwd', 'passphrase', 'pass', 'pwd', 'mdp', 'motdepasse', 'passwords', 'secret', 'secrets', 'token']);
/** Ce nom de variable, d'option ou de champ désigne-t-il un secret ? (DB_PASS, secretKey, X-Api-Key, TOKEN_GITHUB) */
function nomSecret(nom, valeur = '') {
  if (/^PWD$/.test(nom)) return false; // dossier courant du shell
  const mots = nom.replace(/([a-z\d])([A-Z])/g, '$1 $2').toLowerCase().split(/[\s_-]+/).filter(Boolean);
  const dernier = mots.at(-1) || '';
  // Durée de vie, longueur, nombre… d'un secret : pas le secret.
  if (/^(ttl|limit|min|max|length|len|size|count|expiry|expires|duration|name|type)$/.test(dernier)) return false;
  // Une adresse ou un chemin, s'il en a la forme (revue E, m5).
  if (/^(url|path)$/.test(dernier) && /^\\?["']?([a-z][a-z\d+.-]*:\/\/|[./~]|[A-Za-z]:[\\/]|\$)/i.test(valeur)) return false;
  if (/\bmots? de passe( |$)/.test(mots.join(' '))) return true;
  if (MOTS_SECRETS.has(dernier) || /(password|passwd|passphrase|apikey|motdepasse)$/.test(dernier)) return true;
  if (/secret_?key/i.test(nom)) return true;
  if (dernier === 'key' && ['api', 'access', 'secret', 'private', 'auth', 'encryption', 'signing'].includes(mots.at(-2))) return true;
  return /^[A-Z][A-Z\d_]+$/.test(nom) && mots.some((m) => MOTS_SECRETS.has(m));
}
// Valeur entre guillemets (échappés ou non : lignes JSON), sinon jusqu'au prochain séparateur.
const VALEUR = String.raw`\\"[^"\n\\]{3,}\\"|"[^"\n\\]{3,}"|'[^'"\n\\]{3,}'|(?:\\?["'])?[^\s"'\\\`,;&|(){}]{4,}`;
const NOMME = new RegExp(String.raw`(?<![\w-])([\w-]{2,})((?:\\?["'])?\s{0,3}(?:=>|:=|=|:)\s{0,3})(${VALEUR})`, 'g');
const OPTION = new RegExp(String.raw`(?<![\w-])(--?[A-Za-z][\w-]*)(\s+)(?!-)(${VALEUR})`, 'g');
const cacher = (valeur) => valeur.replace(/^(\\?["'])?[\s\S]*?(\\?["'])?$/, (_, a = '', b = '') => `${a}[masqué]${b}`);
/**
 * Valeur sans guillemets qui est du code ou un mot, pas un secret (`token = crypto.randomUUID()`,
 * `password: null`, `secret: process.env.X`). Pourquoi (revue C) : ces textes sont ceux des corrections
 * demandées à Codo, masqués ils ne voulaient plus rien dire.
 */
function codeOuMot(valeur, lien, suite, option, nom) {
  if (/^\\?["']/.test(valeur)) return false;
  if (/^<[^\d>]*>?$/.test(valeur) || /^\d+(ms|s|min|mn|h|j|d)$/i.test(valeur)) return true;
  if (!option && /\s/.test(lien) && /^\d{1,6}$/.test(valeur) && !/(password|passwd|passphrase|pwd|mdp|mot_?de_?passe)$/i.test(nom)) return true;
  if (/^(null|undefined|true|false|none|nil|string|number|boolean)$/i.test(valeur) || /^\$\w+(:\w+)?$/.test(valeur)) return true;
  if (suite === '(' && /^[A-Za-z_$][\w$]*(\.[A-Za-z_$][\w$]*)*$/.test(valeur)) return true;
  if (/^[A-Za-z_$]+(\.[A-Za-z_$]+)+\[?$/.test(valeur)) return true;
  return !option && /\s|=>/.test(lien) && /^[A-Za-zÀ-ÿ_]+[.!?]?$/.test(valeur);
}
/** Cache la valeur des noms qui désignent un secret. Après un autre nom, la lecture reprend juste derrière lui (`$env:TOKEN=…`). */
function cacherNommes(texte, motif, option = false) {
  let sortie = '';
  let pos = 0;
  motif.lastIndex = 0;
  for (let m = motif.exec(texte); m; m = motif.exec(texte)) {
    if (!nomSecret(m[1], m[3]) || codeOuMot(m[3], m[2], texte[motif.lastIndex], option, m[1])) {
      motif.lastIndex = m.index + m[1].length;
      continue;
    }
    sortie += texte.slice(pos, m.index) + m[1] + m[2] + cacher(m[3]);
    pos = motif.lastIndex;
  }
  return sortie + texte.slice(pos);
}
const masquerUneFois = (texte) =>
  cacherNommes(cacherNommes(masquerFormes(texte), NOMME), OPTION, true)
    // Pas la lettre d'un échappement : `\nabc…` dans une ligne JSON doit rester lisible.
    .replace(/(?<!\\)[A-Za-z0-9_-]{24,}/g, (x) => (/[a-z]/.test(x) && /[A-Z]/.test(x) && /\d/.test(x) && !enMots(x) ? '[masqué]' : x));
const masquerFormes = (texte) =>
  texte
    .replace(/\b(sk-|[srp]k_(?:live|test)_|ghp_|gho_|ghs_|github_pat_|glpat-|xox[a-z]-|npm_|pypi-|hf_|AKIA|AIza|eyJ)[\w.-]{8,}/g, '[masqué]')
    .replace(/(-----BEGIN [A-Z ]*PRIVATE KEY-----)(?:\\n|\s)*[\w+/=]{8,}/g, '$1[masqué]')
    .replace(/(:\/\/[^\s/:@"'\\]*:)[^\s/@"'\\]+@/g, '$1[masqué]@')
    .replace(/(\b(?:Bearer|Basic)\s+)(?!(?:authenticat(?:ion|ed)|authentification|authori[sz](?:ation|ed))(?![\w.~+/=-]))[\w.~+/=-]{8,}/gi, '$1[masqué]')
    .replace(/(\bmot de passe\b[^:=\n"'\\]{0,20}?(?:[=:]|\best\b)\s*)(?=[^\s"'\\`,;&|)]*\d)[^\s"'\\`,;&|)]{4,}/gi, '$1[masqué]')
    .replace(/(<(password|passwd|secret|token|apikey)>)[^<\n\\]{3,}(?=<\/\2>)/gi, '$1[masqué]')
    .replace(/(\b(?:set|with)(?:Password|Secret|Token|ApiKey)\(\s*(?:\\?["']))[^"'\n\\]{3,}/gi, '$1[masqué]')
    .replace(/(\bredis-cli\b[^\n|;&]{0,300}?\s-a\s+["']?)[^\s"'\\]{4,}/g, '$1[masqué]')
    .replace(/(\b(?:curl|wget)\b[^\n|;&]{0,300}?\s(?:-u|--user)[ =]?["']?[^\s:"'\\]+:)[^\s"'\\]+/g, '$1[masqué]')
    .replace(/(\b(?:mysql|mysqldump|mariadb)\b[^\n|;&]{0,300}?\s-p)[^\s"'\\]{4,}/g, '$1[masqué]')
    .replace(/(\bsshpass\s+-p\s*["']?)[^\s"'\\]{4,}/g, '$1[masqué]');

/**
 * Secrets d'une commande citée dans un fichier versionné : jetons connus, mot de passe nommé, longue suite
 * mêlée. Repris jusqu'à ce que rien ne change : le journal et sa copie, masqués un nombre différent de
 * fois, doivent rester identiques (sinon, fausse alerte « journal altéré »).
 */
export function masquer(texte) {
  let avant = texte;
  for (let i = 0; i < 10; i++) {
    const apres = masquerUneFois(avant);
    if (apres === avant) break;
    avant = apres;
  }
  return avant;
}
const fichierAttente = (racine) => path.join(dossierEtat(racine), 'garde-fou.attente');

/**
 * Ajoute `texte` à un fichier suivi du projet (journal du garde-fou, boîte de Piloto). Sur la branche
 * principale, le texte attend dans le dossier d'état : écrit juste avant le merge que Fef vient
 * d'accepter, il le faisait échouer (« local changes would be overwritten »), à chaque essai.
 */
export function ajouterAuProjet(racine, rel, brut) {
  const texte = masquer(brut);
  if (surPrincipale(racine)) {
    fs.mkdirSync(dossierEtat(racine), { recursive: true });
    fs.appendFileSync(fichierAttente(racine), `${JSON.stringify({ rel, texte })}\n`);
    return;
  }
  const f = path.join(racine, rel);
  fs.mkdirSync(path.dirname(f), { recursive: true });
  fs.appendFileSync(f, texte);
}

/** Fichiers d'attente : le courant, et ceux qu'un appel arrêté au milieu a laissés. */
function fichiersAttente(racine) {
  const d = dossierEtat(racine);
  return fs.existsSync(d) ? fs.readdirSync(d).filter((x) => /^garde-fou\.attente(\.\d+)?$/.test(x)).map((x) => path.join(d, x)) : [];
}
const lignesAttente = (f) => {
  let texte = '';
  try {
    texte = fs.readFileSync(f, 'utf8');
  } catch {
    /* repris entre-temps par un autre appel */
  }
  return texte.split('\n').flatMap((l) => {
    try {
      return l ? [JSON.parse(l)] : [];
    } catch {
      return []; // ligne coupée : les suivantes comptent
    }
  });
};
const lireAttente = (racine) => fichiersAttente(racine).flatMap(lignesAttente);

/** De retour sur une autre branche : ce qui attendait est écrit, dans l'ordre. Un seul appel le fait (renommage). */
export function reporterAttente(racine) {
  const liste = fichiersAttente(racine);
  if (!liste.length || surPrincipale(racine)) return;
  for (const f of liste) {
    const reste = f !== fichierAttente(racine);
    // Laissé par un appel arrêté au milieu : repris après une minute, sans réécrire ce qui l'était déjà.
    if (reste && Date.now() - fs.statSync(f).mtimeMs < 60000) continue;
    const pris = path.join(dossierEtat(racine), `garde-fou.attente.${process.pid}`);
    try {
      if (f !== pris) fs.renameSync(f, pris);
      fs.utimesSync(pris, new Date(), new Date());
    } catch {
      continue; // pris par un autre appel
    }
    for (const { rel, texte } of lignesAttente(pris)) {
      const cible = path.join(racine, rel);
      if (reste && fs.existsSync(cible) && fs.readFileSync(cible, 'utf8').replace(/\r\n/g, '\n').includes(texte)) continue;
      ajouterAuProjet(racine, rel, texte);
    }
    fs.rmSync(pris, { force: true });
  }
}

/**
 * Ajoute des lignes au journal du garde-fou et à sa copie (dossier d'état) :
 * un programme qui viderait le journal pour cacher un refus ou une alerte
 * serait vu à la comparaison (journalAltere).
 */
export function noterJournalGarde(racine, brut) {
  const texte = masquer(brut);
  ajouterAuProjet(racine, JOURNAL_GARDE, texte);
  try {
    fs.mkdirSync(dossierEtat(racine), { recursive: true });
    fs.appendFileSync(path.join(dossierEtat(racine), 'garde-fou.log'), texte);
  } catch {
    /* copie seulement */
  }
}

const BOITE_PILOTO = 'coordination/piloto.md';
const ALERTE_COPIE = /^- (\d{4}-\d{2}-\d{2} \d{2}:\d{2}(?::\d{2})?) · ⚠ /;
const MESSAGE_GARDE = /^### \d{4}-\d{2}-\d{2} \d{2}:\d{2}(?::\d{2})? · Garde-fou → Piloto/gm;
const lignesDe = (texte) => texte.split(/\r?\n/);

/**
 * Lignes de la copie qui manquent au journal, et alertes (⚠) dont le message
 * à Piloto manque à coordination/piloto.md : signes d'un journal altéré.
 * `ignorer` : lignes déjà signalées, écartées avant toute lecture git.
 *
 * Journal et boîte sont suivis par git : un `git stash` ou un changement de
 * branche de Piloto les remet à une version commitée sans les dernières lignes
 * (T17). Une ligne absente n'est alors pas une altération si elle est gardée
 * par git (versionGardee) : sur la branche de développement, ou dans une entrée
 * du stash, mais le stash n'excuse que les lignes mises de côté par une
 * commande `git stash` de Piloto (`stashDePiloto`, retenues dans
 * <dossier d'état>/garde-fou.stash) : journaux/ et coordination/ sont des zones
 * communes, rien d'autre ne verrait le programme d'un sous-agent cacher le
 * journal dans le stash. Les lignes excusées ne sont pas marquées signalées :
 * si elles quittent aussi git, l'alerte part à ce moment.
 */
export function journalAltere(racine, { ignorer = new Set(), stashDePiloto = false } = {}) {
  let copie;
  try {
    copie = fs.readFileSync(path.join(dossierEtat(racine), 'garde-fou.log'), 'utf8').split(/\r?\n/).filter(Boolean);
  } catch {
    return [];
  }
  const lire = (rel) => {
    try {
      return fs.readFileSync(path.join(racine, rel), 'utf8');
    } catch {
      return '';
    }
  };
  const journal = lire(JOURNAL_GARDE);
  // Lignes en attente du retour sur la branche de développement (ajouterAuProjet) : gardées, pas perdues.
  const attente = lireAttente(racine);
  const enAttente = (rel) => attente.filter((x) => x.rel === rel).map((x) => x.texte).join('');
  const boite = `${lire(BOITE_PILOTO)}\n${enAttente(BOITE_PILOTO)}`;
  // n-15 (T23, revue de Securo du lot B) : comparaison en multiensemble. Deux refus identiques de la
  // même minute donnent deux lignes identiques ; le retrait de l'une se voit au compte des occurrences.
  // `rang` : numéro de l'occurrence dans la copie (1 pour la première) ; `comptes` : occurrences d'une
  // ligne dans les textes donnés (le plus grand compte d'un texte, pour plusieurs versions gardées).
  const compter = (...textes) => {
    const res = new Map();
    for (const t of textes) {
      const n = new Map();
      for (const l of lignesDe(t)) n.set(l, (n.get(l) || 0) + 1);
      for (const [l, k] of n) if (k > (res.get(l) || 0)) res.set(l, k);
    }
    return res;
  };
  // Ligne absente des textes donnés (moins d'occurrences que son rang), ou alerte (⚠) dont le message manque.
  const absente = ({ l, rang }, comptes, messages) => {
    if ((comptes.get(l) || 0) < rang) return true;
    const alerte = ALERTE_COPIE.exec(l);
    return !!alerte && !messages.includes(`### ${alerte[1]} · Garde-fou → Piloto`);
  };
  const rangs = new Map();
  const occurrences = copie.map((l) => {
    rangs.set(l, (rangs.get(l) || 0) + 1);
    return { l, rang: rangs.get(l) };
  });
  const complet = `${journal}${journal && !journal.endsWith('\n') ? '\n' : ''}${enAttente(JOURNAL_GARDE)}`;
  const ici = compter(complet);
  const manquantes = occurrences.filter((o) => !ignorer.has(o.l) && absente(o, ici, boite));
  if (!manquantes.length) return [];
  // Lecture git seulement quand il manque quelque chose : coût nul d'ordinaire.
  const copieSet = new Set(copie);
  const j = versionGardee(racine, JOURNAL_GARDE, (tete) => prefixeEtAjouts(tete, journal, copieSet));
  const b = versionGardee(racine, BOITE_PILOTO, (tete) => (tete.match(MESSAGE_GARDE) || []).every((m) => boite.includes(m)));
  // Une ligne est gardée si l'un des textes (travail, dev, une entrée du stash) en porte assez d'occurrences.
  // Les lignes en attente s'ajoutent à la version de dev : elles y seront écrites au retour.
  const dev = `${j.dev}\n${j.dev ? enAttente(JOURNAL_GARDE) : ''}`;
  const surDev = compter(complet, dev);
  const messagesDev = `${boite}\n${b.dev}`;
  const avecStash = compter(complet, dev, ...j.stashs);
  const messagesStash = `${messagesDev}\n${b.stash}`;
  const fichierStash = path.join(dossierEtat(racine), 'garde-fou.stash');
  let parPiloto = new Set();
  try {
    parPiloto = new Set(lignesDe(fs.readFileSync(fichierStash, 'utf8')));
  } catch {
    /* aucun stash de Piloto retenu */
  }
  const misesDeCote = [];
  const res = manquantes
    .filter((o) => {
      if (!absente(o, surDev, messagesDev)) return false;
      if (absente(o, avecStash, messagesStash)) return true;
      if (parPiloto.has(o.l)) return false;
      if (stashDePiloto) misesDeCote.push(o.l);
      return !stashDePiloto;
    })
    .map((o) => o.l);
  if (misesDeCote.length) {
    try {
      fs.appendFileSync(fichierStash, misesDeCote.map((l) => `${l}\n`).join(''));
    } catch {
      /* excusées pour cette commande seulement */
    }
  }
  return res;
}

/**
 * Le journal de travail est la version de HEAD suivie seulement de lignes du
 * garde-fou (il n'écrit qu'en ajout) : rien de ce que git a remis n'a été retiré.
 */
function prefixeEtAjouts(tete, travail, copie) {
  const t = lignesDe(tete);
  if (t.at(-1) === '') t.pop();
  const w = lignesDe(travail);
  return t.every((l, i) => w[i] === l) && w.slice(t.length).every((l) => l === '' || copie.has(l));
}

/**
 * Textes de `rel` gardés par git, si le fichier de travail est la version de
 * HEAD intacte (`intacte(texteDeHead)`) : `dev`, version de la branche de
 * développement ; `stash`, versions des entrées du stash (git stash drop|clear
 * refusés par garde-git). Textes vides sinon : un programme qui tronque le
 * fichier, ou commite sur dev une version tronquée, reste signalé.
 */
function versionGardee(racine, rel, intacte) {
  const tete = gitLireBrut(racine, 'show', `HEAD:${rel}`);
  // Fichier inconnu de la branche ouverte (main avant la première livraison) : intact s'il n'y est pas non plus.
  if (tete === null ? fs.existsSync(path.join(racine, rel)) : !intacte(tete)) return { dev: '', stash: '', stashs: [] };
  let dev = 'dev';
  try {
    const z = JSON.parse(fs.readFileSync(path.join(racine, '.claude', 'hooks', 'zones.json'), 'utf8'));
    if (typeof z.branche_developpement === 'string' && z.branche_developpement) dev = z.branche_developpement;
  } catch {
    /* dev par défaut */
  }
  const stash = (gitLireBrut(racine, 'log', '-g', '--format=%H', 'refs/stash') || '').split(/\r?\n/).filter(Boolean).slice(0, 50);
  const version = (r) => gitLireBrut(racine, 'show', `${r}:${rel}`) || '';
  // stashs : une version par entrée (n-15 : les occurrences se comptent entrée par entrée).
  const stashs = stash.map(version);
  return { dev: version(`refs/heads/${dev}`), stash: stashs.join('\n'), stashs };
}

/** Vrai si `p` est `dossier` lui-même ou se trouve dedans. */
export function dedans(p, dossier) {
  const rel = path.relative(cle(dossier), cle(p));
  return rel === '' || (!rel.startsWith('..') && !path.isAbsolute(rel));
}

/** Chemin relatif à la racine, en barres obliques, pour comparer aux zones. */
export function relatif(p, racine) {
  return path.relative(cle(racine), cle(p)).split(path.sep).join('/');
}

export const MAISON = os.homedir();
export const PREFIXE_MAISON = /^(~|\$HOME|\$\{HOME\}|\$env:USERPROFILE|\$env:HOME|%USERPROFILE%|%HOMEPATH%)(?=[\\/]|$)/i;

// ---------------------------------------------------------------------------
// Situer un chemin (R-GARDE-26)
// ---------------------------------------------------------------------------

/** Chemin de périphérique ou chemin étendu : `\\?\…`, `\\.\…` (et `//?/`, `//./`). */
const PERIPHERIQUE = /^(?:\\\\[?.]\\|\/\/[?.]\/)/;
/**
 * Chemin réseau (UNC) : `\\serveur\partage`, `//serveur/partage` (Git Bash le
 * lit aussi ainsi), `\\wsl$\…`. Deux barres de même sens, un nom d'hôte, puis
 * un nom de partage : un motif `\\(node_modules|bin)\\`, une chaîne `\\r\\n`
 * ou un script awk `/\x27…/` n'en sont pas (rejeux d'Eclosion et de vigie2).
 */
const UNC = /^(?:\\\\[A-Za-z0-9_-][A-Za-z0-9_.$-]*\\|\/\/[A-Za-z0-9_-][A-Za-z0-9_.$-]*\/)[^\\/\s]/;
/** Dossier d'un utilisateur nommé : `~nom/…` (bash le développe d'après la base des comptes). */
const MAISON_NOMMEE = /^~([A-Za-z_][\w.-]*)(?=[\\/]|$)/;
/**
 * Option Windows (`/PID`, `/NP`, `/y`, `/?`, `/-Y`, `/D:01-01-2020`) : en
 * PowerShell et en cmd, un mot en « / » de cette forme est une option, pas la
 * racine du lecteur (E-12). La valeur collée (`/LOG:x`) est lue à part (candidats).
 */
export const OPTION_WINDOWS = /^\/[-+]?[A-Za-z?][A-Za-z0-9]*(?::[^\\/]*)?$/;
/** Suite de séquences d'échappement (`\n`, `\x00`, `\0`, `\u00e9`, `\302\240`) : texte, pas la racine du lecteur. */
const ECHAPPEMENT = /^(?:\\(?:[abefnrtv0\\'"?]|x[0-9A-Fa-f]{1,2}|u[0-9A-Fa-f]{4}|U[0-9A-Fa-f]{8}|[0-7]{1,3}|c.))+$/;

/** `/proc/self/root/…`, `/proc/<n>/cwd/…` : la machine entière, ou le dossier d'un autre programme, par un autre nom. */
const PROC = /^\/proc\/[^/]+\/(?:task\/[^/]+\/)?(?:root|cwd)(?:\/|$)|^\/proc\/.*[*?[]/;
/** Chemin absolu de Git Bash, sans « . » ni barres doublées ; « .. » aussi, sauf derrière un lecteur (/c/lien/.. suit le lien). */
const absoluBash = (t) => (!/^\/(?!\/)/.test(t) ? t : /^\/(?:\.?\/)*[A-Za-z]\//.test(t) || !/(^|\/)\.\.(\/|$)/.test(t) ? t.replace(/\/(?:\.?\/)+/g, '/') : path.posix.normalize(t));
const RACINE_PROC = { test: (t) => PROC.test(t.replace(/\/(?:\.?\/)+/g, '/')) || PROC.test(absoluBash(t)) };

let racineGitMemo;
/**
 * Dossier d'installation de Git pour Windows, racine des montages de Git Bash
 * (`/usr`, `/etc`, `/bin`… y sont rangés), ou null. Cherché sans lancer de
 * programme : EXEPATH (posé par Git Bash), puis les dossiers du PATH, puis
 * Program Files\Git ; retenu s'il contient usr\bin\bash.exe et git.exe.
 */
export function racineGit() {
  if (racineGitMemo !== undefined) return racineGitMemo;
  racineGitMemo = null;
  if (!WINDOWS) return racineGitMemo;
  const env = process.env;
  const cleChemin = Object.keys(env).find((k) => k.toLowerCase() === 'path');
  const essais = env.EXEPATH ? [path.resolve(env.EXEPATH, '..')] : [];
  for (const d of (cleChemin ? env[cleChemin] : '').split(path.delimiter)) {
    const m = /^(.+?)[\\/](?:cmd|bin|usr[\\/]bin|usr[\\/]local[\\/]bin|mingw64[\\/]bin)[\\/]?$/i.exec(d);
    if (m) essais.push(m[1]);
  }
  if (env.ProgramFiles) essais.push(path.join(env.ProgramFiles, 'Git'));
  const estGit = (d) => fs.existsSync(path.join(d, 'usr', 'bin', 'bash.exe')) && (fs.existsSync(path.join(d, 'cmd', 'git.exe')) || fs.existsSync(path.join(d, 'bin', 'git.exe')));
  racineGitMemo = essais.find(estGit) || null;
  return racineGitMemo;
}

/**
 * Mot en « \ » qui désigne la racine du lecteur (`\Users\fef`, `\Windows`) :
 * des noms séparés par « \ » ou « / », dont le premier commence par une lettre,
 * un chiffre, `_` ou `$` et a deux caractères au moins. Une séquence
 * d'échappement (`\n`, `\x00`) ou un motif (`\d+`, `\r?\n`, `\.cells\b`) n'en
 * est pas un : ce sont des textes courants dans les commandes.
 *
 * `mode` (G-08 h de la revue du lot A) : 'strict' pour l'argument d'un verbe de
 * lecture (`cat '\b'` lit C:\b : ni séquence d'échappement ni motif n'y ont de
 * sens, un nom d'une lettre suffit) ; 'motifs' quand la commande fait une
 * recherche (grep, sed, -match…) : un nom d'une lettre de classe de motif
 * (`\b`, `\d`, `\w`, `\s`) y est un motif (boucle `for p in '\.cells\b'` de
 * grep, rejeu d'Eclosion) ; 'normal' sinon (`cp '\Users\fef\.ssh\b' x` est un chemin).
 */
function racineParBarreInverse(t, mode = 'motifs') {
  if (!/^\\[A-Za-z0-9_$]/.test(t) || (mode !== 'strict' && ECHAPPEMENT.test(t.trim()))) return false;
  // Un blanc seulement dans un chemin à plusieurs noms (`\Program Files\x`) : `tr -d '\n '` est un texte (rejeu de GiN-zero-fix).
  if (/\s/.test(t) && !/^\\[^\\/]+[\\/]/.test(t)) return false;
  // Un nom d'une lettre de classe de motif (`\b`, `\d`, `\w`, `\s`) : un motif, pas un dossier (rejeu d'Eclosion).
  if (mode === 'motifs' && /\\[bBdDwWsS](?=$|[\\/])/.test(t)) return false;
  return (mode === 'strict' ? /^\\[\w.$~ -]+(?:[\\/][\w.$~ *-]*)*$/ : /^\\[\w.$~ -]{2,}(?:[\\/][\w.$~ *-]*)*$/).test(t);
}

/**
 * La commande fait-elle une recherche dont un motif peut porter `\b`, `\d`… ?
 * (verbe de recherche, ou opérateur de motif de PowerShell). Voir racineParBarreInverse.
 */
export const RECHERCHE_DANS = /\b(?:grep|egrep|fgrep|rg|sed|awk|gawk|perl|findstr|select-string|sls)\b|-[ci]?(?:not)?match\b|-[ci]?replace\b|-[ci]?split\b|\[regex\]/i;

/**
 * Premier nom d'un chemin absolu de Git Bash (`/?/`, `/[c]/`, `/*`, `/cygdrive/?/`)
 * qui est un joker capable de désigner un lecteur (une lettre) : Git Bash le
 * développe en `/c/` (G-08 b de la revue du lot A). Rend ce nom, ou null.
 */
function lecteurParJoker(t) {
  const m = /^\/(?:(?:proc\/)?cygdrive\/|mnt\/)?([^\\/\s]*[*?[][^\\/\s]*)(?=\/|$)/.exec(t);
  if (!m) return null;
  // Classes POSIX (`[[:alpha:]]`) : lues comme des lettres.
  const re = globVersRegex(m[1].replace(/\[:(?:alpha|alnum|lower|upper|graph|print|word):\]/g, 'a-zA-Z'), false);
  return [...'abcdefghijklmnopqrstuvwxyz'].some((l) => re.test(l)) ? m[1] : null;
}

/**
 * Point et espace en fin de nom (G-11 de la revue du lot A) : Windows les retire
 * (PowerShell et cmd, exécuté le 2026-12-21 : `Add-Content .claude.\settings.json`
 * écrit .claude\settings.json, `journaux\garde-fou.md.` le journal) ; Node et Git
 * Bash les gardent (autre fichier). Le nom est jugé sans eux, pour tous les outils.
 * `.` et `..` restent ; un nom fait seulement de points et d'espaces (`.. `,
 * `....`) aussi : aucun outil ne l'ouvre (exécuté). Un nom à variable n'est pas touché.
 */
function sansPointFinal(t) {
  return t.replace(/[^\\/]+/g, (nom) => {
    const r = nom.replace(/[. ]+$/, '');
    return r === '' || /[$%`]/.test(nom) ? nom : r;
  });
}

/**
 * `..` résolu comme Git Bash (G-12 de la revue du lot A, exécuté le 2026-12-21) :
 * sur le chemin réel de ce qui le précède. `touch .tmp/j/../t`, où j est une
 * jonction, écrit à côté de la cible de j, pas dans .tmp/. Seuls les noms écrits
 * dans le mot sont suivis (pas le dossier courant). Node et PowerShell, eux,
 * réduisent `..` avant : leur chemin lexical suffit.
 */
function reductionPhysique(cwd, t) {
  const racine = path.parse(t).root;
  let courant = racine ? path.resolve(cwd, racine) : path.resolve(cwd);
  const noms = t.slice(racine.length).split(/[\\/]+/);
  const dernier = noms.lastIndexOf('..');
  noms.forEach((nom, k) => {
    if (!nom || nom === '.') return;
    if (nom === '..') {
      courant = path.dirname(courant);
      return;
    }
    courant = path.join(courant, nom);
    if (k > dernier) return;
    try {
      if (fs.lstatSync(courant).isSymbolicLink()) courant = cheminReel(courant);
    } catch {
      /* absent : nom ordinaire */
    }
  });
  return courant;
}

/**
 * Chemin réel de `p` (R-GARDE-26) : `fs.realpathSync.native` appliqué au plus
 * proche parent existant, puis le reste ajouté tel quel. Suit les jonctions,
 * les liens symboliques et les noms courts 8.3 (`CLAUDE~1` = `.claude`). Un
 * lien cassé est suivi d'un niveau (sa cible lue par readlink). Un texte qui
 * ne peut pas être un chemin (retour à la ligne, très long) est rendu tel quel.
 */
export function cheminReel(p) {
  if (/[\n\r\0]/.test(p) || p.length > 4096) return p;
  const reste = [];
  let courant = p;
  for (;;) {
    try {
      return path.join(fs.realpathSync.native(courant), ...reste);
    } catch {
      try {
        if (fs.lstatSync(courant).isSymbolicLink()) {
          const cible = fs.readlinkSync(courant).replace(/^\\\\\?\\/, '');
          return path.join(path.resolve(path.dirname(courant), cible), ...reste);
        }
      } catch {
        /* absent : on remonte d'un niveau */
      }
    }
    const parent = path.dirname(courant);
    if (parent === courant) return p;
    reste.unshift(path.basename(courant));
    courant = parent;
  }
}

/**
 * Situe un chemin tel qu'écrit par un agent (R-GARDE-26), la seule fonction
 * qui le fasse, pour les outils de fichiers comme pour le shell. `outil` :
 * 'Bash', 'PowerShell', 'Cmd' ou 'Fichier' (Read, Write, Edit, Glob, Grep).
 * Rend { brut, lexical, reel, hors, flux } :
 *   - lexical : chemin absolu, sans suivre les liens. `\x` désigne la racine du
 *     lecteur ; en Bash, `/c/…` (ou `/cygdrive/c/…`, `/proc/cygdrive/c/…`) le lecteur C:,
 *     `~+` le dossier courant (`~-`, le dossier précédent, n'est pas suivi : hors), `/tmp` le
 *     dossier temporaire et tout autre `/x` le dossier de Git (montages de Git
 *     Bash) ; pour les outils de fichiers, `/c/…` et `/tmp` comme en Bash, les
 *     autres `/x` la racine du lecteur ; en PowerShell et en cmd, `/x` la
 *     racine du lecteur (le mot n'est pas une option : voir OPTION_WINDOWS) ;
 *   - reel : chemin réel (cheminReel), calculé à la première lecture ;
 *   - hors : raison pour laquelle le chemin est hors du projet par nature
 *     (UNC, `\\?\`, `\\.\`, `~nom/`), ou null ;
 *   - flux : un « : » suit le lecteur (`a.txt::$DATA`, flux de données NTFS),
 *     sauf un lecteur PowerShell nommé (`Env:`, `HKCU:`).
 * Les variables (`$HOME`, `${X:-…}`) sont développées avant, par developper.
 */
export function situer(mot, outil = 'Bash', cwd = process.cwd()) {
  const brut = String(mot).trim();
  let t = brut.replace(PREFIXE_MAISON, MAISON);
  let hors = null;
  // ~+ et ~- de bash (G-08 de la revue du lot A) : `~+/../x` était résolu comme un nom « ~+ » du projet.
  if (outil === 'Bash' && /^~\+(?=[\\/]|$)/.test(t)) t = path.resolve(cwd) + t.slice(2);
  const nommee = MAISON_NOMMEE.exec(t);
  if (outil === 'Bash' && /^~-(?=[\\/]|$)/.test(t)) hors = 'dossier précédent (~-), que le garde-fou ne suit pas';
  else if (PERIPHERIQUE.test(t)) hors = 'chemin de périphérique ou chemin étendu';
  else if (UNC.test(t)) hors = 'chemin réseau';
  else if (nommee) {
    hors = "dossier d'un utilisateur";
    t = path.join(path.dirname(MAISON), nommee[1]) + t.slice(nommee[0].length);
  } else if (WINDOWS && (outil === 'Bash' || outil === 'Fichier')) {
    // Git Bash réduit `/usr/..` à sa racine, où `/c/` est le lecteur C: : « .. » lu avant de chercher le lecteur (Securo, 2026-12-23).
    const parProc = outil === 'Bash' && /^\/(?!\/)/.test(t) && RACINE_PROC.test(t);
    if (outil === 'Bash') t = absoluBash(t);
    // /proc/cygdrive/c/ : autre montage des lecteurs dans Git Bash (G-08 de la revue du lot A).
    // /mnt/c/ : les lecteurs vus de WSL (`wsl touch /mnt/c/…`, N-15) ; absent de Git Bash.
    const lecteur = /^\/(?:(?:proc\/)?cygdrive\/|mnt\/)?([A-Za-z])(\/.*)?$/.exec(t);
    const joker = outil === 'Bash' ? lecteurParJoker(t) : null;
    // /proc/self/root/c/… : la machine entière, par un autre nom.
    if (parProc) hors = 'dossier /proc, qui mène à toute la machine';
    else if (joker) hors = `lecteur désigné par un joker (/${joker}/)`;
    else if (lecteur) t = `${lecteur[1].toUpperCase()}:${lecteur[2] || '/'}`;
    else if (/^\/tmp([\\/]|$)/.test(t)) t = os.tmpdir() + t.slice(4);
    else if (outil === 'Bash' && /^\/(?!\/)/.test(t)) t = path.join(racineGit() || path.parse(path.resolve(cwd)).root, t);
  }
  const fournisseur = outil === 'PowerShell' && /^[A-Za-z][A-Za-z0-9_]+:/.test(t);
  // Un mot avec un blanc n'est lu comme un flux que si son dernier nom porte le « : »
  // (`C:\Program Files\a.txt:x`) : le code d'un `node -e` qui cite `../x` n'en est pas un (rejeu de GiN-zero-fix).
  // Les « : » d'une variable restée telle quelle (`${X:-a}`, `$env:X`, `%X:~0,2%`) ne comptent pas : c'est R-23 qui juge.
  const sansVariables = t.replace(/\$\{[^}]*\}|\$env:[A-Za-z_][A-Za-z0-9_]*|%[^%\s]*%/gi, '');
  const dernier = sansVariables.slice(Math.max(sansVariables.lastIndexOf('\\'), sansVariables.lastIndexOf('/')) + 1);
  const flux = !hors && !fournisseur && sansVariables.replace(/^[A-Za-z]:/, '').includes(':') && (!/\s/.test(sansVariables) || (dernier.includes(':') && !/\s/.test(dernier)));
  if (WINDOWS && !hors) t = sansPointFinal(t);
  const lexical = outil === 'Bash' && !hors && /(^|[\\/])\.\.([\\/]|$)/.test(t) ? reductionPhysique(cwd, t) : path.resolve(cwd, t);
  let reel;
  return {
    brut,
    lexical,
    hors,
    flux,
    get reel() {
      if (reel === undefined) reel = hors ? lexical : cheminReel(lexical);
      return reel;
    },
  };
}

/** Chemin absolu d'un chemin tel qu'écrit (lexical, voir situer). */
export function resoudre(brut, base, outil = 'Bash') {
  return situer(brut, outil, base).lexical;
}

/** Dossiers système dont les programmes peuvent être appelés depuis le shell. */
/**
 * Dossiers de programmes hors du projet (R-GARDE-13) :
 *   - modifiables : l'utilisateur y écrit sans droits d'administrateur
 *     (npm global, programmes installés pour lui, nvm) : on peut y lancer un
 *     programme ou les lire, rien d'autre ;
 *   - proteges : dossiers du système (Program Files, Windows sauf son Temp,
 *     /usr…) : lecture et exécution, jamais d'écriture.
 */
export function dossiersModifiables() {
  const env = process.env;
  return [env.LOCALAPPDATA && path.join(env.LOCALAPPDATA, 'Programs'), env.APPDATA && path.join(env.APPDATA, 'npm'), env.NVM_HOME, path.join(MAISON, '.nvm')].filter(Boolean);
}

export function dossiersSysteme(zones) {
  const env = process.env;
  return [
    env.ProgramFiles,
    env['ProgramFiles(x86)'],
    env.ProgramW6432,
    env.SystemRoot,
    '/usr',
    '/bin',
    '/dev',
    // Pas de « /tmp » : aucune écriture hors du projet (consigne de Fef, 2026-11-12) ;
    // les fichiers temporaires vont dans .tmp/ du projet.
    '/etc',
    '/opt',
    '/mingw64',
    // Montages de Git Bash (/usr, /etc… : voir situer) ; lecture et exécution, jamais d'écriture.
    racineGit(),
    ...(zones.systeme_autorise || []),
  ].filter(Boolean);
}

export function estPython(p) {
  return /^[a-z]:\\python\d*(\\|$)/i.test(path.resolve(p));
}

/**
 * Chemins (relatifs à la racine) dont dépend le garde-fou lui-même.
 * `piloto` : ceux pour lesquels Piloto doit avoir l'accord de Fef dans le shell ;
 * `sousAgents` : ceux qu'un sous-agent ne doit jamais viser dans le shell.
 */
export const PROTEGES = {
  piloto: [/^\.git(\/|$)/, /^\.claude\/hooks(\/|$)/, /^\.claude\/settings(\.local)?\.json$/, /^\.claude$/],
  sousAgents: [/^\.git(\/|$)/, /^\.claude(\/(?!worktrees(\/|$))|$)/],
};

/** Exemples de chemins protégés, pour tester un motif glob contre eux. */
export const EXEMPLES_PROTEGES = [
  '.claude',
  '.claude/hooks',
  '.claude/hooks/garde.mjs',
  '.claude/hooks/zones.json',
  '.claude/settings.json',
  '.claude/settings.local.json',
  '.claude/agents',
  '.claude/agents/codo.md',
  '.git',
  '.git/config',
  '.git/HEAD',
  '.git/refs/heads/main',
  '.git/hooks',
];

/**
 * Motif glob → expression régulière (sur chemin relatif en barres obliques).
 * Une classe entre crochets invalide (« [codo-1, 20] » d'un bout de code) est
 * lue comme des crochets littéraux, au lieu de faire échouer l'examen.
 */
export function globVersRegex(motif, pointCache, crochetsLitteraux = false) {
  let re = '';
  const parties = motif.split('/');
  parties.forEach((partie, n) => {
    if (n) re += '/';
    if (partie === '**') {
      re += '.*';
      return;
    }
    // En Bash, un joker en tête de segment ne capture pas un nom commençant par « . ».
    if (pointCache && /^[*?[]/.test(partie)) re += '(?!\\.)';
    for (let i = 0; i < partie.length; i++) {
      const c = partie[i];
      if (c === '*') re += '[^/]*';
      else if (c === '?') re += '[^/]';
      else if (c === '[') {
        const fin = crochetsLitteraux ? -1 : partie.indexOf(']', i + 1);
        if (fin === -1) re += '\\[';
        else {
          re += '[' + partie.slice(i + 1, fin).replace(/^!/, '^').replace(/\\/g, '\\\\') + ']';
          i = fin;
        }
      } else re += c.replace(/[.+^${}()|\\]/g, '\\$&');
    }
  });
  try {
    return new RegExp(`^${re}$`, WINDOWS ? 'i' : '');
  } catch (e) {
    if (crochetsLitteraux) throw e;
    return globVersRegex(motif, pointCache, true);
  }
}

export const JOKER = /[*?[]/;

// ---------------------------------------------------------------------------
// Commandes shell
// ---------------------------------------------------------------------------

const SHELLS = new Set(['bash', 'sh', 'zsh', 'dash', 'powershell', 'pwsh', 'cmd', 'eval', 'source', '.']);
/** Interpréteurs : sans script ni code en argument, ils exécutent ce qu'ils lisent sur leur entrée. */
export const INTERPRETES = new Set(['node', 'python', 'python3', 'py', 'perl', 'ruby', 'deno', 'bun', 'tsx', 'php']);

/**
 * Mots réservés du shell qui précèdent une commande (`if git push`, `do cd ..`,
 * `! git diff --quiet`) : sautés pour trouver la commande lancée (R-GARDE-22).
 */
const MOTS_RESERVES = new Set(['!', '{', 'if', 'then', 'else', 'elif', 'do', 'while', 'until']);

/** Lanceurs qui exécutent la commande qui les suit (git peut y être en argument). */
export const LANCEURS = new Set(['env', 'command', 'exec', 'time', 'nice', 'nohup', 'xargs', 'sudo', 'doas', 'timeout', 'stdbuf', 'strace', 'winpty', 'start', 'call', 'watch', 'parallel', 'find', 'busybox', 'npx', 'cross-env', 'dotenv', 'su', 'runas', 'setsid', 'unbuffer', 'flock', 'chroot', 'wsl', 'bunx', 'pnpx']);

/** Options des lanceurs qui prennent une valeur (le mot suivant n'est pas la commande). */
const OPTIONS_A_VALEUR_LANCEURS = {
  env: ['-u', '--unset', '-C', '--chdir'],
  timeout: ['-s', '--signal', '-k', '--kill-after'],
  nice: ['-n', '--adjustment'],
  stdbuf: ['-i', '-o', '-e', '--input', '--output', '--error'],
  xargs: ['-I', '-i', '-n', '-P', '-d', '-L', '-l', '-s', '-a', '-E', '--max-args', '--max-procs', '--delimiter', '--arg-file', '--replace', '--max-lines', '--eof'],
  watch: ['-n', '--interval'],
  strace: ['-o', '-e', '-p', '-s', '-u', '-P'],
  npx: ['-p', '--package'],
  dotenv: ['-e', '-v', '-c'],
  sudo: ['-u', '-g', '-C', '-D', '-h', '-p', '-r', '-t', '-U'],
  doas: ['-u', '-C'],
  time: ['-f', '-o', '--format', '--output'],
  flock: ['-w', '--wait', '--timeout', '-E', '--conflict-exit-code'],
  chroot: ['--userspec', '--groups'],
  wsl: ['-d', '--distribution', '-u', '--user', '--cd'],
  su: ['-s', '--shell', '-g', '--group', '-G', '--supp-group'],
};

/**
 * Verbes de lecture (liste fermée) : aucune de leurs options n'écrit ni
 * n'exécute. Derrière eux, « git » est un nom de fichier, pas un appel.
 */
export const LECTURE = new Set(['cat', 'head', 'tail', 'less', 'more', 'grep', 'egrep', 'fgrep', 'rg', 'ls', 'dir', 'wc', 'stat', 'diff', 'findstr', 'type', 'get-content', 'gc', 'select-string', 'sls', 'get-childitem', 'gci', 'get-item', 'gi', 'test-path']);

/** Commandes qui nomment un programme sans le lancer (which git, Get-Command git). */
export const NOMMENT = new Set(['which', 'where', 'where.exe', 'whereis', 'get-command', 'gcm', 'type']);

/** Nom d'un verbe : sans chemin, en minuscules, sans .exe. */
export function nomVerbe(mot) {
  return path.basename(mot || '').toLowerCase().replace(/\.exe$/, '');
}

/**
 * Commande réellement lancée par un segment (liste de mots, lus par
 * lireCommande : sous-shells et substitutions y sont déjà séparés) :
 * affectations `VAR=…` sautées (rendues dans `affectations`), lanceurs (env,
 * timeout, xargs, nohup, busybox…) sautés avec leurs options et leurs valeurs,
 * commande de `find … -exec … ;`, et mots réservés qui précèdent la commande
 * (`if`, `then`, `do`…). Rend { mots, affectations } ; `mots` est vide s'il
 * n'y a pas de commande.
 */
export function commandeEffective(motsBruts) {
  let m = motsBruts.filter((x) => x !== '');
  const affectations = [];
  for (let tour = 0; tour < 10 && m.length; tour++) {
    let d = 0;
    while (d < m.length && (MOTS_RESERVES.has(m[d]) || /^[A-Za-z_][A-Za-z0-9_]*=/.test(m[d]))) {
      if (!MOTS_RESERVES.has(m[d])) affectations.push(m[d]);
      d++;
    }
    m = m.slice(d);
    if (!m.length) break;
    const verbe = nomVerbe(m[0]);
    if (verbe === 'command' && /^-[vV]$/.test(m[1] || '')) break; // command -v git : lecture
    if (verbe === 'find') {
      const i = m.findIndex((x) => /^-(exec|execdir|ok|okdir)$/.test(x));
      if (i === -1) break;
      const fin = m.findIndex((x, k) => k > i && /^\\?[;+]$|^\\$/.test(x));
      m = m.slice(i + 1, fin === -1 ? undefined : fin).filter((x) => x !== '{}');
      continue;
    }
    if (verbe === 'busybox') {
      m = m.slice(1);
      continue;
    }
    // Chaîne donnée à un shell par un lanceur (R-GARDE-35) : rendue comme `sh -c <chaîne>`, que
    // garde.mjs examine comme tout shell imbriqué (npx -c, npm exec -c, script -c, flock -c, su -c).
    const chaine = chaineDeLanceur(m);
    if (chaine !== null) {
      m = ['sh', '-c', chaine];
      break;
    }
    // env -S "…" / --split-string : la chaîne est découpée en mots, qui deviennent la commande.
    const decoupe = verbe === 'env' ? separerChaineEnv(m) : null;
    if (decoupe) {
      m = decoupe;
      continue;
    }
    // npm exec|x, pnpm exec|dlx, yarn dlx : comme npx (le premier mot est le programme lancé).
    if ((verbe === 'npm' && ['exec', 'x'].includes(m[1])) || (verbe === 'pnpm' && ['exec', 'dlx'].includes(m[1])) || (verbe === 'yarn' && m[1] === 'dlx')) {
      m = ['npx', ...m.slice(2)];
      continue;
    }
    if (!LANCEURS.has(verbe)) break;
    const avecValeur = OPTIONS_A_VALEUR_LANCEURS[verbe] || [];
    let j = 1;
    while (j < m.length && /^-./.test(m[j])) {
      if (m[j] === '--') {
        j++;
        break;
      }
      const nom = m[j].startsWith('--') && m[j].includes('=') ? m[j].slice(0, m[j].indexOf('=')) : m[j];
      j += avecValeur.includes(nom) && nom === m[j] ? 2 : 1;
    }
    if (verbe === 'timeout' && j < m.length) j++; // la durée
    if (['flock', 'chroot'].includes(verbe) && j < m.length) j++; // le fichier verrou, la nouvelle racine
    if (verbe === 'env') while (j < m.length && /^[A-Za-z_][A-Za-z0-9_]*=/.test(m[j])) affectations.push(m[j++]);
    m = m.slice(j);
    // watch "cmd args" : watch passe ses arguments à sh -c.
    if (verbe === 'watch' && m.length === 1 && /\s/.test(m[0])) {
      m = ['sh', '-c', m[0]];
      break;
    }
  }
  return { mots: m, affectations };
}

/**
 * Chaîne qu'un lanceur donne à un shell (R-GARDE-35), ou null : `npx -c|--call`,
 * `npm exec|x -c|--call`, `script -c|--command` (options courtes groupées : `-qc`),
 * `flock … -c|--command`, `su … -c|--command`. Pourquoi : la chaîne était lue comme
 * un seul mot (le verbe « git push origin dev »), et la commande réelle passait (GE1-GE7).
 */
function chaineDeLanceur(m) {
  const verbe = nomVerbe(m[0]);
  const npmExec = verbe === 'npm' && ['exec', 'x'].includes(m[1]);
  if (!['npx', 'script', 'flock', 'su'].includes(verbe) && !npmExec) return null;
  const longue = verbe === 'npx' || npmExec ? '--call' : '--command';
  for (let i = npmExec ? 2 : 1; i < m.length; i++) {
    const x = m[i];
    if (x === '--') break;
    if (x.startsWith(`${longue}=`)) return x.slice(longue.length + 1);
    if (x === longue || x === '-c' || (verbe === 'script' && /^-[A-Za-z]*c$/.test(x))) return m[i + 1] ?? '';
    // Après le programme lancé (npx <paquet> …), les options sont les siennes.
    if ((verbe === 'npx' || npmExec) && !x.startsWith('-')) break;
  }
  return null;
}

/**
 * `env -S "<chaîne>"` ou `--split-string` (collée ou non) : mots de la commande, la
 * chaîne découpée comme env la découpe (guillemets, barres inverses), suivie du reste ;
 * null sans -S. Les autres options d'env sont sautées comme dans commandeEffective.
 */
function separerChaineEnv(m) {
  for (let j = 1; j < m.length && /^-./.test(m[j]); j++) {
    const x = m[j];
    if (x === '--') return null;
    let chaine = null;
    let suite = j + 1;
    if (x === '-S' || x === '--split-string') {
      chaine = m[j + 1] ?? '';
      suite = j + 2;
    } else if (x.startsWith('--split-string=')) chaine = x.slice('--split-string='.length);
    else if (/^-S./.test(x)) chaine = x.slice(2);
    else if (/^-[A-RT-Za-z]*S$/.test(x)) {
      chaine = m[j + 1] ?? '';
      suite = j + 2;
    }
    if (chaine !== null) return ['env', ...m.slice(1, j), ...motsSimples(chaine), ...m.slice(suite)];
    if ((OPTIONS_A_VALEUR_LANCEURS.env || []).includes(x)) j++;
  }
  return null;
}

// ---------------------------------------------------------------------------
// Mots-données (R-GARDE-24)
// ---------------------------------------------------------------------------

/** Verbes qui ne font qu'afficher leurs arguments. */
const AFFICHAGE = new Set(['echo', 'printf', 'write-host', 'write-output', 'write-verbose']);
/** Sous-commandes de git dont `-m` / `--message` est un message. */
const GIT_MESSAGE = new Set(['commit', 'merge', 'tag', 'stash', 'notes']);
/** Sous-commandes de git dont `-G`, `-S` et `--grep` sont des motifs de recherche. */
const GIT_HISTORIQUE = new Set(['log', 'show', 'whatchanged', 'rev-list']);
/** Options globales de git qui prennent une valeur (même liste que garde-git.mjs). */
const GIT_GLOBALES_A_VALEUR = new Set(['-C', '-c', '--git-dir', '--work-tree', '--namespace', '--exec-path', '--config-env', '--super-prefix']);

/**
 * Recherches : options qui prennent une valeur (mot suivant), par outil.
 * `motif` : options dont la valeur est le motif ; `fichierMotifs` : options
 * dont la valeur est un fichier de motifs (tous les positionnels sont alors
 * des fichiers). Une option absente de `valeur` est prise pour un interrupteur :
 * sa valeur éventuelle serait prise pour le motif, et le vrai motif pour un
 * chemin, donc contrôlé (faux refus possible, jamais un chemin oublié).
 * `sansMotif` : options qui suppriment le motif (`rg --files` liste des
 * fichiers) : tous les positionnels sont alors des chemins (G-08 de la revue
 * du lot A : `rg --files ..` prenait `..` pour le motif).
 */
const RECHERCHES = {
  grep: {
    motif: ['-e', '--regexp'],
    fichierMotifs: ['-f', '--file'],
    valeur: ['-A', '-B', '-C', '-m', '-d', '-D', '--after-context', '--before-context', '--context', '--max-count', '--include', '--exclude', '--exclude-dir', '--exclude-from', '--label', '--devices', '--directories', '--binary-files', '--group-separator'],
  },
  rg: {
    motif: ['-e', '--regexp'],
    fichierMotifs: ['-f', '--file'],
    sansMotif: ['--files', '--type-list'],
    valeur: ['-A', '-B', '-C', '-m', '-M', '-g', '-t', '-T', '-j', '-r', '-E', '-d', '--after-context', '--before-context', '--context', '--max-count', '--max-columns', '--glob', '--iglob', '--type', '--type-not', '--type-add', '--type-clear', '--threads', '--replace', '--encoding', '--max-depth', '--pre', '--pre-glob', '--sort', '--sortr', '--context-separator', '--field-match-separator', '--path-separator', '--colors', '--engine', '--dfa-size-limit', '--regex-size-limit', '--max-filesize', '--ignore-file'],
  },
  'git-grep': {
    motif: ['-e'],
    fichierMotifs: ['-f'],
    valeur: ['-A', '-B', '-C', '-m', '--after-context', '--before-context', '--context', '--max-count', '--max-depth', '--threads'],
  },
  sed: {
    motif: ['-e', '--expression'],
    fichierMotifs: ['-f', '--file'],
    valeur: ['-l', '--line-length'],
  },
};
RECHERCHES.egrep = RECHERCHES.grep;
RECHERCHES.fgrep = RECHERCHES.grep;

/**
 * Indices (dans `args`) du motif d'une recherche ou du script de sed : valeurs
 * des options de `regle.motif` (séparées ou collées : `-e x`, `-ex`,
 * `--regexp=x`), sinon le premier positionnel, sauf si un fichier de motifs
 * est donné. `-ne 's/a/b/'` (sed) : options courtes groupées, la dernière
 * prend le mot suivant. Les valeurs des options de `regle.valeur` sont sautées.
 */
function indicesMotif(args, regle) {
  const res = [];
  let motifParOption = false;
  let fichierMotifs = !!regle.sansMotif && args.some((x) => regle.sansMotif.includes(x));
  let premier = -1;
  for (let i = 0; i < args.length; i++) {
    const x = args[i];
    if (x === '--') {
      if (premier === -1 && i + 1 < args.length) premier = i + 1;
      break;
    }
    const nom = x.startsWith('--') && x.includes('=') ? x.slice(0, x.indexOf('=')) : x;
    if (regle.motif.includes(nom)) {
      motifParOption = true;
      if (nom === x) i++;
      res.push(i);
      continue;
    }
    if (regle.fichierMotifs.includes(nom)) {
      fichierMotifs = true;
      if (nom === x) i++;
      continue;
    }
    if (regle.valeur.includes(nom)) {
      if (nom === x) i++;
      continue;
    }
    if (/^-[A-Za-z]/.test(x) && !x.startsWith('--')) {
      // Options courtes groupées ou collées : -e…, -rne, -nE.
      const lettres = x.slice(1);
      for (let k = 0; k < lettres.length; k++) {
        const opt = `-${lettres[k]}`;
        const prend = regle.motif.includes(opt) || regle.fichierMotifs.includes(opt) || regle.valeur.includes(opt);
        if (!prend) continue;
        const colle = k + 1 < lettres.length;
        if (regle.motif.includes(opt)) {
          motifParOption = true;
          res.push(colle ? i : i + 1);
        }
        if (regle.fichierMotifs.includes(opt)) fichierMotifs = true;
        if (!colle) i++;
        break;
      }
      continue;
    }
    if (x.startsWith('-') && x !== '-') continue; // « - » seul est le motif
    if (premier === -1) premier = i;
  }
  if (!motifParOption && !fichierMotifs && premier !== -1) res.push(premier);
  return res.filter((i) => i < args.length);
}

/** Indices des valeurs des options `noms` : `-x v`, `-xv` (option courte, valeur collée), `--nom v`, `--nom=v`. */
function indicesValeurs(args, noms) {
  const res = [];
  for (let i = 0; i < args.length; i++) {
    const x = args[i];
    if (x === '--') break;
    if (noms.includes(x)) {
      res.push(++i);
      continue;
    }
    if (noms.some((n) => n.startsWith('--') && x.startsWith(`${n}=`))) res.push(i);
    else if (noms.some((n) => /^-[A-Za-z]$/.test(n) && x.startsWith(n) && x.length > 2 && !x.startsWith('--'))) res.push(i);
  }
  return res.filter((i) => i < args.length);
}

/**
 * Indices du message de git commit|merge|tag|stash|notes : `-m x`, `-mx`,
 * `--message x`, `--message=x`, et les groupes `-am x` / `-amx`, sauf si une
 * lettre qui prend une valeur (-c, -C, -F, -t, -u, -S) précède le `m`.
 */
function indicesMessageGit(args) {
  const res = [];
  for (let i = 0; i < args.length; i++) {
    const x = args[i];
    if (x === '--') break;
    if (x === '-m' || x === '--message') res.push(++i);
    else if (x.startsWith('--message=')) res.push(i);
    else {
      const g = /^-([A-Za-z]*?)m(.*)$/s.exec(x);
      if (g && !x.startsWith('--') && !/[cCFtuS]/.test(g[1])) res.push(g[2] ? i : ++i);
    }
  }
  return res.filter((i) => i < args.length);
}

/** Indices des motifs de git log et apparentés : `-G<re>`, `-S<texte>`, `--grep=<re>`, séparés ou collés. */
function indicesMotifsHistorique(args) {
  const res = [];
  for (let i = 0; i < args.length; i++) {
    const x = args[i];
    if (x === '--') break;
    if (x === '-G' || x === '-S' || x === '--grep') res.push(++i);
    else if (/^-[GS]./s.test(x) || x.startsWith('--grep=')) res.push(i);
  }
  return res.filter((i) => i < args.length);
}

/**
 * Mots-données d'un segment (R-GARDE-24) : des mots qui ne sont ni des
 * chemins, ni des commandes, mais du texte transmis tel quel — texte affiché
 * (echo, printf, Write-Host, Write-Output, Write-Verbose), message (git -m,
 * gh --body/--title, en-tête curl -H), motif de recherche (grep, egrep, fgrep,
 * rg, git grep, git log -G/-S/--grep, findstr /c:, Select-String -Pattern),
 * script de sed. Pourquoi : un message « ~/.config n'est plus lu », un motif
 * "/tmp/" ou "../lib" étaient pris pour des chemins hors du projet, et
 * « retire Invoke-Expression » pour une commande encodée (F-09, N-09).
 *
 * `m` : textes des mots du segment (redirections retirées, lus par
 * lireCommande). Rend l'ensemble de leurs indices dans `m`. Ce qui n'est pas
 * reconnu n'est pas une donnée : au doute, le mot reste contrôlé. Le contenu
 * d'une substitution placée dans un mot-donnée est examiné à part, comme une
 * commande (R-GARDE-21) : il ne profite pas de cette règle.
 *
 * `sortieLue` : la sortie du segment est lue par une autre commande (tube vers
 * le segment suivant, contenu d'une substitution). Le texte affiché et le
 * script de sed n'y sont plus des données : ils fabriquent alors des
 * arguments (`echo ../x | xargs rm`, `cat $(echo ../x)`, `Write-Output ../x |
 * Remove-Item`), qui doivent rester contrôlés comme avant R-GARDE-24.
 */
export function motsDonnees(m, { sortieLue = false } = {}) {
  const res = new Set();
  // Indices des mots non vides : commandeEffective retire les mots vides.
  const pleins = [];
  m.forEach((x, i) => {
    if (x !== '') pleins.push(i);
  });
  const e = commandeEffective(m).mots;
  const d = pleins.length - e.length;
  // La commande effective doit être la fin du segment ; sinon (find -exec), aucune donnée : tout reste contrôlé.
  if (!e.length || d < 0 || e.some((x, k) => x !== m[pleins[d + k]])) return res;
  const marquer = (k) => res.add(pleins[d + k]);
  const verbe = nomVerbe(e[0]);
  const args = e.slice(1);
  const marquerArgs = (indices, decalage = 1) => indices.forEach((k) => marquer(k + decalage));

  if (AFFICHAGE.has(verbe)) {
    if (!sortieLue) args.forEach((_, k) => marquer(k + 1));
  } else if (RECHERCHES[verbe]) {
    // Arguments relus avec les mots vides : un motif vide (`grep -rn "" ..`) reste le motif ;
    // sans lui, le dossier qui suit était pris pour le motif (G-08 de la revue du lot A).
    const debut = pleins[d] + 1;
    if (verbe !== 'sed' || !sortieLue) indicesMotif(m.slice(debut), RECHERCHES[verbe]).forEach((k) => res.add(debut + k));
  }
  else if (verbe === 'curl') marquerArgs(indicesValeurs(args, ['-H', '--header']));
  else if (verbe === 'gh' && ['pr', 'issue', 'release'].includes(args[0])) marquerArgs(indicesValeurs(args, ['--body', '--title', '-b', '-t']));
  else if (verbe === 'findstr') {
    // findstr /c:"chaîne" ; sans /c: ni /g:fichier, le premier positionnel est la chaîne cherchée.
    const options = args.map((x, k) => (/^\/c:/i.test(x) ? k : -1)).filter((k) => k !== -1);
    if (options.length) marquerArgs(options);
    else if (!args.some((x) => /^\/g:/i.test(x))) {
      const k = args.findIndex((x) => !x.startsWith('/'));
      if (k !== -1) marquer(k + 1);
    }
  } else if (verbe === 'select-string' || verbe === 'sls') {
    // -Pattern x, -Pattern:x (nom abrégé dès « -pat ») ; sinon le premier positionnel (position 0 = Pattern).
    const valeurPS = new Set(['path', 'literalpath', 'encoding', 'context', 'include', 'exclude', 'culture', 'inputobject']);
    let trouve = false;
    let premier = -1;
    for (let k = 0; k < args.length; k++) {
      const p = /^-([A-Za-z]+)(:(.*))?$/s.exec(args[k]);
      if (p) {
        const nom = p[1].toLowerCase();
        const colle = p[2] !== undefined;
        if (nom.length >= 3 && 'pattern'.startsWith(nom)) {
          trouve = true;
          marquer(colle ? k + 1 : k + 2);
          if (!colle) k++;
        } else if (valeurPS.has(nom) && !colle) k++;
        continue;
      }
      if (premier === -1) premier = k;
    }
    if (!trouve && premier !== -1) marquer(premier + 1);
  } else if (verbe === 'git') {
    let j = 0;
    while (j < args.length && args[j].startsWith('-')) j += GIT_GLOBALES_A_VALEUR.has(args[j]) ? 2 : 1;
    const sous = args[j];
    const reste = args.slice(j + 1);
    const decalage = j + 2;
    if (GIT_MESSAGE.has(sous)) marquerArgs(indicesMessageGit(reste), decalage);
    else if (GIT_HISTORIQUE.has(sous)) marquerArgs(indicesMotifsHistorique(reste), decalage);
    else if (sous === 'grep') marquerArgs(indicesMotif(reste, RECHERCHES['git-grep']), decalage);
  }
  // Indice hors des mots (option sans valeur en fin de segment) : ignoré.
  for (const i of res) if (i === undefined || i >= m.length) res.delete(i);
  return res;
}

/**
 * Un mot placé en `avant` + X (X : la suite, par exemple une substitution
 * `$(…)`) serait-il un mot-donnée ? Sert aux heredocs englobés :
 * `gh pr create --body "$(cat <<'EOF' … EOF)"`, le corps est un texte (J4).
 * Messages, motifs et en-têtes seulement : pas le texte d'echo ni le script de sed.
 */
function positionDonnee(avant) {
  const segs = lireCommande(`${avant}\u0001`);
  const dernier = segs.at(-1);
  if (!dernier) return false;
  const m = dernier.mots.map((w) => w.texte);
  const k = m.findIndex((x) => x.includes('\u0001'));
  // Sortie tenue pour lue : un corps affiché par echo peut nourrir un tube écrit plus loin sur la ligne.
  return k !== -1 && motsDonnees(m, { sortieLue: true }).has(k);
}

/**
 * Fichiers qu'un script de sed écrit ou lit, et commande qu'il lance (G-13 de
 * la revue du lot A) : le script est un mot-donnée (R-GARDE-24), mais `w f`,
 * `W f` et l'option `w f` de `s///` écrivent f, `r f` et `R f` le lisent, `e`
 * et l'option `e` de `s///` lancent une commande. `args` : arguments de sed
 * (après le verbe). Le nom de fichier va jusqu'à la fin de la ligne (GNU sed).
 * Un script donné par `-f fichier` n'est pas lu (limite).
 * Rend { ecrits, lus, execute }.
 */
export function scriptSed(args) {
  const res = { ecrits: [], lus: [], execute: false };
  for (const k of indicesMotif(args, RECHERCHES.sed)) {
    const x = args[k];
    // Valeur collée à l'option (`--expression=x`, `-nex`) ; un script positionnel ne commence pas par « - ».
    const script = x.startsWith('--expression=') ? x.slice(13) : /^-[A-Za-z]*e/.test(x) ? x.slice(x.indexOf('e') + 1) : x;
    // Substitution dans le script (`"$(grep -n x f | cut -d: -f1),$p"`, rejeu d'Eclosion) : examinée à part
    // comme une commande ; ici, sa sortie tient lieu de numéro de ligne.
    lireScriptSed(script.replace(/\$\((?:[^()]|\([^()]*\))*\)|`[^`]*`/g, '1'), res);
  }
  return res;
}

/** Lit un script de sed (voir scriptSed) ; complète `res`. */
function lireScriptSed(s, res) {
  let i = 0;
  const n = s.length;
  const blancs = () => {
    while (i < n && (s[i] === ' ' || s[i] === '\t')) i++;
  };
  const finLigne = () => {
    let j = s.indexOf('\n', i);
    if (j === -1) j = n;
    const t = s.slice(i, j).trim();
    i = j;
    return t;
  };
  // Fin d'une classe `[…]` d'expression régulière ouverte en `k` : position qui suit son « ] ».
  // `]` juste après `[` ou `[^` en fait partie ; `[:alpha:]`, `[.x.]`, `[=x=]` y sont sautés.
  // Non fermée : sed refuse le script ; `[` est alors lu comme un caractère (lecture prudente).
  const finClasse = (k) => {
    let j = k + 1;
    if (s[j] === '^') j++;
    if (s[j] === ']') j++;
    while (j < n && s[j] !== ']') {
      if (s[j] === '[' && /[:.=]/.test(s[j + 1] || '')) {
        const f = s.indexOf(`${s[j + 1]}]`, j + 2);
        if (f === -1) return k + 1;
        j = f + 2;
      } else j++;
    }
    return j < n ? j + 1 : k + 1;
  };
  // Expression délimitée par `d` (i juste après le délimiteur ouvrant) ; `\d` échappé ne la ferme pas.
  // `regex` : expression régulière (adresse, motif de s///) : le délimiteur dans une classe `[…]` ne la
  // ferme pas (GNU sed : `s/[/]/c/w f` écrit f, n-12 de la revue du lot B) ; pas dans le remplacement.
  const jusquA = (d, regex = false) => {
    while (i < n && s[i] !== d) {
      if (s[i] === '\\') i += 2;
      else if (regex && s[i] === '[') i = finClasse(i);
      else i++;
    }
    i++;
  };
  const adresse = () => {
    if (/[0-9]/.test(s[i])) {
      while (i < n && /[0-9~]/.test(s[i])) i++;
    } else if (s[i] === '$') i++;
    else if (s[i] === '/' || s[i] === '\\') {
      const d = s[i] === '\\' ? s[++i] : '/';
      i++;
      jusquA(d, true);
      while (i < n && /[IM]/.test(s[i])) i++;
    } else return false;
    return true;
  };
  while (i < n) {
    while (i < n && /[\s;]/.test(s[i])) i++;
    if (i >= n) break;
    if (s[i] === '#') {
      finLigne();
      continue;
    }
    if (adresse()) {
      blancs();
      if (s[i] === ',') {
        i++;
        blancs();
        if (s[i] === '+' || s[i] === '~') {
          i++;
          while (i < n && /[0-9]/.test(s[i])) i++;
        } else adresse();
      }
    }
    blancs();
    while (s[i] === '!') {
      i++;
      blancs();
    }
    const c = s[i++];
    if (c === undefined) break;
    if (c === 's' || c === 'y') {
      const d = s[i++];
      jusquA(d, c === 's');
      jusquA(d);
      if (c === 'y') continue;
      let options = '';
      while (i < n && /[gpiImMe0-9]/.test(s[i])) options += s[i++];
      if (options.includes('e')) res.execute = true;
      if (s[i] === 'w') {
        i++;
        const f = finLigne();
        if (f) res.ecrits.push(f);
      }
    } else if (c === 'w' || c === 'W') {
      const f = finLigne();
      if (f) res.ecrits.push(f);
    } else if (c === 'r' || c === 'R') {
      const f = finLigne();
      if (f) res.lus.push(f);
    } else if (c === 'e') {
      res.execute = true;
      finLigne();
    } else if ('aic'.includes(c)) finLigne();
    else if (':btTvlLqQ'.includes(c)) {
      while (i < n && s[i] !== ';' && s[i] !== '\n') i++;
    }
  }
}

/**
 * Motif de Glob ou de Grep qui contient `..` (G-12 de la revue du lot A) : un
 * nom `..`, aussi dans une alternative (`{.tmp,..}/**`, `.tmp/{a,../..}`), ou
 * une classe qui ne désigne que lui (`[.][.]`). Le motif remonterait hors du
 * dossier cherché ; la partie fixe seule était contrôlée.
 */
export function globRemonte(motif) {
  const deplier = (m, prof = 0) => {
    const debut = m.indexOf('{');
    if (debut === -1 || prof > 4) return [m];
    let niveau = 0;
    const virgules = [];
    let fin = -1;
    for (let k = debut; k < m.length; k++) {
      if (m[k] === '{') niveau++;
      else if (m[k] === '}' && --niveau === 0) {
        fin = k;
        break;
      } else if (m[k] === ',' && niveau === 1) virgules.push(k);
    }
    if (fin === -1) return [m];
    const bornes = [debut, ...virgules, fin];
    const choix = bornes.slice(0, -1).map((b, j) => m.slice(b + 1, bornes[j + 1]));
    return choix.flatMap((x) => deplier(m.slice(0, debut) + x + m.slice(fin + 1), prof + 1)).slice(0, 256);
  };
  return deplier(String(motif)).some((m) =>
    m.split(/[\\/]/).some((nom) => nom === '..' || (/\[/.test(nom) && !/[*?]/.test(nom) && globVersRegex(nom, false).test('..'))),
  );
}

/**
 * Variables d'environnement posées par un segment (mots déjà découpés) :
 * [{ nom, valeur }]. Formes : `VAR=… cmd`, `env VAR=…`, `export`/`declare`/
 * `typeset`/`local`/`readonly VAR=…`, `setx VAR valeur`, et en PowerShell
 * `$env:VAR = …`, `$env:VAR=…`, `Set-Item`/`New-Item [-Path] env:VAR [-Value] …`.
 * R-GARDE-37 ajoute, avec une valeur inconnue (null) : `export X` sans valeur,
 * `read`/`readarray`/`mapfile`/`printf -v`/`getopts` (voir variablesReaffectees),
 * et en PowerShell `${env:X} = …`, `New-Item -Path Env: -Name X`.
 */
export function variablesPosees(m, outil) {
  const res = [];
  const affectation = (x) => /^([A-Za-z_][A-Za-z0-9_]*)=(.*)$/s.exec(x);
  for (const a of commandeEffective(m).affectations) {
    const r = affectation(a);
    if (r) res.push({ nom: r[1], valeur: r[2] });
  }
  const verbe = nomVerbe(m[0]);
  if (['export', 'declare', 'typeset', 'local', 'readonly'].includes(verbe)) {
    for (const x of m.slice(1)) {
      const r = affectation(x);
      if (r) res.push({ nom: r[1], valeur: r[2] });
    }
  }
  if (verbe === 'setx' && m[1]) res.push({ nom: m[1], valeur: m[2] ?? '' });
  // export X (sans valeur) : X passe aux programmes lancés, avec la valeur que lui a donnée un read… (R-GARDE-37).
  if (['export', 'declare', 'typeset'].includes(verbe) && (verbe === 'export' || m.some((x) => /^-[A-Za-z]*x/.test(x)))) {
    for (const x of m.slice(1)) if (/^[A-Za-z_][A-Za-z0-9_]*$/.test(x)) res.push({ nom: x, valeur: null });
  }
  if (outil !== 'PowerShell' && outil !== 'Cmd') for (const nom of variablesReaffectees(m, outil)) res.push({ nom, valeur: null });
  if (outil === 'PowerShell') {
    // ${env:X} = … (accolades de PowerShell, 19/F7).
    m.forEach((x, i) => {
      const r = /^\$\{env:([A-Za-z_][A-Za-z0-9_]*)\}(=(.*))?$/is.exec(x);
      if (!r) return;
      if (r[2] !== undefined) res.push({ nom: r[1], valeur: r[3] });
      else if (m[i + 1] === '=') res.push({ nom: r[1], valeur: m[i + 2] ?? '' });
      else if (/^=/.test(m[i + 1] || '')) res.push({ nom: r[1], valeur: m[i + 1].slice(1) });
    });
    // New-Item|Set-Item -Path Env: -Name X [-Value v] (19/F9, F9b).
    if (['set-item', 'si', 'new-item', 'ni'].includes(verbe) && m.some((x, i) => /^env:[\\/]?$/i.test(x) || (/^-path$/i.test(m[i - 1] || '') && /^env:[\\/]?$/i.test(x)) || /^-path:env:[\\/]?$/i.test(x))) {
      const n = m.findIndex((x) => /^-name$/i.test(x));
      const v = m.findIndex((x) => /^-value$/i.test(x));
      if (n !== -1 && m[n + 1]) res.push({ nom: m[n + 1], valeur: v !== -1 ? m[v + 1] ?? '' : null });
    }
    m.forEach((x, i) => {
      const r = /^\$env:([A-Za-z_][A-Za-z0-9_]*)(=(.*))?$/is.exec(x);
      if (!r) return;
      if (r[2] !== undefined) res.push({ nom: r[1], valeur: r[3] });
      else if (m[i + 1] === '=') res.push({ nom: r[1], valeur: m[i + 2] ?? '' });
      else if (/^=/.test(m[i + 1] || '')) res.push({ nom: r[1], valeur: m[i + 1].slice(1) });
    });
    if (['set-item', 'si', 'new-item', 'ni'].includes(verbe)) {
      const i = m.findIndex((x) => /^(-path:)?env:[A-Za-z_][A-Za-z0-9_]*$/i.test(x));
      if (i !== -1) {
        const v = m.findIndex((x) => /^-value$/i.test(x));
        res.push({ nom: m[i].replace(/^(-path:)?env:/i, ''), valeur: v !== -1 ? m[v + 1] ?? '' : m[i + 1] ?? '' });
      }
    }
  }
  return res;
}

/**
 * Commandes qu'un segment (mots sans redirections) fait exécuter plus tard par
 * le shell : la chaîne de `trap 'cmd' EXIT`, la valeur de PROMPT_COMMAND
 * (R-GARDE-21 : `trap 'git push origin dev' EXIT` passait sans examen).
 */
export function commandesDifferees(m) {
  const e = commandeEffective(m);
  const res = [];
  if (nomVerbe(e.mots[0]) === 'trap' && e.mots[1] && e.mots[1] !== '-' && !e.mots[1].startsWith('-')) res.push(e.mots[1]);
  const declarees = ['export', 'declare', 'typeset', 'local', 'readonly'].includes(e.mots[0]) ? e.mots.slice(1) : [];
  for (const a of [...e.affectations, ...declarees]) {
    const r = /^PROMPT_COMMAND=(.*)$/s.exec(a);
    if (r && r[1]) res.push(r[1]);
  }
  return res;
}

/**
 * Variable GIT_* sans danger : identité, traces, invite, verrous, et
 * pager ou éditeur neutres. Toutes les autres (GIT_DIR, GIT_CONFIG_*,
 * GIT_EXEC_PATH, GIT_SSH_COMMAND…) changent le dépôt ou font exécuter un
 * programme à git, comme `-c` ou `--git-dir`.
 */
export function variableGitPermise(nom, valeur) {
  const n = nom.toUpperCase();
  if (!n.startsWith('GIT_')) return true;
  if (/^GIT_(AUTHOR|COMMITTER)_/.test(n) || /^GIT_TRACE/.test(n) || ['GIT_TERMINAL_PROMPT', 'GIT_OPTIONAL_LOCKS'].includes(n)) return true;
  // Valeur inconnue (null : read, export sans valeur, R-GARDE-37) : pas neutre.
  if (['GIT_PAGER', 'GIT_EDITOR', 'GIT_SEQUENCE_EDITOR'].includes(n)) return valeur != null && ['', 'cat', 'true', ':'].includes(valeur.trim());
  return false;
}

/**
 * Variables qu'on ne règle pas par `lancer.mjs --env` (R-GARDE-12) : même
 * liste que VARIABLES_REFUSEES dans outils/lancer.mjs (un test compare les deux).
 */
export const VARIABLES_LANCER_REFUSEES = /^(GIT_.*|NODE_OPTIONS|NODE_PATH|BASH_ENV|ENV|SHELLOPTS|PS4|PROMPT_COMMAND|PATH|PATHEXT|COMSPEC|LD_.*|DYLD_.*|PYTHONSTARTUP|PYTHONPATH|PERL5OPT|PERL5LIB|RUBYOPT|NPM_CONFIG_.*|TEMP|TMP|TMPDIR|EDITOR|VISUAL|SSH_ASKPASS|PAGER|LESSOPEN|LESSCLOSE|CDPATH)$/i;

/**
 * Appel de outils/lancer.mjs dans un segment : { dans, agent, env: [{ nom, valeur }],
 * commande } ou null (agent : valeur de --agent, « commun » par défaut comme lancer.mjs). Options lues comme lireOptions de lancer.mjs ; ce qui
 * suit « -- » : un seul mot = chaîne donnée au shell, plusieurs = joints après
 * protection de chaque mot, comme le fait lancer.mjs (protegerPourLancer).
 */
export function appelLancer(motsBruts) {
  const m = commandeEffective(motsBruts).mots;
  const k = m.findIndex((x) => nomVerbe(x) === 'lancer.mjs');
  if (k === -1) return null;
  const res = { dans: null, agent: 'commun', env: [], commande: null };
  for (let i = k + 1; i < m.length; i++) {
    const a = m[i];
    if (a === '--') {
      const reste = m.slice(i + 1);
      res.mots = reste; // tels quels, pour reconnaître leur place dans la commande
      res.commande = reste.length === 1 ? reste[0] : reste.map(protegerPourLancer).join(' ');
      break;
    }
    if (a === '--dans') res.dans = m[++i] ?? null;
    else if (a === '--env') {
      const x = m[++i] ?? '';
      const e = x.indexOf('=');
      res.env.push({ nom: e > 0 ? x.slice(0, e) : x, valeur: e > 0 ? x.slice(e + 1) : '' });
    } else if (a === '--agent') res.agent = m[++i] ?? '';
    else if (['--duree', '--lignes'].includes(a)) i++;
  }
  return res.commande === null ? null : res;
}

/**
 * Mot protégé pour la ligne de commande, comme proteger() de outils/lancer.mjs
 * (un test compare les deux) : sous Windows, entre guillemets avec \" pour un
 * guillemet intérieur, ce que cmd.exe ne lit pas comme un échappement. Pourquoi :
 * `lancer -- echo 'a" & git push & echo "b'` lance git push par cmd (19/A3) ;
 * depuis que les mots sont lus comme bash les passe (T10a), le guillemet
 * intérieur n'est plus retiré, il faut donc refaire ce que fait lancer.
 */
export function protegerPourLancer(mot) {
  if (/^[A-Za-z0-9_@%+=:,./\\-]+$/.test(mot)) return mot;
  if (WINDOWS) return `"${mot.replace(/(\\*)"/g, '$1$1\\"').replace(/(\\+)$/, '$1$1')}"`;
  return `'${mot.replace(/'/g, "'\\''")}'`;
}

/** Vrai si une chaîne donnée à cmd.exe contient « ^ » hors guillemets (g^it = git). */
export function echappementCmd(commande) {
  let dedansGuillemets = false;
  for (const c of commande) {
    if (c === '"') dedansGuillemets = !dedansGuillemets;
    else if (c === '^' && !dedansGuillemets) return true;
  }
  return false;
}

/** Mots effectifs (lanceurs sautés, redirections retirées) du dernier segment d'un bout de commande. */
function motsDe(texte) {
  const dernier = lireCommande(texte).at(-1);
  return commandeEffective(dernier ? dernier.mots.map((w) => w.texte) : []).mots;
}

/** Mots d'un bout de commande, sans les redirections ni leurs cibles (tous segments confondus). */
function motsSimples(texte, outil = 'Bash') {
  return lireCommande(texte, outil).flatMap((s) => s.mots.map((w) => w.texte));
}

/**
 * Receveur d'un corps de heredoc qui le garde comme données : `cat`, `tee`,
 * `git commit|tag|notes -F -` ; en englobant d'une substitution `$(cat <<EOF)`,
 * `git commit|tag|notes` (le corps devient le message) ou un mot-donnée
 * (`avant` : texte qui précède la substitution, voir positionDonnee).
 */
function estPuits(m, englobant, avant = '') {
  const verbe = nomVerbe(m[0]);
  const gitMessage = verbe === 'git' && m.some((x) => ['commit', 'tag', 'notes'].includes(x));
  // Substitution placée en mot-donnée (gh --body "$(cat <<EOF…)", echo "$(cat <<EOF…)") : le corps est un texte (J4, R-GARDE-24).
  if (englobant) return gitMessage || positionDonnee(avant);
  if (verbe === 'cat' || verbe === 'tee') return true;
  return gitMessage && m.some((x, i) => ((x === '-F' || x === '--file') && m[i + 1] === '-') || x === '--file=-' || x === '-F-');
}

/** Fichier écrit par un `tee` du tube qui suit la ligne d'un heredoc (`| tee s.sh >/dev/null`), ou null. */
function teeDuTube(reste) {
  for (const s of lireCommande(reste)) {
    if (s.avant !== '|') {
      if (s.avant !== '') break;
      continue;
    }
    const m = commandeEffective(s.mots.map((w) => w.texte)).mots;
    if (nomVerbe(m[0]) === 'tee') return m.slice(1).find((x) => !x.startsWith('-')) ?? null;
  }
  return null;
}

/** Fichier écrit par le segment d'un heredoc (`> f`, `>> f`, `tee f`), ou null. */
function cibleHeredoc(segment) {
  for (const s of lireCommande(segment)) {
    const m = s.mots.map((w) => w.texte);
    // tee écrit dans son fichier ; sa sortie (souvent >/dev/null) n'est pas la cible.
    const t = m.findIndex((x) => path.basename(x).toLowerCase() === 'tee');
    if (t !== -1) {
      const f = m.slice(t + 1).find((x) => !x.startsWith('-'));
      if (f) return f;
    }
    // Sortie standard redirigée vers un fichier (pas « 2> », pas « >&1 »).
    const r = s.redirections.find((x) => ['>', '>>', '>|', '&>', '&>>'].includes(x.op) && x.cible && (x.fd === null || x.fd === '1'));
    if (r) return r.cible;
  }
  return null;
}

/**
 * Délimiteur d'un heredoc dont le `<<` est à la position `k` de `ligne`, lu
 * comme bash le lit : le mot qui suit (jusqu'à un blanc ou un opérateur),
 * guillemets et `\` retirés. `<<"E"OF` et `<<E\OF` ont pour délimiteur EOF
 * (19/E1, E2 : lire « E » laissait la suite de la commande prise pour le corps).
 * Rend { fin, tiret, longueur, cite } (longueur : de `<<` à la fin du mot ; cite : le
 * délimiteur porte un guillemet ou une barre inverse, le corps n'est alors pas développé), ou null.
 */
function delimiteurHeredoc(ligne, k) {
  let j = k + 2;
  const tiret = ligne[j] === '-';
  if (tiret) j++;
  while (ligne[j] === ' ' || ligne[j] === '\t') j++;
  let mot = '';
  let cite = false;
  while (j < ligne.length && !/[\s;&|<>()]/.test(ligne[j])) {
    const c = ligne[j];
    if (c === "'" || c === '"') {
      const f = ligne.indexOf(c, j + 1);
      if (f === -1) return null; // guillemet non fermé : relevé par le lecteur (R-GARDE-23)
      mot += ligne.slice(j + 1, f);
      j = f + 1;
      cite = true;
    } else if (c === '\\') {
      mot += ligne[j + 1] ?? '';
      j += 2;
      cite = true;
    } else {
      mot += c;
      j++;
    }
  }
  // Un délimiteur commence par une lettre (« 1 << 2 » d'un calcul n'est pas un heredoc).
  return /^[A-Za-z_]/.test(mot) ? { fin: mot, tiret, longueur: j - k, cite } : null;
}

/**
 * Sépare les corps de heredoc (`<<EOF … EOF`) du texte d'une commande Bash.
 *
 * Un corps n'est pas une commande : un message de coordination ou un script
 * écrit par `cat > fichier <<'EOF'` contient des mots (« git », « > », des
 * crochets) que l'examen prenait pour des commandes (faux refus relevés dans
 * Eclosion, GiN-zero-fix, MindoVerse, vigie2). La ligne qui porte `<<`, donc la
 * cible de l'écriture, reste dans le texte examiné.
 *
 * Renvoie { commande, corps: [{ texte, genre, shell, outil, cible, pos,
 * delimiteur, introuvable, cite }] } ; `cite` : délimiteur cité (`<<'EOF'`), corps
 * non développé ; sinon bash exécute ses substitutions (G-03, voir substitutionsDuCorps) ; `pos` : position du `<<` dans `commande` ;
 * `shell` : un des receveurs est un shell (le corps est alors une vraie
 * commande) ; `introuvable` : le délimiteur n'a pas été trouvé ; genre :
 *   - 'shell'   : exécuté par un shell (bash <<EOF, cat <<EOF | bash,
 *                 bash -c "$(cat <<EOF …)", eval, source) : examiné comme une commande ;
 *   - 'code'    : donné à un interpréteur (node, python…) : examiné comme avant,
 *                 mot à mot ;
 *   - 'donnees' : chaque receveur est un puits (cat, tee, git commit -F -, et
 *                 git commit -m "$(cat <<EOF…)") et la ligne ne se poursuit pas ;
 *                 tout autre receveur (xargs, inconnu) donne 'shell'.
 *                 `cible` : le fichier qu'il écrit ; si la commande lance ensuite
 *                 ce fichier comme script shell, garde.mjs examine le corps.
 * `<<` n'est reconnu que hors guillemets (ou dans un $(…) entre guillemets) :
 * un « <<EOF » cité ne cache pas les lignes suivantes.
 */
export function heredocs(commande) {
  if (!commande.includes('<<')) return { commande, corps: [] };
  const lignes = commande.split('\n');
  const garder = [];
  const corps = [];
  const pile = ['base'];
  const haut = () => pile[pile.length - 1];
  let i = 0;
  let debutLigne = 0; // position de la ligne courante dans la commande rendue (lignes gardées)
  // Heredocs ouverts dont le corps n'est pas encore lu : bash ne le lit qu'à la
  // fin de la ligne de commande, donc après une chaîne citée qui court sur
  // plusieurs lignes (`python - <<'EOF' || node -e '…\n…'`, relevé par le rejeu).
  const attente = [];
  while (i < lignes.length) {
    const ligne = lignes[i];
    // Substitutions ouvertes sur cette ligne : position de l'ouverture, début du contenu.
    const ouvertes = [];
    const ouvrir = (k, debut) => {
      pile.push(ligne[k] === '`' ? 'bt' : 'sub');
      ouvertes.push({ pos: k, debut });
    };
    const fermer = () => {
      pile.pop();
      ouvertes.pop();
    };
    for (let k = 0; k < ligne.length; k++) {
      const c = ligne[k];
      const t = haut();
      if (t === 'sq') {
        if (c === "'") pile.pop();
        continue;
      }
      if (c === '\\') {
        k++;
        continue;
      }
      const ouvreSub = c === '$' && ligne[k + 1] === '(';
      if (t === 'dq') {
        if (c === '"') pile.pop();
        else if (ouvreSub) {
          ouvrir(k, k + 2);
          k++;
        } else if (c === '`') ouvrir(k, k + 1);
        continue;
      }
      // Contexte de commande : base, $( ), ( ), ` `.
      if (c === "'") pile.push('sq');
      else if (c === '"') pile.push('dq');
      else if (ouvreSub) {
        ouvrir(k, k + 2);
        k++;
      } else if (c === '(') ouvrir(k, k + 1);
      else if (c === ')' && t === 'sub') fermer();
      else if (c === '`') {
        if (t === 'bt') fermer();
        else ouvrir(k, k + 1);
      } else if (c === '#' && (k === 0 || /\s/.test(ligne[k - 1]))) break; // commentaire
      else if (c === '<' && ligne[k + 1] === '<' && ligne[k + 2] !== '<' && ligne[k - 1] !== '<') {
        const d = delimiteurHeredoc(ligne, k);
        if (!d) continue;
        const debut = ouvertes.length ? ouvertes[ouvertes.length - 1].debut : 0;
        const reste = ligne.slice(k + d.longueur);
        const finSegment = reste.search(/[;&|)]/);
        // Verbes qui reçoivent le corps : la commande du heredoc, celles qui
        // englobent la substitution où il se trouve, et celles du tube qui suit.
        // Lanceurs sautés (env bash <<EOF, cat <<EOF | env bash).
        const direct = `${segments(ligne.slice(debut, k)).at(-1) || ''} ${finSegment === -1 ? reste : reste.slice(0, finSegment)}`;
        const recus = [{ m: commandeEffective(motsSimples(direct)).mots, englobant: false }];
        for (let n = ouvertes.length - 1; n >= 0; n--) {
          const avant = ligne.slice(n ? ouvertes[n - 1].debut : 0, ouvertes[n].pos);
          recus.push({ m: motsDe(avant), englobant: true, avant });
        }
        for (const s of lireCommande(reste)) {
          if (s.avant === '|') recus.push({ m: commandeEffective(s.mots.map((w) => w.texte)).mots, englobant: false });
          else if (s.avant !== '') break;
        }
        const verbes = recus.map((r) => nomVerbe(r.m[0]));
        const shell = verbes.find((x) => SHELLS.has(x));
        // Ligne poursuivie (tube ou \ en fin de ligne) : le receveur est plus loin, inconnu ici.
        const poursuivie = /(\||\\|&&)\s*$/.test(ligne);
        // Données seulement si chaque receveur est un puits ; sinon le corps est
        // examiné comme une commande (receveur inconnu : xargs, tube vers un shell…).
        const genre = shell ? 'shell' : verbes.some((x) => INTERPRETES.has(x)) ? 'code' : !poursuivie && recus.every((r) => estPuits(r.m, r.englobant, r.avant)) ? 'donnees' : 'shell';
        attente.push({
          pos: debutLigne + k,
          fin: d.fin,
          tiret: d.tiret,
          genre,
          shell: !!shell,
          outil: ['powershell', 'pwsh'].includes(shell) ? 'PowerShell' : 'Bash',
          // Un tee du tube qui suit écrit aussi le corps (`cat <<EOF | tee s.sh`, R-GARDE-36).
          cible: cibleHeredoc(direct) ?? teeDuTube(reste),
          cite: d.cite,
        });
        k += d.longueur - 1;
      }
    }
    garder.push(ligne);
    debutLigne += ligne.length + 1;
    i++;
    // Ligne de commande pas finie : chaîne citée ouverte, ou « \ » en fin de ligne.
    if (['sq', 'dq'].includes(haut()) || /(^|[^\\])(\\\\)*\\\r?$/.test(ligne)) continue;
    for (const h of attente.splice(0)) {
      const texte = [];
      let trouve = false;
      while (i < lignes.length) {
        const l = lignes[i++];
        if ((h.tiret ? l.replace(/^\t+/, '') : l).replace(/\r$/, '') === h.fin) {
          trouve = true;
          break;
        }
        texte.push(l);
      }
      // introuvable : délimiteur absent, la fin de la commande devient le corps (R-GARDE-23).
      corps.push({ texte: texte.join('\n'), genre: h.genre, shell: h.shell, outil: h.outil, cible: h.cible, pos: h.pos, delimiteur: h.fin, introuvable: !trouve, cite: h.cite });
    }
  }
  // Ligne de commande jamais finie (chaîne non fermée) : corps vides, délimiteurs introuvables.
  for (const h of attente) corps.push({ texte: '', genre: h.genre, shell: h.shell, outil: h.outil, cible: h.cible, pos: h.pos, delimiteur: h.fin, introuvable: true, cite: h.cite });
  return { commande: garder.join('\n'), corps };
}

/**
 * Découpe une commande en segments (&&, ||, ;, |, &, retour à la ligne),
 * hors guillemets : `bash -c "a; b"` reste un seul segment. Chaque segment :
 * { texte (sans blancs autour), debut, fin (positions dans la commande),
 * avant (séparateur qui le précède : '|', '||', '&&', ';', '&', '\n' ou '') }.
 * Échappements (contrôle final, 2026-12-19) : en bash, `\` échappe le caractère
 * suivant, dans une chaîne "…" comme dehors ; en PowerShell, l'accent grave.
 * Sans eux, `echo "a\"b" ; touch ../x ; echo "c"` cachait `touch ../x` dans
 * une chaîne qui n'en est pas une.
 */
export function segmentsDetailles(commande, outil = 'Bash') {
  // Façade du lecteur (R-GARDE-20) : mêmes champs qu'avant, plus ceux de lireCommande.
  return lireCommande(commande, outil);
}

// ---------------------------------------------------------------------------
// Lecteur du shell (R-GARDE-20 à 23, plan-corrections-fable-2026-12-19)
// ---------------------------------------------------------------------------
//
// Pourquoi un lecteur : `mots` et `segmentsDetailles` découpaient avec des
// expressions régulières, et ne reconnaissaient un opérateur qu'en début de
// mot. `echo x>../t`, `git push>/dev/null`, `OUT=$(git push)` ou `>|`
// échappaient ainsi aux règles (F-01, F-05, M-07 de la revue Fable). Le
// lecteur parcourt le texte caractère par caractère, comme le shell : il
// reconnaît les opérateurs hors guillemets, collés ou non, et rend pour chaque
// segment ses mots, ses redirections et ses substitutions.

/** Opérateurs de redirection, du plus long au plus court, par shell. */
const OPS_BASH = ['&>>', '&>', '<<<', '<<-', '<<', '<>', '<&', '>>', '>|', '>&', '>', '<'];
const OPS_PS = ['>>', '>&', '>', '<'];
const OPS_CMD = ['>>', '>&', '<&', '>', '<'];

/** Mot qui, collé devant un opérateur, en est le descripteur (`2>`, `*>`, `{fd}>`). */
const DESCRIPTEUR = {
  Bash: /^(\d+|\{[A-Za-z_][A-Za-z0-9_]*\})$/,
  PowerShell: /^[1-6*]$/,
  Cmd: /^\d$/,
};

/** Genre de shell d'un outil : 'PowerShell', 'Cmd', ou 'Bash' (Bash, Monitor…). */
function genreShell(outil) {
  return outil === 'PowerShell' || outil === 'Cmd' ? outil : 'Bash';
}

/** Fin d'une chaîne entre apostrophes ouverte avant `i` (PowerShell : '' vaut une apostrophe) : indice de l'apostrophe fermante, ou -1. */
function finApostrophes(t, i, outil) {
  for (let k = i; k < t.length; k++) {
    if (t[k] !== "'") continue;
    if (outil === 'PowerShell' && t[k + 1] === "'") {
      k++;
      continue;
    }
    return k;
  }
  return -1;
}

/** Fin d'une substitution `…` (bash) ouverte avant `i` : indice de l'accent grave fermant, ou -1. */
function finAccent(t, i) {
  for (let k = i; k < t.length; k++) {
    if (t[k] === '\\') k++;
    else if (t[k] === '`') return k;
  }
  return -1;
}

/**
 * Fin d'une chaîne "…" ouverte avant `i` : indice du guillemet fermant, ou -1.
 * Les substitutions qu'elle contient (`$(…)`, `…` en bash) sont signalées à
 * `noter(sorte, debut, fin)` : elles s'exécutent malgré les guillemets.
 */
function finGuillemets(t, i, outil, noter) {
  const ps = outil === 'PowerShell';
  for (let k = i; k < t.length; k++) {
    const c = t[k];
    if ((ps && c === '`') || (!ps && c === '\\')) {
      k++;
      continue;
    }
    if (c === '"') {
      if (ps && t[k + 1] === '"') {
        k++;
        continue;
      }
      return k;
    }
    let f = null;
    if (c === '$' && t[k + 1] === '(') {
      f = finSubstitution(t, k + 2, outil);
      if (f !== -1) noter?.('$(', k + 2, f);
    } else if (!ps && c === '`') {
      f = finAccent(t, k + 1);
      if (f !== -1) noter?.('`', k + 1, f);
    } else if (!ps && c === '$' && t[k + 1] === '{') f = finAccolade(t, k + 2, outil, noter);
    if (f === -1) return -1;
    if (f !== null) k = f;
  }
  return -1;
}

/**
 * Fin d'un développement `${…}` ouvert avant `i` : indice de l'accolade
 * fermante, ou -1. Les substitutions qu'il contient (`${X:-$(cmd)}`) sont
 * signalées à `noter`. En PowerShell, `${nom}` n'est qu'un nom de variable.
 */
function finAccolade(t, i, outil, noter) {
  if (outil === 'PowerShell') return t.indexOf('}', i);
  let prof = 0;
  for (let k = i; k < t.length; k++) {
    const c = t[k];
    let f = null;
    if (c === '\\') k++;
    else if (c === "'") f = finApostrophes(t, k + 1, outil);
    else if (c === '"') f = finGuillemets(t, k + 1, outil, noter);
    else if (c === '`') {
      f = finAccent(t, k + 1);
      if (f !== -1) noter?.('`', k + 1, f);
    } else if (c === '$' && t[k + 1] === '(') {
      f = finSubstitution(t, k + 2, outil);
      if (f !== -1) noter?.('$(', k + 2, f);
    } else if (c === '{') prof++;
    else if (c === '}') {
      if (prof === 0) return k;
      prof--;
    }
    if (f === -1) return -1;
    if (f !== null) k = f;
  }
  return -1;
}

/**
 * Fin d'une substitution `$(…)`, `<(…)`, `>(…)` (ou d'une expression `(…)` de
 * PowerShell) dont le contenu commence à `i` : indice de la parenthèse
 * fermante, ou -1. Guillemets, substitutions imbriquées et commentaires du
 * contenu sont sautés ; le contenu sera lu à part, comme une commande.
 */
function finSubstitution(t, i, outil) {
  const ps = outil === 'PowerShell';
  let prof = 0;
  for (let k = i; k < t.length; k++) {
    const c = t[k];
    if ((ps && c === '`') || (!ps && c === '\\')) {
      k++;
      continue;
    }
    let f = null;
    if (c === "'") f = finApostrophes(t, k + 1, outil);
    else if (c === '"') f = finGuillemets(t, k + 1, outil);
    else if (!ps && c === '`') f = finAccent(t, k + 1);
    else if (c === '#' && (k === i || /\s/.test(t[k - 1]))) {
      const nl = t.indexOf('\n', k);
      if (nl === -1) return -1;
      k = nl;
      continue;
    } else if (c === '(') prof++;
    else if (c === ')') {
      if (prof === 0) return k;
      prof--;
    }
    if (f === -1) return -1;
    if (f !== null) k = f;
  }
  return -1;
}

/** Texte d'un mot PowerShell qui finit par un nom de méthode (`.Replace`, `::Combine`) : la parenthèse qui suit est un appel. */
const APPEL_METHODE = /(?:\.|::)[A-Za-z_][A-Za-z0-9_]*$/;

/**
 * Fin d'un bloc PowerShell `{ … }` dont le contenu commence à `i` : indice de
 * l'accolade fermante, ou -1. Chaînes ('…', "…", @'…'@, @"…"@), accent grave
 * d'échappement, commentaires (`# …`, `<# … #>`) et blocs imbriqués sont sautés.
 */
function finBloc(t, i) {
  let prof = 0;
  for (let k = i; k < t.length; k++) {
    const c = t[k];
    let f = null;
    if (c === '`') {
      k++;
      continue;
    }
    if (c === '@' && (t[k + 1] === '"' || t[k + 1] === "'") && /^\r?\n/.test(t.slice(k + 2, k + 4))) {
      const fin = t.indexOf(`\n${t[k + 1]}@`, k + 2);
      if (fin === -1) return -1;
      k = fin + 2;
      continue;
    }
    if (c === '<' && t[k + 1] === '#') {
      const fin = t.indexOf('#>', k + 2);
      if (fin === -1) return -1;
      k = fin + 1;
      continue;
    }
    if (c === '#' && (k === i || /[\s;{]/.test(t[k - 1]))) {
      const nl = t.indexOf('\n', k);
      if (nl === -1) return -1;
      k = nl;
      continue;
    }
    if (c === "'") f = finApostrophes(t, k + 1, 'PowerShell');
    else if (c === '"') f = finGuillemets(t, k + 1, 'PowerShell');
    else if (c === '{') prof++;
    else if (c === '}') {
      if (prof === 0) return k;
      prof--;
    }
    if (f === -1) return -1;
    if (f !== null) k = f;
  }
  return -1;
}

/**
 * Signale à `noter` chaque substitution (`$(…)`, `…`, `<(…)`, `>(…)`, et
 * celles des chaînes "…" et des `${…}`) placée entre `debut` et `fin` (bash),
 * au premier niveau : le contenu d'une substitution est relu à part, comme
 * une commande, et ses propres substitutions avec lui. Sert au contenu d'un
 * tableau `a=( … )`, lu comme un seul mot (G-02 de la revue du lot A).
 */
function noterSubstitutionsDe(t, debut, fin, outil, noter) {
  for (let k = debut; k < fin; k++) {
    const c = t[k];
    const d = t[k + 1];
    let f = null;
    if (c === '\\') {
      k++;
      continue;
    }
    if (c === '#' && (k === debut || /\s/.test(t[k - 1]))) {
      const nl = t.indexOf('\n', k);
      if (nl === -1 || nl >= fin) return;
      k = nl;
      continue;
    }
    if (c === "'") f = finApostrophes(t, k + 1, outil);
    else if (c === '$' && d === "'") {
      f = -1;
      for (let j = k + 2; j < fin; j++) {
        if (t[j] === '\\') j++;
        else if (t[j] === "'") {
          f = j;
          break;
        }
      }
    } else if (c === '"') f = finGuillemets(t, k + 1, outil, noter);
    else if (c === '`') {
      f = finAccent(t, k + 1);
      if (f !== -1) noter('`', k + 1, f);
    } else if (c === '$' && d === '{') f = finAccolade(t, k + 2, outil, noter);
    else if ((c === '$' || c === '<' || c === '>') && d === '(') {
      f = finSubstitution(t, k + 2, outil);
      if (f !== -1) noter(c === '$' ? '$(' : `${c}(`, k + 2, f);
    }
    if (f === -1) return;
    if (f !== null) k = f;
  }
}

/** Opérateur de redirection qui commence à `i`, ou null (`<(` et `>(` de bash sont des substitutions). */
function operateurA(t, i, genre, dansCrochets) {
  const c = t[i];
  if (c !== '<' && c !== '>' && c !== '&') return null;
  if (genre === 'Bash' && (c === '<' || c === '>') && (t[i + 1] === '(' || dansCrochets)) return null;
  const liste = genre === 'PowerShell' ? OPS_PS : genre === 'Cmd' ? OPS_CMD : OPS_BASH;
  return liste.find((o) => t.startsWith(o, i)) || null;
}

/** Séparateur de commandes qui commence à `i` : { s (forme rendue dans `avant`), l (longueur) }, ou null. */
/**
 * Commande interne de cmd collée à son argument (N-07, essayé le 2026-12-21 avec cmd.exe) :
 * `cd..`, `cd\`, `cd/`, `chdir..`, `pushd..`, `cd;..`, `type..\x`, `type,..\x`, `copy..\x y`,
 * `dir..` agissent comme avec un blanc. Sont aussi coupés « + ( [ : " » (cmd y coupe le
 * verbe ; l'argument garde ce caractère). `rem`, `if`, `for` et `goto` ne sont pas
 * coupés : leur ligne se lit autrement.
 */
const INTERNE_COLLE = /^(cd|chdir|pushd|popd|type|copy|dir|del|erase|md|mkdir|rd|rmdir|ren|rename|move|mklink|echo|set|start|call|assoc|ftype|path|prompt|title|color|cls|ver|vol|verify|date|time|exit|setlocal|endlocal|shift|pause|break)(?=[.\\/,=+(\[:"])/i;

function separateurA(t, i, genre) {
  const c = t[i];
  const d = t[i + 1];
  if (c === '&' && d === '&') return { s: '&&', l: 2 };
  if (c === '|' && d === '|') return { s: '||', l: 2 };
  // `|&` (bash) : tube de la sortie et des erreurs ; `;;` et `;&` : fins de cas d'un `case`.
  if (c === '|') return { s: '|', l: genre === 'Bash' && d === '&' ? 2 : 1 };
  // `&` seul : tâche de fond (bash, cmd) ; en PowerShell, opérateur d'appel, coupé comme avant.
  if (c === '&') return { s: '&', l: 1 };
  if (c === ';') return { s: ';', l: genre === 'Bash' && (d === ';' || d === '&') ? 2 : 1 };
  return null;
}

/**
 * Position qui suit une partie citée ou calculée d'un mot bash commençant à
 * `k` (`\x`, '…', $'…', "…", $(…), ${…}, `…`, <(…), >(…)), ou -1 si `k` n'en
 * ouvre pas. Non fermée : la fin du mot.
 */
function apresCiteBash(s, k) {
  const c = s[k];
  const d = s[k + 1];
  const n = s.length;
  const apres = (f) => (f === -1 ? n : f + 1);
  if (c === '\\') return Math.min(k + 2, n);
  if (c === "'") return apres(finApostrophes(s, k + 1, 'Bash'));
  if (c === '$' && d === "'") {
    for (let j = k + 2; j < n; j++) {
      if (s[j] === '\\') j++;
      else if (s[j] === "'") return j + 1;
    }
    return n;
  }
  if (c === '"') return apres(finGuillemets(s, k + 1, 'Bash'));
  if (c === '$' && d === '"') return apres(finGuillemets(s, k + 2, 'Bash'));
  if (c === '$' && d === '(') return apres(finSubstitution(s, k + 2, 'Bash'));
  if ((c === '<' || c === '>') && d === '(') return apres(finSubstitution(s, k + 2, 'Bash'));
  if (c === '$' && d === '{') return apres(finAccolade(s, k + 2, 'Bash'));
  if (c === '`') return apres(finAccent(s, k + 1));
  return -1;
}

/** Affectation de bash (`x=…`, `a[i]=…`, `x+=…`), telle que lue (texte du mot). */
export const AFFECTATION_BASH = /^[A-Za-z_][A-Za-z0-9_]*(\[[^\]]*\])?\+?=/;

/** Plus grand nombre de mots qu'un mot peut produire par ses accolades : au-delà, lecture incertaine. */
const MAX_ACCOLADES = 512;

/**
 * Suite `{x..y[..pas]}` de bash (nombres, éventuellement complétés de zéros, ou
 * lettres) : liste de ses termes, ou null si `interieur` n'en est pas une.
 */
function suiteAccolades(interieur) {
  let r = /^([-+]?\d+)\.\.([-+]?\d+)(?:\.\.([-+]?\d+))?$/.exec(interieur);
  const pasDe = (p, a, b) => {
    const x = Math.abs(Number(p || 1)) || 1;
    return a <= b ? x : -x;
  };
  if (r) {
    const a = Number(r[1]);
    const b = Number(r[2]);
    const pas = pasDe(r[3], a, b);
    if (Math.abs((b - a) / pas) > MAX_ACCOLADES) return { trop: true };
    const zeros = /^[-+]?0\d/.test(r[1]) || /^[-+]?0\d/.test(r[2]);
    const largeur = Math.max(r[1].replace('+', '').length, r[2].replace('+', '').length);
    const res = [];
    for (let x = a; pas > 0 ? x <= b : x >= b; x += pas) {
      const t = String(Math.abs(x));
      res.push((x < 0 ? '-' : '') + (zeros ? t.padStart(largeur - (x < 0 ? 1 : 0), '0') : t));
    }
    return res;
  }
  r = /^([A-Za-z])\.\.([A-Za-z])(?:\.\.([-+]?\d+))?$/.exec(interieur);
  if (!r) return null;
  const a = r[1].charCodeAt(0);
  const b = r[2].charCodeAt(0);
  const pas = pasDe(r[3], a, b);
  const res = [];
  for (let x = a; pas > 0 ? x <= b : x >= b; x += pas) res.push(String.fromCharCode(x));
  return res;
}

/**
 * Première accolade développable d'un mot bash à partir de `depuis` :
 * { debut, fin, termes } (debut : position de « { », fin : celle de « } »),
 * ou null. Hors guillemets et substitutions, pas `${` ; une liste `{a,b}`
 * (virgules de premier niveau, hors guillemets) ou une suite `{1..3}`, `{a..e}`.
 */
function accoladeDeveloppable(s, depuis) {
  for (let k = depuis; k < s.length; k++) {
    const a = apresCiteBash(s, k);
    if (a !== -1) {
      k = a - 1;
      continue;
    }
    if (s[k] !== '{') continue;
    let prof = 0;
    const virgules = [];
    let fin = -1;
    for (let j = k + 1; j < s.length; j++) {
      const b = apresCiteBash(s, j);
      if (b !== -1) {
        j = b - 1;
        continue;
      }
      if (s[j] === '{') prof++;
      else if (s[j] === '}') {
        if (prof === 0) {
          fin = j;
          break;
        }
        prof--;
      } else if (s[j] === ',' && prof === 0) virgules.push(j);
    }
    if (fin === -1) continue;
    if (virgules.length) {
      const bornes = [k, ...virgules, fin];
      return { debut: k, fin, termes: bornes.slice(0, -1).map((x, i) => s.slice(x + 1, bornes[i + 1])) };
    }
    const suite = suiteAccolades(s.slice(k + 1, fin));
    if (suite) return { debut: k, fin, termes: suite };
  }
  return null;
}

/**
 * Développement des accolades de bash (manuel de bash, « Brace Expansion »)
 * sur un mot tel qu'écrit : `{git,push}` donne deux mots, `--har{d,}` donne
 * `--hard` et `--har`, `{..,.}/x` donne `../x` et `./x`, `{1..3}` donne 1 2 3.
 * Les parties citées et les substitutions sont recopiées telles quelles. Rend
 * la liste des mots écrits produits, null si le mot n'a pas d'accolade
 * développable, ou { trop: true } au-delà de MAX_ACCOLADES mots.
 * Pourquoi : `{git,push,-q,origin,dev}` lançait git push sans qu'aucune règle
 * le voie (N-03 de la revue du lot B).
 */
export function accoladesBash(brut) {
  if (!brut.includes('{')) return null;
  const res = [];
  const developper = (s, depuis) => {
    const a = accoladeDeveloppable(s, depuis);
    if (!a) {
      res.push(s);
      return res.length <= MAX_ACCOLADES;
    }
    if (a.termes.trop) return false;
    const avant = s.slice(0, a.debut);
    const apres = s.slice(a.fin + 1);
    for (const t of a.termes) {
      if (!developper(avant + t + apres, a.debut)) return false;
    }
    return true;
  };
  if (!developper(brut, 0)) return { trop: true };
  return res.length === 1 && res[0] === brut ? null : res;
}

/**
 * Le mot bash tel qu'écrit porte-t-il un joker hors guillemets (`*`, `?`,
 * `[…]` fermé) ? Bash le remplace par les noms de fichiers qui lui
 * correspondent : le texte lu n'est alors pas celui que reçoit le programme.
 */
export function jokerBash(brut) {
  const s = String(brut ?? '');
  for (let k = 0; k < s.length; k++) {
    const a = apresCiteBash(s, k);
    if (a !== -1) {
      k = a - 1;
      continue;
    }
    // Paramètres spéciaux ($?, $*, $@…) : pas des jokers.
    if (s[k] === '$' && /[?*@#$!0-9-]/.test(s[k + 1] || '')) {
      k++;
      continue;
    }
    if (s[k] === '*' || s[k] === '?') return true;
    if (s[k] === '[' && s.indexOf(']', k + 2) !== -1) return true;
  }
  return false;
}

/**
 * Texte d'un mot tel que le shell le passe au programme (R-GARDE-20) :
 *   - bash : comme bash le lit (texteBash) : guillemets retirés, barre oblique
 *     inverse retirée hors guillemets (`g\it` est `git`, `--ha\rd` est
 *     `--hard`, G-01 de la revue du lot A), `$'…'` décodé (G-08 d) ;
 *   - PowerShell : guillemets et accents graves retirés (`` g`it `` est `git`) ;
 *   - cmd : seul « " » est retiré (« ^ » est refusé à part, echappementCmd).
 * Toutes les règles (verbe, options, chemins) lisent ce texte : le lire ici,
 * une seule fois, évite qu'une règle voie un autre mot que le programme.
 */
export function texteDeMot(brut, genre) {
  if (genre === 'Cmd') return brut.replace(/"/g, '');
  if (genre === 'Bash') return texteBash(brut);
  return brut.replace(/["'`]/g, '');
}

/**
 * Texte d'un mot bash tel que bash le passe au programme (retrait des
 * guillemets et des barres obliques inverses, manuel de bash, « Quoting ») :
 *   - hors guillemets, `\x` vaut `x`, et `\` suivi d'un retour à la ligne disparaît ;
 *   - entre apostrophes, tout est littéral ;
 *   - entre guillemets, `\` ne disparaît que devant `$`, `` ` ``, `"`, `\` ou un
 *     retour à la ligne (`"a\b"` garde sa barre : chemins Windows cités) ;
 *   - `$'…'` : échappements ANSI-C décodés (decoderAnsiC) ; `$"…"` : comme "…" ;
 *   - substitutions `$(…)`, `<(…)`, `>(…)`, `` `…` `` et développements `${…}`
 *     gardés comme avant (guillemets et accents graves retirés, barres
 *     gardées) : leur contenu est lu à part, comme une commande (R-GARDE-21),
 *     et les règles qui les calculent repartent du mot tel qu'écrit (`brut`).
 * Le reste (`$X`, jokers, `~`) est laissé tel quel pour developper et situer.
 */
function texteBash(brut, accents = false) {
  const n = brut.length;
  let r = '';
  // Substitution ou développement copié comme le faisait l'ancienne lecture. `accents` : une
  // substitution `…` est rendue `$(…)` (voir texteBashAccents).
  const copier = (debut, fin) => {
    if (accents && brut[debut] === '`') {
      r += `$(${brut.slice(debut + 1, brut[fin - 1] === '`' ? fin - 1 : fin)})`;
      return;
    }
    r += brut.slice(debut, fin).replace(/\\\r?\n/g, '').replace(/["'`]/g, '');
  };
  // Substitution ou développement qui commence à `i` : position qui suit sa fin, ou -1
  // (entre guillemets, `<(` et `>(` ne sont que du texte).
  const sauter = (i, guillemets = false) => {
    const c = brut[i];
    const d = brut[i + 1];
    let f = -1;
    if (c === '$' && d === '(') f = finSubstitution(brut, i + 2, 'Bash');
    else if (!guillemets && (c === '<' || c === '>') && d === '(') f = finSubstitution(brut, i + 2, 'Bash');
    else if (c === '$' && d === '{') f = finAccolade(brut, i + 2, 'Bash');
    else if (c === '`') f = finAccent(brut, i + 1);
    else return -1;
    return f === -1 ? n : f + 1;
  };
  for (let i = 0; i < n; ) {
    const c = brut[i];
    const d = brut[i + 1];
    if (c === '\\') {
      if (d === '\n') i += 2;
      else if (d === '\r' && brut[i + 2] === '\n') i += 3;
      else {
        r += i + 1 < n ? d : c;
        i += 2;
      }
      continue;
    }
    if (c === "'") {
      const f = brut.indexOf("'", i + 1);
      r += brut.slice(i + 1, f === -1 ? n : f);
      i = f === -1 ? n : f + 1;
      continue;
    }
    if (c === '$' && d === "'") {
      const { texte, fin } = decoderAnsiC(brut, i + 2);
      r += texte;
      i = fin;
      continue;
    }
    if (c === '"' || (c === '$' && d === '"')) {
      let k = c === '"' ? i + 1 : i + 2;
      while (k < n && brut[k] !== '"') {
        const e = brut[k];
        const s = sauter(k, true);
        if (s !== -1) {
          copier(k, s);
          k = s;
        } else if (e === '\\' && k + 1 < n && '$`"\\\n'.includes(brut[k + 1])) {
          if (brut[k + 1] !== '\n') r += brut[k + 1];
          k += 2;
        } else if (e === '\\' && brut[k + 1] === '\r' && brut[k + 2] === '\n') k += 3;
        else {
          r += e;
          k++;
        }
      }
      i = k + 1;
      continue;
    }
    const s = sauter(i);
    if (s !== -1) {
      copier(i, s);
      i = s;
      continue;
    }
    r += c;
    i++;
  }
  return r;
}

/**
 * Texte d'un mot bash comme texteBash, mais où chaque substitution `…` est
 * rendue `$(…)` au lieu de perdre ses accents graves. Pour lire la chaîne d'un
 * shell imbriqué (`bash -c "`cat s.sh`"`, `eval`) : sa sortie devient la
 * commande, ce que la règle du verbe calculé (R-GARDE-35) doit voir (N-04).
 */
export function texteBashAccents(brut) {
  return texteBash(String(brut ?? ''), true);
}

/**
 * Le mot bash tel qu'écrit développe-t-il une variable hors guillemets
 * (`$x`, `${x}`, `$1`, `$@`) ? Après un changement de IFS, sa valeur est
 * découpée selon le nouveau séparateur (N-04 : `IFS=,; x=git,stash; $x`).
 */
export function variableHorsGuillemets(brut) {
  const s = String(brut ?? '');
  for (let k = 0; k < s.length; k++) {
    if (s[k] === '$' && /[A-Za-z_{@*0-9]/.test(s[k + 1] || '')) return true;
    const a = apresCiteBash(s, k);
    if (a !== -1) k = a - 1;
  }
  return false;
}

/**
 * Décode le contenu d'une chaîne `$'…'` de bash qui commence à `i` (après
 * `$'`) : { texte, fin } (fin : position qui suit l'apostrophe fermante).
 * Échappements de bash : `\a \b \e \E \f \n \r \t \v \\ \' \" \?`, octal
 * `\nnn`, `\xHH`, `\uHHHH`, `\UHHHHHHHH`, `\cx`. Les octets (octal, `\x`) sont
 * assemblés puis lus en UTF-8 (`$'\302\240'` est une espace insécable) ;
 * bash coupe la chaîne au premier octet nul. Pourquoi : `cat $'\x2e\x2e/x'`
 * lit `../x` (G-08 d de la revue du lot A).
 */
function decoderAnsiC(t, i) {
  const octets = [];
  const texte = (x) => octets.push(...Buffer.from(x, 'utf8'));
  const SIMPLES = { a: 7, b: 8, e: 27, E: 27, f: 12, n: 10, r: 13, t: 9, v: 11, '\\': 92, "'": 39, '"': 34, '?': 63 };
  let k = i;
  for (; k < t.length && t[k] !== "'"; k++) {
    if (t[k] !== '\\' || k + 1 >= t.length) {
      texte(t[k]);
      continue;
    }
    const e = t[k + 1];
    let m;
    if (e in SIMPLES) {
      octets.push(SIMPLES[e]);
      k++;
    } else if ((m = /^[0-7]{1,3}/.exec(t.slice(k + 1, k + 4)))) {
      octets.push(parseInt(m[0], 8) & 0xff);
      k += m[0].length;
    } else if (e === 'x' && (m = /^[0-9A-Fa-f]{1,2}/.exec(t.slice(k + 2, k + 4)))) {
      octets.push(parseInt(m[0], 16));
      k += 1 + m[0].length;
    } else if ((e === 'u' || e === 'U') && (m = new RegExp(`^[0-9A-Fa-f]{1,${e === 'u' ? 4 : 8}}`).exec(t.slice(k + 2, k + 10)))) {
      const point = parseInt(m[0], 16);
      texte(point <= 0x10ffff ? String.fromCodePoint(point) : '');
      k += 1 + m[0].length;
    } else if (e === 'c' && k + 2 < t.length && t[k + 2] !== "'") {
      octets.push(t.charCodeAt(k + 2) & 0x1f);
      k += 2;
    } else {
      // Échappement inconnu : bash garde la barre et le caractère.
      texte('\\');
    }
  }
  const nul = octets.indexOf(0);
  return { texte: Buffer.from(nul === -1 ? octets : octets.slice(0, nul)).toString('utf8'), fin: k < t.length ? k + 1 : t.length };
}

/**
 * Lecteur unique du shell (R-GARDE-20). Lit `texte` comme le shell de `outil`
 * ('Bash', 'PowerShell' ou 'Cmd' : .bat, cmd /c, chaîne de lancer sous
 * Windows) et rend un tableau de segments (commandes séparées par `;`, `&&`,
 * `||`, `|`, `&` ou un retour à la ligne, et bornées par les parenthèses d'un
 * sous-shell). Chaque segment :
 *   - texte, debut, fin, avant : comme segmentsDetailles (fin : position du
 *     séparateur qui le termine) ;
 *   - groupe : numéros des sous-shells `( … )` qui l'englobent (R-GARDE-22) ;
 *   - mots : [{ texte, cite, brut, debut, fin }], redirections exclues ;
 *   - redirections : [{ fd, op, cible, citee, brut, debut, fin }] (debut, fin :
 *     position du mot cible) : `op` tel qu'écrit, sans
 *     le descripteur (`>`, `>>`, `>|`, `&>`, `&>>`, `>&`, `<`, `<>`, `<&`,
 *     `<<`, `<<-`, `<<<`) ; `fd` : descripteur écrit ('2', '*', '{fd}') ou null ;
 *     `cible` : le mot qui suit, guillemets retirés ;
 *   - substitutions : [{ texte, sorte, debut }] : contenu de chaque `$(…)`,
 *     `…`, `<(…)`, `>(…)` (bash), `$(…)`, `@(…)`, `(…)`, bloc `{…}`
 *     (PowerShell), où qu'il soit (argument, affectation, chaîne "…", cible,
 *     collé à un mot) ; sorte : '$(', '`', '<(', '>(', '@(', '(' ou '{'. Leur
 *     contenu n'est pas découpé ici : il se lit à son tour comme une commande
 *     (R-GARDE-21) ;
 *   - elements : mots et redirections dans l'ordre du texte (pour les façades).
 * Le tableau porte `incertitudes` : ce que le lecteur n'a pas pu lire avec
 * certitude (guillemet ou substitution non fermés, R-GARDE-23). En cmd, un
 * guillemet non fermé court jusqu'à la fin, comme cmd.exe le lit : pas
 * d'incertitude.
 */
export function lireCommande(texte, outil = 'Bash') {
  const t = String(texte ?? '');
  const n = t.length;
  const genre = genreShell(outil);
  const ps = genre === 'PowerShell';
  const cmd = genre === 'Cmd';
  const bash = genre === 'Bash';
  const segs = [];
  const incertitudes = [];
  const groupes = [];
  let numero = 0;
  let avant = '';
  let contenu = false; // du texte depuis le dernier séparateur
  let seg = null;
  let mot = null;
  let attente = null; // redirection qui attend sa cible
  let dansCrochets = false; // [[ … ]] de bash : < et > y comparent

  const incertain = (raison) => {
    if (!incertitudes.includes(raison)) incertitudes.push(raison);
  };
  const ouvrirSegment = (i) => {
    if (!seg) seg = { texte: '', debut: i, fin: i, avant, groupe: groupes.slice(), mots: [], redirections: [], substitutions: [], elements: [] };
    contenu = true;
  };
  const noter = (sorte, debut, fin) => seg.substitutions.push({ texte: t.slice(debut, fin), sorte, debut });
  const pousserRedirection = (r) => {
    seg.redirections.push(r);
    seg.elements.push({ redirection: r });
  };
  const finirMot = (i) => {
    if (!mot) return;
    const brut = t.slice(mot.debut, i);
    const w = { texte: texteDeMot(brut, genre), cite: cmd ? brut.startsWith('"') : /^["']/.test(brut), brut, debut: mot.debut, fin: i };
    mot = null;
    if (attente) {
      pousserRedirection({ fd: attente.fd, op: attente.op, cible: w.texte, citee: w.cite, brut, debut: w.debut, fin: w.fin });
      attente = null;
      return;
    }
    // cmd (N-07) : une commande interne collée à son argument (`cd..`, `cd\`, `chdir..`,
    // `pushd..`, `type..\x`, `copy,..\x y`) est lue comme cmd.exe la lit : le verbe, puis
    // l'argument (« , » et « = » de tête retirés, « . », « \ », « / » gardés).
    if (cmd && !seg.mots.length) {
      const colle = INTERNE_COLLE.exec(brut);
      if (colle) {
        const verbe = { texte: colle[1], cite: false, brut: colle[1], debut: w.debut, fin: w.debut + colle[1].length };
        seg.mots.push(verbe);
        seg.elements.push({ mot: verbe });
        const saut = /^[,=]*/.exec(brut.slice(colle[1].length))[0].length;
        const reste = brut.slice(colle[1].length + saut);
        if (reste) {
          const arg = { texte: texteDeMot(reste, genre), cite: reste.startsWith('"'), brut: reste, debut: verbe.fin + saut, fin: w.fin };
          seg.mots.push(arg);
          seg.elements.push({ mot: arg });
        }
        return;
      }
    }
    if (bash && w.texte === '[[' && !seg.mots.length) dansCrochets = true;
    if (bash && w.texte === ']]') dansCrochets = false;
    // Accolades (N-03) : bash développe `{a,b}` et `{1..3}` avant tout, sauf dans [[ ]], (( )) et
    // les affectations placées avant la commande (`x={a,b}` garde ses accolades).
    const affectationEnTete = AFFECTATION_BASH.test(w.texte) && seg.mots.every((x) => AFFECTATION_BASH.test(x.texte));
    const liste = bash && !dansCrochets && !brut.startsWith('((') && !affectationEnTete ? accoladesBash(brut) : null;
    if (liste?.trop) incertain(`accolades qui produisent plus de ${MAX_ACCOLADES} mots`);
    const produits = liste && !liste.trop ? liste.filter((b) => b !== '').map((b) => ({ texte: texteDeMot(b, genre), cite: /^["']/.test(b), brut: b, debut: w.debut, fin: w.fin, accolades: brut })) : [w];
    for (const x of produits) {
      seg.mots.push(x);
      seg.elements.push({ mot: x });
    }
  };
  const finirSegment = (fin) => {
    finirMot(fin);
    if (attente) {
      pousserRedirection({ fd: attente.fd, op: attente.op, cible: '', citee: false, brut: '' });
      attente = null;
    }
    dansCrochets = false;
    if (!seg) return;
    seg.fin = fin;
    seg.texte = t.slice(seg.debut, fin).trim();
    segs.push(seg);
    seg = null;
  };
  // Un séparateur après un segment vide (« a |\n b ») garde le plus fort.
  const separer = (i, s, l) => {
    finirSegment(i);
    avant = contenu || !avant || avant === '\n' ? s : avant;
    contenu = false;
    return i + l;
  };
  // Substitution dont le contenu commence à `debut` ; rend la position qui suit sa fin.
  const substitution = (sorte, debut) => {
    const f = finSubstitution(t, debut, genre);
    if (f === -1) {
      incertain('substitution non fermée');
      return n;
    }
    noter(sorte, debut, f);
    return f + 1;
  };
  const finLigne = (i) => (t[i + 1] === '\n' ? 2 : t[i + 1] === '\r' && t[i + 2] === '\n' ? 3 : 0);

  let i = 0;
  while (i < n) {
    const c = t[i];
    const suivant = t[i + 1];
    // Continuations de ligne : bash les retire (le mot continue) ; PowerShell et cmd les lisent comme un blanc.
    if (bash && c === '\\' && finLigne(i)) {
      i += finLigne(i);
      continue;
    }
    if (((ps && c === '`') || (cmd && c === '^')) && finLigne(i)) {
      finirMot(i);
      i += finLigne(i);
      continue;
    }
    if (c === ' ' || c === '\t') {
      finirMot(i);
      i++;
      continue;
    }
    // cmd (N-07) : en tête de commande, « @ » (pas d'écho), « , » et « = » valent un blanc
    // pour cmd.exe (`@git push`, `,git stash`, `=git stash`, `@ cd..`) ; « ; » sépare déjà.
    if (cmd && !mot && !attente && !seg?.mots.length && (c === '@' || c === ',' || c === '=')) {
      i++;
      continue;
    }
    if (c === '\n' || c === '\r') {
      i = separer(i, '\n', c === '\r' && suivant === '\n' ? 2 : 1);
      continue;
    }
    // Commentaire (bash, PowerShell) : jusqu'à la fin de la ligne.
    if (!mot && !cmd && c === '#') {
      const nl = t.indexOf('\n', i);
      i = nl === -1 ? n : nl;
      continue;
    }
    const op = operateurA(t, i, genre, dansCrochets);
    if (op) {
      let fd = null;
      if (mot) {
        const avantOp = t.slice(mot.debut, i);
        if (DESCRIPTEUR[genre].test(avantOp)) {
          fd = avantOp;
          mot = null;
        } else finirMot(i);
      }
      ouvrirSegment(i);
      if (attente) pousserRedirection({ fd: attente.fd, op: attente.op, cible: '', citee: false, brut: '' });
      attente = { fd, op };
      i += op.length;
      continue;
    }
    const sep = separateurA(t, i, genre);
    if (sep) {
      i = separer(i, sep.s, sep.l);
      continue;
    }
    // Sous-shell ( … ) de bash, bloc ( … ) de cmd ; (( calcul )) de bash : un seul mot.
    if (c === '(' && !mot && !ps) {
      if (bash && suivant === '(') {
        ouvrirSegment(i);
        mot = { debut: i };
        const f = finSubstitution(t, i + 1, genre);
        i = f === -1 ? n : f + 1;
        continue;
      }
      finirSegment(i);
      groupes.push(++numero);
      contenu = true;
      i++;
      continue;
    }
    if (c === ')' && !ps && groupes.length) {
      finirSegment(i);
      groupes.pop();
      contenu = true;
      i++;
      continue;
    }
    if (!mot) {
      ouvrirSegment(i);
      mot = { debut: i };
    }
    if (bash) {
      if (c === '\\') {
        i += 2;
        continue;
      }
      if (c === "'" || c === '"' || (c === '$' && suivant === "'")) {
        // '…' sans échappement ; "…" avec ses substitutions ; $'…' avec échappements.
        let f;
        if (c === '"') f = finGuillemets(t, i + 1, genre, noter);
        else if (c === "'") f = finApostrophes(t, i + 1, genre);
        else {
          f = -1;
          for (let k = i + 2; k < n; k++) {
            if (t[k] === '\\') k++;
            else if (t[k] === "'") {
              f = k;
              break;
            }
          }
        }
        if (f === -1) {
          incertain('guillemet non fermé');
          i = n;
        } else i = f + 1;
        continue;
      }
      if (c === '`') {
        const f = finAccent(t, i + 1);
        if (f === -1) {
          incertain('substitution non fermée');
          i = n;
        } else {
          noter('`', i + 1, f);
          i = f + 1;
        }
        continue;
      }
      if (c === '$' && suivant === '(') {
        i = substitution('$(', i + 2);
        continue;
      }
      if (c === '$' && suivant === '{') {
        const f = finAccolade(t, i + 2, genre, noter);
        if (f === -1) {
          incertain('accolade ${ non fermée');
          i = n;
        } else i = f + 1;
        continue;
      }
      if ((c === '<' || c === '>') && suivant === '(') {
        i = substitution(`${c}(`, i + 2);
        continue;
      }
      // Tableau a=( … ), a+=( … ) (aussi derrière declare, local, export, readonly) : un seul
      // mot, mais les substitutions qu'il contient s'exécutent : elles sont notées comme les
      // autres (G-02 de la revue du lot A : `A=( $(git push) )` n'était plus examiné).
      if (c === '=' && suivant === '(') {
        const f = finSubstitution(t, i + 2, genre);
        if (f === -1) {
          incertain('substitution non fermée');
          i = n;
          continue;
        }
        noterSubstitutionsDe(t, i + 2, f, genre, noter);
        i = f + 1;
        continue;
      }
    } else if (ps) {
      if (c === '`') {
        i += 2;
        continue;
      }
      // Chaîne multiligne @" … "@ (ses $(…) s'exécutent) ou @' … '@.
      if (c === '@' && (suivant === '"' || suivant === "'") && /^\r?\n/.test(t.slice(i + 2, i + 4))) {
        const fin = t.slice(i + 2).search(new RegExp(`\\n${suivant}@`));
        const f = fin === -1 ? -1 : i + 2 + fin + 1;
        if (f === -1) {
          incertain('guillemet non fermé');
          i = n;
          continue;
        }
        if (suivant === '"') {
          for (let k = i + 2; k < f; k++) {
            if (t[k] === '`') k++;
            else if (t[k] === '$' && t[k + 1] === '(') {
              const g = finSubstitution(t, k + 2, genre);
              if (g === -1 || g > f) break;
              noter('$(', k + 2, g);
              k = g;
            }
          }
        }
        i = f + 2;
        continue;
      }
      if (c === "'" || c === '"') {
        const f = c === '"' ? finGuillemets(t, i + 1, genre, noter) : finApostrophes(t, i + 1, genre);
        if (f === -1) {
          incertain('guillemet non fermé');
          i = n;
        } else i = f + 1;
        continue;
      }
      if (c === '$' && suivant === '(') {
        i = substitution('$(', i + 2);
        continue;
      }
      // @( … ) et ( … ) : expressions évaluées comme des commandes, où qu'elles soient dans
      // le mot (`[void](…)`, `,(…)`, `$a=(…)`, `if(…)`, G-04 de la revue du lot A), sauf
      // la parenthèse d'un appel de méthode (`[IO.File]::X('a')`, `$s.Replace('a','b')`),
      // dont les arguments restent lus caractère par caractère.
      if (c === '@' && suivant === '(') {
        i = substitution('@(', i + 2);
        continue;
      }
      if (c === '(' && !APPEL_METHODE.test(t.slice(mot.debut, i))) {
        i = substitution('(', i + 1);
        continue;
      }
      if (c === '$' && suivant === '{') {
        const f = t.indexOf('}', i + 2);
        i = f === -1 ? n : f + 1;
        continue;
      }
      // Bloc { … } (`&{…}`, `.{…}`, `%{…}`, `ForEach-Object {…}`, `if(…){…}`, `try{…}`,
      // G-04) : son contenu est lu comme une commande (sorte '{'), qu'il soit lancé ou
      // non. Une table `@{ … }` n'est pas un bloc : lue comme avant, ses ( … ) et { … }
      // compris.
      if (c === '{' && t[i - 1] !== '@') {
        const f = finBloc(t, i + 1);
        if (f === -1) {
          incertain('accolade { non fermée');
          i = n;
          continue;
        }
        noter('{', i + 1, f);
        i = f + 1;
        continue;
      }
    } else {
      // cmd : « ^ » échappe le caractère suivant ; un guillemet non fermé court jusqu'à la fin.
      if (c === '^') {
        i += 2;
        continue;
      }
      if (c === '"') {
        const f = t.indexOf('"', i + 1);
        i = f === -1 ? n : f + 1;
        continue;
      }
    }
    i++;
  }
  finirSegment(n);
  segs.incertitudes = incertitudes;
  return segs;
}

/** Textes des segments d'une commande (voir segmentsDetailles). */
export function segments(commande, outil = 'Bash') {
  return segmentsDetailles(commande, outil).map((s) => s.texte);
}

/**
 * Mots d'un segment (façade du lecteur, R-GARDE-20). Un mot est une suite de
 * morceaux collés (entre guillemets ou non) : `'.claude'/hooks` et `.cl""aude`
 * donnent un seul mot, guillemets retirés. `cite` : le mot commençait par un
 * guillemet. Une redirection est rendue comme un mot (son descripteur et son
 * opérateur : `>`, `2>`, `>>`…) suivi de sa cible, même collée
 * (`echo x>../t` → echo, x, >, ../t).
 */
export function mots(segment, outil = 'Bash') {
  return lireCommande(segment, outil).flatMap((s) =>
    s.elements.flatMap((e) => {
      if (e.mot) return [{ texte: e.mot.texte, cite: e.mot.cite }];
      const r = e.redirection;
      const op = { texte: `${r.fd ?? ''}${r.op}`, cite: false };
      return r.brut ? [op, { texte: r.cible, cite: r.citee }] : [op];
    }),
  );
}

/** Textes des mots d'un segment (sans les informations de citation). */
export function textes(segment, outil = 'Bash') {
  return mots(segment, outil).map((m) => m.texte);
}

/**
 * Développe les variables d'environnement dont la valeur est un chemin unique
 * ($VAR, ${VAR}, $env:VAR, %VAR%). Les listes (PATH…) ne sont pas développées.
 * `$PWD` et `%CD%` valent le dossier courant de la commande (`cwd`), pas celui
 * du garde-fou ; sans `cwd`, ils restent tels quels. `$_` (objet courant d'un
 * pipeline PowerShell, dernier argument en bash) n'est jamais développé : la
 * variable d'environnement « _ » est le dernier programme lancé (faux refus
 * relevés par le rejeu des commandes acceptées, 2026-12-19).
 * `locales` (facultatif) : variables affectées plus tôt dans la même commande
 * (voir affectationLocale), lues avant l'environnement ; une valeur null
 * (inconnue) laisse la variable telle quelle (R-GARDE-23).
 */
export function developper(texte, cwd, locales) {
  const locale = (nom) => {
    if (!locales) return undefined;
    const k = locales.insensible ? nom.toLowerCase() : nom;
    return locales.has(k) ? locales.get(k) : undefined;
  };
  const valeur = (nom) => {
    let v = process.env[nom];
    if (v === undefined && WINDOWS) {
      const k = Object.keys(process.env).find((x) => x.toLowerCase() === nom.toLowerCase());
      v = k ? process.env[k] : undefined;
    }
    // Chemin unique ou lecteur seul (HOMEDRIVE = « C: ») ; les listes (PATH…) ne sont pas développées.
    if (!v || v.includes(path.delimiter) || !(path.isAbsolute(v) || /^\/[a-z]\//i.test(v) || /^[A-Za-z]:$/.test(v))) return null;
    return v;
  };
  const remplacer = (tout, nom, prefixe = '') => {
    if (nom === '_') return tout;
    const l = locale(prefixe + nom);
    if (l !== undefined) return l ?? tout;
    if (/^(PWD|CD)$/i.test(nom)) return cwd ?? tout;
    return valeur(nom) ?? tout;
  };
  // ${X:-défaut}, ${X%motif}… (R-GARDE-26) : seulement si X est connue ; sinon le
  // mot garde sa variable, et une cible d'écriture ou de cd reste incertaine (R-23).
  const base = (nom) => {
    const v = remplacer('', nom);
    return v === '' ? null : v;
  };
  return texte
    .replace(/\$\{([A-Za-z_][A-Za-z0-9_]*)(:?[-=?+])([^{}$`]*)\}/g, (tout, nom, op, mot) => {
      const v = base(nom);
      if (v === null) return tout;
      return op.endsWith('+') ? mot : v;
    })
    .replace(/\$\{([A-Za-z_][A-Za-z0-9_]*)(%%?|##?)([^{}$`]*)\}/g, (tout, nom, op, motif) => {
      const v = base(nom);
      return v === null ? tout : retirerMotif(v, op, motif);
    })
    .replace(/\$env:([A-Za-z_][A-Za-z0-9_]*)/gi, (tout, nom) => remplacer(tout, nom, 'env:'))
    .replace(/\$\{([A-Za-z_][A-Za-z0-9_]*)\}/g, (tout, nom) => remplacer(tout, nom))
    .replace(/\$([A-Za-z_][A-Za-z0-9_]*)/g, (tout, nom) => remplacer(tout, nom))
    // Paramètres positionnels ($0 : chemin d'un script lancé), seulement s'ils sont connus (locales).
    .replace(/\$\{(\d)\}|\$(\d)/g, (tout, a, b) => locale(a ?? b) ?? tout)
    .replace(/%([A-Za-z_][A-Za-z0-9_()]*)%/g, (tout, nom) => valeur(nom) ?? (/^(PWD|CD)$/i.test(nom) ? cwd ?? tout : tout));
}

/**
 * `${X%motif}`, `${X%%motif}`, `${X#motif}`, `${X##motif}` comme bash : retire de
 * `valeur` le plus court (%, #) ou le plus long (%%, ##) suffixe ou préfixe qui
 * correspond au motif glob (`*`, `?`).
 */
function retirerMotif(valeur, op, motif) {
  const re = new RegExp(`^${motif.replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '[\\s\\S]*').replace(/\?/g, '[\\s\\S]')}$`);
  const n = valeur.length;
  const ordre = (court) => (court ? [...Array(n + 1).keys()] : [...Array(n + 1).keys()].reverse());
  if (op[0] === '%') {
    for (const i of ordre(op === '%').map((k) => n - k)) if (re.test(valeur.slice(i))) return valeur.slice(0, i);
  } else {
    for (const i of ordre(op === '#')) if (re.test(valeur.slice(0, i))) return valeur.slice(i);
  }
  return valeur;
}

/**
 * Variable affectée par un segment, pour être développée plus loin dans la
 * même commande (R-GARDE-23 : `OUT=.tmp/x; echo y > "$OUT"`) :
 * { nom, valeur } ou null. Formes : `X=v` seul (pas `X=v cmd`, qui ne règle X
 * que pour cmd), `export|declare|typeset|local|readonly X=v`, et en PowerShell
 * `$x = v`, `$x=v`, `$env:X = v` (nom rendu en minuscules, préfixe « env: »).
 * Une valeur qui contient une substitution est inconnue (valeur null). cmd
 * développe %X% en lisant la ligne, avant `set` : pas de variable locale.
 */
export function affectationLocale(m, outil, bruts = null) {
  if (outil === 'PowerShell') {
    const a = /^\$((?:env:)?[A-Za-z_][A-Za-z0-9_]*)(?:=(.*))?$/is.exec(m[0] || '');
    if (!a) return null;
    let v = a[2];
    if (v === undefined) {
      if (m[1] === '=') v = m.slice(2).join(' ');
      else if (/^=/.test(m[1] || '')) v = [m[1].slice(1), ...m.slice(2)].join(' ');
      else return null;
    } else if (m.length > 1) return null;
    // La valeur d'une commande (`$d = Get-Content f`, `$d = Read-Host`) ou d'une expression
    // (`$d = $d + '..'`) est sa sortie, inconnue ici (G-06) : seul un mot littéral est retenu.
    // `bruts` (mots tels qu'écrits) : une valeur citée est un littéral, un mot nu une commande.
    const brut = bruts ? (a[2] !== undefined ? bruts[0].slice(bruts[0].indexOf('=') + 1) : m[1] === '=' ? bruts[2] : bruts[1]?.slice(1)) : null;
    const expression = (a[2] === undefined && m.length > 3) || (brut !== null && /^[A-Za-z]/.test(String(brut).trim()));
    return { nom: a[1].toLowerCase(), valeur: expression || /\$\(|^\(|^@\(/.test(v) ? null : v };
  }
  if (outil === 'Cmd') return null;
  const reste = ['export', 'declare', 'typeset', 'local', 'readonly'].includes(m[0]) ? m.slice(1).filter((x) => !x.startsWith('-')) : m;
  if (reste.length !== 1) return null;
  const a = /^([A-Za-z_][A-Za-z0-9_]*)=(.*)$/s.exec(reste[0]);
  return a ? { nom: a[1], valeur: /\$\(|`|<\(/.test(a[2]) ? null : a[2] } : null;
}

/**
 * T24 : toutes les variables affectées par un segment, dans l'ordre (liste,
 * vide si aucune). Comme affectationLocale, mais bash règle chaque variable
 * d'un segment fait seulement d'affectations : `T=a F=b` règle T et F (faux
 * refus de vigie2, `T=tests/x.mjs F=src/y.js; node --test $T`). Un mot qui
 * n'est pas une affectation (`T=a cmd`) : rien n'est retenu, comme avant.
 * Après export, declare… les noms sans valeur (`export A=1 B`) sont ignorés.
 */
export function affectationsLocales(m, outil, bruts = null) {
  if (outil === 'PowerShell' || outil === 'Cmd') {
    const a = affectationLocale(m, outil, bruts);
    return a ? [a] : [];
  }
  const declaration = ['export', 'declare', 'typeset', 'local', 'readonly'].includes(m[0]);
  const reste = declaration ? m.slice(1).filter((x) => !x.startsWith('-')) : m;
  const res = [];
  for (const x of reste) {
    const a = /^([A-Za-z_][A-Za-z0-9_]*)=(.*)$/s.exec(x);
    if (a) res.push({ nom: a[1], valeur: /\$\(|`|<\(/.test(a[2]) ? null : a[2] });
    else if (!declaration || !/^[A-Za-z_][A-Za-z0-9_]*$/.test(x)) return [];
  }
  return res;
}

/**
 * Reste-t-il dans `texte` (déjà développé) une variable que le garde-fou ne
 * sait pas remplacer : `$X`, `${X…}`, `$1`, `%X%`, `%~dp0` ? (R-GARDE-23)
 * Pour cmd aussi, « $X » compte : la chaîne d'un `cmd /c "…"` ou de lancer a
 * d'abord été développée par le shell qui l'a lancée (`cmd /c rmdir "$p"`).
 */
export function variableRestante(texte) {
  return /%(?:[A-Za-z_][^%\s]*%|~?[A-Za-z]*\d)/.test(texte) || /\$(?:[A-Za-z_{]|\d|[@*#?!])/.test(texte);
}

/** Le texte contient-il une substitution non échappée (`$(…)`, `…`, `<(…)`, `>(…)`, et `(…)` en PowerShell) ? */
export function contientSubstitution(texte, outil = 'Bash') {
  if (outil === 'Cmd') return false;
  return outil === 'PowerShell' ? /\$\(|^@?\(/.test(texte) : /\$\(|(^|[^\\])`|^[<>]\(/.test(texte);
}

/**
 * Le mot (argument d'une commande ou motif de Glob) est-il écrit comme un
 * chemin qui peut sortir du projet ? `X:\`, `..`, `~`, `$HOME`, `/tmp`, et
 * (R-GARDE-26) UNC, `\\?\`, `\\.\`, `~nom/`, la racine du lecteur par `\x`,
 * le lecteur de Git Bash `/c/` (Bash et outils de fichiers) et, en PowerShell
 * et en cmd, `/x` qui n'est pas une option Windows (E-12 : `/PID`, `/y`).
 * En Bash, les autres `/x` sont les montages de Git Bash (dossier de Git,
 * lecture permise) : ils ne sont situés que comme cibles d'écriture ou de cd,
 * sauf un joker à la place du lecteur (`/?/`, `/[c]/` : G-08 b).
 * `mode` : voir racineParBarreInverse ('strict', 'normal', 'motifs').
 */
export function ressembleAUnChemin(t, outil = 'Bash', mode = 'motifs') {
  if (outil === 'Bash' && /^\/\.\//.test(t)) t = absoluBash(t);
  if (/^[a-z][a-z0-9+.-]+:\/\//i.test(t)) return false; // URL
  if (/^[A-Za-z]:[\\/]/.test(t) || PREFIXE_MAISON.test(t) || /^\/tmp([\\/]|$)/.test(t) || /(^|[\\/])\.\.([\\/]|$)/.test(t)) return true;
  if (PERIPHERIQUE.test(t) || UNC.test(t) || MAISON_NOMMEE.test(t)) return true;
  if (outil === 'Bash' && (/^~[+-](?=[\\/]|$)/.test(t) || RACINE_PROC.test(t))) return true;
  if (!WINDOWS) return false;
  if (racineParBarreInverse(t, mode)) return true;
  // Joker à la place du lecteur : suivi d'un nom (`/?/Users`), ou derrière un verbe de lecture (`ls /*`) ;
  // `"/**"` seul, donné à un script, est un texte (rejeu d'Eclosion).
  if (outil === 'Bash' && lecteurParJoker(t) && (mode === 'strict' || /^\/(?:(?:proc\/)?cygdrive\/|mnt\/)?[^\\/]+\/[^\\/]/.test(t))) return true;
  if (outil === 'PowerShell' || outil === 'Cmd') return /^\/(?![\\/])/.test(t) && !OPTION_WINDOWS.test(t);
  return /^\/(?:(?:proc\/)?cygdrive\/[A-Za-z](?:\/|$)|mnt\/[A-Za-z](?:\/|$)|[A-Za-z]\/)/.test(t);
}

/** Commandes qui changent de dossier courant (R-GARDE-22 : Push-Location suivi). */
export const CHANGE_DOSSIER = /^(cd|pushd|set-location|sl|chdir|push-location)$/i;
/** Commandes qui reviennent au dossier empilé par pushd ou Push-Location. */
const RETOUR_DOSSIER = /^(popd|pop-location)$/i;

/**
 * Changement de dossier d'un segment (mots sans redirections), ou null :
 * { arg (premier argument, undefined sans argument), empile (pushd,
 * Push-Location), retour (popd, Pop-Location) }. Pour cmd, l'option /d de
 * `cd /d dossier` est sautée (N-13 : elle était lue comme le lecteur D:).
 */
export function argumentCd(motsSegment, outil = 'Bash') {
  const m = commandeEffective(motsSegment).mots;
  if (!m.length) return null;
  if (RETOUR_DOSSIER.test(m[0])) return { retour: true };
  if (!CHANGE_DOSSIER.test(m[0])) return null;
  const args = m.slice(1).filter((x) => !(outil === 'Cmd' && /^\/d$/i.test(x)));
  return { arg: args.find((x) => !x.startsWith('-') || x === '-'), empile: /^(pushd|push-location)$/i.test(m[0]) };
}

/**
 * Cible d'un changement de dossier, ou null si ce n'en est pas un (ou s'il
 * revient en arrière : `cd -`, popd). `cd` seul ou `cd ~` mène au dossier
 * personnel (pour cmd, `cd` seul affiche le dossier courant). `locales` :
 * variables affectées plus tôt dans la commande.
 */
export function cibleCd(m, cwd, outil = 'Bash', locales) {
  const a = argumentCd(m, outil);
  if (!a || a.retour || a.arg === '-') return null;
  if (!a.arg) return outil === 'Cmd' ? null : MAISON;
  return resoudre(developper(a.arg, cwd, locales), cwd, outil);
}

/**
 * Suivi du dossier courant d'une commande, segment par segment (R-GARDE-22).
 * En bash, un sous-shell `( … )` part du dossier de son parent et un `cd` n'y
 * vaut que jusqu'à la `)` ; en PowerShell et en cmd, les parenthèses
 * n'isolent rien. pushd/popd et Push-Location/Pop-Location sont empilés.
 * Méthodes : de(seg) (dossier du segment), changer(seg, dossier),
 * empiler(seg, dossier), revenir(seg), final() (dossier en fin de commande).
 */
export function suiviDossiers(depart, outil = 'Bash') {
  const isoler = genreShell(outil) === 'Bash';
  const parGroupe = new Map([['', depart]]);
  const pile = [];
  const cleDe = (seg) => (isoler ? (seg.groupe || []).join('/') : '');
  const suivi = {
    de(seg) {
      const g = isoler ? seg.groupe || [] : [];
      for (let k = g.length; k >= 0; k--) {
        const c = g.slice(0, k).join('/');
        if (parGroupe.has(c)) {
          const d = parGroupe.get(c);
          parGroupe.set(cleDe(seg), d);
          return d;
        }
      }
      return depart;
    },
    changer(seg, dossier) {
      parGroupe.set(cleDe(seg), dossier);
    },
    empiler(seg, dossier) {
      pile.push(suivi.de(seg));
      suivi.changer(seg, dossier);
    },
    revenir(seg) {
      if (pile.length) suivi.changer(seg, pile.pop());
    },
    final: () => parGroupe.get(''),
  };
  return suivi;
}

/** Branche courante d'un dossier git, ou null. */
export function brancheCourante(dossier) {
  try {
    return execFileSync('git', ['-C', dossier, 'rev-parse', '--abbrev-ref', 'HEAD'], {
      encoding: 'utf8',
      stdio: ['ignore', 'pipe', 'ignore'],
    }).trim();
  } catch {
    return null;
  }
}

/** Exécute git en lecture ; renvoie la sortie, ou null en cas d'échec. */
export function gitLire(dossier, ...args) {
  const sortie = gitLireBrut(dossier, ...args);
  return sortie === null ? null : sortie.trim();
}

/**
 * Sortie de git telle quelle. Indispensable pour `status --porcelain` : la
 * ligne d'un fichier suivi modifié commence par une espace (« ␠M chemin »),
 * qu'un trim() retirerait au premier fichier, décalant son nom d'une lettre.
 * GIT_OPTIONAL_LOCKS=0 : ces lectures ne prennent pas index.lock, qui ferait
 * échouer un commit de Piloto lancé au même moment.
 */
export function gitLireBrut(dossier, ...args) {
  try {
    return execFileSync('git', ['-C', dossier, ...args], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], env: { ...process.env, GIT_OPTIONAL_LOCKS: '0' }, maxBuffer: 64 * 1024 * 1024 });
  } catch {
    return null;
  }
}

/** Lit zones.json ; sans zones lisibles, les sous-agents n'écrivent nulle part. */
export function lireZones(racine) {
  try {
    return JSON.parse(fs.readFileSync(path.join(racine, '.claude', 'hooks', 'zones.json'), 'utf8'));
  } catch {
    return { communes: [], agents: {} };
  }
}

/**
 * Dossiers hors du projet que Fef ouvre en lecture seule à tous les agents
 * (zones.json : lecture_externe ; chemins absolus, ou relatifs à la racine du projet).
 * Une entrée qui contient le projet ou le dossier personnel est ignorée : elle
 * ouvrirait la mémoire de Claude Code, la configuration ou les autres projets.
 */
export function lecturesExternes(racine, zones) {
  const maison = os.homedir();
  return (Array.isArray(zones.lecture_externe) ? zones.lecture_externe : [])
    .filter((e) => typeof e === 'string' && e.trim())
    .map((e) => path.resolve(racine, e.trim()))
    .filter((p) => !dedans(racine, p) && !dedans(maison, p));
}

/** Zones d'écriture d'un sous-agent (chemins relatifs, « / » final = dossier). */
export function zonesDe(ctx) {
  return [...(ctx.zones.communes || []), ...((ctx.zones.agents || {})[ctx.type] || [])];
}

/** Vrai si le chemin relatif `rel` est dans une des zones. */
export function dansZones(rel, zones) {
  return zones.some((z) => (z.endsWith('/') ? rel.startsWith(z) || rel + '/' === z : rel === z));
}

// ---------------------------------------------------------------------------
// Commandes construites, variables réaffectées, tubes (lot B, T10 : R-GARDE-35 à 38,
// revue de Securo du lot A, G-03, G-06, G-08 e)
// ---------------------------------------------------------------------------

/**
 * Variables qu'un segment (mots déjà découpés) réaffecte autrement que par
 * `X=valeur` (G-06 de la revue du lot A) : leur valeur devient inconnue pour la
 * suite de la commande. Sans cela, `D=.tmp; read D < f; touch $D/t` était jugé
 * avec `.tmp`, alors que le shell écrit avec la valeur lue.
 *   - bash : `read` (et `-a`), `readarray`/`mapfile`, `getopts`, `printf -v`,
 *     `wait -p`, `coproc NOM`, `for X` sans `in` (paramètres du script), `select`,
 *     `unset X`, `local X` sans valeur ;
 *   - PowerShell : `$a,$b = …`, `$global:x = …` (et script:, local:, private:),
 *     `-OutVariable`/`-ErrorVariable`/`-WarningVariable`/`-InformationVariable`/
 *     `-PipelineVariable`, `Set-Variable`/`New-Variable`, `foreach ($x in …)`.
 * `texte` : texte du segment (PowerShell : affectation multiple, foreach).
 * Noms rendus tels qu'écrits (en minuscules en PowerShell, comme affectationLocale).
 */
export function variablesReaffectees(m, outil, texte = '') {
  const res = [];
  const nom = (x) => /^[A-Za-z_][A-Za-z0-9_]*$/.test(x || '');
  if (outil === 'PowerShell') {
    const multiple = /^\s*((?:\$[A-Za-z_][\w:]*\s*,\s*)+\$[A-Za-z_][\w:]*)\s*=/.exec(texte);
    if (multiple) for (const v of multiple[1].split(',')) res.push(v.trim().slice(1).replace(/^(global|script|local|private):/i, ''));
    const portee = /^\s*\$(?:global|script|local|private):([A-Za-z_]\w*)\s*=/i.exec(texte);
    if (portee) res.push(portee[1]);
    for (const f of texte.matchAll(/\bforeach\s*\(\s*\$([A-Za-z_]\w*)\s+in\b/gi)) res.push(f[1]);
    m.forEach((x, i) => {
      const r = /^-(outvariable|ov|errorvariable|ev|warningvariable|wv|informationvariable|iv|pipelinevariable|pv)(?::(.+))?$/i.exec(x);
      if (r) res.push(String(r[2] ?? m[i + 1] ?? '').replace(/^\+/, ''));
    });
    const e = commandeEffective(m).mots;
    if (['set-variable', 'sv', 'new-variable', 'nv'].includes(nomVerbe(e[0]))) {
      const n = e.findIndex((x) => /^-name$/i.test(x));
      res.push(n !== -1 ? e[n + 1] : e.slice(1).find((x) => !x.startsWith('-')));
    }
    return res.filter(nom).map((x) => x.toLowerCase());
  }
  if (outil === 'Cmd') return res;
  const e = commandeEffective(m).mots;
  const verbe = nomVerbe(e[0]);
  const args = e.slice(1);
  if (verbe === 'read') {
    for (let i = 0; i < args.length; i++) {
      const x = args[i];
      if (/^-[A-Za-z]*a$/.test(x)) res.push(args[++i]);
      else if (/^-[A-Za-z]*[dinNptu]$/.test(x)) i++;
      else if (!x.startsWith('-')) res.push(x);
    }
  } else if (verbe === 'readarray' || verbe === 'mapfile') {
    for (let i = 0; i < args.length; i++) {
      if (/^-[dnOsuCc]$/.test(args[i])) i++;
      else if (!args[i].startsWith('-')) {
        res.push(args[i]);
        break;
      }
    }
  } else if (verbe === 'getopts') res.push(args[1]);
  else if (verbe === 'printf' || verbe === 'wait') {
    const i = args.findIndex((x) => x === (verbe === 'printf' ? '-v' : '-p'));
    if (i !== -1) res.push(args[i + 1]);
  } else if (verbe === 'coproc' && nom(args[0]) && args.length > 1) res.push(args[0]);
  else if (verbe === 'select' || (verbe === 'for' && args[1] !== 'in')) res.push(args[0]);
  else if (verbe === 'unset') res.push(...args.filter((x) => !x.startsWith('-')));
  else if (verbe === 'local') res.push(...args.filter((x) => nom(x)));
  return res.filter(nom);
}

/**
 * Variables d'environnement qu'un segment retire (R-GARDE-37) : `unset X`,
 * `env -u X` (`--unset=X`, `-uX`), et en PowerShell `Remove-Item env:X`
 * (`ri`, `del`, `Clear-Item`, `-Path Env:\X`). Retirer GIT_EDITOR rend la main
 * à EDITOR ou VISUAL, que l'agent peut avoir posés.
 */
export function variablesRetirees(m, outil) {
  const res = [];
  if (outil === 'PowerShell') {
    const e = commandeEffective(m).mots;
    if (['remove-item', 'ri', 'del', 'erase', 'rm', 'clear-item', 'cli'].includes(nomVerbe(e[0]))) {
      for (const x of e.slice(1)) {
        const r = /^(?:-(?:path|literalpath):)?env:[\\/]?([A-Za-z_][A-Za-z0-9_]*)$/i.exec(x);
        if (r) res.push(r[1]);
      }
    }
    return res;
  }
  if (outil === 'Cmd') return res;
  const e = commandeEffective(m).mots;
  if (nomVerbe(e[0]) === 'unset') res.push(...e.slice(1).filter((x) => !x.startsWith('-')));
  // env -u X peut précéder d'autres lanceurs : lu dans les mots du segment.
  const i = m.findIndex((x) => nomVerbe(x) === 'env');
  if (i !== -1) {
    for (let j = i + 1; j < m.length && /^-./.test(m[j]); j++) {
      if (m[j] === '-u' || m[j] === '--unset') res.push(m[++j]);
      else if (m[j].startsWith('--unset=')) res.push(m[j].slice(8));
      else if (/^-u./.test(m[j])) res.push(m[j].slice(2));
    }
  }
  return res.filter(Boolean);
}

/** Valeurs d'EDITOR, VISUAL et PAGER qui ne lancent rien d'autre que l'attendu (comme pour GIT_EDITOR), et les pagers usuels. */
const VALEURS_NEUTRES = ['', 'cat', 'true', ':', 'less', 'more'];

/**
 * Refus d'une variable d'exécution posée dans le shell (R-GARDE-37) : message,
 * ou null si elle est permise. Même liste que lancer (VARIABLES_LANCER_REFUSEES),
 * pour tous les agents, Piloto compris, sous toutes les formes de pose
 * (variablesPosees). Restent jugées à part : GIT_* (variableGitPermise) et
 * TEMP/TMP/TMPDIR (dans le projet, R-GARDE-46). Permis : EDITOR, VISUAL et
 * PAGER à une valeur neutre (`PAGER=cat git log`), PATH qui n'ajoute que des
 * dossiers admis (`admis(chemin, apres)` : du système, ou du projet s'il vient après
 * l'ancien PATH, 19/J15 et F4), PROMPT_COMMAND à valeur connue (son contenu est
 * examiné comme une commande, R-GARDE-21). `valeur` null : inconnue (read, export
 * sans valeur).
 */
export function variableExecutionRefusee(nom, valeur, admis, outil = 'Bash') {
  const n = nom.toUpperCase();
  if (!VARIABLES_LANCER_REFUSEES.test(n) || n.startsWith('GIT_') || ['TEMP', 'TMP', 'TMPDIR'].includes(n)) return null;
  if (['EDITOR', 'VISUAL', 'PAGER'].includes(n) && valeur != null && VALEURS_NEUTRES.includes(valeur.trim())) return null;
  if (n === 'PROMPT_COMMAND' && valeur != null) return null;
  // npm : réglages sans effet sur ce qui est lancé ou installé, et cache dans le projet
  // (`export npm_config_cache=<projet>/.tmp/npm-cache`, rejeu de GiN-zero-fix) ; global, prefix,
  // script_shell, userconfig… restent refusés (19/F6).
  if (/^NPM_CONFIG_(LOGLEVEL|FUND|AUDIT|UPDATE_NOTIFIER|PROGRESS|COLOR|YES)$/.test(n)) return null;
  // admis(x, true) sans admis(x, false) : dans le projet, pas dans un dossier du système.
  if (n === 'NPM_CONFIG_CACHE' && valeur != null && !variableRestante(valeur) && admis(valeur, true) && !admis(valeur, false)) return null;
  if (n === 'PATH' && valeur != null) {
    // Bash : « : » sépare les dossiers, sauf celui d'un lecteur (`C:/x`) ; PowerShell et cmd : « ; ».
    const morceaux = valeur.split(outil === 'PowerShell' || outil === 'Cmd' ? ';' : ':');
    const parts = [];
    for (let i = 0; i < morceaux.length; i++) {
      if (outil !== 'PowerShell' && outil !== 'Cmd' && /^[A-Za-z]$/.test(morceaux[i]) && /^[\\/]/.test(morceaux[i + 1] || '')) parts.push(`${morceaux[i]}:${morceaux[++i]}`);
      else parts.push(morceaux[i]);
    }
    const ancien = parts.findIndex((x) => /^(\$\{?PATH\}?|\$env:PATH|%PATH%)$/i.test(x));
    // Avant l'ancien PATH (ou sans lui), un dossier passe devant ceux du système : il pourrait y
    // poser un faux git ; seul un dossier du système y est admis. Après, un dossier du projet aussi.
    const refuses = parts.filter((x, i) => x && i !== ancien && (variableRestante(x) || !admis(x, ancien !== -1 && i > ancien)));
    if (!refuses.length) return null;
    return `Variable ${nom} refusée : elle ajoute un dossier (${refuses.join(', ')}) d'où un programme remplacerait git, node ou le shell. PATH n'admet que des dossiers du système, ou du projet ajoutés après l'ancien PATH ; sinon appelle le programme par son chemin.`;
  }
  return `Variable ${nom} refusée : elle fait exécuter un autre programme (éditeur, pager, invite de mot de passe, script de démarrage du shell ou de l'interpréteur, installation globale) ou change ce que lance la commande. Lance la commande sans elle.`;
}

/**
 * Substitutions (`$(…)`, `` `…` ``, et celles d'un `${…}`) du corps d'un heredoc
 * non cité (`<<EOF`), que bash exécute en lisant le corps (G-03 de la revue du
 * lot A) : [{ sorte, texte }]. Dans un corps, les guillemets ne sont que du texte ;
 * seule la barre inverse protège (`\$(…)`, `` \` `` : du texte). Le corps d'un
 * heredoc cité (`<<'EOF'`, `<<"EOF"`, `<<\EOF`) n'est pas développé : rien à lire.
 */
export function substitutionsDuCorps(texte) {
  const res = [];
  const noter = (sorte, debut, fin) => res.push({ sorte, texte: texte.slice(debut, fin) });
  for (let k = 0; k < texte.length; k++) {
    const c = texte[k];
    if (c === '\\') {
      k++;
      continue;
    }
    let f = null;
    if (c === '`') {
      f = finAccent(texte, k + 1);
      if (f !== -1) noter('`', k + 1, f);
    } else if (c === '$' && texte[k + 1] === '(') {
      f = finSubstitution(texte, k + 2, 'Bash');
      if (f !== -1) noter('$(', k + 2, f);
    } else if (c === '$' && texte[k + 1] === '{') f = finAccolade(texte, k + 2, 'Bash', noter);
    // Substitution non fermée : bash refuse la commande entière, rien ne s'exécute.
    if (f === -1) break;
    if (f !== null) k = f;
  }
  return res;
}

/** Paramètres à valeur des cmdlets qui listent des fichiers (Get-ChildItem, Get-Item) : leur valeur n'est pas un chemin. */
const PARAMS_VALEUR_LISTE_PS = new Set(['filter', 'include', 'exclude', 'depth', 'attributes', 'erroraction', 'ea', 'warningaction', 'wa', 'outvariable', 'ov', 'errorvariable', 'ev', 'pipelinevariable', 'pv', 'informationaction', 'infa', 'stream']);

/**
 * Chemins qu'un segment producteur envoie sur un tube (R-GARDE-38), pour un
 * verbe d'écriture sans cible explicite qui les reçoit (`gci x | Remove-Item`,
 * `ls -d x | xargs rm`) : les dossiers et fichiers nommés par ls, dir,
 * Get-ChildItem, Get-Item et find (le dossier courant s'il n'en nomme aucun), les
 * mots d'echo ou de Write-Output ; null pour tout autre producteur (cat liste,
 * git ls-files…) : ce qu'il produit n'est pas lisible ici.
 */
export function cheminsProducteur(motsBruts, outil) {
  const m = commandeEffective(motsBruts).mots;
  const verbe = nomVerbe(m[0]);
  const args = m.slice(1);
  if (['echo', 'write-output', 'write'].includes(verbe)) return args.filter((x) => !/^-/.test(x));
  if (verbe === 'find') {
    const i = args.findIndex((x) => /^[-(!]/.test(x));
    const depart = i === -1 ? args : args.slice(0, i);
    return depart.length ? depart : ['.'];
  }
  if (!['ls', 'dir', 'get-childitem', 'gci', 'get-item', 'gi'].includes(verbe)) return null;
  const res = [];
  for (let i = 0; i < args.length; i++) {
    const x = args[i];
    if (outil === 'PowerShell' && /^-[A-Za-z]/.test(x)) {
      const [n, colle] = x.slice(1).split(/:(.*)/s);
      const nomP = n.toLowerCase();
      if (['path', 'literalpath', 'lp', 'pspath'].includes(nomP)) res.push(colle ?? args[++i]);
      else if (PARAMS_VALEUR_LISTE_PS.has(nomP) && colle === undefined) i++;
      continue;
    }
    if (/^-/.test(x)) continue;
    res.push(x);
  }
  return res.length ? res.filter(Boolean) : ['.'];
}

/** Tests et actions de find qui prennent une valeur : le mot suivant n'est ni un test ni une action. */
const FIND_A_VALEUR = new Set(['-name', '-iname', '-path', '-ipath', '-wholename', '-iwholename', '-regex', '-iregex', '-regextype', '-lname', '-ilname', '-type', '-xtype', '-maxdepth', '-mindepth', '-newer', '-anewer', '-cnewer', '-perm', '-size', '-user', '-group', '-uid', '-gid', '-mtime', '-atime', '-ctime', '-mmin', '-amin', '-cmin', '-used', '-inum', '-links', '-samefile', '-fstype', '-printf', '-fprintf', '-fprint', '-fprint0', '-fls', '-files0-from', '-context']);
/** Au-delà, find désigne « tout ce qui est sous ses points de départ » (chemins non énumérés). */
const FIND_MAX_CHEMINS = 200;
const FIND_MAX_VISITES = 20000;

/**
 * C-01 (T25b, contre-revue du lot C) : ce que fait une commande find. `m` : mots développés, le
 * verbe find en tête ; `cwd` : dossier du segment ; `sortieLue` : la liste est lue par un autre
 * programme (xargs), elle est alors énumérée même sans -exec ni -delete. Rend :
 *   - execs : commandes de -exec, -execdir, -ok, -okdir ({ action, mots, parFichier }) ; `parFichier` :
 *     terminée par `;` (une commande par chemin), sinon par `+` (tous les chemins à la place de {}) ;
 *   - supprime : -delete présent ;
 *   - chemins : chemins que find désigne, tels que find les écrit (`outils/lancer.mjs`, `./journaux`).
 *     Trouvés sur le disque d'après les points de départ, -name, -path, -type, -maxdepth, -mindepth
 *     (une partie fixe de -path borne aussi le parcours). Un filtre nié ou en alternative (!, -not,
 *     -o, `,`) ne borne rien : tout ce qui est sous les points de départ compte ;
 *   - entier : vrai si les chemins n'ont pas pu être énumérés (variable inconnue, trop de fichiers) :
 *     `chemins` sont alors les points de départ, à lire comme « ce dossier et tout ce qu'il contient ».
 * Pourquoi : le `{}` de -exec n'était jugé par aucune règle (`find outils -name 'lancer*' -exec cp
 * x {} \;` écrasait un fichier du kit, `-exec cat {}/../hors/…` lisait hors du projet) ; -delete
 * non plus (restes de n-10, n-11, N-02).
 */
export function lireFind(m, cwd, outil = 'Bash', sortieLue = false) {
  let i = 1;
  while (i < m.length && /^-(H|L|P|D|O\d*)$/.test(m[i])) i += m[i] === '-D' ? 2 : 1;
  const departs = [];
  while (i < m.length && !/^[-(!),]/.test(m[i])) departs.push(m[i++]);
  if (!departs.length) departs.push('.');
  const noms = [];
  const motifs = [];
  const types = [];
  const execs = [];
  let nie = false;
  let supprime = false;
  let min = 0;
  let max = Infinity;
  for (; i < m.length; i++) {
    const x = m[i];
    if (/^-(exec|execdir|ok|okdir)$/.test(x)) {
      let fin = m.findIndex((y, k) => k > i && /^\\?[;+]$|^\\$/.test(y));
      if (fin === -1) fin = m.length;
      execs.push({ action: x.slice(1), mots: m.slice(i + 1, fin), parFichier: !/\+$/.test(m[fin] || '') });
      i = fin;
      continue;
    }
    if (['!', '-not', '-o', '-or', ','].includes(x)) nie = true;
    else if (x === '-delete') supprime = true;
    else if (FIND_A_VALEUR.has(x) || /^-newer[a-zA-Z]{2}$/.test(x)) {
      const val = m[++i] ?? '';
      if (/^-i?name$/.test(x)) noms.push(val);
      else if (/^-i?(path|wholename)$/.test(x)) motifs.push(val);
      else if (x === '-type') types.push(val);
      else if (x === '-maxdepth') max = Number(val) >= 0 ? Number(val) : Infinity;
      else if (x === '-mindepth') min = Number(val) >= 0 ? Number(val) : 0;
    }
  }
  const res = { departs, execs, supprime, chemins: departs, entier: true };
  // Sans action qui reçoit les chemins, le disque n'est parcouru que pour un lecteur de la sortie (xargs).
  if (!sortieLue && !supprime && !execs.some((e) => e.mots.some((x) => x.includes('{}')))) return res;
  if (departs.some((d) => variableRestante(d) || contientSubstitution(d, outil) || /[`$]/.test(d))) return res;
  // Filtres qui bornent : seulement s'ils ne sont ni niés ni en alternative.
  const reNoms = nie ? [] : noms.map((n) => globVersRegex(n, false));
  // -path : `*` y passe aussi les barres obliques.
  const reMotifs = nie ? [] : motifs.map((p) => new RegExp(globVersRegex(p, false).source.replace(/\[\^\\?\/\]\*/g, '.*').replace(/\[\^\\?\/\]/g, '.'), 'i'));
  const lettres = nie ? '' : types.join('');
  const typeVoulu = (e) => !lettres || (lettres.includes('f') && e.isFile()) || (lettres.includes('d') && e.isDirectory()) || (lettres.includes('l') && e.isSymbolicLink()) || /[^fdl,]/.test(lettres);
  const trouves = [];
  const racines = [];
  let visites = 0;
  let deborde = false;
  const visiter = (affiche, abs, prof, e) => {
    if (deborde) return;
    if (++visites > FIND_MAX_VISITES) {
      deborde = true;
      return;
    }
    const nom = affiche.replace(/\/+$/, '').split('/').pop();
    if (prof >= min && prof <= max && typeVoulu(e) && reNoms.every((r) => r.test(nom)) && reMotifs.every((r) => r.test(affiche))) {
      trouves.push(affiche);
      if (trouves.length > FIND_MAX_CHEMINS) {
        deborde = true;
        return;
      }
    }
    if (!e.isDirectory() || e.isSymbolicLink() || prof >= max) return;
    let entrees = [];
    try {
      entrees = fs.readdirSync(abs, { withFileTypes: true });
    } catch {
      return;
    }
    for (const f of entrees) visiter(`${affiche.replace(/\/+$/, '')}/${f.name}`, path.join(abs, f.name), prof + 1, f);
  };
  for (const d of departs) {
    // Partie fixe d'un -path sous ce point de départ (`./.tmp/*` sous `.`) : le parcours part de là.
    let depart = d;
    let prof0 = 0;
    for (const p of nie ? [] : motifs) {
      const fixe = p.slice(0, p.search(/[*?[]/) === -1 ? p.length : p.search(/[*?[]/));
      const dossier = fixe.slice(0, fixe.lastIndexOf('/'));
      const base = d.replace(/\/+$/, '');
      if (dossier.startsWith(`${base}/`) && dossier.length > depart.length) {
        depart = dossier;
        prof0 = dossier.slice(base.length + 1).split('/').filter(Boolean).length;
      }
    }
    racines.push(depart);
    const abs = resoudre(depart, cwd, outil);
    let st;
    try {
      st = fs.lstatSync(abs);
    } catch {
      continue; // point de départ absent : find ne désigne rien sous lui
    }
    visiter(depart, abs, prof0, st);
  }
  if (deborde) return { ...res, chemins: racines };
  return { ...res, chemins: trouves, entier: false };
}

/** Mot cité pour bash (apostrophes) : un chemin trouvé par find n'est ni développé ni découpé. */
export function citerBash(x) {
  return `'${String(x).replace(/'/g, `'\\''`)}'`;
}

/** Options de xargs qui prennent une valeur séparée (-I est lu à part). */
const XARGS_A_VALEUR = new Set(['-n', '-P', '-d', '-L', '-s', '-a', '-E', '--max-args', '--max-procs', '--delimiter', '--arg-file', '--max-lines', '--eof']);

/**
 * C-01 (T25b) : commandes réellement lancées sur les chemins d'un find, à examiner comme des
 * commandes : [{ texte, cwd }]. `mots` : mots développés du segment, `iVerbe` : indice de la commande
 * effective (celle que find -exec ou xargs lance, ou find lui-même) : find et xargs sont cherchés
 * jusqu'à elle ; `producteur` : mots du segment qui alimente
 * celui-ci par un tube, ou null.
 *   - `-exec cmd … {} ;` : une commande par chemin ({} remplacé, même collé : `{}/../x`) ;
 *     `-exec cmd … {} +` : une commande avec tous les chemins ; `-execdir`, `-okdir` : `./<nom>`, au
 *     dossier du fichier ;
 *   - `-delete` : `rm -rf <chemins>` ;
 *   - `xargs [-I R] cmd …` derrière `find`, `echo`, `ls`… : une commande par chemin (R remplacé, ou
 *     le chemin ajouté à la fin).
 * Les chemins non énumérés (lireFind : entier) sont les points de départ : un dossier qui contient
 * des fichiers du kit, journaux/ ou coordination/ est alors jugé comme par `rm -r dossier`.
 */
export function commandesDeFind(mots, iVerbe, cwd, outil = 'Bash', producteur = null) {
  const res = [];
  // find et xargs sont des lanceurs : le verbe du segment est la commande qu'ils lancent (ou find lui-même).
  const lance = (k) => k <= iVerbe;
  const commande = (liste) => liste.map(citerBash).join(' ');
  const iFind = mots.findIndex((x, k) => lance(k) && nomVerbe(x) === 'find');
  if (iFind !== -1) {
    const f = lireFind(mots.slice(iFind), cwd, outil);
    for (const e of f.execs) {
      if (!e.mots.some((x) => x.includes('{}'))) continue; // sans {}, la commande est déjà lue telle quelle
      const dansDossier = /dir$/.test(e.action);
      if (!e.parFichier && !dansDossier) {
        res.push({ texte: e.mots.map((x) => (x === '{}' ? f.chemins.map(citerBash).join(' ') : citerBash(x.split('{}').join(f.chemins[0] ?? '')))).join(' '), cwd });
        continue;
      }
      for (const c of f.chemins) {
        const dossier = dansDossier ? resoudre(path.dirname(c), cwd, outil) : cwd;
        const vu = dansDossier ? `./${path.basename(c)}` : c;
        res.push({ texte: commande(e.mots.map((x) => x.split('{}').join(vu))), cwd: dossier });
      }
    }
    if (f.supprime && f.chemins.length) res.push({ texte: `rm -rf ${f.chemins.map(citerBash).join(' ')}`, cwd });
  }
  const iX = producteur ? mots.findIndex((x, k) => lance(k) && nomVerbe(x) === 'xargs') : -1;
  if (iX !== -1) {
    const prod = commandeEffective(producteur).mots;
    const chemins = nomVerbe(prod[0] || '') === 'find' ? lireFind(prod, cwd, outil, true).chemins : cheminsProducteur(producteur, outil);
    const a = mots.slice(iX + 1);
    let remplace = null;
    let j = 0;
    while (j < a.length && /^-./.test(a[j])) {
      const x = a[j];
      if (x === '--') {
        j++;
        break;
      }
      if (x === '-I') {
        remplace = a[j + 1] ?? '';
        j += 2;
        continue;
      }
      if (/^-[Ii]./.test(x)) remplace = x.slice(2);
      else if (x === '-i' || x === '--replace') remplace = '{}';
      else if (x.startsWith('--replace=')) remplace = x.slice('--replace='.length);
      j += XARGS_A_VALEUR.has(x) ? 2 : 1;
    }
    const cmd = a.slice(j).length ? a.slice(j) : ['echo'];
    for (const c of chemins || []) res.push({ texte: commande(remplace ? cmd.map((x) => x.split(remplace).join(c)) : [...cmd, c]), cwd });
  }
  return res;
}

/** Filtres d'une liste de fichiers : leur sortie est une partie de leur entrée. */
const FILTRES_LISTE = new Set(['grep', 'egrep', 'fgrep', 'head', 'tail', 'sort', 'uniq']);

/**
 * La substitution `texte` ne fait-elle que lister des fichiers (G-08 g) ? Son premier
 * segment est `git ls-files`, `git diff --name-only|--name-status`, `git grep -l`,
 * `find`, `ls`, `grep|rg -l` (ou `rg --files`), suivi seulement de filtres sur un tube
 * (grep, head, tail, sort, uniq). Les dossiers qu'elle parcourt sont examinés à part, comme
 * toute substitution (R-GARDE-21) : `$(find ..)` reste refusé. Pourquoi : `wc -l $(git
 * ls-files "*.mjs")` (fable/FG12) est courant ; `cat $(cat liste)` lit n'importe quoi.
 */
export function listeDeFichiers(texte) {
  const segs = lireCommande(texte);
  if (!segs.length || segs.incertitudes.length || segs.some((s, i) => i > 0 && s.avant !== '|')) return false;
  const e = (s) => commandeEffective(s.mots.map((w) => w.texte)).mots;
  const [premier, ...suite] = segs.map(e);
  const verbe = nomVerbe(premier[0]);
  const a = premier.slice(1);
  const sous = verbe === 'git' ? a.find((x, i) => !x.startsWith('-') && !['-C', '-c'].includes(a[i - 1])) : null;
  const lister =
    (verbe === 'git' && (sous === 'ls-files' || (sous === 'diff' && a.some((x) => /^--name-(only|status)$/.test(x))) || (sous === 'grep' && a.some((x) => /^(-l|-L|--name-only|--files-with(out)?-matches)$/.test(x))))) ||
    ['find', 'ls'].includes(verbe) ||
    (['grep', 'egrep', 'fgrep', 'rg'].includes(verbe) && a.some((x) => /^(-[A-Za-z]*[lL][A-Za-z]*|--files(-with(out)?-matches)?)$/.test(x)));
  return !!lister && suite.every((m) => FILTRES_LISTE.has(nomVerbe(m[0])));
}

/**
 * Un nom du chemin `texte` (déjà développé) porte-t-il une variable non
 * développable collée à d'autres caractères (G-08 e de la revue du lot A) ?
 * `.${Z}./f`, `$Z../x`, `/${Z}c/…` : la variable, vide, fait apparaître `..` ou un
 * lecteur que le garde-fou ne voit pas. Une variable qui occupe tout un nom
 * (`$DIR/../x`, `"$f"`) n'est pas visée. En bash et en PowerShell, `%X%` n'est pas une
 * variable (`ls --time-style=+%H:%M`, rejeu d'Eclosion) : seules celles en `$` comptent.
 */
export function variableCollee(texte, outil = 'Bash') {
  const variable = (c) => (outil === 'Cmd' ? variableRestante(c) : /\$(?:[A-Za-z_{]|\d|[@*#?!])/.test(c));
  return String(texte)
    .split(/[\\/]/)
    .some((c) => variable(c) && !/^(\$\{?[A-Za-z_][A-Za-z0-9_]*\}?|\$\d|\$\{\d\}|\$[@*]|\$env:[A-Za-z_][A-Za-z0-9_]*|%[A-Za-z_][A-Za-z0-9_]*%)$/i.test(c));
}
