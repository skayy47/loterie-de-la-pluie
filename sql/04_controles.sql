-- 04_controles.sql : les 13 tests, chaque ligne doit afficher OK (valeurs attendues = calcul Python indépendant)
USE dw_pluie;
SELECT N'stg.fao_production 12735' AS test, IIF(COUNT(*)=12735,'OK','KO') AS r FROM stg.fao_production
UNION ALL SELECT N'fait_production 4253', IIF(COUNT(*)=4253,'OK','KO') FROM dw.fait_production
UNION ALL SELECT N'fait_prix 3254', IIF(COUNT(*)=3254,'OK','KO') FROM dw.fait_prix
UNION ALL SELECT N'fait_terres 456', IIF(COUNT(*)=456,'OK','KO') FROM dw.fait_terres
UNION ALL SELECT N'climat_mensuel 5700', IIF(COUNT(*)=5700,'OK','KO') FROM dw.fait_climat_mensuel
UNION ALL SELECT N'climat_campagne 456', IIF(COUNT(*)=456,'OK','KO') FROM dw.fait_climat_campagne
UNION ALL SELECT N'Maroc blé volatilité 68,3', IIF(MAX(volatilite_pct)=68.3,'OK','KO') FROM dw.v_volatilite WHERE pays=N'Maroc' AND culture=N'Blé'
UNION ALL SELECT N'Égypte blé volatilité 7,9', IIF(MAX(volatilite_pct)=7.9,'OK','KO') FROM dw.v_volatilite WHERE pays=N'Égypte' AND culture=N'Blé'
UNION ALL SELECT N'Maroc pluie variabilité 23,4', IIF(MAX(variabilite_pct)=23.4,'OK','KO') FROM dw.v_variabilite_pluie WHERE pays=N'Maroc'
UNION ALL SELECT N'Maroc irrigation 18,2', IIF(MAX(part_irriguee_pct)=18.2,'OK','KO') FROM dw.v_irrigation WHERE pays=N'Maroc'
UNION ALL SELECT N'Blé Maroc 2016 = 2,73 Mt', IIF(MAX(ROUND(f.production_t/1e6,2))=2.73,'OK','KO')
  FROM dw.fait_production f JOIN dw.dim_pays p ON p.pays_sk=f.pays_sk JOIN dw.dim_culture c ON c.culture_sk=f.culture_sk
  WHERE p.iso3='MAR' AND c.fao_item_code=15 AND f.annee_sk=2016
UNION ALL SELECT N'aucun doublon de clé', IIF(COUNT(*)=(SELECT COUNT(*) FROM (SELECT DISTINCT pays_sk,culture_sk,annee_sk FROM dw.fait_production) d),'OK','KO') FROM dw.fait_production
UNION ALL SELECT N'24 rendements NULL, tous à 0 ha', IIF(COUNT(*)=24 AND SUM(superficie_ha)=0,'OK','KO') FROM dw.fait_production WHERE rendement_kg_ha IS NULL;
