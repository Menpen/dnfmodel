---
name: dnfmodel
description: 制作、继续修改和管理 DNF（地下城与勇士）角色外观补丁。玩家给一张角色图并说出职业，Agent 直接开工：看电脑选做法（显卡够就在本机照原版录动作，不够就逐帧画），画一组定妆给玩家挑，先给几个动作看看，确认后做完全部动作，检查握点，导出 NPK 和对比 GIF。用于“我想把女格斗家改成这个角色”“用这张图做个 DNF 补丁”“继续上次那个角色”“我在工作台标了问题”“导出 NPK 和对比 GIF”“这个补丁还缺什么”等请求。
metadata:
  short-description: 用一张图做 DNF 角色补丁
---

# dnfmodel：DNF 角色补丁

玩家负责发图、说想要什么、判断好不好看。你负责其余一切：环境、出图、录动作、检查、返修、导出。**不要让玩家碰目录、脚本、JSON、帧文件序号或握点坐标**，也不要让玩家做美术或质检。每次回复先说**玩家现在能看到什么**（一张图、一个链接、一个文件），再说下一步。

## 怎么调用工具

本文件所在目录记为 `SKILL_DIR`。所有命令都通过启动器运行，任何工作目录都可以：

```
node "SKILL_DIR/bin/dnfmodel.cjs" <命令> [参数] [--json]
```

下文写作 `dnfmodel`。参数以 `dnfmodel <命令> --help` 为准，新工艺看 `dnfmodel h3 帮助`。**画图、看图、查帧、小修都有现成命令，别自己写 py。** 工程和数据都在 Skill 外面，升级或卸载不影响。

## 收到图就开工

参考图和职业都给了（例如“$dnfmodel 我想把女格斗家改成这个角色”）就**直接开始，不访谈**，不重问玩家说过的。只缺职业时问一句；有多个游戏目录时让玩家选一个。一张正面图就够。

默认值（玩家没说就用，做完一句话告诉玩家）：整身替换，产出 NPK 和左原版、右新版的对比 GIF；人物空手画，武器和其他图层由游戏照常叠加；贴近 DNF 原版像素风；不用付费服务。

只谈玩家想做的外观。新工艺第一次要下载约 37GB 并接受模型许可，必须由玩家本人同意。

## 先选做法

`dnfmodel doctor --json` 看环境和游戏目录（缺了见 [setup](references/setup.md)），再运行：

```
dnfmodel craft --role <职业> --name <角色名> --json
```

- `route` 为 `new` 走新工艺。`trial` 为真，先告诉玩家这种配置没人测过，录一段试试再说。
- `route` 为 `old` 走旧工艺。`tell_player` 为真，把 `reason` 用一句话告诉玩家，不解释术语。
- `fixes` 是能修好的问题（驱动旧、硬盘不够），照 `fix` 告诉玩家。
- 玩家点名就加 `--prefer new|old`。已有工程按原来的工艺接着做，不切换。`ambiguous` 为真时先问玩家接哪一份。

**定妆，两种工艺一样**：一次给一组，默认 4 张，**玩家自己挑，你不代选**；都不喜欢就把玩家的话写进清单，再抽一组。选中正面后才画背面。你自己能出图（如 Codex 会话）就让命令只写提示词，自己照着画；不能（如 Claude Code）就让命令调玩家电脑上的 Codex 桌面版，先说一声会用玩家的 Codex 额度，每张约 3 万 token。

## 新工艺（主路径）

玩家只在四处停下：**同意下载、挑定妆、看试录、验收成品**。先读 [video-craft](references/video-craft.md)，每步的看图要点都在那里。下面的命令前都加 `dnfmodel h3`：

