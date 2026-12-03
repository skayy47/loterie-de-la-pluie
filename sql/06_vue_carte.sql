-- 06_vue_carte.sql : vue pour la carte Tableau (D2). Ajoute le code ISO3 aux indicateurs.
-- Tableau reconnaît les pays par leur code ISO3, pas par leur nom français.
CREATE OR ALTER VIEW dw.v_carte AS
SELECT p.iso3, p.nom_fr AS pays, p.region,
       vb.volatilite_pct AS volatilite_ble_pct,
       l.volatilite_pct  AS volatilite_moy_pct,
       l.variabilite_pct, l.pluie_moy_mm, l.part_irriguee_pct
FROM dw.dim_pays p
LEFT JOIN dw.v_volatilite vb ON vb.pays = p.nom_fr AND vb.culture = N'Blé'
LEFT JOIN dw.v_loterie   l  ON l.pays  = p.nom_fr;
GO
