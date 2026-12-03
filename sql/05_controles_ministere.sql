-- 05_controles_ministere.sql : contrôles de P05 (Excel du ministère) et P08 (rapprochement FAO <-> ministère)
-- Valeurs attendues vérifiées à la main sur le fichier (lecture ACE) le 18/11/2026.
USE dw_pluie;
SELECT N'stg.ministere 14690' AS test, IIF(COUNT(*)=14690,'OK','KO') AS r FROM stg.ministere
UNION ALL SELECT N'ministère production 7210 lignes', IIF(COUNT(*)=7210,'OK','KO') FROM stg.ministere WHERE indicateur=N'Production-T (Tonnes)'
UNION ALL SELECT N'120 rapprochements (10 cultures x 12 campagnes)', IIF(COUNT(*)=120,'OK','KO') FROM dw.fait_controle_maroc
UNION ALL SELECT N'blé 2016 identique FAO = ministère', IIF(MAX(ABS(f.ecart_pct))<0.01,'OK','KO')
  FROM dw.fait_controle_maroc f JOIN dw.dim_culture c ON c.culture_sk=f.culture_sk WHERE c.fao_item_code=15 AND f.annee_sk=2016
UNION ALL SELECT N'3 écarts > 10 % signalés', IIF(COUNT(*)=3,'OK','KO') FROM dw.fait_controle_maroc WHERE ABS(ecart_pct)>10;
