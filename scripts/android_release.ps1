param(
    [switch]$CreateKey, [switch]$Preview, [uri]$ApiUrl,
    [string]$RailwayDomain, [switch]$ResolveDependencies
)
$ErrorActionPreference = 'Stop'
if ($PSBoundParameters.ContainsKey('RailwayDomain')) {
    if ($CreateKey -or $Preview -or $ApiUrl) { throw 'Use -RailwayDomain alone or with -ResolveDependencies.' }
    $ApiUrl = & "$PSScriptRoot\railway_check.ps1" -RailwayDomain $RailwayDomain
}
if (!$IsWindows -and $env:OS -ne 'Windows_NT') { throw 'Windows DPAPI required' }
if (!$env:JAVA_HOME) { $env:JAVA_HOME = 'C:\Program Files\Android\Android Studio\jbr' }
$dir = Join-Path $env:LOCALAPPDATA 'PharmaSafe\Signing'
$store = Join-Path $dir 'upload.p12'
$secret = Join-Path $dir 'password.xml'
$aliasName = 'pharmasafe-upload'
if ($CreateKey) {
    if (Test-Path -LiteralPath $dir) { throw 'Signing folder exists. Refusing to replace keys.' }
    New-Item -ItemType Directory -Path $dir | Out-Null
    $sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    icacls.exe $dir /inheritance:r /grant:r "*${sid}:(OI)(CI)F" | Out-Null
    if ($LASTEXITCODE) { throw 'Could not secure key directory' }
    $bytes = New-Object byte[] 36
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($bytes)
    $rng.Dispose()
    $protected = ConvertTo-SecureString ([Convert]::ToBase64String($bytes)) -AsPlainText -Force
    [Array]::Clear($bytes,0,$bytes.Length)
    $protected | Export-Clixml -LiteralPath $secret -NoClobber
    try {
        $env:PHARMASAFE_STORE_PASSWORD = [Net.NetworkCredential]::new('', $protected).Password
        & "$env:JAVA_HOME\bin\keytool.exe" -genkeypair -storetype PKCS12 -keystore $store -storepass:env PHARMASAFE_STORE_PASSWORD -alias $aliasName -keyalg RSA -keysize 3072 -validity 10000 -dname 'CN=PharmaSafe Upload'
        if ($LASTEXITCODE) { throw 'Key generation failed' }
    } finally { Remove-Item Env:PHARMASAFE_STORE_PASSWORD -ErrorAction SilentlyContinue }
    return
}
if ($Preview -and $ApiUrl) { throw 'Choose preview or an HTTPS service.' }
if (!$Preview -and (!$ApiUrl -or $ApiUrl.Scheme -ne 'https' -or $ApiUrl.UserInfo -or $ApiUrl.Query -or $ApiUrl.Fragment -or $ApiUrl.AbsolutePath -ne '/api/v1')) {
    throw 'Provide -ApiUrl https://your-host/api/v1 or use -Preview for a disconnected build.'
}
$gradle = Get-ChildItem "$env:USERPROFILE\.gradle\wrapper\dists\gradle-9.5.0-bin" -Recurse -Filter gradle.bat | Select-Object -First 1
if (!$gradle) { throw 'Gradle 9.5.0 is not cached.' }
Push-Location "$PSScriptRoot\..\flutter_app\android"
try {
    $protected = Import-Clixml -LiteralPath $secret
    $env:PHARMASAFE_STORE_FILE = $store
    $env:PHARMASAFE_STORE_PASSWORD = [Net.NetworkCredential]::new('', $protected).Password
    $env:PHARMASAFE_KEY_ALIAS = $aliasName
    $env:PHARMASAFE_KEY_PASSWORD = $env:PHARMASAFE_STORE_PASSWORD
    $defines = @()
    if ($ApiUrl) {
        $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("PHARMASAFE_API_URL=$ApiUrl"))
        $defines += "-Pdart-defines=$encoded"
    }
    if (!$ResolveDependencies) { $defines += '--offline' }
    & $gradle.FullName --no-daemon --no-configuration-cache @defines :app:assembleRelease :app:bundleRelease
    if ($LASTEXITCODE) { throw 'Android release build failed' }
    $output = '..\build\app\outputs\bundle\release'
    & "$PSScriptRoot\..\.venv\Scripts\python.exe" "$PSScriptRoot\verify_bundle.py" "$output\app-release.aab"
    if ($LASTEXITCODE) { throw 'Bundle contents changed' }
    & "$env:JAVA_HOME\bin\jarsigner.exe" -verify -strict -keystore $store -storepass:env PHARMASAFE_STORE_PASSWORD "$output\pharmasafe-verified.aab" $aliasName
    if ($LASTEXITCODE) { throw 'Bundle verification failed' }
} finally {
    Remove-Item Env:PHARMASAFE_STORE_FILE,Env:PHARMASAFE_STORE_PASSWORD,Env:PHARMASAFE_KEY_ALIAS,Env:PHARMASAFE_KEY_PASSWORD -ErrorAction SilentlyContinue
    Pop-Location
}
