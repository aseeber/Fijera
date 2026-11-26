# Ralph. One ticket per iteration, serially, in the main checkout.
#
#   .\.claude\ralph\ralph.ps1 -Iterations 1 -DryRun     # compose the prompt, run nothing
#   .\.claude\ralph\ralph.ps1 -Iterations 1             # one iteration, you watch it
#   .\.claude\ralph\ralph.ps1 -Iterations 14            # work the frontier down
#
# Defaults are claude-opus-5 at effort high. Each iteration takes one ticket, opens a PR,
# and -- if the loop's own ratchet run is clean -- merges it and closes the issue. A failed
# iteration costs that ticket and not the run; three failures in a row stop it.
#
# An iteration the Claude usage limit cut off is NOT a failure and costs neither a strike nor
# an iteration: the loop cleans up as for a silent iteration, sleeps until the limit resets,
# and goes again. See session_limit.ps1 and README.md ("When the usage limit hits").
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
# -PermissionMode is yours to choose and is deliberately not widened here.
#
# NB: `-p` is headless, so `acceptEdits` does NOT stop and ask -- there is nobody to ask.
# A command outside settings.ralph.json's allowlist is simply refused, and the agent has to
# work around it or give up. That is a safe default and a lossy one: the iteration still
# costs its full ratchet run before you find out. For genuinely unattended running either
# widen the allowlist to cover what the log shows getting refused, or pass
# `-PermissionMode bypassPermissions` -- everything except what deny_desktop.py refuses.
# That is a real grant against a real machine, so it is a decision to make on purpose
# rather than inherit from a script's default. See README.md.

[CmdletBinding()]
param(
    [int]$Iterations = 1,

    # Pinned to the full name rather than the `opus` alias, deliberately. The alias means
    # "latest opus" and will silently become a different model the day one ships -- which is
    # exactly the kind of unannounced drift the rest of this repo exists to catch. An
    # unattended run that changes model without anybody deciding to is a run whose output
    # nobody can attribute. Pass an alias explicitly if you want the floating behaviour.
    #
    # This backlog is prose-dense and its tickets turn on reading a document closely enough
    # to spot that a number has no oracle, so opus is the default rather than the cheap one.
    [ValidateSet('claude-opus-5', 'claude-sonnet-5', 'claude-fable-5',
                 'opus', 'sonnet', 'fable', 'haiku')]
    [string]$Model = 'claude-opus-5',

    # How hard the agent thinks before acting. The ratchets here are cheap to satisfy and
    # expensive to satisfy *honestly* -- a stub that turns a red signal green passes the same
    # gate a real fix does -- so this is the knob that decides whether an iteration is worth
    # its ~20 minutes of verification. 'high' is the floor worth running unattended.
    [ValidateSet('low', 'medium', 'high', 'xhigh', 'max')]
    [string]$Effort = 'high',

    [string]$PermissionMode = 'acceptEdits',
    [switch]$DryRun,
    [switch]$SkipSlowRatchets,

    # An unattended run should survive one bad ticket and stop for a systemic problem. A
    # single red iteration leaves `main` untouched and its PR open, so continuing is safe;
    # three in a row means something is wrong with the loop, the repo or the model, and
    # grinding through the rest of the backlog would just produce more of it.
    [int]$MaxConsecutiveFailures = 3,

    # How often the loop says what the agent is doing. `-p` emits nothing until it finishes,
    # so without this the console is silent for the whole iteration -- over two hours on the
    # #228 run -- and looks equally like a hang and a completed run.
    [int]$ProgressSeconds = 60,

    # Turn the heartbeat process off entirely, for a console where a second writer is noise.
    [switch]$SkipProgress,

    # The usage limit. An iteration whose log ends "You've hit your session limit ... resets
    # <time> (<zone>)" sleeps until <time> plus the buffer, or for the fallback when no time
    # can be read (the next iteration is then the re-check). Consecutive limited attempts
    # share one cap; a wait that would overrun it stops the run with exit 3 instead -- a
    # weekly limit, or a reset that never comes, is somebody's to look at rather than sleep on.
    [int]$LimitBufferMinutes = 5,
    [int]$LimitFallbackMinutes = 30,
    [int]$MaxLimitWaitHours = 6,

    # Optional. When the limit cuts off an iteration on a ticket branch, commit its leftover
    # tracked edits there as a WIP commit (hooks running), push, and comment on the ticket,
    # instead of stashing them. Off by default; see wip_rescue.ps1.
    [switch]$RescueLimitedWork,

    [string]$Repo = 'aseeber/PyFiji'
)

$ErrorActionPreference = 'Stop'

# EXIT 4: anything that throws out of this script uncaught. Without this an uncaught throw
# exits `powershell -File` with 1, which is preflight's code, and campaign.ps1 reports it as
# "ralph's preflight refused -- the tree needs a human". That is what the 2026-10-18 and -19
# campaigns said about a gate that had died on a pytest stderr line, and the message sent
# whoever read it to the wrong place.
#
# The tree is deliberately left as it is, as on BLOCKED. A throw from an unknown place may
# be from inside Reset-ToMain itself, so cleanup here could destroy the only evidence.
trap {
    $where = "$([IO.Path]::GetFileName($_.InvocationInfo.ScriptName)):$($_.InvocationInfo.ScriptLineNumber)"
    $branchNow = '?'
    try { $branchNow = (git rev-parse --abbrev-ref HEAD | Out-String).Trim() } catch { }
    Write-Host ""
    Write-Host "RALPH THREW, uncaught: $($_.Exception.Message) ($where)" -ForegroundColor Red
    Write-Host "Tree left as-is on '$branchNow' for inspection. Exit 4: not preflight, not a strike count." -ForegroundColor Red
    exit 4
}

