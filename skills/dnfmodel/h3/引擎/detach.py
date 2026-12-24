"""起一个和当前窗口、当前对话都无关的进程: 命令返回、窗口关掉以后它接着跑. 只用标准库"""
from paths import *
import subprocess
KEEP=('XGY_','HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','NO_PROXY','PYTHONDONTWRITEBYTECODE')
def pack(f):
    """由系统代起的进程不带现在的环境变量, 要用的写进文件 f, 那边一开头读回来. 只写这几样, 别的(可能有密钥)不落盘"""
    jsave(f,{k:v for k,v in os.environ.items() if k.upper().startswith(KEEP)}); return f
def start(a):
    """a: 命令行. 返回 True = 完全脱离; False = 系统不让脱离, 只能留在当前窗口下, 窗口关了它可能会停"""
    n=subprocess.DEVNULL; a=[str(x) for x in a]; pop=lambda w:subprocess.Popen(a,stdin=n,stdout=n,stderr=n,cwd=str(HOME),creationflags=0x08000200|w)      # 不开窗口, 不吃当前窗口的 Ctrl+C
    try: pop(0x01000000); return True      # 脱离当前作业. Codex 之类的会把命令关在一个作业里, 命令一返回就全部结束
    except OSError: pass
    ps='$s=New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ShowWindow=[uint16]0}; $r=Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine=$env:XGY_RUN;CurrentDirectory=$env:XGY_DIR;ProcessStartupInformation=$s}; exit [int]$r.ReturnValue'
    try:
        if subprocess.run(['powershell','-NoProfile','-NonInteractive','-Command',ps],env=dict(os.environ,XGY_RUN=subprocess.list2cmdline(a),XGY_DIR=str(HOME)),stdin=n,capture_output=True,timeout=60,creationflags=0x08000000).returncode==0: return True
    except (OSError,subprocess.TimeoutExpired): pass
    pop(0); return False
