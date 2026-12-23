// Récit du jeu (EF-18, docs/specs/scenario-intro.md) : introduction « Premier jour au cabinet », fiche du dossier,
// lettre du client, ordre de mission, épilogue, et les encarts de la carte (bulle d'Inès, retour du jury).
// Maquettes : graphisme/maquettes/introduction.html, accueil-dossier.html, carte-recit.html.
// Les textes viennent du serveur (`recit.py`) ; tout ce qui en vient, ou que le joueur a saisi, est échappé ici
// (R-SEC-09) : aucun texte du dossier n'est jamais interprété comme du HTML.
import { api, esc, el, enLigne, nombre, avatar, toast, ROLES_JURY, SessionExpiree, gardeDePage, montrerErreur, collerSansCouper } from "./outils.js";
import { majBarre } from "./app.js";

const INES = { nom: "Inès Garnier", demandeur: "cheffe" };

// ---------------------------------------------------------------------------
// Introduction (R-SC-05, A-SC-01)
// ---------------------------------------------------------------------------
function volets(b) {
  return [
    {
      art: `<div class="intro-art" role="img" aria-label="Illustration du cabinet : dossiers sur une table et accueil d'Inès Garnier">
        <div class="tampon">CLAIRVAL<br>CONSEIL</div>
        <div class="feuille deux">DOSSIER CLIENT<i></i><i class="court"></i><i></i></div>
        <div class="feuille une">QUESTION<i class="court"></i><i></i><i class="court"></i></div>
        <div class="portrait"><span>Inès Garnier</span></div></div>`,
      recit: `<div class="sur-titre">Votre arrivée</div>
        <h1 tabindex="-1">Premier jour au cabinet</h1>
        <p class="chapo">Vous rejoignez <strong>Clairval Conseil</strong> comme consultant junior en données. Votre premier
          client vous attend avec un fichier et une décision à prendre.</p>
        <p class="second">Le cabinet aide les entreprises et les organisations à décider avec leurs données. Votre rôle :
          comprendre la question, vérifier le fichier, puis proposer une réponse que le client peut utiliser.</p>
        <p class="intro-citation"><strong>Inès Garnier, cheffe de projet</strong>« Bienvenue parmi nous. Je vous
          accompagne pendant cette mission : commençons par le dossier du client, nous regarderons le code ensemble
          ensuite. »</p>`,
      suivant: "Suivant : la mission →",
    },
    {
      art: `<div class="intro-art semaines" role="img" aria-label="Illustration des trois semaines de travail">
        <div class="tampon">3 SEMAINES<br>3 SOUTENANCES</div>
        <div class="feuille deux">01 · EXPLORER<i></i>02 · PRÉPARER<i class="court"></i></div>
        <div class="feuille une">03 · CONCLURE<i></i><i class="court"></i></div></div>`,
      recit: `<div class="sur-titre">Votre parcours</div>
        <h2 tabindex="-1">Un dossier. Trois semaines. Une réponse.</h2>
        <p class="chapo">Un client vous confie un fichier et une question. Vous avancez par missions courtes, et à la fin
          de chaque semaine, vous défendez vos choix devant un jury : c'est la soutenance.</p>
        <div class="intro-semaines">
          <div><b>1</b><span><strong>Explorer et nettoyer</strong><small>Comprendre ce que représente chaque ligne et fiabiliser le fichier.</small></span></div>
          <div><b>2</b><span><strong>Préparer et poser un premier modèle</strong><small>Choisir les informations utiles et faire une première prévision, simple et honnête.</small></span></div>
          <div><b>3</b><span><strong>Améliorer, choisir et conclure</strong><small>Comparer les candidats et rendre une recommandation au client.</small></span></div>
        </div>
        <p class="second">Après la livraison, des missions d'approfondissement prolongent le dossier : le client revient
          avec d'autres questions.</p>`,
      suivant: "Suivant : vos outils →",
    },
    {
      art: `<div class="intro-art outils" role="img" aria-label="Illustration d'un carnet de code et de cours à consulter">
        <div class="feuille deux">CARNET<i></i><i class="court"></i><i></i></div>
        <div class="feuille une">COURS<i class="court"></i><i></i><i class="court"></i></div>
        <div class="tampon">À VOTRE<br>RYTHME</div></div>`,
      recit: `<div class="sur-titre">Pour travailler</div>
        <h2 tabindex="-1">Vos outils sont prêts</h2>
        <p class="chapo">Vous écrivez du vrai Python dans un carnet ; il s'exécute dans un bac à sable, et le jeu
          recalcule chaque réponse sur les données du client.</p>
        <div class="intro-outils">
          <div><strong>Le carnet</strong><small>Écrivez, exécutez avec Maj+Entrée, lisez le résultat, puis soumettez.</small></div>
          <div><strong>Les cours</strong><small>Chaque mission renvoie à la leçon qui l'explique, en partant de zéro.</small></div>
          <div class="large"><strong>Le barème</strong><small>${b.points} points par mission ; un indice coûte ${b.indice},
            un essai raté ${b.essai} ; voir la solution donne 0. Le meilleur score est gardé.</small></div>
        </div>
        <p class="second">Pas besoin d'être développeur pour commencer : Inès vous guide, et chaque erreur est expliquée.</p>`,
      suivant: "Choisir mon premier dossier →",
    },
  ];
}

