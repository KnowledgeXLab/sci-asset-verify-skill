---
name: sci-asset-verify-skill
description: 科学数字资产交付与验收：阅读资产包并提炼使用方法，按科学数字资产清单登记，注册 MCP、部署模型，执行给定 case，与 expected output 对比并生成简洁的结果对比报告。用于资产包接入、复现和整体验收。
---

# 科学数字资产交付与验收

把资产包变成可使用、可登记、可调用、可验证的交付物。支持 data、tool、model、environment、skill、task、trajectory、benchmark；按实际存在的资产执行对应分支。

## 0. 可复现性与判定口径

> 自检：`python3 tests/selftest.py`（行为断言）+ `python3 tests/probe_hits.py`
> （每项检查各一条故意违规样本，证明判定真的会触发）。


### 0.0 跨 harness 统一入口：先取「执行合同」

不假设对方用什么 harness（DSH / Claude Code / Codex / Cursor / 其它），**核验的第一条命令固定为**：

```bash
python3 scripts/verify_entry.py --package <包根> --init
```

它创建规范批次目录 `asset-runs/run-<YYYYMMDD>-<hhmmss>/`，并把**固定执行合同**写成
`<run>/verify-task.md`（模板 `prompts/verify-task.md.tmpl`）。之后：

- 执行者（人或 agent）**照 `verify-task.md` 执行**，不要凭记忆重排步骤；
- 结论由脚本门禁校验（`probe_package.py --evaluate`、`check_coverage.py`、`check_report.py`），
  不依赖模型自觉；
- 只想看要做什么、不落盘：`python3 scripts/verify_entry.py --package <包根> --emit-prompt`；
- **要隔离历史上下文**：加 `--isolated`——它在**全新进程**里按合同执行（harness 取自
  `scripts/harnesses/`（一个 harness 一个适配器），默认首选已安装的；`--dry-run` 只看会启动什么命令），主进程只收
  `P0/P1 数量 / 覆盖摘要 / 报告路径 / 日志路径`；凭据只经环境变量注入，跑完清理残留。
  这一步是"历史会话不影响判定"的物理隔离手段，可在不支持子智能体的 harness 上同样使用。
  各 harness 的调用形态来自 `scripts/harnesses/*.py`（`argv` 里的 `{skill_dir}`/`{package}` 占位符）；
  **默认不注入任何环境变量/凭据**，一律用宿主机的默认配置（交互式 shell 包装让 `~/.bashrc` 生效）。本机实测：**dsh / codex / claude 三者跑通**；opencode 通道参数已修对
  （`--title` 必需、`--auto` 必需、子进程要同步 `PWD`）但内置免费模型不稳，尚未跑通整包；
  cursor 需先 `agent login` 或 `CURSOR_API_KEY`。

### 0.1 开跑先对齐版本（自动更新到远端最新 tag）

核验开始前**第一件事**是让本 skill 自己是最新的，避免项目方各自拿旧版跑出不同结论：

```
python scripts/update_skill.py --apply --json-out <run>/skill-update.json
```

- 有新版 → `git checkout <最新 tag>`（工作区有未提交改动时**拒绝更新**，绝不覆盖你的修改），更新后自动跑一次自测，结果记进 `skill-update.json`
- 已是最新 / 非 git 安装 / 离线无 origin / **skill 目录不可写**（如用户级安装但会话只能写工作区）/ 显式关闭（`--no-update` 或 `ASSET_VERIFY_NO_UPDATE=1`）→ 打印一行状态并**继续核验**，不阻断；不可写时提示放宽权限、手动 pull 或手动下载最新版
- 更新后报告 front matter 自然反映新版本（`_version.py` 读磁盘版本 + 提交号）；同一次核验内不中途切换版本

同一份包、同一版 skill、同一交付用途（`--intent`），结论必须一致。做法是**固定过程与判据**：

```
python scripts/probe_package.py --package <包根> --evaluate --json-out <run>/probe-report.json
```

它先抽取**确定性事实**（同包多次运行指纹相同），再按 `assets/audit-checks.json` 的固定清单给出**写死级别**的结论。

### P0（阻断，任一出现即不可交付）

| 检查项 | 判据 |
|---|---|
| `P0-STRUCT` | 包根下的子目录只能是「资产目录（含 `asset.json`）」或 `asset-runs/`；**包根不得有 `asset.json`——资产必须作为资产包的子目录存在** |
| `P0-ENVELOPE` | 任一资产的 `asset.json` / `external_assets.json` 等描述文件必须符合规范（结构、字段名、`asset_id` 四段、枚举取值） |
| `P0-COMPLETE` | 声明的实体必须存在且摘要/大小一致；不得自指；不得引用包外路径（`../`、绝对路径、`file://`、指向包外的软链） |
| `P0-SECRET` | 包内不得出现凭据文件（`.credentials.yaml`、`auth.json`、带密钥的 `.env`）或明文密钥（`sk-…`、`Bearer …`、`*_API_KEY=<值>`）；核验产物里的临时凭据副本同样不允许 |
| `P0-VERIFY` | 每个资产都要有**可执行验证入口**（自带用例/验收脚本/测试）；入口执行结论必须通过 |

> **P0 只以资产自带用例/门槛的结论为准**；核验方补建用例发现的问题最高算 P1。

### P1（重要）

| 检查项 | 判据 |
|---|---|
| `P1-DOC-REF` | 包内文档里的路径/命令指向的文件必须存在（只看脚本与文档类，数据样例不判） |
| `P1-VERSION` | `asset_version` 与包内其他声明（用例 `cases.json`、`acceptance.json`）一致 |
| `P1-DECL` | 声明为入口/实现/数据的对象必须存在且与实体一致（含 `metadata` 的记录数、列名、空间范围、网格、可复算公式） |
| `P1-DOC-FACT` | 文档中的计数/比例/版本等事实性表述与包内事实一致（需人工判读，机器标 `na`） |
| `P1-VERIFY-DOC` | 验证说明里**显式声明**的用例数量/编号与 `validate/cases.json` 一致 |

### 不校验（明确排除）

