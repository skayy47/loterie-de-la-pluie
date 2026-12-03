# La loterie de la pluie

**Pourquoi le Maroc perd sa récolte de blé, et pas l'Égypte.**
Entrepôt de données et chaîne BI complète sur 19 pays méditerranéens, 2000–2023 :
SQL Server · SSIS · SSISDB · SSAS Tabular · Tableau.

![Dashboard 1 — Le choc](tableau/captures/TB1_Le_choc_v3.png)

## Le résultat

| Constat | Chiffre |
|---|---|
| Volatilité du rendement de blé au Maroc | **68 %**, 2e sur 19 pays |
| Variabilité de la pluie au Maroc | CV **23,4 %**, 18 % des terres irriguées |
| Pays le plus stable | Égypte, **99,5 %** irrigué |
| Lien variabilité de la pluie ↔ instabilité des récoltes | r = 0,66, **R² = 0,51** |

La variabilité de la pluie explique à elle seule la moitié de l'instabilité des récoltes.
Limite assumée : l'effet propre de l'irrigation n'est pas statistiquement significatif (t = −1,5) avec 19 pays.

## L'architecture

```
5 sources ouvertes ──► SSIS (9 packages, P00 maître) ──► SQL Server dw_pluie ──► SSAS Tabular ──► Tableau
FAOSTAT production       extraction, nettoyage,           22 tables :              4 faits, 4 dims,     5 tableaux de bord
FAOSTAT prix             rejets, journal d'audit          audit / ref / stg / dw   5 mesures DAX        + 1 Story
FAOSTAT terres
Banque mondiale (pluie, API)
data.gov.ma (ministère)
```

- **Volume** : 4 209 110 lignes FAOSTAT filtrées à 12 735 ; 5 700 mois de pluie via l'API de la Banque mondiale (CCKP, CRU TS 4.08).
- **Qualité** : 18/18 contrôles SQL (`sql/04_controles.sql`, `sql/05_controles_ministere.sql`), dont un rapprochement FAO ↔ ministère de l'Agriculture sur 120 lignes.
- **SSAS** : 21/21 requêtes DAX/MDX vérifiées contre SQL (`ssas/deploy_test.ps1`).
- **Reproductible** : `ssis/rebuild_all.ps1` supprime la base, redéploie dans SSISDB et rejoue tout ; le package maître tourne en ~42 s.

## Le dépôt

| Dossier | Contenu |
|---|---|
| `sql/` | Schéma de l'entrepôt, référentiels, vues KPI et Tableau, contrôles qualité |
| `ssis/LoteriePluie/` | Les 9 packages `.dtsx` + `.ispac` déployable |
| `ssis/_generateur/` | Générateur C# (ManagedDTS) qui construit les packages |
| `ssis/LoteriePluie_VS/` | Projet Visual Studio (SSIS Projects 2022) |
| `ssas/` | Modèle Tabular (TMSL), génération, tests DAX/MDX |
| `tableau/` | Classeur `LoterieDeLaPluie_v4.twb`, générateur, captures |
| `data/preview/` | Extraits légers des données |
| `docs/` | Rapport technique (PDF, 18 pages) |

Les fichiers bruts FAOSTAT (~800 Mo) ne sont pas versionnés : télécharger les archives « Normalized » de FAOSTAT (Production, Prices, Land Use) et les placer dans `data/raw/`.

## Les tableaux de bord

| | |
|---|---|
| ![Carte](tableau/captures/TB2_La_carte_v4.png) | ![Le pourquoi](tableau/captures/TB3_Le_pourquoi_v3.png) |
| ![Explorer](tableau/captures/TB4_Explorer.png) | ![Qualité](tableau/captures/TB5_Qualite.png) |

## Auteur

**Oussama Skia** : conception de l'entrepôt, packages SSIS, modèle SSAS, tableaux de bord Tableau.
Projet BI réalisé à l'ISGA Casablanca (cycle ingénieur Big Data & IA, 2026), avec mes coéquipiers Ismail et Mohammed.