$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $root

# Give the loop the shell environment this repo's tools were written against.
#
# `tools/menu_census.py` and `tools/sampled_cells.py` shell out to `grep`, which lives in
# Git's `usr\bin` and is NOT on PATH in PowerShell or cmd. Run from Git Bash they pass; run
# the way this loop runs them they throw `FileNotFoundError: [WinError 2]`, and the damage is
# not the two tools -- it is 25 test failures in files the iteration never touched, which the
# merge gate then reports as the agent's work. The first real run lost a good ticket that way.
#
# The baseline in known-red.txt has the same requirement and it is the sharper lesson: a
# recorded set of expected failures is only true of the environment it was measured in. That
# one was taken from Git Bash while the loop runs from PowerShell, so it described a machine
# nobody was using.
# APPENDED, not prepended, and that is the whole care in this block. Git's `usr\bin` also
# carries GNU `find.exe` and `sort.exe`, which would shadow the Windows built-ins of the same
# name if it went first. Nothing in `tools/` shells out to either -- the whole set is `git`,
# `grep`, `taskkill`, `tasklist` -- but shadowing a system command to reach one missing one is
# a trade with no upside: appending finds `grep` (nothing else on PATH provides it) and
# displaces nothing.
$gitUsrBin = 'C:\Program Files\Git\usr\bin'
if ((Test-Path $gitUsrBin) -and (($env:PATH -split ';') -notcontains $gitUsrBin)) {
    $env:PATH = "$env:PATH;$gitUsrBin"
}

$ralph = Join-Path $root '.claude\ralph'
. (Join-Path $ralph 'session_limit.ps1')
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
    #
    # Asked with `git diff HEAD --numstat` and NOT with `git status`, which is the repo's own
    # standing rule (CLAUDE.md, and PROMPT.md section 6 tells the agent the same thing) held
    # here after it cost a run. `git status` reports a file whose *stat metadata* moved even
    # when its bytes did not, and `docs/wayfinder/import-menu.tsv` is read and rewritten by
    # the import instruments on almost every iteration. It came back ` M` with its worktree
    # bytes hashing to its blob exactly -- `git diff HEAD` empty, `git hash-object` equal --
    # and stopped iteration 9 of 12 over a change that did not exist.
    #
    # numstat compares content, so a file touched-but-unchanged is silent and a real edit
    # still prints its line counts. The failure this gate exists to prevent is unaffected.
    $dirty = git diff HEAD --numstat
    if ($dirty) {
        Write-Host "PREFLIGHT FAILED: working tree has uncommitted tracked changes:" -ForegroundColor Red
        $dirty | ForEach-Object { Write-Host "  $_" -ForegroundColor Red }
        Write-Host "Commit, stash, or land them before starting Ralph." -ForegroundColor Red
        Write-Host "(These are content differences. A file that only reads as touched --" -ForegroundColor DarkGray
        Write-Host " ' M' in git status with no numstat line -- will not appear here.)" -ForegroundColor DarkGray
        return $false
    }

    $branch = (git rev-parse --abbrev-ref HEAD).Trim()
    if ($branch -ne 'main') {
        Write-Host "PREFLIGHT FAILED: on branch '$branch', not 'main'." -ForegroundColor Red
        Write-Host "Ralph branches from main each iteration. Switch first." -ForegroundColor Red
        return $false
    }

    # The tools this repo ships assume a Unix `grep` on PATH. Without it two of them throw and
    # the merge gate reports 25 failures against an iteration that never touched their files.
    # Checked here so the run refuses in one line rather than after a ten-minute suite.
    foreach ($needed in @('grep')) {
        if (-not (Get-Command $needed -ErrorAction SilentlyContinue)) {
            Write-Host "PREFLIGHT FAILED: '$needed' is not on PATH." -ForegroundColor Red
            Write-Host "menu_census and sampled_cells shell out to it and will throw." -ForegroundColor Red
            Write-Host "Install Git for Windows, or add its usr\bin to PATH." -ForegroundColor Red
            return $false
        }
    }

    git fetch --quiet origin
    # Through Invoke-Native and not `2>$null`, which made a non-fast-forward main fatal.
    Invoke-Native -Exe 'git' -Arguments @('merge', '--ff-only', 'origin/main', '--quiet') | Out-Null

    # A stale lock is a message, not a wait -- fiji_locks' own prescription. If one is
    # held, something is measuring and this loop must not add to the traffic.
    # Through Invoke-VenvPython, because a warning that can speak on stderr must not be fatal.
    $locks = Invoke-VenvPython -PyArgs @('tools\fiji_locks.py', '--check')
    if ($locks.Exit -ne 0) {
        Write-Host "PREFLIGHT WARNING: fiji_locks --check is red:" -ForegroundColor Yellow
        $locks.Lines | ForEach-Object { Write-Host "  $_" -ForegroundColor Yellow }
    }

    return $true
}

filter ConvertTo-NativeLine {
    # One captured line of a native command, as the text the command wrote. Under `2>&1` each
    # stderr line arrives as an ErrorRecord, and `Out-String` renders that as PowerShell's
    # five-line error block (`gh.cmd : ...`, `At ...ralph.ps1:229 char:16`, `+ CategoryInfo`)
    # -- which is what the gate's console showed for every `gh pr merge`. TargetObject is the
    # raw line; "$_" would turn an EMPTY stderr line into "System.Management.Automation.RemoteException".
    if ($_ -is [System.Management.Automation.ErrorRecord]) { "$($_.TargetObject)" } else { "$_" }
}

