# Charte globale — Mission Data

## Promesse visuelle

Un nouveau joueur doit voir un cabinet de conseil et son **dossier client** avant de voir un logiciel d'analyse. À chaque étape, le document utile prend la place principale : courrier pour la demande, aperçu pour le cadrage, carte pour le parcours, carnet pour la mission, cours pour apprendre. La barre du jeu reste mince et donne toujours le chemin vers la carte. La progression se lit comme une enquête professionnelle en trois semaines ; les extensions viennent après la livraison.

Cette charte englobe `charte-sorties.md` et ne change ni son format des nombres ni l'unité visuelle code–sortie–pied. Les corrections demandées par `verdict-apres.md` priment sur les détails de cette première charte (en particulier la lisibilité des figures et le repli des sorties).

## Fondations directement utilisables

`tokens.css` reprend les variables de `mission_data/web/style.css`, ajoute les jetons de la charte des sorties et quelques jetons globaux. Aucun chargement de police ou d'image distante. Les maquettes répètent leurs styles en interne pour fonctionner depuis le disque ; le jeu peut importer les jetons puis porter les composants dans sa feuille unique.

| Rôle | Jeton / valeur | Emploi |
|---|---|---|
| Fond de travail | `--papier` `#f4f2ed` | page, carte des missions, aire autour du carnet |
| Surface lisible | `--carte` `#fff`, `--sortie-fond` `#fcfbf8` | lettres, cours, cellules, sorties |
| Texte | `--encre` `#1a1f26`, `--encre-2` `#48515d` | texte principal et secondaire essentiel |
| Action | `--accent` `#1d6b66`, `--accent-fonce` `#134f4b`, `--accent-clair` `#e1efec` | bouton principal, lien, sélection, focus |
| Réussite | `--vert` `#2b7a4b`, `--vert-clair` `#e0f1e6` | statut et bilan, avec texte explicite |
| Prudence | `--ambre-texte` `#5d3a0c`, `--ambre-clair` `#f7ecd9` | avertissement, réseau ouvert, coût avant action |
| Erreur | `--rouge-texte` `#7a2418`, `--rouge-voile` `#fdf3f1` | erreur expliquée, sans trace brute |
| Structure | `--trait` `#e1ddd3`, `--filet-doux` `#efece5` | séparation discrète, jamais un quadrillage dominant |

Contrastes calculés en sRGB (WCAG) : `--encre`/blanc **16,56:1**, `--encre-2`/blanc **8,04:1**, blanc/`--accent` **6,27:1**, `--ambre-texte`/`--ambre-clair` **8,65:1**, `--rouge-texte`/`--rouge-voile` **9,21:1**. `--encre-3`/blanc donne **3,23:1** : seuls repères accessoires, jamais consigne, placeholder essentiel ou libellé de champ. `--ambre`/`--ambre-clair` est insuffisant pour un petit texte courant : employer `--ambre-texte`.

## Type, rythme, largeur

- Segoe UI locale pour le texte ; Segoe UI Variable Display pour les titres si installée ; Cascadia Code locale puis Consolas pour le Python et les noms exacts de colonnes. Aucune police distante.
- Corps 15–16 px / 1,5 ; lecture longue 16 px / 1,65 ; titres de page 28–34 px ; titre de carte 18–21 px ; code 13,5 px / 1,55. Éviter les capitales pour les identifiants Python.
- Échelle d'espacement 4, 8, 12, 16, 24, 32, 48, 64 px. Dossier et cours : colonne de lecture de 680–740 px. Page : 1240 px maximum, sauf carte et carnet. Commandes à cible d'au moins 40 × 40 px ; outils compacts du carnet selon `charte-sorties.md` avec cible réelle agrandie.
- Sur 1366 × 768, l'objet principal reste visible au premier écran. Sur 768 px de large, les colonnes secondaires passent sous l'objet, sans recouvrir ses commandes. Défilement de page explicite, aucun contenu caché sous la barre.

## Langage graphique

Les dossiers ont la présence d'un papier manipulé : titre précis, référence discrète, signature, filet et marge généreuse. Les cartes des clients portent leur **question métier** en titre, jamais seulement `assurance.csv`. Portraits et lieux sont des PNG locaux au trait doux ; l'espace prévu reste un cadre de remplacement sobre jusqu'à leur livraison. Pas de décoration à base de graphiques qui pourrait passer pour un résultat de données. Les schémas de cours sont des PNG légendés ; texte alternatif et chiffres lisibles. Iconographie simple, avec libellé à côté : icône seule uniquement pour un outil déjà appris et muni d'un nom accessible.

