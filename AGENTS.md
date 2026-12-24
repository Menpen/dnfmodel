# 用 Codex 制作 DNF 角色补丁

玩家负责发图、选职业和看动作。你负责准备环境、找资源、生成小样、开审核页、处理反馈和导出。回复先说玩家现在能看到什么。不要把脚本、目录结构或一串命令当作玩家的作业。

**dnfmodel**　本仓库也是可独立安装的 Skill（`skills/dnfmodel/`，`npx -y dnfmodel` 安装）。在仓库里同样可以用它的命令层：`& $PY -X utf8 scripts/dnfmodel_cli.py <命令>`（`craft`、`h3`、`style`、`draw`、`projects`、`resume`、`status`、`snapshot`、`export` 等），下文写作 `dnfmodel`。仓库本身就是工作区，历史工程不受影响。改了 `scripts/` 或 kit 后运行 `python scripts/build_dnfmodel_skill.py` 重新生成 Skill，见 [docs/dnfmodel/architecture.md](docs/dnfmodel/architecture.md)。

**最短流程**　玩家发一张图 → `dnfmodel craft` 判断走哪条路 → 画一组定妆，玩家自己挑 → 先给几个动作看看（新工艺试录两段，旧工艺做四组小样）→ 玩家确认后做完全部 → 复查和改图 → 导出 NPK 和对比 GIF。每次交付给玩家看的是可打开的页面、图片或成品。以下检查由你自己执行。

## 先选做法

新角色先运行 `dnfmodel craft --role <职业> --name <角色名> --json`。

- `route` 为 `new`：走新工艺，本机照原版动作录，再落成像素。读 [新工艺说明](skills/dnfmodel/references/video-craft.md)，命令是 `dnfmodel h3 <中文命令>`，玩家只在四处停下（同意下载、挑定妆、看试录、验收成品）。第一次要下载约 37GB 并接受模型许可，**必须玩家本人同意**。下面“先定妆……”和“两种反馈”两节里的命令不用于这些角色。
- `route` 为 `old`：走旧工艺，照下面做。`tell_player` 为真时把 `reason` 用一句话告诉玩家。
- 已有工程按原来的工艺接着做，不切换。
- 画图、看图、查帧、小修都有现成命令，别自己写 py。

## 收到图片时

- 先读 [.claude/skills/dnf-character-patch/SKILL.md](.claude/skills/dnf-character-patch/SKILL.md)。目标职业和参考图已给就直接开始，缺职业时问一句。只给一张正面图也能打样。用已有图片确定外观，其他角度按设计推断，避免要求玩家补三视图。先查看当前工程和已有问题单，续作不重复建项。
- 从本仓库根目录调用 `& '.\打开补丁工作台.cmd' --check`。它检查环境，首次可能联网在本目录装依赖。用输出中 [PYTHON] 后的解释器作为 `$PY`。状态 0 表示就绪，2 表示游戏路径待定，3 表示运行环境有问题。不要从其他目录拷虚拟环境或账号配置。
- 找到一个客户端就使用。多个时列出候选让玩家选，找不到时请玩家从 WeGame 的游戏安装目录复制地址栏路径。收到路径后用 `& '.\打开补丁工作台.cmd' --game $游戏目录 --check` 验证保存。若当前会话有冲突的 DNF_IMAGEPACKS2，解释冲突并只在本次项目命令中按玩家选择处理。无需修改源码。缺客户端时可先整理人物特征和动作需求，不能把猜测当原版。没有单独授权不要启动游戏、安装补丁或写入游戏目录。
- 失败先自己排查项目层级、写权限、下载失败和 Python。不得为省事关闭安全检查、覆盖已有项目或切换到外部计费服务。此流程优先用会话内可用的图像能力，确认能出图再承诺。会话不能出图（如 Claude Code）就用 `dnfmodel draw` 调玩家电脑上的 Codex 桌面版，先说明会用玩家的 Codex 额度。独立收费接口按玩家明确授权和预算操作。

## 先定妆，再连播四组小样，再铺全套

