param(
    [Parameter(Mandatory=$true)][string]$ApkPath,
    [Parameter(Mandatory=$true)][string]$AaptPath,
    [Parameter(Mandatory=$true)][string]$ApksignerPath
)
$ErrorActionPreference = 'Stop'
$repo = 'asdfadsfasdfaf/auto-upteste'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$apk = (Resolve-Path -LiteralPath $ApkPath).Path
$aapt = (Resolve-Path -LiteralPath $AaptPath).Path
$apksigner = (Resolve-Path -LiteralPath $ApksignerPath).Path
$info = Get-Item -LiteralPath $apk
if ($info.Length -lt 50MB -or $info.Length -gt 500MB) { throw 'APK-base fora do intervalo de 50 a 500 MB.' }
$badging = & $aapt dump badging $apk | Select-Object -First 1
if ($LASTEXITCODE -ne 0 -or $badging -notmatch "name='com\.oldguys\.mobile056'") { throw 'APK-base não pertence ao pacote mobile 0.56.' }
& $apksigner verify $apk 1>$null
if ($LASTEXITCODE -ne 0) { throw 'Assinatura do APK-base inválida.' }
Push-Location $root
try {
    if ((git status --porcelain).Length -gt 0) { throw 'Checkout com alterações locais. Preserve-as antes de publicar.' }
    git pull --ff-only origin main
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao atualizar main.' }
    gh auth status 1>$null
    if ($LASTEXITCODE -ne 0) { throw 'Faça login no gh antes de publicar.' }
    $sha = (Get-FileHash -LiteralPath $apk -Algorithm SHA256).Hash.ToUpperInvariant()
    $tag = 'mobile056-base-' + [DateTime]::UtcNow.ToString('yyyyMMddHHmmss')
    $assetName = 'OldGuys-056-base.apk'
    $releaseAsset = "$apk#$assetName"
    gh release create $tag $releaseAsset -R $repo --title "Old Guys 0.56 APK-base $tag" --notes 'APK-base completo para o Builder mobile.'
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao publicar o APK-base; o manifesto não foi alterado.' }
    $assets = gh release view $tag -R $repo --json assets | ConvertFrom-Json
    $published = $assets.assets | Where-Object name -eq $assetName | Select-Object -First 1
    if (-not $published -or $published.size -ne $info.Length) { throw 'Asset publicado não foi confirmado; o manifesto não foi alterado.' }
    $manifest = [ordered]@{ schema = 1; package = 'com.oldguys.mobile056'; version = $tag; sha256 = $sha; url = $published.url }
    $destination = Join-Path $root 'mobile056/base/manifest.json'
    $manifest | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath $destination -Encoding utf8
    git add -- mobile056/base/manifest.json
    git commit -m "Point mobile 0.56 Builder to base $tag"
    if ($LASTEXITCODE -ne 0) { throw 'Asset publicado, mas o commit do manifesto falhou.' }
    git push origin main
    if ($LASTEXITCODE -ne 0) { throw 'Asset publicado, mas o manifesto não chegou ao GitHub.' }
    Write-Output "APK-base publicado e manifesto atualizado: $tag ($sha)"
} finally { Pop-Location }