- `governance` 发布口径字段的取值（`license`/`access`/`risk_level`/`privacy`/`usage_constraints`）
- 资产包**根目录下的一级文件**（`catalog.json`、`README`、`SHA256SUMS`、说明文档等）：只当"存在与否"的信息，**不读内容、不据以判 P0/P1**（其事实/算术、版本标注、格式等问题**一律不进问题清单，连 P2 也不要写**，直接丢弃）；唯一例外是包根出现 `asset.json` → `P0-STRUCT`
- `spec.asset_protocol` 的字段内容
- **`asset.json` 的 `lifecycle` 取值**：`draft` 是正常交付状态，不报告为问题（P0/P1/P2 都不写）
- 既有排除项：挂载进来的外部资产副本、`asset-runs/`、`.git`、`__pycache__`

### 三条硬约束

1. **P0/P1 只能引用 `check_id`**；**P2 是建议**，不限制来源（清单外观察都写进 P2，每条写清现象与证据）。
   同类建议反复出现且确有影响时，才晋升为固定检查项。
2. **报告必须附覆盖表**：`probe-report.json` 的 `coverage` 列出每条检查的 `pass / fail / na`，`na` 必须带理由 —— 漏检要显式可见。
3. **报告记 `probe_fingerprint` 与 skill 版本**；指纹相同而结论不同 = 执行偏离，不是资产变了。

### 阶段一：初始化（主进程，秒级；失败不启动 agent）

版本检查 → 静态预审（原包：环境含 **Sage 需求判定与配置**——需要 Sage 却没配置则**暂停并向用户索取**，
提供后重跑；再检查结构/包络/实体/凭据/自包含/文档引用，`probe_package --static-only`，
**按资产并行** `--jobs`：并发轴是资产，不是类型）
→ 建批次 + `state.json` 状态机 → **准备副本**（一个阶段、三个子动作：
① `work_copy.py init` 复制（含文件数/字节自检）② `external_refs.py` + `mount_external.py` 校验并挂载外部资产
③ `check_copy.py` 副本可信性：文件集忠实 / 软链不越出副本 / required 已挂载）
→ 副本静态事实（供台账与报告引用，非门禁）→ 盘点台账（`build_inventory.py`）。

静态审查出的 P0 分两类：`P0-STRUCT`/`P0-ENVELOPE`（包不可读）**阻断**；其余（`P0-COMPLETE`/`P0-VERIFY`/`P0-SECRET`）
**记录并进报告**，避免交付方拿不到一份写清问题的报告。

### 阶段二：逐资产校验（主智能体委派子智能体）

1. `dispatch_asset.py --all` 按资产类型从 `asset_types/<类型>/contract.md` 生成
   `<run>/agents/<资产>/contract.md`；
2. **校验口径按维度**（`assets/validation-dimensions.json` + `references/validation-dimensions.md`）：
   除 `task`（harbor oracle/nop）外，**不规定 validate 的形式**；子智能体按该类型的维度逐条给结论
   （P1 必查、P2 建议，级别写死，不得自创 P0）；
3. 每个资产派**一个全新子智能体**（独立会话），只读自己那份合约：
   配置独立环境 → 执行用例（`run_cases.py` 或资产自带 `validate/run.json`）→ 核验结果 →
   **部署核验**（model 权重+推理 / environment 环境+探针 / MCP initialize+tools/list+最小调用）→
   **写 `usage.md`** → **自查误判**；
4. **harbor 与 Sage 必须串行**；其余资产可并发（建议 ≤8）；
   Sage 配置缺失时子智能体上抛，由主智能体向用户索取 `SAGE_BASE_URL`/`SAGE_API_KEY`；
5. 每个子智能体写 `agents/<资产>/findings.json`（`confirmed` / `dismissed` / `blocked`）
   + `usage.md` + `deployment.json`；
6. `collect_asset_reports.py --run <run>` 汇总：只计 `confirmed`、`dismissed` 留档、
   合并 `usage.md`；完成态缺 `usage.md` 或结构不合规直接报错。

### 阶段三：汇总复核

重跑判定（`probe_package --run-dir --evaluate`，把 `P0-SAGE`/`P0-HARB-RUN`/`P1-HARB-LINT`
从 na 变成真结论）→ 汇总复核（冲突以机检为准；blocked 不算通过）→ 写报告 + 登记填表
→ `check_coverage` + `check_report` 两道门禁（都 error 0）
→ 登记填表（`asset_ids` / `external_refs` / `build_list` / `check_list`）→ 报告门禁
→ `prune_evidence` → `stamp_report` → `work_copy clean --verify`（复核原包未被改动）。

### 旧版说明：开跑前两道门

1. **版本检查**：`update_skill.py` 查远端 tag。有新版但装法/权限不支持自动更新 → 直接终止，
   要求「手动更新 skill 后重试」（`--ignore-update` 可强行继续）。
2. **预审**：`preflight.py` 校验环境（Python、可用 harness、docker/harbor、Sage 配置）与包格式
   （包根不得有 asset.json、子目录必须是资产、必需字段、asset_type 八类、asset_id 四段式（项目编号/命名空间/类型/名称）、包络校验）。
   任一阻断即终止并打印问题清单，**不建批次、不起 agent**（`--skip-preflight` 可绕过误报）。

报告落盘：`<run>/skill-update.json`、`<run>/preflight-report.json`。

## 1. 确定范围、阅读并建立使用说明

以用户指定的原始资产目录为资产根目录，按 [references/local-assets.md](references/local-assets.md) 发现资产与入口。所有路径、服务和版本均从当前资产包读取。

先枚举 README、交付说明、asset_protocol、SKILL.md、接口 schema、依赖、权重及校验文件、数据、examples/cases、真值和历史报告。忽略已有 `asset-runs/`、缓存、AppleDouble `._*`；重复包和版本分别标记来源，比较 manifest/权重 hash 与入口后确定目标版本，不混用旧权重、新代码和另一版本基准。已有报告可用于登记其验证结果；执行新验证时以原始输入、代码及响应为依据。

