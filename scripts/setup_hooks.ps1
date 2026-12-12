# Install git hooks that submit AI logs (Windows PowerShell).
# Run once after cloning: powershell -ExecutionPolicy Bypass -File scripts\setup_hooks.ps1
# post-commit fires on PyCharm Commit; pre-push remains a safety net.

$ErrorActionPreference = 'Stop'

$HookBody = @"
#!/usr/bin/env bash
# Submit AI logs. Never block git.
bash scripts/git_ai_log_hook.sh || true
exit 0
"@
# Git Bash rejects a UTF-8 BOM on the shebang line.
$HookBody = $HookBody -replace "`r`n", "`n"
$Utf8NoBom = New-Object System.Text.UTF8Encoding $false

# Git executes the file directly. A UTF-8 BOM before `#!` makes the shebang
# invalid, and CRLF can leave `bash\r` as the interpreter name under Git Bash.
$HookBody = $HookBody.Replace("`r`n", "`n")
$Utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText((Join-Path (Get-Location) $HookFile), $HookBody, $Utf8NoBom)
Write-Host "[ai-log] Git pre-push hook installed."

if (-not (Test-Path .ai-log)) { New-Item -ItemType Directory -Path .ai-log | Out-Null }
if (-not (Test-Path .ai-log/.gitkeep)) { New-Item -ItemType File -Path .ai-log/.gitkeep | Out-Null }

Write-Host "[ai-log] Setup complete. Commit and push both submit logs. Configure AI_LOG_SERVER in your .env file."
