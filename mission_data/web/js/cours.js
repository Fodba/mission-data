// Les cours du jeu (docs/specs/cours.md, EF-15) : bibliothèque, lexique, lecture pleine page et panneau latéral.
//
// Tout ce qui vient du fichier d'un cours est traité comme une donnée non fiable (R-SEC-14, R-CO-31) : le Markdown
// restreint est analysé ici et construit par le DOM (`textContent`, propriétés), jamais par `innerHTML`. Un lien n'est
// admis que vers un cours du jeu, une image que sous `/static/cours/figures/` (nom conforme), les autres s'affichent en
// texte. Le jeu se joue sans cours (R-CO-24) : un cours illisible affiche M-CO-01, une sortie manquante M-CO-06.
import { api, el, toast, SessionExpiree } from "./outils.js";
import { rendreSorties, brancherSorties } from "./sorties.js";
import { creerLecteur } from "./editeur.js";
import { majBarre } from "./app.js";

const M_CO_01 = "Ce cours n'est pas disponible. Les missions restent jouables.";
const M_CO_03 = "Code copié.";
const M_CO_04 = (texte) => `Aucune section ni aucun mot du lexique ne parle de « ${texte} ».`;
const M_CO_05 = "Exemple ajouté à la fin de votre carnet. Il travaille sur les données du cours : adaptez les noms de colonnes avant de l'exécuter.";
const M_CO_05_CHEMIN = "Exemple ajouté à la fin de votre carnet. Le fichier du cours y est remplacé par CHEMIN, le fichier de votre mission : adaptez les noms de colonnes avant de l'exécuter.";
const M_CO_06 = "Résultat de cet exemple indisponible.";

const NOM_IMAGE = /^[a-z0-9][a-z0-9-]*\.png$/;
const LIEN_COURS = /^#\/cours\/[a-z]+(\/[A-Za-z0-9._-]+)?$/;
const MARQUE = /\[\[([^\[\]|]+?)(?:\|([^\[\]]+?))?\]\]/g;
const INLINE = /!\[([^\]]*)\]\(([^)]*)\)|\[\[([^\[\]|]+?)(?:\|([^\[\]]+?))?\]\]|\[([^\]]*)\]\(([^)]*)\)|`([^`]+)`|\*\*([^*]+)\*\*/g;

/** Texte sans accents ni casse, pour la recherche (R-CO-22). */
const simple = (t) => String(t ?? "").normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();

/** Début d'adresse selon le contexte : `#` hors partie, `#/p/<pid>` dans une partie. */
const prefixe = (pid) => (pid ? `#/p/${pid}` : "#");

// -- Données partagées ---------------------------------------------------------------------------------------------
let lexiquePromesse = null;
let bibliothequePromesse = null;
const coursEnCache = new Map();

/** Lexique du joueur, `Map` terme en minuscules → entrée ; vide si le lexique est illisible (le cours reste lisible). */
function chargerLexique() {
  lexiquePromesse ??= api("/api/lexique").then((d) => new Map(d.termes.map((t) => [t.terme.toLowerCase(), t])))
    .catch((e) => { if (e instanceof SessionExpiree) throw e; return new Map(); });
  return lexiquePromesse;
}

/** Bibliothèque : les 6 étapes et leurs thèmes (cache de la session de la page). */
function chargerBibliotheque() {
  bibliothequePromesse ??= api("/api/cours").catch((e) => { bibliothequePromesse = null; throw e; });
  return bibliothequePromesse;
}

/** Un cours (texte, sorties, « Dans le jeu »). Le fichier est relu par le serveur à chaque requête : pas de cache
 * côté page pour la lecture, seulement pour l'index de recherche. */
const chargerCours = (cid) => api(`/api/cours/${encodeURIComponent(cid)}`);

/** Maîtrise de chaque compétence (0 à 1) et missions de la partie ouverte ; `null` hors partie ou si illisible. */
async function chargerPartie(pid) {
  if (!pid) return null;
  try {
    const c = await api(`/api/parties/${encodeURIComponent(pid)}`);
    const niveaux = {};
    for (const d of c.competences) for (const k of d.competences) niveaux[k.id] = k.niveau;
    return { partie: c.partie, niveaux };
  } catch (e) {
    if (e instanceof SessionExpiree) throw e;
    return null;
  }
}

// -- Analyse du Markdown restreint ----------------------------------------------------------------------------------
/**
 * Découpe un cours en `{titre, sections: [{ancre, titre, blocs}]}`. Blocs : `{type: "h3", texte}`, `{type: "p",
 * texte}`, `{type: "ul", items}` et `{type: "cellule", code, illustratif, rang}` (`rang` : numéro de la cellule
 * exécutable, pour retrouver sa sortie). Toute autre ligne est du texte : rien n'est interprété comme du HTML.
 */