La couleur signale un sens, toujours doublé d'un mot : « À faire », « Réussie », « Indisponible : pas de date », « Avertissement », « Erreur ». Une mission indisponible garde son intitulé et sa raison. L'XP est visible, mais ne domine jamais la question du client.

## Composants et comportements

| Composant | Règle de composition |
|---|---|
| Barre haute | 52 px ; marque, partie/écran en fil d'Ariane, retour « Carte », accès Cours/Aide ; bandeau global directement en dessous. |
| Action principale | Une seule par étape : « Choisir mon premier dossier », « Passer au cadrage », « Commencer la semaine 1 », « Soumettre ». Le bouton reste proche de l'objet. Secondaires en contour ou texte. |
| Carte de dossier | Organisation + secteur, question en 2–3 lignes, une ligne du fichier, taille, action. Jamais de texte tronqué pour une question essentielle. |
| Courrier | Adresse, objet, corps, signature ; note d'Inès séparée par une marge et un ton de papier différent, sans allure de dialogue. |
| Fiche importée | Sur l'aperçu ; champs facultatifs explicites, exemple dans l'aide de champ, « Plus tard » de même visibilité qu'« Enregistrer ». Pas de fait métier deviné à partir d'un nom de colonne. |
| Carte | En-tête client/question/semaine, puis chapitre actif et prochaine mission ; récit court sous le titre du chapitre. Transition d'Inès et retour du jury sont des encarts fermables et relisibles. |
| Infobulle | Déclenchement au survol **et** au focus/clic, largeur 280–340 px, terme ou colonne en titre, explication en 1–2 phrases. Ne couvre pas la colonne ciblée. |
| Erreur | Sous la cellule : titre courant, « Ce qui s'est passé », « Pourquoi », « Comment avancer », ligne en cause, cours, puis `<details>` « Message de Python ». Message du jeu : trois phrases et action sur place. |
| Cours | Bibliothèque en six étapes avec recherche ; lecture en notebook avec idée en mots simples avant code, sortie réelle immédiatement après, « Comment lire ce résultat », « Dans le jeu » et « Sources ». Panneau de mission ferme avec `Échap` sans toucher au carnet. |
| Entraînement | 5 exercices ; même structure que la mission ; résultat et maîtrise avant → après ; aucun score de mission/XP attribué. |
| Bac à sable | État du noyau en mots ; bandeau « Noyau non isolé » permanent si l'option est active ; aide fondée sur l'état réellement détecté, dont « réseau ouvert ». |

La structure d'erreur de `docs/specs/erreurs-expliquees.md` remplace le repli ancien de `charte-sorties.md` qui pouvait afficher un titre Python brut : même une erreur inconnue porte « Erreur Python : {Type} », une démarche de diagnostic et un lien vers le guide.

## États obligatoires

Survol : légère variation de fond ou de bord, sans déplacement qui change la mise en page. Focus clavier : anneau externe 3 px `--accent-clair` + contour 2 px `--focus`, visible sur boutons, liens, onglets, champs et infobulles. Sélection : fond `--accent-clair` et bord `--accent`. Chargement : texte vivant « Préparation du bac à sable… » ou « Recherche des cours… », avec statut annoncé ; aucun spinner seul. Vide : expliquer le manque et proposer un chemin (« Aucune partie en cours. Choisissez un dossier ou apportez votre CSV. »). Erreur : cause et réparation immédiate, sans masquer le contenu saisi. Désactivé : raison affichée à côté, jamais par seule opacité. Validation : confirmation près de l'action et possibilité de continuer.

Clavier : ordre visuel de tabulation ; `Entrée` active les cartes et boutons, `Espace` les boutons, `Échap` ferme panneau/infobulle, `Maj+Entrée` exécute la cellule. Focus rendu à son déclencheur après fermeture. Les panneaux ont un titre annoncé ; les changements de statut sont en région `aria-live=polite` ou `role=alert` selon urgence. Respect de `prefers-reduced-motion`. Ne pas appeler un bouton « Copier » si son résultat n'est pas annoncé.

## Voix éditoriale

Vouvoiement partout. Inès est directe, encourageante et exigeante : « Regardons d'abord ce que contient ce fichier. » Le client formule un enjeu et une décision, jamais une commande technique. Le jury cite les résultats du joueur et leur limite. Phrases courtes, mots courants d'abord ; terme technique défini dans le lexique à sa première apparition. Les erreurs ne blâment pas : « La colonne `Age` n'existe pas dans ce tableau. Vérifiez la casse ; voyez les colonnes disponibles. » Elles ne donnent pas la réponse de la mission. Les chiffres d'interface prennent la virgule ; les données et le code gardent le point selon `charte-sorties.md`.
