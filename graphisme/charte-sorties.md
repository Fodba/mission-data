# Charte des sorties du carnet

Référence visuelle : `graphisme/maquettes/sorties.html` (CSS intégré, à reprendre tel quel dans `mission_data/web/style.css`, sans le bloc « Cadre de la maquette »).
Identité inchangée : tokens `:root` existants. Les nouveaux tokens sont listés au § Tokens.

## Principes

- Une cellule est un objet unique : code, sortie et pied sont dans la même carte. Rien ne flotte sur le papier.
- On montre ce que le joueur a demandé, rangé : un bloc par affichage, dans l'ordre d'exécution.
- Les données sont présentées comme en Python : point décimal, noms et types en police code. L'interface autour parle français : virgule décimale (« 1,2 s »), libellés.
- Le texte que le joueur a écrit lui-même (chaîne imprimée) n'est jamais retouché. On ne met en forme que les objets.
- La couleur signale un état (erreur, avertissement, valeur manquante, en cours), jamais une décoration.

## Nombres (affichage ; la valeur exacte est dans `title` et c'est elle qui est copiée)

1. Entier, ou flottant entier (`1297.0`) : sans décimales, `1 297`.
2. Séparateur des milliers : espace fine insécable U+202F, dès 4 chiffres (`1 364`, `63 770.43`). Même règle dans les index.
3. Séparateur décimal des données : le point (`39.14`). Il évite la confusion avec un texte « 27,9 » mal lu (enjeu de la mission 1) et correspond à ce que le joueur tape.
4. |x| ≥ 1 : 2 décimales fixes (`5.60`, `13 255.31`).
5. 0 < |x| < 1 : 3 chiffres significatifs (`0.307`, `0.0303`, `0.0909`).
6. |x| < 10⁻⁴ ou ≥ 10¹² : notation scientifique à 3 chiffres significatifs, rendue `1.23 × 10⁻⁵` (exposant en `<sup>`).
7. Négatif : signe moins U+2212 (`−3.20`).
8. NaN, None, NaT : pastille `.so-nan` « NaN » (ambre sur ambre clair), avec `title="valeur manquante"`.
9. `inf` : `∞` / `−∞`, en `--encre-2`.
10. Booléens : `True` / `False` en police code.
11. Nombre seul en dernière expression : `.so-nombre`, 24 px / 600, chiffres tabulaires, suivi du type en 12 px code `--encre-3`.
12. Dans les tableaux, tous les nombres sont en chiffres tabulaires (`font-variant-numeric: tabular-nums`), alignés à droite. Le texte est aligné à gauche.
13. Chaîne de caractères en cellule de tableau : `--encre-2`, alignée à gauche, sans guillemets.
14. Nombres dans un `print` mêlant texte et valeurs (`print(i, region, charges)`) : chaque argument numérique est formaté selon 1 à 7, les chaînes restent telles quelles.
15. Durées (interface) : `0,02 s`, `1,2 s`, `1 min 04 s` au-delà de 60 s.

## Hiérarchie dans la zone de sortie

1. Ordre : flux chronologique des affichages (prints et avertissements entremêlés, comme ils se produisent), puis le résultat de la dernière expression, puis les figures, puis l'erreur éventuelle (toujours en dernier).
2. Espacement entre blocs : 10 px. Marges internes de `.sortie` : 12 px en haut et en bas, 16 px à droite, 44 px à gauche (alignée sur le texte du code).
3. Bloc d'objet = `.so-entete` (12 px, type en 650, forme en chiffres tabulaires, nom/dtype en code) + contenu, 6 px d'écart.
4. Formes : « DataFrame · 1 364 lignes × 7 colonnes · 10 lignes affichées », « Series · count · 6 valeurs · int64 », « array · 12 valeurs · float64 », « dict · 3 clés ».
5. Deux petites Series ou listes consécutives (≤ 12 lignes chacune) se placent côte à côte (`.so-groupe`, écart 14 px × 28 px).
6. Repli : au-delà de 280 px de hauteur, `.sortie.repliee` avec un fondu de 72 px. Le bouton `.deplier` affiche « Afficher tout · N lignes » ou « Replier ». Un tableau a son propre plafond (420 px, en-tête collant) et ne déclenche pas le repli à lui seul.
7. Pied `.pied-cellule` (30 px, 12 px) : état à gauche (« ✓ Exécutée », « ● Erreur ligne n », « Exécution… n s », « ● Code modifié… »), décompte facultatif (« · 4 affichages · 1 figure »), durée à droite.

