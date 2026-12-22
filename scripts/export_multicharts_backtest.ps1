# One sanitized chart per new process. No live-window fallbacks or broker commands.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Workspace,[Parameter(Mandatory)][string]$Digest,
      [Parameter(Mandatory)][string]$Symbol,[Parameter(Mandatory)][int]$Minutes,
      [int]$LoadSeconds=45)
$ErrorActionPreference = 'Stop'
throw 'Excel automation blocked. Broker isolation cannot be verified.'
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes,System.Windows.Forms
Add-Type -TypeDefinition @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public static class ReportDesktop {
    [DllImport("wtsapi32.dll")] public static extern bool WTSQuerySessionInformation(IntPtr h,int s,int c,out IntPtr p,out int size);
    [DllImport("wtsapi32.dll")] public static extern void WTSFreeMemory(IntPtr p);
    [StructLayout(LayoutKind.Sequential)] public struct Point { public int X,Y; }
    [StructLayout(LayoutKind.Sequential)] public struct Rect { public int L,T,R,B; }
    [DllImport("user32.dll")] public static extern bool GetMenuItemRect(IntPtr h,IntPtr m,int i,out Rect r);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x,int y);
    [DllImport("user32.dll")] public static extern bool GetCursorPos(out Point p);
    [DllImport("user32.dll")] public static extern void mouse_event(uint f,uint x,uint y,uint data,UIntPtr extra);
    [DllImport("user32.dll")] public static extern IntPtr OpenInputDesktop(int a,bool b,int c);
    [DllImport("user32.dll")] public static extern bool CloseDesktop(IntPtr d);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern IntPtr GetLastActivePopup(IntPtr h);
    [DllImport("user32.dll")] public static extern bool IsHungAppWindow(IntPtr h);
    [DllImport("user32.dll",SetLastError=true)] public static extern IntPtr SendMessageTimeout(IntPtr hwnd, uint msg, UIntPtr w, IntPtr l, uint flags, uint ms, out UIntPtr result);
    [DllImport("user32.dll")] public static extern IntPtr WindowFromPoint(Point p);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h,out int id);
    [DllImport("user32.dll")] public static extern bool ScreenToClient(IntPtr h,ref Point p);
    [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h,int msg,int w,int l);
    [DllImport("user32.dll",CharSet=CharSet.Unicode)] public static extern IntPtr SendMessage(IntPtr h,int msg,int n,string s);
    [DllImport("user32.dll",CharSet=CharSet.Unicode)] public static extern IntPtr SendMessage(IntPtr h,int msg,int n,StringBuilder s);
    [DllImport("user32.dll")] public static extern int GetMenuItemCount(IntPtr menu);
    [DllImport("user32.dll",CharSet=CharSet.Unicode)] public static extern int GetMenuString(IntPtr menu,int n,StringBuilder s,int len,int flags);
    [DllImport("user32.dll")] public static extern int GetMenuState(IntPtr menu,int n,int flags);
    [DllImport("user32.dll")] public static extern uint GetMenuItemID(IntPtr menu,int n);
}
'@
$ui=[Windows.Automation.AutomationElement]
$all=[Windows.Automation.Condition]::TrueCondition
$desc=[Windows.Automation.TreeScope]::Descendants
function Assert-Interactive {
    [IntPtr]$buffer=[IntPtr]::Zero
    [int]$size=0
    if (![ReportDesktop]::WTSQuerySessionInformation([IntPtr]::Zero,-1,8,[ref]$buffer,[ref]$size)) {
        throw 'Interactive desktop unavailable. Cannot verify the session.'
    }
    try {
        if ($size -ne 4 -or [Runtime.InteropServices.Marshal]::ReadInt32($buffer) -ne 0) {
            throw 'Interactive desktop unavailable. Reconnect to the VPS and recalculate.'
        }
    } finally {[ReportDesktop]::WTSFreeMemory($buffer)}
    $desktop=[ReportDesktop]::OpenInputDesktop(0,$false,257)
    if (!$desktop) { throw 'Interactive desktop unavailable or locked' }
    [void][ReportDesktop]::CloseDesktop($desktop)
}
function Assert-OtherHostsResponsive {
    $session=(Get-Process -Id $PID).SessionId
    foreach ($hostProcess in (Get-Process -Name MultiCharts64 -ErrorAction SilentlyContinue)) {
        if ($hostProcess.SessionId -ne $session) {continue}
        $h=$hostProcess.MainWindowHandle
        [UIntPtr]$reply=[UIntPtr]::Zero
        if (!$h -or [ReportDesktop]::IsHungAppWindow($h) -or
            [ReportDesktop]::SendMessageTimeout($h,0,[UIntPtr]::Zero,[IntPtr]::Zero,2,2000,[ref]$reply) -eq [IntPtr]::Zero) {
            throw 'Existing MultiCharts window needs manual inspection. No historical chart launched.'
        }
    }
}
function Wait-ReportElement([scriptblock]$read,[string]$label,[int]$seconds=12) {
    $until=[datetime]::UtcNow.AddSeconds($seconds)
    do {
        if ($proc.HasExited) {throw 'Historical process exited before report completion'}
        $value=& $read
        if ($value) {return $value}
        Start-Sleep -Milliseconds 300
    } while ([datetime]::UtcNow -lt $until)
    throw "Timed out waiting for $label"
}
function Get-OwnedForeground {
    $h=[ReportDesktop]::GetForegroundWindow()
    [int]$owner=0
    [void][ReportDesktop]::GetWindowThreadProcessId($h,[ref]$owner)
    if ($owner -eq $proc.Id) {return $ui::FromHandle($h)}
}
function Get-Dialog([string]$name) {
    $window=Get-OwnedForeground
    if ($window -and $window.Current.Name -eq $name) {return $window}
}
function Invoke-ReportControl($element) {
    $element.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
}
function Find-Control($window,[string]$class,[string]$name) {
    $items=@($window.FindAll($desc,$all) | Where-Object {
        $_.Current.ClassName -eq $class -and $_.Current.Name -eq $name -and !$_.Current.IsOffscreen })
    if ($items.Count -eq 1) {return $items[0]}
}
function Close-Historical {
    if (!$frame -or $proc.HasExited -or $frame.Current.ProcessId -ne $proc.Id -or $frame.Current.Name -ne $title) {return}
    for ($i=0; $i -lt 16 -and !$proc.HasExited; $i++) {
        $handle=[ReportDesktop]::GetLastActivePopup($hostHandle)
        if ($handle -eq [IntPtr]::Zero) {Start-Sleep -Milliseconds 300; continue}
        $dialog=$ui::FromHandle($handle)
        if ($dialog.Current.ProcessId -ne $proc.Id) {break}
        if ($dialog.Current.ClassName -eq '#32770' -and $dialog.Current.Name -eq 'MultiCharts .NET64') {
            $message=$dialog.FindAll($desc,$all) | Where-Object {$_.Current.Name -like "*close the workspace: $stem.*save the changes*"}
            $no=Find-Control $dialog 'Button' 'No'
            if (!$message -or !$no) {break}
            [void][ReportDesktop]::PostMessage([IntPtr]$no.Current.NativeWindowHandle,245,0,0)
        } elseif ($dialog.Current.Name -in @($title,'Save As','Export Backtest Report') -or
                  $dialog.Current.Name -like 'Backtesting Strategy Performance Report*') {
            [void][ReportDesktop]::PostMessage($handle,16,0,0)
        } else {break}
        Start-Sleep -Milliseconds 500
    }
}
$Workspace=(Resolve-Path -LiteralPath $Workspace).Path
$stem=[IO.Path]::GetFileNameWithoutExtension($Workspace)
if ($stem -notmatch '^AQHistoric_[a-f0-9]{32}$' -or (Get-FileHash -LiteralPath $Workspace).Hash -ne $Digest) {
    throw 'Historical workspace identity mismatch'
}
$text=[IO.File]::ReadAllText($Workspace,[Text.Encoding]::GetEncoding(28591))
if ($text -match '(?m)^\s*(ATOn|IsConnected|NeedActivateAT) = .True.|MCBroker' -or
    $text -notmatch "ATOn = 'False'" -or $text -notmatch "IsConnected = 'False'") {throw 'Unsafe workspace'}
