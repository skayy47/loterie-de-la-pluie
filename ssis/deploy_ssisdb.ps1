# Déploie LoteriePluie.ispac dans le catalogue SSISDB (dossier LoteriePluie), puis lance un package
# depuis le catalogue en mode synchrone et affiche le résultat.
# Usage : powershell -File ssis\deploy_ssisdb.ps1 [-Package P00_Master.dtsx] [-NoRun]
param([string]$Package = 'P00_Master.dtsx', [switch]$NoRun)
$ErrorActionPreference = 'Stop'
$ispac = Join-Path $PSScriptRoot 'LoteriePluie\LoteriePluie.ispac'
$cn = New-Object System.Data.SqlClient.SqlConnection 'Data Source=localhost;Initial Catalog=SSISDB;Integrated Security=SSPI;Connect Timeout=60'
$cn.Open()
function Q($sql, [hashtable]$p = @{}, [int]$timeout = 900) {
  $cmd = $cn.CreateCommand(); $cmd.CommandText = $sql; $cmd.CommandTimeout = $timeout
  foreach ($k in $p.Keys) { [void]$cmd.Parameters.AddWithValue($k, $p[$k]) }
  $cmd.ExecuteScalar()
}
Q "IF NOT EXISTS (SELECT 1 FROM catalog.folders WHERE name = N'LoteriePluie') EXEC catalog.create_folder @folder_name = N'LoteriePluie';" | Out-Null
$bytes = [IO.File]::ReadAllBytes($ispac)
Q "DECLARE @op BIGINT; EXEC catalog.deploy_project @folder_name = N'LoteriePluie', @project_name = N'LoteriePluie', @project_stream = @s, @operation_id = @op OUTPUT; SELECT @op;" @{ '@s' = $bytes } | Out-Null
"Déployé : $ispac ($([math]::Round($bytes.Length/1KB)) Ko) -> SSISDB\LoteriePluie\LoteriePluie"
if ($NoRun) { $cn.Close(); return }
$t0 = Get-Date
$id = Q @"
DECLARE @id BIGINT;
EXEC catalog.create_execution @folder_name = N'LoteriePluie', @project_name = N'LoteriePluie', @package_name = @pkg,
     @use32bitruntime = 0, @execution_id = @id OUTPUT;
EXEC catalog.set_execution_parameter_value @id, @object_type = 50, @parameter_name = N'SYNCHRONIZED', @parameter_value = 1;
EXEC catalog.set_execution_parameter_value @id, @object_type = 50, @parameter_name = N'LOGGING_LEVEL', @parameter_value = 1;
EXEC catalog.start_execution @id;
SELECT @id;
"@ @{ '@pkg' = $Package } 1800
$status = Q "SELECT CASE status WHEN 7 THEN N'Réussi' WHEN 4 THEN N'Échec' WHEN 6 THEN N'Arrêt inattendu' ELSE CAST(status AS NVARCHAR(5)) END FROM catalog.executions WHERE execution_id = @id" @{ '@id' = $id }
"Exécution $id de $Package depuis SSISDB : $status en $([int]((Get-Date) - $t0).TotalSeconds) s"
if ($status -ne 'Réussi') {
  $cmd = $cn.CreateCommand(); $cmd.CommandText = "SELECT TOP 10 message FROM catalog.event_messages WHERE operation_id = @id AND message_type = 120 ORDER BY event_message_id"
  [void]$cmd.Parameters.AddWithValue('@id', $id); $r = $cmd.ExecuteReader(); while ($r.Read()) { "  ERR " + $r[0] }; $r.Close()
}
$cn.Close()