在原始资产根目录下创建 `<资产根目录>/asset-runs/run-[YYYYMMDD]-[hhmmss]/`（**批次目录名唯一规范形式**：`run-` + 8 位日期 + `-` + 6 位时间，本地时区），中间结果和最终产物统一放入该目录。后文产物路径均相对此 run 目录。每次新运行使用唯一 run_id；恢复时复用原目录。保留原始资产文件，盘点时排除 asset-runs，避免将运行产物再次登记为资产。写入：
- `inventory.json`：资产 ID/类型/版本/来源路径/关键文件 SHA256/关联资产/证据路径/待补信息。
- `envelope-report.json`：**只校验、不构造**。用 `scripts/validate_envelope.py` 校验包内已有资产描述文件（`asset.json`/`catalog.json`）是否符合规范 §4 公共包络（schema 见 `assets/asset-envelope.schema.json`，含 §5 类型专有要求与 §6/§7 约束），逐资产给出 error/warning 与字段路径，并核对**本地实体是否真的在包内**（路径可达、`size_bytes`/`sha256` 一致，≤64MB 的文件实测摘要）；schema 交叉校验有 `jsonschema` 就用、没有就用内置轻量实现，报告中如实标注引擎；包内没有描述文件时记 `no_envelope` 并说明缺失，不由 skill 代写包络。
- `usage.md`：各资产用途、适用边界、输入字段及单位、输出字段及单位、运行环境、实际入口与示例命令；明确本地路径、服务端路径和下载 URL。
- `state.json`：各阶段 pending/running/completed/failed/blocked/not_applicable 的**分型值**（见第 3 步）、产物路径及恢复入口。

**在副本里执行，产物写回原包**：所有会运行包内代码、写中间文件、需要清空输出目录的操作都在副本中进行，用 `scripts/work_copy.py` 管理：

批次目录统一用 `scripts/new_run.py` 生成，不要自己起名字：

```
python scripts/new_run.py --package <资产根目录>          # 创建并打印 asset-runs/run-[YYYYMMDD]-[hhmmss]
python scripts/work_copy.py init  <资产根目录> --manifest  # 省略 --run-id 时自动生成规范名
python scripts/work_copy.py clean <资产根目录> --run-id run-YYYYMMDD-hhmmss --verify
```

`work_copy.py` 会校验批次名：不符合 `run-[YYYYMMDD]-[hhmmss]` 直接报错；续跑/补录历史批次时加 `--allow-nonstandard` 放行。

- 副本默认放 `<资产根目录父目录>/.asset-work/<run_id>/`（可用 `--work-root` 或 `ASSET_WORK_ROOT` 覆盖，不可写时回退 `$TMPDIR`）；复制时跳过 `asset-runs/`、`__pycache__`、`*.pyc`。
- `init` 复制完会**自检副本完整性**：文件数与字节数必须与源一致。**不核验、也不生成包根 `SHA256SUMS`**——它常把历史 run 产物一并登记，且不是交付判据；实体级摘要由 `validate_envelope.py` 按 `asset.json` 里声明的 `sha256` 核对。任一项不符就删掉副本、把原因写进 `work-copy.json` 并以非 0 退出——不允许在"可能缺文件"的副本上跑用例。
- **历史批次只增不改**：每批核验一律新建 `asset-runs/run-[YYYYMMDD]-[hhmmss]/`，**不得删除、覆盖或清理已有的 run 目录**；需要重跑就换新 `run_id`，旧批次原样保留作为审计链。确认要删除某个旧批次时必须先问用户。
- **不参考包内已有的核验结果**：`asset-runs/` 下已存在的历史批次（无论谁跑的、结论是什么）**一律不读**——
不作为 expected 来源、不当基线、也不比较差异。核验结论只能由「资产实体 + 资产自己的声明 + 独立复算」得出；
报告只描述本次批次的结果，不写"与上一批相比""整改对照"这类跨批次对比。
- **原始包只写一处**：`<资产根目录>/asset-runs/<run_id>/`（最终产物：inventory/usage/state/cases/comparison/validation-report/登记表/部署记录，以及 `work-copy.json` 副本记录）。
- 副本内执行时继续设 `PYTHONDONTWRITEBYTECODE=1`（避免 `.pyc` 污染），shell 里比对文本时统一加 `LC_ALL=C`（中文 locale 下部分命令会输出「成功」而非 `OK`，直接比对会误判）。
- `clean --verify` 会删副本并复核原包文件数/字节数，结果写进 `work-copy.json`；清理失败或复核不通过要记为阻塞，不能静默留副本。副本路径必须位于资产根目录之外，脚本会拒绝删除根目录内的路径。
- **中间产出不随包交付**：case 跑完、报告与覆盖门禁写完后，用 `scripts/prune_evidence.py --run <run>` 清理逐 case 工作目录（`*/work/`，含 `out/` 与日志）、可由包内脚本重建的数据/参考目录（`_prepared/`、`refwork/`、`data-all/`、`data-offline/` 等）、探针 `out/`，以及 `registration/` 之外的大体积实体文件，**只保留报告类证据**（`*.md`/`*.json`/`*.txt`/`*.log`/`*.xlsx`、`registration/`、`scripts/`、`deployment/probes/*/probe.json`）。清理清单与前后体积写 `evidence-prune.json`，台账里被清理的 `actual_output` 标 `actual_pruned: true`，脚本同时把「证据保留口径」小节注入 `validation-report.md`。不进包的只是**可用原命令重跑复现**的原始输出；逐 case 的检查数值与判定已在 `cases.json`/`comparison.json`/执行报告里。要打包交付或长期归档时先跑这一步，避免一个几 MB 的工具包被 GB 级中间产物撑大。

逐项建立“case → 输入 → 执行入口 → 输出 → 真值 → 比较规则”的映射。范围或目标平台缺失时先完成本地分析；仅询问影响执行的缺失信息。用户只要编写 skill/方案时交付文档，不启动业务计算或外部注册。

完成条件：每项范围内资产均有类型、入口或不可执行理由、依赖、输入输出、来源证据；缺失信息显式列出。

**资产自包含校验（必做，盘完立刻做）**

资产入库后是**独立存在的单元**——别人只拿走一个资产目录。因此资产目录内的任何文件都不得引用目录外的文件/目录，
唯一允许的外部引用方式是本资产目录下的 `external_assets.json` 按资产编号声明（见第 2 步与 `references/registration.md`）。

```
python scripts/check_selfcontained.py --package <资产根目录> --json-out <run>/selfcontained-report.json
```

