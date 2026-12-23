// Affichage des sorties d'une cellule (charte : graphisme/charte-sorties.md).
// Le noyau envoie des sorties typées (mission_data/rendu.py) ; ce module les met en page.
import { api, esc, enLigne, nombre, toast, ADRESSE_AIDE_BAC, TITRE_AIDE_BAC } from "./outils.js";
import { brancherTermes } from "./cours.js";

const M_CO_02 = "Cours introuvable.";
const ESPACE_FIN = "\u202f";
const MOINS = "\u2212";
const EXPOSANTS = { "-": "⁻", 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹" };

function grouper(entier) {
  return entier.replace(/\B(?=(\d{3})+(?!\d))/g, ESPACE_FIN);
}

/** Même règle que rendu.nombre_lisible (Python) : 1 364 ; 39.14 ; 0.0909 ; 1.23 × 10⁻⁵. */
export function nombreDonnee(x) {
  if (!Number.isFinite(x)) return Number.isNaN(x) ? "NaN" : (x > 0 ? "∞" : `${MOINS}∞`);
  if (x === 0) return "0";
  const a = Math.abs(x);
  const signe = x < 0 ? MOINS : "";
  if (a < 1e-4 || a >= 1e12) {
    const [m, e] = a.toExponential(2).split("e");
    return `${signe}${m.replace(/\.?0+$/, "")} × 10${String(Number(e)).split("").map((c) => EXPOSANTS[c]).join("")}`;
  }
  if (Number.isInteger(a)) return signe + grouper(String(a));
  if (a >= 1) {
    const [ent, frac] = a.toFixed(2).split(".");
    return `${signe}${grouper(ent)}.${frac}`;
  }
  return signe + String(Number(a.toPrecision(3)));
}

const pluriel = (n, mot, motPluriel = `${mot}s`) => `${nombreDonnee(n)} ${n > 1 ? motPluriel : mot}`;

/** Pictogramme d'une figure écartée : un cadre d'image barré, dans le trait des icônes du jeu. */
const FIGURE_ECARTEE = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
  stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3.5" y="4.5" width="17" height="15" rx="2.5"/>
  <path d="M7 16l3.5-4 2.5 2.5 2-2 2 3.5"/><circle cx="9" cy="9" r="1.2"/><path d="M4 21L20 3"/></svg>`;

// ---------------------------------------------------------------------------
// Valeurs
// ---------------------------------------------------------------------------
// Une description de valeur vient du noyau, qui exécute le code du joueur : le serveur la reconstruit déjà selon un
// schéma fermé (rendu.completer), mais la page ne compte pas sur lui seul (R-SEC-23). Chaque champ est donc lu par
// les gardes ci-dessous : un champ absent ou d'un type faux donne un rendu sobre (texte vide, liste vide, forme
// omise), jamais une exception, « undefined » ni « [object Object] ».

/** Texte d'un champ : un texte tel quel, un nombre fini écrit, tout le reste vide. */
const texteSur = (x) => (typeof x === "string" ? x : (Number.isFinite(x) ? String(x) : ""));

/** Liste d'objets d'un champ : les éléments qui ne sont pas des objets sont retirés ; autre chose qu'une liste → vide. */
const objetsSurs = (x) => (Array.isArray(x) ? x.filter((e) => e && typeof e === "object") : []);

/** Forme d'un tableau : une ou deux dimensions entières positives, sinon null. */
function formeSure(x) {
  return Array.isArray(x) && (x.length === 1 || x.length === 2) && x.every((n) => Number.isInteger(n) && n >= 0) ? x : null;
}

function court(v) {
  if (!v || typeof v !== "object") return "";
  if (v.genre === "nombre") return `<span title="${esc(texteSur(v.exact))}">${esc(texteSur(v.texte))}</span>`;
  if (v.genre === "chaine") return `<span class="so-chaine">'${esc(texteSur(v.texte))}'</span>`;
  if (v.genre === "nan") return `<span class="so-nan" title="valeur manquante">NaN</span>`;
  return `<span class="so-litteral">${esc(texteSur(v.texte))}</span>`;
}

/** Dimensions d'un tableau pour son en-tête (« 891 lignes × 12 colonnes »), vide si la forme est illisible. */
function formeTableau(v) {
  const forme = formeSure(v.forme);
  if (!forme) return "";
  if (forme.length === 2) return `${pluriel(forme[0], "ligne")} × ${pluriel(forme[1], "colonne")}`;
  return pluriel(forme[0], "valeur");
}

function entete(type, morceaux, legende = "") {
  return `<div class="so-entete">${legende ? `<span class="legende">${esc(legende)}</span>` : ""}<span class="type">${esc(type)}</span>${morceaux
    .filter(Boolean).map((m) => `<span>${m}</span>`).join("<span>·</span>")}</div>`;
}

function puces(elements, cliquables = false) {
  return `<div class="so-puces">${objetsSurs(elements).map((e) => {
    const texte = texteSur(e.texte);
    return cliquables
      ? `<button type="button" class="so-puce" data-copier="${esc(texte)}" title="Copier le nom">${esc(texte)}</button>`
      : `<span class="so-puce"${e.exact ? ` title="${esc(texteSur(e.exact))}"` : ""}>${esc(texte)}</span>`;
  }).join("")}</div>`;
}

/** Une valeur décrite par le noyau, avec sa légende éventuelle (texte d'un print qui la précède). */
export function rendreValeur(v, legende = "") {
  if (!v || typeof v !== "object") return "";
  legende = texteSur(legende);
  switch (v.genre) {
    case "nombre":
      if (legende) return `<div class="so-kv"><span class="lib">${esc(legende)}</span><span class="val" title="${esc(texteSur(v.exact))}">${esc(texteSur(v.texte))}</span></div>`;
      return `<div class="so-nombre"><span class="val" title="${esc(texteSur(v.exact))}">${esc(texteSur(v.texte))}</span><span class="type">${esc(texteSur(v.type))}</span></div>`;
    case "chaine":
      return `<pre class="so-texte">${legende ? `${esc(legende)} ` : ""}<span class="so-chaine">'${esc(texteSur(v.texte))}'</span></pre>`;
    case "litteral":
      return `<div class="so-kv">${legende ? `<span class="lib">${esc(legende)}</span>` : ""}<span class="so-litteral">${esc(texteSur(v.texte))}</span></div>`;
    case "dict": {
      const lignes = objetsSurs(v.lignes);
      return `<div>${entete("dict", [pluriel(lignes.length, "clé")], legende)}<table class="so-dict"><tbody>${lignes
        .map((l) => `<tr><th>${esc(texteSur(l.cle))}</th><td>${court(l.valeur)}</td></tr>`).join("")}</tbody></table></div>`;
    }
    case "liste": {
      const elements = objetsSurs(v.elements);
      const textes = elements.every((e) => e.genre === "chaine");
      const corps = puces(elements);
      if (legende && elements.length <= 20) {
        return `<div class="so-kv"><span class="lib">${esc(legende)}</span>${corps}</div>`;
      }
      return `<div>${entete(texteSur(v.type), [pluriel(elements.length, "élément")], legende)}${textes ? corps : `<div class="so-array">${elements
        .map((e) => `<span${e.exact ? ` title="${esc(texteSur(e.exact))}"` : ""}>${e.genre === "chaine" ? `'${esc(texteSur(e.texte))}'` : esc(texteSur(e.texte))}</span>`).join("")}</div>`}</div>`;
    }
    case "array": {
      const elements = objetsSurs(v.elements);
      const forme = formeSure(v.forme);
      return `<div>${entete("array", [pluriel(forme ? forme[0] : elements.length, "valeur"), `<span class="dt">${esc(texteSur(v.dtype))}</span>`], legende)}<div class="so-array">${elements
        .map((e) => `<span${e.exact ? ` title="${esc(texteSur(e.exact))}"` : ""}>${e.genre === "nan" ? `<span class="so-nan">NaN</span>` : esc(texteSur(e.texte))}</span>`).join("")}</div></div>`;
    }
    case "tableau": {
      const forme = formeSure(v.forme);
      const coupe = Number.isInteger(v.coupe) && v.coupe > 0 && forme ? v.coupe : 0;
      const sorte = texteSur(v.sorte);
      const morceaux = [
        typeof v.nom === "string" ? `<span class="nom">${esc(v.nom)}</span>` : "",
        formeTableau(v),
        coupe ? `${pluriel(forme[0] - coupe, "ligne affichée", "lignes affichées")}` : "",
        typeof v.dtype === "string" && v.dtype && sorte !== "DataFrame" ? `<span class="dt">${esc(v.dtype)}</span>` : "",
      ];
      // v.html est construit par le serveur depuis la grille du tableau, chaque texte échappé (R-SEC-23) ;
      // le serveur retire tout HTML venu du noyau.
      return `<div>${entete(sorte, morceaux, legende)}<div class="so-df-boite">${typeof v.html === "string" ? v.html : ""}</div></div>`;
    }
    default:
      return `${legende ? `<div class="so-kv"><span class="lib">${esc(legende)}</span></div>` : ""}<pre class="so-repr">${esc(texteSur(v.texte))}</pre>`;
  }
}

/** Petite Series (12 valeurs au plus) : plusieurs à la suite s'affichent côte à côte. */
function petiteSerie(item) {
  const forme = formeSure(item?.valeur?.forme);
  return forme !== null && item.type === "objet" && item.valeur.genre === "tableau" && item.valeur.sorte === "Series" && forme[0] <= 12;
}

function rendreLigne(item) {
  const s = Array.isArray(item.segments) ? item.segments.filter((x) => x && typeof x === "object") : [];
  if (s.length === 2 && s[0].genre === "texte" && s[1].genre === "nombre") {
    return `<div class="so-kv"><span class="lib">${esc(s[0].texte)}</span><span class="val" title="${esc(s[1].exact)}">${esc(s[1].texte)}</span></div>`;
  }
  return `<div class="so-ligne">${s.map((x) => (x.genre === "nombre" ? `<span class="val" title="${esc(x.exact)}">${esc(x.texte)}</span>` : esc(x.texte))).join(" ")}</div>`;
}

// Chaque champ inséré dans le HTML passe par esc(), numéros compris : le serveur reconstruit déjà les sorties selon
// un schéma fermé (rendu.reprendre_sorties), la page ne compte pas sur lui seul (R-SEC-23).
/** Avertissement (R-ER-06) : la cellule a réussi ; ambre, ce que ça veut dire et s'il faut s'en soucier ; les
 * avertissements identiques sont déjà regroupés par le noyau (« ×12 »). Le message d'origine est replié. */
function rendreAvertissement(a) {
  return `<div class="so-avert"><span class="ico">⚠</span><div><b>Avertissement — ce n'est pas une erreur</b>${a.nombre > 1 ? `<span class="nb">×${esc(a.nombre)}</span>` : ""}
    <div class="av-titre">${esc(a.titre)}${a.ligne ? ` · ligne ${esc(a.ligne)}` : ""}</div>
    <p><strong>Ce que cela veut dire :</strong> ${explication(a.quoi)} ${explication(a.pourquoi)}</p>
    <p><strong>Faut-il s'en soucier ?</strong> ${explication(a.que_faire)}</p>${lienCours(a.cours)}
    <details class="av-message"><summary>Message de Python</summary><pre>${esc(a.categorie)} : ${esc(a.message)}</pre></details></div></div>`;
}

// ---------------------------------------------------------------------------
// Erreur
// ---------------------------------------------------------------------------
function ligneFautive(ligne, objet) {
  let code = esc(ligne.code || "");
  if (objet) {
    for (const variante of [objet, objet.replace(/^'(.*)'$/, '"$1"')]) {
      const e = esc(variante);
      if (code.includes(e)) { code = code.replace(e, `<mark>${e}</mark>`); break; }
    }
  }
  return `<div class="ligne-fautive"><span class="no">ligne ${esc(ligne.ligne)}</span><span>${code}</span></div>`;
}

/** Section de cours d'un thème : le catalogue donne parfois un thème (`T02`), le cours s'ouvre sur une section. */
const COURS_DU_THEME = { T02: "pd.selection", T03: "np.tableaux", T04: "pd.manquants", T05: "pd.groupby",
  T10: "prep.decoupage", T12: "clf.logistique" };
/** Sections de cours connues (compétence → `{libelle, cours}`, `cours` étant le thème qui l'enseigne), remplies par
 * `chargerSections`. Lues sans attendre par `lienCours` ; un lien rendu avant leur arrivée trouve son thème au clic. */
const sections = new Map();
let sectionsPromesse = null;

/** Charge une fois les sections de cours (`/api/competences`), pour « Revoir le cours : {section} » et l'adresse du
 * cours. Un échec n'est pas une erreur : le lien dit seulement « Revoir le cours », et la demande sera refaite. */
function chargerSections() {
  sectionsPromesse ??= api("/api/competences")
    .then((d) => { d.competences.forEach((c) => sections.set(c.id, c)); return sections; })
    .catch(() => { sectionsPromesse = null; return sections; });
  return sectionsPromesse;
}

/** Thème du cours qui enseigne `section` (`#/cours/{thème}/{section}`, R-CO-23), `null` s'il est inconnu. */
export async function themeDeSection(section) {
  return (sections.get(section) || (await chargerSections()).get(section))?.cours || null;
}

/** Lien « Revoir le cours : {section} » (R-ER-02), vide si l'erreur ne relève d'aucune notion. C'est un bouton : le
 * cours s'ouvre en panneau dans une mission, en pleine page ailleurs (voir `brancherSorties`). */
export function lienCours(id) {
  if (typeof id !== "string" || !id) return "";
  const section = COURS_DU_THEME[id] || id;
  const connue = sections.get(section);
  return `<div class="lien-cours"><button type="button" class="lien" data-cours="${esc(section)}" data-theme="${esc(connue?.cours || "")}">Revoir le cours${connue ? ` : ${esc(connue.libelle)}` : ""} →</button></div>`;
}

/** Texte d'une explication du catalogue (R-ER-04) : le Markdown en ligne d'`enLigne`, plus les termes du lexique
 * marqués `[[terme]]` ou `[[terme|forme affichée]]`, rendus soulignés avec leur infobulle (`brancherTermes`, R-CO-07).
 * Une marque à l'intérieur du code (`…`) reste du code : une valeur du joueur y est toujours citée. */
export function explication(texte) {
  return enLigne(texte).split(/(<code>[\s\S]*?<\/code>)/).map((morceau, i) => (i % 2 ? morceau
    : morceau.replace(/\[\[([^\[\]|<>]+?)(?:\|([^\[\]<>]+?))?\]\]/g,
      (_, terme, forme) => `<span class="terme" tabindex="0" data-terme="${terme.trim()}">${(forme || terme).trim()}</span>`)))
    .join("");
}

/**
 * Bloc d'une erreur expliquée (R-ER-01, R-ER-02, R-ER-11, maquette `erreurs.html`) : titre en langage courant, ce qui
 * s'est passé, pourquoi, comment avancer, la ligne en cause (surlignée aussi dans l'éditeur), les noms proches, le lien
 * de cours et celui du guide des erreurs, et le message d'origine de Python, replié. Tout est du texte échappé : le noyau
 * ne renvoie pas de HTML (R-ER-09).
 */
export function rendreErreur(e) {
  // Une erreur du noyau lui-même (redémarrage, M-NO-08, délai) n'a pas de lignes de cellule ni de message de Python.
  const duNoyau = e.type === "Noyau";
  const lignes = Array.isArray(e.lignes) ? e.lignes.filter((l) => l && typeof l === "object") : [];
  const derniere = lignes[lignes.length - 1];
  const objet = e.objet && !duNoyau ? ` · <code>${esc(String(e.objet).replace(/^'(.*)'$/, "$1"))}</code>` : "";
  const colonnes = e.colonnes?.length
    ? `<div class="etiq">Colonnes de ${e.df ? `<code>${esc(e.df)}</code>` : "la table"}</div>${puces(e.colonnes.map((c) => ({ genre: "chaine", texte: c })), true)}` : "";
  const sugg = e.suggestions?.length
    ? `<div class="suggestion">Vouliez-vous dire ${e.suggestions.map((s) => `<button type="button" class="so-puce" data-copier="${esc(s)}" title="Copier">${esc(s)}</button>`).join(" ou ")} ?</div>` : "";
  const levee = e.bibliotheque && derniere ? `<div class="levee">Levée par <b>${esc(e.bibliotheque)}</b>, à la ligne ${esc(derniere.ligne)} de votre cellule.</div>` : "";
  const internes = e.internes ? `\n(${e.internes} étape${e.internes > 1 ? "s" : ""} interne${e.internes > 1 ? "s" : ""} de ${e.bibliotheque || "bibliothèque"} masquée${e.internes > 1 ? "s" : ""})` : "";
  const python = duNoyau ? "" : `<details><summary>Message de Python</summary>
    <p>Python écrit ses erreurs en anglais : la dernière ligne est la plus utile.</p>
    <pre>${esc(String(e.trace || "").replace(/\n\s*\(.*masquée.*\)$/, ""))}${esc(internes)}\n${esc(`${e.type} : ${e.message}`)}</pre></details>`;
  const guide = e.guide ? `<div class="lien-cours"><a href="#/guide-erreurs/${esc(e.guide)}">Ouvrir le guide des erreurs</a></div>` : "";
  // Un refus du bac à sable (`bac` : M-NO-05, 07, 10, 15, déjà dans « Comment avancer »), comme un bac à sable qui
  // n'a pas pu être mis en place (`aide_bac` : M-NO-01, 02, 16), renvoie à la page qui dit ce que le bac à sable
  // protège (R-NO-13).
  const aide = (typeof e.bac === "string" && e.bac) || e.aide_bac === true
    ? `<p class="so-aide"><a href="${ADRESSE_AIDE_BAC}">${esc(TITRE_AIDE_BAC)} →</a></p>` : "";
  return `<div class="so-erreur" role="alert"><div class="titre"><span class="ico">!</span>${esc(e.titre)}${objet}</div>
    <dl><div><dt>Ce qui s'est passé</dt><dd>${explication(e.quoi)}</dd></div>
    <div><dt>Pourquoi c'est arrivé</dt><dd>${explication(e.pourquoi)}</dd></div>
    <div><dt>Comment avancer</dt><dd>${explication(e.que_faire)}</dd></div></dl>${aide}
    <div class="bloc">${derniere ? ligneFautive(derniere, typeof e.objet === "string" ? e.objet : "") : ""}${levee}${colonnes}${sugg}</div>
    ${lienCours(e.cours)}${duNoyau ? "" : guide}${python}</div>`;
}

// ---------------------------------------------------------------------------
// Ensemble des sorties d'une cellule
// ---------------------------------------------------------------------------
export function rendreSorties(res, { nomFigure = "figure" } = {}) {
  const blocs = [];
  const items = Array.isArray(res.sorties)
    ? objetsSurs(res.sorties) : (res.stdout ? [{ type: "texte", contenu: res.stdout }] : []);
  const techniques = [];
  for (let i = 0; i < items.length; i++) {
    const it = items[i];
    if (it.type === "texte") blocs.push(`<pre class="so-texte">${esc(String(it.contenu ?? "").replace(/\n$/, ""))}</pre>`);
    else if (it.type === "ligne") blocs.push(rendreLigne(it));
    else if (it.type === "avertissement") (it.technique ? techniques : blocs).push(rendreAvertissement(it));
    else if (it.type === "objet") {
      if (petiteSerie(it) && petiteSerie(items[i + 1] || {})) {
        const groupe = [];
        while (i < items.length && petiteSerie(items[i])) groupe.push(rendreValeur(items[i].valeur, items[i++].legende));
        i -= 1;
        blocs.push(`<div class="so-groupe">${groupe.join("")}</div>`);
      } else blocs.push(rendreValeur(it.valeur, it.legende));
    }
  }
  if (techniques.length) {
    blocs.push(`<details class="so-techniques"><summary>${pluriel(techniques.length, "avertissement technique", "avertissements techniques")} (bibliothèques)</summary>${techniques.join("")}</details>`);
  }
  const flux = blocs.splice(0, blocs.length);
  if (res.resultat) blocs.push(rendreValeur(res.resultat));
  // Une figure est un PNG en base64 vérifié par le serveur (R-SEC-22), ou la marque d'une figure écartée,
  // remplacée à sa place par son message (M-NO-09). Seules les images sont numérotées et comptées.
  let k = 0;
  (Array.isArray(res.figures) ? res.figures : []).forEach((f) => {
    if (typeof f !== "string") {
      blocs.push(`<div class="so-figure-ecartee" role="note">${FIGURE_ECARTEE}<span>${esc(texteSur(f?.message))}</span></div>`);
      return;
    }
    k += 1;
    blocs.push(`<div class="so-figure"><img alt="Figure ${k}" src="data:image/png;base64,${f}">
      <div class="actions"><button type="button" data-a="agrandir">⤢ Agrandir</button>
      <a download="${esc(nomFigure)}-${k}.png" href="data:image/png;base64,${f}">↓ Enregistrer l'image</a></div></div>`);
  });
  if (res.erreur) blocs.push(rendreErreur(res.erreur));
  const seulementTexte = items.length > 0 && items.every((x) => x.type === "texte");
  const lignesTexte = items.filter((x) => x.type === "texte").reduce((n, x) => n + String(x.contenu ?? "").replace(/\n$/, "").split("\n").length, 0);
  const html = (flux.length ? `<div class="flux">${flux.join("")}</div><div class="deplier" hidden><button type="button"></button></div>` : "")
    + blocs.join("");
  return {
    html,
    affichages: items.filter((x) => x.type !== "avertissement").length,
    avertissements: items.filter((x) => x.type === "avertissement")
      .reduce((n, x) => n + (Number.isInteger(x.nombre) && x.nombre > 0 ? x.nombre : 1), 0),
    figures: k,
    libelleRepli: seulementTexte ? `Afficher tout · ${pluriel(lignesTexte, "ligne")}` : `Afficher les ${items.length} affichages`,
  };
}

/** Les figures sont rendues à 144 dpi : affichées à moitié, elles restent nettes. */
export function ajusterFigures(conteneur) {
  conteneur.querySelectorAll(".so-figure img").forEach((img) => {
    const ajuster = () => {
      if (!img.naturalWidth) return;
      const voulue = img.naturalWidth / 2;
      img.style.width = `${Math.round(voulue)}px`;
      const sortie = img.closest(".sortie");
      const dispo = sortie ? sortie.clientWidth - 60 - 12 : voulue;
      img.closest(".so-figure").classList.toggle("pleine", dispo / voulue < 0.8);
    };
    if (img.complete && img.naturalWidth) ajuster(); else img.addEventListener("load", ajuster, { once: true });
  });
}

/**
 * Comportements des sorties (délégation, à brancher une fois) : lien de cours, infobulle des termes du lexique,
 * copie d'un nom, zoom d'une figure.
 *
 * `ouvrirCours(theme, section)` : ce que fait un lien « Revoir le cours » ; une mission ouvre le panneau latéral, pour
 * que le carnet et le noyau restent tels quels (R-CO-21). Sans lui, le cours s'ouvre en pleine page, dans la partie
 * ouverte s'il y en a une (`#/p/<id>/cours/…`), sinon hors partie (`#/cours/…`, R-CO-23).
 */
export function brancherSorties(conteneur, { ouvrirCours = null } = {}) {
  chargerSections();
  brancherTermes(conteneur);
  conteneur.addEventListener("click", async (e) => {
    const cours = e.target.closest("[data-cours]");
    if (cours) {
      const section = cours.dataset.cours;
      const theme = cours.dataset.theme || await themeDeSection(section);
      if (!theme) { toast(M_CO_02); return; }
      if (ouvrirCours) { ouvrirCours(theme, section); return; }
      const partie = /^#\/p\/([^/?]+)/.exec(location.hash);
      location.hash = `${partie ? `#/p/${partie[1]}` : "#"}/cours/${encodeURIComponent(theme)}/${encodeURIComponent(section)}`;
      return;
    }
    const copie = e.target.closest("[data-copier]");
    if (copie) {
      try { await navigator.clipboard.writeText(copie.dataset.copier); toast(`« ${copie.dataset.copier} » copié`); }
      catch { toast("Copie impossible : sélectionnez le nom à la main."); }
      return;
    }
    if (e.target.closest("[data-a=agrandir]")) {
      const src = e.target.closest(".so-figure").querySelector("img").src;
      const z = document.createElement("div");
      z.className = "zoom-figure";
      z.innerHTML = `<img alt="Figure agrandie" src="${src}">`;
      z.addEventListener("click", () => z.remove());
      document.body.appendChild(z);
    }
  });
}

export function duree(s) {
  if (s >= 60) return `${Math.floor(s / 60)} min ${String(Math.round(s % 60)).padStart(2, "0")} s`;
  if (s < 0.01) return "< 0,01 s";
  return `${nombre(s, s < 1 ? 2 : 1)} s`;
}