/**
 * Introduction en trois volets. `apres` affiche l'écran suivant quand l'introduction s'est ouverte d'elle-même
 * à l'accueil (adresse `#/`) ; ouverte par « Revoir l'introduction » (`#/introduction`), elle ramène à l'accueil.
 * « Passer l'introduction » et le dernier bouton enregistrent la préférence : elle ne s'ouvrira plus seule.
 */
export async function pageIntroduction(app, apres = null) {
  // La barre de l'introduction offre le lien « Cours » : le joueur peut partir pendant un appel, et l'introduction
  // ne doit alors plus écrire la page ni enchaîner sur l'accueil par-dessus sa nouvelle destination.
  const quitte = gardeDePage();
  majBarre({ etapes: ["Premier jour au cabinet"] });
  const { bareme } = await api("/api/accueil");
  if (quitte()) return;
  const liste = volets(bareme);
  let n = 0;
  const terminer = async () => {
    try {
      await api("/api/preferences", { corps: { introduction_vue: true } });
    } catch (e) {
      if (e instanceof SessionExpiree) return;
      toast(e.message, 5000);
    }
    if (quitte()) return;
    window.scrollTo(0, 0);
    if (apres) apres();
    else location.hash = "#/";
  };
  const rendre = () => {
    const v = liste[n];
    app.innerHTML = `<div class="intro">
      <div class="intro-etapes"><span>PREMIER JOUR</span>${liste.map((_, k) => `<i class="${k === n ? "actif" : ""}"></i>`).join("")}
        <span aria-live="polite">Volet ${n + 1} sur ${liste.length}</span></div>
      <section class="intro-volet" aria-label="Introduction, volet ${n + 1} sur ${liste.length}">
        <div class="intro-recit">${v.recit}
          <div class="intro-actions"><button type="button" class="btn primaire grand" data-suivant>${v.suivant}</button>
            <button type="button" class="btn discret grand" data-passer>Passer l'introduction</button></div></div>
        ${v.art}</section></div>`;
    app.querySelector("[data-suivant]").addEventListener("click", () => {
      if (n < liste.length - 1) {
        n += 1;
        rendre();
        window.scrollTo(0, 0);
        app.querySelector("h1, h2").focus({ preventScroll: true });  // le lecteur d'écran annonce le nouveau volet
      } else terminer();
    });
    app.querySelector("[data-passer]").addEventListener("click", terminer);
  };
  rendre();
}

// ---------------------------------------------------------------------------
// Fiche du dossier (R-SC-07), pour un fichier importé, après son aperçu
// ---------------------------------------------------------------------------
const SECTEURS = ["santé", "assurance", "commerce", "industrie", "transport", "énergie", "finance", "éducation", "sport", "public", "autre"];
const DECISIONS = ["fixer un prix", "prévoir une demande", "repérer un risque", "cibler une action", "comprendre un phénomène", "autre"];
const majuscule = (t) => t.charAt(0).toUpperCase() + t.slice(1);
const cleFiche = (chemin) => `fiche:${chemin}`;

