# Verdict de rendu : espace de code (après implémentation)

Sources : `captures/code/apres/01` à `05`, `captures/05_mission_echec.png`, `08_figure_variables.png`, `09_constats.png`, `20_decomposition.png`.
Référence : `graphisme/maquettes/sorties.html`, `graphisme/charte-sorties.md`.
Bilan : la cible est atteinte pour l'essentiel. Les sorties typées, l'erreur expliquée, les états de cellule, la barre d'outils et le panneau Variables sont conformes. Je ne garde ci-dessous que ce qui mérite d'être corrigé avant de montrer à Fef.
Écarts acceptés, non repris : « Interrompre », soulignement dans l'éditeur, variables « À rendre » épinglées, groupe Brouillon.

## Bloquant

1. **Texte d'invite tronqué : « ivez du Python ici… »** (05_mission_echec, 08, 09, cellule vierge).
   Problème : les premiers caractères (« Écr ») passent sous la gouttière des numéros de ligne, et c'est visible sur chaque nouvelle cellule.
   Correction : le placeholder CodeMirror doit être dans `.cm-content` et non dans un élément en position absolue décalé, ou il faut lui donner le même `padding-left` que le texte. Vérifier sur une cellule vierge que l'on lit « Écrivez du Python ici… » en entier, en italique `--encre-3`.

2. **Figures illisibles dès qu'elles sont larges** (08 : `figsize=(12, 4.5)`, 2 sous-graphiques ; 20 : 4 sous-graphiques).
   Problème : la règle « 144 dpi affiché à 50 % » réduit encore la figure pour la faire tenir dans la colonne, ce qui donne des graduations de 6 à 7 px. Les titres et les libellés d'axes (« charges », « smoker ») sont à peine lisibles. Les graduations `10000 … 60000` n'ont pas de séparateur. C'est rédhibitoire, puisque la mission 13 note justement « titres, axes, lisibilité ».
   Correction :
   - côté noyau : `font.size: 11`, `axes.titlesize: 12.5`, `axes.labelsize: 11`, `xtick/ytick.labelsize: 10` ;
   - formateur de graduations par défaut avec espace fine pour les milliers (`10 000`), via `matplotlib.ticker.FuncFormatter`, appliqué aux axes numériques non formatés par le joueur ;
   - côté page : si le facteur de réduction affiché (largeur CSS ÷ (largeur PNG / 2)) passe sous 0,8, la figure prend toute la largeur de la carte. Elle sort du retrait gauche de 44 px de `.sortie` (`margin-left: -28px`, `max-width: calc(100% + 28px)`). Le bouton « ⤢ Agrandir » est alors affiché en permanence, et non au seul survol ;
   - critère : sur 08, panneau Variables ouvert, les graduations mesurent au moins 10 px à l'écran.

## Important

3. **Le repli cache le résultat de la cellule** (02_sorties_2, cellule [4] : « Afficher tout · 13 lignes »).
   Problème :
   - trois petits objets (Series, array, value_counts) dépassent 280 px, et le résultat de la dernière expression, ce que le joueur cherche, est masqué sous le fondu ;
   - « 13 lignes » ne correspond à rien de visible.
   Correction :
   - le repli ne s'applique qu'au flux des affichages (prints), jamais au résultat, aux figures ni à l'erreur ;
   - seuil porté à 360 px ;
   - libellé « Afficher tout · N lignes » seulement pour du texte imprimé, sinon « Afficher les N affichages ».

4. **Series de `isna().sum()` traitée comme un comptage** (02_sorties_1, 03_verdict, cellule [1], Series de droite).
   Problème : des barres de proportion s'affichent, et les 67 âges et 67 sexes manquants ne sont pas signalés en ambre, alors que c'est le constat que la mission veut faire voir.
   Correction :
   - barres réservées au résultat de `value_counts` (Series nommée `count` ou `proportion`) ;
   - Series d'entiers ordinaire : zéros en `.zero`, et valeurs non nulles en `.signal` (ambre 650) quand le nom ou l'origine indique un décompte de manquants (`isna`/`isnull` suivi de `sum`). À défaut de pouvoir le détecter, ni barre ni couleur.

5. **Series des types : en-tête trompeur, types non colorés** (même cellule, Series de gauche).
   Problème : « Series · 7 valeurs · object » laisse croire que les colonnes sont du texte, et `float64`/`int64` sont de la même couleur que `object`.
   Correction : pour un `df.dtypes`, l'en-tête est « Series · 7 valeurs · types des colonnes ». Les valeurs passent en `.dt-num` (`--bleu`) pour les types numériques et en `.dt-txt` (`--encre-2`) pour `object`/`category`/`bool`, en police code.

6. **Nom de variable mis en capitales dans l'erreur** (02_sorties_3 et 02_sorties_4 : « COLONNES DE DF_BRUT »).
   Problème : `text-transform: uppercase` transforme l'identifiant Python en `DF_BRUT`, qui n'existe pas et que le joueur risque de recopier.
   Correction : « Colonnes de » reste en petites capitales, mais le nom passe dans un `<code>` avec `text-transform: none`, sans capitales et à la casse exacte : « COLONNES DE `df_brut` ».

7. **Panneau Variables : chemin brut, échappé et trop long** (08, 09, 20 : `str · 'C:\\Users\\fef\\AppData\\L…`).
   Problème : la valeur est donnée par `repr`, avec des barres obliques doublées. Elle commence par le dossier de l'utilisateur et se coupe avant la seule partie utile, le nom du fichier.
   Correction : pour une `str`, afficher la valeur sans `repr`. Pour un chemin (existant ou contenant `\`/`/`), afficher une ellipse au milieu qui garde le nom de fichier (`…\assurance\export.csv`), avec le chemin complet en `title`.

8. **Libellé d'axe coupé sur la décomposition** (20 : « esid » au lieu de « Resid », 4ᵉ sous-graphique).
   Correction : `savefig(bbox_inches='tight', pad_inches=0.15)` pour toutes les figures capturées. Vérifier que le cadre `.so-figure` ne rogne pas l'image (`overflow: visible`, pas de hauteur fixe).

## Mineur

9. **Grille verticale sur les figures** (02_sorties_4, 08).
   Correction : `axes.grid.axis: 'y'`, comme dans la charte.

10. **Valeurs aberrantes du boxplot en noir plein** (08).
    Correction : `boxplot.flierprops.markeredgecolor: #1d6b66`, `markersize: 4`, `alpha 0.5`. Boîtes : bord `#1d6b66`, médiane `#a8681a`.

11. **Pied sans décompte d'avertissements** (02_sorties_4, cellule [6] : « 1 figure » seulement).
    Correction : « · 1 avertissement · 1 figure ».

12. **La capsule du noyau ne nomme pas la cellule en cours** (05_en_cours : « Occupé »).
    Correction : « Occupé · cellule [7] ». Un clic sur la capsule fait défiler jusqu'à la cellule.

13. **Mise en évidence des variables modifiées trop pâle et persistante** (20 : `dec`, `ok`, `r` sur fond à peine teinté).
    Correction : fond `--accent-clair` plein à l'apparition, qui s'estompe en 1,5 s puis disparaît, selon la charte, au lieu d'une teinte fixe.