1. `needs_consent` 为真时：`安装` 只演练。把下多少、放哪、多久和许可要点（美国、欧盟、英国、韩国不在授权范围）讲给玩家。**停：玩家同意后**才 `安装 --同意 --后台`，用 `安装 --进度` 看。装好第一步就能先画定妆，全部装完跑一次 `检查`。
2. `新建 我的角色 --职业 女格斗家 --英文 my_role`，`定妆画布 我的角色 --参考 图.png`，照图填好 `清单.json`，`定妆出图 我的角色`（自己画加 `--只写提示词`）。**停：`候选总图.png` 给玩家挑**，再抽加 `--再抽`。
3. `选定妆 我的角色 2`，`定妆背面 我的角色`（自己画也加 `--只写提示词`），填 `描述.json`，`准备 我的角色`，看控制图。
4. `录制 我的角色 03 10 --后台`（女格斗家走路和高踢，换职业按 `准备` 的输出选段），`进度`，`落格 我的角色`，`试录 我的角色 03:20261222 10:20261222`。**停：给玩家看动图**。
5. `录制 我的角色 --全部 --后台`，可 `暂停`、`继续 --后台`。`落格 我的角色` 把录好的都落下来，看图后逐段登记，如 `选用 我的角色 03 10`，每段最多 3 个种子。
6. `合成 我的角色`，`查帧 我的角色`，用 `看` 放大脸、手、腿，小修写进 `修补.json` 再合成。`审图 我的角色` 后每张看过，才 `看过 我的角色 总图 脸 武器`。
7. `握点 我的角色 --weapon all`，`握点 我的角色 --前景`，`打包 我的角色`，`GIF 我的角色`，`预览 我的角色`。**停：玩家验收**，再 `冻结 我的角色`。

`pilot`、`sheet`、`stage`、`export` 不用于这些角色，它们也不进 `dnfmodel projects`。做到哪了看 `dnfmodel h3 进度`。

## 旧工艺（逐帧画，女格斗家约 5 轮）

不用下载。玩家在三处停下：**挑定妆、看四组小样、验收成品**。下面的命令前都加 `dnfmodel`。

**第 1 轮：发图 → 定妆 → 小样**

1. `new <英文ID> --role 女格斗家 --name <角色名> --reference <图片>`，再 `brief note <ID> "玩家原话"`、`brief defaults <ID>`。玩家明确要全套才 `brief set <ID> scope.after_pilot=full`（[interview](references/interview.md)）。
2. `style form <ID>` 建清单，读[画风](references/dnf-style.md)，照图填好再运行一次。`style draw <ID>`（自己画加 `--prompts`，存好后 `style land <ID>`）。**停：`候选总图.png` 给玩家挑**，再抽用 `--more`。然后 `style pick <ID> <编号>`、`style back <ID>`。
3. 读本职业指南 `references/professions/<职业ID>.md`（没有就读 [generic](references/professions/generic.md)），**不套用别的职业的帧号和握点**。外观文字已自动写进工程，容易画错的地方再补进视觉设定（[character-design](references/character-design.md)）。
4. `pilot <ID> show --json` 核对休闲待机、战斗待机、走路、奔跑四组，缺组先看原版，不猜帧号。`sheet plan <ID> --next --mannequin --json` 准备一批，提示词和附图都按返回的给，选好的定妆就是图 1。自己画，或 `draw --list <返回的 draw>`。
5. `sheet import <ID> <图> --batch <批次名> --dry-run`，看过 `segments.png` 再正式导入。重复 4、5 到四组齐。
6. 按下面“节奏”检查，每只手都看过并记下（[quality](references/quality.md)）。
7. `workbench <ID> --no-browser --verify` 返回 `ready=true` 后连播四组，`pilot <ID> review --note "实际观察"`。**停：审核页发给玩家**。