它逐个资产检查两类东西：① `asset.json` 里的本地路径（`spec.artifacts[].uri`、`spec.asset_protocol` 的 `repository_uri`/`path`）；
② 资产目录内脚本/配置/文档里的 `../`、`/home/…`、`C:\…`、`~/` 等引用。解析后越出资产目录即违规，报告会指出是
「指向包内另一个资产」（应改用 `external_assets.json`）、「指向包内共享位置」（应随资产目录交付）还是「指向包外本机路径」。
文档（`.md`/`.txt`）里的路径只算提示，不算违规。`validate_envelope.py` 对 `asset.json` 里的实体与协议路径已按同一规则判 error。

**越界即 P0 阻断**：不得因为"打包时还在同一个压缩包里"就放行。

## 2. 资产登记填表（对外发版资产清单）

读取 [references/registration.md](references/registration.md)，逐列填法、长度基准和真实样例见 [references/registration-examples.md](references/registration-examples.md)。填的是**对外发版资产清单**（规范 §7，23 列，首列为资产ID），不是内部管理清单；内部管理用的资产编号、校验、资产校验报告、记录人、集成负责人、集成状态不进对外清单。

**表头以 skill 内置 schema 为准**：填表标准是 `assets/external-list-schema.json`（对外发版清单 23 个字段的名称、顺序、类型、枚举与填写口径，取自规范 §7.3）。**不检查、不套用用户自定义模板**，也不为了适配某个模板改写字段集；飞书 CLI 在外发环境不可用，故表头已固化在该文件里。用户显式指定另一份 schema 时，才把该 schema 落成 `registration/schema-snapshot.json` 并记录与内置 schema 的差异，否则一律以内置为准。**资产ID 由包络生成，不手写**：先跑 `python scripts/asset_ids.py --package <资产根目录> --rows rows.json --inject`，它把包络里的 `asset_id` 去掉 `sciasset://` 前缀写进「资产ID」列，即 `{project-id}/{namespace}/{asset-type}/{slug}`——**不含版本号**（规范 §4.1 要求 asset_id 稳定），版本由清单的「版本」列表达。

**外部资产引用是可选文件，存在即校验**：资产目录下有 `external_assets.json`（声明包内未随附、需平台按资产编号解析的资产），先跑 `python scripts/external_refs.py --package <资产根目录> --rows rows.json --inject`；它校验 asset_id 四段格式、asset_version、target_path（相对 POSIX 路径、不得越出包根）、重复引用，通过后把引用编号写进清单最后一列「资产关联」——只放 `external_assets.json` 里声明的 `asset_id`（去 `sciasset://` 前缀、英文逗号分隔、不重复），没有该文件时该列留空（不写「不适用」不写描述）；`required` 可不填，缺省视为 true。文件不存在则跳过，该列保持原值。校验不通过时必须停下修包，不能带着不合规的引用继续登记。

**用脚本生成表格，生成即自检**：把每行内容整理成 `rows.json`（`{"rows":[{...}],"cases":[{...}]}`，键名与 schema 的 `header` 一致），然后

```
python scripts/build_list.py --rows rows.json --out registration/科学数字资产清单.xlsx
```

脚本按内置 schema 建表头、加枚举下拉、写「用例明细」与「字段口径说明」，生成后**自动调用 `scripts/check_list.py`** 自检（表头逐列一致、枚举合法、必填已填、版本语义化、`资产名称+版本` 唯一、用例明细引用可解析）；自检不通过时以非 0 退出并保留 xlsx 供修表。只有用户显式指定其他 schema 时才加 `--schema`。

**不需要事先安装 openpyxl**：`scripts/_deps.py` 依次尝试「环境已装的 → skill 自带 `vendor/`（openpyxl 3.1.5 + et_xmlfile 2.0.0，纯 Python 随仓库分发）→ 自动安装到 `vendor/`」，三者都不成才报错并给出修复命令（`ACI_ASSET_VERIFY_AUTO_INSTALL=0` 可关闭自动安装，离线环境靠 `vendor/`）。生成日志会打印实际用的 openpyxl 版本与来源，写报告时可据此注明。

「用例明细」sheet 的**用例名称要用资产自带 `validate/cases.json` 的 title**（给 `--package` 会自动补），不要把预期值塞进名称列。

输出 `registration/科学数字资产清单.xlsx`（由 build_list.py 生成并通过自检）、`registration/check-list-report.json`（自检结果落盘）、`registration/field-evidence.json`、`registration/asset-row-map.json`。严格执行"一资产一行"：每个独立资产在资产明细恰好一行，23 个字段逐项处理；行标识用「资产ID + 版本」，`asset_id` 记在 asset-row-map.json，内部编号（如有）记在行映射与证据文件。以 asset-row-map.json 核对 inventory 与 Excel 的登记集合；缺 case/真值/执行条件也必须登记。**资产协议不入表**——它只写在 `asset.json` 的 `spec.asset_protocol`；验证报告路径写 field-evidence.json，必要时在「质量说明」末尾一句指路。表内描述简短、口径一致，详细来源与执行状态放证据文件；仅填表时可直接采用匹配当前资产与版本的已有报告结论。

登记表填写和平台实体注册分别记状态；登记表本身不是验收结论，结论以 `validation-report.md` 为准。若用户要求平台注册，按平台当前 schema 生成实体、按引用依赖顺序提交，并保存实体 ID/回执。没有平台接口时完成表格和可生成的实体草稿，标记“平台未注册”，保留所需信息，不能把填完 Excel 称为平台注册成功。

完成条件：表格可重新打开，表头与 `assets/external-list-schema.json` 逐列一致（`scripts/check_list.py` 无 error；若用户显式指定其他 schema，则以 schema-snapshot 为准且差异已在 field-map.json 说明）、每个资产恰好一行、必填项缺口明确、枚举值在词表内、关联可解析，表内结论与所引用报告/`comparison.json` 一致。

## 2.4 skill 资产的测试说明（必须先读，按它执行）

**skill 是给 agent 用的，所以验收必须上 agent**：让 agent 使用这个 skill 完成一个任务，看它交出的产物是否达标。
只跑 `validate/` 里的脚本**不算** skill 的验收。提供方必须在 `validate/` 下给一份 Markdown 说明文档
`validate/readme.md`（模板见 `assets/skill-validate-readme.template.md`），写清三件事：

