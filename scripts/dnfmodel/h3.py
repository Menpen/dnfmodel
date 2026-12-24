"""dnfmodel h3 <命令 …>: every command of the new workflow, run by the program that ships in the skill.

Arguments go through untouched (--json, --帮助 and -h included), the output is the program's own and appears as it is written,
and its exit code is returned. The player's data is in the folder craft.py finds. The first command that writes something
there creates it; from then on it is registered. A command that only reads leaves nothing behind.
"""
from __future__ import annotations

import argparse
import subprocess
import sys

from . import craft
from .common import UserError

# These answer without the data folder, so they also work while its drive is unplugged.
ANYWHERE = {"帮助", "命令", "用法", "help", "-h", "--help", "--帮助", "判断", "分流", "分流判断", "职业", "职业列表", "看职业"}


def register(add):
    sp = add("h3", cmd_h3, "新工艺的全部命令（中文），参数原样交给随 Skill 安装的程序。先看 dnfmodel h3 帮助", json_flag=False)
    sp.add_argument("args", nargs="*", metavar="命令 …", help="例如：判断 --职业 女法师，安装，新建 我的角色 --职业 女法师 --英文 my_role")
    # argparse would take --json and -h for itself.
    sp.parse_known_args = lambda args=None, namespace=None: (argparse.Namespace(args=list(args or []), func=cmd_h3), [])
    return sp


def cmd_h3(a):
    place = craft.locate()
    where = craft.program(place) if place.path else None
    if not where:
        raise UserError("这次设成了不用新工艺（环境变量 DNFMODEL_CRAFT_KIT=none）。" if not place.path
                        else "新工艺的程序不完整。运行 npx -y dnfmodel setup 重新安装。")
    args = [("帮助" if v == "--帮助" else v) for v in a.args[:1]] + a.args[1:]
    home = place.path
    if place.gone:
        if args and args[0] not in ANYWHERE:
            raise UserError(f"登记的数据文件夹找不到了：{home}\n它在移动硬盘上就先接好硬盘再试。搬过家就运行 dnfmodel craft --set 新位置。"
                            "确定不要了就运行 dnfmodel craft --forget，会换个位置重新下载。")
        home = craft.suggest()
    process = subprocess.Popen([sys.executable, "-X", "utf8", "-u", str(where / craft.ENTRY), *args], env=craft.environ(home))
    while True:
        try:
            code = process.wait()
            break
        except KeyboardInterrupt:  # the program got the same Ctrl+C and is closing its own work
            continue
    # A suggested folder contained no data when we started. Register it only after the first write.
    # An existing toolkit that was merely discovered must never become a trusted program via this command.
    if place.source == "suggested" and craft.is_data(home):
        craft.adopt(home)
        print(f"新工艺的数据都放在 {home}（已登记）。想换地方：dnfmodel craft --set 新的文件夹", file=sys.stderr)
    return code
