# The AFK-safe frontier: which tickets one Ralph iteration may take.
#
# Open, labelled ready-for-agent, unassigned, unblocked, and not a HITL type.
#
# Blocking is read off the *list* endpoint and not off issue_dependencies_summary.
# docs/agents/issue-tracker.md records why: the summary is eventually consistent, so a
# freshly wired ticket reads as unblocked and lands on the frontier -- a quiet failure,
# not an error. The list endpoint is the live answer.

[CmdletBinding()]
param(
    [switch]$Json,
    [string]$Repo = 'aseeber/PyFiji'
)

$ErrorActionPreference = 'Stop'

# HITL by definition: these resolve only through live exchange with a human, and an
# agent that answers its own grilling questions has broken the ticket.
$Hitl = @('wayfinder:grilling', 'wayfinder:prototype')

# ...unless the human has said otherwise on that ticket. `agent-decides` is a standing,
# per-ticket delegation: the loop may take the decision, and PROMPT.md section 3 says what
# it owes in exchange -- the alternatives it rejected, and the fact that would overturn it.
#
# It is a label rather than a switch on this script on purpose. A switch is invisible the
# morning after; a label is on the ticket, is in `gh issue list`, and can be taken back one
# ticket at a time. The delegation is a fact about the ticket, not about the run.
$Override = 'agent-decides'

# Not takeable by this loop for other reasons.
$Excluded = @('needs-desktop', 'needs-info', 'wontfix', 'wayfinder:map')

$issues = gh issue list --repo $Repo --state open --label ready-for-agent --limit 200 `
    --json number,title,labels,assignees | ConvertFrom-Json

$eligible = @()

foreach ($issue in $issues) {
    if ($issue.assignees.Count -gt 0) { continue }

    $labels = @($issue.labels | ForEach-Object { $_.name })

    $delegated = $labels -contains $Override

    $skip = $false
    foreach ($bad in $Excluded) {
        if ($labels -contains $bad) { $skip = $true }
    }
    if (-not $delegated) {
        foreach ($bad in $Hitl) {
            if ($labels -contains $bad) { $skip = $true }
        }
    }
    if ($skip) { continue }

    # Counted in PowerShell rather than with `--jq`. PowerShell strips the inner double
    # quotes out of a native command's arguments, so a filter like `select(.state ==
    # "open")` reaches jq as `select(.state == open)` and dies on an undefined function.
    # Fetching the JSON and filtering here has no quoting surface at all.
    $blockers = @()
    try {
        # No `2>$null`: on a native command that redirect turns stderr into a terminating
        # NativeCommandError, which is how a whole batch run died in ralph.ps1. The preference
        # is lowered instead, and the catch below still handles a genuine failure.
        $ErrorActionPreference = 'Continue'
        $raw = & gh api --paginate "repos/$Repo/issues/$($issue.number)/dependencies/blocked_by"
        $ErrorActionPreference = 'Stop'
        if ($raw) { $blockers = @($raw | ConvertFrom-Json) }
    }
    catch {
        # No dependency edges, or the endpoint is unavailable on this repo. Either way
        # there is nothing blocking; a hard failure here would empty the whole frontier.
        $blockers = @()
    }
    $open_blockers = @($blockers | Where-Object { $_.state -eq 'open' }).Count
    if ($open_blockers -gt 0) { continue }

    $eligible += [pscustomobject]@{
        number    = $issue.number
        title     = $issue.title
        labels    = $labels
        delegated = $delegated
    }
}

if ($Json) {
    $eligible | ConvertTo-Json -Depth 5 -Compress
}
else {
    foreach ($e in $eligible) {
        # The marker is not decoration: an iteration that takes a delegated ticket owes a
        # different deliverable, and the reader of this list should be able to see which.
        $mark = if ($e.delegated) { '  [agent-decides]' } else { '' }
        "#$($e.number)  $($e.title)$mark"
    }
}