function Invoke-Native {
    # Every native call here that redirects stderr goes through this, and nothing else needs to.
    #
    # Measured on 2026-10-22 under 'Stop', both from a console and down the campaign's own chain
    # (Git Bash -> campaign-like script with its output in a file -> `powershell -File`): a call
    # that writes to stderr THROWS when its stream 2 is redirected -- `2>&1` and `2>$null` alike
    # -- and survives bare, as `$x = native`, and as `native | Out-Null`. So the hazard is
    # exactly the set of `2>` redirects, and `2>$null` is the trap rather than the cure: it is
    # what turns a line nobody wanted to read into a terminating NativeCommandError.
    #
    # The arguments are an explicit array rather than ValueFromRemainingArguments, because
    # `-m`, `-q` and `-rf` would be read as this function's own parameters.
    param([string]$Exe, [string[]]$Arguments)

    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $lines = @(& $Exe @Arguments 2>&1 | ConvertTo-NativeLine)
        return [pscustomobject]@{
            Ok    = ($LASTEXITCODE -eq 0)
            Exit  = $LASTEXITCODE
            Lines = $lines
            Text  = ($lines -join "`n").Trim()
        }
    }
    finally { $ErrorActionPreference = $prev }
}

function Invoke-Gh {
    # `gh` routinely writes informational lines to **stderr** while exiting 0 -- "is already
    # closed", branch-deletion notices, rate-limit hints -- and a message that is not even a
    # failure used to kill the script.
    #
    # That is not hypothetical and it was not cheap. A five-iteration batch landed #213 --
    # worked, gated green, merged, branch deleted -- and then died on
    # `! Issue #213 ... is already closed`, which `gh` prints because the PR body's
    # `Resolves #213` had already closed it. Four iterations lost to a line of prose.
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$GhArgs)

    Invoke-Native -Exe 'gh' -Arguments $GhArgs
}

function Invoke-VenvPython {
    # The gate's python calls, for the same reason as Invoke-Gh, and it cost two campaigns
    # before anybody looked. pytest's built-in faulthandler prints "Windows fatal exception:
    # code 0x8001010d" and a thread dump to **stderr** whenever a COM call raises
    # RPC_E_CANTCALLOUT_ININPUTSYNCCALL during the Qt/clipboard tests -- a handled exception,
    # after which the run continues and completes. Captured with `2>&1` under 'Stop', that first
    # line was terminating: the gate died at ~5% of the suite on 2026-10-18 and 2026-10-19, the
    # uncaught throw exited ralph with 1, and campaign.ps1 reported it as "ralph's preflight
    # refused" because 1 is preflight's code.
    param([string[]]$PyArgs)

    Invoke-Native -Exe '.venv\Scripts\python.exe' -Arguments $PyArgs
}

function Release-Claim {
    # A failed iteration must hand its ticket back, or the ticket is stranded: assigned, no PR,
    # and therefore invisible to the frontier query for good. #225 sat that way after its agent
    # ended a turn waiting on the slow ratchets -- open, claimed, and unreachable by every
    # subsequent iteration, with its work in a stash nobody was looking for.
    #
    # The number comes from the branch, because a failed iteration has no sentinel to read it
    # from. The convention is `aseeber/<slug>-<issue>`.
    param([string]$Branch)

    if ($Branch -notmatch '-(\d+)$') {
        Write-Host "  no ticket number in branch '$Branch' -- claim not released" -ForegroundColor Yellow
        return
    }
    $ticket = $matches[1]
    Invoke-Gh issue edit $ticket --repo $Repo --remove-assignee '@me' | Out-Null
    Write-Host "  released the claim on #$ticket so the frontier can offer it again" -ForegroundColor Yellow
}

function Reset-ToMain {
    # Put the tree back where the next iteration's preflight expects it.
    #
    # Without this, an unattended run dies on its second ticket rather than its last: an
    # iteration that ends in DESKTOP or RELEASED has usually already branched, and may have
    # left edits behind, so the next preflight refuses on "not on main" or "tree is dirty"
    # and the whole run stops with thirteen tickets still takeable.
    #
    # Leftover tracked edits are **stashed, not discarded**. A `reset --hard` here would be
    # the loop quietly destroying work nobody reviewed; a stash is recoverable from
    # `git stash list` and costs nothing. Deliberately no `-u`: untracked files stay put,
    # because `hel1.tif` and the smFRET jar live untracked at the repo root on purpose and a
    # stash that swept them up would be the same mistake as `git add -A`.
    param([string]$Why = 'iteration ended')

    $dirty = git status --porcelain --untracked-files=no
    if ($dirty) {
        $label = "ralph: $Why"
        git stash push -m $label --quiet
        Write-Host "  stashed leftover tracked edits as '$label' (git stash list to recover)" -ForegroundColor Yellow
    }

    $branch = (git rev-parse --abbrev-ref HEAD).Trim()
    if ($branch -ne 'main') {
        git switch main --quiet
        Write-Host "  back on main (left branch '$branch' in place)" -ForegroundColor DarkGray
    }
    # Through Invoke-Native and not `2>$null`: a pull that refuses must not turn the cleanup
    # after a failed iteration into the end of the run.
    Invoke-Native -Exe 'git' -Arguments @('pull', '--ff-only', '--quiet') | Out-Null
}