## Couleurs par type de sortie

| Sortie | Fond | Texte | Signe |
|---|---|---|---|
| Texte imprimé `.so-texte` | `--sortie-fond` | `--encre` | aucun |
| Libellé/valeur `.so-kv` | — | libellé `--encre-2`, valeur `--encre` 650 | — |
| Puces `.so-puce` | `--papier` | `--encre`, code | bord `--trait` ; cliquable : survol `--accent-clair` |
| Tableau `.so-df` | `--carte`, en-tête `#faf9f6`, index `#fdfcfa` | `--encre`, index `--encre-3` | filets `--filet-doux` |
| Type numérique `.dt-num` | — | `--bleu` | — |
| Type texte `.dt-txt` | — | `--encre-2` | — |
| Zéro dans un comptage `.zero` | — | `#b3b8bf` | — |
| Valeur à signaler `.signal` (effectif de NaN > 0) | — | `--ambre` 650 | — |
| Manquant `.so-nan` | `--ambre-clair` | `--ambre` | pastille |
| Barre de proportion `.so-serie td.barre` | `--accent-clair` | — | — |
| Avertissement `.so-avert` | `--ambre-clair` | `#5d3a0c` | filet gauche 3 px `--ambre`, ⚠ |
| Erreur `.so-erreur` | `--rouge-voile` | `#4a1a12`, titre `#7a2418` | filet gauche 3 px `--rouge`, pastille « ! » |
| Suggestion d'erreur | `--vert-clair` | `--vert` | puce |
| Figure `.so-figure` | `#fff` | — | bord `--trait`, rayon 8 px |

Contrastes (texte normal ≥ 4,5:1) : `--encre-2` sur `--sortie-fond` ≈ 7,8:1 ; `--ambre` sur `--ambre-clair` ≈ 3,9:1, donc réservé à du gras ≥ 11 px dans une pastille ou à une icône ; `#5d3a0c` sur `--ambre-clair` ≈ 8,7:1 ; `#7a2418` sur `--rouge-voile` ≈ 9,2:1 ; `--vert` sur `--sortie-fond` ≈ 5,1:1 ; `--bleu` sur blanc ≈ 6,5:1 ; `--encre-3` ≈ 3,2:1 sur blanc, réservé aux éléments non essentiels (numéros de ligne, durées, index).

## États de cellule (classes sur `.cellule`)

| Classe | Gouttière | Carte | Pied |
|---|---|---|---|
| `.vierge` | `[ ]`, pastille creuse | normale ; invite « Écrivez du Python ici… » en italique `--encre-3` | absent ; raccourcis `.invite` sous la carte (dernière cellule vierge seulement) |
| (exécutée, défaut) | `[n]`, pastille `--vert` | bord `--trait`, survol `--trait-2` | « ✓ Exécutée » `--vert` |
| `.active` | inchangée | bord `--accent` + halo 3 px `--accent-clair` ; outils visibles | inchangé |
| `.en-cours` | `[*]` `--ambre`, pastille qui pulse | barre de 2 px qui balaie le haut, dégradé `--ambre` 1,1 s | « Exécution… n s » (chrono, 100 ms), bouton « ■ Interrompre », « en file : n cellules » |
| `.en-erreur` | `[n]` `--rouge`, pastille rouge | filet intérieur gauche 3 px `--rouge` ; ligne fautive du code en `--rouge-voile`, segment fautif souligné en vague | « ● Erreur ligne n » cliquable (place le curseur sur la ligne) |
| `.perimee` | pastille `--trait-2` | sortie à 55 % d'opacité | « ● Code modifié depuis l'exécution · Maj+Entrée pour mettre à jour » en `--ambre` |