/** Champs de la fiche, pré-remplis avec `f` ; les limites de longueur sont celles du serveur (R-SC-07, D-38). */
function champsFiche(f = {}) {
  const options = (liste, choisi, vide) => `<option value="">${vide}</option>${liste.map((x) =>
    `<option value="${esc(x)}" ${x === choisi ? "selected" : ""}>${esc(majuscule(x))}</option>`).join("")}`;
  return `<label for="f-client">Nom du client <span>(facultatif)</span></label>
    <input id="f-client" name="client" maxlength="80" autocomplete="off" value="${esc(f.client || "")}" placeholder="Ex. Le Fournil de ma ville">
    <label for="f-secteur">Secteur <span>(facultatif)</span></label>
    <select id="f-secteur" name="secteur">${options(SECTEURS, f.secteur, "Choisir un secteur")}</select>
    <label for="f-ligne">Une ligne de ce fichier représente… <span>(facultatif)</span></label>
    <input id="f-ligne" name="ligne" maxlength="80" autocomplete="off" value="${esc(f.ligne || "")}" placeholder="Ex. une vente, un client, un jour">
    <div class="aide">80 caractères au plus, avec l'article : « un patient », « une commande ».</div>
    <label for="f-decision">La décision que le client veut éclairer <span>(facultatif)</span></label>
    <select id="f-decision" name="decision">${options(DECISIONS, f.decision, "Choisir une décision")}</select>
    <div class="autre" ${f.decision === "autre" ? "" : "hidden"}>
      <label for="f-autre">Précisez en une phrase</label>
      <textarea id="f-autre" name="decision_autre" maxlength="120" placeholder="Ex. organiser les tournées de livraison">${esc(f.decision_autre || "")}</textarea></div>`;
}

/** Relie le champ « autre » à la liste des décisions et rend la fiche saisie, sans les champs vides. */
function brancherFiche(form) {
  const decision = form.querySelector("#f-decision");
  const autre = form.querySelector(".autre");
  decision.addEventListener("change", () => { autre.hidden = decision.value !== "autre"; });
  return () => {
    const f = Object.fromEntries([...new FormData(form)].map(([k, v]) => [k, String(v).trim()]).filter(([, v]) => v));
    if (f.decision !== "autre") delete f.decision_autre;
    return f;
  };
}

/** Fiche du dossier d'un fichier importé, à côté de son aperçu ; « Plus tard » la laisse vide (R-SC-07). */
export async function pageFiche(app, chemin) {
  let a = null;
  const enCache = sessionStorage.getItem("analyse");
  if (enCache) {
    const x = JSON.parse(enCache);
    if (x.chemin === chemin) a = x;
  }
  if (!a) a = await api("/api/analyser", { corps: { chemin } });
  majBarre({ etapes: [`${a.nom}.csv`, "Fiche du dossier"] });
  const deja = JSON.parse(sessionStorage.getItem(cleFiche(chemin)) || "{}");
  const types = { numerique: "nombre", binaire: "oui / non", categorielle: "catégories", date: "date", identifiant: "identifiant", texte: "texte libre", constante: "constante" };
  const lignesTable = a.profil.map((c) => `<tr><td><code>${esc(c.nom)}</code></td><td>${esc(types[c.genre] || c.genre)}</td>
    <td class="n">${nombre(c.manquants, 0)}</td></tr>`).join("");
  app.innerHTML = `<div class="page">
    <div class="sur-titre accent">Votre fichier · après l'aperçu</div>
    <h1 class="titre-page">Donnez un contexte à votre dossier</h1>
    <p class="chapo">Ces quelques mots servent à raconter la mission : le nom du client figurera dans sa lettre, sur la
      carte et dans ses demandes. Tout est facultatif ; vous pourrez modifier la fiche depuis la carte.</p>
    <div class="fiche-page">
      <div class="carte apercu-fichier"><h2>Aperçu de votre fichier</h2>
        <p class="petit">${esc(a.nom)}.csv · ${nombre(a.lignes, 0)} lignes · ${a.colonnes.length} colonnes. Le jeu travaille
          sur une copie ; le fichier d'origine reste intact.</p>
        <div class="table-defile"><table class="table-apercu"><thead><tr><th>Colonne</th><th>Type</th><th class="n">Cases vides</th></tr></thead>
          <tbody>${lignesTable}</tbody></table></div>
        <p class="petit">Sur vos propres données, le jeu ne connaît pas le sens des colonnes : il n'invente pas leur signification.</p></div>
      <form class="carte formulaire-fiche" novalidate><h2>Fiche du dossier</h2>${champsFiche(deja)}
        <div class="actions-fiche"><button type="submit" class="btn primaire grand">Enregistrer et continuer →</button>
          <button type="button" class="btn grand" data-plus-tard>Plus tard</button></div></form>
    </div></div>`;
  const form = app.querySelector("form");
  const lire = brancherFiche(form);
  const continuer = (fiche) => {
    sessionStorage.setItem(cleFiche(chemin), JSON.stringify(fiche));
    location.hash = `#/lettre?chemin=${encodeURIComponent(chemin)}`;
  };
  form.addEventListener("submit", (e) => { e.preventDefault(); continuer(lire()); });
  form.querySelector("[data-plus-tard]").addEventListener("click", () => continuer({}));
  form.querySelector("#f-client").focus();
}

