<#
  Builds ReproPrep.msix for the Microsoft Store.

  Before the real upload, copy these three values from Partner Center
  (your app > Product management > Product identity) and pass them in:
    -IdentityName           e.g. 12345YourName.ReproPrep   (Package/Identity/Name)
    -Publisher              e.g. CN=1A2B3C4D-....               (Package/Identity/Publisher)
    -PublisherDisplayName   e.g. Your Name                     (Package/Properties/PublisherDisplayName)

  Store upload (Microsoft signs it for you):
    .\build_msix.ps1 -IdentityName ... -Publisher ... -PublisherDisplayName ...

  Local test install (signs with a self-made test certificate):
    .\build_msix.ps1 -TestSign
#>
param(
  [string]$IdentityName = "ReproPrep.Test",
  [string]$Publisher = "CN=ReproPrep Test",
  [string]$PublisherDisplayName = "ReproPrep Test",
  [string]$Version = "2.1.1.0",
  [ValidateSet("private", "domainAndPrivate", "all")]
  [string]$FirewallProfile = "all",
  [switch]$TestSign,
  [switch]$SkipBuild,
  [string]$Tools = ""
)
$ErrorActionPreference = "Continue"   # build tools write progress to stderr; failures are checked by exit code
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$proj = Split-Path -Parent $here
$work = Join-Path $env:TEMP "reproprep-msix"   # big temporary files: kept out of OneDrive
$layout = Join-Path $work "layout"
$out = Join-Path $proj "dist\ReproPrep.msix"

if (-not $Tools) {
  $Tools = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64", "$here\tools\bin\*\x64" -Directory -EA SilentlyContinue |
    Where-Object { Test-Path (Join-Path $_.FullName "makeappx.exe") } | Sort-Object FullName | Select-Object -Last 1 -ExpandProperty FullName
}
if (-not $Tools) { throw "makeappx.exe not found. Install the Windows SDK, or pass -Tools <folder with makeappx.exe>." }
$makeappx = Join-Path $Tools "makeappx.exe"; $makepri = Join-Path $Tools "makepri.exe"; $signtool = Join-Path $Tools "signtool.exe"

# 1. The app as a folder (not a single .exe): starts faster and suits MSIX
if (-not $SkipBuild) {
  Push-Location $proj
  $env:REPROPREP_STORE = "1"
  python -m PyInstaller reproprep.spec --noconfirm --distpath (Join-Path $work "pyi") --workpath (Join-Path $work "pyi-work")
  $code = $LASTEXITCODE; $env:REPROPREP_STORE = ""; Pop-Location
  if ($code -ne 0) { throw "PyInstaller failed" }
}

# 2. Package layout: ReproPrep\ (the app), Assets\ (logos), AppxManifest.xml
if (Test-Path $layout) { Remove-Item $layout -Recurse -Force }
New-Item -ItemType Directory -Force $layout | Out-Null
Copy-Item (Join-Path $work "pyi\ReproPrep") (Join-Path $layout "ReproPrep") -Recurse
Copy-Item (Join-Path $here "Assets") (Join-Path $layout "Assets") -Recurse
Copy-Item (Join-Path $proj "LICENSE"), (Join-Path $proj "THIRD-PARTY-NOTICES.md") (Join-Path $layout "ReproPrep") -EA SilentlyContinue

$m = Get-Content (Join-Path $here "AppxManifest.template.xml") -Raw -Encoding UTF8
$m = $m.Replace("{{IDENTITY_NAME}}", $IdentityName).Replace("{{PUBLISHER}}", [Security.SecurityElement]::Escape($Publisher))
$m = $m.Replace("{{PUBLISHER_DISPLAY_NAME}}", [Security.SecurityElement]::Escape($PublisherDisplayName))
$m = $m.Replace("{{VERSION}}", $Version).Replace("{{FIREWALL_PROFILE}}", $FirewallProfile)
[IO.File]::WriteAllText((Join-Path $layout "AppxManifest.xml"), $m, (New-Object Text.UTF8Encoding $false))

# 3. resources.pri: lets Windows pick the right logo size (scale-100 / scale-200 / targetsize)
$cfg = Join-Path $work "priconfig.xml"
& $makepri createconfig /cf $cfg /dq en-US /pv 10.0.0 /o | Out-Null
& $makepri new /pr $layout /cf $cfg /mn (Join-Path $layout "AppxManifest.xml") /of (Join-Path $layout "resources.pri") /o | Out-Null
if ($LASTEXITCODE -ne 0) { throw "makepri failed" }

# 4. Pack
New-Item -ItemType Directory -Force (Split-Path $out) | Out-Null
& $makeappx pack /d $layout /p $out /o
if ($LASTEXITCODE -ne 0) { throw "makeappx failed" }

# 5. Optional test signature (the Store signs real uploads itself)
if ($TestSign) {
  $cert = Get-ChildItem Cert:\CurrentUser\My | Where-Object { $_.Subject -eq $Publisher -and $_.NotAfter -gt (Get-Date) } | Select-Object -First 1
  if (-not $cert) {
    $cert = New-SelfSignedCertificate -Type Custom -Subject $Publisher -KeyUsage DigitalSignature -FriendlyName "ReproPrep test signing" `
      -CertStoreLocation Cert:\CurrentUser\My -TextExtension @("2.5.29.37={text}1.3.6.1.5.5.7.3.3", "2.5.29.19={text}")
  }
  & $signtool sign /fd SHA256 /sha1 $cert.Thumbprint $out
  if ($LASTEXITCODE -ne 0) { throw "signtool failed" }
  Export-Certificate -Cert $cert -FilePath (Join-Path $proj "dist\ReproPrep-test.cer") | Out-Null
}
Get-Item $out | Select-Object FullName, @{ n = "MB"; e = { [math]::Round($_.Length / 1MB, 1) } }