- **定妆**：建好工程后 `dnfmodel style form <ID>` 建清单，照参考图填好（写法见 [画风](skills/dnfmodel/references/dnf-style.md)），`style draw <ID>` 一次画 4 张正面。把 `候选总图.png` 给玩家，**玩家自己挑，你不代选**，不满意就 `style draw <ID> --more` 再抽一组。`style pick <ID> <编号>`、`style back <ID>` 登记正背面，之后每张动作表都照它画。
- 新角色整身替换，先用 `& $PY -X utf8 scripts/character_catalog.py --json` 读本机职业、别名、主骨架与装备。告知玩家共享外观的影响范围，不能把转职名等同于独立职业包。新角色用独立、简短且不重复的英文 ID，按顺序登记。运行 `& $PY -X utf8 scripts/new_character.py $新ID --role $职业名 --name $角色名 --reference $附件图片路径`。需要指定装备时可加 --weapon。没有可读取的图片文件路径就暂省 --reference，仍使用对话附件，将来源及身份特征填入新建的 patch.json。该命令核对选定职业资源、整理原版、登记项目和预览配置。它不会替你画角色。到 materials/<项目ID>_source/pilot/ 按 index.json 查看 clean、gear 和 guide 三套参考，分别为空手、带装备和标记候选握点。核对原版总图、服装、鞋和遮挡。动作分段和检测点是候选，特别是武器手、左右手、双持、无握点时，先看图判断再画。只有女鬼剑、女法师、女枪手、女格斗家有完整的历史分段名称。其他骨架按四类常用动作预设，逐组看总图再整理 clips.json 里「待辨认」的部分。遇不匹配的帧数时先手工恢复动作分段，每个原始帧位恰好出现一次。定向装扮和共享职业另看 SKILL。
- 新建整身角色采用直接绘制路径。用用户参考图和原版的姿势、握点、视角做整身动作表，人物空拳，装备由工作台叠加。先按本职业实际动作表准备休闲待机、战斗待机、走路、奔跑。若玩家指定了先看的动作，按指定次序展示。新工程扩展到全套前要连播四组，运行 `dnfmodel pilot <ID> review --note "实际观察"` 记录复审，获得玩家批准后用 `pilot <ID> approve` 登记，再用 `baseline set` 固定获批的外观。缺组先查原版，不猜帧号。看肩肘连贯、握持和披巾受力。用真实透明通道，按原版世界坐标放在 500×500 画布，写入 output/<配置的 out>/native_frames/0009.png 等。保留原始大图和修订快照。不要用复制原版充当新画稿。partial_review 项目只显示帧齐的动作，保留完整 clips.json。不要对直接绘制项目运行依赖外部 CLI 或旧制作记录的 sheets-draw、resize、final。
- **交小样、改动后、导出前都先查握点。** 先读 [握点和动作复核](.claude/skills/dnf-character-patch/references/motion_review.md)。令 `$K='.claude/skills/dnf-character-patch/scripts/patch.py'`，用 `& $PY $K $项目ID grip-check` 检查已有帧，出包前用 `--weapon=all` 再查其它可切换的装备。看报告里 flagged 的并排图与 manual 的特殊帧。用同一套原版的真实坐标，按手、腕、袖、肘、肩检查，不移动装备去迁就画稿。估算点不能直接拿来拉手臂。即使告警为空，也开关装备看常用动作和用户点名的帧。
- 启动 `& '.\打开补丁工作台.cmd' --no-browser`，用它实际返回的地址，打开 `/review#p=<项目ID>`，验证能看到小样和带装备的左右对照，把链接给玩家。不要假定端口是 8800。玩家确认四组小样并同意继续后，再做普通跳跃和其余动作。常见动作优先检查角色一致性、手脚、循环和装备，快速翻转、攻击过渡检查完整性和握持，定格另查。

## 两种反馈同样处理

- 直接聊天说明即可修。玩家说“我标了几个问题”时，在同一工作台用 `& $PY $K $项目ID issues` 读取问题和坐标，`$K='.claude/skills/dnf-character-patch/scripts/patch.py'`。用户说第 19–22 帧对应文件 0018–0021。先核对相邻画面与当前版本，冻结已满意动作，局部改完回到该项目同一页复查，保留修改前后对照。
- 有问题单时用 `& $PY $K $项目ID issue-fix $单号 $说明` 标记已修待复核。用户负责复核通过或退回。没提单时直接处理聊天反馈，别让玩家重填一遍。
- 全部帧完成后按用户要求导出。第一次导出前跑 `dnfmodel front-check <ID>`，查武器该挡没挡。直接绘制的单层新工程用 `& $PY $K $项目ID build`，核对输出 NPK、validation.json、preview/hero_compare.gif 和首尾。新工程的 GIF 左原版右新版，叠默认参考装备，有时长资料用参考值，缺失按 100 毫秒预览。不要把预览叫做实机时序。涉及独立前景或特效继承时，按工程专项流程回读验证。区分离线检查和实机结果。未经要求不安装、不上传、不发帖。
