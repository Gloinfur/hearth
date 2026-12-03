# Holt die neueste Hearth-Sicherung vom Pi auf diesen PC (zweite Kopie außerhalb der SD-Karte).
#
#   powershell -ExecutionPolicy Bypass -File deploy\sicherung_holen.ps1
#   powershell -ExecutionPolicy Bypass -File deploy\sicherung_holen.ps1 -Ziel "D:\Sicherung\Hearth" -Behalten 60
#
# Für die Aufgabenplanung (z. B. täglich 20:00, nur wenn der PC an ist):
#   Programm: powershell.exe
#   Argumente: -NoProfile -ExecutionPolicy Bypass -File "D:\99_claude-workspace\projects\hearth\deploy\sicherung_holen.ps1"
param(
  [string]$Adresse = "http://192.168.178.28:8091",
  [string]$Ziel = (Join-Path ([Environment]::GetFolderPath("MyDocuments")) "Hearth-Sicherung"),
  [int]$Behalten = 60
)
$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $Ziel | Out-Null

$liste = Invoke-RestMethod -Uri "$Adresse/api/kern/sicherungen" -TimeoutSec 20
if (-not $liste.sicherungen) { throw "Auf dem Pi gibt es noch keine Sicherung (Hearth sichert nachts ab 3 Uhr, sofort: Mehr > Jetzt sichern)." }
$name = $liste.sicherungen[0].name
$datei = Join-Path $Ziel $name
$tmp = "$datei.tmp"
Invoke-WebRequest -Uri "$Adresse/api/kern/sicherungen/$name" -OutFile $tmp -UseBasicParsing -TimeoutSec 120
Move-Item -Force $tmp $datei
Write-Output "Gespeichert: $datei ($([math]::Round((Get-Item $datei).Length / 1KB)) KB)"

# Nur die neuesten $Behalten Sicherungen behalten
Get-ChildItem $Ziel -Filter "hearth-*.db.gz" | Sort-Object Name -Descending | Select-Object -Skip $Behalten | Remove-Item -Force
