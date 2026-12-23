// Routeur de l'application (adresses en #/…) et barre du haut.
import { esc, SessionExpiree, ErreurJeu, CLE_JETON, jetonAccepte, blocJeu, jeuDe, ADRESSE_AIDE_BAC } from "./outils.js";
import { pageAccueil } from "./accueil.js";
import { pageAideBac } from "./aide.js";
import { pageCadrage } from "./cadrage.js";
import { pageCampagne } from "./campagne.js";
import { pageMission } from "./mission.js";
import { pageCompetences } from "./competences.js";
import { pageGuideErreurs } from "./guide.js";
import { pageDonnees } from "./donnees.js";
import { pageBibliotheque, pageCours, pageLexique, fermerPanneauCours } from "./cours.js";
import { pageIntroduction, pageFiche, pageLettre, pageLettrePartie, pageOrdre, pageEpilogue } from "./recit.js";

const app = document.getElementById("app");
const barre = document.getElementById("barre");
let nettoyage = null;
/** Numéro de la dernière navigation lancée par le routeur (voir `router`). */
let navigation = 0;

const LOGO = `<svg width="26" height="26" viewBox="0 0 32 32"><rect width="32" height="32" rx="8" fill="#1d6b66"/>
  <path d="M8 22l5-7 4 4 7-9" stroke="white" stroke-width="3" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>`;

/**
 * Barre du haut. Dans une partie : fil d'Ariane au nom du client (R-SC-11), onglets, XP. Avant la partie
 * (introduction, fiche, lettre, cadrage) : `etapes`, le chemin parcouru. À l'accueil (`accueil`) : le lien
 * « Revoir l'introduction » (D-40) et celui de l'aide du bac à sable, qui se retrouve ainsi hors d'une mission
 * (R-NO-13, C-14).
 */
export function majBarre({ partie = null, onglet = null, titre = null, xp = null, etapes = null, accueil = false, cours = false } = {}) {
  let fil = "";
  let onglets = "";
  if (partie) {
    fil = `<span class="sep">/</span><a href="#/p/${esc(partie.id)}"><strong>${esc(partie.client || partie.nom)}</strong></a>
      <span class="muet">cible <code>${esc(partie.cible)}</code></span>`;
    if (titre) fil += `<span class="sep">/</span><strong>${esc(titre)}</strong>`;
    const o = (id, lib, lien) => `<a href="${lien}" class="${onglet === id ? "actif" : ""}">${lib}</a>`;
    onglets = `<nav class="onglets">${o("carte", "Missions", `#/p/${partie.id}`)}${o("donnees", "Données", `#/p/${partie.id}/donnees`)}${o("competences", "Compétences", `#/p/${partie.id}/competences`)}${o("cours", "Cours", `#/p/${partie.id}/cours`)}</nav>`;
  } else if (etapes) {
    fil = etapes.map((e) => `<span class="sep">/</span><strong>${esc(e)}</strong>`).join("");
  }
  // Les cours sont lisibles avec ou sans partie (R-CO-23) : hors partie, le lien est dans la barre.
  const liens = (accueil ? `<a class="lien-barre" href="#/introduction">Revoir l'introduction</a>
    <a class="lien-barre" href="#/guide-erreurs">Guide des erreurs</a>
    <a class="lien-barre" href="${ADRESSE_AIDE_BAC}">Aide : bac à sable</a>` : "")
    + (partie ? "" : `<a class="lien-barre${cours ? " actif" : ""}" href="#/cours">Cours</a>`);
  // `dans-partie` laisse la feuille de style réduire la marque au logo quand la fenêtre est étroite (style.css) ;
  // l'`aria-label` nomme alors le lien, son texte n'étant plus affiché.
  barre.classList.toggle("dans-partie", Boolean(partie));
  barre.innerHTML = `<a class="marque" href="#/" aria-label="Mission Data, accueil" title="Mission Data, accueil">${LOGO}<span>Mission Data</span></a>
    <div class="fil">${fil}</div><div class="espace"></div>${onglets}${liens}
    ${xp !== null ? `<div class="xp" title="Points d'expérience">★ ${xp} XP</div>` : ""}`;
}

/**
 * Récupère le jeton de session que la redirection de l'adresse de lancement a mis dans le fragment
 * (`#session=…`). Le fragment est d'abord effacé de la barre d'adresse et de l'historique, pour que le jeton ne
 * reste ni visible ni copiable. Le jeton n'est rangé qu'après un appel de contrôle réussi avec lui : un lien forgé
 * `/#session=<n'importe quoi>` (autre page, autre programme local) ne remplace donc pas le jeton du lancement et ne
 * coupe pas le joueur de sa partie (R-SEC-02). À faire avant le premier appel du routeur, qui prendrait le fragment
 * pour une route. Sans jeton dans le fragment, rien ne change.
 */