/** Fiche saisie pour ce fichier pendant la préparation du dossier (avant que la partie existe). */
export function ficheEnCours(chemin) {
  return JSON.parse(sessionStorage.getItem(cleFiche(chemin)) || "null");
}

/** Modale de modification de la fiche depuis la carte (R-SC-07) ; `apres` est appelé une fois la fiche enregistrée. */
export function modifierFiche(pid, fiche, apres) {
  const m = ouvrirModale(`<form class="formulaire-fiche" novalidate><div class="sur-titre">Fichier importé</div>
      <h2 id="modale-titre">Fiche du dossier</h2>${champsFiche(fiche || {})}
      <div class="zone-erreur" aria-live="assertive"></div>
      <div class="actions-fiche"><button type="submit" class="btn primaire">Enregistrer</button>
        <button type="button" class="btn" data-fermer>Annuler</button></div></form>`);
  const form = m.querySelector("form");
  const lire = brancherFiche(form);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api(`/api/parties/${pid}/fiche`, { method: "PUT", corps: lire() });
      m.fermer();
      apres();
    } catch (err) { montrerErreur(form.querySelector(".zone-erreur"), err); }
  });
}

// ---------------------------------------------------------------------------
// Lettre du client (R-SC-08)
// ---------------------------------------------------------------------------
/** Un courrier (lettre du client ou lettre de livraison) : en-tête, objet, corps, signature, note d'Inès. */
export function courrier(l, surTitre) {
  const e = l.expediteur;
  const fonction = e.organisation === e.nom ? e.fonction : `${e.fonction} · ${e.organisation}`;
  const note = (l.note || []).length ? `<aside class="note-ines">${avatar(INES, 40)}<div>
      <strong>Note d'Inès Garnier · cheffe de projet</strong>${l.note.map((p) => `<p>${esc(p)}</p>`).join("")}</div></aside>` : "";
  return `<article class="courrier">
    <header class="courrier-tete"><strong>${esc(e.organisation)}</strong>
      <div class="destinataire">À ${esc(l.destinataire)}<br>Objet : ${esc(l.objet)}</div></header>
    <div class="sur-titre accent">${esc(surTitre)}</div>
    <h2>Madame, Monsieur,</h2>
    ${l.paragraphes.map((p) => `<p>${esc(p)}</p>`).join("")}
    <div class="signature">${esc(l.formule)}<em>${esc(e.nom)}</em>${esc(fonction)}</div>
    ${note}</article>`;
}

/** Lettre du client avant le cadrage : celle de l'exemple, ou celle construite d'après la fiche saisie. */
export async function pageLettre(app, chemin) {
  const fiche = ficheEnCours(chemin);
  const r = await api("/api/lettre", { corps: { chemin, ...(fiche ? { fiche } : {}) } });
  const d = r.dossier;
  majBarre({ etapes: [d.organisation, "Lettre du client"] });
  const importe = fiche !== null;
  app.innerHTML = `<div class="page"><div class="courrier-page">
    ${courrier(r.lettre, "Dossier client · courrier reçu")}
    <aside class="carte cote"><h3>Avant de commencer</h3>
      <p>Lisez la demande du client, puis choisissez avec Inès la colonne à prévoir.</p>
      <button type="button" class="btn primaire grand" data-cadrage>Passer au cadrage →</button>
      ${importe ? `<a class="btn" href="#/fiche?chemin=${encodeURIComponent(chemin)}">Modifier la fiche</a>` : ""}
      <p>Vous pourrez relire ce courrier et l'ordre de mission depuis la carte.</p></aside>
  </div></div>`;
  collerSansCouper(app.querySelector(".cote"));
  app.querySelector("[data-cadrage]").addEventListener("click", () => {
    location.hash = `#/cadrage?chemin=${encodeURIComponent(chemin)}`;
  });
  app.querySelector("[data-cadrage]").focus({ preventScroll: true });
}