function Invoke-Ratchets {
    # The merge gate, and it lives here rather than in the prompt on purpose.
    #
    # CI exists (.github/workflows/ci.yml) but is not a required check: this private repo has no
    # branch protection, so `gh pr merge --auto` still gates on nothing and lands the branch the
    # moment it is asked to. "Auto-merge when green" would therefore mean "merge when the agent
    # says so", which is the agent grading its own work. If branch protection with required
    # checks is turned on, auto-merge will also wait for CI -- pause the loop before that change.
    # Re-running the four ratchets here is the only reading of "green" that is not the
    # agent's own opinion.
    #
    # They ask different questions and none subsumes another, which is why all four run:
    # check_sweep asks whether every --check runs and is what its tool declared;
    # check_clauses asks whether a test can tell each clause from being deleted;
    # redaction_sweep greps every tracked file for absolute user paths and account names.
    param([switch]$SkipSlow)

    $failed = @()

    # pytest is not a plain exit-code check, because seven tests are red on a clean main --
    # #201's, waiting on a desktop-lock re-drive this loop is forbidden to do. A zero-failures
    # gate would refuse every merge forever; dropping pytest would discard the ratchet that
    # catches the most. So the question is whether anything *changed* against the recorded
    # baseline, in both directions: a new failure blocks, and a baselined test that starts
    # passing is a stale baseline and also blocks. See known-red.txt.
    if ($SkipSlow) {
        Write-Host "  pytest: SKIPPED (-SkipSlowRatchets)" -ForegroundColor DarkYellow
    }
    else {
        Write-Host "  pytest (5,499 tests, ~10 min) ..." -NoNewline -ForegroundColor DarkGray
        $pytest = Invoke-VenvPython -PyArgs @('-m', 'pytest', '-q', '-rf')
        $nowRed = @($pytest.Lines | Select-String -Pattern '^FAILED (\S+)' |
            ForEach-Object { $_.Matches[0].Groups[1].Value })
        $baseline = @(Get-Content (Join-Path $PSScriptRoot 'known-red.txt') |
            Where-Object { $_.Trim() -and -not $_.TrimStart().StartsWith('#') } |
            ForEach-Object { $_.Trim() })

        $new = @($nowRed | Where-Object { $baseline -notcontains $_ })
        $fixed = @($baseline | Where-Object { $nowRed -notcontains $_ })

        # Tolerating stderr is only safe beside this. pytest exits 0 (all passed) or 1 (some
        # failed) on a run that finished; anything else -- interrupted, internal error, no tests
        # collected, a real crash -- printed no trustworthy FAILED list, and an empty list
        # against an empty baseline would read as green.
        if ($pytest.Exit -ne 0 -and $pytest.Exit -ne 1) {
            Write-Host " RED (pytest did not finish: exit $($pytest.Exit))" -ForegroundColor Red
            $pytest.Lines | Select-Object -Last 15 | ForEach-Object { Write-Host "    $_" -ForegroundColor Red }
            $failed += 'pytest'
        }
        elseif ($new.Count -eq 0 -and $fixed.Count -eq 0) {
            Write-Host " green ($($nowRed.Count) known-red, unchanged)" -ForegroundColor Green
        }
        else {
            Write-Host " RED" -ForegroundColor Red
            foreach ($t in $new) { Write-Host "    NEW FAILURE: $t" -ForegroundColor Red }
            foreach ($t in $fixed) {
                Write-Host "    NOW PASSING (baseline is stale, clear it): $t" -ForegroundColor Yellow
            }
            $failed += 'pytest'
        }
    }

    $ratchets = @(
        @{ name = 'check_sweep';     args = @('tools/check_sweep.py', '--check'); slow = $false },
        @{ name = 'check_clauses';   args = @('tools/check_clauses.py', '--check'); slow = $true },
        @{ name = 'redaction_sweep'; args = @('tools/redaction_sweep.py', '--check'); slow = $false }
    )

    # NB: $failed was initialised above the pytest block and may already hold 'pytest'.
    # Re-initialising it here would silently discard that.
    foreach ($r in $ratchets) {
        if ($SkipSlow -and $r.slow) {
            Write-Host "  $($r.name): SKIPPED (-SkipSlowRatchets)" -ForegroundColor DarkYellow
            continue
        }
        Write-Host "  $($r.name) ..." -NoNewline -ForegroundColor DarkGray
        $run = Invoke-VenvPython -PyArgs $r.args
        if ($run.Exit -eq 0) {
            Write-Host " green" -ForegroundColor Green
        }
        else {
            Write-Host " RED (exit $($run.Exit))" -ForegroundColor Red
            $run.Lines | Select-Object -Last 15 | ForEach-Object { Write-Host "    $_" -ForegroundColor Red }
            $failed += $r.name
        }
    }
    return , $failed
}

function Wait-ForLimitReset {
    # Sleep in chunks and say so, for the same reason watch.ps1 exists: a console silent for
    # three hours looks equally like a hang and a finished run. The deadline is wall-clock, so
    # a machine that slept through part of the wait does not sleep the whole of it again.
    param([int]$Seconds, [DateTimeOffset]$Until)

    $deadline = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $deadline) {
        $left = [int][Math]::Ceiling(($deadline - (Get-Date)).TotalSeconds)
        Start-Sleep -Seconds ([Math]::Max(1, [Math]::Min(900, $left)))
        if ((Get-Date) -lt $deadline) {
            $left = [int][Math]::Ceiling(($deadline - (Get-Date)).TotalSeconds)
            Write-Host ("  [usage limit] still waiting -- {0} left, resuming at {1:HH:mm}" -f
                (Format-LimitDuration $left), $Until.ToLocalTime()) -ForegroundColor DarkGray
        }
    }
}