$target=[IO.Path]::ChangeExtension($Workspace,'.xlsx')
if (Test-Path -LiteralPath $target) {throw 'Export already exists'}
$title="MultiCharts x .NET - $stem"
$exe=Join-Path $env:ProgramFiles 'TS Support\MultiCharts .NET64\MultiCharts64.exe'
Assert-Interactive
Assert-OtherHostsResponsive
$proc=Start-Process -FilePath $exe -ArgumentList ('"'+$Workspace+'"') -WindowStyle Hidden -PassThru
try {
    $frame=Wait-ReportElement {
        $proc.Refresh()
        if ($proc.MainWindowTitle -eq $title) {$ui::FromHandle($proc.MainWindowHandle)}
    } 'isolated historical workspace' 40
    Write-Output 'Workspace opened'
    $hostHandle=[IntPtr]$frame.Current.NativeWindowHandle
    if ($frame.Current.ProcessId -ne $proc.Id -or $frame.Current.Name -ne $title) {throw 'Unexpected workspace'}
    $chart=Wait-ReportElement {
        $items=@($frame.FindAll($desc,$all) | Where-Object {$_.Current.ClassName -eq 'ATL_MCMDIChildFrame'})
        if ($items.Count -eq 1 -and $items[0].Current.Name.StartsWith("$Symbol - $Minutes Minute")) {$items[0]}
    } 'expected symbol and timeframe'
    $until=[datetime]::UtcNow.AddSeconds($LoadSeconds)
    do {
        Start-Sleep -Milliseconds 1600
        Assert-Interactive
        if ([ReportDesktop]::GetForegroundWindow() -ne $hostHandle) {
            [void][ReportDesktop]::SetForegroundWindow($hostHandle)
            Start-Sleep -Milliseconds 400
        }
        if ([ReportDesktop]::GetForegroundWindow() -ne $hostHandle) {throw 'Historical desktop focus unavailable'}
        $rect=$chart.Current.BoundingRectangle
        if ($rect.Width -lt 300 -or $rect.Height -lt 170) {throw 'Chart not visible'}
        $point=New-Object ReportDesktop+Point
        $point.X=[int]($rect.Left+$rect.Width*.4)
        $point.Y=[int]($rect.Top+120)
        $child=[ReportDesktop]::WindowFromPoint($point)
        [int]$owner=0
        [void][ReportDesktop]::GetWindowThreadProcessId($child,[ref]$owner)
        if ($owner -ne $proc.Id) {throw 'Historical chart obscured'}
        [void][ReportDesktop]::ScreenToClient($child,[ref]$point)
        $xy=$point.X+65536*$point.Y
        [void][ReportDesktop]::PostMessage($child,516,2,$xy)
        [void][ReportDesktop]::PostMessage($child,517,0,$xy)
        $popup=Wait-ReportElement {
            $ui::RootElement.FindAll([Windows.Automation.TreeScope]::Children,$all) |
                Where-Object {$_.Current.ClassName -eq '#32768' -and $_.Current.ProcessId -eq $proc.Id} |
                Select-Object -First 1
        } 'chart menu' 4
        $menu=[ReportDesktop]::SendMessage([IntPtr]$popup.Current.NativeWindowHandle,481,0,[string]$null)
        $command=0
        for ($i=0;$i -lt [ReportDesktop]::GetMenuItemCount($menu);$i++){
            $name=[Text.StringBuilder]::new(256)
            [void][ReportDesktop]::GetMenuString($menu,$i,$name,256,1024)
            if ($name.ToString().Replace('&','').Trim() -match '^Strategy Performance Report(\s|$)' -and
                ([ReportDesktop]::GetMenuState($menu,$i,1024) -band 3) -eq 0) {
                $command=[ReportDesktop]::GetMenuItemID($menu,$i)
            }
        }
        if ($command -gt 0 -and $command -lt 65535) {
            $bounds=New-Object ReportDesktop+Rect
            if (![ReportDesktop]::GetMenuItemRect([IntPtr]::Zero,$menu,$i,[ref]$bounds)) {throw 'Report command bounds missing'}
            $point.X=($bounds.L+$bounds.R)/2
            $point.Y=($bounds.T+$bounds.B)/2
            $position=New-Object ReportDesktop+Point
            if (![ReportDesktop]::SetCursorPos($point.X,$point.Y) -or ![ReportDesktop]::GetCursorPos([ref]$position) -or
                $point.X -ne $position.X -or $point.Y -ne $position.Y -or
                [ReportDesktop]::WindowFromPoint($position) -ne [IntPtr]$popup.Current.NativeWindowHandle -or
                [ReportDesktop]::GetForegroundWindow() -ne $hostHandle -or
                [ReportDesktop]::GetMenuItemID($menu,$i) -ne $command) {throw 'Report menu lost focus'}
            [ReportDesktop]::mouse_event(2,0,0,0,[UIntPtr]::Zero)
            [ReportDesktop]::mouse_event(4,0,0,0,[UIntPtr]::Zero)
            break
        }
        [void][ReportDesktop]::PostMessage($child,31,0,0)
        [void][ReportDesktop]::PostMessage($hostHandle,31,0,0)
        Start-Sleep -Milliseconds 300
    } while ([datetime]::UtcNow -lt $until)
    if (!$command -or $command -ge 65535) {throw 'Report disabled or history unavailable'}
    Write-Output "Report menu command $command"
    $report=Wait-ReportElement {
        $fg=Get-OwnedForeground
        if ($fg -and $fg.Current.Name.StartsWith("Backtesting Strategy Performance Report : $Symbol - $Minutes Minute")) {$fg}
    } 'backtesting report' 20
    Write-Output 'Backtesting report opened'
    if ([ReportDesktop]::GetForegroundWindow() -ne [IntPtr]$report.Current.NativeWindowHandle) {throw 'Report lost focus'}
    [Windows.Forms.SendKeys]::SendWait('^s')
    $save=Wait-ReportElement {Get-Dialog 'Save As'} 'Excel Save As dialog'
    $edits=@($save.FindAll($desc,$all) | Where-Object {$_.Current.ClassName -eq 'Edit' -and $_.Current.AutomationId -in '1148','1001'})
    if ($edits.Count -ne 1) {throw 'No unique filename field'}
    $field=[IntPtr]$edits[0].Current.NativeWindowHandle
    [void][ReportDesktop]::SendMessage($field,12,0,$target)
    $path=[Text.StringBuilder]::new(1024)
    [void][ReportDesktop]::SendMessage($field,13,1024,$path)
    if ($path.ToString() -ne $target) {throw 'File name verification failed'}
    Write-Output 'Workbook destination verified'
    $button=Find-Control $save 'Button' 'Save'
    if (!$button) {throw 'Missing Save button'}
    [void][ReportDesktop]::PostMessage([IntPtr]$button.Current.NativeWindowHandle,245,0,0)
    $export=Wait-ReportElement {Get-Dialog 'Export Backtest Report'} 'report sections'
    Invoke-ReportControl (Find-Control $export 'Button' 'Check All')
    Invoke-ReportControl (Find-Control $export 'Button' 'Next')
    Write-Output 'Exporting report sections'
    $null=Wait-ReportElement {
        if (Test-Path -LiteralPath $target) {
            try { $stream=[IO.File]::Open($target,'Open','Read','None'); $stream.Dispose(); $true } catch [IO.IOException] {}
        }
    } 'completed Excel workbook' 70
} catch {
    Write-Output $_.Exception.Message
    throw
} finally {
    Close-Historical
    if (!$proc.WaitForExit(15000)) {throw "Historical process $($proc.Id) needs manual inspection"}
}
