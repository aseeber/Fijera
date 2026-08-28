# Heartbeat for a blocked loop, run as a separate console-sharing process.
#
# `claude -p` emits nothing until it is completely finished, and the loop runs it as a
# blocking pipeline in its own thread -- so nothing in that thread can print while it waits.
# A PowerShell timer will not fire either: timers run on the main thread, and the main thread
# is inside a native command.
#
# So the heartbeat lives in a *different process*, started with `-NoNewWindow` so it writes to
# the same console, and killed when the agent returns. It is deliberately incapable of
# affecting the iteration: it reads process state and prints, and does nothing else.
#
# The alternative -- running the AGENT in a background job and printing from the main thread --
# was tried in #252 and reverted. The job runspace changed the agent's environment in a way
# that could not be reproduced or explained, and the agent twice reported that the repo was not
# there. The rule that came out of it: the agent is invoked the plain way, and the *watcher*
# is what gets moved off the main thread.

[CmdletBinding()]
param(
    [int]$IntervalSeconds = 60,
    [datetime]$Started = (Get-Date)
)

while ($true) {
    Start-Sleep -Seconds $IntervalSeconds

    # What the agent is doing, read off its own child processes. This is the only signal a
    # print-mode CLI offers, and it is a real one: `mutate228.py` is how the #228 iteration was
    # identified as running a mutation pass rather than hanging.
    $busy = @()
    try {
        $busy = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction Stop |
            ForEach-Object {
                $cl = $_.CommandLine
                if ($cl -match '-m\s+pytest') { 'pytest' }
                elseif ($cl -match '([\w.\\/-]+\.py)') { $matches[1] -replace '.*[\\/]', '' }
            } | Where-Object { $_ } | Select-Object -Unique -First 3)
    }
    catch { }

    $what = if ($busy.Count) { $busy -join ', ' } else { 'reading / editing' }
    Write-Host ("  [{0:hh\:mm\:ss}] working -- {1}" -f ((Get-Date) - $Started), $what) -ForegroundColor DarkGray
}
