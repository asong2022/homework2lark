[CmdletBinding()]
param(
    [ValidateSet("bootstrap", "api", "prepare")]
    [string]$Mode = "bootstrap",

    [ValidateRange(10, 600)]
    [int]$TimeoutSeconds = 120
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$RepositoryRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$RuntimeScript = Join-Path $RepositoryRoot ".agents/skills/shi-homework2lark/scripts/runtime_service.py"

function Invoke-CheckedCommand {
    param(
        [Parameter(Mandatory)][string]$Executable,
        [Parameter(Mandatory)][string[]]$Arguments,
        [Parameter(Mandatory)][string]$FailureMessage
    )

    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$FailureMessage（退出码：$LASTEXITCODE）"
    }
}

try {
    Set-Location -LiteralPath $RepositoryRoot
    $uvCommand = Get-Command "uv" -ErrorAction SilentlyContinue
    if ($null -eq $uvCommand) {
        throw "未找到 uv，请先安装：https://docs.astral.sh/uv/"
    }
    $uv = $uvCommand.Source

    if ($Mode -eq "api") {
        # Explicit developer foreground mode; teacher bootstrap uses the managed runtime below.
        & $uv run --inexact --directory apps/api uvicorn --app-dir src mistake_notebook_api.main:app --reload --host 127.0.0.1 --port 8000
        exit $LASTEXITCODE
    }

    $environmentPath = Join-Path $RepositoryRoot ".env"
    if (-not (Test-Path -LiteralPath $environmentPath -PathType Leaf)) {
        Copy-Item -LiteralPath (Join-Path $RepositoryRoot ".env.example") -Destination $environmentPath
    }

    # uv already performs an incremental sync. A second lock-hash marker can miss required extras.
    Invoke-CheckedCommand -Executable $uv -Arguments @(
        "sync", "--locked", "--directory", "apps/api", "--no-dev", "--extra", "documents", "--inexact"
    ) -FailureMessage "本地依赖准备失败"

    $apiPython = Join-Path $RepositoryRoot "apps/api/.venv/Scripts/python.exe"
    $runtimeArguments = @("-X", "utf8", $RuntimeScript)
    if ($Mode -eq "prepare") {
        $runtimeArguments += @("prepare-db", "--repo-root", $RepositoryRoot)
    }
    else {
        $runtimeArguments += @(
            "prepare", "--repo-root", $RepositoryRoot, "--timeout-seconds", "$TimeoutSeconds"
        )
    }
    Invoke-CheckedCommand -Executable $apiPython -Arguments $runtimeArguments -FailureMessage "本地收题服务未就绪"
    if ($Mode -eq "prepare") {
        Write-Host "[OK] 依赖与数据库已准备；未启动新的 API。"
    }
    else {
        Write-Host "[OK] 本地收题服务已就绪，可以回到 AI 对话。"
    }
}
catch {
    Write-Host "[ERROR] $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
