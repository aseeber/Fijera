# The campaign: run Ralph until the *project* is done, not until the tracker is empty.
#
# ralph.ps1 exits on COMPLETE when the frontier empties -- correct for a tracker, and
# useless for a backlog that lives as a computation: `command_survey.py --pane tickets`
# holds ~96 tickets the tracker has never heard of. This is the outer loop:
#
#     emit a wave of tickets -> run ralph over it -> re-derive the queue -> next wave
#
# until the queue is empty, a stop condition fires, or the night's budget is spent.
#
#   .\.claude\ralph\campaign.ps1 -DryRun                          # show the first wave, run nothing
#   .\.claude\ralph\campaign.ps1 -MaxIterations 12                # one night, default waves
#   .\.claude\ralph\campaign.ps1 -WaveSize 8 -Order small         # tune the wave
#
# Stop conditions, each of which ends the campaign rather than the wave:
#   - the derived queue is empty and the frontier is empty     (the project is done)
#   - ralph exits 1 (preflight) or 2 (BLOCKED / systemic)      (a human must look)
#   - ralph exits 3: the usage limit did not reset within its   (rerun after the reset;
#     wait cap. Shorter limits ralph sleeps through itself       nothing is wrong)
#   - ralph exits 4 (an uncaught throw) or any other non-zero   (a human must look)
#   - a wave ends with the backlog not smaller than it began   (a stall: the loop is
#     spending iterations without moving the Destination, and more of them will not help)
#   - the iteration budget is spent                            (the usage cap; rerun tomorrow)

