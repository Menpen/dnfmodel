# dnfmodel 架构说明（维护者）

dnfmodel 把仓库里已经验证过的补丁制作工具（`scripts/`、`.claude/skills/dnf-character-patch/`、工作台）包装成一个可以独立安装的 Agent Skill 和 npm 包。原则是**复用成熟实现，只补产品层**：NPK/IMG 读写、原版整理、握点检查、打包回读、工作台审核都沿用原代码。新代码只负责访谈、状态、版本、音频、视频、环境和安装。

0.6.0 起有两套做法，由 `dnfmodel craft` 判断走哪条：

| | 新工艺 | 旧工艺 |
|---|---|---|
| 做法 | 画定妆图 → 本机 MiniMax H3 照原版动作录 → 落成 1 倍像素 | 画定妆图 → 按动作表一批批画 |
| 程序 | `skills/dnfmodel/h3/`，用 `dnfmodel h3 <中文命令>` 调用 | `scripts/dnfmodel/`、补丁制作工具、工作台 |
| 角色放在 | 数据文件夹的 `工作区/` | WORK 的 `design/`、`output/` |
| 要什么电脑 | NVIDIA 12GB 显存、32GB 内存以上 | 没有要求 |

两边只共用定妆的写法（`h3/引擎/模板/定妆*` 和把关程序，旧工艺由 `style.py` 直接读这一份）和游戏路径，角色不互相导入。

## 四个位置

| 名称 | 内容 | 位置 | 由谁写 |
|---|---|---|---|
| TOOL | 程序和说明 | 开发时是仓库根目录；安装后是 `<skill>/runtime` | 安装和升级 |
| WORK | 玩家的工程：`design/ materials/ output/ exports/ backups/ kb/ .local/` | 见下文 | 制作过程 |
| STATE | 运行环境和设置：`venv-<依赖哈希>/`、`python/`、`uv-*/`、`config.json`、`providers.json`、`skill-backups/` | `%LOCALAPPDATA%\dnfmodel`（`DNFMODEL_STATE` 可改） | 启动器和设置命令 |
| 新工艺的数据 | `配置.json`、`工作区/`（角色、录像、成品）、`运行环境/`（Python、ComfyUI、模型，约 38GB） | 名叫 `DNF新工艺工具包` 的文件夹，见下面“新工艺” | `dnfmodel h3` 的命令 |

`scripts/dnfmodel_env.py` 是唯一决定前三个位置的地方，新工艺的数据由 `scripts/dnfmodel/craft.py` 决定。工作区按顺序取：

1. 环境变量 `DNFMODEL_HOME`（或命令行 `--home`）；
2. 开发仓库（TOOL 有 `.git` 和 `design/projects.json`）就用仓库本身，历史工程和 277 个旧脚本照常工作；
3. `STATE/config.json` 的 `workspace`（`dnfmodel workspace --set`）；
4. `~/DNFModel`。

原来写 `ROOT = Path(__file__).parents[2]` 的模块（工作台、kit、`new_character.py`、`dnf_kb.py` 等）改为 `from dnfmodel_env import WORK as ROOT`，读代码和资源的地方用 `TOOL`/`KIT`。游戏路径仍由 `dnf_paths.py` 管理，保存在 `WORK/.local/dnf.json`。

升级只替换 TOOL。卸载删除 Skill 目录，可选清掉 STATE 里的运行环境（`--purge-runtime`），**从不触碰 WORK 和新工艺的数据**。

## 分发形态

```
skills/dnfmodel/                  ← Skills CLI 和 npm 都只发这个目录
  SKILL.md                        路由：按玩家意图指向 references
  agents/openai.yaml              Codex 显示名、默认提示、允许隐式触发
  references/*.md                 分主题的说明（访谈、环境、制作、复查、握点、音频、视频、导出、工程、排查）
  references/kit/*.md             生成：历史工艺文档（来自 .claude/skills/dnf-character-patch/references）
  bin/dnfmodel.cjs                Node 启动器（只用标准库）
  runtime/                        生成：程序白名单副本 + VERSION
  h3/                             新工艺的程序，手写源文件，原样随包：引擎、手册、16 个职业的动作资料
```

