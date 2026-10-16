# The usage-limit detector, graded without running a campaign.
#
#   .\.claude\ralph\test_session_limit.ps1                       # the cases below; exit 1 on any failure
#   .\.claude\ralph\test_session_limit.ps1 <iter-*.log> ...      # dry run: what ralph would have done with these logs
#
# tests/test_ralph_session_limit.py runs the first form under pytest, so the merge gate grades
# the detector the way test_destination_check.py grades destination_check.py.
#
# Every limit line below is one a real iteration log holds, byte for byte where it matters:
# the separator is the U+252C U+2556 pair the console's code-page round trip makes of the
# middle dot, built with [char] because this file is kept ASCII (see session_limit.ps1).

[CmdletBinding()]
param(
    # Positional and taking the remaining arguments, so `powershell -File ... a.log b.log`
    # works: -File cannot pass an array any other way.
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$Log
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'session_limit.ps1')

$mangled = [string][char]0x252C + [char]0x2556      # what the logs hold
$dot = [string][char]0x00B7                         # what the CLI printed
$curly = [char]0x2019

function New-Line([string]$sep, [string]$reset) {
    $line = "You've hit your session limit"
    if ($sep) { $line += " $sep" }
    if ($reset) { $line += " resets $reset" }
    return $line
}

# ---- Dry-run mode: read real logs, change nothing.
if ($Log) {
    foreach ($path in $Log) {
        $text = [System.IO.File]::ReadAllText((Resolve-Path $path), [System.Text.Encoding]::UTF8)
        $limit = Get-SessionLimit -Text $text
        if (-not $limit) {
            Write-Host "$path : no usage limit -- ralph would read the sentinels as before"
            continue
        }
        # Measured from when ralph wrote the log -- the moment it would have read it -- so an old
        # log says what the loop would have done THEN, not what it would do with it today.
        $written = [DateTimeOffset](Get-Item -LiteralPath $path).LastWriteTime
        $wait = Get-LimitWait -Limit $limit -Now $written
        Write-Host ("$path : LIMIT -- no strike; at {0:MM-dd HH:mm} would sleep {1} until {2:MM-dd HH:mm} local ({3})" -f
            $written, (Format-LimitDuration $wait.Seconds), $wait.Until.ToLocalTime(), $wait.Note)
    }
    exit 0
}

# ---- The cases.
$script:failures = 0
$script:passes = 0
function Check([string]$name, [bool]$ok, [string]$detail = '') {
    if ($ok) { $script:passes++; return }
    $script:failures++
    Write-Host "FAIL: $name $detail" -ForegroundColor Red
}

$eastern = (Get-LimitTimeZone -Name 'America/New_York').Zone
function At-Eastern([int]$y, [int]$mo, [int]$d, [int]$h, [int]$mi) {
    $wall = New-Object DateTime($y, $mo, $d, $h, $mi, 0, ([DateTimeKind]::Unspecified))
    return New-Object DateTimeOffset($wall, $eastern.GetUtcOffset($wall))
}

Check 'America/New_York resolves to a real zone, not the local fallback' `
    (-not (Get-LimitTimeZone -Name 'America/New_York').Assumed)

# Detection: the shapes the logs actually hold.
$text = (New-Line $mangled '2:50pm (America/New_York)') + "`nClient.listTools() called but server does not advertise tools capability - returning empty list`n"
$l = Get-SessionLimit -Text $text
Check 'mangled separator, trailing MCP line (iter-20261016-115618)' ($null -ne $l)
Check '  reset text' ($l.ResetText -eq '2:50pm') "got '$($l.ResetText)'"
Check '  zone' ($l.TimeZone -eq 'America/New_York') "got '$($l.TimeZone)'"
Check '  14:50' ($l.Hour -eq 14 -and $l.Minute -eq 50) "got $($l.Hour):$($l.Minute)"

$l = Get-SessionLimit -Text (New-Line $dot '2:50pm (America/New_York)')
Check 'unmangled middle dot' ($null -ne $l -and $l.Hour -eq 14)

$l = Get-SessionLimit -Text ("You${curly}ve hit your session limit $dot resets 1pm (America/New_York)")
Check 'curly apostrophe, hour without minutes' ($null -ne $l -and $l.Hour -eq 13 -and $l.Minute -eq 0)

$l = Get-SessionLimit -Text (New-Line $mangled '12:50am (America/New_York)')
Check '12:50am is 00:50' ($l.Hour -eq 0 -and $l.Minute -eq 50) "got $($l.Hour):$($l.Minute)"
$l = Get-SessionLimit -Text (New-Line $mangled '12pm (America/New_York)')
Check '12pm is 12:00' ($l.Hour -eq 12)

$l = Get-SessionLimit -Text "You've hit your usage limit"
Check 'other limit kinds, no reset part' ($null -ne $l -and $null -eq $l.ResetText -and $null -eq $l.Hour)

# The long iteration the limit cut off: work output first, the limit line last.
$long = ((1..400 | ForEach-Object { "line $_ of a long iteration's work" }) -join "`n") + "`n" + (New-Line $mangled '2:50pm (America/New_York)') + "`n"
Check 'long log ending in the limit' ($null -ne (Get-SessionLimit -Text $long))

