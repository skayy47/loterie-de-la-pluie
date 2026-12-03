-- 03_vues_kpi.sql : volatilité, variabilité de la pluie, irrigation, table « Le pourquoi » (ULTRAPLAN P5.1)
USE dw_pluie;
GO
CREATE OR ALTER VIEW dw.v_volatilite AS
SELECT p.nom_fr AS pays, p.region, c.nom_fr AS culture,
       CAST(ROUND(STDEVP(LOG(s.production_t / s.prec)) * 100, 1) AS DECIMAL(6,1)) AS volatilite_pct,
       COUNT(*) AS nb_variations
FROM (
  SELECT pays_sk, culture_sk, annee_sk, production_t,
         LAG(production_t) OVER (PARTITION BY pays_sk, culture_sk ORDER BY annee_sk) AS prec
  FROM dw.fait_production WHERE production_t > 0
) s
JOIN dw.dim_pays p ON p.pays_sk = s.pays_sk
JOIN dw.dim_culture c ON c.culture_sk = s.culture_sk
WHERE s.prec > 0
GROUP BY p.nom_fr, p.region, c.nom_fr;
GO
CREATE OR ALTER VIEW dw.v_variabilite_pluie AS
SELECT p.nom_fr AS pays, CAST(ROUND(AVG(f.pluie_mm),0) AS INT) AS pluie_moy_mm,
       CAST(ROUND(STDEVP(f.pluie_mm) / AVG(f.pluie_mm) * 100, 1) AS DECIMAL(6,1)) AS variabilite_pct
FROM dw.fait_climat_campagne f JOIN dw.dim_pays p ON p.pays_sk = f.pays_sk
GROUP BY p.nom_fr;
GO
CREATE OR ALTER VIEW dw.v_irrigation AS
SELECT p.nom_fr AS pays, CAST(ROUND(AVG(t.part_irriguee_pct),1) AS DECIMAL(6,1)) AS part_irriguee_pct
FROM dw.fait_terres t JOIN dw.dim_pays p ON p.pays_sk = t.pays_sk GROUP BY p.nom_fr;
GO
CREATE OR ALTER VIEW dw.v_loterie AS     -- la table du graphique « Le pourquoi »
SELECT v.pays, v.region, v.volatilite_pct, r.variabilite_pct, r.pluie_moy_mm, i.part_irriguee_pct
FROM dw.v_volatilite v
JOIN dw.v_variabilite_pluie r ON r.pays = v.pays
JOIN dw.v_irrigation i ON i.pays = v.pays
WHERE v.culture = N'Blé';
GO