/** La lettre relue depuis la carte (« Relire le brief du client »). */
export async function pageLettrePartie(app, pid) {
  const c = await api(`/api/parties/${pid}`);
  majBarre({ partie: c.partie, titre: "Lettre du client", xp: c.partie.xp });
  app.innerHTML = `<div class="page"><div class="courrier-page">
    ${courrier(c.lettre, "Dossier client · courrier reçu")}
    <aside class="carte cote"><h3>Le dossier</h3>
      <a class="btn primaire" href="#/p/${esc(pid)}">Revenir à la carte</a>
      <a class="btn" href="#/p/${esc(pid)}/ordre">Ordre de mission</a>
      ${c.fiche !== null ? `<button type="button" class="btn" data-fiche>Modifier la fiche</button>` : ""}</aside>
  </div></div>`;
  collerSansCouper(app.querySelector(".cote"));
  app.querySelector("[data-fiche]")?.addEventListener("click", () => modifierFiche(pid, c.fiche, () => pageLettrePartie(app, pid)));
}

// ---------------------------------------------------------------------------
// Ordre de mission (R-SC-10)
// ---------------------------------------------------------------------------
/** La question reformulée, la cible mise en valeur ; le reste en texte échappé. */
function questionAvecCible(question, cible) {
  const k = question.indexOf(cible);
  if (k < 0) return esc(question);
  return `${esc(question.slice(0, k))}<strong><code>${esc(cible)}</code></strong>${esc(question.slice(k + cible.length))}`;
}

/** Une déduction « Titre : explication » en fait titré ; les `noms` de colonnes passent en code. */
function fait(texte) {
  const k = texte.indexOf(" : ");
  if (k < 0) return `<div class="fait">${enLigne(texte)}</div>`;
  return `<div class="fait"><strong>${esc(texte.slice(0, k))}</strong>${enLigne(texte.slice(k + 3))}</div>`;
}

/** Ordre de mission (R-SC-10), à la fin du cadrage puis relisible depuis la carte. */
export async function pageOrdre(app, pid) {
  const c = await api(`/api/parties/${pid}`);
  const o = c.ordre;
  majBarre({ partie: c.partie, titre: "Ordre de mission", xp: c.partie.xp });
  const debut = !c.partie.faites && !c.partie.derniere_mission;
  app.innerHTML = `<div class="page"><article class="ordre">
    <header class="ordre-tete"><div><div class="sur-titre accent">${esc(o.cabinet)} · document de mission</div><h1>Ordre de mission</h1></div>
      <dl><dt>Client</dt><dd>${esc(o.client)}</dd><dt>Interlocuteur</dt><dd>${esc(o.interlocuteur)}</dd>
        <dt>Durée</dt><dd>${esc(o.duree)}</dd></dl></header>
    <div class="sur-titre accent">Question retenue après cadrage</div>
    <p class="grande-question">${questionAvecCible(o.question, c.partie.cible)}</p>
    <div class="ordre-colonnes">
      <section><h2>Ce que le jeu a déduit du fichier</h2>${o.deductions.map(fait).join("")}</section>
      <section><h2>Le plan des trois semaines</h2>
        <ol class="plan">${o.semaines.map((s) => `<li><b>${s.numero}</b><span><strong>${esc(s.objectif)}</strong>${esc(s.soutenance)}</span></li>`).join("")}</ol>
        <div class="fait"><strong>Barème des missions</strong>${esc(o.bareme)}</div></section>
    </div>
    <footer class="ordre-pied"><p>${esc(o.conclusion)}</p>
      <button type="button" class="btn primaire grand" data-carte>${debut ? "Commencer la semaine 1 →" : "Revenir à la carte →"}</button></footer>
  </article></div>`;
  const vers = app.querySelector("[data-carte]");
  vers.addEventListener("click", () => { location.hash = `#/p/${pid}`; });
  vers.focus({ preventScroll: true });
}

// ---------------------------------------------------------------------------
// Encarts de la carte et de la mission : bulle d'Inès, retour du jury (R-SC-12)
// ---------------------------------------------------------------------------
/**
 * Modale accessible : titre annoncé, `Échap` et le fond la ferment, le focus revient au déclencheur.
 * Le contenu doit porter un titre `id="modale-titre"` et ses boutons de fermeture `data-fermer`.
 */
