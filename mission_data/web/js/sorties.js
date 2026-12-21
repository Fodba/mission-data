// Affichage des sorties d'une cellule (charte : graphisme/charte-sorties.md).
// Le noyau envoie des sorties typées (mission_data/rendu.py) ; ce module les met en page.
import { esc, enLigne, nombre, toast } from "./outils.js";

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
function court(v) {
  if (!v) return "";
  if (v.genre === "nombre") return `<span title="${esc(v.exact)}">${esc(v.texte)}</span>`;
  if (v.genre === "chaine") return `<span class="so-chaine">'${esc(v.texte)}'</span>`;
  if (v.genre === "nan") return `<span class="so-nan" title="valeur manquante">NaN</span>`;
  if (v.genre === "litteral") return `<span class="so-litteral">${esc(v.texte)}</span>`;
  return `<span class="so-litteral">${esc(v.texte)}</span>`;
}

function formeTableau(v) {
  if (v.sorte === "DataFrame" || (v.sorte === "array" && v.forme.length === 2)) {
    const [n, m] = v.forme;
    return `${pluriel(n, "ligne")} × ${pluriel(m, "colonne")}`;
  }
  return pluriel(v.forme[0], "valeur");
}

function entete(type, morceaux, legende = "") {
  return `<div class="so-entete">${legende ? `<span class="legende">${esc(legende)}</span>` : ""}<span class="type">${esc(type)}</span>${morceaux
    .filter(Boolean).map((m) => `<span>${m}</span>`).join("<span>·</span>")}</div>`;
}

function puces(elements, cliquables = false) {
  return `<div class="so-puces">${elements.map((e) => {
    const texte = e.genre === "chaine" ? e.texte : (e.texte ?? "");
    return cliquables
      ? `<button type="button" class="so-puce" data-copier="${esc(texte)}" title="Copier le nom">${esc(texte)}</button>`
      : `<span class="so-puce"${e.exact ? ` title="${esc(e.exact)}"` : ""}>${esc(texte)}</span>`;
  }).join("")}</div>`;
}

/** Une valeur décrite par le noyau, avec sa légende éventuelle (texte d'un print qui la précède). */
export function rendreValeur(v, legende = "") {
  if (!v) return "";
  switch (v.genre) {
    case "nombre":
      if (legende) return `<div class="so-kv"><span class="lib">${esc(legende)}</span><span class="val" title="${esc(v.exact)}">${esc(v.texte)}</span></div>`;
      return `<div class="so-nombre"><span class="val" title="${esc(v.exact)}">${esc(v.texte)}</span><span class="type">${esc(v.type)}</span></div>`;
    case "chaine":
      return `<pre class="so-texte">${legende ? `${esc(legende)} ` : ""}<span class="so-chaine">'${esc(v.texte)}'</span></pre>`;
    case "litteral":
      return `<div class="so-kv">${legende ? `<span class="lib">${esc(legende)}</span>` : ""}<span class="so-litteral">${esc(v.texte)}</span></div>`;
    case "dict":
      return `<div>${entete("dict", [pluriel(v.lignes.length, "clé")], legende)}<table class="so-dict"><tbody>${v.lignes
        .map((l) => `<tr><th>${esc(l.cle)}</th><td>${court(l.valeur)}</td></tr>`).join("")}</tbody></table></div>`;
    case "liste": {
      const textes = v.elements.every((e) => e.genre === "chaine");
      const corps = puces(v.elements);
      if (legende && v.elements.length <= 20) {
        return `<div class="so-kv"><span class="lib">${esc(legende)}</span>${corps}</div>`;
      }
      return `<div>${entete(v.type, [pluriel(v.elements.length, "élément")], legende)}${textes ? corps : `<div class="so-array">${v.elements
        .map((e) => `<span${e.exact ? ` title="${esc(e.exact)}"` : ""}>${e.genre === "chaine" ? `'${esc(e.texte)}'` : esc(e.texte)}</span>`).join("")}</div>`}</div>`;
    }
    case "array":
      return `<div>${entete("array", [pluriel(v.forme[0], "valeur"), `<span class="dt">${esc(v.dtype)}</span>`], legende)}<div class="so-array">${v.elements
        .map((e) => `<span${e.exact ? ` title="${esc(e.exact)}"` : ""}>${e.genre === "nan" ? `<span class="so-nan">NaN</span>` : esc(e.texte)}</span>`).join("")}</div></div>`;
    case "tableau": {
      const morceaux = [
        v.nom != null ? `<span class="nom">${esc(v.nom)}</span>` : "",
        formeTableau(v),
        v.coupe ? `${pluriel(v.forme[0] - v.coupe, "ligne affichée", "lignes affichées")}` : "",
        v.dtype && v.sorte !== "DataFrame" ? `<span class="dt">${esc(v.dtype)}</span>` : "",
      ];
      // v.html est construit par le serveur depuis la grille du tableau, chaque texte échappé (R-SEC-23) ;
      // le serveur retire tout HTML venu du noyau.
      return `<div>${entete(v.sorte === "array" ? "array" : v.sorte, morceaux, legende)}<div class="so-df-boite">${v.html}</div></div>`;
    }
    default:
      return `${legende ? `<div class="so-kv"><span class="lib">${esc(legende)}</span></div>` : ""}<pre class="so-repr">${esc(v.texte)}</pre>`;
  }
}

