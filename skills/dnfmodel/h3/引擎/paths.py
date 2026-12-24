"""所有路径从这里出. 程序(ROOT)随 Skill 安装, 只读, 任何命令都不往里写; 数据(HOME)由 XGY_HOME 指定.
机器上的路径只写在 配置.json, 别处不许出现盘符.
环境变量: XGY_HOME 数据文件夹  XGY_SAY 玩家看到的命令写法, 如 dnfmodel h3  XGY_GAME dnfmodel 已知的 DNF 位置"""
import os,sys,json,time
from pathlib import Path
sys.dont_write_bytecode=True
for _k in('PYTHONPATH','PYTHONHOME'): os.environ.pop(_k,None)      # 别的软件留下的 Python 设置不带进来
os.environ['PYTHONNOUSERSITE']='1'
def 改口(s):
    """打印时把“新工艺.cmd 某某”换成玩家实际用的写法. 每个子进程导入本文件时各自装上"""
    say,w=os.environ.get('XGY_SAY','').strip(),getattr(s,'write',None)
    if say and w and not getattr(s,'改过口',False):
        try: s.write=lambda t:w(t.replace('新工艺.cmd ',say+' ')); s.改过口=True
        except AttributeError: pass
for _s in(sys.stdout,sys.stderr): 改口(_s)
class 人话(SystemExit):
    """给人看的错误: 只打印这句话, 不打印代码堆栈"""
    def __init__(s,t): super().__init__('✗ '+t)
ROOT=Path(__file__).resolve().parent.parent; ENG=ROOT/'引擎'      # 程序在这里, 只读
_h=os.environ.get('XGY_HOME','').strip()
if not _h and (ROOT.parent/'SKILL.md').is_file(): raise 人话('这份程序是随 Skill 装的，数据要放在别处，不能直接运行。请用：dnfmodel h3 '+(sys.argv[1] if len(sys.argv)>1 else '帮助'))
HOME=Path(_h).expanduser().resolve() if _h else ROOT      # 数据文件夹: 配置.json、工作区、运行环境. 单独的一份工具包没设 XGY_HOME 时和程序放一起
CONF=HOME/'配置.json'
def load():
    try: return json.loads(CONF.read_text('utf-8-sig'))
    except FileNotFoundError: return {}      # 没有配置就全部按“自动”
    except ValueError as e: raise 人话(f'配置.json 写坏了（第 {getattr(e,"lineno","?")} 行附近）。路径里的反斜杠请改成 / 。')
C=load()
def val(k,d=None): v=C.get(k,'自动'); return d if v in('自动','',None) else v
def p(v): v=Path(os.path.expandvars(str(v))); return v if v.is_absolute() else (HOME/v)
WORK=p(val('工作区','工作区')).resolve(); PORT=int(val('端口',8288))
LONG=100      # 数据文件夹的路径超过这么长, 运行环境就改放同一个盘的根目录: 里面最长的文件有 143 个字, 加起来不能超过 Windows 默认的 260
def envdir():
    """工具自己装的 ComfyUI/Python/模型 放这里"""
    v=val('安装目录'); q=p(v or '运行环境').resolve(); return q if v or len(str(HOME))<=LONG or q.exists() else Path(HOME.anchor)/'DNF新工艺运行环境'
def core(need=True):
    v=val('ComfyUI'); q=p(v) if v else envdir()/'ComfyUI'
    if (q/'main.py').is_file(): return q
    if need: raise 人话(f'没找到 ComfyUI（{q}）。运行：新工艺.cmd 安装；机器上已有的话，在 配置.json 的“ComfyUI”里填 main.py 所在的文件夹。')
def comfy_python(need=True):
    """ComfyUI 用的 Python. 工具自己装的这份先于 ComfyUI 装好, 装好就能画定妆"""
    v=val('Python'); c=core(False); e=envdir()/'python'; L=[p(v)] if v else [e/'python.exe',e/'Scripts/python.exe'] if not val('ComfyUI') else [c/'.venv/Scripts/python.exe',c/'venv/Scripts/python.exe',c.parent/'python_embeded/python.exe'] if c else []
    q=next((x for x in L if x.is_file()),None)
    if q or not need: return q
    raise 人话('没找到 ComfyUI 用的 Python。运行：新工艺.cmd 安装；或在 配置.json 的“Python”里填 python.exe 的完整路径。')
def models(): v=val('模型目录'); return p(v) if v else (core(False) or envdir()/'ComfyUI')/'models' if val('ComfyUI') else envdir()/'模型'
def game(need=True):
    """本机 DNF 的 ImagePacks2, 只读. 先用 配置.json 填的; 填的失效了(游戏搬过家)再用 dnfmodel 知道的; 都没有才去常见位置找"""
    use_dnf(); import dnf_paths as D; os.environ.pop(D.ENV,None); L=[v for v in(val('游戏ImagePacks2'),os.environ.get('XGY_GAME')) if v]; err=None
    for v in L or [None]:
        try: g=D.resolve_game(p(v) if v else None); os.environ[D.ENV]=str(g); return g
        except D.GamePathError as e: err=err or e
    if need: raise 人话(str(err)+' 找到后填进 配置.json 的“游戏ImagePacks2”。')
def use_dnf():
    os.environ['DNFMODEL_HOME']=str(WORK/'打包配置')
    if str(ENG/'dnf') not in sys.path: sys.path.insert(0,str(ENG/'dnf'))
ROLEDIRS=[WORK/'角色配置',HOME/'角色']      # 角色配置放工作区(不上传); 旧位置 角色/ 也认
def roles():
    o={}
    for b in ROLEDIRS:
        for x in sorted(b.iterdir()) if b.is_dir() else []:
            if (x/'角色.json').is_file(): o.setdefault(x.name,x)
    return [o[k] for k in sorted(o)]
def role_dir(name):
    d=next((b/name for b in ROLEDIRS if (b/name/'角色.json').is_file()),ROLEDIRS[0]/name)
    if not (d/'角色.json').is_file():
        raise 人话(f'没有叫“{name}”的角色。现有：'+('、'.join(x.name for x in roles()) or '一个都没有')+'。新建用：新工艺.cmd 新建 角色名 --职业 女法师 --英文 my_role')
    return d
def _等(go):
    """别的进程正好开着这个文件时 Windows 不让读或不让换(比如一边录一边看进度). 等一下再试, 最多 2 秒"""
    for i in range(41):
        try: return go()
        except PermissionError:
            if i==40: raise
            time.sleep(.05)
def jload(f): return json.loads(_等(lambda:Path(f).read_text('utf-8-sig')))
def jsave(f,o,indent=1):
    f=Path(f); f.parent.mkdir(parents=True,exist_ok=True); t=Path(f'{f}.{os.getpid()}.tmp'); t.write_text(json.dumps(o,ensure_ascii=False,indent=indent),'utf-8')
    try: _等(lambda:os.replace(t,f))
    except OSError: t.unlink(missing_ok=True); raise
def rel(f):
    """记录里只写相对路径, 免得把本机路径带走"""
    f=Path(f).resolve()
    for b,t in((WORK,'工作区'),(HOME,''),(ROOT,'')):
        if f.is_relative_to(b): return (t+'/' if t else '')+f.relative_to(b).as_posix()
    return f.name
