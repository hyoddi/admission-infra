param(
    [Parameter(Mandatory = $true)]
    [ValidateSet(1, 2)]
    [int]$AppCount,
    [Parameter(Mandatory = $true)]
    [ValidateSet(1, 2)]
    [int]$Round,
    [string]$ProjectRoot = (Join-Path $env:USERPROFILE 'project')
)

$ErrorActionPreference = 'Stop'
$baseUrl = 'http://127.0.0.1:18081'
$promUrl = 'http://127.0.0.1:19090'
$root = (Resolve-Path -LiteralPath $ProjectRoot).Path
$label = "s2-app$AppCount-cacheon-r$Round"
$runDir = Join-Path $root "evidence\s2-verify\$label"
$reference = Join-Path $root 'evidence\s2-verify\s2-app1-cacheon-r1'
$k6 = (Get-Command k6.exe -ErrorAction Stop).Source
$utf8 = [Text.UTF8Encoding]::new($false)

function Save-Json($Path, $Value) {
    [IO.File]::WriteAllText($Path, ($Value | ConvertTo-Json -Depth 40), $utf8)
}

function Get-Prom($Endpoint) {
    $answer = Invoke-RestMethod -Uri "$promUrl/$Endpoint" -TimeoutSec 30
    if ($answer.status -ne 'success') { throw 'Prometheus returned a non-success status.' }
    return $answer
}

function Assert-Ready {
    $observed = @()
    foreach ($i in 1..12) {
        $ready = Invoke-RestMethod -Uri "$baseUrl/readyz" -TimeoutSec 5
        if ($ready.status -ne 'ready' -or $ready.database -ne 'ok') {
            throw 'VIP/database readiness failed.'
        }
        $observed += $ready.server
    }
    $actual = @($observed | Sort-Object -Unique)
    $expected = @('project-app01-32223745')
    if ($AppCount -eq 2) { $expected += 'project-app02-32223745' }
    if (($actual -join ',') -ne (($expected | Sort-Object) -join ',')) {
        throw "Unexpected APP routing. Observed: $($actual -join ', ')"
    }
    $up = Get-Prom 'api/v1/query?query=up%7Bjob%3D%22project_nodes%22%7D'
    $nodes = @($up.data.result | ForEach-Object { $_.metric.node } | Sort-Object)
    if (($nodes -join ',') -ne 'app01,app02,data01,lb01,lb02' -or
        @($up.data.result | Where-Object { [double]$_.value[1] -ne 1 }).Count -gt 0) {
        throw 'All five project_nodes targets must be UP.'
    }
    return $actual
}

if (Test-Path -LiteralPath $runDir) { throw "Evidence directory already exists: $runDir" }
foreach ($name in @('lookup.js', 's2-growth.js')) {
    if (-not (Test-Path -LiteralPath (Join-Path $reference $name))) {
        throw "Missing first-trial script snapshot: $name"
    }
}

$null = Assert-Ready
Write-Host 'Preflight passed. Waiting 70 seconds before this trial.'
Write-Host 'Keep both SSH tunnels open. Do not run other load tests or result lookups.'
$idleStarted = [DateTimeOffset]::UtcNow
Start-Sleep -Seconds 35
Write-Host '35 seconds remaining before the final preflight.'
Start-Sleep -Seconds 35
$servers = @(Assert-Ready)

if (Test-Path -LiteralPath $runDir) { throw "Evidence directory already exists: $runDir" }
$null = New-Item -ItemType Directory -Path $runDir
foreach ($name in @('lookup.js', 's2-growth.js')) {
    Copy-Item -LiteralPath (Join-Path $reference $name) -Destination $runDir
    $sourceHash = (Get-FileHash -LiteralPath (Join-Path $reference $name)).Hash
    $copiedHash = (Get-FileHash -LiteralPath (Join-Path $runDir $name)).Hash
    if ($sourceHash -ne $copiedHash) { throw "Script snapshot hash mismatch: $name" }
}
$hashes = @(Get-FileHash -LiteralPath (Join-Path $runDir 'lookup.js'), (Join-Path $runDir 's2-growth.js') |
    Select-Object Path, Hash)
Save-Json (Join-Path $runDir 'script-hashes.json') $hashes

