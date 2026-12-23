// Outils partagés : requêtes, échappement, Markdown, nombres, petits composants.

/** Erreur levée quand le serveur refuse la session (401) : l'écran « relancer le jeu » est déjà affiché. */
export class SessionExpiree extends Error {}

/** Clé du jeton de session dans le stockage local. Le stockage est lié à l'origine, port compris : un autre
 * programme local, sur un autre port, ne le lit pas. Rangé par `app.js` (`recevoirJetonDeSession`). */
export const CLE_JETON = "mission_data_jeton";

/** Adresse et titre de la page d'aide « Ce que le bac à sable protège » (R-NO-13, `aide.js`), pour les liens qui y
 * mènent : indicateur du noyau, écran de préparation, refus du bac à sable, accueil. */
export const ADRESSE_AIDE_BAC = "#/aide/bac-a-sable";
export const TITRE_AIDE_BAC = "Ce que le bac à sable protège";

/**
 * Garde d'une page qui écrit après une attente : rend une fonction vraie dès que le joueur a quitté l'adresse
 * courante (le fragment `#/…` a changé). Une page dont la réponse arrive après le départ du joueur ne doit écrire
 * ni la barre du haut ni `#app`, qui appartiennent alors à la page ouverte entre-temps (T24, T27).
 */
export function gardeDePage() {
  const page = location.hash;
  return () => location.hash !== page;
}

/**
 * Appel de contrôle : vrai si le serveur accepte `jeton` comme jeton de session (avec le cookie du lancement).
 * Sert à ne ranger qu'un jeton valide. Un refus n'affiche pas l'écran « relancer le jeu » : c'est le jeton
 * déjà rangé, s'il y en a un, qui reste en usage. Une panne du réseau vaut refus.
 */
export async function jetonAccepte(jeton) {
  try {
    const rep = await fetch("/api/competences", { headers: { "X-Mission-Data": "1", "X-Mission-Jeton": jeton }, cache: "no-store" });
    return rep.ok;
  } catch {
    return false;
  }
}

/**
 * Message d'erreur du jeu (R-ER-20) : trois phrases, un bouton éventuel, un code de diagnostic. Levée par `api()` pour
 * toute réponse d'erreur ou tout échec réseau ; `message` porte la première phrase, pour les appelants qui n'ont de
 * place que pour un court texte. `jeu` : `{id, quoi, pourquoi, que_faire, action, code}`.
 */
export class ErreurJeu extends Error {
  constructor(jeu) { super(jeu.quoi); this.jeu = jeu; }
}

/** Messages que seul le client peut produire (le serveur est injoignable ou refuse la session) ou qu'il traduit
 * lui-même (R-ER-23) ; les autres arrivent tout faits dans `detail` (`messages.py`). */
const MESSAGES_CLIENT = {
  "M-ER-03": {
    id: "M-ER-03", action: "reessayer", code: null,
    quoi: "Le jeu ne répond plus.",
    pourquoi: "La fenêtre de lancement (console noire) a sans doute été fermée, ou l'ordinateur s'est mis en veille.",
    que_faire: "Relancez `lancer.bat` ; votre partie est sauvegardée.",
  },
  "M-ER-04": {
    id: "M-ER-04", action: null, code: null,
    quoi: "Cet onglet n'a pas la clé d'accès du lancement en cours (il vient d'un lancement précédent, ou il a été ouvert sans passer par `lancer.bat`).",
    pourquoi: "Chaque lancement crée une nouvelle clé d'accès, pour qu'aucun autre site ne puisse piloter le jeu.",
    que_faire: "Fermez cet onglet et utilisez celui que `lancer.bat` vient d'ouvrir (ou relancez `lancer.bat`).",
  },
  "M-ER-05": {
    id: "M-ER-05", action: "accueil", code: null,
    quoi: "Cette partie n'existe plus.",
    pourquoi: "Elle a été supprimée, ou son dossier a été déplacé.",
    que_faire: "Revenez à l'accueil pour choisir une autre partie.",
  },
  "M-ER-09": {
    id: "M-ER-09", action: "reessayer", code: null,
    quoi: "Une erreur imprévue s'est produite dans le jeu.",
    pourquoi: "Ce n'est pas dû à votre code.",
    que_faire: "Réessayez ; si elle revient, relancez le jeu. Votre partie est sauvegardée.",
  },
  "M-ER-11": {
    id: "M-ER-11", action: "accueil", code: null,
    quoi: "Ce fichier n'est plus disponible.",
    pourquoi: "Il a été retiré du jeu, ou la page a été ouverte avant un relancement.",
    que_faire: "Revenez à l'accueil pour choisir un fichier.",
  },
  // Fichier trop gros (413, R-SEC-06) : texte de la spécification (M-ER-14), avec le plafond de 100 Mo.
  "M-ER-14": {
    id: "M-ER-14", action: "choisir_fichier", code: null,
    quoi: "Ce fichier est trop volumineux.",
    pourquoi: "Le jeu accepte les fichiers jusqu'à 100 Mo, pour rester fluide sur votre ordinateur.",
    que_faire: "Choisissez un fichier plus petit, ou gardez seulement les lignes et les colonnes utiles.",
  },
};

