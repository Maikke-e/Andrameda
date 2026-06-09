# ============================================
# Monitor Manager - Control monitor power state
# ============================================

import logging
import ctypes
import subprocess
import sys
import tempfile
import os
from typing import Tuple

logger = logging.getLogger(__name__)

def turn_off_monitor() -> Tuple[bool, str]:
    """
    Turn off monitor power without putting computer to sleep.
    
    Uses Windows API to turn off display while keeping system active.
    
    Returns:
        Tuple of (success, message)
    """
    if sys.platform != 'win32':
        return False, "[ERR] This command is Windows only"
    
    # Method 1: Direct ctypes (most reliable, non-blocking)
    try:
        result = ctypes.windll.user32.SendMessageW(
            -1,  # HWND_BROADCAST (-1 = 0xFFFFFFFF)
            0x0112,  # WM_SYSCOMMAND
            0x0000F140,  # SC_MONITORPOWER  
            2  # POWER_OFF
        )
        logger.info(f"Monitor off via ctypes SendMessageW, result: {result}")
        return True, "[OK] Monitor off command sent. Check Windows Power Options if monitor did not turn off."
    except Exception as e:
        logger.error(f"ctypes SendMessageW method failed: {e}")
    
    # Method 2: rundll32 via cmd start (non-blocking)
    try:
        subprocess.Popen(
            'cmd /c "start /min rundll32.exe user32.dll,MonitorOff"',
            shell=True
        )
        logger.info("Monitor off via rundll32")
        return True, "[OK] Monitor off command sent via rundll32."
    except Exception as e:
        logger.error(f"rundll32 method failed: {e}")
    
    # Method 3: PowerShell with temp script
    try:
        ps_script = 'Add-Type -MemberDefinition "[DllImport(\\"user32.dll\\")]public static extern int SendMessage(int hWnd,int Msg,int wParam,int lParam);" -Name MonitorApi -Namespace Win32; [Win32.MonitorApi]::SendMessage(-1,274,61568,2)'
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.ps1', delete=False, encoding='utf-8') as f:
            f.write(ps_script)
            script_path = f.name
        
        try:
            subprocess.Popen(
                ['powershell', '-NoProfile', '-WindowStyle', 'Hidden', '-ExecutionPolicy', 'Bypass', '-File', script_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            logger.info("Monitor off via PowerShell script")
        finally:
            os.unlink(script_path)
            
        return True, "[OK] Monitor off command sent via PowerShell."
        
    except Exception as e:
        logger.error(f"PowerShell script method failed: {e}")
    
    return False, "[ERR] All monitor off methods failed."

def is_windows_system() -> bool:
    """Check if running on Windows"""
    return sys.platform == 'win32'