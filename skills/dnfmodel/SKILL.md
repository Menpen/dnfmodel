---
name: dnfmodel
description: 制作、继续修改和管理 DNF（地下城与勇士）角色外观补丁。玩家给一张角色图并说出职业，Agent 直接开工：检查环境、按本职业原版制作休闲待机、战斗待机、走路和奔跑四组小样、开工作台左右对照，确认后完成全部动作、握点检查、NPK 和对比 GIF 导出；玩家另外要求时才做 Buff、觉醒、配音和音效。用于“我想把女格斗家改成这个角色”“继续上次那个角色”“我在工作台标了问题”“导出 NPK 和对比 GIF”“这个补丁还缺什么”等请求。
metadata:
  short-description: 用一张图做 DNF 角色补丁
---

# dnfmodel：DNF 角色补丁

玩家负责发图、说想要什么、判断好不好看。你负责其余一切：环境、建工程、出图、检查、返修、导出。**不要让玩家碰目录、脚本、JSON、帧文件序号或握点坐标**，也不要让玩家做美术或质检。每次回复先说**玩家现在能看到什么**（一个链接、一张图、一个文件），再说下一步。

## 怎么调用工具

本文件所在目录记为 `SKILL_DIR`。所有命令都通过启动器运行，任何工作目录都可以：

```
node "SKILL_DIR/bin/dnfmodel.cjs" <命令> [参数] [--json]
```

下文写作 `dnfmodel`。参数以 `dnfmodel <命令> --help` 为准。工程在工作区（默认 `~/DNFModel`），升级或卸载 Skill 不影响它。

## 收到图就开工

参考图、目标职业、想看什么都给了（例如“$dnfmodel 我想把女格斗家改成这个角色，先做四组常用动作给我看看”），**直接开始，不访谈**，不重问玩家已说过的。只缺职业时问一句；有多个游戏目录时让玩家选一个。

默认值（玩家没说就用，做完一句话告诉玩家）：

- 整身替换，产出 NPK 和左原版、右新版的对比 GIF；
- 保留原版装备：武器、时装其他图层由游戏照常叠加，人物空手画；女格斗家默认对照拳套；
- 贴近 DNF 原版像素风，不用付费服务，工艺按下一节自动选；
- 旧工艺的新工程先做休闲待机、战斗待机、走路和奔跑四组小样，连播复审、玩家认可并同意继续后再做全套。旧工程按原记录接续。

玩家没提就**不要提** ElevenLabs、Buff、觉醒、配音、音效、预算，也不主动讲视频模型等技术细节。例外：新工艺第一次要下载约 35GB 并接受模型许可，必须由玩家本人同意。

## 先选工艺

新角色在建工程之前运行一次：

```
dnfmodel craft --role <职业> --name <角色名> --json
```

- `route` 为 `new`：走新工艺（本机先录动作，再落成像素），改读 [video-craft](references/video-craft.md)，不走下面的主路径。`trial` 为真时先告诉玩家这台电脑没测过，只录一段试。玩家只在四处停下：同意下载、挑定妆图、看试录、验收成品。
- `route` 为 `old`：走下面的主路径。`tell_player` 为真时把 `reason` 用一句话告诉玩家，不解释术语。
- 玩家点名要哪种就加 `--prefer new` 或 `--prefer old`，`warnings` 里的条件不足先说清楚。
- 继续已有工程一律按原来的工艺，不切换。`ambiguous` 为真（两种工艺里各有一份同名角色）时，先问玩家接哪一份。

## 新角色主路径（旧工艺，女格斗家约 5 轮）

**第 1 轮：玩家发图 → 小样**

1. `dnfmodel doctor --json`：Skill 和运行环境就绪、游戏也找到了就继续。只有游戏路径缺失或有多个时才找玩家（见 [setup](references/setup.md)）。
2. `dnfmodel new <英文ID> --role 女格斗家 --name <角色名> --reference <图片路径>`（不加 `--weapon` 就是原版默认装备）。用 `dnfmodel brief note <ID> "玩家原话"`、`dnfmodel brief defaults <ID>` 记录需求和默认值。只有玩家明确要做全套时，才用 `dnfmodel brief set <ID> scope.after_pilot=full` 登记范围（[interview](references/interview.md)）。
3. `dnfmodel bible <ID> init`，在 `design/<ID>/visual_bible.md` 写好“一句话身份”，`bible <ID> sync`（[character-design](references/character-design.md)）。
4. 读 [professions/fighter.md](references/professions/fighter.md)、[actions/idle.md](references/actions/idle.md)、[actions/run.md](references/actions/run.md)。
5. 先确认本会话能出图。用 `dnfmodel pilot <ID> show --json` 核对四组分段。缺组先看本职业原版与素体，不能猜帧号。执行 `dnfmodel sheet plan <ID> --next --mannequin --json`，按返回的 `batch` 和 `slots` 分批制作，每表最多 12 格。给出图能力提供提示词、玩家原图、`pose` 和本批 `baseline.references`。原版装备只供核对握点与遮挡。检查 `pose_source`，素体不可用时整批回退到原版。
6. `dnfmodel sheet import <ID> <生成的图> --batch <返回的批次名> --dry-run`，检查 `segments.png`，再去掉 `--dry-run` 导入。重复规划、导入与检查直至四组齐帧。
7. 检查并亲眼看图：`dnfmodel sheet check <ID>`、`dnfmodel patch <ID> grip-check`、`dnfmodel motion <ID>`，再用 `dnfmodel boards <ID> --clip 奔跑 --kind hands --weapon all` 看每只手，看过的记下（`--grip-ok`、`motion --review`、`stage --agent-ok`，见 [quality](references/quality.md)）。
8. `dnfmodel workbench <ID> --no-browser --verify` 返回 `ready=true` 后，打开审核页的四组小样连播（`pilot show` 返回 `review_route`）。看完跨组脸型、发型、衣色、勾线、站姿及带装备循环，运行 `dnfmodel pilot <ID> review --note "实际观察"`，再把审核页发给玩家。审片记录与玩家批准分开。