# What must NOT read as a limit.
Check 'empty log' ($null -eq (Get-SessionLimit -Text ''))
Check 'ordinary no-sentinel log' ($null -eq (Get-SessionLimit -Text "Waiting on check_clauses; will report when it lands.`n"))
$quoted = (New-Line $mangled '2:50pm (America/New_York)') + "`n" + ((1..30 | ForEach-Object { "later work $_" }) -join "`n")
Check 'limit line far above the end is not this run''s ending' ($null -eq (Get-SessionLimit -Text $quoted))
Check 'phrase mid-sentence (an agent quoting the ticket)' `
    ($null -eq (Get-SessionLimit -Text "The ticket says ralph must handle 'You've hit your session limit' lines.`n"))
Check 'a DONE sentinel is not a limit' ($null -eq (Get-SessionLimit -Text "<promise>DONE #563</promise>`n"))

# Resolving the reset against a fixed clock.
$l = Get-SessionLimit -Text (New-Line $mangled '2:50pm (America/New_York)')
$now = At-Eastern 2026 10 16 11 56
$r = Resolve-LimitReset -Limit $l -Now $now
Check '2:50pm read at 11:56 is today' ($r -eq (At-Eastern 2026 10 16 14 50)) "got $r"
Check '  in EDT (-04:00)' ($r.Offset -eq [TimeSpan]::FromHours(-4)) "got $($r.Offset)"

$w = Get-LimitWait -Limit $l -Now $now
Check 'wait is reset + 5 min' ($w.Parsed -and $w.Seconds -eq ((2 * 60 + 59) * 60)) "got $($w.Seconds)s"
Check '  until 14:55' ($w.Until -eq (At-Eastern 2026 10 16 14 55)) "got $($w.Until)"

$l = Get-SessionLimit -Text (New-Line $mangled '12:50am (America/New_York)')
$r = Resolve-LimitReset -Limit $l -Now (At-Eastern 2026 10 13 21 24)
Check '12:50am read at 21:24 is tomorrow (iter-20261013-212402)' ($r -eq (At-Eastern 2026 10 14 0 50)) "got $r"

# A reset that has only just passed is not 24 hours away.
$l = Get-SessionLimit -Text (New-Line $mangled '2:50pm (America/New_York)')
$w = Get-LimitWait -Limit $l -Now (At-Eastern 2026 10 16 14 52)
Check 'reset 2 min ago: wait 3 min, not a day' ($w.Seconds -eq 180) "got $($w.Seconds)s"
$w = Get-LimitWait -Limit $l -Now (At-Eastern 2026 10 16 14 56)
Check 'reset just past the buffer: the minimum wait' ($w.Seconds -eq 120) "got $($w.Seconds)s"
$r = Resolve-LimitReset -Limit $l -Now (At-Eastern 2026 10 16 16 30)
Check 'reset 100 min past: tomorrow' ($r -eq (At-Eastern 2026 10 17 14 50)) "got $r"

# The zone is the zone the line names, not this machine's.
$l = Get-SessionLimit -Text (New-Line $mangled '2:50pm (America/Los_Angeles)')
$r = Resolve-LimitReset -Limit $l -Now (At-Eastern 2026 10 16 11 56)
Check '2:50pm Pacific is 17:50 Eastern' ($r -eq (At-Eastern 2026 10 16 17 50)) "got $r"

# Daylight saving: the offset is the reset's, not today's.
$l = Get-SessionLimit -Text (New-Line $mangled '9am (America/New_York)')
$r = Resolve-LimitReset -Limit $l -Now (At-Eastern 2026 12 1 7 0)
Check 'December is EST (-05:00)' ($r.Offset -eq [TimeSpan]::FromHours(-5)) "got $($r.Offset)"

