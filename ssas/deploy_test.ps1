# Déploie le modèle, charge les données, puis compare DAX / MDX à SQL Server.
param([switch]$TestOnly)
$ErrorActionPreference = 'Stop'
$lib = 'C:\Program Files\Microsoft SQL Server Management Studio 22\Release\Common7\IDE'
[void][Reflection.Assembly]::LoadFrom("$lib\Microsoft.AnalysisServices.AdomdClient.dll")
$cn = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection 'Data Source=localhost'
$cn.Open()
"Serveur SSAS : $($cn.ServerVersion)"
function Run($t) { $c = $cn.CreateCommand(); $c.CommandText = $t; $c.CommandTimeout = 600; [void]$c.ExecuteNonQuery() }
if (-not $TestOnly) {
  Run ([IO.File]::ReadAllText("$PSScriptRoot\model.tmsl.json")); 'Modèle créé'
  Run '{"refresh":{"type":"full","objects":[{"database":"LoteriePluie_SSAS"}]}}'; 'Données chargées'
}
$cn.ChangeDatabase('LoteriePluie_SSAS')
function Ask($t) {
  $c = $cn.CreateCommand(); $c.CommandText = $t
  $a = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdDataAdapter $c
  $d = New-Object Data.DataTable; [void]$a.Fill($d); , $d
}
$sc = New-Object Data.SqlClient.SqlConnection 'Data Source=localhost;Initial Catalog=dw_pluie;Integrated Security=SSPI'; $sc.Open()
function Sql($t) { $c = $sc.CreateCommand(); $c.CommandText = $t; $d = New-Object Data.DataTable; $d.Load($c.ExecuteReader()); , $d }
$script:ok = 0; $script:n = 0
function Test($nom, $x, $y, $tol = 0.001) {
  $script:n++; $nx = $x -is [DBNull] -or $null -eq $x; $ny = $y -is [DBNull] -or $null -eq $y
  if ($nx -or $ny) { $r = $nx -and $ny } else { $r = [math]::Abs([double]$x - [double]$y) -le $tol }
  if ($r) { $script:ok++ }
  "{0} {1} : SSAS={2} SQL={3}" -f $(if ($r) { 'OK' } else { 'KO' }), $nom, $x, $y
}
foreach ($t in 'dim_pays','dim_culture','dim_temps','dim_qualite','fait_production','fait_prix','fait_terres','fait_climat_campagne') {
  Test "lignes $t" (Ask "EVALUATE ROW(""n"", COUNTROWS($t))").Rows[0][0] (Sql "SELECT COUNT(*) FROM dw.$t").Rows[0][0] }
$mdx = Ask ([IO.File]::ReadAllText("$PSScriptRoot\requete_mdx.mdx"))
$q = Sql "SELECT p.nom_fr, f.production_t FROM dw.fait_production f JOIN dw.dim_pays p ON p.pays_sk=f.pays_sk JOIN dw.dim_culture c ON c.culture_sk=f.culture_sk WHERE c.nom_fr=N'Blé' AND f.annee_sk=2016 AND f.production_t IS NOT NULL"
Test 'MDX nombre de pays' $mdx.Rows.Count $q.Rows.Count
$bad = 0; foreach ($r in $q.Rows) { $m = @($mdx.Rows | ? { $_[0] -eq $r[0] }); if ($m.Count -ne 1 -or [math]::Abs([double]$m[0][$mdx.Columns.Count-1] - [double]$r[1]) -gt 0.01) { $bad++ } }
Test 'MDX pays en écart' $bad 0
$dax = Ask ([IO.File]::ReadAllText("$PSScriptRoot\requete_dax.dax"))
$s = Sql "WITH a AS (SELECT t.annee, SUM(f.production_t) p, SUM(f.production_t)/NULLIF(SUM(f.superficie_ha),0)*1000 r, LAG(SUM(f.production_t)) OVER (ORDER BY t.annee) n FROM dw.fait_production f JOIN dw.dim_pays d ON d.pays_sk=f.pays_sk JOIN dw.dim_culture c ON c.culture_sk=f.culture_sk JOIN dw.dim_temps t ON t.annee_sk=f.annee_sk WHERE d.nom_fr=N'Maroc' AND c.nom_fr=N'Blé' GROUP BY t.annee) SELECT a.annee,a.p,CAST(a.r AS float),a.n,CAST((a.p-a.n)*100.0/a.n AS float),(SELECT AVG(CAST(x.part_irriguee_pct AS float)) FROM dw.fait_terres x JOIN dw.dim_pays d ON d.pays_sk=x.pays_sk WHERE d.nom_fr=N'Maroc' AND x.annee_sk=a.annee) FROM a ORDER BY a.annee"
Test 'DAX nombre d''années' $dax.Rows.Count $s.Rows.Count
$noms = 'année','Production (t)','Rendement (kg/ha)','Production N-1 (t)','Variation annuelle (%)','Part irriguée (%)'
for ($k = 1; $k -le 5; $k++) { $max = 0; $nul = 0
  for ($i = 0; $i -lt $s.Rows.Count; $i++) { $x = $dax.Rows[$i][$k]; $y = $s.Rows[$i][$k]
    if (($x -is [DBNull]) -ne ($y -is [DBNull])) { $nul++ } elseif ($x -isnot [DBNull]) { $max = [math]::Max($max, [math]::Abs([double]$x - [double]$y)) } }
  Test "DAX $($noms[$k]), vides différents" $nul 0
  Test "DAX $($noms[$k]), écart maximal" $max 0 0.02 }
$r = $dax.Rows | ? { $_[0] -eq 2016 }; "Maroc blé 2016 : " + (($r.ItemArray | % { "$_" }) -join ' | ')
"RÉSULTAT : $script:ok / $script:n OK"
$cn.Close(); $sc.Close()