[CmdletBinding()]
param(
    # Total ralph iterations this campaign may spend, across all waves. This is the money
    # knob: size it to the night and to the usage plan, not to the queue.
    [int]$MaxIterations = 14,

    # Tickets emitted per wave. Small on purpose: a 96-ticket frontier makes the prompt's
    # priority ordering meaningless, and the queue's whole virtue is that it re-derives as
    # rows land, which a bulk emission would freeze in amber.
    [int]$WaveSize = 8,

    # emit_tickets.py's ordering. `silent` first is the campaign plan's pilot ordering:
    # rows the reference saw move nothing are the cheapest evidence to discharge.
    [ValidateSet('rows', 'small', 'silent')]
    [string]$Order = 'silent',

    [int]$MaxWaves = 12,

    [ValidateSet('claude-opus-5', 'claude-sonnet-5', 'claude-fable-5', 'opus', 'sonnet', 'fable', 'haiku')]
    [string]$Model = 'claude-opus-5',
    [ValidateSet('low', 'medium', 'high', 'xhigh', 'max')]
    [string]$Effort = 'high',

    # Passed through to ralph.ps1: commit a limit-interrupted iteration's leftovers as a WIP
    # on its ticket branch instead of stashing them. Off by default; see wip_rescue.ps1.
    [switch]$RescueLimitedWork,

    [switch]$DryRun,
    [string]$Repo = 'aseeber/PyFiji'
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $root
$ralph = Join-Path $root '.claude\ralph'
$venvPython = Join-Path $root '.venv\Scripts\python.exe'

function Write-Banner {
    param([string]$Text)
    Write-Host ""
    Write-Host ('=' * 78) -ForegroundColor Cyan
    Write-Host "  $Text" -ForegroundColor Cyan
    Write-Host ('=' * 78) -ForegroundColor Cyan
}

filter ConvertTo-NativeLine {
    # ralph.ps1's filter of the same name, for the same reason: under `2>&1` a stderr line is an
    # ErrorRecord, and `Out-String` renders it as a five-line error block -- whose last line is
    # what Get-BacklogCount would have read as the count. TargetObject is the line as written.
    if ($_ -is [System.Management.Automation.ErrorRecord]) { "$($_.TargetObject)" } else { "$_" }
}

function Get-BacklogCount {
    # One number off the same derivation everything else reads. ~1 min: pyfiji_rows()
    # builds a real menu bar. Returns -1 rather than throwing, because a campaign that
    # dies on a reading it only uses for the stall detector has inverted its priorities.
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    # One definition of *discharged*, read from the oracle rather than re-spelled here: a
    # wave that transcribes classes and leaves honest `NeedsMechanism` refusals moves this
    # number and not `len(backlog_rows())`, which is what the first version counted (#300).
    $out = @(& $venvPython (Join-Path $ralph 'destination_check.py') --undischarged 2>&1 | ConvertTo-NativeLine)
    $code = $LASTEXITCODE
    $ErrorActionPreference = $prev
    if ($code -ne 0) { return -1 }
    # The last line that IS a count, not the last line. stdout and stderr arrive merged, so a
    # warning written after the count -- Qt has plenty to say while a menu bar is built --
    # would otherwise be "the last line", and the campaign would refuse to start on a reading
    # that had succeeded. Measured in the stub sandbox on 2026-10-22.
    $n = $out | ForEach-Object { $_.Trim() } | Where-Object { $_ -match '^\d+$' } | Select-Object -Last 1
    if ($n) { return [int]$n }
    return -1
}

# --- Campaign preflight: the pull-before-running rule, held here as code. ------------------
# ralph.ps1 is read off disk at launch, so a campaign started after a merge but before a
# pull executes the old loop -- the rule that has cost this harness the most (README.md).
git switch main --quiet
git pull --ff-only --quiet
if ($LASTEXITCODE -ne 0) {
    # Continuing here is exactly the failure this pull exists to prevent: the campaign
    # would run last week's loop against this week's repo. Found live -- the first dry run
    # continued past a failed pull and only the banner said so.
    Write-Host "CAMPAIGN REFUSED: 'git pull --ff-only' failed on main. Fix the tree first." -ForegroundColor Red
    exit 1
}

Write-Banner "Campaign -- budget $MaxIterations iteration(s), waves of $WaveSize ($Order), model=$Model/$Effort"

$backlogStart = Get-BacklogCount
if ($backlogStart -lt 0) {
    Write-Host "Could not derive the backlog count -- fix that before running unattended." -ForegroundColor Red
    exit 1
}
Write-Host "Undischarged rows at campaign start: $backlogStart (rows still somebody's to build; NeedsMechanism refusals are not counted -- #300)." -ForegroundColor Green

$spent = 0
$backlogBefore = $backlogStart
$stopReason = "wave limit ($MaxWaves) reached"

for ($wave = 1; $wave -le $MaxWaves; $wave++) {
    Write-Banner "Wave $wave -- $backlogBefore undischarged rows, $($MaxIterations - $spent) iteration(s) left in the budget"

    # ---- Emit. The emitter is idempotent on the body marker, so a wave interrupted last
    # night resumes rather than duplicates: already-raised tickets are skipped and only the
    # shortfall is created.
    $emitArgs = @((Join-Path $ralph 'emit_tickets.py'), '--limit', $WaveSize, '--order', $Order)
    if (-not $DryRun) { $emitArgs += '--apply' }
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $emitOut = @(& $venvPython @emitArgs 2>&1 | ConvertTo-NativeLine)
    $emitCode = $LASTEXITCODE
    $ErrorActionPreference = $prev
    ($emitOut | Out-String).Trim() -split "`n" | ForEach-Object { Write-Host "  $_" }
    if ($emitCode -ne 0) {
        $stopReason = "the emitter failed (exit $emitCode)"
        break
    }
    $created = @(($emitOut | Out-String) -split "`n" |
        Where-Object { $_ -match 'github\.com/.+/issues/\d+' }).Count

    if ($DryRun) {
        Write-Host "`n(dry run: would emit the wave above, then run ralph. Stopping.)" -ForegroundColor DarkGray
        exit 0
    }

    # ---- Anything takeable? The frontier is the authority, not the emission count: a wave
    # can create nothing (all raised last night) while the frontier still holds yesterday's
    # unfinished tickets, and the converse.
    $frontier = @(& (Join-Path $ralph 'frontier.ps1') -Repo $Repo)
    if ($frontier.Count -eq 0) {
        if ($created -eq 0) {
            $stopReason = "the queue and the frontier are both empty"
            break
        }
        Write-Host "Emitted $created ticket(s) but the frontier shows none -- check labels/blocks." -ForegroundColor Red
        $stopReason = "emitted tickets did not reach the frontier"
        break
    }

    # ---- Run ralph over the wave. +2 iterations of slack: a DESKTOP or RELEASED outcome
    # costs an iteration without landing a ticket, and two spares beat stranding the wave's
    # last ticket for the night. The budget is the hard ceiling.
    $iterations = [Math]::Min($frontier.Count + 2, $MaxIterations - $spent)
    if ($iterations -le 0) {
        $stopReason = "iteration budget spent"
        break
    }
    Write-Host "`nFrontier holds $($frontier.Count) ticket(s); running ralph for up to $iterations iteration(s)." -ForegroundColor Green
    $ralphArgs = @('-Iterations', $iterations, '-Model', $Model, '-Effort', $Effort)
    if ($RescueLimitedWork) { $ralphArgs += '-RescueLimitedWork' }
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $ralph 'ralph.ps1') @ralphArgs
    $ralphExit = $LASTEXITCODE
    $spent += $iterations

    if ($ralphExit -eq 2) {
        $stopReason = "ralph stopped (BLOCKED or consecutive failures) -- read .claude\ralph\logs\ before rerunning"
        break
    }
    if ($ralphExit -eq 3) {
        # Not a stall and not a defect: ralph slept on the usage limit as long as it is
        # allowed to and the limit outlasted it. The backlog is not re-read, because nothing
        # after the limit ran.
        $stopReason = "the Claude usage limit resets past ralph's wait cap (-MaxLimitWaitHours) -- rerun after it resets"
        break
    }
    if ($ralphExit -eq 1) {
        $stopReason = "ralph's preflight refused -- the tree needs a human"
        break
    }
    if ($ralphExit -eq 4) {
        $stopReason = "ralph threw an unhandled error -- its RALPH THREW line above names the file and line; the tree was left as it was"
        break
    }
    if ($ralphExit -ne 0) {
        # A code this loop has no reading for. Carrying on would run the stall detector and the
        # next wave over a tree nobody has looked at, which is how an exit 4 would have been
        # read before it had a branch above.
        $stopReason = "ralph exited $ralphExit, which campaign.ps1 has no reading for -- read the log before rerunning"
        break
    }

    # ---- The stall detector, which is the campaign-level destination oracle: a wave that
    # ends with the backlog not smaller than it began is spending money without moving the
    # project, and the per-ticket gate has already said why on the PRs it left open.
    $backlogAfter = Get-BacklogCount
    if ($backlogAfter -lt 0) {
        $stopReason = "could not re-derive the backlog after wave $wave"
        break
    }
    Write-Host "`nWave $wave done: undischarged rows $backlogBefore -> $backlogAfter." -ForegroundColor Green
    if ($backlogAfter -ge $backlogBefore) {
        $stopReason = "stall: wave $wave discharged nothing (undischarged rows $backlogBefore -> $backlogAfter)"
        break
    }
    $backlogBefore = $backlogAfter

    if ($spent -ge $MaxIterations) {
        $stopReason = "iteration budget spent"
        break
    }
}

$backlogEnd = Get-BacklogCount
Write-Banner "Campaign over -- $stopReason"
Write-Host "  backlog: $backlogStart -> $backlogEnd rows" -ForegroundColor Green
Write-Host "  iterations budgeted for: $spent of $MaxIterations" -ForegroundColor Green
Write-Host "  review queue: gh issue list --repo $Repo --label agent-decides --state closed" -ForegroundColor DarkGray
Write-Host "  open PRs the gate refused: gh pr list --repo $Repo" -ForegroundColor DarkGray
