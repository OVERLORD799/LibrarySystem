using namespace System.Windows.Automation
#requires -Version 7.0
# Drive Qt through Windows UI Automation. Only inspect windows belonging to the process created by the harness.
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes,System.Drawing.Common
Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Text;
using System.Runtime.InteropServices;
public static class LibraryTestWindow {
    delegate bool Enumerate(IntPtr hwnd, IntPtr data);
    [DllImport("user32.dll")] static extern bool EnumWindows(Enumerate fn, IntPtr data);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr win);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr win, out int process);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr win, StringBuilder text, int size);
    [DllImport("user32.dll")] static extern bool GetClientRect(IntPtr win, out Rect rect);
    [DllImport("user32.dll")] public static extern IntPtr SetThreadDpiAwarenessContext(IntPtr value);
    [DllImport("user32.dll")] public static extern uint GetDpiForWindow(IntPtr win);
    [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr win, IntPtr dc, uint mode);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern bool PostMessage(IntPtr win, uint msg, IntPtr w, IntPtr l);
    [StructLayout(LayoutKind.Sequential)] public struct Rect { public int Left,Top,Right,Bottom; }
    public static bool Owns(IntPtr win, int expected) {
        int id;
        return IsWindowVisible(win) && GetWindowThreadProcessId(win, out id) != 0 && expected == id;
    }
    public static Dictionary<IntPtr,string> List(int expected) {
        var found = new Dictionary<IntPtr,string>();
        EnumWindows((win, ignored) => {
            if (Owns(win,expected)) {
                var value = new StringBuilder(512);
                GetWindowText(win,value,value.Capacity);
                found[win]=value.ToString();
            }
            return true;
        }, IntPtr.Zero);
        return found;
    }
    public static Rect Size(IntPtr win) {
        Rect rect;
        if (!GetClientRect(win, out rect)) throw new InvalidOperationException("Missing test window");
        return rect;
    }
    [StructLayout(LayoutKind.Sequential)] struct Point { public int X,Y; }
    [DllImport("user32.dll")] static extern bool ScreenToClient(IntPtr win, ref Point location);
    // Direct the click to the Qt window containing the accessible element, without moving the desktop cursor.
    public static IntPtr Popup(int process, int x, int y) {
        // Qt owns a separate HWND for the open options list. Restrict hit testing to this client.
        foreach (var item in List(process)) {
            var p = new Point { X=x, Y=y };
            var size = Size(item.Key);
            if (ScreenToClient(item.Key,ref p) && p.X>=0 && p.Y>=0 && p.X<size.Right && p.Y<size.Bottom)
                return item.Key;
        }
        throw new InvalidOperationException("No client popup");
    }
    public static void Click(int process, IntPtr handle, int x, int y) {
        var p = new Point { X=x, Y=y };
        var size = Size(handle);
        if (!Owns(handle,process) || !ScreenToClient(handle,ref p)
            || p.X<0 || p.Y<0 || p.X>=size.Right || p.Y>=size.Bottom)
            throw new InvalidOperationException("Control outside the visible client area");
        IntPtr position = (IntPtr)((p.Y<<16)|p.X);
        if (!PostMessage(handle,0x0200,IntPtr.Zero,position) ||
            !PostMessage(handle,0x0201,(IntPtr)1,position) ||
            !PostMessage(handle,0x0202,IntPtr.Zero,position))
            throw new InvalidOperationException("Window input failed");
    }
    public static void Close(int process, IntPtr handle) {
        if (!Owns(handle,process) || !PostMessage(handle,0x0010,IntPtr.Zero,IntPtr.Zero))
            throw new InvalidOperationException("Cannot close unowned window");
    }
}
'@
function Wait-UiResult([string]$Description,[scriptblock]$Action,[int]$Seconds=9) {
    $limit=[DateTime]::UtcNow.AddSeconds($Seconds)
    do {
        if ($client.HasExited) {throw "Client exited while waiting for $Description"}
        try {
            $item=& $Action
            if ($item) {return $item}
        } catch [ElementNotAvailableException] { }
        Start-Sleep -Milliseconds 85
    } while ([DateTime]::UtcNow -lt $limit)
    throw "Timeout waiting for $Description"
}
function Wait-UiWindow([string]$Caption) {
    $window=Wait-UiResult "window $Caption" {
        foreach ($pair in [LibraryTestWindow]::List($client.Id).GetEnumerator()) {
            if ($pair.Value -ceq $Caption) {
                $element=[AutomationElement]::FromHandle($pair.Key)
                if ($element -and $element.Current.ProcessId -eq $client.Id) {return $element}
            }
        }
    }
    return $window
}
function Find-UiObject($Parent,[string]$Id,[string]$Type) {
    $typeId=[ControlType]::$Type
    $kind=[PropertyCondition]::new([AutomationElement]::ControlTypeProperty,$typeId)
    foreach ($item in $Parent.FindAll([TreeScope]::Descendants,$kind)) {
        $idText=$item.Current.AutomationId
        if ($idText.EndsWith(".$Id") -and !$item.Current.IsOffscreen) {return $item}
    }
}
function Get-UiObject($Parent,[string]$Id,[string]$Type='Button') {
    Wait-UiResult "enabled $Type $Id" {
        $found=Find-UiObject $Parent $Id $Type
        if ($found -and $found.Current.IsEnabled) {return $found}
    }
}
function Invoke-UiAction($Parent,[string]$Id,[string]$Type='Button') {
    $item=Get-UiObject $Parent $Id $Type
    $item.GetCurrentPattern([InvokePattern]::Pattern).Invoke()
    # Qt maps UIA invoke to animateClick. Do not read a previous page while its click is still pending.
    Start-Sleep -Milliseconds 160
}
function Set-UiInput($Parent,[string]$Id,[string]$Content,[switch]$Private) {
    $item=Get-UiObject $Parent $Id Edit
    if ($item.Current.IsPassword -ne [bool]$Private) {throw "Input type mismatch $Id"}
    $pattern=$item.GetCurrentPattern([ValuePattern]::Pattern)
    $pattern.SetValue($Content)
    if (!$Private -and $pattern.Current.Value -cne $Content) {throw "Value did not persist $Id"}
}
function Wait-UiLabel($Parent,[string]$Id,[string]$Pattern) {
    [void](Wait-UiResult "text $Id" {
        $label=Find-UiObject $Parent $Id Text
        if ($label -and $label.Current.Name -match $Pattern) {return $label}
    })
}
function Wait-UiCell($Parent,[string]$Caption) {
    $value=[PropertyCondition]::new([AutomationElement]::NameProperty,$Caption)
    $kind=[PropertyCondition]::new([AutomationElement]::ControlTypeProperty,[ControlType]::DataItem)
    $both=[AndCondition]::new($value,$kind)
    Wait-UiResult "table cell $Caption" { $Parent.FindFirst([TreeScope]::Descendants,$both) }
}
function Select-UiCell($Parent,[string]$Caption) {
    $cell=Wait-UiCell $Parent $Caption
    $selection=$cell.GetCurrentPattern([SelectionItemPattern]::Pattern)
    Invoke-UiPointer $Parent $cell
    [void](Wait-UiResult 'selected row' { $selection.Current.IsSelected })
}
function Open-UiPage($Parent,[int]$Index,[string]$Label) {
    Invoke-UiAction $Parent "nav$Index" CheckBox
    Wait-UiLabel $Parent pageTitle ('^'+[regex]::Escape($Label)+'$')
    if ($Index) {Wait-UiLabel $Parent rowCount '^共 [0-9]+ 条$'}
}
function Close-UiDialog($Dialog,[string]$Button) {
    $handle=[IntPtr]$Dialog.Current.NativeWindowHandle
    if ($Button) { Invoke-UiAction $Dialog $Button } else { [LibraryTestWindow]::Close($client.Id,$handle) }
    [void](Wait-UiResult 'dialog close' { ![LibraryTestWindow]::Owns($handle,$client.Id) })
}
function Save-UiCapture($Window,[string]$Name) {
    if ($Name -cnotmatch '^[a-z0-9_]+$') {throw 'Invalid artifact name'}
    $handle=[IntPtr]$Window.Current.NativeWindowHandle
    if (![LibraryTestWindow]::Owns($handle,$client.Id)) {throw 'Unexpected window owner'}
    Start-Sleep -Milliseconds 320
    $scale=[LibraryTestWindow]::SetThreadDpiAwarenessContext([IntPtr](-4))
    try {
        $size=[LibraryTestWindow]::Size($handle)
        $bitmap=[Drawing.Bitmap]::new($size.Right,$size.Bottom,[Drawing.Imaging.PixelFormat]::Format24bppRgb)
        $graphics=[Drawing.Graphics]::FromImage($bitmap)
        $dc=$graphics.GetHdc()
        try {
            if (![LibraryTestWindow]::PrintWindow($handle,$dc,3)) {throw 'PrintWindow failed'}
        } finally { $graphics.ReleaseHdc($dc); $graphics.Dispose() }
        $bitmap.Save((Join-Path $captures "$Name.png"),[Drawing.Imaging.ImageFormat]::Png)
        Write-Output "CAPTURE $Name $($size.Right)x$($size.Bottom) dpi=$([LibraryTestWindow]::GetDpiForWindow($handle))"
    } finally {
        if ($bitmap) {$bitmap.Dispose()}
        [void][LibraryTestWindow]::SetThreadDpiAwarenessContext($scale)
    }
}