export function analyser(texte) {
  const lignes = String(texte).replace(/\r/g, "").split("\n");
  const cours = { titre: "", sections: [] };
  let section = null;
  let paragraphe = [];
  let liste = null;
  let rang = 0;
  const fermer = () => {
    if (section && paragraphe.length) section.blocs.push({ type: "p", texte: paragraphe.join(" ") });
    if (section && liste) section.blocs.push({ type: "ul", items: liste });
    paragraphe = [];
    liste = null;
  };
  for (let i = 0; i < lignes.length; i++) {
    const l = lignes[i];
    const ouverture = /^```python( illustratif)?\s*$/.exec(l);
    if (ouverture) {
      fermer();
      const code = [];
      i++;
      while (i < lignes.length && !/^```\s*$/.test(lignes[i])) code.push(lignes[i++]);
      if (section) {
        const illustratif = Boolean(ouverture[1]);
        section.blocs.push({ type: "cellule", code: code.join("\n"), illustratif, rang: illustratif ? -1 : rang++ });
      }
      continue;
    }
    const titreSection = /^## (.+?) \{#([^}\s]+)\}\s*$/.exec(l);
    if (l.startsWith("# ")) { fermer(); cours.titre = l.slice(2).trim(); }
    else if (titreSection) { fermer(); section = { titre: titreSection[1].trim(), ancre: titreSection[2], blocs: [] }; cours.sections.push(section); }
    else if (l.startsWith("### ")) { fermer(); if (section) section.blocs.push({ type: "h3", texte: l.slice(4).trim() }); }
    else if (/^\s*([-*]|\d+\.) /.test(l)) { if (paragraphe.length) fermer(); (liste ??= []).push(l.replace(/^\s*([-*]|\d+\.) /, "")); }
    else if (!l.trim()) fermer();
    else { if (liste) fermer(); paragraphe.push(l.trim()); }
  }
  fermer();
  return cours;
}

// -- Rendu du texte --------------------------------------------------------------------------------------------------
/** Définition d'un terme sans ses marques `[[…]]` (texte brut, pour l'infobulle). */
const sansMarques = (t) => String(t ?? "").replace(MARQUE, (_, a, b) => b || a);

let bulle = null;
let minuterieBulle = null;

/** Infobulle unique (`role="tooltip"`) : définition, analogie et lien vers le lexique (R-CO-07). */
function bulleLexique() {
  if (bulle) return bulle;
  bulle = el(`<div class="info-terme" role="tooltip" hidden></div>`);
  document.body.appendChild(bulle);
  bulle.addEventListener("mouseenter", () => clearTimeout(minuterieBulle));
  bulle.addEventListener("mouseleave", cacherBulle);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") bulle.hidden = true; });
  return bulle;
}

function cacherBulle() {
  clearTimeout(minuterieBulle);
  minuterieBulle = setTimeout(() => { if (bulle) bulle.hidden = true; }, 180);
}

/** Montre l'infobulle de `entree` sous `cible`, dans la fenêtre. */
function montrerBulle(cible, entree, pid) {
  clearTimeout(minuterieBulle);
  const b = bulleLexique();
  b.replaceChildren();
  const titre = document.createElement("strong");
  titre.textContent = entree.terme;
  const definition = document.createElement("p");
  definition.textContent = sansMarques(entree.definition);
  b.append(titre, definition);
  if (entree.analogie) {
    const analogie = document.createElement("p");
    analogie.className = "analogie";
    analogie.textContent = sansMarques(entree.analogie);
    b.append(analogie);
  }
  const lien = document.createElement("a");
  lien.href = `${prefixe(pid)}/cours/lexique?terme=${encodeURIComponent(entree.terme)}`;
  lien.textContent = "Voir dans le lexique";
  b.append(lien);
  b.hidden = false;
  const r = cible.getBoundingClientRect();
  const largeur = b.offsetWidth;
  b.style.left = `${Math.max(8, Math.min(window.innerWidth - largeur - 8, r.left))}px`;
  const dessous = r.bottom + 6 + b.offsetHeight < window.innerHeight;
  b.style.top = `${dessous ? r.bottom + 6 : Math.max(8, r.top - b.offsetHeight - 6)}px`;
}

/**
 * Infobulle des termes du lexique rendus hors d'un cours (`<span class="terme" data-terme="…">`, explications des
 * erreurs : R-ER-04), par délégation sur `conteneur`. Même bulle qu'un cours ; son lien mène au lexique de la partie
 * ouverte s'il y en a une. Un terme absent du lexique (ou un lexique illisible) reste du texte souligné, sans bulle.
 */