/** Taille maximale d'un fichier importé, en octets : celle du serveur (`serveur.PLAFOND_IMPORT`, R-SEC-06). */
export const PLAFOND_IMPORT = 100 * 1024 * 1024;

/** M-ER-14 sans passer par le serveur, pour un fichier qui dépasse `PLAFOND_IMPORT` : la page ne l'envoie pas. Le
 * serveur, lui, refuserait l'envoi dès le plafond (413) et fermerait la connexion avant d'avoir tout reçu ; le
 * navigateur, encore en train d'envoyer, pourrait alors n'y voir qu'une connexion coupée (M-ER-03, faux). */
export function erreurFichierTropGros() {
  return new ErreurJeu(MESSAGES_CLIENT["M-ER-14"]);
}

/** Message du jeu correspondant à une réponse d'erreur (R-ER-23) : celui du serveur s'il l'a donné, sinon d'après le
 * code HTTP : 404 de partie M-ER-05, 404 de fichier M-ER-11, 413 M-ER-14, le reste M-ER-09. */
function messageDeLaReponse(statut, donnees, chemin) {
  const detail = donnees && donnees.detail;
  if (detail && typeof detail === "object" && typeof detail.id === "string" && typeof detail.quoi === "string") {
    return {
      id: detail.id, quoi: detail.quoi, pourquoi: String(detail.pourquoi ?? ""), que_faire: String(detail.que_faire ?? ""),
      action: typeof detail.action === "string" ? detail.action : null, code: typeof detail.code === "string" ? detail.code : null,
    };
  }
  if (statut === 404) return MESSAGES_CLIENT[/^\/api\/parties\//.test(chemin) ? "M-ER-05" : "M-ER-11"];
  if (statut === 413) return MESSAGES_CLIENT["M-ER-14"];
  return { ...MESSAGES_CLIENT["M-ER-09"], code: `E-HTTP-${statut}` };
}

/**
 * Seule porte de l'interface vers le serveur. Elle ajoute l'en-tête propre à l'application, sans lequel le
 * serveur refuse toute requête qui modifie l'état (R-SEC-03) : une autre page web ne peut pas l'ajouter. Elle
 * envoie aussi le jeton de session (`X-Mission-Jeton`), que le cookie seul ne remplace pas (R-SEC-02).
 * Chaque échec est traduit en message du jeu (R-ER-23) : pas de réponse, bandeau M-ER-03 ; 401 ou 403, page M-ER-04
 * (`SessionExpiree`) ; autre réponse d'erreur, `ErreurJeu`.
 */
export async function api(chemin, options = {}) {
  const init = { method: options.method || (options.corps !== undefined ? "POST" : "GET"), headers: { "X-Mission-Data": "1" } };
  const jeton = localStorage.getItem(CLE_JETON);
  if (jeton) init.headers["X-Mission-Jeton"] = jeton;
  if (options.corps !== undefined) {
    if (options.corps instanceof FormData) init.body = options.corps;
    else { init.body = JSON.stringify(options.corps); init.headers["Content-Type"] = "application/json"; }
  }
  let rep;
  try {
    rep = await fetch(chemin, init);
  } catch {
    afficherBandeau(MESSAGES_CLIENT["M-ER-03"]);
    throw new ErreurJeu(MESSAGES_CLIENT["M-ER-03"]);
  }
  if (rep.status === 401 || rep.status === 403) {
    afficherSessionExpiree();
    throw new SessionExpiree(MESSAGES_CLIENT["M-ER-04"].quoi);
  }
  document.querySelector(".bandeau-global")?.remove();  // le jeu répond de nouveau
  let donnees = null;
  try { donnees = await rep.json(); } catch { /* réponse vide */ }
  if (!rep.ok) throw new ErreurJeu(messageDeLaReponse(rep.status, donnees, chemin));
  return donnees;
}

/** Message du jeu d'une erreur quelconque : celui d'une `ErreurJeu`, sinon M-ER-09 (erreur de la page elle-même). */
export function jeuDe(erreur) {
  return erreur instanceof ErreurJeu ? erreur.jeu : { ...MESSAGES_CLIENT["M-ER-09"], code: "E-PAGE-01" };
}

/** Bouton ou lien de l'`action` d'un message du jeu (`reessayer`, `choisir_fichier`, `accueil`), sinon rien. */
function boutonAction(action) {
  if (action === "reessayer") return `<button type="button" class="btn primaire" data-reessayer>Réessayer</button>`;
  if (action === "choisir_fichier") return `<a class="btn primaire" href="#/">Choisir un autre fichier</a>`;
  if (action === "accueil") return `<a class="btn primaire" href="#/">Retour à l'accueil</a>`;
  return "";
}

/**
 * Bloc d'un message d'erreur du jeu (R-ER-20) : ce qui s'est passé, pourquoi, que faire, le bouton de l'action et le
 * code de diagnostic replié. Les textes sont échappés (`enLigne`) : le code entre accents graves est mis en forme.
 */
export function blocJeu(jeu) {
  return `<div class="erreur-jeu" role="alert"><dl>
    <div><dt>Ce qui s'est passé</dt><dd class="quoi">${enLigne(jeu.quoi)}</dd></div>
    <div><dt>Pourquoi</dt><dd>${enLigne(jeu.pourquoi)}</dd></div>
    <div><dt>Que faire</dt><dd>${enLigne(jeu.que_faire)}</dd></div></dl>
    ${boutonAction(jeu.action) ? `<div class="actions">${boutonAction(jeu.action)}</div>` : ""}
    ${jeu.code ? `<details><summary>Détails techniques</summary><p class="muet">${esc(jeu.code)}</p></details>` : ""}</div>`;
}

/**
 * Affiche l'erreur `erreur` dans `zone`, au plus près de l'action qui l'a provoquée (R-ER-22) : le bloc du message du
 * jeu pour une `ErreurJeu`, M-ER-09 pour toute autre. Une session expirée a déjà sa page : rien à ajouter.
 */
export function montrerErreur(zone, erreur) {
  if (erreur instanceof SessionExpiree) return;
  zone.innerHTML = blocJeu(jeuDe(erreur));
  zone.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

/** Bouton « Réessayer » de tout bloc ou bandeau : la page courante est rechargée (`app.js` écoute l'événement). */
document.addEventListener("click", (e) => {
  if (e.target.closest?.("[data-reessayer]")) document.dispatchEvent(new CustomEvent("mission:reessayer"));
});

/**
 * Bandeau d'un état global (R-ER-22) : sous la barre du haut, sur toute la largeur ; le travail déjà affiché reste
 * visible. Il disparaît dès que le jeu répond de nouveau (`api`).
 */
function afficherBandeau(jeu) {
  if (document.querySelector(".bandeau-global")) return;
  const bandeau = el(`<div class="bandeau-global" role="alert"><div><strong>${enLigne(jeu.quoi)}</strong>
    <div>${enLigne(jeu.pourquoi)} ${enLigne(jeu.que_faire)}</div></div>
    <button type="button" class="btn" data-reessayer>Réessayer</button></div>`);
  document.getElementById("barre")?.after(bandeau) ?? document.body.prepend(bandeau);
}

/**
 * Page entière qui remplace l'interface quand la session manque (M-ER-04, critère C-13) : elle dit ce qui s'est
 * passé, pourquoi et que faire, et rassure sur les parties. Elle recouvre tout, toasts compris, et ne s'affiche
 * qu'une fois.
 */
function afficherSessionExpiree() {
  if (document.querySelector(".session-expiree")) return;
  const m = MESSAGES_CLIENT["M-ER-04"];
  document.body.appendChild(el(`<div class="session-expiree" role="alertdialog" aria-labelledby="se-titre">
    <div class="carte">
      <div class="icone">${CADENAS}</div>
      <h1 id="se-titre">Cette page n'est plus reliée au jeu</h1>
      <dl class="triplet"><dt>Ce qui s'est passé</dt><dd>${enLigne(m.quoi)}</dd>
        <dt>Pourquoi</dt><dd>${enLigne(m.pourquoi)}</dd>
        <dt>Que faire</dt><dd>${enLigne(m.que_faire)}</dd></dl>
      <div class="rassurer">Vos parties sont enregistrées : vous les retrouverez à l'accueil.</div>
    </div>
  </div>`));
}

const CADENAS = `<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#1d6b66" stroke-width="1.9"
  stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4.5" y="10.5" width="15" height="10" rx="2.6"/>
  <path d="M8 10.5V7.6a4 4 0 0 1 8 0v2.9"/><circle cx="12" cy="15" r="1.3" fill="#1d6b66" stroke="none"/><path d="M12 16.2v1.8"/></svg>`;

export function esc(t) {
  return String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

export function el(html) {
  const t = document.createElement("template");
  t.innerHTML = html.trim();
  return t.content.firstElementChild;
}

/** Colonne latérale collante qui ne coupe jamais son contenu (T25) : publie la hauteur du panneau dans
 * `--hauteur-collant`, que `style.css` utilise pour son décalage `top`. Un panneau qui tient dans la fenêtre reste
 * collé sous la barre du haut ; un panneau plus haut que la fenêtre défile d'abord avec la page, comme une page
 * ordinaire, puis se colle par le bas une fois son dernier bloc visible. Ce choix évite une seconde barre de
 * défilement dans la colonne (le joueur fait défiler la page, rien d'autre) et ne repousse plus « Compétences » ou
 * « Comment jouer » au bout de la colonne des chapitres.
 * La hauteur est suivie par un `ResizeObserver` : un panneau grandit après coup (message d'erreur du cadrage,
 * largeur de fenêtre qui fait passer les textes à la ligne). L'observateur se détache quand la page remplace le
 * panneau (taille nulle hors du document) ; il n'a pas d'autre référence et part avec lui sinon. */
export function collerSansCouper(panneau) {
  if (!panneau) return;
  const suivi = new ResizeObserver(() => {
    if (!panneau.isConnected) { suivi.disconnect(); return; }
    panneau.style.setProperty("--hauteur-collant", `${panneau.offsetHeight}px`);
  });
  suivi.observe(panneau);
}

export function nombre(v, dec = 2) {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  const abs = Math.abs(v);
  const d = abs >= 1000 ? 0 : abs >= 100 ? 1 : dec;
  return v.toLocaleString("fr-FR", { minimumFractionDigits: 0, maximumFractionDigits: d });
}

export function toast(texte, duree = 2600) {
  const t = el(`<div class="toast">${esc(texte)}</div>`);
  document.body.appendChild(t);
  setTimeout(() => t.remove(), duree);
}

/** Toast avec une action (« Annuler »…) : l'action n'est possible que tant que le toast est affiché. */
export function toastAction(texte, libelle, action, duree = 5000) {
  const t = el(`<div class="toast">${esc(texte)}<button type="button" class="annuler">${esc(libelle)}</button></div>`);
  t.querySelector("button").addEventListener("click", () => { action(); t.remove(); });
  document.body.appendChild(t);
  setTimeout(() => t.remove(), duree);
}

// -- Markdown minimal : paragraphes, listes, tableaux, blocs de code, gras, code en ligne
export function enLigne(t) {
  return esc(t)
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[\s(])\*([^*\s][^*]*)\*/g, "$1<em>$2</em>");
}

export function md(source) {
  const lignes = String(source || "").replace(/\r/g, "").split("\n");
  const html = [];
  let i = 0;
  while (i < lignes.length) {
    const l = lignes[i];
    if (l.startsWith("```")) {
      const bloc = [];
      i++;
      while (i < lignes.length && !lignes[i].startsWith("```")) bloc.push(lignes[i++]);
      i++;
      html.push(`<pre><code>${esc(bloc.join("\n"))}</code></pre>`);
      continue;
    }
    if (/^\s*\|/.test(l)) {
      const rangs = [];
      while (i < lignes.length && /^\s*\|/.test(lignes[i])) rangs.push(lignes[i++]);
      const cellules = (r) => r.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
      const alignes = rangs.length > 1 && /^[\s|:-]+$/.test(rangs[1]) ? cellules(rangs[1]).map((c) => c.endsWith(":")) : [];
      const corps = rangs.slice(alignes.length ? 2 : 1);
      const th = cellules(rangs[0]).map((c, k) => `<th class="${alignes[k] ? "num" : ""}">${enLigne(c)}</th>`).join("");
      const trs = corps.map((r) => `<tr>${cellules(r).map((c, k) => `<td class="${alignes[k] ? "num" : ""}">${enLigne(c)}</td>`).join("")}</tr>`).join("");
      html.push(`<div class="table-defile"><table><thead><tr>${th}</tr></thead><tbody>${trs}</tbody></table></div>`);
      continue;
    }
    if (/^\s*[-*] /.test(l) || /^\s*\d+\. /.test(l)) {
      const ordonnee = /^\s*\d+\. /.test(l);
      const items = [];
      while (i < lignes.length && (/^\s*[-*] /.test(lignes[i]) || /^\s*\d+\. /.test(lignes[i]))) {
        items.push(lignes[i].replace(/^\s*([-*]|\d+\.) /, ""));
        i++;
      }
      const tag = ordonnee ? "ol" : "ul";
      html.push(`<${tag}>${items.map((x) => `<li>${enLigne(x)}</li>`).join("")}</${tag}>`);
      continue;
    }
    if (!l.trim()) { i++; continue; }
    const para = [];
    while (i < lignes.length && lignes[i].trim() && !/^\s*(\||```|[-*] |\d+\. )/.test(lignes[i])) para.push(lignes[i++]);
    html.push(`<p>${enLigne(para.join(" "))}</p>`);
  }
  return html.join("");
}

// -- Personnages. Leurs noms et rôles viennent du serveur (`recit.py`) : ils changent avec le dossier du client.
// L'interface ne choisit que la pastille : une couleur par rôle et les initiales du nom, en attendant les
// portraits PNG du cahier des illustrations.
const COULEURS_ROLES = { cheffe: "#1d6b66", senior: "#a8681a", client: "#2f5f9e", jury: "#1d2530" };
/** Rôle de chaque membre du jury, dans l'ordre où le serveur les donne (R-SC-04). */
export const ROLES_JURY = ["cheffe", "senior", "client"];
const SILHOUETTE = `<svg viewBox="0 0 24 24" width="56%" height="56%" fill="none" stroke="currentColor" stroke-width="2"
  stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="8.5" r="3.6"/><path d="M5 20c.8-3.6 3.6-5.6 7-5.6s6.2 2 7 5.6"/></svg>`;

/** Initiales d'un nom de personne ; vide pour une désignation (« Votre client », « Le jury »). */
export function initiales(nom) {
  const t = String(nom || "").trim();
  if (/^(votre|le|la|les)\s/i.test(t)) return "";
  const mots = t.split(/[\s-]+/).filter((m) => /^\p{L}/u.test(m));
  return mots.slice(0, 2).map((m) => m[0].toUpperCase()).join("");
}

/** Pastille d'une personne `{nom}` : couleur du rôle (`cheffe`, `senior`, `client`, `jury`), initiales ou silhouette. */
export function avatar(p, taille = 38, role = p.demandeur || "cheffe") {
  const ini = initiales(p.nom);
  return `<div class="avatar" aria-hidden="true" style="background:${COULEURS_ROLES[role] || COULEURS_ROLES.cheffe};width:${taille}px;height:${taille}px">${ini ? esc(ini) : SILHOUETTE}</div>`;
}

let compteurInfobulles = 0;
/**
 * Infobulle accessible (charte) : un bouton « i » qui l'ouvre au survol, au focus ou au clic ; `Échap` la ferme.
 * Sert au sens des colonnes (R-SC-15). Titre et texte sont échappés.
 */
export function infobulle(titre, texte) {
  const id = `ib-${++compteurInfobulles}`;
  return `<span class="infobulle"><button type="button" class="ib-bouton" aria-describedby="${id}" aria-label="Sens de la colonne ${esc(titre)}">i</button><span class="ib-bulle" role="tooltip" id="${id}"><b>${esc(titre)}</b>${esc(texte)}</span></span>`;
}
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && document.activeElement?.closest?.(".infobulle")) document.activeElement.blur();
});

// -- Anneau de progression (SVG)
export function anneau(fraction, taille = 46, couleur = "#1d6b66") {
  const r = taille / 2 - 4;
  const c = 2 * Math.PI * r;
  const f = Math.max(0, Math.min(1, fraction || 0));
  return `<svg class="anneau" width="${taille}" height="${taille}" viewBox="0 0 ${taille} ${taille}">
    <circle cx="${taille / 2}" cy="${taille / 2}" r="${r}" fill="none" stroke="#ebe8e0" stroke-width="5"/>
    <circle cx="${taille / 2}" cy="${taille / 2}" r="${r}" fill="none" stroke="${couleur}" stroke-width="5" stroke-linecap="round"
      stroke-dasharray="${c}" stroke-dashoffset="${c * (1 - f)}" transform="rotate(-90 ${taille / 2} ${taille / 2})"/>
    <text x="50%" y="50%" text-anchor="middle" dominant-baseline="central" font-size="${taille / 4}" font-weight="650" fill="#1a1f26">${Math.round(f * 100)}%</text>
  </svg>`;
}

export const GENRES = {
  numerique: "numérique", binaire: "binaire", categorielle: "catégorielle", date: "date", identifiant: "identifiant",
  texte: "texte libre", constante: "constante",
};

// -- Mini-graphiques de colonne (histogramme ou barres)
export function miniGraphique(col, { couleur = "#1d6b66", hauteur = 54 } = {}) {
  const L = 200;
  if (col.histogramme) {
    const c = col.histogramme.comptes;
    const max = Math.max(...c, 1);
    const w = L / c.length;
    const barres = c.map((n, k) => {
      const h = Math.max(n ? 1.5 : 0, (n / max) * (hauteur - 14));
      return `<rect x="${k * w + 0.5}" y="${hauteur - 12 - h}" width="${Math.max(w - 1, 1)}" height="${h}" rx="1" fill="${couleur}" opacity=".85"/>`;
    }).join("");
    return `<svg class="mini" viewBox="0 0 ${L} ${hauteur}" preserveAspectRatio="none">${barres}
      <text x="0" y="${hauteur - 1}" font-size="10" fill="#87909b">${esc(nombre(col.histogramme.min))}</text>
      <text x="${L}" y="${hauteur - 1}" font-size="10" fill="#87909b" text-anchor="end">${esc(nombre(col.histogramme.max))}</text></svg>`;
  }
  const b = (col.barres || []).slice(0, 4);
  const total = b.reduce((s, x) => s + x.n, 0) + (col.autres || 0) || 1;
  const hl = (hauteur - 2) / 4;
  const lignes = b.map((x, k) => {
    const w = Math.max(2, (x.n / total) * (L - 70));
    return `<rect x="0" y="${k * hl + 2}" width="${w}" height="${hl - 4}" rx="2" fill="${couleur}" opacity="${0.85 - k * 0.15}"/>
      <text x="${w + 5}" y="${k * hl + hl / 2 + 2}" font-size="10" fill="#48515d" dominant-baseline="middle">${esc(x.etiquette.slice(0, 16))}</text>`;
  }).join("");
  return `<svg class="mini" viewBox="0 0 ${L} ${hauteur}" preserveAspectRatio="none">${lignes}</svg>`;
}
