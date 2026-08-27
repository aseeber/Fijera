# Ralph. One ticket per iteration, serially, in the main checkout.
#
#   .\.claude\ralph\ralph.ps1 -Iterations 1 -DryRun     # compose the prompt, run nothing
#   .\.claude\ralph\ralph.ps1 -Iterations 1             # one iteration, you watch it
#   .\.claude\ralph\ralph.ps1 -Iterations 5             # a run
#
# Serial and in the main checkout on purpose. `.venv`'s editable install pins
# `_editable_impl_pyfiji.pth` at this repo's own `src/`, so a worktree running these tests
# would import THIS tree's source and report a green that belongs to somebody else's work.
# One loop, one checkout, one venv.
#
# The screen is off limits. `deny_desktop.py` refuses any command that takes the
# `fiji-session` or `desktop` lock, at the PreToolUse hook rather than in prose --
# `docs/agents/measuring.md`'s rule that the fix has to be in the mechanism.
#
# -PermissionMode is yours to choose and is deliberately not widened here. `acceptEdits`
# asks before each shell command, which is what you want while you are still learning what
# Ralph does with this backlog. Going unattended means loosening it, and that is a
# decision to make on purpose rather than inherit from a script's default. See README.md.

[CmdletBinding()]
param(
    [int]$Iterations = 1,
    [string]$Model = 'opus',
    [string]$PermissionMode = 'acceptEdits',
    [switch]$DryRun,
    [switch]$NoWaitForMerge,
    [int]$MergeTimeoutMinutes = 20,
    [string]$Repo = 'aseeber/PyFiji'
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $root

$ralph = Join-Path $root '.claude\ralph'
$stateDir = Join-Path $ralph 'state'
$logDir = Join-Path $ralph 'logs'
$progress = Join-Path $stateDir 'progress.md'
foreach ($d in @($stateDir, $logDir)) {
    if (-not (Test-Path $d)) { New-Item -ItemType Directory -Path $d | Out-Null }
}
function Write-Utf8NoBom {
    # Windows PowerShell 5.1's `Set-Content -Encoding utf8` writes a BOM, and its default
    # line ending is CRLF. Both matter here. A BOM'd prompt file hands the agent
    # "﻿# Ralph" as its first line, which is the same shape as the double-encoded BOM
    # that made GitHub render the wayfinder map's first heading as a paragraph
    # (docs/agents/issue-tracker.md). CRLF matters because everything else in this tree is
    # LF. So the writer is explicit rather than trusting a default.
    param([string]$Path, [string]$Text)
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($Path, ($Text -replace "`r`n", "`n"), $utf8NoBom)
}

if (-not (Test-Path $progress)) {
    Write-Utf8NoBom -Path $progress -Text "# Ralph progress log`n"
}

function Write-Banner($text) {
    Write-Host ""
    Write-Host ("=" * 78) -ForegroundColor DarkCyan
    Write-Host "  $text" -ForegroundColor Cyan
    Write-Host ("=" * 78) -ForegroundColor DarkCyan
}

function Test-Preflight {
    # A dirty tree is the one condition under which an iteration must not start: Ralph
    # stages by name, and somebody else's half-finished edit would ride along in a commit
    # that claims to be about one ticket.
    $dirty = git status --porcelain --untracked-files=no
    if ($dirty) {
        Write-Host "PREFLIGHT FAILED: working tree has uncommitted tracked changes:" -ForegroundColor Red
        $dirty | ForEach-Object { Write-Host "  $_" -ForegroundColor Red }
        Write-Host "Commit, stash, or land them before starting Ralph." -ForegroundColor Red
        return $false
    }

    $branch = (git rev-parse --abbrev-ref HEAD).Trim()
    if ($branch -ne 'main') {
        Write-Host "PREFLIGHT FAILED: on branch '$branch', not 'main'." -ForegroundColor Red
        Write-Host "Ralph branches from main each iteration. Switch first." -ForegroundColor Red
        return $false
    }

    git fetch --quiet origin
    git merge --ff-only origin/main --quiet 2>$null | Out-Null

    # A stale lock is a message, not a wait -- fiji_locks' own prescription. If one is
    # held, something is measuring and this loop must not add to the traffic.
    $locks = & .venv\Scripts\python.exe tools\fiji_locks.py --check 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host "PREFLIGHT WARNING: fiji_locks --check is red:" -ForegroundColor Yellow
        $locks | ForEach-Object { Write-Host "  $_" -ForegroundColor Yellow }
    }

    return $true
}