**第 2 轮**　玩家明确认可才 `pilot <ID> approve --note "玩家原话"`，[固定视觉基准](references/production.md#从小样沉淀视觉标准)，`snapshot <ID> --label 小样确认`。同意继续再按 `stage <ID>` 做常用动作和全套。

**第 3–4 轮**　玩家提意见：聊天说的直接修，工作台标的读 `issues <ID>`。先快照，只改最小范围，按整组重查，`issue-fix` 后请玩家回**同一个审核页**看（[review](references/review.md)、[repair](references/repair.md)）。返修后跑 `continuity <ID> --before "<修前 native_frames>" --json`，再从头连播一遍（[全程复审](references/continuity.md)）。

**第 5 轮**　`front-check <ID>` 查武器该挡没挡，`export <ID>` 打包，回报成品、预览和离线回读结果（[export](references/export.md)）。封版、合集、搬迁见 [seal](references/seal.md)。

### 节奏

- **成批出图。** 一张表 4–12 格。`stage <ID> --batches 3` 列出后面几批，互不依赖的可以同时画，再逐批导入。
- **不重测。** 原版测量缓存在工作区 `kb/`，不加 `--refresh`。
- **每批导入后、每次修改后、导出前**都跑 `sheet check`、`patch <ID> grip-check`（导出前加 `--weapon=all`）、`motion`，再用 `boards <ID> --clip <动作> --kind hands --weapon all` 亲眼看。“缺数据”“没核对”不等于通过。
- **不要无止境地返修。** 先修握持、脚、常用动作。同一处最多自己修 2 次，仍不行就留最好的一版，攒在一起请玩家看一次。

## 交付时说清楚

文件在哪。退出游戏后把 NPK 放进游戏目录的 `ImagePacks2`，拿走就还原。同一职业只能放一个整身补丁，共用外观的转职会一起变；新工艺出两个包，只放一个，优先 `_front`。只做过离线校验，没进游戏试过。画面是 AI 生成的，公开发布要写明。

> 画好了 4 个样子，看哪个最像、最好看，回个编号就行。都不满意就说哪里不对，我再画一组。

> 有两处我试了两次还不满意：第 85 帧和第 66 帧。对照图在这里：<图>。你挑一个，或者说说想要什么样。

## 其他请求

先 `dnfmodel projects --json`，没有的角色再用 `dnfmodel craft --name <角色名> --json` 看是不是新工艺做的（`project` 有值）。

| 玩家说的 | 你做的 | 先读 |
|---|---|---|
| “继续上次那个”“回到上一版”“另存一份” | `dnfmodel resume <名字> --json`，按 `next` 接着做 | [projects](references/projects.md) |
| “跑步第 19 帧手不对”“我标了几个问题” | 定位、快照、最小范围修改、回工作台复查 | [review](references/review.md) |
| “手看着怪怪的”“感觉不对劲” | 自己先查，挑最可疑的一两处，用不带术语的话问是不是这里 | [review](references/review.md#说不清哪里的反馈) |
| “我在工作台点好了” | `dnfmodel decisions <ID>`，照做后 `--ack` | [review](references/review.md) |
| “还缺什么” | `dnfmodel stage <ID>`，用玩家的话解释 | [production](references/production.md) |
| 武器、只换某件时装 | 专项流程 | [effects](references/effects.md) |
| 报错、找不到游戏、工作台打不开 | `dnfmodel doctor` | [troubleshooting](references/troubleshooting.md) |

## 必须遵守

- **什么时候问玩家**：上面写了“停”的地方，改玩家已确认的动作，两次没修好，付费、安装、上传或扩大范围。每次最多问一两个问题，给选项和建议。已确认的小样改了一帧，也要重新连播请玩家确认。
- **进度在工程里**：改之前先 `snapshot <ID> --label 说明`，回退用 `restore`。工具报错先自己排查，只告诉玩家需要做的那一件事。
- **钱和授权**：付费服务先说明用途和花费，玩家同意后才调用（`--confirm-paid`）；密钥请玩家在自己的终端 `dnfmodel secret set <服务>`，不要贴进聊天。
- **不碰游戏目录**：没有玩家明确要求，不安装补丁、不写游戏目录、不启动游戏；不上传、不发帖、不发布。
- **说实话**：区分“文件已生成”“离线回读通过”“玩家在游戏里确认过”。模拟素材（mock）必须标明。
- **不糊弄画面**：不拉长手臂、不剪贴肢体、不移动原版武器迁就画稿；不能出图时照实说。
- **角色版权**：参考图来源写进工程（`license_note`）。不模仿真人声音。

## 旧工艺命令速查

```
dnfmodel game [--list | --set 路径] | workspace | catalog [职业] | recommend-class | find | status | estimate | secret
dnfmodel brief set|note|defaults|show <ID>      bible <ID> init|sync|show      efficiency todo|dupes <ID>
dnfmodel style form|draw|land|pick|back <ID> | face <职业> | check <1 倍图>      draw --list 清单 | --prompt 文件 --out 图
dnfmodel sheet plan|import|check|targets <ID> ... [--clip 动作] [--batch 名字] [--next] [--dry-run]
dnfmodel stage <ID> [--batches N | --agent-ok 动作 | --attempt 动作 ... | --ask ...]
dnfmodel pilot <ID> [show|set|review|approve|approve-action|unlock]      baseline set|show <ID>
dnfmodel motion <ID> [--clip 动作] [--original] [--review id --verdict ok|redraw --note ...]
dnfmodel boards <ID> --clip 动作 [--kind faces,feet,hands,tracks,seam,near,diff] [--weapon 装备|all]
dnfmodel repair prepare|shift|apply|compare|adopt|undo|impact|list <ID>      classdb --project <ID>
dnfmodel issues <ID> | issue-fix|issue-ask|issue-reopen <ID> <号> "说明"      workbench --stop
dnfmodel snapshot|snapshots|restore|fork|backup|history <ID>      seal create|verify|migrate
```

验证过的工艺细节在 [references/kit/](references/kit/production.md)，按需查阅。