| 要素 | 要写什么 |
|---|---|
| **Agent** | 建议的 agent harness（DSH / Claude Code / 平台 Agent…）+ 怎么把 skill 交给它；建议的 agent model + 是否必须特定模型 + 换模型的差异；备选 harness |
| **测试任务（怎么测）** | 让 agent 用哪个 skill 完成什么任务、**输入什么**、**输出什么**，最好给可直接粘的提示词模板 |
| **通过门槛** | 指标阈值（如 `value_est_exact = 0`）或**对 agent 产物**的验证脚本（如 `validate/validate.py`） |

```
python scripts/check_skill_spec.py --package <资产根目录> --check --json-out <run>/skill-validate-readme.json
```

- 文件名固定为 `validate/readme.md`（Markdown）；`test-spec.md` / `test-spec.json` 已废弃，出现会提示改名。
- **按文档执行**：用声明的 agent harness 与模型跑任务，再用声明的门槛判通过。
- **找不到建议的 harness** 时，可改用系统里已有的 agent harness 替代，但必须在报告里写明「建议 X、实际 Y、原因」。
- Sage A1.5 附加测试**沿用同一 harness**（只换后端模型）：复用 skill 验收的命令加 `--backend sage`，后端参数取自 `SAGE_*` 环境变量；这是流程规则，不需要在验证说明里单列一节。
- 缺文档或要素不全 → 记 **P0**（属于"没法验证"），不得跳过。

### 2.4.1 怎么跑：独立 CLI 进程 + harness 预设

skill 的 agent 验收**一律用 `scripts/run_skill_agent.py` 起独立进程跑**，不要在当前核验会话里让本 agent 直接做。

```
python scripts/run_skill_agent.py --skill <副本>/<资产目录> --out-dir <run>/agent/<资产> \
    [--harness auto|dsh|codex|claude|cursor|gemini|opencode|aider] \
    [--backend harness|sage] [--json-out <run>/agent/<资产>-report.json]
python scripts/run_skill_agent.py --list-harnesses     # 看预设与"本机装了哪些"
```

**harness 选择**（适配器在 `scripts/harnesses/`，一个 harness 一个文件，内置 dsh / codex / claude / opencode / cursor / kimi / qwen / zcode（注意 zcode 用 `zcode-cli`，`zcode` 是桌面 GUI）：

1. 首选 `validate/readme.md` 建议的 harness（按名字/显示名匹配预设，要有本机可执行文件）；
2. 建议的没装 → 按预设顺序挑一个**已安装**的，证据里写明「建议 X、实际用 Y、为什么」；
3. 一个都没装 → 报错并让你就地固化：`--harness-cmd "<本地命令模板，用 {prompt} 占位>"`；
4. 适配器之外的 harness 先就地分析：`--show-help <名字>` 或直接跑 `<bin> --help`，确认一次性调用的子命令与自动化开关，
   再用 `--harness-cmd` 固化（**用户环境千变万化，适配器只是加速，不是限制**）；
5. 每个适配器带 `priority`（1=整包跑通、2=最小包跑通、3=可调用但不稳定、4=仅登记/未鉴权），
   `--harness auto` 按 `(priority, order)` 选，且**跳过 `verified=blocked` 的**（如未鉴权的 cursor）；
6. 新增 harness = 在 `scripts/harnesses/` 加一个文件（`HarnessAdapter` 实例）并在 `__init__.py` 追加一行，
   **不要**改调用方逻辑；桌面应用等确实没有 headless CLI 的，标 `headless=False` 并写清原因（ZCode 有 `zcode-cli --prompt`，故按 CLI 支持）。

**provider / 模型**：默认**用 harness 自己配置的默认 provider 与模型**，脚本不覆盖。
**Sage 测试**：沿用同一 harness，只换后端 —— `--backend sage` 时从 `SAGE_BASE_URL`/`SAGE_API_KEY`
（含 `SAGE_LLM_*` 别名）读取，按预设声明的方式注入（env 变量或配置补丁）；预设声明不支持自定义后端（如 cursor-agent）时明确失败，不偷用默认后端。

跑完自动用 readme 声明的门槛脚本判 **agent 产物**（`--artifact <产物目录>`），证据落 `agent-<资产>-report.json`。

**沙箱提示**：nested dsh 要写 `$DSH_HOME/profiles/*/cordis.yml`，被核验沙箱（workspace-write）挡住时用
`--dsh-home isolated`（复制 profiles 到 run 目录、node_modules 软链；**凭据绝不落盘**——只在内存里解析 `*_API_KEY` 并经环境变量注入子进程，跑完还会清理任何残留凭据）；
默认 `auto` 会先探宿主可写性，失败且命中沙箱关键词时自动隔离重试一次，首次现场留 `agent-<资产>-attempt-01-sandbox-*.txt`。

## 2.5 外部资产挂载（依赖外部资产的用例必须先做）

用例若用到**别的资产**（`external_assets.json` 里声明的那些），不把它们放到位就跑不起来。挂载在**工作副本内**完成，原资产包不动：

```
python scripts/mount_external.py --copy-root <副本根> \
    --origin-package <原始资产包根> [--search-root <用户给的挂载目录> ...] --json-out <run>/external-mounts.json
```

`--copy-root` 就是 `.asset-work/<run_id>/`；`--origin-package` 用于按优先级到包外找资产。

**① 先找同包资产**：副本里已有的各资产目录（`<副本根>/<资产目录>/asset.json`，校验时已被 `work_copy` 一起复制进来）按
`asset_id` + `asset_version` 匹配。命中就直接用，不复制。

**② 同包没有才到包外找**：用户指定目录及其**一级子目录** → 原始包的**其他资产目录** → 原始包**父级目录下的二级子目录**。
找到后整目录**复制到 `<副本根>/<资产目录名>/`**（与消费方同级；同名且不同 asset_id 时加后缀）。

**③ 按 `target_path` 建软链**：在**消费方资产目录内**建 `target_path → <副本根>/<资产目录名>` 的绝对软链，
`target_path` 的父目录不存在就先建出来（不要因为"路径不存在"报错）。软链指向副本内的资产，原资产不会被写入。

- 一个外部资产被多个资产引用时，副本里只放一份，各自建链。
- 找不到就跳过并在报告里声明：**不中断校验**，`external-mounts.json` 记 `status: incomplete` 与 `required_missing`；
  是否真的影响结果由用例执行说话——依赖它的用例跑不通就记 `blocked`/`failed`，跑通了照常 pass。