`runtime/` 和 `references/kit/` 由 `scripts/build_dnfmodel_skill.py` 从源码按**显式白名单**生成（`SCRIPTS`、`KIT_FILES`、`KIT_DOCS`），不复制整个目录。生成时：

- 统一换行为 LF；
- 扫描本机路径、用户目录、邮箱、疑似密钥和具体角色名，`--check` 发现即失败，并给出文件和行号。角色名单只存指纹，不写明文：运行 `name_key("名字")`，把结果填进 `NAMES`；
- 把 kit 文档里指向仓库其他位置的链接改写成 GitHub 链接；
- 隐藏打包版没有数据支撑的工作台入口（试衣间、ANI 技能台、DNF 资源页）。

`--check` 比对生成结果与源码（文本按 LF 比较，其他文件逐字节）；`npm pack` 的 `prepack` 钩子和 `tests/test_dnfmodel.py` 都会运行它。根目录 `.gitattributes` 让 `package.json`、`README.md` 和 `skills/dnfmodel/` 在任何 `core.autocrlf` 下都检出为 LF，两种检出打出的 tgz 内容一致。`prepack` 依次用 `DNFMODEL_BUILD_PYTHON`、`py -3`、`python`（其他系统 `python3`、`python`）运行构建脚本，找不到 Python 时直接说明，不报成“不一致”。**改了源码要重新生成并提交 `skills/dnfmodel/`**，因为 `npx skills add l1veIn/dnfmodel` 直接从 GitHub 取这个目录。

登记进 `cli.py` 的 `COMMAND_MODULES` 的命令模块会自动随包，辅助模块和 `data/*.json` 要手工加进 `SCRIPTS`。

`h3/` 不经过生成，仓库里只有这一份。只收 `.py .json .txt .md .cmd .ps1 .html` 和 `LICENSE`，单个文件不超过 1MB。顶层只能有 9 项（引擎、手册、职业库、LICENSE、新工艺.cmd、新工艺.py、第三方清单.md、说明.md、配置.示例.json）；以后加顶层文件，要同时写进 `bin/dnfmodel.cjs` 的 `H3_PROGRAM`，否则会被当成玩家的文件，测试会报。

`package.json` 的 `files` 只包含 `skills/dnfmodel/` 里的这些内容、`README.md` 和 `LICENSE`，`bin` 指向启动器。0.6.0 的包约 1.5MB、解开约 5MB、320 个文件左右，其中 h3 约 140 个。模型和 ComfyUI 不随包，玩家同意后才下载。

## 启动器 `bin/dnfmodel.cjs`

- `setup`（无参数时的默认命令）：安装 Skill → 准备 Python → `dnfmodel_cli.py setup`（建工作区、找游戏、doctor）。
- 安装位置：Codex `~/.agents/skills/dnfmodel`，Claude Code `~/.claude/skills/dnfmodel`（`CLAUDE_CONFIG_DIR` 优先）。按已有目录或命令自动识别，`--agent codex|claude|all|none` 指定。
- 安装写 `.dnfmodel-install.json`。目标目录已有**别的** Skill（`name:` 不是 dnfmodel）时拒绝覆盖。升级前把旧版复制到 `STATE/skill-backups/<agent>-<版本>-<时间>-<内容>`，每个 Agent 留最近 3 个版本、每个版本最多 2 份构建；先装到 `.installing` 再改名。
- 新工艺的数据本来就在 Skill 外面。万一玩家的文件放进了 Skill 的 `h3/`，升级、回退、卸载都不删也不备份，卸载时会说在哪。`npx skills add` 不一样：它每次先删掉整个目标文件夹再复制，所以数据绝不能放在 Skill 里。
- 有命令窗口停在 Skill 文件夹里时，升级和卸载会停下说明原因，什么都不改。
- `rollback` 从最近的备份恢复（恢复前再备份当前版本）。`uninstall` 先备份再删除。
- Python：`DNFMODEL_PYTHON` → 已建好的 `STATE/venv-<hash>` → `py -3.12/-3.13/-3.11` → PATH 里的 python → `STATE/python` 里的托管 Python → 下载 uv 0.12.0（PyPI wheel，校验 wheel 和 uv.exe 的 SHA-256，与原 `get_uv.ps1` 相同），用 `uv python install 3.12` 装到 `STATE/python`。`DNFMODEL_MANAGED_PYTHON=1` 强制走托管路径。venv 按 `requirements-workbench.txt` 的哈希命名，依赖变化自动建新环境。
- pip 用 `--isolated --only-binary=:all:`，镜像只通过 `DNFMODEL_PIP_INDEX_URL` 显式指定。
- 其余命令原样转给 `runtime/scripts/dnfmodel_cli.py`，环境里清掉 `PYTHONHOME`、`PYTHONPATH`、`PATCH_ID`。

