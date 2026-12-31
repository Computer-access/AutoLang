param($Version = "2026.3.2", $Out = "C:\al", $Lang = "en")
$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force $Out | Out-Null
$exe = "$Out\nvda_$Version.exe"
curl.exe -sSL -o $exe "https://download.nvaccess.org/releases/$Version/nvda_$Version.exe"
"installer $((Get-Item $exe).Length) $((Get-AuthenticodeSignature $exe).Status)"
Start-Process $exe -ArgumentList "--create-portable-silent","--portable-path=$Out\nvda" -Wait
Get-ChildItem "$Out\nvda" | Select-Object -First 5 Name
$cfg = "$Out\nvda\userConfig"
New-Item -ItemType Directory -Force "$cfg\addons\AutoLang","$cfg\addons\alTest" | Out-Null
(Get-Content citmp\nvda.ini) -replace "language = en", "language = $Lang" | Set-Content "$cfg\nvda.ini"
Copy-Item -Recurse addon\* "$cfg\addons\AutoLang"
Copy-Item -Recurse citmp\addon\* "$cfg\addons\alTest"