À l'exécution, la sortie précédente est effacée dès le lancement, et non à la réception du résultat.

## Erreurs : structure et messages

Structure `.so-erreur` :
- `.titre` : icône, phrase française, objet en cause en code ;
- `p` : une ou deux phrases d'explication ;
- `.ligne-fautive` : n° et ligne de la cellule, segment souligné ;
- aide contextuelle (puces, suggestion) ;
- `details` « Détails techniques · <TypeErreur> » replié, avec la pile réduite aux frames de la cellule, suivie de « (n étapes internes de pandas masquées) ».

Messages minimaux :
- `KeyError` sur `df[...]` ou `.loc` → « Colonne introuvable : 'x' », puis les colonnes disponibles et « Vouliez-vous dire » (`difflib.get_close_matches`, seuil 0,6) ;
- `NameError` → « Nom inconnu : x ». Explication : « Cette variable n'existe pas encore : la cellule qui la crée a-t-elle été exécutée ? ». Suggestion parmi les variables du noyau ;
- `AttributeError` sur DataFrame/Series → « x n'a pas d'attribut ou de méthode 'y' », suggestion parmi `dir()` public ;
- `SyntaxError` / `IndentationError` → « Erreur de syntaxe ligne n », avec un caret sous la colonne fautive ;
- `TypeError` « unsupported operand » ou « could not convert string to float » → « Opération impossible sur du texte ». Explication : « une colonne lue comme du texte (`object`) ne se calcule pas ; vérifiez le séparateur décimal » ;
- `ValueError` de scikit-learn sur NaN → « Valeurs manquantes dans X », avec les colonnes concernées ;
- `ModuleNotFoundError` → « Bibliothèque non disponible dans le jeu : x », avec la liste des bibliothèques disponibles ;
- autres → titre = « <TypeErreur> : message » brut, et les détails repliés tout de même.

## Avertissements

- Capturés à part (`warnings.catch_warnings(record=True)`), et non mêlés au texte imprimé.
- Rendu `.so-avert` : « Avertissement · ligne n » (ligne de la cellule, jamais `<cellule-7>`), catégorie en code 11,5 px, message.
- Doublons fusionnés, avec le compteur `.nb` « ×n ».
- `FutureWarning` et `DeprecationWarning` venant des bibliothèques : repliés sous « 1 avertissement technique » (`details`).

## Figures

Style matplotlib appliqué par le noyau (rcParams) :
- `axes.prop_cycle` : `#1d6b66, #a8681a, #2f5f9e, #ad3b2b, #2b7a4b, #48515d` ;
- `axes.spines.top/right: False` ; arêtes `#cfcabe` ;
- `axes.grid: True`, `axes.grid.axis: y`, `grid.color: #ebe8e0`, `axes.axisbelow: True` ;
- `font.family: Segoe UI, DejaVu Sans`, `font.size: 10`, `axes.titlesize: 12`, `axes.titleweight: 600`, `axes.titlelocation: left` ;
- `xtick/ytick.color: #48515d`, `axes.labelcolor: #48515d`, `text.color: #1a1f26` ;
- `figure.facecolor: white`, `figure.dpi: 144`, affichage à 50 % (largeur CSS = largeur PNG / 2), `savefig.bbox: tight`.