## Python 命令层 `scripts/dnfmodel/`

| 模块 | 职责 | 复用 |
|---|---|---|
| `cli.py` | 全部子命令，`--json` 输出供 Agent 读取 | — |
| `common.py` | 注册表、工程解析（ID/名字/角色名模糊匹配）、原子写 JSON | `design/projects.json` 原格式 |
| `brief.py` + `data/interview.json` | 分阶段访谈、推荐值、“你决定”、模块开关、职业推荐、估算 | `character_catalog.py` 读本机职业 |
| `bible.py` | 视觉设定 md，同步“一句话身份”到 `patch.json.character.identity` | 出图提示词原本就读这个字段 |
| `status.py` | 从文件推算每个模块的进度和下一步 | `issues.replay`、`progress.versions`、握点报告 |
| `history.py` | 快照（带 SHA 清单）、恢复（先自动快照，问题单不回退）、另存、备份 zip、导入（永不覆盖） | — |
| `export.py` | 缺帧检查 → 过期则补跑 `grip-check --weapon=all` → `patch.py build` → 复制到 `exports/` 并写清单 | `kit/release.py` |
| `doctor.py` | 核心检查 + 只在选了音频/视频时检查对应能力 | `dnf_paths` |
| `secrets.py` | 密钥：环境变量 → Windows 凭据管理器（ctypes）→ keyring；只报状态不输出值 | — |
| `audio.py` | 原版音效目录、导入、生成（mock/ElevenLabs/命令模板）、处理（44.1 kHz 单声道、去静音、按原版响度）、打包回读 | `dnf_resources.read_npk/write_npk` |
| `video.py` | 分镜和提示词、导入、生成（mock/命令模板/本机 ComfyUI）、抠像裁切重采样、切入/插图打 V2 IMG 并逐像素回读、Buff 暂存并调 RAD 编码 | `dnf_resources.write_v2`、`encode_buff.py` |
| `migrate.py` | 检查旧工作区，可选为旧工程补 brief | — |
| `craft.py` | 判断新角色走新工艺还是旧工艺，给一句玩家听得懂的话；选、登记、更换新工艺的数据文件夹 | `h3 判断 --json` |
| `h3.py` | `dnfmodel h3 <中文命令 …>`：参数原样交给随包程序，输出实时显示，退出码照传 | `skills/dnfmodel/h3/新工艺.py` |
| `style.py` | 旧工艺的定妆：清单、提示词、4 张正面、候选总图、背面、把关、给动作表用的外观参考 | 直接读 `h3/引擎` 的定妆模板和程序，两种工艺同一份 |
| `draw.py` | 会话不能出图时，调玩家电脑上的 Codex 桌面版画图。每张只画一次，最多 4 张同时画 | — |
| `occlusion.py` | `front-check`：全部帧 × 全部武器，找原版被身体挡住、新人物却露在身前的武器 | 工作台的叠图程序 |
| `plan.py` | 制作计划 `design/<id>/production.json`：小样用哪些动作和帧（记录一次，status、resume、动作表工具、工作台都读它；没记录时按已画完的待机/跑步组推断，不再按第一个含“待机”的名字猜）、玩家是否确认小样、已冻结的动作 | `clips.json`、`materials/<id>_source/pilot/index.json` |
| `sheet.py` | 动作表工艺：`plan` 生成原版姿势参考（灰底、品红握点、带帧号对照）和提示词；`import` 去背景、去杂点和抠图描边、在不规则网格里找人物、整张表统一缩放（按原版可见身高中位数）、脚底对地面并按轮廓微调，或按 Agent 给的拳头位置对握点（`grip-feet` 最多 ±8% 统一缩放），写入前快照、冻结动作不覆盖；`check` 量身高、脚底、半透明杂点并出带武器和握点放大的检查图 | `reference_composite/frames`、`workbench/character_preview.py` 叠武器 |

