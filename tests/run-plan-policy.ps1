param(
    [Parameter(Mandatory = $true)]
    [string]$TerraformDirectory
)
# Read-only Terraform plan plus local JSON mutations. Never applies changes.
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$checker = Join-Path $projectRoot 'terraform\policies\check_plan.py'
if (-not (Test-Path $checker)) { throw 'Policy checker is missing beside this tests folder.' }
$tfDir = (Resolve-Path $TerraformDirectory).Path
if (-not (Test-Path (Join-Path $tfDir 'terraform.tfstate'))) {
    throw 'Use the original project/terraform directory with its existing local state. Do not use the newly extracted submission folder.'
}
if (-not (Test-Path (Join-Path $tfDir 'terraform.tfvars'))) {
    throw 'The original local terraform.tfvars is required. Never upload its contents.'
}
if (-not (Get-Command terraform -ErrorAction SilentlyContinue)) { throw 'Terraform is not on PATH.' }
$pythonArgs = @()
if (Get-Command py -ErrorAction SilentlyContinue) { $python = 'py'; $pythonArgs = @('-3') }
elseif (Get-Command python -ErrorAction SilentlyContinue) { $python = 'python' }
else { throw 'Python 3 is required for the standard-library-only policy checker.' }
& $python @pythonArgs -c 'import sys; assert sys.version_info >= (3, 8)'
if ($LASTEXITCODE -ne 0) { throw 'A working Python 3.8+ installation is required.' }

$stamp = Get-Date -Format yyyyMMdd-HHmmss-fff
$evidenceDir = Join-Path $projectRoot ('evidence\policy\real-plan-' + $stamp)
New-Item -ItemType Directory -Path $evidenceDir | Out-Null
$privateDir = Join-Path $env:TEMP ('project-policy-private-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $privateDir | Out-Null
$planFile = Join-Path $privateDir 'plan.bin'
$jsonFile = Join-Path $privateDir 'plan.private.json'
$report = Join-Path $evidenceDir 'result.json'
$planExit = $null
try {
    Write-Host 'Connect the school VPN. Planning the ORIGINAL project; no apply or destroy is run.'
    Push-Location $tfDir
    try {
        # Keep native stderr non-terminating, then inspect the real exit code.
        $ErrorActionPreference = 'Continue'
        & terraform plan -input=false -no-color -lock-timeout=30s -detailed-exitcode "-out=$planFile"
        $planExit = $LASTEXITCODE
        $ErrorActionPreference = 'Stop'
        if ($planExit -ne 0 -and $planExit -ne 2) { throw "Terraform plan failed (exit $planExit)." }
        $ErrorActionPreference = 'Continue'
        $json = (& terraform show -json $planFile 2> (Join-Path $privateDir 'show-error.txt') | Out-String)
        $showExit = $LASTEXITCODE
        $ErrorActionPreference = 'Stop'
        if ($showExit -ne 0) { throw 'Terraform show failed. Private diagnostics are not exported.' }
        [IO.File]::WriteAllText($jsonFile, $json, (New-Object Text.UTF8Encoding($false)))
        Remove-Variable json
        $sourceHashes = Get-ChildItem -File *.tf | ForEach-Object {
            @{ file = $_.Name; sha256 = (Get-FileHash -Algorithm SHA256 $_.FullName).Hash }
        }
    }
    finally { Pop-Location; $ErrorActionPreference = 'Stop' }
    & $python @pythonArgs $checker $jsonFile --output $report --evidence-kind terraform_plan --exercise
    $policyExit = $LASTEXITCODE
    @{
        evidence_kind = 'actual_terraform_plan_with_local_negative_mutations'
        checked_at_utc = [DateTimeOffset]::UtcNow.ToString('o')
        terraform_plan_exit_code = $planExit
        policy_exit_code = $policyExit
        infrastructure_applied = $false
        negative_tests_change = 'Copied selected JSON inputs only; no Terraform or live configuration changes'
        source_tf_hashes = @($sourceHashes)
        private_plan_retained = $false
    } | ConvertTo-Json -Depth 8 | Set-Content (Join-Path $evidenceDir 'run.json') -Encoding UTF8
    if ($policyExit -ne 0) { throw "Policy check failed (exit $policyExit). No infrastructure was changed." }
    Write-Host 'PASS: original plan; EXPECTED REJECTION: world-open SSH; EXPECTED REJECTION: disk >20 GiB'
    $archive = Join-Path $projectRoot ('policy-evidence-' + $stamp + '.zip')
    Compress-Archive -Path (Join-Path $evidenceDir '*') -DestinationPath $archive
    Write-Host "Share this selected-fields evidence ZIP: $archive"
    Write-Host 'Do not upload Terraform state, tfvars, full plan JSON, or the private temp folder.'
}
finally {
    Remove-Item -LiteralPath $privateDir -Recurse -Force
}