- 自包含校验认得这条合规通道：软链指向目录外但路径等于该资产声明的 `target_path` 时只记 note，不算越界。
 **容器内绝对路径不算越界**：若资产自身声明了容器（`spec.metadata.environment_type=docker`、`image`/`base_image`、
或自带 `Dockerfile`/`compose.yaml`），或**同包存在声明了容器的 `environment` 资产**，则文本里的 `/opt/…`、`/data/…`
这类路径记为 note（运行时在容器内可解析）；但 `/home/…`、`/Users/…`、`/root/…`、`/mnt/…`、`/scratch/…` 仍按越界判
（指向宿主机，资产入库后必然失效）。没有容器证据的资产，绝对路径一律判越界。

- **挂载进来的资产不算本包资产**：从包外复制进副本的目录里带 `.mounted-external.json` 标记，
  包络/自包含/资产ID/清单/Sage 判定都会跳过它们——核验对象始终是原包声明的那些资产。

## 2.6 Harbor 任务包验证（task 资产：oracle/nop 全量双 trial）

资产目录含 `task.toml`（或 `dataset.toml`）时按 harbor 格式（harbor-framework/harbor，`task.toml` 的 `schema_version` 锚定版本）处理，
三种形态都在**一个资产条目**内：单任务包（目录即任务）、显式数据集（`dataset.toml` + 任务子目录）、隐式数据集（无 manifest 的多任务目录）。

**静态判定**已并入固定清单：`P0-HARB-STRUCT`（必需文件：task.toml 可解析、instruction.md 非空、environment/ 或
`[environment].docker_image`、solution/solve.sh、tests/test.sh）、`P1-HARB-DATASET`（dataset.toml 与任务目录双向一致）、
`P1-HARB-ENVELOPE`（asset_type=task、无未登记任务）。隐式数据集缺 manifest、verifier 依赖 LLM 打分、lint 可复现性建议
只作 **P2 建议**（不进清单）。

**执行层**（本节流程）：

```
python scripts/harbor_run.py --package <工作副本根> --run-dir <run> [--task-timeout 1800]
```

- 只走官方 CLI 的两条**伪 agent** trial，**全量、不允许抽样**：每个任务跑 `harbor run -p <任务目录> -a oracle`（注入 solution，期望 reward=1）
  与 `-a nop`（不注入，期望 reward=0）；两条都符合才通过，任一不符判 **P0（`P0-HARB-RUN`）**——判分体系坏了等于无法验证
- reward 从 job 输出结构化解析（trial `result.json` 的 `verifier_result`，兜底 `verifier/reward.txt|json`、`results.jsonl`），不手工 grep 容器
- **跑不了记 blocked，不算 na 也不算 fail**（责任在核验环境）：docker 不可用 → `blocked_docker`；harbor CLI 不在 → 自动装独立 venv
  （`ACI_ASSET_VERIFY_AUTO_INSTALL=0` 关闭），装不上 → `blocked_missing_harbor`；`os=windows`/`gpus>0`/`${VAR}` 宿主缺失 → 对应 blocked；
  blocked 项写进报告并显式列出，通过率分母 = 全部任务，不宣称闭环
- `harbor lint`（0.24+）的正确性发现 → `P1-HARB-LINT`；可复现性建议 → P2 建议；版本无 lint 子命令时如实记「未采集」
- 执行一律在**工作副本**内（会构建镜像、跑容器），原始包不动；job 原始输出落 `<run>/harbor/<任务>/<oracle|nop>/`，
  交付前由 `prune_evidence.py` 只保留 reward 证据
- **报告必须合并两处发现**：probe 的静态 harbor 结论与 `harbor-run-report.json` 的执行结论（`probe_package.py --run-dir` 已合并）
- **task@harbor 不触发第 6 步 Sage 附加测试**（oracle/nop 是确定性伪 agent），Sage 小节记「不适用」及原因

## 3. 注册 MCP、部署模型

读取包内配置和启动脚本；记录计划使用的解释器、工作目录、依赖、权重、设备、端口和客户端。复用可用服务；检查现有配置后仅增加或更新目标条目。已获得的部署/注册授权沿用，正常执行；缺目标平台、凭证或所需权限时完成本地配置和检查，并明确具体阻塞，不设置额外的固定审批步骤。

**有 MCP：** 区分 stdio 和 Streamable HTTP，依据目标客户端真实配置格式注册。stdio 使用绝对解释器/脚本路径并确保依赖和资源路径可解析；HTTP 使用文档完整端点。保存脱敏配置、注册结果，执行 initialize、tools/list，核对工具名称及 schema，再做最小业务调用。仅生成 JSON、进程启动或 HTTP 200 都不足以判定注册成功。没有可操作客户端时，区分“直连验证成功”和“客户端未注册”。

**有模型：** 核对权重与预处理/词表/描述符/模型架构版本，按提供环境建立隔离运行环境；优先复用包内推理或服务入口。CLI/库可调用部署与常驻服务部署分别记录；用户要求服务时必须有可访问推理端点、进程管理及启动/停止方法。记录实际加载权重、hash、设备、依赖版本、命令、日志和一次推理响应。仅有远程模型别名时记录远程依赖，不声称本地部署权重。只有权重无入口时，依据架构说明构建最小适配器；架构信息缺失则阻塞该模型分支。

部署与探针在副本中执行（`scripts/work_copy.py init` 之后 cd 进副本），`deployment/` 仍写回原始包的 run 目录。凭证通过环境变量/凭证存储引用，日志不包含密钥。包内没有 MCP 端点或没有可部署组件时，不要笼统写 `not_applicable`，按两种情况区分并记入 state.json：

- `not_applicable_no_such_asset`：包内确实没有该类型资产（例如纯数据/工具包没有模型、没有 MCP 服务）——这是合规跳过；
- `not_supported_by_skill`：包内有该类型资产，但本 skill 没有对应验收步骤（environment 的镜像/硬件/网络策略、trajectory 的 ATIF 结构、benchmark 的 metrics/submission/组合引用等）——这是能力缺口，必须在 state.json 与交付说明里写明"未覆盖"，不得用 not_applicable 掩盖。

没有 MCP 仅有函数描述或 CLI 时，记录"无 MCP 端点，采用 CLI/库直连验证"，并保留最小业务调用（含一次预期失败调用）的请求、响应与退出码。

## 4. 跑给定 case

