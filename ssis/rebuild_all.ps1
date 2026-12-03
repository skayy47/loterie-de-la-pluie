# Preuve du rechargement idempotent : recrée la base de zéro, régénère le projet SSIS, le déploie dans SSISDB,
# lance P00_Master depuis le catalogue, recrée les vues KPI, puis exécute les 13 contrôles.
# Usage : powershell -File ssis\rebuild_all.ps1
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot\..").Path
Set-Location $root
[Console]::OutputEncoding = [Text.Encoding]::UTF8
"=== 1. Base dw_pluie recréée de zéro + référentiels"
sqlcmd -S . -E -l 60 -f 65001 -b -i sql\01_schema.sql -h -1 | Select-Object -Last 2
sqlcmd -S . -E -l 60 -f 65001 -b -i sql\02_referentiels.sql -h -1 -W | Select-Object -Last 1
if (Test-Path data\raw\tmp) { Remove-Item -Recurse -Force data\raw\tmp }
"=== 2. Projet SSIS généré"
& "$root\ssis\_generateur\Build-LoteriePluie.ps1"
"=== 3. Déploiement dans SSISDB (catalogue), puis exécution de P00_Master par dtexec sur le même .ispac"
& "$root\ssis\deploy_ssisdb.ps1" -NoRun
$t0 = Get-Date
& 'C:\Program Files\Microsoft SQL Server\170\DTS\Binn\DTExec.exe' /Project "$root\ssis\LoteriePluie\LoteriePluie.ispac" /Package P00_Master.dtsx /Rep E |
  Select-String 'DTExec: The package|Error:'
"dtexec : code $LASTEXITCODE en $([int]((Get-Date) - $t0).TotalSeconds) s (0 = succès)"
"=== 4. Vues KPI + 13 contrôles"
sqlcmd -S . -E -l 60 -f 65001 -b -i sql\03_vues_kpi.sql | Out-Null
sqlcmd -S . -E -l 60 -f 65001 -b -d dw_pluie -i sql\06_vue_carte.sql | Out-Null   # vue de la carte (D2)
sqlcmd -S . -E -l 60 -f 65001 -b -i sql\07_vues_tableau.sql | Out-Null   # vues des tableaux de bord Tableau (D1 à D5)
sqlcmd -S . -E -l 60 -f 65001 -W -h -1 -i sql\04_controles.sql
"--- + 5 contrôles ministère (P05, P08)"
sqlcmd -S . -E -l 60 -f 65001 -W -h -1 -i sql\05_controles_ministere.sql
"=== 5. Journal d'audit (audit.etl_run)"
sqlcmd -S . -E -l 60 -f 65001 -d dw_pluie -W -Q "SET NOCOUNT ON; SELECT run_id, package_name, DATEDIFF(s, debut, fin) AS duree_s, lignes_lues, lignes_ecrites, lignes_rejetees, statut FROM audit.etl_run ORDER BY run_id"
