-- 07_vues_tableau.sql : vues de restitution pour les tableaux de bord Tableau (D1 à D5)
-- Une vue par besoin d'écran : Tableau lit une seule table, les jointures restent dans SQL Server.
USE dw_pluie;
GO

-- D1 + D4 : production, surface, rendement, prix et classe climatique, au grain pays × culture × année
CREATE OR ALTER VIEW dw.v_tab_production AS
SELECT  p.nom_fr  AS pays,
        p.iso3,
        p.region,
        c.nom_fr  AS culture,
        t.annee,
        t.campagne,
        f.production_t,
        f.superficie_ha,
        f.rendement_kg_ha,
        px.prix_usd_t,
        cc.classe AS classe_climat,
        cc.pluie_mm,
        q.libelle AS qualite
FROM dw.fait_production f
JOIN dw.dim_pays    p ON p.pays_sk    = f.pays_sk
JOIN dw.dim_culture c ON c.culture_sk = f.culture_sk
JOIN dw.dim_temps   t ON t.annee_sk   = f.annee_sk
JOIN dw.dim_qualite q ON q.qualite_sk = f.qualite_sk
LEFT JOIN dw.fait_prix px ON px.pays_sk = f.pays_sk AND px.culture_sk = f.culture_sk AND px.annee_sk = f.annee_sk
LEFT JOIN dw.fait_climat_campagne cc ON cc.pays_sk = f.pays_sk AND cc.annee_sk = f.annee_sk;
GO

-- D1 : les chiffres clés du choc marocain (blé)
CREATE OR ALTER VIEW dw.v_tab_choc AS
SELECT  MAX(CASE WHEN t.annee = 2015 THEN f.production_t END) AS ble_2015_t,
        MAX(CASE WHEN t.annee = 2016 THEN f.production_t END) AS ble_2016_t,
        CAST(100.0 * MAX(CASE WHEN t.annee = 2016 THEN f.production_t END)
             / MAX(CASE WHEN t.annee = 2015 THEN f.production_t END) - 100 AS decimal(6,1)) AS chute_pct,
        N'−' + CAST(CAST(ROUND(100 - 100.0 * MAX(CASE WHEN t.annee = 2016 THEN f.production_t END)
             / MAX(CASE WHEN t.annee = 2015 THEN f.production_t END), 0) AS int) AS nvarchar(5)) + N' %' AS chute_txt,
        REPLACE(FORMAT(MAX(CASE WHEN t.annee = 2015 THEN f.production_t END) / 1e6, 'N2', 'fr-FR'), N' ', N' ') + N' Mt' AS avant_txt,
        REPLACE(FORMAT(MAX(CASE WHEN t.annee = 2016 THEN f.production_t END) / 1e6, 'N2', 'fr-FR'), N' ', N' ') + N' Mt' AS apres_txt
FROM dw.fait_production f
JOIN dw.dim_pays    p ON p.pays_sk    = f.pays_sk
JOIN dw.dim_culture c ON c.culture_sk = f.culture_sk
JOIN dw.dim_temps   t ON t.annee_sk   = f.annee_sk
WHERE p.iso3 = 'MAR' AND c.fao_item_code = 15;   -- 15 = blé (code FAO, évite tout souci d'accent)
GO

-- D5 : contrôle croisé FAO ↔ ministère, avec le drapeau d'alerte
CREATE OR ALTER VIEW dw.v_tab_controle AS
SELECT  c.nom_fr AS culture,
        t.annee,
        t.campagne,
        k.production_fao_t,
        k.production_ministere_t,
        k.ecart_pct,
        CASE WHEN ABS(k.ecart_pct) > 10 THEN N'Alerte > 10 %' ELSE N'Conforme' END AS statut
FROM dw.fait_controle_maroc k
JOIN dw.dim_culture c ON c.culture_sk = k.culture_sk
JOIN dw.dim_temps   t ON t.annee_sk   = k.annee_sk;
GO

-- D5 : répartition des lignes de production par code qualité FAO
CREATE OR ALTER VIEW dw.v_tab_qualite AS
SELECT  q.flag,
        q.libelle,
        COUNT(*) AS nb_lignes,
        CAST(100.0 * COUNT(*) / SUM(COUNT(*)) OVER () AS decimal(5,1)) AS part_pct
FROM dw.fait_production f
JOIN dw.dim_qualite q ON q.qualite_sk = f.qualite_sk
GROUP BY q.flag, q.libelle;
GO

-- D5 : dernière exécution de chaque package SSIS
CREATE OR ALTER VIEW dw.v_tab_etl AS
SELECT  package_name, debut, fin,
        DATEDIFF(SECOND, debut, fin) AS duree_s,
        lignes_lues, lignes_ecrites, lignes_rejetees, statut
FROM (
    SELECT r.*, ROW_NUMBER() OVER (PARTITION BY package_name ORDER BY run_id DESC) AS rn
    FROM audit.etl_run r
    WHERE package_name <> 'P00_Master'
) x
WHERE rn = 1;
GO