function petiteSerie(item) {
  return item.type === "objet" && item.valeur?.genre === "tableau" && item.valeur.sorte === "Series" && item.valeur.forme[0] <= 12;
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
function rendreAvertissement(a) {
  return `<div class="so-avert"><span class="ico">⚠</span><div><b>Avertissement${a.ligne ? ` · ligne ${esc(a.ligne)}` : ""}</b>
    <span class="cat">${esc(a.categorie)}</span>${a.nombre > 1 ? `<span class="nb">×${esc(a.nombre)}</span>` : ""}<div>${esc(a.message)}</div></div></div>`;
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

export function rendreErreur(e) {
  // Une erreur du noyau lui-même (redémarrage, M-NO-08, délai) n'a pas de lignes de cellule.
  const lignes = Array.isArray(e.lignes) ? e.lignes.filter((l) => l && typeof l === "object") : [];
  const derniere = lignes[lignes.length - 1];
  const titre = e.explication || e.titre !== e.type ? esc(e.titre) : `${esc(e.type)}`;
  const objet = e.objet ? `<code>${esc(e.objet)}</code>` : "";
  const colonnes = e.colonnes?.length
    ? `<div class="etiq">Colonnes de ${e.df ? `<code>${esc(e.df)}</code>` : "la table"}</div>${puces(e.colonnes.map((c) => ({ genre: "chaine", texte: c })), true)}` : "";
  const sugg = e.suggestions?.length
    ? `<div class="suggestion">Vouliez-vous dire ${e.suggestions.map((s) => `<button type="button" class="so-puce" data-copier="${esc(s)}" title="Copier">${esc(s)}</button>`).join(" ou ")} ?</div>` : "";
  const expl = e.explication ? `<p>${enLigne(e.explication)}</p>` : `<p>${esc(e.message)}</p>`;
  const internes = e.internes ? `\n(${e.internes} étape${e.internes > 1 ? "s" : ""} interne${e.internes > 1 ? "s" : ""} de ${e.bibliotheque || "bibliothèque"} masquée${e.internes > 1 ? "s" : ""})` : "";
  return `<div class="so-erreur"><div class="titre"><span class="ico">!</span>${titre}${objet ? ` : ${objet}` : ""}</div>
    ${expl}<div class="bloc">${derniere ? ligneFautive(derniere, typeof e.objet === "string" ? e.objet : "") : ""}${colonnes}${sugg}</div>
    <details><summary>Détails techniques · ${esc(e.type)}</summary><pre>${esc(`${e.type} : ${e.message}`)}\n${esc(String(e.trace || "").replace(/\n\s*\(.*masquée.*\)$/, ""))}${esc(internes)}</pre></details></div>`;
}

// ---------------------------------------------------------------------------
// Ensemble des sorties d'une cellule
// ---------------------------------------------------------------------------
export function rendreSorties(res, { nomFigure = "figure" } = {}) {
  const blocs = [];
  const items = res.sorties || (res.stdout ? [{ type: "texte", contenu: res.stdout }] : []);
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
  (res.figures || []).forEach((f) => {
    if (typeof f !== "string") {
      blocs.push(`<div class="so-figure-ecartee" role="note">${FIGURE_ECARTEE}<span>${esc(f?.message || "")}</span></div>`);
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
    avertissements: items.filter((x) => x.type === "avertissement").reduce((n, x) => n + x.nombre, 0),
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

/** Comportements des sorties : copie d'un nom, zoom d'une figure (délégation, à brancher une fois). */
export function brancherSorties(conteneur) {
  conteneur.addEventListener("click", async (e) => {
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