访谈里“小样之后怎么办”是 `scope.after_pilot`（`full` / `ask` / `stop`）。`brief.modules()` 把“快速体验 + 满意后继续”展开成完整角色的模块；`status.py` 在玩家确认小样前把这些模块显示为“等小样确认”（`waiting`），确认后才进入制作。玩家原话用 `brief note` 保存，`resume --json` 的 `decisions` 带回每个决定的值和来源（user / default / agent），`new` 不会把玩家说过的职业改成 Agent 来源。

音频和视频的模块状态由 `audio.module_status()`、`video.module_status()` 按真实产物判断（已编码的 .bk2、仍存在的已打包 NPK），`status.py` 只汇总。所有可能收费的调用（ElevenLabs、标记为收费的命令模板或 ComfyUI）在任何适配器运行前统一经过 `secrets.require_paid_ok()`：缺 `--confirm-paid` 拒绝；brief 里 `budget.paid=none` 时即使确认也拒绝；`cap` 时按 `costs.jsonl` 估算累计。

工作台新增 `scripts/workbench/product.py`，提供 `/api/projects/<id>/product`（进度、需求、快照、导出、音频、视频）、`/media`（只限该工程 `design/<id>/audio|video` 下的文件）、`/sound`（只限 `sounds/char/*.ogg` 的原版条目）。`dash.js` 在工程页顶部异步加一节“制作内容”，不改原有布局和审核页。服务器仍只监听 127.0.0.1，POST 仍校验 Origin。

## 新工艺 `skills/dnfmodel/h3/`

```
新工艺.py            入口，中文命令，`帮助` 列出全部
引擎/                判断、安装、定妆、控制视频、录制、落格、修补、看图、查帧、打包
引擎/模板/           定妆清单和提示词、角色模板、工作流、显卡档位
职业库/<职业>/       分段、动作描述、握点、头心、武器层
手册/00–04           给 Agent 看的做法
```

**程序和数据分开。** `h3/` 随 Skill 安装，当成只读，任何命令都不往里写。数据放哪由 `craft.py` 决定，用环境变量 `XGY_HOME` 传给程序。依次看：

1. 环境变量 `DNFMODEL_CRAFT_KIT`，只管这一次；写 `none` 就当没有新工艺；
2. 登记过的位置 `<WORK>/.local/craft.json`；
3. 常见位置里已有的 `DNF新工艺工具包`；
4. 建议位置：空闲 60GB 以上的固定盘里优先固态盘，USB 盘最后。只读命令只给出建议，不创建；第一次要写东西时才建好并登记。

`dnfmodel craft --set` 不接受 Skill 目录、游戏目录和超过 180 字的路径。以前登记的整个工具包文件夹继续有效，程序用两边较新的那份（比 `引擎/版本.txt`）；自动找到的文件夹只当数据用，不运行里面的程序。

**够不够录**（`引擎/judge.py`、`mem.py`、`模板/档位.json`）：

| 结论 | 条件 | 走哪条 |
|---|---|---|
| 够 | 显存、内存够，而且同一档、同一系列的显卡实测过 | 新工艺 |
| 未实测 | 显存、内存够，但没人测过这种显卡 | 新工艺，先录一段试 |
| 不够 | 没有 12GB 显存的 NVIDIA 显卡（RTX 20 系或更新），或内存不到 32GB | 旧工艺 |

驱动旧、虚拟内存小、硬盘不够都算能修，放在 `fixes` 里，不算不够。实测过的只有两档：RTX 5090 D v2 24GB / 64GB（每段约 133 秒）和 RTX 4070 SUPER 12GB / 32GB（每段 3–4 分钟）。16GB 那一档的数值照抄 12GB 档。测试用 `XGY_模拟显卡` 假装成别的电脑。