运行前读取 [references/validation.md](references/validation.md)，按其中的用例规范生成 `cases.json` 并固定比较协议；runner 在副本中跑，`actual/`、`responses/`、日志与报告写回原始包 run 目录。在输出 Excel 的“用例明细”按一 case 一行填写，用“资产名称（版本）”关联资产明细（对外清单没有资产编号列，内部编号如存在则放在 asset-row-map.json）；多个 case 不重复新增资产行。优先使用包内 runner/verifier；先检查其覆盖范围、默认输出目录、环境和是否会覆盖基准，必要时在副本中运行。平台 Agent 用例按给定 prompt 和工具链运行；直接 Python 推理只能证明本地入口，不能替代 MCP/Agent 接入验收。

每个 case 保存原始输入、实际输出、stdout/stderr、退出码、时间、模型/服务版本；每次工具调用立即保存 `sequence/service/tool/arguments/response`，包括失败、重试和轮询。脱敏认证数据，科学响应保留完整。以本次结果填充 `actual/` 和 `responses/`，不得复制历史 expected_output 作为新输出。

异步任务保存真实 task_id 并查询该任务；超时标记未完成，避免重复提交。遵循资产自己的轮询/重试协议；未规定时只对短暂连接失败至多重试两次，参数错误修正后单独记录，持续相同失败停止该 case。独立 case 可继续。中断恢复前核对输入、版本和协议，再复用同一 run 的完成产物。

全部 case 跑完后**清理中间产出**（在写报告与覆盖门禁之后、打包或交付之前）：

```
python scripts/prune_evidence.py --run <资产根目录>/asset-runs/<run_id> [--keep-work] [--dry-run]
```

它按保留规则删掉 `*/work/`、`_prepared/`/`refwork/`/`data-all/`/`data-offline/` 这类可重建目录、`deployment/probes/*/out/` 与 `registration/` 之外的大体积实体文件，把清理清单与前后体积写进 `evidence-prune.json`，给 `cases.json`/`comparison.json` 里被删的 `actual_output` 打 `actual_pruned: true`，并把「证据保留口径」小节注入 `validation-report.md`。不要用 `rm -rf` 手工删——台账标记、报告口径和清理记录要一起落下。需要留原始输出时加 `--keep-work`（只清大体积实体文件）。

**收尾最后一步：写上校验 skill 版本**（必须在 prune 之后）：

```
python scripts/stamp_report.py --run <资产根目录>/asset-runs/<run_id>
```

它把校验 skill 版本与生成时间写成报告开头的 **YAML front matter**（`skill` / `skill_version` / `skill_commit` / `generated_at`，幂等，旧版文末小节会被迁移删除），正文不再出现版本信息；并给 run 内所有 dict 型证据 JSON 补 `skill` 字段（`{name, version, commit, version_source}`）。各脚本产出的 JSON 由脚本自己打戳；`cases.json`/`comparison.json`/`state.json` 这类由执行方整理的台账靠这一步补齐。版本号唯一来源是仓库根 `VERSION` 文件，有 git 时同时记提交号。补录历史批次用 `--version/--commit` 显式指定，正常流程不要用。

完成条件：清单中所有 case 都有执行状态和证据；预期失败用例收到约定错误算通过，运行环境故障不能代替预期错误；`evidence-prune.json` 存在、`validation-report.md` 含「证据保留口径」小节，且文件开头 front matter 带 `skill_version` 与 `generated_at`。

## 5. 真值比较、报告和回填

写报告前**必须先跑一次带 run 目录的判定**，把固定清单的结论（尤其 `P0-SAGE`）落到 `probe-report.json`：

```
python scripts/probe_package.py --package <包根> --run-dir <本次 run 目录> --evaluate \
    --json-out probe-report.json
```

`--run-dir` 不能省：它读取 `sage-need.json` / `sage-config.json` / `sage-a1.5-report.json`，
少了就判不出 `P0-SAGE`（需要 Sage 却没跑通会被漏判）。报告里的每条 P0/P1 都要能在这份 JSON 里找到对应
`check_id`，覆盖表的 `na` 理由也照抄进去。

按固定协议输出逐字段 `comparison.json` 以及中文 `validation-report.md`，格式见验证参考。写报告前先跑覆盖度门禁：`python scripts/check_coverage.py --cases cases.json --inventory inventory.json --run-dir . --report validation-report.md`，它按 `assets/case-minimums.json` 的每类型下限核对用例数，把覆盖度小节注入报告并写 `coverage.json`；任何类型低于下限（或包内有该类型资产却没有用例）时报告必须写「覆盖不足」，不得宣称闭环完成。报告只写本次运行结果与 expected output 的对比和判定，保持简短；**问题清单固定分三级：P0 阻断（不可计为有效交付）、P1 重要（规范强制要求不符）、P2 建议（可改进）**，每条带编号（P0-1…）、**归属**与证据——归属必须写明「属于哪个（哪些）资产目录名」，包级问题（如包结构）写「包级」；没有归属的问题清单不可接受（`check_report.py` 会告警）。某一级为空写「无」，三级全空时写「未发现问题」；`asset_id` 类问题的整改要求要照抄完整格式规范（`sciasset://{project-id}/{namespace}/{asset-type}/{slug}`，project-id 为项目编号（见项目任务书首页）、namespace 自拟、asset-type 为资产类型、slug 为资产名称）；写 md 时表格单元格内的竖线必须转义成 `\|`（反引号里的也要转义，如 `--vcf <a.vcf\|a.vcf.gz>`、`任务\|操作标签`），裸 `|` 会把表格切错列；写完后跑 `python scripts/check_report.py --report validation-report.md` 自查，缺分级或表格竖线不一致会直接报错；模型只做推理并与 expected output 比较，不与训练日志比较，不写资产登记、部署、哈希等内容。没有 expected output 或阈值时给出差值与“未判定”，不宣称通过。

根据验证报告中的结果回填 Excel 的“评价指标∣验收条件”和“质量说明”；验收条件先概括本次跑的是哪几类用例、各自检查什么，再写通过数量和阈值（通过率必须注明分母与范围，未执行项不计入分母且显式标注），不能只写“N/N 通过”。对外清单没有“校验”“资产校验报告”列：结论并入“质量说明”，报告路径写入 field-evidence.json；若用户另用内部清单，按该表模板的规定处理。回填后重新打开工作簿检查。只有所有必需分支完成且证据存在时宣称闭环完成。有阻塞仍生成报告，写明哪些 case 未完成对比及原因。最终提供使用说明、登记表、部署信息、原始记录、比较数据和验证报告路径。

