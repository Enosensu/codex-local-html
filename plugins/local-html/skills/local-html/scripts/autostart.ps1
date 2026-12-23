param(
    [Parameter(Mandatory)][ValidateSet('enable','disable','status')][string]$Action,
    [string]$Python
)
$ErrorActionPreference = 'Stop'
$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$name = 'Codex Local HTML - ' + $sid
$tag = 'local-browser-tools/local-html'
$service = New-Object -ComObject Schedule.Service
$service.Connect()
$root = $service.GetFolder('\')
$existing = $root.GetTasks(1) | Where-Object { $_.Name -eq $name }
if ($existing -and $existing.Definition.RegistrationInfo.Source -ne $tag) {
    throw 'Unrelated task with the same name. No changes made.'
}

if ($Action -eq 'status') {
    if (!$existing) { 'auto disabled' }
    else {
        "auto enabled=$($existing.Enabled) state=$($existing.State) last=$($existing.LastTaskResult)"
        $existing.Definition.Actions.Item(1).Arguments
    }
    return
}
$bridge = Join-Path $PSScriptRoot 'bridge.py'
if ($Action -eq 'disable') {
    if ($existing) {
        $existing.Enabled = $false
        $existing.Stop(0)
        $root.DeleteTask($name, 0)
    }
    'auto disabled'
    return
}

$pythonw = Join-Path (Split-Path $Python) 'pythonw.exe'
if (!(Test-Path -LiteralPath $pythonw -PathType Leaf)) { throw 'pythonw.exe missing' }
$definition = $service.NewTask(0)
$definition.RegistrationInfo.Source = $tag
$definition.RegistrationInfo.Description = 'Open trusted HTML after a Codex browser button failure. Ends with the desktop process.'
$definition.Principal.UserId = $sid
$definition.Principal.LogonType = 3
$definition.Principal.RunLevel = 0
$definition.Settings.ExecutionTimeLimit = 'PT0S'
$definition.Settings.DisallowStartIfOnBatteries = $false
$definition.Settings.StopIfGoingOnBatteries = $false
$definition.Settings.MultipleInstances = 2
$trigger = $definition.Triggers.Create(0)
$trigger.Subscription = @"
<QueryList><Query Id="0" Path="Microsoft-Windows-AppModel-Runtime/Admin">
<Select Path="Microsoft-Windows-AppModel-Runtime/Admin">*[System[EventID=201] and EventData[Data[@Name='ApplicationName']='OpenAI.Codex_2p2nqsd0c76g0!App']]</Select>
</Query></QueryList>
"@
$exec = $definition.Actions.Create(0)
$exec.Path = $pythonw
$exec.Arguments = '-I "' + $bridge + '" watch-auto'
$task = $root.RegisterTaskDefinition($name, $definition, 6, $sid, $null, 3)
if (!$task.Enabled) { throw 'Task disabled' }
# Switch only after registration has succeeded, including when upgrading follow mode.
& $Python -I $bridge stop
if ($LASTEXITCODE) { throw 'Could not stop old watcher' }
for ($i=0; $i -lt 50; $i++) {
    Start-Sleep -Milliseconds 200
    if ((& $Python -I $bridge status) -eq 'stopped') { break }
}
if ($i -eq 50) { throw 'Watcher still running' }
$null = $task.Run($null)
'auto enabled'
