param(
  [Parameter(Mandatory=$true)][string]$Action,
  [string]$AppName = ""
)
$ErrorActionPreference = 'Stop'

Add-Type -AssemblyName System.Windows.Forms
Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class Win32Ctl {
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hWnd);
  [DllImport("user32.dll")] public static extern bool IsZoomed(IntPtr hWnd);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr hWnd, IntPtr after, int x, int y, int cx, int cy, uint flags);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint pid);
}
"@

function Get-TitledWindows {
  Get-Process -ErrorAction SilentlyContinue |
    Where-Object { $_.MainWindowTitle -ne "" -and $_.MainWindowHandle -ne [IntPtr]::Zero } |
    Select-Object Id, ProcessName, MainWindowTitle, MainWindowHandle
}

function Find-Window([string]$Name) {
  $wins = @(Get-TitledWindows)
  if ($Name) {
    $exact = @($wins | Where-Object { $_.ProcessName -ieq $Name })
    if ($exact.Count -gt 0) { return $exact[0] }
    $hit = @($wins | Where-Object { $_.ProcessName -like "*$Name*" -or $_.MainWindowTitle -like "*$Name*" })
    if ($hit.Count -gt 0) { return $hit[0] }
    return $null
  }
  $hwnd = [Win32Ctl]::GetForegroundWindow()
  if ($hwnd -eq [IntPtr]::Zero) { return $null }
  $pid2 = [uint32]0
  [void][Win32Ctl]::GetWindowThreadProcessId($hwnd, [ref]$pid2)
  $p = Get-Process -Id $pid2 -ErrorAction SilentlyContinue
  if (-not $p -or -not $p.MainWindowTitle) { return $null }
  return $p
}

function Out-Json($obj) { $obj | ConvertTo-Json -Compress -Depth 4 }

try {
  if ($Action -eq 'list') {
    $items = @(Get-TitledWindows | ForEach-Object {
      [pscustomobject]@{
        process = $_.ProcessName
        title   = $_.MainWindowTitle
        iconic  = [Win32Ctl]::IsIconic($_.MainWindowHandle)
        zoomed  = [Win32Ctl]::IsZoomed($_.MainWindowHandle)
      }
    })
    Out-Json ([pscustomobject]@{ ok = $true; action = 'list'; windows = $items })
    exit 0
  }

  $w = Find-Window $AppName
  if (-not $w) {
    $label = if ($AppName) { $AppName } else { '(window depan)' }
    Out-Json ([pscustomobject]@{ ok = $false; action = $Action; app = $label; message = "Window '$label' tidak ditemukan" })
    exit 0
  }
  if (-not $AppName -and $w.MainWindowTitle -like '*J.A.R.V.I.S*') {
    Out-Json ([pscustomobject]@{ ok = $false; action = $Action; app = $w.ProcessName; message = 'Itu window dashboard Jarvis sendiri — tidak saya sentuh' })
    exit 0
  }

  $hwnd = $w.MainWindowHandle
  $detail = ''
  switch ($Action) {
    'minimize' {
      [void][Win32Ctl]::ShowWindow($hwnd, 6)
      Start-Sleep -Milliseconds 350
      $verified = [Win32Ctl]::IsIconic($hwnd)
      $detail = "IsIconic=$verified"
    }
    'maximize' {
      [void][Win32Ctl]::ShowWindow($hwnd, 3)
      Start-Sleep -Milliseconds 350
      $verified = [Win32Ctl]::IsZoomed($hwnd)
      $detail = "IsZoomed=$verified"
    }
    'restore' {
      [void][Win32Ctl]::ShowWindow($hwnd, 9)
      [void][Win32Ctl]::SetForegroundWindow($hwnd)
      Start-Sleep -Milliseconds 350
      $verified = -not [Win32Ctl]::IsIconic($hwnd)
      $detail = "IsIconic=$([Win32Ctl]::IsIconic($hwnd))"
    }
    'snapLeft' {
      if ([Win32Ctl]::IsIconic($hwnd)) { [void][Win32Ctl]::ShowWindow($hwnd, 9); Start-Sleep -Milliseconds 250 }
      $wa = [System.Windows.Forms.Screen]::FromHandle($hwnd).WorkingArea
      $half = [int]($wa.Width / 2)
      [void][Win32Ctl]::SetWindowPos($hwnd, [IntPtr]::Zero, $wa.X, $wa.Y, $half, $wa.Height, 0x0040)
      Start-Sleep -Milliseconds 350
      $verified = -not [Win32Ctl]::IsIconic($hwnd)
      $detail = "left=$($wa.X) width=$half"
    }
    'snapRight' {
      if ([Win32Ctl]::IsIconic($hwnd)) { [void][Win32Ctl]::ShowWindow($hwnd, 9); Start-Sleep -Milliseconds 250 }
      $wa = [System.Windows.Forms.Screen]::FromHandle($hwnd).WorkingArea
      $half = [int]($wa.Width / 2)
      [void][Win32Ctl]::SetWindowPos($hwnd, [IntPtr]::Zero, $wa.X + $half, $wa.Y, $wa.Width - $half, $wa.Height, 0x0040)
      Start-Sleep -Milliseconds 350
      $verified = -not [Win32Ctl]::IsIconic($hwnd)
      $detail = "left=$($wa.X + $half) width=$($wa.Width - $half)"
    }
    'focus' {
      [void][Win32Ctl]::SetForegroundWindow($hwnd)
      Start-Sleep -Milliseconds 300
      $verified = ([Win32Ctl]::GetForegroundWindow() -eq $hwnd)
      $detail = "foreground=$verified"
    }
    default {
      Out-Json ([pscustomobject]@{ ok = $false; action = $Action; message = "Aksi tidak dikenal: $Action" })
      exit 0
    }
  }

  Out-Json ([pscustomobject]@{
    ok = [bool]$verified; action = $Action; app = $w.ProcessName;
    title = $w.MainWindowTitle; detail = $detail; verified = [bool]$verified
  })
} catch {
  Out-Json ([pscustomobject]@{ ok = $false; action = $Action; message = $_.Exception.Message })
}