### 以下情况**不算缺陷**，不要写进问题清单（避免噪音与误伤交付方）

| 情况 | 为什么不算 |
|---|---|
| 资产脚本里**硬编码**自己 `external_assets.json` 声明的 `target_path` / 依赖目录名 | `target_path` 是交付方自己定的，写死与读声明都属实现细节；只有「声明与实体不一致」才判缺陷 |
| 说明文档里出现的**产物文件名**（`report.json`、`interpolated.csv`…）在包内不存在 | 那是运行产物，不是包内路径 |
| `spec.asset_protocol` 缺 `repository_uri` / 缺四段 | 规范未强制要求该字段，校验时不检查其内容 |
| 示例包里的**占位编号/占位单位/占位 URI** 在包 readme 已明示为示例 | 演示用途，正式资产按任务书填写即可（可在 P2 提一句，不必升 P1） |
| 资产内部实现风格（日志格式、参数命名、是否拆函数） | 与"可用、可复现、可验收"无关 |
| 资产 `lifecycle` 为 `draft`（或任何 lifecycle 取值） | `draft` 就是正常的交付状态，规范未要求交付前必须 validated；不判 P0/P1，也不要写进 P2 |
| 清单「敏感级别」词表与 `governance.access` 档次不完全对应（如 access=public 无对应档，按最低档填「内部」） | 属**清单词表缺口**，由清单维护方扩展档位；填最低档是对的，不判缺陷 |

## 6. Sage A1.5 附加测试（不计入判定）

涉及大模型的资产必须在 **Sage A1.5** 上再跑一遍。`sage_probe.py detect` 判定是否需要：**包内有 skill 资产即判为适用**（skill 是给 agent 用的，验收本身就要在 agent 上用模型完成真实任务，Sage 作为兼容性后端一并跑）；其他类型则看包内是否出现 `LLM_*`/`OPENAI_*`/`chat/completions`/model-backed 等证据（人工可 `--assume-llm` 强制）。它回答的是"换到核验方的大模型后端还兼不兼容"，**不是资产合格与否的判据**：结果写进报告独立小节与 `sage-a1.5-report.json`，不进入通过率分母、不进覆盖度门禁，也不改变第 5 步的结论。

先判定要不要测：

```
python scripts/sage_probe.py detect <资产根目录> --json-out <run>/sage-need.json
```

它按「有无 skill 资产」+ 包内证据（`LLM_*`/`OPENAI_*` 环境模板、`chat/completions` 调用、model-backed 适配器、Sage 后端开关、asset.json 的模型依赖）判定；只有既无 skill 资产又无这些证据时才记 `not_applicable_no_llm_asset`。

需要测时先解析配置，优先级 **CLI > 环境变量 `SAGE_BASE_URL` / `SAGE_API_KEY` > 宿主机的 DSH 配置**（**模型名固定 `Sage-A1.5`，不从环境变量读**）（`~/.dsh/profiles/*/cordis.patch.yml` 里 models 含 Sage 的 provider；密钥只从环境变量读，必要时从 `~/.dsh/.credentials.yaml` **内存解析**后注入环境变量，不写任何文件）：

```
python scripts/sage_probe.py config --probe --json-out <run>/sage-config.json
```

- **退出码 0**：配置可用。用资产包自带的正确性 harness 把后端换成 Sage 跑一遍（例如包内 `run_correctness.py --backend-name sage-a1.5 --llm-base-url <SAGE_BASE_URL> --llm-model Sage-A1.5 --llm-api-key-env SAGE_API_KEY`），输出放 `<run>/validation-run/correctness-sage/`，再把结果写进 `sage-a1.5-report.json` 与报告小节。
- **退出码 3（配置缺失）/ 退出码 4（配置存在但连通性失败）**：脚本会打印"需要用户提供"的清单。此时**立刻按下面三步走**，不要静默跳过，也不要把别的模型结果代填为 Sage：
  1. **向用户索取配置**：只要 `SAGE_BASE_URL`（API URL）与 `SAGE_API_KEY`；模型名固定 `Sage-A1.5`，不需要用户提供。
     索取时明确告诉用户：**API URL 与 API KEY 可在端砚平台（书生·Intern-Discovery，`discovery-api.intern-ai.org.cn`）获取**；
     并请用户在**运行环境里设置环境变量**（或告知已配置在哪个 profile），**不要把明文密钥贴到对话里**。
  2. 用户给出后 `export` 再重跑 `sage_probe.py config --probe`；仍失败就再确认一次（地址/模型名/密钥是否同一环境）。
  3. **用户仍给不出可用配置 → 判 P0（`P0-SAGE`）**：`probe_package.py --run-dir <run>` 会据 `sage-need.json` +
     `sage-config.json`（+ Sage 报告）自动判 `P0-SAGE`，报告须写明"需先完成 Sage 配置（API URL / API KEY 取自端砚平台）
     才能交付"，**不得以「未测」「跳过」结案**。
- **退出码 4**：配置齐全但探测失败（地址/模型名/密钥无效），同样反馈用户。
- 包内没有可切换后端的 harness 时记 `not_supported_by_package`，说明原命令，不自行实现一刀切对接。

密钥只走环境变量，不写进任何文件、不写进交付包；报告与 JSON 里只记地址、模型名与"是否配置"，不记密钥值。

完成条件：`sage-need.json` 存在；`needed=false`，或 `needed=true` 且 **Sage 真的跑通**（`sage-a1.5-report.json` 状态 `completed`）；
若因配置原因没跑通，必须已向用户索取并失败 → 判 `P0-SAGE`（阻断交付），而不是记成 `blocked_missing_config` 就算完。
报告含「Sage A1.5 兼容性测试」小节，并声明该项本身不计入通过率。

报告与覆盖表写完后跑 `scripts/prune_evidence.py`（见第 4 步），把「证据保留口径」注入报告；没有这一步就说明中间产出还留在 run 目录里，交付前必须补上。要重新打包交付资产包时，先 prune 再压缩，`evidence-prune.json` 与 `validation-report.md` 一起进包。