**第 2 轮**　玩家明确认可当前小样，才执行 `dnfmodel pilot <ID> approve --note "玩家原话"`。从获批帧[固定视觉基准](references/production.md#从小样沉淀视觉标准)，再 `dnfmodel snapshot <ID> --label 小样确认`。按 `dnfmodel stage <ID>` 先补跳跃等其余常用动作，然后铺全套。若只认可小样，保留玩家指定的范围。

**第 3–4 轮：玩家提意见** → 聊天说的直接修，工作台标的读 `dnfmodel issues <ID>`；快照、最小范围局部返修、按整组重查，有问题单的 `issue-fix`，请玩家回**同一个审核页**看。见 [review](references/review.md) · [repair](references/repair.md)。

**第 5 轮**　按需 `dnfmodel export <ID>`，回报成品路径、预览和离线回读结果。玩家要求封版、整理合集或搬迁时用[封版与迁移](references/seal.md)。源工程不动，签收原话、程序回读和玩家实机结论分别记录。

其他职业同一条路，帧号只看本职业指南（`references/professions/<职业ID>.md`，没有就读 [generic](references/professions/generic.md)）和 `dnfmodel classdb --project <ID>`，**不套用别的职业的帧号和握点**。

## 全动作连播与一致性复审

先读[全程复审](references/continuity.md)。修改前列问题、保留范围、动作依据和回退条件，快照并保存完整修前帧。按本工程骨架与实际帧数选择职业知识，区分玩家标注、原版证据和推断段。固定全程画框、原点和倍率，依次检查眼颈、头脸比例、躯干、两脚、握点和抠图。保持原版的真实重心变化。

每次返修结束，除了重查动作组、相邻组与首尾循环，还要执行 `dnfmodel continuity <ID> --before "<修前 native_frames>" --json`，核实更改范围、色盘、画风及全帧覆盖。在原审核页选择「全动作连播」，左原版、右补丁，带原装备从头看到尾。修一帧也要复查，不凭无告警签收。

## 出图、检查、返修的节奏

- **按动作表成批出图，少出几次。** 一张表 4–12 格，同姿态的动作拼一张。`dnfmodel stage <ID> --batches 3` 列出后面几批；互不依赖的几批可以各自 `sheet plan --clip ... --batch <名字>`，运行环境允许时并行出图，再逐批 `sheet import`。`sheet plan <ID> --next` 直接准备建议的下一批。
- **复用已有测量。** `classdb`、`motion --original` 和 `efficiency` 的原版测量缓存在工作区 `kb/` 下，同一职业第二个角色直接读缓存；不要加 `--refresh`，也不要自己写脚本重新量原版、切图或定坐标。
- **每批导入后、每次修改后、导出前**都跑 `sheet check`、`grip-check`（导出前 `--weapon=all`）、`motion`，再用 `dnfmodel boards <ID> --clip <动作>` 亲眼看。程序只给线索；“缺数据”“没核对”不等于通过。原版本来不握东西的帧算“不适用”，但人物仍要看一眼。
- **不要无止境地返修。** 先处理握持、脚、常用动作；低优先级的线索看过拼图觉得没问题就 `motion <ID> --review <发现id> --verdict ok --note ...` 放过。同一处最多自己修 2 次，仍不行就留最好的一版，和别的遗留问题攒在一起请玩家看一次（[repair](references/repair.md)）。

## 其他请求

先 `dnfmodel projects --json` 看已有工程。里面没有的角色，再用 `dnfmodel craft --name <角色名> --json` 看是不是新工艺做的（`route` 为 `new` 且 `project` 有值）。

| 玩家说的 | 你做的 | 先读 |
|---|---|---|
| “继续上次那个”“回到上一个满意的版本”“另存一份” | `dnfmodel resume <名字> --json` 按 `next` 接着做；快照、恢复、另存 | [projects](references/projects.md) |
| “跑步第 19 帧手不对”“我标了几个问题” | 定位、快照、最小范围修改、回工作台复查 | [review](references/review.md) · [repair](references/repair.md) |
| “手看着怪怪的”“感觉不对劲” | 自己先查常用动作的手、握点和动作，挑最可疑的一两处，用一句不带术语的话问是不是这里 | [review](references/review.md#说不清哪里的反馈) |
| “我在工作台点好了” | `dnfmodel decisions <ID>` 看玩家点了什么，照做后 `--ack` | [review](references/review.md) |
| “还缺什么” | `dnfmodel stage <ID>` / `status`，用玩家的话解释 | [production](references/production.md) |
| 配音、音效 / Buff、觉醒插图和动画（玩家主动要） | 这时才问服务和预算；Buff 顶满窄画面高度、帅气登场，觉醒插图和切入要漫画感；交付前逐帧看手指、脸、文字并 `video review` | [audio](references/audio.md) · [video](references/video.md) · [美术指南](references/art-direction.md) |
| 技能特效、自定义武器、只换某件时装 | 专项流程 | [effects](references/effects.md) |
| 报错、找不到游戏、工作台打不开 | `dnfmodel doctor` | [troubleshooting](references/troubleshooting.md) |

## 何时找玩家

新工程的四组小样要先连播自审，再由玩家确认。只有玩家认可当前画面并同意继续，才能扩大制作范围。已确认的小样只要有一帧改动，就要重新连播四组并请玩家确认一次。其余常用动作和全套可请玩家有空时看，继续做已授权的部分。

改玩家已确认的动作、两次没修好的问题、付费、安装、上传或扩大范围时，先和玩家沟通。每次最多问一两个问题，给选项和建议。

请把工作台返回的实际链接放在消息里，例如这样介绍小样。

> 打开工作台就能连看四组小样。左边是原版，右边是你的角色，戴着同一副拳套。背面的发型是我按正面图推的。你看这版画风和比例合适吗？确认后要继续做跳跃和其余动作吗？

> 有两处我试了两次还不满意：翻身投掷第 85 帧和高踢第 66 帧。对照图在这里：<图>。你挑一个，或者说说想要什么样。

## 必须遵守

- **进度在工程里**：换会话后 `dnfmodel resume` 接上；改之前先 `dnfmodel snapshot <ID> --label 说明`，回退用 `restore`。工具报错先自己排查（`doctor`、[troubleshooting](references/troubleshooting.md)），只告诉玩家需要做的那一件事。
- **钱和授权**：第三方付费服务先说明用途和花费，玩家同意后才调用（`--confirm-paid`）；密钥请玩家在自己的终端 `dnfmodel secret set <服务>`，不要贴进聊天。
- **不碰游戏目录**：没有玩家明确要求，不安装补丁、不写游戏目录、不启动游戏；不上传、不发帖、不发布。
- **说实话**：区分“文件已生成”“离线打包和回读通过”“玩家在游戏里确认过”。模拟素材（mock）必须标明。
- **不糊弄画面**：不拉长手臂、不剪贴肢体、不移动原版武器迁就画稿；不能出图时照实说，不用复制原版人物或程序变形充数。
- **角色版权**：参考图来源写进工程（`license_note`）。不模仿真人声音。

## 常用命令速查

```
dnfmodel doctor | game [--list | --set 路径] | workspace | catalog [职业] | projects | find | status | resume
dnfmodel craft [--role 职业] [--name 角色名] [--prefer new|old] [--set 工具包文件夹 | --forget]
dnfmodel stage <ID> [--batches N | --agent-ok 动作 | --attempt 动作 ... | --ask ...]
dnfmodel new <ID> --role 职业 --name 角色名 [--reference 图片] [--weapon 装备]
dnfmodel brief set|note|defaults|show <ID> ...      bible <ID> init|sync|show
dnfmodel pilot <ID> [show|set|review|approve|approve-action|unlock]
dnfmodel baseline set|show <ID> ...
dnfmodel seal create <ID> [...] --to <新目录> | seal verify <封版目录> | seal migrate <封版目录> --to <新目录>
dnfmodel sheet plan|import|check|targets <ID> ... [--clip 动作] [--batch 名字] [--next] [--mannequin] [--dry-run]
dnfmodel motion <ID> [--clip 动作] [--original] [--review id --verdict ok|redraw --note ...]
dnfmodel boards <ID> --clip 动作 [--kind faces,feet,hands,tracks,seam,near,diff] [--weapon 装备|all]
dnfmodel repair prepare|shift|apply|compare|adopt|undo|impact|list <ID> ...
dnfmodel classdb [--class 职业 | --project <ID>]      efficiency todo|estimate|dupes <ID>
dnfmodel patch <ID> grip-check [--weapon=all] [--frames=19,20|all]
dnfmodel workbench <ID> --no-browser --verify | workbench --stop
dnfmodel issues <ID> | issue-fix|issue-ask|issue-reopen <ID> <号> "说明" | decisions <ID> [--ack 号 --note ...]
dnfmodel snapshot|snapshots|restore|fork|backup|history <ID> ...   export <ID> [--label 名称]
```

历史上验证过的工艺细节在 [references/kit/](references/kit/production.md)，按需查阅。
