<#
.SYNOPSIS
  Creates a self-signed certificate for installing a locally built Glowtray MSIX package on a test PC.

.DESCRIPTION
  Only for local testing. The Microsoft Store signs the package it distributes; this certificate never signs anything
  that is uploaded or published. Its subject is the Publisher from packaging/msix/AppxManifest.xml, because Windows
  only installs a package whose signing certificate subject equals the manifest's Publisher.

  The script writes two files to -OutputDir (default: %USERPROFILE%\GlowtrayTestCert, outside the repository):
    GlowtrayTest.pfx  certificate with its private key, protected by the password you enter. Never commit or share it.
    GlowtrayTest.cer  public certificate, to trust on the test PC (see docs/msix.md)
  and removes the key from the certificate store again, so it exists only in the .pfx.

  Then sign a copy of the package:
    $env:GLOWTRAY_TEST_CERT_PASSWORD = '<password>'
    python tools/msix.py sign-test --pfx $env:USERPROFILE\GlowtrayTestCert\GlowtrayTest.pfx

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File packaging\msix\New-TestCertificate.ps1
#>
param(
  [string]$OutputDir = (Join-Path $env:USERPROFILE 'GlowtrayTestCert'),
  [int]$ValidDays = 90,
  [SecureString]$Password  # asked for when not given
)
$ErrorActionPreference = 'Stop'

$manifest = [xml](Get-Content -Raw -Encoding UTF8 (Join-Path $PSScriptRoot 'AppxManifest.xml'))
$publisher = $manifest.Package.Identity.Publisher
if (-not $publisher) { throw 'No Publisher in AppxManifest.xml' }

$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$out = [IO.Path]::GetFullPath($OutputDir)
if ($out.StartsWith($repo, [StringComparison]::OrdinalIgnoreCase)) {
  throw "Choose an output folder outside the repository ($repo), so the private key can't be committed"
}
New-Item -ItemType Directory -Force -Path $out | Out-Null
$pfx = Join-Path $out 'GlowtrayTest.pfx'
$cer = Join-Path $out 'GlowtrayTest.cer'

$password = if ($Password) { $Password } else { Read-Host -AsSecureString "Password for $pfx" }

# Code signing EKU (1.3.6.1.5.5.7.3.3) and an end-entity basic constraint, as in Microsoft's MSIX signing guide
$cert = New-SelfSignedCertificate -Type Custom -Subject $publisher -KeyUsage DigitalSignature `
  -FriendlyName 'Glowtray MSIX test certificate (local testing only)' `
  -CertStoreLocation 'Cert:\CurrentUser\My' -NotAfter (Get-Date).AddDays($ValidDays) `
  -TextExtension @('2.5.29.37={text}1.3.6.1.5.5.7.3.3', '2.5.29.19={text}')
try {
  Export-PfxCertificate -Cert $cert -FilePath $pfx -Password $password | Out-Null
  Export-Certificate -Cert $cert -FilePath $cer | Out-Null
} finally {
  Remove-Item -Path "Cert:\CurrentUser\My\$($cert.Thumbprint)" -DeleteKey
}

Write-Host "Created a test certificate for $publisher, valid until $($cert.NotAfter.ToString('yyyy-MM-dd'))"
Write-Host "  thumbprint $($cert.Thumbprint)"
Write-Host "  $pfx  (private key: keep it out of the repository)"
Write-Host "  $cer"
Write-Host ''
Write-Host 'To install test-signed packages, trust it on the test PC from an administrator PowerShell:'
Write-Host "  Import-Certificate -FilePath '$cer' -CertStoreLocation Cert:\LocalMachine\TrustedPeople"
Write-Host 'Remove it again when you are done (docs/msix.md, "Removing the test certificate").'
