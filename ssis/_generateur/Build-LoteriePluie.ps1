# Construit le projet SSIS LoteriePluie (.ispac + un .dtsx par package), puis exécute les packages demandés.
# Usage : powershell -File Build-LoteriePluie.ps1 [-Run P01,P02,...] [-Packages P01,P02,...]
param([string[]]$Run = @(), [string[]]$Packages = @())
if (-not $Packages) {
  $Packages = @('P01','P02','P03','P04')
  $xlsx = [IO.Path]::Combine((Resolve-Path "$PSScriptRoot/../..").Path, 'data', 'raw', '20230714-production-vegetale-2010-2022.xlsx')
  if (Test-Path $xlsx) { $Packages += 'P05' }
  $Packages += @('P06','P07')
  if ($Packages -contains 'P05') { $Packages += 'P08' }
  $Packages += 'P00'
}
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot\..\..").Path
$gac = 'C:\Windows\Microsoft.NET\assembly'
$refs = @(
  "$gac\GAC_MSIL\Microsoft.SqlServer.ManagedDTS\v4.0_17.0.0.0__89845dcd8080cc91\Microsoft.SqlServer.ManagedDTS.dll",
  "$gac\GAC_MSIL\Microsoft.SqlServer.DTSPipelineWrap\v4.0_17.0.0.0__89845dcd8080cc91\Microsoft.SQLServer.DTSPipelineWrap.dll",
  "$gac\GAC_64\Microsoft.SqlServer.DTSRuntimeWrap\v4.0_17.0.0.0__89845dcd8080cc91\Microsoft.SqlServer.DTSRuntimeWrap.dll"
)
foreach ($r in $refs) { [void][Reflection.Assembly]::LoadFrom($r) }
Add-Type -Path "$PSScriptRoot\LoteriePluieBuilder.cs","$PSScriptRoot\Packages.cs" -ReferencedAssemblies $refs

$out = Join-Path $root 'ssis\LoteriePluie'
New-Item -ItemType Directory -Force $out | Out-Null
$ispac = Join-Path $out 'LoteriePluie.ispac'
if (Test-Path $ispac) { Remove-Item $ispac -Force }
$proj = [Microsoft.SqlServer.Dts.Runtime.Project]::CreateProject($ispac)
$proj.Name = 'LoteriePluie'
$proj.Description = 'La loterie de la pluie : ETL FAOSTAT + Banque mondiale + ministère -> dw_pluie'
$proj.ProtectionLevel = [Microsoft.SqlServer.Dts.Runtime.DTSProtectionLevel]::DontSaveSensitive
$prm = @{ RawDir = (Join-Path $root 'data\raw\'); ScriptDir = (Join-Path $root 'ssis\scripts\') }
foreach ($k in $prm.Keys) { $proj.Parameters.Add($k, [TypeCode]::String).Value = $prm[$k] }
$proj.Parameters.Add('AnneeDebut', [TypeCode]::Int32).Value = 2000
$proj.Parameters.Add('AnneeFin', [TypeCode]::Int32).Value = 2023
[LP]::Proj = $proj
[LP]::RawDir = $prm.RawDir

$names = @{ P01='P01_Extract_FAO_Production'; P02='P02_Extract_FAO_Prix'; P03='P03_Extract_FAO_Terres'; P04='P04_Extract_Pluie_API';
            P05='P05_Extract_Ministere'; P06='P06_Load_Dimensions'; P07='P07_Load_Faits'; P08='P08_Controle_Qualite'; P00='P00_Master' }
foreach ($p in $Packages) {
  try {
    if ($p -eq 'P00') { [Pk]::P00([string[]]($Packages | ? { $_ -ne 'P00' } | % { $names[$_] })) } else { [Pk]::$p() }
  } catch { $e = $_.Exception; while ($e.InnerException) { $e = $e.InnerException }; throw "$p : $($e.Message)`n$($e.StackTrace)" }
  $pkg = $proj.PackageItems["$($names[$p]).dtsx"].Package
  $v = $pkg.Validate($null, $null, $null, $null)
  "{0} construit, validation = {1}{2}" -f $names[$p], $v, [LP]::Errors($pkg)
  [LP]::App.SaveToXml((Join-Path $out "$($names[$p]).dtsx"), $pkg, $null)
}
$proj.Save()
"ispac : $ispac"
foreach ($r in $Run) { [LP]::Run($names[$r]) }
$proj.Dispose()