export function brancherTermes(conteneur) {
  const terme = (e) => e.target.closest?.(".terme[data-terme]");
  const montrer = async (e) => {
    const cible = terme(e);
    if (!cible) return;
    const entree = (await chargerLexique()).get(cible.dataset.terme.toLowerCase());
    if (entree) montrerBulle(cible, entree, /^#\/p\/([^/?]+)/.exec(location.hash)?.[1] || null);
  };
  const cacher = (e) => { if (terme(e)) cacherBulle(); };
  conteneur.addEventListener("mouseover", montrer);
  conteneur.addEventListener("focusin", montrer);
  conteneur.addEventListener("mouseout", cacher);
  conteneur.addEventListener("focusout", cacher);
}

/**
 * Texte en ligne d'un cours, construit par le DOM : code, gras, termes du lexique (soulignés en pointillé, avec
 * infobulle), liens vers un cours du jeu, schémas. Tout le reste est du texte.
 */
export function rendreEnLigne(texte, ctx) {
  const frag = document.createDocumentFragment();
  let depart = 0;
  for (const m of texte.matchAll(INLINE)) {
    if (m.index > depart) frag.append(texte.slice(depart, m.index));
    depart = m.index + m[0].length;
    if (m[0].startsWith("![")) {
      const nom = m[2].trim();
      if (NOM_IMAGE.test(nom)) {
        const img = document.createElement("img");
        img.className = "schema";
        img.src = `/static/cours/figures/${nom}`;
        img.alt = m[1];
        frag.append(img);
      } else frag.append(m[1]);
    } else if (m[3] !== undefined) {
      const entree = ctx.lexique.get(m[3].trim().toLowerCase());
      const forme = (m[4] || m[3]).trim();
      if (!entree) { frag.append(forme); continue; }
      const terme = document.createElement("span");
      terme.className = "terme";
      terme.tabIndex = 0;
      terme.textContent = forme;
      terme.addEventListener("mouseenter", () => montrerBulle(terme, entree, ctx.pid));
      terme.addEventListener("focus", () => montrerBulle(terme, entree, ctx.pid));
      terme.addEventListener("mouseleave", cacherBulle);
      terme.addEventListener("blur", cacherBulle);
      frag.append(terme);
    } else if (m[5] !== undefined) {
      const cible = m[6].trim();
      if (LIEN_COURS.test(cible)) {
        const a = document.createElement("a");
        a.href = `${prefixe(ctx.pid)}${cible.slice(1)}`;
        a.textContent = m[5];
        frag.append(a);
      } else frag.append(m[5]);
    } else if (m[7] !== undefined) {
      const c = document.createElement("code");
      c.textContent = m[7];
      frag.append(c);
    } else {
      const g = document.createElement("strong");
      g.textContent = m[8];
      frag.append(g);
    }
  }
  if (depart < texte.length) frag.append(texte.slice(depart));
  return frag;
}

/** Élément `tag` avec un texte en ligne. */
function bloc(tag, texte, ctx, classe = "") {
  const n = document.createElement(tag);
  if (classe) n.className = classe;
  n.append(rendreEnLigne(texte, ctx));
  return n;
}

// -- Cellules et sorties -----------------------------------------------------------------------------------------
/** Copie un texte dans le presse-papiers ; M-CO-03 si cela a marché. */
async function copier(texte) {
  try {
    await navigator.clipboard.writeText(texte);
    toast(M_CO_03);
  } catch {
    toast("Copie impossible : sélectionnez le code à la main.");
  }
}

/**
 * Sorties pré-calculées d'une cellule : textes et valeurs par `rendreSorties`, figures en images du serveur.
 * Les figures ne passent pas par `ajusterFigures` (carnet : moitié de la largeur naturelle, environ 430 px) : dans un
 * cours, la figure est l'objet de la lecture, elle prend toute la largeur de la colonne (style `.sortie-cours`).
 * Rendues à 144 dpi et 800 à 915 px de large, elles restent nettes et leurs graduations dépassent 10 px à l'écran.
 */
function rendreSortie(entree, cid) {
  const zone = document.createElement("div");
  zone.className = "sortie-cours";
  const r = rendreSorties({ sorties: entree.sorties, resultat: entree.resultat, figures: [], erreur: null });
  zone.innerHTML = r.html; // construit par sorties.js : chaque texte y est échappé (R-SEC-23)
  (entree.figures || []).forEach((nom, k) => {
    if (typeof nom !== "string" || !NOM_IMAGE.test(nom)) return;
    const fig = document.createElement("div");
    fig.className = "so-figure";
    const img = document.createElement("img");
    img.src = `/static/cours/sorties/${cid}/${nom}`;
    img.alt = `Figure ${k + 1}`;
    const actions = el(`<div class="actions"><button type="button" data-a="agrandir">⤢ Agrandir</button></div>`);
    fig.append(img, actions);
    zone.append(fig);
  });
  brancherSorties(zone);
  return zone;
}

// Fichiers d'exemple lus par les cours, ceux de `exemples/` (R-CO-12), écrits entre guillemets simples ou doubles.
// Un fichier que le cours écrit puis relit (`fumeurs.csv`) n'en fait pas partie : il reste tel quel dans la copie.
const FICHIER_DU_COURS = /(["'])(assurance|titanic|ventes)\.csv\1/g;

// Nom affecté par une lecture remplacée, une ligne à la fois (`df = pd.read_csv(CHEMIN…`, même indentée). Les blancs
// sont des espaces ou tabulations, jamais des fins de ligne, pour qu'une affectation ne s'étende pas sur la ligne
// suivante ; une lecture sans affectation (`print(pd.read_csv(CHEMIN))`) n'a pas de nom et ne compte pas.
const NOM_LU = /^[ \t]*([A-Za-z_]\w*)[ \t]*=[ \t]*pd\.read_csv\(CHEMIN/gm;

/** Noms entre guillemets français, joints par « et » : `« t » et « v »` (lignes de commentaire de R-CO-15). */
function citer(noms) {
  return noms.map((n) => `« ${n} »`).join(" et ");
}

/**
 * Texte de la cellule ajoutée au carnet par « Copier dans mon carnet » (R-CO-15) : l'en-tête d'exemple, puis le code
 * du cours où chaque fichier d'exemple lu devient `CHEMIN`, le fichier de la mission ouverte (défini par le noyau de
 * la partie). Le joueur obtient ainsi un exemple qui lit déjà ses données ; seuls les noms de colonnes restent à
 * adapter. Une ligne de commentaire nomme le fichier remplacé, pour que le lien avec le cours reste lisible.
 * Une ligne « Attention » cite ensuite les variables que la cellule réaffecte en lisant `CHEMIN` : exécutée (même par
 * « Tout exécuter », puisqu'elle est à la fin du carnet), elle remplacerait sans le dire le `df` du joueur ou celui,
 * nettoyé, de la mission par le fichier abîmé. Une seule ligne pour tous les noms, dans l'ordre, sans doublon.
 * Rend `{ texte, remplace }`, `remplace` vrai si au moins un fichier a été remplacé (message M-CO-05 à choisir).
 */
function celluleCopiee(code, titre) {
  const fichiers = [...new Set([...code.matchAll(FICHIER_DU_COURS)].map((m) => `${m[2]}.csv`))];
  const substitue = code.replace(FICHIER_DU_COURS, "CHEMIN");
  const lus = [...new Set([...substitue.matchAll(NOM_LU)].map((m) => m[1]))];
  const lignes = [`# Exemple du cours « ${titre} » : adaptez les noms de colonnes à votre fichier`];
  if (fichiers.length) {
    const pluriel = fichiers.length > 1;
    lignes.push(`# ${citer(fichiers)} (${pluriel ? "fichiers" : "fichier"} du cours) ${pluriel ? "sont remplacés" : "est remplacé"} par CHEMIN, le fichier de votre mission`);
  }
  if (lus.length) {
    lignes.push(`# Attention : exécutée, cette cellule remplace ${citer(lus)} par le fichier de votre mission tel qu'il est, avant nettoyage.`);
  }
  lignes.push(substitue);
  return { texte: lignes.join("\n"), remplace: fichiers.length > 0 };
}

/** Cellule de cours : code en lecture seule, boutons de copie, sortie pré-calculée ou M-CO-06. */
function rendreCellule(b, cours, ctx) {
  const noeud = el(`<div class="cellule-cours"><div class="barre-cellule"><span class="etiquette"></span><div class="actions"></div></div>
    <div class="code-cours"></div></div>`);
  noeud.querySelector(".etiquette").textContent = b.illustratif ? "Python · exemple à titre d'illustration, non exécuté" : "Python";
  const actions = noeud.querySelector(".actions");
  const bouton = (texte, action) => {
    const n = document.createElement("button");
    n.type = "button";
    n.className = "btn petit discret";
    n.textContent = texte;
    n.addEventListener("click", action);
    actions.append(n);
  };
  bouton("Copier", () => copier(b.code));
  if (ctx.ajouter) {
    bouton("Copier dans mon carnet", () => {
      const { texte, remplace } = celluleCopiee(b.code, cours.titre);
      ctx.ajouter(texte);
      toast(remplace ? M_CO_05_CHEMIN : M_CO_05, remplace ? 6000 : 4200); // message plus long : affiché plus longtemps
    });
  }
  creerLecteur(noeud.querySelector(".code-cours"), b.code);
  if (!b.illustratif) {
    const entree = ctx.sorties[b.rang];
    if (entree) noeud.append(rendreSortie(entree, cours.id));
    else noeud.append(el(`<div class="sortie-cours indisponible"></div>`));
    if (!entree) noeud.lastElementChild.textContent = M_CO_06;
  }
  return noeud;
}

// -- Lecture d'un cours --------------------------------------------------------------------------------------------
const ETIQUETTES_PARTIE = { "L'essentiel": "essentiel", "En pratique": "pratique", "Le piège": "piege", "À retenir": "retenir" };

/** « Dans le jeu » (R-CO-09) : missions qui travaillent la compétence, et maîtrise dans la partie ouverte. */
function rendreDansLeJeu(ancre, ctx) {
  const d = ctx.dansLeJeu?.[ancre];
  const zone = el(`<div class="dans-le-jeu"><h3>Dans le jeu</h3></div>`);
  const missions = d?.missions || [];
  if (missions.length) {
    const liste = document.createElement("ul");
    for (const m of missions) {
      const li = document.createElement("li");
      if (ctx.pid) {
        const a = document.createElement("a");
        a.href = `#/p/${ctx.pid}/m/${m.id}`;
        a.textContent = m.titre;
        li.append(a);
      } else li.textContent = m.titre;
      liste.append(li);
    }
    zone.append(liste);
  } else zone.append(el(`<p class="muet">Aucune mission ne travaille encore cette compétence.</p>`));
  const niveau = ctx.niveaux?.[ancre];
  if (ctx.pid && niveau !== undefined && niveau !== null) {
    zone.append(el(`<p class="maitrise">Votre maîtrise : <strong>${Math.round(100 * niveau)} %</strong></p>`));
  }
  return zone;
}

/** Section d'un cours : titre, sous-parties, cellules, « Dans le jeu » ; `suivante` : lien vers la section d'après. */
function rendreSection(s, cours, ctx, precedente, suivante) {
  const section = document.createElement("section");
  section.className = "section-cours";
  section.id = `section-${s.ancre}`;
  const titre = document.createElement("h2");
  titre.textContent = s.titre;
  section.append(titre);
  let encours = null;
  for (const b of s.blocs) {
    if (b.type === "h3") {
      encours = document.createElement("div");
      encours.className = `partie-cours ${ETIQUETTES_PARTIE[b.texte] || ""}`;
      const h = document.createElement("h3");
      h.textContent = b.texte;
      encours.append(h);
      section.append(encours);
      continue;
    }
    const cible = encours || section;
    if (b.type === "p") cible.append(bloc("p", b.texte, ctx));
    else if (b.type === "ul") {
      const ul = document.createElement("ul");
      for (const x of b.items) ul.append(bloc("li", x, ctx));
      cible.append(ul);
    } else cible.append(rendreCellule(b, cours, ctx));
  }
  if (s.ancre !== "intro" && s.ancre !== "sources") section.append(rendreDansLeJeu(s.ancre, ctx));
  if (ctx.navigation && s.ancre !== "sources") {
    const nav = el(`<div class="nav-sections"></div>`);
    const lien = (cible, texte, classe) => {
      const a = document.createElement("a");
      a.href = `${prefixe(ctx.pid)}/cours/${cours.id}/${cible.ancre}`;
      a.className = classe;
      a.textContent = texte;
      nav.append(a);
    };
    if (precedente) lien(precedente, `← Section précédente : ${precedente.titre}`, "prec");
    if (suivante) lien(suivante, `Section suivante : ${suivante.titre} →`, "suiv");
    section.append(nav);
  }
  return section;
}

/** Corps de lecture d'un cours (`article`), partagé par la pleine page et le panneau. */
function rendreCours(donnees, ctx, etape) {
  const cours = analyser(donnees.texte);
  cours.id = donnees.id;
  cours.titre = donnees.titre || cours.titre;
  ctx.sorties = donnees.sorties || [];
  ctx.dansLeJeu = donnees.dans_le_jeu;
  const article = document.createElement("article");
  article.className = "cours-lecture";
  if (etape) article.append(el(`<div class="sur-titre">${""}</div>`));
  if (etape) article.firstElementChild.textContent = etape;
  const h1 = document.createElement("h1");
  h1.textContent = cours.titre;
  article.append(h1);
  const lisibles = cours.sections.filter((s) => s.ancre !== "sources");
  cours.sections.forEach((s) => {
    const i = lisibles.indexOf(s);
    article.append(rendreSection(s, cours, ctx, i > 0 ? lisibles[i - 1] : null, i >= 0 && i < lisibles.length - 1 ? lisibles[i + 1] : null));
  });
  return { cours, article };
}

/** Message affiché quand un cours n'est pas lisible : M-CO-01, sans détail technique (R-CO-24). */
function messageIndisponible(pid) {
  return el(`<div class="carte cours-indisponible" role="status"><p>${M_CO_01}</p>
    <a class="btn" href="${prefixe(pid)}/cours">Revenir aux cours</a></div>`);
}

/** Étape de la bibliothèque qui contient le thème `cid`, et thème suivant dans l'ordre. */
function situer(biblio, cid) {
  const themes = biblio.etapes.flatMap((e) => e.themes.map((t) => ({ ...t, etape: e.nom })));
  const i = themes.findIndex((t) => t.id === cid);
  return { etape: i >= 0 ? themes[i].etape : "", suivant: i >= 0 ? themes[i + 1] || null : null };
}

/**
 * Marque `ancre` comme section courante du sommaire (`aria-current`, R-CO-23) et recopie son nom sur le bouton
 * « Sections » qui replie le sommaire en fenêtre étroite : le lecteur voit où il est sans ouvrir la liste.
 */
function marquer(sommaire, ancre) {
  if (!sommaire) return;
  sommaire.querySelectorAll("a[data-ancre]").forEach((a) => {
    if (a.dataset.ancre !== ancre) { a.removeAttribute("aria-current"); return; }
    a.setAttribute("aria-current", "location");
    const nom = sommaire.querySelector(".section-courante");
    if (nom) nom.textContent = a.textContent;
  });
}

/** Scrolle jusqu'à la section `ancre` (ou en haut) et marque le sommaire. */
function aller(racine, ancre, sommaire) {
  const cible = ancre ? racine.querySelector(`#section-${CSS.escape(ancre)}`) : null;
  if (cible) cible.querySelector("h2")?.scrollIntoView({ block: "start" });
  marquer(sommaire, ancre || "intro");
}

/** Hauteur de la ligne de lecture, en part de la fenêtre : la section lue est celle que cette ligne traverse. */
const LIGNE_DE_LECTURE = 0.4;

/**
 * Sommaire de la lecture pleine page : « Tous les cours », puis les sections. En grande fenêtre, c'est la colonne
 * collante de gauche ; jusqu'à 900 px, une bande collante sous la barre du haut (style `.sommaire`), où la liste se
 * replie derrière le bouton « Sections » qui porte le nom de la section lue (Grapho, défaut 4 du 2026-12-23).
 */
function creerSommaire(cours, cid, pid) {
  const sommaire = el(`<nav class="sommaire" aria-label="Sommaire"><a class="retour-cours">← Tous les cours</a>
    <div class="sur-titre">Sommaire</div>
    <button type="button" class="bouton-sections" aria-expanded="false" aria-controls="sections-du-cours">
      <span class="etiquette-sections">Sections</span><span class="section-courante"></span>
      <svg viewBox="0 0 12 12" width="12" height="12" aria-hidden="true"><path d="M2.5 4.5 6 8l3.5-3.5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>
    </button>
    <div class="liste-sections" id="sections-du-cours"></div></nav>`);
  sommaire.querySelector(".retour-cours").href = `${prefixe(pid)}/cours`;
  const liste = sommaire.querySelector(".liste-sections");
  for (const s of cours.sections) {
    const a = document.createElement("a");
    a.href = `${prefixe(pid)}/cours/${cid}/${s.ancre}`;
    a.dataset.ancre = s.ancre;
    a.textContent = s.ancre === "intro" ? "Ouverture" : s.titre;
    liste.append(a);
  }
  return sommaire;
}

/** Page de lecture `#/cours/<id>[/<ancre>]` (R-CO-23) : sommaire, notebook, sorties, « Dans le jeu », navigation. */
export async function pageCours(app, cid, ancre, pid = null) {
  const [partie, lexique, biblio] = await Promise.all([chargerPartie(pid), chargerLexique(), chargerBibliotheque().catch(() => null)]);
  majBarre(pid && partie ? { partie: partie.partie, onglet: "cours", xp: partie.partie.xp } : { cours: true });
  let donnees;
  try {
    donnees = await chargerCours(cid);
  } catch (e) {
    if (e instanceof SessionExpiree) throw e;
    app.replaceChildren(el(`<div class="page"></div>`));
    app.firstElementChild.append(messageIndisponible(pid));
    return null;
  }
  const ctx = { lexique, pid, niveaux: partie?.niveaux, navigation: true, ajouter: null };
  const lieu = biblio ? situer(biblio, cid) : { etape: "", suivant: null };
  const { cours, article } = rendreCours(donnees, ctx, lieu.etape);
  const page = el(`<div class="cours-page"></div>`);
  const sommaire = creerSommaire(cours, cid, pid);
  page.append(sommaire);
  if (lieu.suivant) {
    const fin = el(`<div class="nav-sections fin"></div>`);
    const a = document.createElement("a");
    a.className = "suiv";
    a.href = `${prefixe(pid)}/cours/${lieu.suivant.id}`;
    a.textContent = `Thème suivant : ${lieu.suivant.titre} →`;
    fin.append(a);
    article.append(fin);
  }
  page.append(article);
  app.replaceChildren(page);
  aller(page, ancre, sommaire);
  // Section désignée (adresse, sommaire) : elle reste marquée tant que la page n'a pas bougé depuis, même si elle est
  // trop courte, ou trop près de la fin, pour que la ligne de lecture la traverse.
  let visee = { ancre: ancre || "intro", y: scrollY };

  const bouton = sommaire.querySelector(".bouton-sections");
  const deplier = (oui) => {
    sommaire.classList.toggle("ouvert", oui);
    bouton.setAttribute("aria-expanded", String(oui));
  };
  bouton.addEventListener("click", () => deplier(!sommaire.classList.contains("ouvert")));
  // Le sommaire défile sans quitter la page : l'adresse suit la section, sans rejouer le routeur.
  sommaire.addEventListener("click", (e) => {
    const a = e.target.closest("a[data-ancre]");
    if (!a) return;
    e.preventDefault();
    history.replaceState(null, "", a.getAttribute("href"));
    aller(page, a.dataset.ancre, sommaire);
    visee = { ancre: a.dataset.ancre, y: scrollY };
    deplier(false);
  });
  const horsDuSommaire = (e) => { if (!sommaire.contains(e.target)) deplier(false); };
  const replierSurEchap = (e) => {
    if (e.key !== "Escape" || !sommaire.classList.contains("ouvert")) return;
    deplier(false);
    bouton.focus();
  };
  document.addEventListener("click", horsDuSommaire);
  document.addEventListener("keydown", replierSurEchap);

  // Repère actif (Grapho, mineur M-G2) : recalculé à chaque défilement, et non observé sur les titres
  // (IntersectionObserver) ; un saut de défilement (barre, `Page suivante`) fait passer un titre par-dessus toute
  // bande observée sans l'y arrêter, et le repère restait sur la section d'avant.
  const sections = [...page.querySelectorAll(".section-cours")];
  // La barre du haut est collante dans `body`, qui mesure une fenêtre de haut (`html, body { height: 100% }`) : après
  // une fenêtre de défilement, elle sort du cadre. La bande du sommaire (900 px) se colle donc sous son bord réel
  // (`--sous-barre`), sans laisser voir le texte par une fente de 52 px au-dessus d'elle.
  const barre = document.getElementById("barre");
  const caler = () => {
    const bas = barre ? Math.max(0, Math.round(barre.getBoundingClientRect().bottom)) : 0;
    sommaire.style.setProperty("--sous-barre", `${bas}px`);
  };
  let attente = 0;
  const suivre = () => {
    attente = 0;
    caler();
    if (visee && Math.abs(scrollY - visee.y) < 2) { marquer(sommaire, visee.ancre); return; }
    visee = null;
    const ligne = innerHeight * LIGNE_DE_LECTURE;
    let lue = sections[0];
    for (const s of sections) {
      if (s.getBoundingClientRect().top > ligne) break;
      lue = s;
    }
    if (lue) marquer(sommaire, lue.id.replace(/^section-/, ""));
  };
  const surDefilement = () => { attente ||= requestAnimationFrame(suivre); };
  addEventListener("scroll", surDefilement, { passive: true });
  addEventListener("resize", surDefilement);
  caler();
  return () => {
    removeEventListener("scroll", surDefilement);
    removeEventListener("resize", surDefilement);
    document.removeEventListener("click", horsDuSommaire);
    document.removeEventListener("keydown", replierSurEchap);
    cancelAnimationFrame(attente);
  };
}

// -- Panneau latéral (R-CO-21) -------------------------------------------------------------------------------------
let panneauOuvert = null;
let surEchap = null;
/** Élément qui avait le focus à l'ouverture (le lien « Cours » de la fiche) : il le reprend à la fermeture. */
let focusAvant = null;

/** Ferme le panneau de cours, s'il est ouvert (carnet et noyau n'ont jamais été touchés). */
export function fermerPanneauCours() {
  const avant = panneauOuvert ? focusAvant : null;
  panneauOuvert?.remove();
  panneauOuvert = null;
  focusAvant = null;
  if (surEchap) document.removeEventListener("keydown", surEchap);
  surEchap = null;
  if (avant?.isConnected) avant.focus({ preventScroll: true });
}

/**
 * Ouvre le cours `cid` à la section `ancre` dans un panneau sur la colonne de droite, depuis une mission ou un
 * exercice. `ajouter(texte)` ajoute une cellule non exécutée au carnet (« Copier dans mon carnet », R-CO-15) ;
 * `Échap` ou la croix ferment le panneau, « Ouvrir en grand » mène à la lecture pleine page.
 * Jusqu'à 960 px (énoncé de 400 px + panneau de 560 px), le panneau ne tient plus à côté de l'énoncé : il devient une
 * vue distincte, sur toute la fenêtre sous la barre, et « Retour à la mission » y remplace la croix (style
 * `.panneau-cours`, Grapho, défaut 5 du 2026-12-23). Le retour ferme le panneau : adresse et carnet restent intacts.
 */
export async function ouvrirPanneauCours({ cid, ancre, pid, ajouter }) {
  const origine = document.activeElement;
  fermerPanneauCours();
  const panneau = el(`<aside class="panneau-cours" role="complementary" aria-label="Cours" tabindex="-1">
    <header><button type="button" class="btn petit retour-mission" data-a="retour">← Retour à la mission</button>
      <strong class="titre-panneau">Cours</strong>
      <a class="btn petit" data-a="grand" href="${prefixe(pid)}/cours/${encodeURIComponent(cid)}">Ouvrir en grand</a>
      <button type="button" class="btn petit discret" data-a="fermer" aria-label="Fermer le cours">✕</button></header>
    <div class="corps-panneau" role="status">Chargement…</div></aside>`);
  focusAvant = origine;
  document.body.appendChild(panneau);
  panneauOuvert = panneau;
  surEchap = (e) => { if (e.key === "Escape" && panneauOuvert === panneau) fermerPanneauCours(); };
  document.addEventListener("keydown", surEchap);
  panneau.querySelector("[data-a=fermer]").addEventListener("click", fermerPanneauCours);
  panneau.querySelector("[data-a=retour]").addEventListener("click", fermerPanneauCours);
  panneau.focus();
  const corps = panneau.querySelector(".corps-panneau");
  const charger = async (id, section) => {
    corps.removeAttribute("role");
    try {
      const [donnees, lexique, biblio, partie] = await Promise.all([chargerCours(id), chargerLexique(), chargerBibliotheque().catch(() => null), chargerPartie(pid)]);
      if (panneauOuvert !== panneau) return;
      const ctx = { lexique, pid, niveaux: partie?.niveaux, navigation: false, ajouter };
      const { cours, article } = rendreCours(donnees, ctx, biblio ? situer(biblio, id).etape : "");
      panneau.setAttribute("aria-label", `Cours : ${cours.titre}`);
      panneau.querySelector(".titre-panneau").textContent = `Cours : ${cours.titre}`;
      panneau.querySelector("[data-a=grand]").href = `${prefixe(pid)}/cours/${encodeURIComponent(id)}${section ? `/${encodeURIComponent(section)}` : ""}`;
      corps.replaceChildren(article);
      aller(corps, section, null);
    } catch (e) {
      if (e instanceof SessionExpiree) throw e;
      if (panneauOuvert === panneau) corps.replaceChildren(el(`<p class="indisponible">${M_CO_01}</p>`));
    }
  };
  // Un lien vers un autre cours reste dans le panneau : on ne quitte pas la mission.
  panneau.addEventListener("click", (e) => {
    const a = e.target.closest("a[href]");
    const m = a && /#\/(?:p\/[^/]+\/)?cours\/([a-z]+)(?:\/([^/]+))?$/.exec(a.getAttribute("href"));
    if (!m || m[1] === "lexique" || a.dataset.a === "grand") return;
    e.preventDefault();
    charger(m[1], m[2] ? decodeURIComponent(m[2]) : null);
  });
  await charger(cid, ancre);
}

// -- Bibliothèque et recherche (R-CO-22) ---------------------------------------------------------------------
/** Index de recherche : sections de chaque cours (titres lus dans les fichiers) et libellés des compétences. */
let indexPromesse = null;
function indexRecherche(biblio) {
  indexPromesse ??= (async () => {
    const [competences, cours] = await Promise.all([api("/api/competences"), Promise.all(biblio.etapes.flatMap((e) => e.themes)
      .map((t) => chargerCours(t.id).then((d) => ({ id: t.id, titre: t.titre, sections: analyser(d.texte).sections }), () => null)))]);
    const libelle = Object.fromEntries(competences.competences.map((c) => [c.id, c.libelle]));
    return cours.filter(Boolean).flatMap((c) => c.sections.filter((s) => s.ancre !== "intro" && s.ancre !== "sources")
      .map((s) => ({ cid: c.id, theme: c.titre, ancre: s.ancre, titre: s.titre, libelle: libelle[s.ancre] || "" })));
  })().catch((e) => { indexPromesse = null; throw e; });
  return indexPromesse;
}

/** Carte d'un thème dans la bibliothèque : titre, phrase, nombre de compétences, maîtrise moyenne en partie. */
function carteTheme(t, pid, partie, rang) {
  const a = document.createElement("a");
  a.className = "carte-cours";
  a.href = `${prefixe(pid)}/cours/${t.id}`;
  const n = t.competences.length;
  const num = document.createElement("span");
  num.className = "num";
  num.textContent = `T${String(rang).padStart(2, "0")}`;
  const titre = document.createElement("strong");
  titre.textContent = t.titre;
  const resume = document.createElement("span");
  resume.className = "resume";
  resume.textContent = t.resume;
  const meta = document.createElement("span");
  meta.className = "meta";
  meta.textContent = `${n} compétence${n > 1 ? "s" : ""}`;
  a.append(num, titre, resume, meta);
  if (partie) {
    const niveaux = t.competences.map((c) => partie.niveaux[c]).filter((x) => x !== null && x !== undefined);
    const moyenne = t.competences.length ? niveaux.reduce((s, x) => s + x, 0) / t.competences.length : 0;
    const jauge = el(`<span class="jauge" role="img"><i></i></span>`);
    jauge.setAttribute("aria-label", `Maîtrise moyenne : ${Math.round(100 * moyenne)} %`);
    jauge.firstElementChild.style.width = `${Math.round(100 * moyenne)}%`;
    a.append(jauge);
  }
  return a;
}

/** Bibliothèque `#/cours` : les 6 étapes et leurs 20 thèmes, recherche, accès au lexique. */
export async function pageBibliotheque(app, pid = null) {
  const [biblio, partie] = await Promise.all([chargerBibliotheque(), chargerPartie(pid)]);
  majBarre(pid && partie ? { partie: partie.partie, onglet: "cours", xp: partie.partie.xp } : { cours: true });
  const page = el(`<div class="page cours-bibliotheque"><div class="section-titre"><div><div class="sur-titre">Apprendre</div><h2>Les cours</h2></div></div>
    <p class="muet intro-cours">Vingt leçons, une par notion, pour comprendre l'idée avant de lire le code. Chaque mission renvoie à celle qui l'explique.</p>
    <div class="recherche-cours"><input type="search" placeholder="Chercher une notion, une section, un mot du lexique" aria-label="Chercher dans les cours">
      <a class="btn" href="${prefixe(pid)}/cours/lexique">Lexique</a></div>
    <div class="resultats-cours" aria-live="polite" hidden></div><div class="etapes-cours"></div></div>`);
  const etapes = page.querySelector(".etapes-cours");
  let rang = 0;
  for (const e of biblio.etapes) {
    const bloc = el(`<section class="etape"><h2></h2><div class="grille-cours"></div></section>`);
    bloc.querySelector("h2").textContent = e.nom;
    for (const t of e.themes) bloc.querySelector(".grille-cours").append(carteTheme(t, pid, partie, ++rang));
    etapes.append(bloc);
  }
  app.replaceChildren(page);
  const lexique = await chargerLexique();
  const resultats = page.querySelector(".resultats-cours");
  const champ = page.querySelector("input[type=search]");
  let jeton = 0;
  champ.addEventListener("input", async () => {
    const q = simple(champ.value).trim();
    const ce = ++jeton;
    if (!q) { resultats.hidden = true; etapes.hidden = false; return; }
    let sections = [];
    try { sections = await indexRecherche(biblio); } catch (e) { if (e instanceof SessionExpiree) throw e; }
    if (ce !== jeton) return;
    const themes = biblio.etapes.flatMap((e) => e.themes).filter((t) => simple(t.titre).includes(q));
    const trouvees = sections.filter((s) => simple(s.titre).includes(q) || simple(s.libelle).includes(q));
    const termes = [...lexique.values()].filter((t) => simple(t.terme).includes(q));
    resultats.replaceChildren();
    etapes.hidden = true;
    resultats.hidden = false;
    if (!themes.length && !trouvees.length && !termes.length) {
      resultats.append(el(`<p class="aucun"></p>`));
      resultats.lastElementChild.textContent = M_CO_04(champ.value.trim());
      return;
    }
    const groupe = (titre, liens) => {
      if (!liens.length) return;
      const g = el(`<section class="groupe-resultats"><h3></h3><ul></ul></section>`);
      g.querySelector("h3").textContent = titre;
      for (const l of liens) {
        const li = document.createElement("li");
        const a = document.createElement("a");
        a.href = l.href;
        a.textContent = l.texte;
        li.append(a);
        if (l.detail) { const d = document.createElement("span"); d.className = "detail"; d.textContent = l.detail; li.append(d); }
        g.querySelector("ul").append(li);
      }
      resultats.append(g);
    };
    groupe("Cours", themes.map((t) => ({ href: `${prefixe(pid)}/cours/${t.id}`, texte: t.titre, detail: t.resume })));
    groupe("Sections", trouvees.map((s) => ({ href: `${prefixe(pid)}/cours/${s.cid}/${s.ancre}`, texte: s.titre, detail: s.theme })));
    groupe("Lexique", termes.map((t) => ({ href: `${prefixe(pid)}/cours/lexique?terme=${encodeURIComponent(t.terme)}`, texte: t.terme, detail: sansMarques(t.definition) })));
  });
  return null;
}

// -- Lexique (R-CO-07) -----------------------------------------------------------------------------------------------
/** Page du lexique `#/cours/lexique[?terme=…]` : tous les termes avec leur définition, leur analogie et leur cours. */
export async function pageLexique(app, pid = null, terme = null) {
  const [lexique, partie] = await Promise.all([chargerLexique(), chargerPartie(pid)]);
  majBarre(pid && partie ? { partie: partie.partie, onglet: "cours", xp: partie.partie.xp } : { cours: true });
  const page = el(`<div class="page cours-lexique"><div class="section-titre"><div><div class="sur-titre">Apprendre</div><h2>Lexique</h2></div></div>
    <p class="muet intro-cours">Les mots du métier, expliqués sans jargon. Dans les cours, ils sont soulignés : survolez-les pour lire leur définition.</p>
    <p><a href="${prefixe(pid)}/cours">← Tous les cours</a></p><dl class="termes"></dl></div>`);
  const liste = page.querySelector(".termes");
  const ctx = { lexique, pid };
  const entrees = [...lexique.values()].sort((a, b) => a.terme.localeCompare(b.terme, "fr", { sensitivity: "base" }));
  if (!entrees.length) liste.append(el(`<p class="indisponible">${M_CO_01}</p>`));
  for (const t of entrees) {
    const bloc = el(`<div class="terme-entree"><dt></dt><dd><p class="definition"></p></dd></div>`);
    bloc.id = `terme-${simple(t.terme).replace(/[^a-z0-9]+/g, "-")}`;
    bloc.querySelector("dt").textContent = t.terme;
    bloc.querySelector(".definition").append(rendreEnLigne(t.definition, ctx));
    if (t.analogie) {
      const analogie = document.createElement("p");
      analogie.className = "analogie";
      analogie.append(rendreEnLigne(t.analogie, ctx));
      bloc.querySelector("dd").append(analogie);
    }
    const [cid, ancre] = t.theme.split("/");
    const lien = document.createElement("a");
    lien.className = "vers-cours";
    lien.href = `${prefixe(pid)}/cours/${cid}${ancre ? `/${ancre}` : ""}`;
    lien.textContent = "Lire le cours";
    bloc.querySelector("dd").append(lien);
    liste.append(bloc);
  }
  app.replaceChildren(page);
  const cible = terme ? liste.querySelector(`#terme-${CSS.escape(simple(terme).replace(/[^a-z0-9]+/g, "-"))}`) : null;
  if (cible) { cible.classList.add("vise"); cible.scrollIntoView({ block: "center" }); }
  return null;
}
