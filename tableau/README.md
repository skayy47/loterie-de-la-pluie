# Tableau : « La loterie de la pluie » (D1 à D5 + Story)

**Le livrable :** `LoterieDeLaPluie_v2.twb`. Ouvrir avec Tableau Desktop 2026.3 (l'édition gratuite suffit) sur le PC où tourne SQL Server.
Connexion en direct : `localhost`, authentification Windows, base `dw_pluie`. Les chiffres viennent de l'entrepôt, pas de fichiers recopiés.

| Onglet | Ce qu'il montre | Chiffre à retrouver |
|---|---|---|
| **1 · Le choc** | Blé du Maroc par campagne, années sèches en ocre + carte « chiffre clé » | **−66 %** (8,07 Mt → 2,73 Mt, 2015 → 2016) |
| **2 · La carte** | Volatilité du blé sur la carte des 19 pays + classement | Maroc **68,3**, Égypte **7,9** |
| **3 · Le pourquoi** | Variabilité de la pluie × volatilité du blé, taille = irrigation, droite de tendance | r = 0,66 ; R² ≈ 0,44 (pluie seule) ; R² = 0,51 (pluie + irrigation) |
| **4 · Explorer** | Deux listes (Culture, Pays) : production + prix en double axe, rendements des 19 pays | blé / Maroc 2016 = 2 731 123 t |
| **5 · Qualité des données** | Contrôle FAO ↔ ministère, codes qualité FAO, dernière exécution SSIS | 120 rapprochements, 108 identiques, **3 alertes**, 90,5 % officiels, 8/8 packages |
| **Story** | Les 5 tableaux de bord dans l'ordre de la soutenance, une phrase chacun | |

Captures en 1600 × 900 dans `captures/` : `TB1_Le_choc.png` … `TB5_Qualite.png`, `TB4_Explorer_olives_espagne.png` (preuve que les listes filtrent), `Story_point1.png`.

## Comment c'est construit (à savoir expliquer)

1. **Une vue SQL par écran** (`sql/07_vues_tableau.sql`, plus `sql/06_vue_carte.sql`). Les jointures restent dans SQL Server ; Tableau lit une table simple par source. Exemple : `dw.v_tab_choc` calcule déjà la chute de −66,2 %.
   Le blé y est repéré par son code FAO (15), pas par le mot « Blé » : un accent mal lu par `sqlcmd` donnait une vue vide.
2. **Le modèle étoile reste visible** : la source `fait_production` est reliée à `dim_pays`, `dim_culture`, `dim_temps`, `dim_qualite` (relations Tableau, les « nouilles »). Elle est aussi reliée à `fait_climat_campagne` sur **deux clés** (pays + année), car une table n'a qu'un parent dans le modèle de relations. C'est elle qui colore les années sèches de D1.
3. **Le classeur est généré par un script** (`build/gen_workbook.py`) à partir du classeur de base `LoterieDeLaPluie.twb`. Un fichier `.twb` est du XML : le script écrit les sources, les feuilles, les 5 tableaux de bord au pixel près et la Story.
   Trois éléments ont d'abord été faits à la main dans Tableau, puis leur XML a été recopié dans le script : la carte, le double axe de D4 et la Story (`build/story.xml`).
   Pour tout refaire : `python build/gen_workbook.py`.
4. **Charte** (ULTRAPLAN 6.1) : ocre `#C2410C` = instable ou sec, sarcelle `#0E7490` = stable ou irrigué, gris pour le reste, fond `#FAF7F2`, police Tableau, aucun camembert ni 3D.

## Pièges rencontrés (et la solution)

- **Version « crackée » 2020.1 bloquée par Windows** : on ne l'a pas lancée. Tableau 2026.3 officiel (signé Salesforce), édition gratuite, se connecte quand même à SQL Server et enregistre en local.
- **Couleurs par catégorie ignorées** : Tableau les range au niveau de la source, avec une déclaration du champ avant `<layout>`, pas dans la feuille.
- **Paramètres** : la source principale doit être citée **avant** `Parameters` dans chaque feuille, sinon Tableau supprime la feuille (« pas de source valide »).
- **Tableaux de bord écrasés** : les objets flottants sont des voisins du conteneur de base, pas ses enfants. Et l'ajustement « Vue entière » d'une feuille dans un tableau de bord se règle dans la fenêtre du tableau de bord.
- **Écran à 150 %** : les polices sont réduites (facteur 0,74) pour que le texte tienne dans les cartes ; l'export en image se fait à la taille réelle 1600 × 900.
- **Carrés trop grands en D5** : une taille de marque trop forte faisait déborder les alertes sur les cases voisines. Taille corrigée (2,3), chaque alerte est sur sa case.
- **Reconstruction** : `ssis/rebuild_all.ps1` recrée maintenant aussi `v_carte` (06, avec `-d dw_pluie`) et les vues Tableau (07).

## Ce qui reste

- Publier sur Tableau Public (Serveur → Tableau Public) si le professeur veut un lien. Il faut alors un compte Tableau Public (à créer par l'étudiant) et une connexion par extrait, car Tableau Public ne voit pas le SQL Server local.
- Mettre les captures dans le rapport (chapitre Tableau) et la diapo 15.

## Mise à jour du 20/11 (après-midi)
- Le pied des tableaux de bord cite la **Banque mondiale** pour la pluie (une version précédente disait « Open-Meteo » par erreur).
- Avast mettait en quarantaine `ssis/scripts/pluie_api.ps1` ; il a été désinstallé. Depuis, la reconstruction complète et l'exécution depuis le catalogue SSISDB réussissent. Une copie de secours du script reste dans `ssis/scripts/pluie_api.ps1.txt`.
