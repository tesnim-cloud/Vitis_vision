# One-time setup for auto-sync. Run once per clone:
#   powershell -ExecutionPolicy Bypass -File scripts\setup-autosync.ps1

$toplevel = (git rev-parse --show-toplevel 2>$null)
if (-not $toplevel) { Write-Error "Not inside a git repository."; exit 1 }
Set-Location $toplevel

# Use the tracked hooks directory, so the post-commit auto-push works.
git config core.hooksPath .githooks

# Always rebase when pulling: this is what stops "non-fast-forward" rejections.
git config pull.rebase true

# Remember how conflicts were resolved, so repeats resolve themselves.
git config rerere.enabled true

Write-Host "[autosync] setup complete:" -ForegroundColor Green
Write-Host ("  core.hooksPath  = " + (git config core.hooksPath))
Write-Host ("  pull.rebase     = " + (git config pull.rebase))
Write-Host ("  rerere.enabled  = " + (git config rerere.enabled))
Write-Host ""
Write-Host "Every commit will now push to GitHub by itself." -ForegroundColor Cyan
