# Run only the existing MultiCharts ASCII export. No task registration, UI or feed calls.
param(
    [Parameter(Mandatory)][ValidatePattern('^[0-9a-f]{64}$')][string]$ExporterHash,
    [Parameter(Mandatory)][ValidatePattern('^[0-9a-f]{64}$')][string]$SettingsHash,
    [switch]$CheckOnly
)
$ErrorActionPreference = 'Stop'
try {
    $service = New-Object -ComObject Schedule.Service
    $service.Connect()
    $folder = $service.GetFolder('\MultiCharts .NET64')
    $name = 'ASCII Export Schedule 0'
    $exe = 'C:\Program Files\TS Support\MultiCharts .NET64\qmExportASCII.exe'
    $settings = 'C:\ProgramData\TS Support\MultiCharts .NET64\ASCIIExportScheduler\tasks.bin'
    function Confirm-AsciiExporter {
        if ((Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash -ne $ExporterHash) {
            throw 'Exporter changed. Review the QuoteManager binding.'
        }
    }
    $task = $folder.GetTask($name)
    $definition = $task.Definition
    $actions = $definition.Actions
    if ($actions.Count -ne 1) { throw 'Unexpected export action count.' }
    $action = $actions.Item(1)
    if ($action.Type -ne 0 -or $action.Path -ne $exe -or
        $action.Arguments -cne 'ASCIIExportSchedule0' -or $action.WorkingDirectory -or
        $definition.Principal.LogonType -ne 3 -or
        $definition.Principal.UserId -notin @($env:USERNAME, [Security.Principal.WindowsIdentity]::GetCurrent().Name) -or
        !$definition.Settings.AllowDemandStart) {
        throw 'Expected the approved ASCII export task for this signed-in user.'
    }
    if ($task.State -in @(2,4)) {
        throw "ASCII export already queued or running (last start $($task.LastRunTime)). Check Task Scheduler. Recalculate this window when idle."
    }
    if ($task.State -ne 3) {
        throw 'ASCII export is not ready. Check Task Scheduler before retrying.'
    }
    Confirm-AsciiExporter
    # Python verifies the stable settings before and after the run. Before
    # dispatch, additionally require the exact bytes Python just inspected.
    if ((Get-FileHash -LiteralPath $settings -Algorithm SHA256).Hash -ne $SettingsHash) {
        throw 'QuoteManager settings changed during preflight. Retry the import.'
    }
    if ($CheckOnly) { Write-Output 'Ready'; exit 0 }
    $previous = $task.LastRunTime
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $run = $task.Run($null)
    do {
        Start-Sleep -Milliseconds 200
        $task = $folder.GetTask($name)
        if ($task.State -notin @(2,4) -and $task.LastRunTime -gt $previous) { break }
        if ($clock.Elapsed.TotalSeconds -gt 90) {
            # Limit cleanup to the reviewed queue policy (TASK_INSTANCES_QUEUE).
            # Never stop the registered task, a process by name, or a later run.
            if ($definition.Settings.MultipleInstances -eq 1 -and $task.State -eq 4) {
                $instances = $task.GetInstances(0)
                if ($instances.Count -eq 1 -and $run.InstanceGuid -and
                    $instances.Item(1).InstanceGuid -eq $run.InstanceGuid) {
                    $run.Stop()
                    throw 'Export timed out. Requested stop of this export only. Recalculate this window when the task is idle.'
                }
            }
            throw 'Export timed out. Check Task Scheduler before retrying.'
        }
    } while ($true)
    if ($task.State -ne 3 -or $task.LastTaskResult -ne 0) {
        throw "ASCII export failed with task result $($task.LastTaskResult)."
    }
    Confirm-AsciiExporter
    Write-Output 'Completed'
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
