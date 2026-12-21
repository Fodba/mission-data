# Critères de compréhension (ENF-11)

Ce qu'un apprenant qui découvre Mission Data doit voir, comprendre et savoir faire **en 5 minutes, sans lire le README**. Grapho juge sur captures (T05), Testo prévoit les captures de chaque état. Un critère non satisfait est un défaut, même si les tests sont verts.

| Id | Écran | Il voit | Il comprend | Il sait faire |
|---|---|---|---|---|
| C-01 | Accueil | une phrase qui dit ce qu'est le jeu ; deux chemins nets : « Déposer un CSV » et les 3 exemples décrits (sujet, lignes) ; ses parties en cours avec leur avancement | qu'il peut jouer sur **son** fichier, et que l'original n'est jamais modifié | lancer une partie sur un exemple en 2 clics ; reprendre une partie |
| C-02 | Cadrage | l'aperçu du fichier (colonnes, types, manquants) ; une invite claire « Cliquez sur la colonne à prédire » | ce que le jeu a déduit : type de tâche, tâche annexe, colonnes pièges et pourquoi | choisir une cible ; comprendre un refus de cible (raison affichée) |
| C-03 | Carte des missions | les 9 chapitres, l'avancement de chacun, la prochaine mission mise en avant, l'XP | l'ordre conseillé (semaines 1 → 3, puis extensions) ; pourquoi une mission est grisée (raison en clair, jamais une mission vide) ; qu'il travaille sur une version abîmée, et pourquoi | ouvrir la prochaine mission en 1 clic |
| C-04 | Mission de code | qui demande quoi (demandeur, énoncé), ce qui sera vérifié (consigne), le carnet, les variables fournies | que `df` est déjà chargé et qu'il doit ranger sa réponse dans `reponse` ; le coût d'un indice et d'un essai **avant** de cliquer | exécuter une cellule (`Maj+Entrée`), lire une sortie (tableau, figure, erreur expliquée), soumettre |
| C-05 | Verdict | réussite ou écart, en une phrase, avec attendu / obtenu ; le bilan après réussite ; le score gagné | ce qui ne va pas dans sa réponse sans ouvrir la solution | corriger et resoumettre ; passer à la mission suivante |
| C-06 | Mission de décision ou de constats | un formulaire court, chaque choix lié à une donnée de son fichier | qu'on attend une décision argumentée par les chiffres, pas un texte libre | répondre et soumettre |
| C-07 | Soutenance | le jury et des questions qui citent **ses** résultats (sa MAE, ses plis) | que la soutenance conclut la semaine | répondre |
| C-08 | Compétences | les 13 domaines, la maîtrise de chaque compétence (missions, entraînement), les points faibles signalés | comment la maîtrise monte et pourquoi l'entraînement plafonne à 80 % (M-EL-06) | ouvrir le cours d'une compétence ; lancer « S'entraîner » |
| C-09 | Entraînement | les points faibles en tête, la séance (exercice n/5), la même mise en page que les missions | que l'exercice est court, calculé sur son fichier, sans effet sur son score de mission | finir une séance de 5 exercices et lire le récapitulatif (maîtrise avant → après) |
| C-10 | Cours | depuis une mission, le cours en panneau latéral à la bonne section ; la bibliothèque avec sa recherche | que le cours vient des notebooks, adapté au jeu, et ce qui le relie aux missions (« Dans le jeu ») | lire, copier un bloc de code, fermer (`Échap`) et retrouver son carnet intact |
| C-11 | Données | la version de travail du fichier, colonne par colonne, avec de petits graphiques | la différence entre le fichier d'origine et la version abîmée | trier ou parcourir une colonne |
| C-12 | Partout | une barre du haut qui dit où il est (partie, écran) ; des messages d'erreur en français, sans trace technique ni chemin | qu'aucune action ne casse la partie (noyau redémarré, cellules gardées) | revenir à la carte depuis n'importe quel écran |
| C-13 | Lancement | la console qui donne l'adresse du jeu ; le navigateur qui s'ouvre seul | qu'un ancien onglet ou un favori ne marche plus après un redémarrage, et quoi faire (message clair, `R-SEC-02`) | relancer le jeu |
| C-14 | Bac à sable | « Préparation du bac à sable… » au premier démarrage ; une écriture refusée expliquée (M-NO-07) ; la page d'aide « Ce que le bac à sable protège » (R-NO-13) ; le bandeau M-NO-03 si le noyau n'est pas isolé | que son code tourne isolé, où il peut écrire, et ce que le bac à sable ne bloque pas (réseau ; lecture au niveau A) | enregistrer un fichier par un chemin relatif ; retrouver la page d'aide |

Jugement : chaque critère est « satisfait », « partiel » ou « non satisfait », avec la capture qui le prouve.