# The weekly limit names a date (iter-20260922-161902, iter-20261005-204737). It is detected,
# parsed, and too long for the cap -- so ralph stops on it at once rather than sleeping 6 h first.
$l = Get-SessionLimit -Text ("You've hit your weekly limit $mangled resets Sep 23, 11pm (America/New_York)")
$r = Resolve-LimitReset -Limit $l -Now (At-Eastern 2026 9 22 16 19)
Check 'weekly: Sep 23, 11pm' ($r -eq (At-Eastern 2026 9 23 23 0)) "got $r"
$w = Get-LimitWait -Limit $l -Now (At-Eastern 2026 9 22 16 19)
Check '  is past a 6 h cap' (-not (Test-LimitWaitFits -Seconds $w.Seconds -WaitedSeconds 0 -CapSeconds (6 * 3600)))
$w = Get-LimitWait -Limit $l -Now (At-Eastern 2026 10 16 15 0) -FallbackMinutes 30
Check '  read weeks later: the fallback, not a 2-min spin' ((-not $w.Parsed) -and $w.Seconds -eq 1800 -and $w.Note -match 'already past') "got $($w.Seconds)s '$($w.Note)'"
$l = Get-SessionLimit -Text ("You've hit your weekly limit $mangled resets Jan 2, 9am (America/New_York)")
$r = Resolve-LimitReset -Limit $l -Now (At-Eastern 2026 12 30 10 0)
Check '  Jan 2 read on Dec 30 is next year' ($r -eq (At-Eastern 2027 1 2 9 0)) "got $r"

# Unknown zone: still parsed, read as local, and the note says so.
$l = Get-SessionLimit -Text (New-Line $mangled '2:50pm (Mars/Olympus_Mons)')
$w = Get-LimitWait -Limit $l
Check 'unknown zone parses as local' ($w.Parsed -and $w.Note -match 'not known here')

# Unparseable reset: the fallback, flagged.
$l = Get-SessionLimit -Text (New-Line $mangled 'soon (America/New_York)')
$w = Get-LimitWait -Limit $l -FallbackMinutes 30
Check 'unparseable time falls back to 30 min' ((-not $w.Parsed) -and $w.Seconds -eq 1800) "got $($w.Seconds)s"
$l = Get-SessionLimit -Text "You've hit your session limit"
$w = Get-LimitWait -Limit $l -FallbackMinutes 30
Check 'no reset part falls back to 30 min' ((-not $w.Parsed) -and $w.Seconds -eq 1800)

# The cap: consecutive fallbacks stop at 6 h, not before and not never.
$waited = 0; $tries = 0
while (Test-LimitWaitFits -Seconds 1800 -WaitedSeconds $waited -CapSeconds (6 * 3600)) { $waited += 1800; $tries++ }
Check '30-min re-checks: 12 fit in 6 h' ($tries -eq 12) "got $tries"

# The loop scripts still parse -- a syntax error in ralph.ps1 is found here, not at 2 am.
foreach ($name in @('ralph.ps1', 'campaign.ps1', 'session_limit.ps1', 'wip_rescue.ps1', 'test_session_limit.ps1')) {
    $tokens = $null; $errors = $null
    [System.Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot $name), [ref]$tokens, [ref]$errors) | Out-Null
    Check "$name parses" ($errors.Count -eq 0) (($errors | ForEach-Object { $_.ToString() }) -join '; ')
}

# ralph.ps1 must keep the limit check off the strike path, and ahead of it.
$ralphText = [System.IO.File]::ReadAllText((Join-Path $PSScriptRoot 'ralph.ps1'))
$limitAt = $ralphText.IndexOf('if ($limit) {')
$strikeAt = $ralphText.IndexOf("No sentinel found in the agent's output")
Check 'ralph.ps1 reads the limit before counting a no-sentinel strike' ($limitAt -gt 0 -and $limitAt -lt $strikeAt)
Check 'ralph.ps1 dot-sources session_limit.ps1' ($ralphText -match "\. \(Join-Path \`$ralph 'session_limit\.ps1'\)")

# Every .ps1 here must stay ASCII (see session_limit.ps1's header) -- the new ones at least.
foreach ($name in @('session_limit.ps1', 'wip_rescue.ps1', 'test_session_limit.ps1', 'campaign.ps1')) {
    $bytes = [System.IO.File]::ReadAllBytes((Join-Path $PSScriptRoot $name))
    Check "$name is ASCII" (-not ($bytes | Where-Object { $_ -gt 127 } | Select-Object -First 1))
}

Write-Host ("{0} passed, {1} failed" -f $script:passes, $script:failures)
if ($script:failures) { exit 1 }
exit 0
