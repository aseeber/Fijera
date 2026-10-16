# The usage limit, read off an iteration's log. Dot-sourced by ralph.ps1; graded by
# test_session_limit.ps1, which tests/test_ralph_session_limit.py runs under the merge gate.
#
# When the Claude usage limit is hit, `claude -p` prints one line and exits within seconds:
#
#     You've hit your session limit <middle dot> resets 2:50pm (America/New_York)
#
# and ralph used to read that as an iteration with no sentinel -- a strike. The iteration the
# limit cut off was one strike, and the next two died in two seconds each on the same line, so
# three campaigns (2026-10-12, -13, -16) stopped on "3 consecutive failures" with the loop and
# the backlog both perfectly healthy. A limit is not a failure of the work, the repo or the
# model; it is a clock, and the line says when it runs out.
#
# THE LOG IS NOT THE LINE ABOVE. ralph writes the agent's output as UTF-8 after it has passed
# through a console that decoded it as code page 437, so the middle dot arrives as two box-
# drawing characters (U+252C U+2556 as the log stores it). Nothing here keys on the separator: the
# match is the words before it, and the reset is the words after `resets`.
#
# Kept to ASCII on purpose: Windows PowerShell 5.1 reads a BOM-less script as ANSI, so a
# literal non-ASCII character in a regex here would not be the character it looks like.

# IANA names the CLI prints, to the Windows ids .NET Framework's TimeZoneInfo knows. PowerShell
# 7 on Windows resolves IANA names itself (ICU), and that is tried first; this table is what
# 5.1 -- which is what ralph runs under -- falls back to. A name in neither is read as the
# machine's local zone, and the wait says so.
$script:IanaToWindowsZone = @{
    'America/New_York'    = 'Eastern Standard Time'
    'America/Detroit'     = 'Eastern Standard Time'
    'America/Toronto'     = 'Eastern Standard Time'
    'America/Chicago'     = 'Central Standard Time'
    'America/Denver'      = 'Mountain Standard Time'
    'America/Phoenix'     = 'US Mountain Standard Time'
    'America/Los_Angeles' = 'Pacific Standard Time'
    'America/Anchorage'   = 'Alaskan Standard Time'
    'Pacific/Honolulu'    = 'Hawaiian Standard Time'
    'Europe/London'       = 'GMT Standard Time'
    'Europe/Dublin'       = 'GMT Standard Time'
    'Europe/Paris'        = 'Romance Standard Time'
    'Europe/Berlin'       = 'W. Europe Standard Time'
    'Europe/Amsterdam'    = 'W. Europe Standard Time'
    'Asia/Tokyo'          = 'Tokyo Standard Time'
    'Australia/Sydney'    = 'AUS Eastern Standard Time'
    'UTC'                 = 'UTC'
    'Etc/UTC'             = 'UTC'
    'GMT'                 = 'UTC'
}

$script:MonthNumber = @{
    jan = 1; feb = 2; mar = 3; apr = 4; may = 5; jun = 6
    jul = 7; aug = 8; sep = 9; oct = 10; nov = 11; dec = 12
}

