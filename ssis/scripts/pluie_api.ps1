# P04 : télécharge la pluie mensuelle (Banque mondiale, CCKP, CRU TS 4.08) pour les 19 pays,
# repli sur la copie locale du 10/11 si l'API ne répond pas, puis écrit un CSV plat pour SSIS.
# Copie de sauvegarde : pluie_api.ps1.txt (Avast a déjà mis ce script en quarantaine, faux positif).
param([Parameter(Mandatory)] [string]$RawDir, [int]$AnneeDebut = 2000, [int]$AnneeFin = 2023)
$ErrorActionPreference = 'Stop'
$inv = [Globalization.CultureInfo]::InvariantCulture
$url = 'https://cckpapi.worldbank.org/cckp/v1/cru-x0.5_timeseries_pr_timeseries_monthly_1901-2023_mean_historical_cru_ts4.08_mean/MAR,DZA,TUN,LBY,EGY,ESP,PRT,FRA,ITA,GRC,CYP,TUR,SYR,LBN,ISR,JOR,IRQ,IRN,SAU?_format=json'
$outDir = Join-Path $RawDir 'tmp\pluie'
$log = Join-Path $outDir 'pluie_api.log'
# Log est défini avant toute action : un trap PowerShell vaut pour tout le script, même avant sa ligne
function Log($m) { try { Add-Content -Path $log -Value ("{0:HH:mm:ss} {1}" -f (Get-Date), $m) } catch {} }
trap { Log "ERREUR : $_"; throw }
if (Test-Path $outDir) { Remove-Item -Recurse -Force $outDir }
New-Item -ItemType Directory -Force $outDir | Out-Null
Log "début, utilisateur $env:USERNAME"
$json = Join-Path $outDir 'pluie_api.json'
$source = 'API'
try {
  [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
  Invoke-WebRequest -Uri $url -OutFile $json -UseBasicParsing -TimeoutSec 60
  if ((Get-Item $json).Length -lt 100000) { throw 'réponse trop courte' }
} catch {
  Log "API indisponible ($_), repli sur la copie locale"
  Copy-Item (Join-Path $RawDir 'worldbank_cckp_rainfall_med_1901-2023.json') $json -Force
  $source = 'copie locale'
}
Log "JSON prêt ($source)"
$text = Get-Content $json -Raw
$sb = New-Object Text.StringBuilder
[void]$sb.AppendLine('iso3,annee,mois,pluie_mm')
$n = 0
foreach ($p in [regex]::Matches($text, '"([A-Z]{3})":\{([^}]*)\}')) {
  foreach ($m in [regex]::Matches($p.Groups[2].Value, '"(\d{4})-(\d{2})":(-?[0-9.]+)')) {
    $a = [int]$m.Groups[1].Value
    if ($a -lt ($AnneeDebut - 1) -or $a -gt $AnneeFin) { continue }   # 1999 = automne de la campagne 2000
    $v = [double]::Parse($m.Groups[3].Value, $inv)
    [void]$sb.AppendLine(('{0},{1},{2},{3}' -f $p.Groups[1].Value, $a, [int]$m.Groups[2].Value, $v.ToString('0.00', $inv)))
    $n++
  }
}
[IO.File]::WriteAllText((Join-Path $outDir 'pluie_mensuelle.csv'), $sb.ToString(), (New-Object Text.UTF8Encoding($false)))
Log "CSV écrit : $n lignes"
"pluie_api.ps1 : source = $source, lignes = $n"