Autres règles :
- traduction des libellés automatiques de pandas : « Frequency » → « Effectif » (seulement si le joueur n'a pas fixé `ylabel`) ;
- cadre `.so-figure` : padding 6 px, `width: max-content; max-width: 100%` ;
- actions au survol : « ⤢ Agrandir » (fenêtre modale à 90 % de l'écran) et « ↓ Enregistrer l'image » (`mission-<id>-figure-<n>.png`).

## Espacements et typographie

- Gouttière de cellule : 52 px. Écart entre cellules : 18 px. Rayon de carte : 10 px, tableaux et figures : 8 px, puces : 5 px.
- Code : Cascadia Code 13,5 px / 1,55 ; numéros de ligne 12 px `#c3c7cc` ; retour à la ligne activé, suite en retrait de 4 ch avec ↪.
- Texte imprimé : 13 px / 1,55. Tableaux : 12,5 px, cellules de 5 × 12 px. Libellés d'en-tête : 12 px.
- Barre d'outils : boutons de 30 px, rayon 7 px, groupes séparés par un filet de 20 px ; état du noyau en capsule.
- Outils de cellule : 28 × 28 px, `--encre-3` ; infobulle `--nuit` avec raccourci ; la suppression ne passe au rouge qu'au survol.

## Tokens ajoutés

```css
--sortie-fond: #fcfbf8;   /* zone de sortie et pied */
--filet-doux: #efece5;    /* filets internes de cellule et de tableau */
--rouge-voile: #fdf3f1;   /* fond d'erreur, ligne fautive */
--t-kw: #7b3fb5; --t-fn: #2f5f9e; --t-str: #2b7a4b; --t-num: #a8681a; --t-com: #87909b; /* coloration Python, si le thème CodeMirror est revu */
```

## Classes proposées

- Cellule : `.cellule` (+ `.vierge`, `.active`, `.en-cours`, `.en-erreur`, `.perimee`), `.gouttiere` (avec `<i>` pastille), `.carte-cellule` (remplace `.editeur-boite` comme conteneur commun), `.outils-cellule`, `.ic`, `.ic.suppr`, `.bulle`, `.sortie` (+ `.repliee`), `.deplier`, `.pied-cellule` (`.ok`, `.ko`, `.encours`, `.duree`, `.stop`, `.lien`), `.invite`, `.kbd-t`, `.ajout`.
- Blocs de sortie : `.so-texte`, `.so-kv` (`.lib`, `.val`), `.so-puces`, `.so-puce`, `.so-entete` (`.type`, `.forme`, `.nom`), `.so-groupe`, `.so-nombre`, `.so-dict`, `.so-df-boite`, `table.so-df` (`td.txt`, `tr.coupe`, `.zero`, `.signal`), `.so-serie` (`td.barre`, `--p`), `.so-array`, `.so-nan`, `.dt-num`, `.dt-txt`, `.so-avert` (`.ico`, `.cat`, `.nb`), `.so-erreur` (`.titre`, `.ligne-fautive`, `.etiq`, `.suggestion`, `details`), `.so-figure` (`.actions`).
- Barre d'outils : `.outils-nb`, `.btn`, `.btn.principal`, `.sep`, `.etat-noyau` (+ `.occupe`).
- Classes remplacées : `.sortie pre`, `.sortie .resultat`, `.sortie .erreur`, `.sortie .duree`, `.tableau-df-boite`, `table.tableau-df` (garder `.tableau-df` comme alias le temps de la migration si d'autres écrans l'utilisent).

## Protocole attendu du noyau (pour Codo)

`sorties: [ {type: "texte"|"kv"|"objet"|"avert", …} ]` dans l'ordre, puis `resultat` (objet typé), `figures`, `erreur`.
Un objet typé porte :
- `genre` : `dataframe`, `series`, `array`, `dict`, `liste`, `nombre`, `texte` ou `autre` ;
- `forme` ;
- `dtypes` ;
- les lignes affichées, déjà formatées, avec pour chaque nombre sa valeur brute (pour `title` et la copie) ;
- `coupe` : nombre de lignes masquées.

Une erreur porte :
- `type`, `titre_fr`, `explication`, `ligne` ;
- `segment` (début, fin) ;
- `aide` : `{colonnes: [...], suggestion: "..."}` ;
- `trace_cellule` et `frames_masquees`.
