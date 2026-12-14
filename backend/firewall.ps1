[CmdletBinding(SupportsShouldProcess)]
param([Parameter(Mandatory)][string]$CaddyPath)

$ErrorActionPreference = 'Stop'
$exe = (Get-Item -LiteralPath $CaddyPath).FullName
if ([IO.Path]::GetFileName($exe) -ne 'caddy.exe') { throw 'Expected caddy.exe' }
$name = 'PharmaSafe-Caddy-Web'
if ($PSCmdlet.ShouldProcess($exe, 'Allow inbound TCP 80 and 443 for this executable')) {
    if (Get-NetFirewallRule -Name $name -ErrorAction SilentlyContinue) {
        throw 'Rule already exists. Review the current rule before replacing it.'
    }
    New-NetFirewallRule -Name $name -DisplayName 'PharmaSafe Caddy HTTP and HTTPS' `
        -Direction Inbound -Action Allow -Program $exe -Protocol TCP -LocalPort 80,443 -Profile Any
}