async function recevoirJetonDeSession() {
  const candidat = new URLSearchParams(location.hash.replace(/^#/, "")).get("session");
  if (candidat === null) return;
  history.replaceState(null, "", location.pathname + location.search + "#/");
  if (candidat && await jetonAccepte(candidat)) localStorage.setItem(CLE_JETON, candidat);
}

/** Pages d'une partie : `#/p/<id>/<sous-page>`. */
const PAGES_PARTIE = {
  lettre: (pid) => pageLettrePartie(app, pid),
  ordre: (pid) => pageOrdre(app, pid),
  epilogue: (pid) => pageEpilogue(app, pid),
  competences: (pid) => pageCompetences(app, pid),
};

/** Routes des cours (avec ou sans partie) : bibliothèque, lexique, lecture d'un cours à une ancre. */
function routeCours(reste, params, pid) {
  if (reste.length === 0) return pageBibliotheque(app, pid);
  if (reste[0] === "lexique") return pageLexique(app, pid, params.get("terme"));
  return pageCours(app, decodeURIComponent(reste[0]), reste[1] ? decodeURIComponent(reste[1]) : null, pid);
}

async function router() {
  const numero = ++navigation;
  if (nettoyage) { try { nettoyage(); } catch { /* rien */ } nettoyage = null; }
  document.querySelector(".modale-fond")?.remove();
  fermerPanneauCours();
  const h = location.hash.replace(/^#/, "") || "/";
  const [chemin, requete] = h.split("?");
  const params = new URLSearchParams(requete || "");
  const morceaux = chemin.split("/").filter(Boolean);
  app.innerHTML = `<div class="chargement" role="status"><div class="rond"></div><span>Chargement…</span></div>`;
  window.scrollTo(0, 0);
  let suite;
  try {
    if (morceaux.length === 0) suite = await pageAccueil(app);
    else if (morceaux[0] === "introduction") suite = await pageIntroduction(app);
    else if (morceaux[0] === "fiche") suite = await pageFiche(app, params.get("chemin"));
    else if (morceaux[0] === "lettre") suite = await pageLettre(app, params.get("chemin"));
    else if (morceaux[0] === "cadrage") suite = await pageCadrage(app, params.get("chemin"));
    else if (morceaux[0] === "guide-erreurs") suite = await pageGuideErreurs(app, morceaux[1]);
    else if (morceaux[0] === "aide" && morceaux[1] === "bac-a-sable" && morceaux.length === 2) suite = await pageAideBac(app);
    else if (morceaux[0] === "cours") suite = await routeCours(morceaux.slice(1), params, null);
    else if (morceaux[0] === "p" && morceaux[2] === "cours") suite = await routeCours(morceaux.slice(3), params, morceaux[1]);
    else if (morceaux[0] === "p" && morceaux.length === 2) suite = await pageCampagne(app, morceaux[1]);
    else if (morceaux[0] === "p" && morceaux[2] === "m") suite = await pageMission(app, morceaux[1], morceaux[3]);
    else if (morceaux[0] === "p" && morceaux[2] === "donnees") suite = await pageDonnees(app, morceaux[1], params.get("vue"));
    else if (morceaux[0] === "p" && PAGES_PARTIE[morceaux[2]]) suite = await PAGES_PARTIE[morceaux[2]](morceaux[1]);
    else location.hash = "#/";
    // Seule la dernière navigation adopte son nettoyage : celui d'une page abandonnée (rendu tardif, ou
    // `undefined` d'une mission quittée avant l'arrivée de ses données) ne doit pas effacer celui de la page
    // ouverte entre-temps ; il est appelé aussitôt, pour retirer ce que cette page a pu poser (T24).
    if (numero === navigation) nettoyage = suite;
    else if (typeof suite === "function") { try { suite(); } catch { /* rien */ } }
  } catch (e) {
    if (e instanceof SessionExpiree) { app.innerHTML = ""; return; }  // la page « relancer le jeu » est affichée
    if (numero !== navigation) return;  // l'erreur d'une page abandonnée ne recouvre pas la page ouverte depuis
    // Jeu injoignable : le bandeau (outils.js) dit tout, la page n'a rien à ajouter (R-ER-22).
    if (e instanceof ErreurJeu && e.jeu.id === "M-ER-03") { app.innerHTML = ""; return; }
    majBarre();  // la barre de la page précédente (partie, mission) ne décrit plus rien
    app.innerHTML = `<div class="page"><div class="carte page-erreur">${blocJeu(jeuDe(e))}</div></div>`;
  }
}

document.addEventListener("mission:reessayer", router);  // bouton « Réessayer » d'un message du jeu
await recevoirJetonDeSession();
window.addEventListener("hashchange", router);
router();