**一条线**：定妆（1536×1024 横图，左边原版、右边新角色，落成 1 倍）→ 控制视频（原版动作的人偶）→ H3 录像 → 落格、校色 → 合成（补眼、沿用、碎点、`修补.json`）→ 查帧、审图、握点 → 打包（基础版和 `_front` 前景层版）→ 回读、GIF、预览。每次合成都从落格结果重做，不直接改成品图。

**许可**：下载前由玩家本人同意，程序要求 `--同意`，Agent 不能代答。要点在 `引擎/安装/许可提示.txt`，来源和版本在 `第三方清单.md`。

## 关键事实（已在本机核实）

- 音效补丁怎么盖过原版：独立文件名、内部路径与原版相同的包放进 `SoundPacks`，2026-12-23 实机确认女法师普攻 `wz_atk_01~03` 被替换成功。其他职业和类别未测。
- 音效在 `SoundPacks/sounds_char_<folder>[_effect|_weapon].npk`，与图片同为 NPK 容器，条目 Ogg Vorbis 44.1 kHz 单声道。`audio.xml` 有约 9 600 条 VOICE、9 万条 EFFECT 映射。PyAV 自带的 vorbis 编码器只支持立体声，单声道走系统 ffmpeg 的 libvorbis。
- Buff 视频是 Bink 1 带 alpha，470×668、15 fps，用 RAD Video Tools 编码；RAD 编码器是 ANSI 程序，**中文路径会卡住**，`encode_buff.py` 会改到纯英文临时目录编码后再拷回。
- 切入 IMG 帧数必须与原版相同；`video build` 会拒绝帧数不符并给出重新抽帧命令。
- 打包版的 Node 启动器取 Python 自身路径时必须用 `-X utf8`，否则中文用户名下路径会乱码（已修复并测试）。

## 0.5 的小样、基准与封版

- `scripts/new_character.py` 给新工程写入 `pilot_policy=four`。`plan.resolve_four_groups` 用当前职业的整组分段定位休闲待机、战斗待机、走路和奔跑。运动检查保留独立的实际运动类型，例如悬浮跑仍按悬浮判断。缺少依据时返回 `missing_groups` 与 `group_problem`。旧工程不自动改分组。
- `stage` 与 `sheet` 对四组小样、批次上限和玩家同意的后续范围作相同判断。固定画框连播从审核页 `play=pilot` 进入，整套复查使用 `play=all`。`pilot review` 保存观察和帧摘要，`pilot approve` 保存玩家依据。两者都要和当前画面匹配。
- `baseline` 将玩家已认可的视觉参考保存在各设计的 `baseline/versions` 下。`index.json` 指向当前组合。生成、局部返修和审核台读取同一批引用，原图变动不会改写参考。详见[生产流程](../../skills/dnfmodel/references/production.md)。
- `seal` 从当前设计构造独立精简副本，重新解码 NPK，对照含工作台手改的画面。互斥判定使用 NPK 文件名和包内条目。只有交付子目录面向安装，工程含原稿，清单按相对路径校验。迁移目标必须是新目录。`resume` 使用成品和 NPK 摘要判定当前版本，外观签收和玩家实机反馈单独保存。详见[封版与迁移](../../skills/dnfmodel/references/seal.md)。

改动后除 Python 回归，还应执行 `node --test tests/test_dnfmodel_playall.cjs` 和 `npm pack --dry-run --json`。专项视觉夹具与人工标注只在本机验证，不随包分发。

## 改动约定

- 新功能先找现有实现。确定性工作写成程序，判断性工作写进 references。
- 改了 `scripts/` 或 kit：`python scripts/build_dnfmodel_skill.py` 重新生成，跑 `python -m unittest discover -s tests`。
- 新增要随包发布的文件：加进 `build_dnfmodel_skill.py` 的白名单。
- 不把游戏资源、`design/`、`output/`、`kb/`、`.local/`、密钥放进 `skills/dnfmodel/`；`tests/test_dnfmodel.py::BundleTests` 会检查。
