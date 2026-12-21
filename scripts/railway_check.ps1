param([Parameter(Mandatory)][string]$RailwayDomain)
$ErrorActionPreference = 'Stop'
$domain = $RailwayDomain.Trim().ToLowerInvariant()
if ($domain -notmatch '^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.up\.railway\.app$') {
    throw 'Provide just the generated hostname, for example pharmasafe-production.up.railway.app.'
}
$api = "https://$domain/api/v1"
$ready = Invoke-RestMethod -Uri "$api/ready/" -TimeoutSec 30 -MaximumRedirection 0
if ($ready.status -ne 'ready') { throw 'Railway API is not ready.' }
$health = Invoke-RestMethod -Uri "$api/health/" -TimeoutSec 30 -MaximumRedirection 0
if ($health.status -ne 'ok' -or $health.service -ne 'pharmasafe-api' -or
    $health.registered_versions.mode1 -ne 'v4' -or $health.registered_versions.mode2 -ne 'v5.2' -or
    $health.registered_versions.mode3 -ne 'v1' -or $health.PSObject.Properties['cuda_available']) {
    throw 'Unexpected service, development server or incorrect model versions.'
}
Write-Output $api