Write-Banner "Ralph -- $Iterations iteration(s), model=$Model, effort=$Effort, permissions=$PermissionMode"

$merged = 0
$consecutiveFailures = 0

# Seconds slept on the usage limit since the last iteration that was NOT limited. One cap
# across consecutive limited attempts, so an unreadable reset re-checked every half hour
# still stops at -MaxLimitWaitHours rather than forever.
$limitWaited = 0
$limitAttempts = 0

for ($i = 1; $i -le $Iterations; $i++) {

    Write-Banner "Iteration $i of $Iterations   (landed: $merged, consecutive failures: $consecutiveFailures)"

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

    # Run the agent in a background job so this thread can say what is happening.
    #
    # `-p` is print mode: it emits nothing until it is completely done, and `Tee-Object`
    # creates its file only when the first object flows -- so the old shape printed one line
    # and then went silent for over two hours, with no log at the path it had just named. It
    # looked hung and it looked finished, and it was neither. `Tee-Object` also has no
    # `-Encoding` in Windows PowerShell 5.1 and defaults to UTF-16LE, which is why the logs
    # it wrote could not be grepped.
    $settings = Join-Path $ralph 'settings.ralph.json'
    if (-not (Get-Command claude -ErrorAction SilentlyContinue)) {
        Write-Host "Cannot find the claude CLI on PATH." -ForegroundColor Red
        Write-Host "Install it with: npm install -g @anthropic-ai/claude-code" -ForegroundColor Red
        exit 2
    }

    # THE AGENT RUNS IN THIS THREAD, PLAINLY, AND THAT IS A DECISION WITH A HISTORY.
    #
    # #252 moved it into a `Start-Job` so the main thread could print a heartbeat. Both batch
    # runs after that failed inside two minutes with the agent reporting that the repo was not
    # there -- once in `C:\Users\Andrew\Documents`, once with `gh` refused at the permission
    # layer as well. #253 added `Set-Location`, `--add-dir` and a guard, and it happened again.
    #
    # Every mechanism I could measure came back correct: a job runspace with `Set-Location`
    # reports the right `$PWD`, the right `[Environment]::CurrentDirectory`, and a child `.cmd`
    # that prints the right `%CD%`; `-ArgumentList` delivers all eleven arguments intact. The
    # guard was worthless -- it tested an ABSOLUTE path, which resolves from anywhere.
    #
    # So the job changed the agent's environment in some way this harness cannot observe, and
    # the honest response to a mechanism whose failure cannot be explained is not another patch
    # on top of it. The direct pipeline landed #235 and #228 without trouble. It is what runs.
    # The *watcher* is what moved off the main thread instead -- see watch.ps1.
    $started = Get-Date
    $watcher = $null
    if (-not $SkipProgress) {
        $watcher = Start-Process powershell -NoNewWindow -PassThru -ArgumentList @(
            '-NoProfile', '-ExecutionPolicy', 'Bypass',
            '-File', (Join-Path $ralph 'watch.ps1'),
            '-IntervalSeconds', $ProgressSeconds,
            '-Started', $started.ToString('o')
        )
    }

    # Invoked exactly as the runs that worked invoked it: the bare name, resolved by PowerShell,
    # with the flags written out. #252 changed TWO things at once -- the background job *and*
    # `claude.cmd` in place of the bare name -- and the failure could be either, so both go back.
    # `--add-dir` is the one addition, and it only widens what the agent may reach.
    #
    # The invocation is unchanged; the preference around it is not. That `2>&1` ran under
    # 'Stop', so the first line `claude` wrote to stderr would have thrown out of this pipeline
    # mid-iteration, with the agent's edits uncommitted -- the gate's hazard (Invoke-Native),
    # one call earlier and much more expensive. Nothing has tripped it yet.
    $eapAgent = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $output = Get-Content $promptFile -Raw -Encoding utf8 |
            claude -p --model $Model --effort $Effort `
                --permission-mode $PermissionMode --settings $settings `
                --add-dir $root 2>&1
    }
    finally {
        $ErrorActionPreference = $eapAgent
        # `finally`, because a Ctrl+C during a two-hour iteration would otherwise leave a
        # heartbeat process printing into a console nobody is driving any more.
        if ($watcher -and -not $watcher.HasExited) { $watcher.Kill() }
    }

    # Strings first, so a stderr line reaches the log as the agent wrote it and not as an error block.
    $text = (@($output | ConvertTo-NativeLine) | Out-String)
    Write-Utf8NoBom -Path $log -Text $text
    Write-Host ("  agent finished in {0:hh\:mm\:ss}" -f ((Get-Date) - $started)) -ForegroundColor DarkGray

    # Read here, acted on only in the no-sentinel branch below: a sentinel always wins.
    $limit = Get-SessionLimit -Text $text
    if (-not $limit) {
        $limitWaited = 0
        $limitAttempts = 0
    }

    if ($text -match '<promise>COMPLETE</promise>') {
        Write-Banner "Frontier empty after $i iteration(s) -- $merged ticket(s) landed and closed."
        exit 0
    }
    if ($text -match '<promise>BLOCKED</promise>') {
        # The one sentinel that stops the run rather than costing a ticket, and the tree is
        # deliberately left as the agent left it: BLOCKED means "come and look", and resetting
        # to main would destroy the evidence somebody is being asked to read.
        Write-Host "BLOCKED: a human needs to look. See $log" -ForegroundColor Red
        Write-Host "Tree left as-is for inspection -- $merged ticket(s) landed before this." -ForegroundColor Red
        Write-Host "Run 'git status' and 'git stash list' before rerunning." -ForegroundColor Red
        exit 2
    }
    if ($text -match '<promise>DESKTOP</promise>') {
        Write-Host "Ticket needed the screen; released and labelled needs-desktop. Continuing." -ForegroundColor Yellow
        Reset-ToMain -Why "desktop refusal, iteration $i"
        continue
    }
    if ($text -match '<promise>RELEASED</promise>') {
        Write-Host "Ticket released unfinished. Continuing." -ForegroundColor Yellow
        Reset-ToMain -Why "released, iteration $i"
        continue
    }
    if ($text -match '<promise>DONE(?:\s*#(\d+))?\s*</promise>') {
        Write-Host "Ticket resolved. Verifying before merge -- the agent does not merge itself." -ForegroundColor Green

        $branch = (git rev-parse --abbrev-ref HEAD).Trim()

        # The ticket number, for closing the issue once the merge lands. The sentinel is the
        # stated source; the branch's trailing number is the fallback, because the naming
        # convention is aseeber/<slug>-<issue>.
        $ticket = $matches[1]
        if (-not $ticket -and $branch -match '-(\d+)$') { $ticket = $matches[1] }
        if ($branch -eq 'main') {
            Write-Host "Agent reported DONE but left the tree on main -- no branch to merge." -ForegroundColor Red
            $consecutiveFailures++
            Reset-ToMain -Why "DONE with no branch, iteration $i"
            if ($consecutiveFailures -ge $MaxConsecutiveFailures) { break }
            continue
        }

        # **Main first, then the gate -- because the gate must grade the tree that will become
        # main, and that is not this branch.** The branch was cut from main at preflight, and an
        # iteration runs for one to three hours; a human merging another PR in that window is
        # ordinary, and it happened three times on 2026-09-05. Without this step the ratchets
        # were paid for on a tree that never landed, `gh pr merge` then refused with *"the merge
        # commit cannot be cleanly created"*, and the refusal was counted as a failure the work
        # had not earned -- three of those stopped a campaign with two iterations unspent.
        #
        # So origin/main is merged INTO the branch here, before anything is graded, and a clean
        # merge is pushed so the PR shows the tree that was actually graded. A conflict is named
        # as one and left for a human: the loop cannot resolve a merge, and it will always be the
        # same three files, because every row landing moves the same pinned counts
        # (`tools/port_barrier.py`, `tests/test_menus.py`, `tests/test_command_registry.py`) by
        # its own delta. The failure is counted because a human must act before the next one
        # can land, which is what the counter is for -- but the message says whose it is.
        git fetch --quiet origin
        $behind = [int]((git rev-list --count "HEAD..origin/main") | Out-String).Trim()
        if ($behind -gt 0) {
            Write-Host "  main moved by $behind commit(s) since this branch was cut -- merging origin/main in before the gate." -ForegroundColor Yellow
            $sync = Invoke-Native -Exe 'git' -Arguments @('merge', '--no-edit', 'origin/main')
            $conflicted = @()
            if (-not $sync.Ok) {
                $conflicted = @(git diff --name-only --diff-filter=U)
                Invoke-Native -Exe 'git' -Arguments @('merge', '--abort') | Out-Null
            }
            else {
                $syncPush = Invoke-Native -Exe 'git' -Arguments @('push', '--quiet', 'origin', $branch)
            }
            if (-not $sync.Ok) {
                Write-Host "CONFLICT with main in: $($conflicted -join ', '). Ralph cannot resolve a merge; the PR stays open for a human." -ForegroundColor Red
                $pr = (Invoke-Gh pr list --repo $Repo --head $branch --json number --jq '.[0].number').Text
                if ($pr) {
                    $note = "Ralph did not grade or merge this: main moved by $behind commit(s) while the iteration ran, " +
                            "and merging origin/main into this branch conflicts in: " + ($conflicted -join ', ') + ". " +
                            "Every row landing moves the same pinned counts, so this is a human merge, not a defect in " +
                            "the work -- resolve as main's value plus this PR's delta and read the pins back off " +
                            "port_barrier --check. See .claude/ralph/ralph.ps1 (the sync-before-gate step)."
                    Invoke-Gh pr comment $pr --repo $Repo --body $note | Out-Null
                    Write-Host "Commented on PR #$pr; it stays open." -ForegroundColor Yellow
                }
                $consecutiveFailures++
                Reset-ToMain -Why "conflict with main, iteration $i"
                if ($consecutiveFailures -ge $MaxConsecutiveFailures) { break }
                continue
            }
            if (-not $syncPush.Ok) {
                Write-Host "  merged origin/main in, but the push failed: $($syncPush.Text)" -ForegroundColor Yellow
                Write-Host "  grading the merged tree anyway; the PR will show the pre-merge branch until the push succeeds." -ForegroundColor Yellow
            }
            else {
                Write-Host "  merged origin/main in and pushed; the gate grades the tree that will become main." -ForegroundColor DarkGray
            }
        }

        # A gate that THROWS is a refusal on this PR, not the end of the run. Uncaught, the throw
        # exits ralph with 1 -- preflight's code -- and leaves the tree on this branch, so
        # campaign.ps1 stops on "the tree needs a human" with the PR uncommented and the
        # campaign's remaining iterations unspent. Caught, it takes the red path's shape: a
        # comment on the PR, a strike, and back to main.
        #
        # The claim is KEPT, as on the red path, and not released: the PR is open, and the
        # frontier filters on assignee alone, so a released ticket would be offered to the next
        # iteration with its finished work still waiting in the PR.
        $gateError = $null
        try {
            $failed = Invoke-Ratchets -SkipSlow:$SkipSlowRatchets
        }
        catch {
            $gateError = "$($_.Exception.Message) " +
                "($([IO.Path]::GetFileName($_.InvocationInfo.ScriptName)):$($_.InvocationInfo.ScriptLineNumber))"
        }
        if ($gateError) {
            Write-Host ""
            Write-Host "GATE THREW: $gateError" -ForegroundColor Red
            Write-Host "The work was not graded. Leaving the PR open for a human." -ForegroundColor Red
            $pr = (Invoke-Gh pr list --repo $Repo --head $branch --json number --jq '.[0].number').Text
            if ($pr) {
                $note = "Ralph did not merge this: the merge gate itself threw before it could grade " +
                        "the branch, so this is a failure of the gate and not a verdict on the work. " +
                        "Re-run the four ratchets by hand before merging. The error:`n`n" + $gateError +
                        "`n`nSee .claude/ralph/ralph.ps1 (Invoke-Ratchets)."
                Invoke-Gh pr comment $pr --repo $Repo --body $note | Out-Null
                Write-Host "Commented on PR #$pr; it stays open." -ForegroundColor Yellow
            }
            $consecutiveFailures++
            Reset-ToMain -Why "gate threw, iteration $i"
            if ($consecutiveFailures -ge $MaxConsecutiveFailures) { break }
            continue
        }
        if ($failed.Count -gt 0) {
            # main is untouched and the PR is open, so this costs one ticket, not the run.
            Write-Host "RED: $($failed -join ', '). Leaving the PR open for a human." -ForegroundColor Red
            $pr = (Invoke-Gh pr list --repo $Repo --head $branch --json number --jq '.[0].number').Text
            if ($pr) {
                $note = "Ralph did not merge this: $($failed -join ', ') red on this branch. " +
                        "CI is not a required check on this repo, so the loop is the gate; see .claude/ralph/README.md."
                Invoke-Gh pr comment $pr --repo $Repo --body $note | Out-Null
                Write-Host "Commented on PR #$pr; it stays open." -ForegroundColor Yellow
            }
            $consecutiveFailures++
            Reset-ToMain -Why "red ratchets, iteration $i"
            if ($consecutiveFailures -ge $MaxConsecutiveFailures) { break }
            continue
        }

        # The destination oracle. Four green ratchets prove the tree is sound; for a
        # generated row ticket they cannot prove the ticket did its job, because no ratchet
        # reads the backlog -- a ticket that lands green and answers nothing is the failure
        # that compounds silently over ninety-six unattended merges. destination_check.py
        # re-derives the backlog and refuses unless every row the ticket owns (written into
        # its body at emission) has left it and is still on the menu. Tickets without the
        # marker exit 0 without deriving anything, so harness tickets pay nothing.
        if ($ticket) {
            Write-Host "  destination check (row tickets only) ..." -ForegroundColor DarkGray
            $dest = Invoke-VenvPython -PyArgs @((Join-Path $ralph 'destination_check.py'), $ticket)
            $dest.Text -split "`n" | ForEach-Object { Write-Host "  $_" -ForegroundColor DarkGray }
            if (-not $dest.Ok) {
                Write-Host "DESTINATION RED: the ratchets are green but not every row this ticket owns is discharged." -ForegroundColor Red
                $pr = (Invoke-Gh pr list --repo $Repo --head $branch --json number --jq '.[0].number').Text
                if ($pr) {
                    $note = "Ralph did not merge this: the four ratchets are green, but the destination " +
                            "check is red -- not every row this ticket owns is discharged (built, ruled, or refusing by a mechanism the survey recognises). " +
                            "Output:`n`n" + $dest.Text +
                            "`n`nSee .claude/ralph/destination_check.py."
                    Invoke-Gh pr comment $pr --repo $Repo --body $note | Out-Null
                    Write-Host "Commented on PR #$pr; it stays open." -ForegroundColor Yellow
                }
                $consecutiveFailures++
                Reset-ToMain -Why "destination red, iteration $i"
                if ($consecutiveFailures -ge $MaxConsecutiveFailures) { break }
                continue
            }
        }

        $pr = (Invoke-Gh pr list --repo $Repo --head $branch --json number --jq '.[0].number').Text
        if (-not $pr) {
            Write-Host "All ratchets green, but no open PR found for '$branch'." -ForegroundColor Red
            $consecutiveFailures++
            Reset-ToMain -Why "no PR for branch, iteration $i"
            if ($consecutiveFailures -ge $MaxConsecutiveFailures) { break }
            continue
        }

        # Off the branch before merging, so `--delete-branch` can remove the local copy --
        # git refuses to delete the branch that is checked out. The ratchets above needed the
        # branch in the tree; the merge itself is a remote operation and does not.
        Write-Host "All ratchets green -- merging PR #$pr." -ForegroundColor Green
        git switch main --quiet
        $merge = Invoke-Gh pr merge $pr --repo $Repo --squash --delete-branch
        Write-Host "  $($merge.Text)" -ForegroundColor DarkGray
        if (-not $merge.Ok) {
            Write-Host "Merge of PR #$pr failed -- it stays open." -ForegroundColor Red
            $consecutiveFailures++
            Reset-ToMain -Why "merge failed, iteration $i"
            if ($consecutiveFailures -ge $MaxConsecutiveFailures) { break }
            continue
        }

        # Only now is the work actually in main, so only now is the ticket resolved.
        if ($ticket) {
            # A PR body opening with `Resolves #<n>` means GitHub already closed it on merge,
            # so this is a fallback and must not claim credit it has not earned -- read the
            # state back rather than announcing an outcome.
            # None of these three is allowed to end the run. The issue is very often closed
            # already -- a PR body opening with `Resolves #<n>` closes it on merge -- and `gh`
            # says so on stderr, which used to be fatal.
            Invoke-Gh issue close $ticket --repo $Repo --comment "Landed in PR #$pr." | Out-Null
            Invoke-Gh issue edit $ticket --repo $Repo --remove-assignee '@me' | Out-Null
            $state = (Invoke-Gh issue view $ticket --repo $Repo --json state --jq '.state').Text
            Write-Host "Issue #$ticket is $state, claim released." -ForegroundColor Green
        }
        else {
            Write-Host "Merged, but no ticket number in the sentinel or branch name -- issue left open." -ForegroundColor Yellow
        }

        $merged++
        $consecutiveFailures = 0
        git pull --ff-only --quiet
        continue
    }

    if ($limit) {
        # THE USAGE LIMIT, WHICH IS A CLOCK AND NOT A FAILURE. Three campaigns this week
        # (2026-10-12, -13, -16) ended the same way: one long iteration cut off by the limit,
        # two more dead in two seconds each on the same line, and "3 consecutive failures"
        # from a loop with nothing wrong in it. So: the same cleanup a silent iteration gets,
        # then a sleep until the reset, then this iteration's number again -- no strike, and
        # no iteration spent, because nothing was attempted that the next try will not redo.
        $limitAttempts++
        Write-Host "Usage limit hit -- not a failed iteration, no strike. The log says:" -ForegroundColor Yellow
        Write-Host "  $($limit.Line)" -ForegroundColor Yellow

        $limitedBranch = (git rev-parse --abbrev-ref HEAD).Trim()
        if ($limitedBranch -ne 'main') {
            if ($RescueLimitedWork) {
                # Optional, so it may fail but must never end the run: whatever it leaves
                # uncommitted, Reset-ToMain stashes exactly as it would have without it.
                try {
                    $rescue = & (Join-Path $ralph 'wip_rescue.ps1') -Branch $limitedBranch -Repo $Repo -InPlace `
                        -Since $started -Why "iteration $i cut off by the Claude usage limit"
                    Write-Host "  WIP rescue: $($rescue.Message)" -ForegroundColor Yellow
                }
                catch {
                    Write-Host "  WIP rescue threw ($($_.Exception.Message)); falling back to the stash." -ForegroundColor Yellow
                }
            }
            Release-Claim -Branch $limitedBranch
        }
        Reset-ToMain -Why "usage limit, iteration $i"

        $wait = Get-LimitWait -Limit $limit -BufferMinutes $LimitBufferMinutes `
            -FallbackMinutes $LimitFallbackMinutes
        $capSeconds = $MaxLimitWaitHours * 3600
        if (-not (Test-LimitWaitFits -Seconds $wait.Seconds -WaitedSeconds $limitWaited -CapSeconds $capSeconds)) {
            Write-Banner "Ralph STOPPED on the usage limit -- its reset is past the $MaxLimitWaitHours h wait cap. $merged ticket(s) landed."
            Write-Host ("  already waited {0} over {1} limited attempt(s); the next wait would be {2} ({3})." -f
                (Format-LimitDuration $limitWaited), $limitAttempts, (Format-LimitDuration $wait.Seconds), $wait.Note) -ForegroundColor Red
            Write-Host "  This is not a strike and not a defect in the work: rerun once the limit has reset." -ForegroundColor Red
            exit 3
        }

        Write-Host ("Waiting for the usage limit to reset: {0}. Sleeping {1}, until {2:yyyy-MM-dd HH:mm} local, then retrying iteration {3}." -f
            $wait.Note, (Format-LimitDuration $wait.Seconds), $wait.Until.ToLocalTime(), $i) -ForegroundColor Yellow
        Wait-ForLimitReset -Seconds $wait.Seconds -Until $wait.Until
        $limitWaited += $wait.Seconds
        $i--
        continue
    }

    Write-Host "No sentinel found in the agent's output. Treating as a failed iteration." -ForegroundColor Red
    Write-Host "See $log -- the usual cause is a turn that ended waiting on the slow ratchets." -ForegroundColor Red
    $failedBranch = (git rev-parse --abbrev-ref HEAD).Trim()
    if ($failedBranch -ne 'main') { Release-Claim -Branch $failedBranch }
    $consecutiveFailures++
    Reset-ToMain -Why "no sentinel, iteration $i"
    if ($consecutiveFailures -ge $MaxConsecutiveFailures) { break }
}

if ($consecutiveFailures -ge $MaxConsecutiveFailures) {
    Write-Banner "Ralph STOPPED after $consecutiveFailures consecutive failures -- $merged ticket(s) landed."
    Write-Host "Something systemic is wrong. Read the last logs in .claude\ralph\logs\ before rerunning." -ForegroundColor Red
    exit 2
}

Write-Banner "Ralph finished -- $merged ticket(s) landed and closed."
