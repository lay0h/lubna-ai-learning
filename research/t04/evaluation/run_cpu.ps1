param(
  [Parameter(Mandatory)]
  [string]$ModelFile,
  [Parameter(Mandatory)]
  [string]$ModelLabel,
  [string]$ResultSuffix = '',
  [string[]]$Modes = @('baseline', 'persona', 'rag', 'tools'),
  [int]$MinimumFreeMiB = 2100,
  [ValidateSet('char', 'e5', 'bge')]
  [string]$Retriever = 'char'
)

$researchRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$localModel = (Resolve-Path -LiteralPath $ModelFile).Path
$server = Join-Path $researchRoot '.runtime/llama-server.exe'
$python = Join-Path $researchRoot '.venv/Scripts/python.exe'
$freeMiB = [math]::Floor((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024)
if ($freeMiB -lt $MinimumFreeMiB) {
  throw "Free RAM is ${freeMiB} MiB, below the configured ${MinimumFreeMiB} MiB floor."
}
$origin = 'http://127.0.0.1:18044'
$process = Start-Process -FilePath $server -ArgumentList '-m',"`"$localModel`"",'--host','127.0.0.1','--port','18044','-c','2048','-b','128','-ub','64','-t','4','-np','1','-ngl','0','--jinja' -WindowStyle Hidden -PassThru -RedirectStandardError (Join-Path $researchRoot ".runtime/cpu$ResultSuffix.log")
try {
  $ready = $false
  for ($iteration = 0; $iteration -lt 60; $iteration++) {
    if ($process.HasExited) { throw 'Local model server could not load the checkpoint.' }
    try {
      if ((Invoke-WebRequest -UseBasicParsing -Uri "$origin/health" -TimeoutSec 1).StatusCode -eq 200) {
        $ready = $true
        break
      }
    } catch {}
    Start-Sleep -Milliseconds 500
  }
  if (!$ready) { throw 'Local model server did not become ready.' }
  Write-Output "Running $ModelLabel on CPU with ${freeMiB} MiB free at startup."
  foreach ($mode in $Modes) {
    $result = Join-Path $researchRoot "results/$mode$ResultSuffix.json"
    $arguments = @((Join-Path $researchRoot 'evaluation/bench.py'), '--origin', $origin,
      '--model', $ModelLabel, '--mode', $mode, '--pid', $process.Id, '--output', $result)
    if ($mode -eq 'rag' -and $Retriever -ne 'char') {
      $arguments += @('--retrieval-model', $Retriever, '--dense-dir', (Join-Path $researchRoot ".models/$Retriever"))
    }
    & $python @arguments
    if ($LASTEXITCODE -ne 0) { throw "Research mode $mode returned no model outputs." }
  }
} finally {
  if (!$process.HasExited) { Stop-Process -Id $process.Id }
}
