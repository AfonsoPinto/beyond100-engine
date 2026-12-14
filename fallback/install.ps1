# Reserva do Beyond100 no FonfasPC (14/12/2026). Correr uma vez, no PowerShell, dentro da pasta fallback:
#   powershell -ExecutionPolicy Bypass -File install.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "Falta o Python 3.12+: instala em https://www.python.org/downloads/ (marca 'Add python.exe to PATH') e volta a correr."
    exit 1
}
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install playwright requests tzdata
.\.venv\Scripts\python.exe -m playwright install chromium

if (-not (Test-Path .env)) {
    @"
# Token do GitHub só para o repositório privado AfonsoPinto/beyond100 (Contents: Read and write). Ver README.
GITHUB_TOKEN=
# 1 = teste (não envia nem publica nada). Mudar para 0 depois de veres o reserva.log de um teste.
DRY_RUN=1
"@ | Out-File -Encoding utf8 .env
    Write-Host "Criei o ficheiro .env: abre-o no Bloco de Notas e cola o token a seguir a GITHUB_TOKEN="
}

# De hora a hora, aos 50 minutos, das 9h às 22h (o próprio script só trabalha se o Claude estiver parado há mais de 6 h)
$py = (Resolve-Path .\.venv\Scripts\pythonw.exe).Path
$script = (Resolve-Path .\run.py).Path
$action = New-ScheduledTaskAction -Execute $py -Argument "`"$script`"" -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date -Hour 9 -Minute 50 -Second 0) -RepetitionInterval (New-TimeSpan -Hours 1)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName "Beyond100 reserva" -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
Write-Host "Tarefa 'Beyond100 reserva' criada no Agendador de Tarefas."
Write-Host "Falta: entrar no Instagram nas duas contas:"
Write-Host "  .\.venv\Scripts\python.exe run.py login tennis"
Write-Host "  .\.venv\Scripts\python.exe run.py login padel"
