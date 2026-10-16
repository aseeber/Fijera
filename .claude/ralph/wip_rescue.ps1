# Save an interrupted iteration's work as a WIP commit on its ticket branch, push it, and say
# so on the ticket -- so the next agent resumes from it instead of starting over.
#
# OPTIONAL, AND OFF BY DEFAULT. ralph.ps1 calls this (with -InPlace) only under
# -RescueLimitedWork, and only for an iteration the usage limit cut off; without the switch
# the loop stashes leftover edits exactly as it always has. Run by hand, it is the manual
# recovery for a stash a cut-off iteration has already left behind:
#
#   .\.claude\ralph\wip_rescue.ps1 -Branch aseeber/some-slug-123 -Stash <stash sha> -DryRun
#   .\.claude\ralph\wip_rescue.ps1 -Branch aseeber/some-slug-123 -Stash <stash sha>
#
# which switches to the branch, APPLIES the stash (never pops it -- the stash stack is shared
# with every worktree), commits, pushes, comments, and returns to main.
#
# Called with `&`, never dot-sourced: its parameters are named like ralph's own ($Repo,
# $DryRun), and a dot-source would overwrite them in the caller's scope.
#
# What it will not do, each for the reason the rest of the loop gives:
#   - `--no-verify`. The commit runs the repo's hooks; a WIP the size ratchet refuses is not
#     committed, and the edits fall back to the loop's stash.
#   - `git add -A` / `git add .`. It stages TRACKED edits (`git add -u`) plus whatever the
#     agent had already staged. A file the agent created and never staged stays untracked on
#     disk and is NAMED in the ticket comment rather than guessed into the commit -- the
#     repo root holds two large untracked fixtures on purpose.
#   - Touch `main`, or any branch not shaped `aseeber/<slug>-<issue>`.

[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Branch,
    [string]$Repo = 'aseeber/PyFiji',
    [string]$Why = 'iteration cut off by the Claude usage limit',

    # Untracked files written after this are the iteration's own, and are listed on the ticket.
    [datetime]$Since = [datetime]::MinValue,

    # Manual mode only: a stash to apply onto $Branch before committing.
    [string]$Stash,

    # ralph's mode: the tree is already on $Branch with the edits in it. No switching, no
    # stash, no return to main (Reset-ToMain does that), and the result is returned as an
    # object rather than printed.
    [switch]$InPlace,

    [switch]$DryRun
)

