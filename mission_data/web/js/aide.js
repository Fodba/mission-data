// Page d'aide « Ce que le bac à sable protège » (R-NO-13, maquette `bac-a-sable.html#aide`).
// Le serveur compose le texte selon l'état mesuré (système, jeton, bureau, sonde réseau du dernier noyau) : la page
// n'écrit aucune phrase elle-même, elle met en page les blocs reçus (`mission_data/aide_bac.py`).
import { api, esc, md } from "./outils.js";
import { majBarre } from "./app.js";

/**
 * Mise en page de chaque bloc, par son identifiant de `docs/specs/noyau.md`. Les deux listes (ce que le code ne peut
 * pas faire, ce qu'il peut encore) se font face ; l'état du réseau est un encadré dont la couleur dit le constat :
 * ambre quand rien ne retient le code (réseau ouvert, pas encore vérifié, noyau sans bac à sable), vert quand les
 * connexions directes sont bloquées.
 */
const MISE_EN_PAGE = {
  "T-1": "aide-chapo",
  "T-2": "aide-liste refuse",
  "T-3": "aide-liste reste",
  "T-RB": "aide-constat tenu",
  "T-RO": "aide-constat alerte",
  "T-RN": "aide-constat alerte",
  "T-H": "aide-constat alerte",
  "T-C": "aide-conseil",
};

/**
 * Espaces insécables de la typographie française, posées à l'affichage : avant « : ; ? ! » et à l'intérieur des
 * guillemets. Le texte reçu garde les espaces simples de la spec ; sans cela, une ligne pourrait commencer par « : ».
 */
const typographier = (texte) => texte.replace(/ ([:;?!»])/g, "\u00a0$1").replace(/« /g, "«\u00a0");

/** Affiche l'aide. « Retour » ramène à l'écran d'où vient le joueur (sa mission, le plus souvent), sinon à l'accueil. */
export async function pageAideBac(app) {
  const adresse = location.hash;
  const aide = await api("/api/aide/bac-a-sable");
  if (location.hash !== adresse) return;  // le joueur est déjà ailleurs : ne pas écrire par-dessus l'autre page
  majBarre({ etapes: ["Aide", "Bac à sable"] });
  const blocs = aide.sections.map((s) =>
    `<section class="aide-bloc ${MISE_EN_PAGE[s.id] || ""}" data-bloc="${esc(s.id)}"><div class="md">${md(typographier(s.texte))}</div></section>`).join("");
  app.innerHTML = `<div class="page"><article class="aide-bac">
      <div class="sur-titre accent">Aide du jeu · état de ce lancement</div>
      <h1 class="titre-page">${esc(aide.titre)}</h1>
      <div class="aide-blocs">${blocs}</div>
      <div class="aide-pied"><a class="btn" href="#/" data-a="retour">← Retour</a></div>
    </article></div>`;
  app.querySelector("[data-a=retour]").addEventListener("click", (e) => {
    if (history.length > 1) { e.preventDefault(); history.back(); }
  });
}