export function ouvrirModale(contenu) {
  const declencheur = document.activeElement;
  const m = el(`<div class="modale-fond"><div class="carte modale" role="dialog" aria-modal="true" aria-labelledby="modale-titre">${contenu}</div></div>`);
  const fermer = () => {
    m.remove();
    document.removeEventListener("keydown", clavier);
    declencheur?.focus?.();
  };
  const clavier = (e) => { if (e.key === "Escape") fermer(); };
  m.fermer = fermer;
  m.addEventListener("click", (e) => { if (e.target === m || e.target.closest("[data-fermer]")) fermer(); });
  document.addEventListener("keydown", clavier);
  document.body.appendChild(m);
  (m.querySelector("[autofocus], .btn.primaire, button") || m).focus();
  return m;
}

/** Bulle d'Inès d'un chapitre ; `action` : libellé du bouton qui la ferme ; `idTexte` : identifiant du texte,
 * qui donne son nom à l'encart (`modale-titre` quand la bulle est relue en modale). */
export function bulleInes(ch, action, idTexte = `bulle-${ch.id}`) {
  return `<section class="bulle-ines" aria-labelledby="${esc(idTexte)}">
    <div class="orateur">${avatar(INES, 48)}<div><strong>Inès Garnier</strong><small>Cheffe de projet · ouverture du chapitre « ${esc(ch.nom)} »</small></div></div>
    <p class="chapo" id="${esc(idTexte)}">${esc(ch.bulle)}</p>
    <button type="button" class="btn primaire" data-fermer data-vu="${esc(ch.id)}">${esc(action)}</button></section>`;
}

/** Retour du jury après une soutenance réussie : une phrase par membre, puis la suite du dossier. */
export function retourJury(jury, contexte) {
  return `<div class="jury-retour">
    <header><div class="sur-titre">Soutenance réussie · ${esc(contexte)}</div><h2 id="modale-titre">Le jury vous répond</h2>
      <p>Trois regards sur votre travail, puis la suite du dossier.</p></header>
    <div class="jury-corps">${jury.membres.map((m, k) => `<div class="reponse">${avatar(m, 44, ROLES_JURY[k])}
      <div><strong>${esc(m.nom)} · ${esc(m.role)}</strong><p>${esc(m.texte)}</p></div></div>`).join("")}
      <div class="suite"><strong>La suite</strong>${esc(jury.suite)}</div></div></div>`;
}

/** Ouvre le retour du jury en modale ; `lienEpilogue` ajoute l'accès à la lettre de livraison. */
export function montrerJury(jury, contexte, lienEpilogue = null) {
  return ouvrirModale(`${retourJury(jury, contexte)}
    <div class="actions-modale">${lienEpilogue ? `<a class="btn primaire" href="${esc(lienEpilogue)}" data-fermer>Lire la lettre du client →</a>` : ""}
      <button type="button" class="btn ${lienEpilogue ? "" : "primaire"}" data-fermer>Continuer</button></div>`);
}

/** Marque la bulle d'un chapitre comme vue (elle ne s'ouvrira plus d'elle-même, A-SC-04). */
export async function bulleVue(pid, cid) {
  try { await api(`/api/parties/${pid}/chapitres/${cid}/vu`, { corps: {} }); } catch (e) {
    if (!(e instanceof SessionExpiree)) toast(e.message, 4000);
  }
}

// ---------------------------------------------------------------------------
// Épilogue (R-SC-13)
// ---------------------------------------------------------------------------
/** Épilogue (R-SC-13) : lettre de livraison du client, bilan, invitation à la suite. */
export async function pageEpilogue(app, pid) {
  const c = await api(`/api/parties/${pid}`);
  if (!c.epilogue) { location.hash = `#/p/${pid}`; return; }
  const e = c.epilogue;
  majBarre({ partie: c.partie, titre: "Livraison au client", xp: c.partie.xp });
  app.innerHTML = `<div class="page"><div class="epilogue">
    <div class="sur-titre accent">Épilogue · après la soutenance finale</div>
    <h1 class="titre-page">Votre recommandation est livrée</h1>
    ${courrier(e.lettre, "Dossier client · lettre de livraison")}
    <section class="carte bilan"><h2>Bilan de votre mission</h2>
      <div class="chiffres-bilan"><div><b>${nombre(e.bilan.missions, 0)}</b><small>missions réussies</small></div>
        <div><b>${nombre(e.bilan.xp, 0)} XP</b><small>meilleur score gardé pour chaque mission</small></div>
        <div><b>${nombre(e.bilan.competences, 0)}</b><small>compétences travaillées avec succès</small></div></div>
      <p>${esc(e.invitation)}</p>
      <a class="btn primaire grand" href="#/p/${esc(pid)}">Explorer la suite →</a></section>
  </div></div>`;
}
