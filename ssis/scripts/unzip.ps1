# P01-P03 : décompresse un ZIP FAOSTAT dans data\raw\tmp\<dossier> (on repart d'un dossier vide à chaque exécution).
param([Parameter(Mandatory)] [string]$Zip, [Parameter(Mandatory)] [string]$Dest)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem
if (Test-Path $Dest) { Remove-Item -Recurse -Force $Dest }
[IO.Compression.ZipFile]::ExtractToDirectory($Zip, $Dest)
"unzip.ps1 : $Zip -> $Dest"