function Invoke-UiPointer($Window,$Item) {
    $context=[LibraryTestWindow]::SetThreadDpiAwarenessContext([IntPtr](-4))
    try {
        $point=$Item.Current.BoundingRectangle
        if ($point.Width -lt 1 -or $point.Height -lt 1 -or $Item.Current.IsOffscreen) {throw 'No on-screen control'}
        [LibraryTestWindow]::Click($client.Id,$Window.Current.NativeWindowHandle,
            [int]($point.X+$point.Width/2),[int]($point.Y+$point.Height/2))
    } finally { [void][LibraryTestWindow]::SetThreadDpiAwarenessContext($context) }
}

function Select-UiOption($Window,[string]$Id,[string]$Caption) {
    $box=Get-UiObject $Window $Id ComboBox
    $expand=$box.GetCurrentPattern([ExpandCollapsePattern]::Pattern)
    $expand.Expand()
    $text=[PropertyCondition]::new([AutomationElement]::NameProperty,$Caption)
    $option=Wait-UiResult "dropdown item $Caption" {
        $result=$box.FindFirst([TreeScope]::Descendants,$text)
        if ($result -and !$result.Current.IsOffscreen) {return $result}
    }
    Start-Sleep -Milliseconds 220
    $context=[LibraryTestWindow]::SetThreadDpiAwarenessContext([IntPtr](-4))
    try {
        $point=$option.Current.BoundingRectangle
        $x=[int]($point.X+$point.Width/2)
        $y=[int]($point.Y+$point.Height/2)
        $popup=[LibraryTestWindow]::Popup($client.Id,$x,$y)
        if ($popup -eq $Window.Current.NativeWindowHandle) {throw 'Dropdown did not open'}
        [LibraryTestWindow]::Click($client.Id,$popup,$x,$y)
    } finally { [void][LibraryTestWindow]::SetThreadDpiAwarenessContext($context) }
    [void](Wait-UiResult 'dropdown closed' { $expand.Current.ExpandCollapseState -eq [ExpandCollapseState]::Collapsed })
}