$queries = [ordered]@{
    cpu_percent = '100 * (1 - avg by (node) (rate(node_cpu_seconds_total{job="project_nodes",mode="idle"}[1m])))'
    memory_used_percent = '100 * (1 - node_memory_MemAvailable_bytes{job="project_nodes"} / node_memory_MemTotal_bytes{job="project_nodes"})'
    memory_available_bytes = 'node_memory_MemAvailable_bytes{job="project_nodes"}'
    up = 'up{job="project_nodes"}'
}
Save-Json (Join-Path $runDir 'prometheus-queries.json') $queries
$clock = Get-Prom 'api/v1/query?query=time%28%29'
$rangeStart = [math]::Floor([double]$clock.data.result[1]) - 60
$started = [DateTimeOffset]::UtcNow
$metadata = [ordered]@{
    label = $label
    expected_app_count = $AppCount
    round = $Round
    observed_servers_before = $servers
    cache_condition = 'ON expected; verify observed HIT/MISS/OFF/BYPASS counters in the results'
    idle_started_at_utc = $idleStarted.ToString('o')
    minimum_idle_wait_seconds = 70
    started_at_utc = $started.ToString('o')
    ended_at_utc = $null
    k6_exit_code = $null
    prometheus_range_start = $rangeStart
    prometheus_range_end = $null
    prometheus_step_seconds = 5
    metrics_saved = @()
    metrics_errors = @()
    execution_error = $null
    postflight_error = $null
    script_reference = 's2-app1-cacheon-r1 snapshots; lookup inputs are randomly sampled, not an identical request sequence'
    observation_scope = 'Windows client through an SSH tunnel to the VIP; APP routing checked before and after, not continuously'
    console_stream_order = 'console.txt concatenates stdout then stderr; the original streams are saved separately'
}
Save-Json (Join-Path $runDir 'run.json') $metadata

try {
    Write-Host "Starting $label. Load duration is about 181 seconds; --quiet suppresses progress."
    $arguments = @(
        'run', '--quiet', '-e', "BASE_URL=$baseUrl",
        '--summary-export', ('"' + (Join-Path $runDir 'summary.json') + '"'),
        '--out', ('"json=' + (Join-Path $runDir 'timeseries.json') + '"'),
        ('"' + (Join-Path $runDir 's2-growth.js') + '"')
    )
    $process = Start-Process -FilePath $k6 -ArgumentList $arguments -Wait -PassThru -NoNewWindow `
        -RedirectStandardOutput (Join-Path $runDir 'stdout.txt') `
        -RedirectStandardError (Join-Path $runDir 'stderr.txt')
    $metadata.k6_exit_code = $process.ExitCode
    if ($null -eq $metadata.k6_exit_code) { throw 'Could not read k6 exit code.' }
}
catch {
    $metadata.execution_error = $_.Exception.Message
    Write-Warning $metadata.execution_error
}
finally {
    $metadata.ended_at_utc = [DateTimeOffset]::UtcNow.ToString('o')
    Save-Json (Join-Path $runDir 'run.json') $metadata
    $consoleParts = @()
    foreach ($stream in @('stdout.txt', 'stderr.txt')) {
        $path = Join-Path $runDir $stream
        if (Test-Path -LiteralPath $path) {
            $content = [IO.File]::ReadAllText($path)
            $consoleParts += "=== $stream ===`r`n$content"
            Write-Host $content
        }
    }
    [IO.File]::WriteAllText((Join-Path $runDir 'console.txt'), ($consoleParts -join "`r`n"), $utf8)
    try {
        $clock = Get-Prom 'api/v1/query?query=time%28%29'
        $metadata.prometheus_range_end = [math]::Floor([double]$clock.data.result[1])
        foreach ($name in $queries.Keys) {
            try {
                $query = [Uri]::EscapeDataString($queries[$name])
                $end = $metadata.prometheus_range_end
                $result = Get-Prom "api/v1/query_range?query=$query&start=$rangeStart&end=$end&step=5"
                $nodes = @($result.data.result | ForEach-Object { $_.metric.node } | Sort-Object)
                if (($nodes -join ',') -ne 'app01,app02,data01,lb01,lb02') {
                    throw 'Metrics are missing or duplicating project nodes.'
                }
                Save-Json (Join-Path $runDir "$name.json") $result
                $metadata.metrics_saved += $name
                Write-Host "$name saved."
            }
            catch {
                $message = "$name : $($_.Exception.Message)"
                $metadata.metrics_errors += $message
                [IO.File]::WriteAllText((Join-Path $runDir "$name-error.txt"), $message, $utf8)
                Write-Warning $message
            }
        }
    }
    catch {
        $metadata.metrics_errors += $_.Exception.Message
        Write-Warning "Metric collection failed: $($_.Exception.Message)"
    }
    try { $metadata['observed_servers_after'] = @(Assert-Ready) }
    catch {
        $metadata.postflight_error = $_.Exception.Message
        Write-Warning "Postflight failed: $($_.Exception.Message)"
    }
    Save-Json (Join-Path $runDir 'run.json') $metadata
}

Write-Host "k6 exit code: $($metadata.k6_exit_code)"
Write-Host "Metric files saved: $($metadata.metrics_saved.Count)/4"
Write-Host "Evidence: $runDir"
if ($metadata.execution_error) { throw $metadata.execution_error }
if ($metadata.postflight_error) { throw $metadata.postflight_error }
if ($metadata.metrics_errors.Count -gt 0) { throw 'Metric collection incomplete. Preserve this trial; do not overwrite it.' }
if ($metadata.k6_exit_code -ne 0) {
    Write-Warning 'k6 returned nonzero. Preserve the result and inspect thresholds/errors; do not overwrite this trial.'
}
