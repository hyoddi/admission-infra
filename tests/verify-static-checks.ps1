# Run in Windows PowerShell 5.1 after terraform init in this project's terraform folder.
# Records real local output only; never runs plan, apply, or destroy.
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$terraformDir = Join-Path $projectRoot 'terraform'
$evidenceDir = Join-Path $projectRoot 'evidence\terraform'

foreach ($tool in @('terraform', 'tflint')) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        throw "$tool is not installed or is not on PATH."
    }
}
if (-not (Test-Path (Join-Path $terraformDir 'main.tf'))) {
    throw 'terraform/main.tf was not found beside this tests folder.'
}
if (-not (Test-Path (Join-Path $terraformDir '.terraform'))) {
    throw 'Run terraform init in the terraform folder first, then retry.'
}
New-Item -ItemType Directory -Force $evidenceDir | Out-Null
$log = Join-Path $evidenceDir ('final-static-checks-' + (Get-Date -Format yyyyMMdd-HHmmss-fff) + '.txt')
$codes = [ordered]@{}
Push-Location $terraformDir
try {
    # Windows PowerShell can wrap native stderr in ErrorRecord objects.
    # Preserve it in the log and evaluate each actual native exit code below.
    $ErrorActionPreference = 'Continue'
    & {
        'Static checks for the submitted Terraform files'
        Get-Date -Format o
        terraform version
        tflint --version
        'COMMAND: terraform fmt -check'
        terraform fmt -check
        $codes['fmt'] = $LASTEXITCODE
        "fmt_exit_code=$($codes['fmt'])"
        'COMMAND: terraform validate -no-color'
        terraform validate -no-color
        $codes['validate'] = $LASTEXITCODE
        "validate_exit_code=$($codes['validate'])"
        'COMMAND: tflint --format compact --no-color'
        tflint --format compact --no-color
        $codes['tflint'] = $LASTEXITCODE
        "tflint_exit_code=$($codes['tflint'])"
        'SUMMARY'
        foreach ($key in $codes.Keys) { "$key exit code: $($codes[$key])" }
    } 2>&1 | Tee-Object -FilePath $log
}
finally {
    Pop-Location
    $ErrorActionPreference = 'Stop'
}
Write-Host "Saved real execution output: $log"
Write-Host 'Capture this actual terminal screen, including all three exit codes.'
Write-Host 'Mask account names, IP addresses, and other private details in the screenshot.'
if ($codes.Count -ne 3 -or @($codes.Values | Where-Object { $_ -ne 0 }).Count -gt 0) {
    throw 'One or more checks failed. Preserve the output and fix the reported issue.'
}
