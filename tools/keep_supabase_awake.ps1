# Keeps the free Supabase project from pausing (it pauses after 7 days with no activity).
# Asks the database for lot availability with the app's public key, and writes one line to
# keep_supabase_awake.log next to this script. Changes nothing in the database.
#
# Run by the Windows scheduled task "Smart Campus Parking - keep Supabase awake" every 3 days.
# Remove the task:  Unregister-ScheduledTask -TaskName "Smart Campus Parking - keep Supabase awake"

$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$envFile = Join-Path $here '..\app\.env.local'
$log = Join-Path $here 'keep_supabase_awake.log'

function Write-Log($text) {
    Add-Content -Path $log -Value ("{0}  {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm'), $text) -Encoding utf8
}

try {
    $values = @{}
    foreach ($line in Get-Content $envFile) {
        if ($line -match '^\s*([A-Z_]+)\s*=\s*"?([^"]*)"?\s*$') { $values[$Matches[1]] = $Matches[2] }
    }
    $url = $values['VITE_SUPABASE_URL']
    $key = $values['VITE_SUPABASE_PUBLISHABLE_KEY']
    if (-not $key) { $key = $values['VITE_SUPABASE_ANON_KEY'] }
    if (-not $url -or -not $key) { throw 'Supabase URL or public key not found in app\.env.local' }

    $lots = Invoke-RestMethod -Method Post -Uri "$url/rest/v1/rpc/lot_availability" `
        -Headers @{ apikey = $key } -ContentType 'application/json' -Body '{}' -TimeoutSec 60
    Write-Log ("OK - database awake ({0} lots)" -f @($lots).Count)
}
catch {
    Write-Log ("FAILED - {0}. If the project is paused, restore it in the Supabase dashboard." -f $_.Exception.Message)
    exit 1
}
