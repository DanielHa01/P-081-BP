param(
    [Parameter(Mandatory)]
    [ValidatePattern('^[a-z0-9][a-z0-9_-]*/[a-z0-9]+([._-][a-z0-9]+)*$')]
    [string] $Repository,

    [Parameter(Mandatory)]
    [ValidateNotNullOrEmpty()]
    [string] $TilemapKey,

    [switch] $Voice
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '../..')

function Get-TerraformOutput([string] $Name) {
    $value = & terraform "-chdir=$PSScriptRoot" output -raw $Name
    if ($LASTEXITCODE -ne 0 -or -not $value) {
        throw "Terraform output '$Name' is unavailable. Apply the infrastructure configuration first."
    }
    return $value.Trim()
}

$region = Get-TerraformOutput 'aws_region'
$instance = Get-TerraformOutput 'instance_id'
$document = Get-TerraformOutput 'deploy_document'
$origin = Get-TerraformOutput 'origin'
$image = "docker.io/$Repository"
$release = (Get-Date -Format 'yyyyMMddHHmmss') + '-' + [Guid]::NewGuid().ToString('N').Substring(0, 8)
$work = New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) "gsm08-$release")

function Publish-Image([string] $Kind, [string] $Dockerfile, [string[]] $BuildOptions) {
    $metadata = Join-Path $work.FullName "$Kind.json"
    & docker buildx build --platform linux/amd64 --push --metadata-file $metadata `
        --tag "${image}:${Kind}-$release" --file $Dockerfile @BuildOptions $root.Path | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "Publishing the $Kind image failed." }
    $digest = (Get-Content -Raw -LiteralPath $metadata | ConvertFrom-Json).'containerimage.digest'
    if ($digest -cnotmatch '^sha256:[0-9a-f]{64}$') { throw "No digest was returned for the $Kind image." }
    return "$image@$digest"
}

try {
    $voiceArg = '0'
    $wsOrigin = ''
    if ($Voice) {
        $voiceArg = '1'
        $wsOrigin = $origin -replace '^https:', 'wss:'
    }

    $backendImage = Publish-Image 'api' (Join-Path $root.Path 'Dockerfile') @(
        '--build-arg', "GSM_INCLUDE_VOICE=$voiceArg")
    $webImage = Publish-Image 'web' (Join-Path $PSScriptRoot 'web-release.Dockerfile') @(
        '--build-arg', "VITE_VIETMAP_TILEMAP_KEY=$TilemapKey",
        '--build-arg', "VITE_VOICE_WS_ORIGIN=$wsOrigin")

    $commandFile = Join-Path $work.FullName 'command.json'
    $command = @{
        DocumentName = $document
        InstanceIds = @($instance)
        Parameters = @{
            BackendImage = @($backendImage)
            WebImage = @($webImage)
            VoiceEnabled = @($Voice.IsPresent.ToString().ToLowerInvariant())
        }
        Comment = "GSM-08 pilot $release"
    } | ConvertTo-Json -Depth 5
    [IO.File]::WriteAllText($commandFile, $command)
    $commandId = & aws ssm send-command --region $region --cli-input-json "file://$commandFile" `
        --query Command.CommandId --output text
    if ($LASTEXITCODE -ne 0 -or $commandId -cnotmatch '^[0-9a-f-]{36}$') { throw 'SSM did not accept the deployment.' }
    Write-Host "SSM command $commandId"

    $deadline = (Get-Date).AddMinutes(17)
    do {
        $status = & aws ssm list-command-invocations --region $region --command-id $commandId `
            --query 'CommandInvocations[0].Status' --output text
        if ($LASTEXITCODE -ne 0) { throw "Could not read SSM command $commandId." }
        if ($status -eq 'Success') {
            Write-Host "GSM-08 is serving $origin"
            return
        }
        if ($status -in 'Cancelled', 'TimedOut', 'Failed') {
            throw "SSM command $commandId ended with $status. Check Run Command output in the AWS console."
        }
        Start-Sleep -Seconds 5
    } while ((Get-Date) -lt $deadline)

    throw "Stopped waiting for command $commandId. Check its status in AWS Systems Manager."
}
finally {
    Get-ChildItem -LiteralPath $work.FullName -File | Remove-Item
    Remove-Item -LiteralPath $work.FullName
}
