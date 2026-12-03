<#
.SYNOPSIS
  Watches the repository and commits + pushes every change automatically.

.DESCRIPTION
  Polls `git status` every -IntervalSeconds. When the working tree has changed
  AND has stayed identical for one full cycle (so a half-written file is never
  committed), it stages everything, commits with a timestamped message, and
  pushes. If the push is rejected because the branch diverged, it pulls with
  --rebase and pushes again.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\autosync.ps1
  powershell -ExecutionPolicy Bypass -File scripts\autosync.ps1 -IntervalSeconds 60

  Stop it with Ctrl+C.
#>
[CmdletBinding()]
param(
    [int]$IntervalSeconds = 30,
    [string]$MessagePrefix = "autosync"
)

$ErrorActionPreference = "Continue"

$toplevel = (git rev-parse --show-toplevel 2>$null)
if (-not $toplevel) { Write-Error "Not inside a git repository."; exit 1 }
Set-Location $toplevel

$branch = (git rev-parse --abbrev-ref HEAD).Trim()
if ($branch -eq "HEAD") { Write-Error "Detached HEAD - check out a branch first."; exit 1 }

Write-Host "[autosync] watching '$toplevel' on branch '$branch' every ${IntervalSeconds}s. Ctrl+C to stop." -ForegroundColor Cyan

$previous = ""
while ($true) {
    Start-Sleep -Seconds $IntervalSeconds

    $gitdir = (git rev-parse --git-dir).Trim()
    if ((Test-Path "$gitdir\rebase-merge") -or (Test-Path "$gitdir\rebase-apply") -or
        (Test-Path "$gitdir\MERGE_HEAD")   -or (Test-Path "$gitdir\CHERRY_PICK_HEAD")) {
        Write-Host "[autosync] rebase/merge in progress - waiting." -ForegroundColor Yellow
        continue
    }

    $current = (git status --porcelain | Out-String)

    if ([string]::IsNullOrWhiteSpace($current)) { $previous = ""; continue }

    # Debounce: only act once the tree has stopped changing.
    if ($current -ne $previous) { $previous = $current; continue }

    $count   = ($current -split "`n" | Where-Object { $_.Trim() -ne "" }).Count
    $stamp   = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $message = "$MessagePrefix : $count file(s) changed - $stamp"

    git add -A
    git commit -q -m $message
    if ($LASTEXITCODE -ne 0) { $previous = ""; continue }
    Write-Host "[autosync] committed: $message" -ForegroundColor Green

    # The post-commit hook pushes when it is enabled; pushing again is a no-op.
    git push -q origin $branch 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[autosync] push rejected - pulling with rebase..." -ForegroundColor Yellow
        git pull --rebase -q origin $branch
        if ($LASTEXITCODE -eq 0) {
            git push -q origin $branch
            if ($LASTEXITCODE -eq 0) { Write-Host "[autosync] pushed after rebase." -ForegroundColor Green }
            else { Write-Host "[autosync] push still failing - run 'git push' manually." -ForegroundColor Red }
        } else {
            Write-Host "[autosync] CONFLICT. Resolve, then: git add <file>; git rebase --continue; git push" -ForegroundColor Red
        }
    } else {
        Write-Host "[autosync] pushed to origin/$branch" -ForegroundColor Green
    }

    $previous = ""
}