function Get-SessionLimit {
    # $null, or what the limit line says. Only the last $TailLines non-empty lines are read:
    # the CLI prints the limit as the run's last words (a long iteration cut off mid-way ends
    # with it too), and an agent whose final message merely *quotes* the phrase -- a ticket
    # about this very loop, say -- must not read as a limit. The match is also anchored to the
    # start of a line for the same reason.
    param([string]$Text, [int]$TailLines = 10)

    if (-not $Text) { return $null }
    $lines = @($Text -split "`r?`n" | Where-Object { $_.Trim() } | Select-Object -Last $TailLines)

    foreach ($line in $lines) {
        # "You've" with either apostrophe; "session limit" today, and "usage" / "weekly" /
        # a bare "limit" are the same event with a different clock.
        if ($line -notmatch "(?i)^\W{0,4}You\W{1,3}ve hit your (?:\w+ )?limit\b") { continue }

        $limit = [pscustomobject]@{
            Line      = $line.Trim()
            ResetText = $null
            TimeZone  = $null
            Month     = $null
            Day       = $null
            Hour      = $null
            Minute    = $null
        }

        if ($line -match '(?i)\bresets\s+(?<when>.+?)\s*(?:\((?<tz>[^)]+)\))?\s*$') {
            $limit.ResetText = $matches['when'].Trim()
            if ($matches['tz']) { $limit.TimeZone = $matches['tz'].Trim() }

            $timePattern = '(?i)^(?:(?<mon>[a-z]{3,9})\.?\s+(?<day>\d{1,2})(?:st|nd|rd|th)?,?\s+(?:at\s+)?)?' +
                           '(?<h>\d{1,2})(?::(?<m>\d{2}))?\s*(?<ap>a\.?m\.?|p\.?m\.?)$'
            if ($limit.ResetText -match $timePattern) {
                $h = [int]$matches['h']
                $m = if ($matches['m']) { [int]$matches['m'] } else { 0 }
                $pm = $matches['ap'].ToLower().StartsWith('p')
                if ($h -ge 1 -and $h -le 12 -and $m -le 59) {
                    if ($h -eq 12) { $h = 0 }
                    if ($pm) { $h += 12 }
                    $limit.Hour = $h
                    $limit.Minute = $m
                    if ($matches['mon']) {
                        $key = $matches['mon'].Substring(0, 3).ToLower()
                        if ($script:MonthNumber.ContainsKey($key)) {
                            $limit.Month = $script:MonthNumber[$key]
                            $limit.Day = [int]$matches['day']
                        }
                        else {
                            # A word before the time that is not a month: a format this
                            # parser has not seen. Unparsed is honest; a guessed date is not.
                            $limit.Hour = $null
                            $limit.Minute = $null
                        }
                    }
                }
            }
        }
        return $limit
    }
    return $null
}

function Get-LimitTimeZone {
    # [pscustomobject]@{ Zone = TimeZoneInfo; Assumed = bool }. Assumed is true when the name
    # was missing or unknown and the machine's own zone stands in for it.
    param([string]$Name)

    if ($Name) {
        try {
            return [pscustomobject]@{ Zone = [TimeZoneInfo]::FindSystemTimeZoneById($Name); Assumed = $false }
        }
        catch { }
        if ($script:IanaToWindowsZone.ContainsKey($Name)) {
            try {
                $zone = [TimeZoneInfo]::FindSystemTimeZoneById($script:IanaToWindowsZone[$Name])
                return [pscustomobject]@{ Zone = $zone; Assumed = $false }
            }
            catch { }
        }
    }
    return [pscustomobject]@{ Zone = [TimeZoneInfo]::Local; Assumed = $true }
}

function Resolve-LimitReset {
    # The reset as a DateTimeOffset, or $null when the line gave no time this can read.
    #
    # The line names a wall-clock time and no date, so the date is inferred: the next time that
    # clock reads it, in the named zone, after $Now. A session window is five hours, so that is
    # always today or tomorrow -- with one guard. A reset that is a few minutes in the PAST is a
    # reset that has just happened (the line is rounded, and ralph reads it after the agent
    # exits), not one 24 hours away; rolling it forward would sleep a day and trip the cap.
    param($Limit, [DateTimeOffset]$Now = [DateTimeOffset]::Now)

    if (-not $Limit -or $null -eq $Limit.Hour) { return $null }

    $tz = (Get-LimitTimeZone -Name $Limit.TimeZone).Zone
    $there = [TimeZoneInfo]::ConvertTime($Now, $tz)

    if ($null -ne $Limit.Month) {
        $year = $there.Year
        # "resets Jan 2" read on Dec 30 is next year's January.
        if ($Limit.Month -lt $there.Month - 6) { $year++ }
        try { $date = New-Object DateTime($year, $Limit.Month, $Limit.Day) }
        catch { return $null }
    }
    else {
        $date = $there.Date
    }

    $wall = New-Object DateTime($date.Year, $date.Month, $date.Day, $Limit.Hour, $Limit.Minute, 0,
                                ([DateTimeKind]::Unspecified))
    $at = New-Object DateTimeOffset($wall, $tz.GetUtcOffset($wall))

    if ($null -eq $Limit.Month -and $at -lt $Now.AddHours(-1)) {
        $wall = $wall.AddDays(1)
        $at = New-Object DateTimeOffset($wall, $tz.GetUtcOffset($wall))
    }
    return $at
}