function Save-Wip {
    $result = [pscustomobject]@{
        Committed = $false; Pushed = $false; Commented = $false
        Sha = $null; Ticket = $null; Untracked = @(); Message = ''
    }
    if ($Branch -notmatch '^aseeber/.+-(\d+)$') {
        $result.Message = "'$Branch' is not a ticket branch (aseeber/<slug>-<issue>); nothing rescued"
        return $result
    }
    $result.Ticket = $matches[1]

    $current = ((git rev-parse --abbrev-ref HEAD) | Out-String).Trim()
    if ($current -ne $Branch) {
        $result.Message = "on '$current', not '$Branch'; nothing rescued"
        return $result
    }

    # Files the iteration created and never staged. Reported, never added.
    $result.Untracked = @(git ls-files --others --exclude-standard 2>$null | Where-Object {
            $_ -and (Test-Path -LiteralPath $_) -and ((Get-Item -LiteralPath $_).LastWriteTime -gt $Since)
        })

    # `2>$null` is safe here and only here: this script runs at 'Continue' (below), where the
    # redirect does not turn git's line-ending warnings into a terminating error.
    $dirty = @(git diff HEAD --numstat 2>$null)
    if ($dirty.Count) {
        if ($DryRun) {
            $result.Message = "DRY RUN: would commit $($dirty.Count) changed file(s) on $Branch, push, and comment on #$($result.Ticket)"
            return $result
        }
        git add -u 2>&1 | Out-Null
        $msg = "WIP #$($result.Ticket): $Why. Not reviewed, not gated -- resume from here, do not merge as is."
        $commitOut = git commit -m $msg 2>&1
        if ($LASTEXITCODE -ne 0) {
            # The index is left as it is, deliberately: `git stash push` saves the index, so
            # anything the agent staged -- new files included -- rides into the loop's stash. A
            # `git reset` here would turn those new files back into untracked ones the stash
            # does not take.
            $result.Message = "commit refused (hooks ran): $(($commitOut | Out-String).Trim())"
            return $result
        }
        $result.Committed = $true
    }

    $ahead = [int](((git rev-list --count "origin/main..HEAD") | Out-String).Trim())
    if ($ahead -eq 0) {
        $result.Message = "no commits on $Branch beyond origin/main; nothing to push"
        return $result
    }
    if ($DryRun) {
        $result.Message = "DRY RUN: would push $ahead commit(s) on $Branch and comment on #$($result.Ticket)"
        return $result
    }
    $result.Sha = ((git rev-parse --short HEAD) | Out-String).Trim()

    $pushOut = git push --quiet -u origin $Branch 2>&1
    if ($LASTEXITCODE -ne 0) {
        $result.Message = "committed $($result.Sha) locally; push failed: $(($pushOut | Out-String).Trim())"
        return $result
    }
    $result.Pushed = $true

    $body = "Ralph: an iteration on this ticket stopped early ($Why). " +
            "Its work is pushed as a WIP commit on ``$Branch`` at ``$($result.Sha)`` -- committed with " +
            "hooks running, but never gated, reviewed or merged.`n`n" +
            "**Resume from it** rather than cutting a new branch: ``git fetch origin`` then " +
            "``git switch $Branch``, read ``git log origin/main..$Branch`` and the diff, and carry on."
    if ($result.Untracked.Count) {
        $body += "`n`nFiles the iteration created but never staged -- left untracked in the main checkout " +
                 "and NOT in the commit:`n`n" + (($result.Untracked | ForEach-Object { "- ``$_``" }) -join "`n")
    }
    $out = & gh issue comment $result.Ticket --repo $Repo --body $body 2>&1
    $result.Commented = ($LASTEXITCODE -eq 0)
    $result.Message = "WIP $($result.Sha) pushed to $Branch" +
        $(if ($result.Commented) { "; commented on #$($result.Ticket)" } else { "; ticket comment failed: $(($out | Out-String).Trim())" })
    return $result
}

# git and gh speak on stderr while succeeding; under 'Stop' that is fatal (see Invoke-Gh in
# ralph.ps1). Nothing in this script relies on a terminating error.
$ErrorActionPreference = 'Continue'

if ($InPlace) {
    return (Save-Wip)
}

# ---- Manual mode.
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $root
if (git diff HEAD --numstat) {
    Write-Host "Refusing: the tree has uncommitted tracked changes. Land or set them aside first." -ForegroundColor Red
    exit 1
}
git switch --quiet $Branch
if ($LASTEXITCODE -ne 0) { exit 1 }
if ($Stash) {
    if ($DryRun) {
        Write-Host "DRY RUN: would apply $Stash on $Branch" -ForegroundColor Yellow
    }
    else {
        git stash apply --index $Stash
        if ($LASTEXITCODE -ne 0) {
            Write-Host "stash apply failed; resolve it by hand. The stash itself is untouched." -ForegroundColor Red
            exit 1
        }
    }
}
$r = Save-Wip
Write-Host $r.Message
if ($DryRun -or $r.Pushed) {
    git switch --quiet main
    if ($r.Pushed -and $Stash) {
        Write-Host "The stash was applied, not dropped. Drop $Stash yourself once you have checked the push." -ForegroundColor DarkGray
    }
    exit 0
}
Write-Host "Left on $Branch so you can see what happened." -ForegroundColor Yellow
exit 1