function Wait-ForMerge {
    param([int]$TimeoutMinutes)

    # Serialising on the merge matters more here than in most repos: several documents
    # carry a running total that every ticket adjusts, so two PRs in flight at once
    # conflict in CLAUDE.md by construction rather than by bad luck.
    $deadline = (Get-Date).AddMinutes($TimeoutMinutes)
    while ((Get-Date) -lt $deadline) {
        $open = gh pr list --repo $Repo --state open --author '@me' --json number,title,mergeStateStatus | ConvertFrom-Json
        if ($open.Count -eq 0) {
            Write-Host "  all authored PRs merged or closed." -ForegroundColor Green
            return $true
        }
        $desc = ($open | ForEach-Object { "#$($_.number) [$($_.mergeStateStatus)]" }) -join ', '
        Write-Host "  waiting on $desc ..." -ForegroundColor DarkGray
        Start-Sleep -Seconds 30
    }
    Write-Host "  timed out after $TimeoutMinutes min with PRs still open." -ForegroundColor Yellow
    return $false
}

Write-Banner "Ralph -- $Iterations iteration(s), model=$Model, permissions=$PermissionMode"

for ($i = 1; $i -le $Iterations; $i++) {

    Write-Banner "Iteration $i of $Iterations"

    # A dry run writes nothing and starts no agent, so a failed preflight is worth
    # reporting but is not worth refusing over -- inspecting the composed prompt is
    # exactly the thing you want to do *before* the tree is clean.
    if (-not (Test-Preflight)) {
        if (-not $DryRun) {
            Write-Host "Stopping." -ForegroundColor Red
            exit 1
        }
        Write-Host "(dry run: continuing anyway -- nothing will be written or run)" -ForegroundColor DarkGray
    }

    $eligible = & (Join-Path $ralph 'frontier.ps1') -Repo $Repo
    if (-not $eligible) {
        Write-Host "No AFK-safe tickets on the frontier. Nothing to take." -ForegroundColor Green
        Write-Host "(HITL and desktop tickets are excluded by design -- see README.md.)" -ForegroundColor DarkGray
        exit 0
    }

    Write-Host "Eligible this iteration:" -ForegroundColor Green
    $eligible | ForEach-Object { Write-Host "  $_" }

    # Deterministic context allocation: the same prompt, the same order, every loop.
    # Only the eligible set and the recent progress differ.
    $recent = ''
    if (Test-Path $progress) {
        $recent = (Get-Content $progress -Tail 60 -Encoding utf8) -join "`n"
    }

    $composed = @(
        (Get-Content (Join-Path $ralph 'PROMPT.md') -Raw -Encoding utf8),
        "",
        "---",
        "",
        "## Eligible tickets this iteration",
        "",
        "These are the only tickets you may take. They are already filtered to open,",
        "ready-for-agent, unassigned, unblocked, and not HITL.",
        "",
        ($eligible -join "`n"),
        "",
        "## Recent progress (previous iterations)",
        "",
        '```',
        $recent,
        '```'
    ) -join "`n"

    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    $promptFile = Join-Path $stateDir "prompt-$stamp.md"
    $log = Join-Path $logDir "iter-$stamp.log"
    Write-Utf8NoBom -Path $promptFile -Text $composed

    if ($DryRun) {
        Write-Host "DRY RUN: composed prompt written to" -ForegroundColor Yellow
        Write-Host "  $promptFile" -ForegroundColor Yellow
        Write-Host "No agent was run." -ForegroundColor Yellow
        continue
    }

    Write-Host "Running agent (log: $log)" -ForegroundColor DarkGray

    $settings = Join-Path $ralph 'settings.ralph.json'
    $output = Get-Content $promptFile -Raw -Encoding utf8 |
        claude -p --model $Model --permission-mode $PermissionMode --settings $settings 2>&1 |
        Tee-Object -FilePath $log

    $text = ($output | Out-String)

    if ($text -match '<promise>COMPLETE</promise>') {
        Write-Host "Frontier empty -- Ralph reports COMPLETE after $i iteration(s)." -ForegroundColor Green
        exit 0
    }
    if ($text -match '<promise>BLOCKED</promise>') {
        Write-Host "BLOCKED: a human needs to look. See $log" -ForegroundColor Red
        exit 2
    }
    if ($text -match '<promise>DESKTOP</promise>') {
        Write-Host "Ticket needed the screen; released and labelled needs-desktop. Continuing." -ForegroundColor Yellow
        continue
    }
    if ($text -match '<promise>RELEASED</promise>') {
        Write-Host "Ticket released unfinished. Continuing." -ForegroundColor Yellow
        continue
    }
    if ($text -match '<promise>DONE</promise>') {
        Write-Host "Ticket resolved." -ForegroundColor Green
        if (-not $NoWaitForMerge) {
            Write-Host "Waiting for the PR to land before the next iteration..." -ForegroundColor DarkGray
            Wait-ForMerge -TimeoutMinutes $MergeTimeoutMinutes | Out-Null
        }
        git switch main --quiet
        git pull --ff-only --quiet
        continue
    }

    Write-Host "No sentinel found in the agent's output. Treating as BLOCKED." -ForegroundColor Red
    Write-Host "See $log" -ForegroundColor Red
    exit 2
}

Write-Banner "Ralph finished $Iterations iteration(s)."