function Get-LimitWait {
    # How long to sleep before the next attempt, and why.
    #
    #   parsed:   until the reset plus $BufferMinutes -- the reset is rounded to the minute and
    #             the first request after it should not be the one that finds it not quite yet
    #   unparsed: $FallbackMinutes, after which the next iteration IS the re-check: if the
    #             limit still holds the agent exits in seconds and lands back here
    #
    # Never less than $MinMinutes, so a run of limited attempts always costs wall-clock and the
    # cap in ralph.ps1 always comes due -- a zero-length wait would spin.
    param(
        $Limit,
        [DateTimeOffset]$Now = [DateTimeOffset]::Now,
        [int]$BufferMinutes = 5,
        [int]$FallbackMinutes = 30,
        [int]$MinMinutes = 2
    )

    $reset = Resolve-LimitReset -Limit $Limit -Now $Now
    $stale = $false
    if ($reset -and $reset -lt $Now.AddHours(-1)) {
        # Only a DATED reset can land here (an undated one rolls to tomorrow). A limit that
        # says it lifted days ago is a line this parser has misread or a clock that is wrong;
        # either way the time is not evidence, and retrying every $MinMinutes for hours on it
        # would be the spin the minimum exists to prevent. Treated as unparsed.
        $stale = $reset
        $reset = $null
    }
    if ($reset) {
        $until = $reset.AddMinutes($BufferMinutes)
        $seconds = [int][Math]::Ceiling(($until - $Now).TotalSeconds)
        if ($seconds -lt $MinMinutes * 60) {
            $seconds = $MinMinutes * 60
            $until = $Now.AddSeconds($seconds)
        }
        $zone = Get-LimitTimeZone -Name $Limit.TimeZone
        $note = "reset at {0:yyyy-MM-dd HH:mm zzz}" -f $reset
        if ($zone.Assumed) {
            $note += " (zone '$($Limit.TimeZone)' not known here; read as this machine's local time)"
        }
        return [pscustomobject]@{
            Parsed  = $true
            Reset   = $reset
            Until   = $until
            Seconds = $seconds
            Note    = $note
        }
    }

    $seconds = $FallbackMinutes * 60
    $why = if ($stale) { "'resets $($Limit.ResetText)' reads as {0:yyyy-MM-dd HH:mm}, already past" -f $stale }
           elseif ($Limit -and $Limit.ResetText) { "could not read a time in 'resets $($Limit.ResetText)'" }
           else { 'the line names no reset time' }
    return [pscustomobject]@{
        Parsed  = $false
        Reset   = $null
        Until   = $Now.AddSeconds($seconds)
        Seconds = $seconds
        Note    = "$why; re-checking in $FallbackMinutes min"
    }
}

function Test-LimitWaitFits {
    # Whether a wait of $Seconds still fits under the cap, given what consecutive limited
    # attempts have already slept. A wait that would overrun is refused whole rather than slept
    # in part: sleeping to the cap and then stopping spends the hours and buys nothing.
    param([int]$Seconds, [int]$WaitedSeconds, [int]$CapSeconds)
    return ($WaitedSeconds + $Seconds) -le $CapSeconds
}

function Format-LimitDuration {
    param([int]$Seconds)
    $span = [TimeSpan]::FromSeconds($Seconds)
    if ($span.TotalHours -ge 1) { return '{0}h {1:00}m' -f [int][Math]::Floor($span.TotalHours), $span.Minutes }
    return '{0}m' -f [int][Math]::Ceiling($span.TotalMinutes)
}
