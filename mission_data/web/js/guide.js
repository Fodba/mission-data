// Guide des erreurs (R-ER-10, maquette `erreurs.html`) : une fiche par erreur ou avertissement du catalogue, avec un
// exemple de code qui échoue, le bloc tel que le joueur le voit et comment l'éviter. Le serveur calcule les fiches
// depuis le catalogue (`erreurs.guide`) : ce fichier ne contient aucun texte d'explication.
import { api, esc, collerSansCouper } from "./outils.js";
import { majBarre } from "./app.js";
import { brancherSorties, explication, lienCours } from "./sorties.js";

/** Texte sans accents ni majuscules, pour que la recherche trouve « ecriture » dans « Erreur d'écriture ». */
const simple = (t) => String(t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

/** Bloc d'une fiche tel que le joueur le voit sous sa cellule : même structure que `sorties.rendreErreur`. */
function blocDeLaFiche(f) {
  if (f.avertissement) {
    return `<div class="so-avert"><span class="ico">⚠</span><div><b>Avertissement — ce n'est pas une erreur</b>
      <div class="av-titre">${esc(f.titre)}</div>
      <p><strong>Ce que cela veut dire :</strong> ${explication(f.quoi)} ${explication(f.pourquoi)}</p>
      <p><strong>Faut-il s'en soucier ?</strong> ${explication(f.que_faire)}</p></div></div>`;
  }
  return `<div class="so-erreur"><div class="titre"><span class="ico">!</span>${esc(f.titre)}</div>
    <dl><div><dt>Ce qui s'est passé</dt><dd>${explication(f.quoi)}</dd></div>
    <div><dt>Pourquoi c'est arrivé</dt><dd>${explication(f.pourquoi)}</dd></div>
    <div><dt>Comment avancer</dt><dd>${explication(f.que_faire)}</dd></div></dl></div>`;
}

/** Groupe de la liste du guide : titre, nombre de fiches, liens. La liste entière reste dans le flux de la colonne
 * (T29, majeur 3 de Grapho) : plus de fenêtre bornée à sa propre barre de défilement, qui cachait les entrées
 * suivantes à 900 px ; les deux groupes nommés et comptés disent ce que contient la liste avant de la parcourir. */
function groupeDeFiches(titre, fiches, choisie) {
  if (!fiches.length) return "";
  return `<div class="groupe-guide"><h4>${esc(titre)} <span>${fiches.length}</span></h4>
    ${fiches.map((f) => `<a href="#/guide-erreurs/${esc(f.id)}" data-texte="${esc(simple(`${f.titre} ${f.exemple} ${f.id}`))}"
      ${f.id === choisie.id ? 'aria-current="page"' : ""}>${esc(f.titre)}</a>`).join("")}</div>`;
}

/** Page `#/guide-erreurs[/<fiche>]` : liste cherchable à gauche, fiche choisie à droite (la première par défaut). */
export async function pageGuideErreurs(app, ident) {
  majBarre({ etapes: ["Guide des erreurs"] });
  const { fiches } = await api("/api/guide-erreurs");
  const choisie = fiches.find((f) => f.id === ident) || fiches[0];
  const numero = fiches.indexOf(choisie) + 1;
  const erreurs = fiches.filter((f) => !f.avertissement);
  const avertissements = fiches.filter((f) => f.avertissement);
  app.innerHTML = `<div class="page guide-erreurs">
    <div class="sur-titre accent">Aide du jeu</div><h1 class="titre-page">Guide des erreurs</h1>
    <p class="chapo">Retrouvez la même explication que sous votre cellule, avec un exemple et une façon d'éviter l'erreur.</p>
    <div class="guide"><aside class="carte"><h3>Rechercher une erreur</h3>
      <input type="search" aria-label="Rechercher dans le guide" placeholder="Ex. colonne, syntaxe…">
      <nav class="liste-guide" aria-label="Fiches du guide">${groupeDeFiches("Erreurs", erreurs, choisie)}${groupeDeFiches("Avertissements", avertissements, choisie)}</nav></aside>
      <article class="carte"><div class="sur-titre accent">Fiche ${String(numero).padStart(2, "0")} · ${choisie.avertissement ? "avertissement" : "erreur"}</div>
        <h2>${esc(choisie.titre)}</h2>
        <h3>Exemple de code ${choisie.avertissement ? "qui avertit" : "qui échoue"}</h3>
        <pre class="exemple">${esc(choisie.exemple)}</pre>
        <h3>Ce que vous voyez</h3>${blocDeLaFiche(choisie)}
        <h3>Comment l'éviter</h3><p>${explication(choisie.que_faire)}</p>
        ${lienCours(choisie.cours)}</article></div></div>`;
  collerSansCouper(app.querySelector(".guide > aside"));
  const champ = app.querySelector("input[type=search]");
  champ.addEventListener("input", () => {
    const q = simple(champ.value.trim());
    app.querySelectorAll(".liste-guide a").forEach((a) => { a.hidden = q !== "" && !a.dataset.texte.includes(q); });
    // Un groupe sans fiche retenue disparaît avec son titre ; son compte suit la recherche.
    app.querySelectorAll(".groupe-guide").forEach((g) => {
      const vus = g.querySelectorAll("a:not([hidden])").length;
      g.hidden = vus === 0;
      g.querySelector("h4 span").textContent = vus;
    });
  });
  brancherSorties(app.querySelector("article"));  // lien de cours, infobulles du lexique
  return null;
}
