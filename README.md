# sci-asset-verify-skill

用于科学数字资产交付前的自查。资产包提交前，使用本 skill 完成一次完整核验，确认资产可用、清单合规、结果与期望值一致，并在交付环节之前修正不符合项。

## 用途

资产提交后，接收方将依据对外发版口径逐项核验。清单字段不完整、用例覆盖不足、结果与期望值不一致，均会导致交付被退回，并额外产生一轮沟通与整改。

本 skill 将上述核验要求前置到提供方一侧：采用与接收方一致的内置标准与判定规则，执行完整核验流程，产出可直接随包提交的资产清单与验证报告，减少交付环节的返工。

## 安装

本 skill 是**一个目录**，装到 agent 能读到的 skills 位置即可。推荐用 git 安装（这样才能用上"开跑自动对齐最新版"）。

### 0. 系统环境要求

| 项 | 要求 |
|---|---|
| Python | ≥ 3.10（仅标准库 + 随包 `vendor/`） |
| git | 仅"安装/自动更新"需要；离线拷贝安装可不要 |
| 网络 | 自动更新、`--check` 需要能访问 GitHub；核验本身不需要联网 |
| 第三方依赖 | 无（`vendor/openpyxl`、`vendor/jsonschema` 已内嵌） |
| Harness | Deepseek Harness / Claude Code / Codex / OpenCode / Kimi Code / Qwen Code / ZCode |
| 附加配置 | SAGE_BASE_URL/SAGE_API_KEY，用于 Sage A1.5 兼容性测试 |

#### 依赖说明

执行校验所必须的依赖库已随本 skill 置于 `vendor/` 目录，纯 Python 实现，MIT 许可，无需另行安装。运行时按以下顺序解析：当前环境已安装的版本、`vendor/` 内置版本、自动安装；三者均不可用时终止并输出修复命令。可在离线环境与干净容器中直接执行。


### 1. 用 git 安装（推荐）

Deepseek Harness：clone 到工作区的 .dsh/skills/ 或用户级 skills 目录

```bash
SKILL_DIR="<workspace-or-user-home>/.dsh/skills"
mkdir -p $SKILL_DIR
git clone --depth 1 https://github.com/KnowledgeXLab/sci-asset-verify-skill.git \
    "$SKILL_DIR/sci-asset-verify-skill"
```

其他 harness（Claude Code / Codex 等）：clone 到相应的 skills 目录即可，技能说明在 `SKILL.md`。

#### 自动更新

通过 clone 方式安装的 skill 支持在每次核验开始时自动检查并拉取仓库中的最新 tag（工作区有未提交改动时拒绝更新，不覆盖本地修改）。但是需要留意 agent 是否具有 skill 安装目录的写权限：

| 安装位置 | 自动更新 | 说明 |
|---|---|---|
| **工作区** | ✅ 可用 | 在会话工作区内，`workspace-write` 沙箱即可写 |
| **用户级** | ⚠️ 视权限 | 会话若只允许写工作区（`workspace-write`），`git checkout` 会被拒；此时脚本报 `无写权限，跳过自动更新`，需放宽权限或手动 pull |

要强制关闭自动更新，可指定环境变量 `ASSET_VERIFY_NO_UPDATE=1`。要手动更新，可执行以下命令：

```bash
python3 scripts/update_skill.py --apply        # 切到远端最新 tag，并自动跑一次自测
python3 scripts/update_skill.py --apply --no-update   # 本次不更新
```

### 2. 离线 / 无 git 的安装方式

下载并解压到 skills 位置也可使用（依赖已随 `vendor/` 打包，无网络也能跑），但**自动更新不可用**——`update_skill.py` 会提示"非 git 安装，请手动下载最新版"。

### 3. 验证安装

```bash
cd "<path/to/sci-asset-verify-skill>"
cat VERSION                                  # 打印当前版本
python3 tests/selftest.py                    # 自测：应显示「自测结果：N/N 通过」
python3 scripts/update_skill.py --check      # 与远端最新 tag 比对
python3 scripts/package/validate_envelope.py --help  # 任一脚本能跑即说明依赖就绪
```

## 使用方法

直接在 Harness 中提示 agent 使用本 skill 即可；也可把 `SKILL.md` 路径提供给 agent，由其按其中步骤执行。执行前需明确核验对象与核验范围，推荐的提示词如下：

```
用 sci-asset-verify-skill 自查 /data/delivery/some-package-2.1.0/ 这个包，
全量跑一遍，清单按对外发版口径填，交付前我想知道还有哪些项没过。
```

可根据进度调整范围：

- 材料尚未齐备，仅需确认缺口：「只做盘点和填表，先别跑用例」
- 服务已部署，仅需补跑用例：「跳过部署，直接用 http://xxx 那个服务」
- 上次执行中断：「接着 `asset-runs/run-20261114-105545` 那次继续」
- 只改了 `asset.json` 或说明性文件（实体没变）：「用增量复核，复用上次 run 的用例结果，只做静态重查 + 更新清单和报告」

资产涉及大模型调用且需进行 Sage A1.5 兼容性验证时，应提供 `SAGE_BASE_URL`、`SAGE_API_KEY`。未提供时，agent 将暂停并向用户索取，不会跳过该环节。

核验完成后，资产目录下生成 `asset-runs/run-[YYYYMMDD]-[hhmmss]/`（批次目录名固定为「日期-时分秒」，便于按时间追溯）。其中以下三项为主要交付物：

- `validation-report.md`：核验结论，含通过项、未通过项及原因
- `registration/科学数字资产清单.xlsx`：可直接随包提交的资产清单
- `comparison.json`：逐条用例的期望值与实际值

其余文件为过程记录，供接收方复核时查阅。

## 核验结论判读

### 1. 检查范围

包含六个**检查内容维度**：

1. 资产盘点与使用说明：核查版本、入口、依赖、输入输出是否完整可追溯，常见问题包括目录名与版本号不一致、入口脚本缺失、依赖未声明；
2. 资产登记：按对外清单 23 列填写，表头、枚举、必填项、版本格式、一资产一行、用例引用可解析性均由脚本校验。枚举值不在词表内、两行名称与版本重复等情况将直接报错；
3. 部署核验：存在 MCP 时完成注册并执行一次最小业务调用；存在模型时完成加载并执行一次推理。仅提供配置文件而服务不可用的情况不予通过；
4. 用例执行：使用资产包给定的用例逐条执行，记录输入、实际输出、退出码与耗时。用例缺失、期望值缺失、预期失败用例未按约定报错，均予以记录；
5. 比对与报告：逐项比对期望值，并按各类资产的用例数量下限核对覆盖度。通过率未注明分母、覆盖度不足却宣称完成的，将在报告中明确指出；
6. Sage A1.5 兼容性测试（仅针对涉及大模型调用的资产）：切换后端执行后单独成节，不影响交付结论。

### 2. 结论判读

**唯一验收来源是批次目录里的 `validation-report.md`**；登记表、清单、聊天记录里的说法都不构成验收结论，
只能转述该报告与 `comparison.json` 的内容。

#### 先看结论

报告第 1 节只给三种之一：

| 结论 | 含义 |
|---|---|
| **通过** | 所有给定用例执行且与 expected output 一致，无未判定项 |
| **不通过** | 存在 P0，或给定用例与 expected output 不一致 |
| **未判定** | 缺 expected output / 阈值 / 用例无法执行，**不等于通过** |

同时核对三件事：**通过率的分母**（planned/executed/passed 分别是多少）、**覆盖表**（任何类型的用例数低于下限，
报告必须写「覆盖不足」，不得宣称闭环完成）、**未执行项**（`blocked`/`skipped`/`not_evaluated` 必须逐条写明原因）。

#### 再看问题分级

问题清单固定三级，每条都带**编号**、**归属**（哪个资产目录，或「包级」）、证据与整改要求：

| 级别 | 含义 | 处置 |
|---|---|---|
| **P0 阻断** | 不可计为有效交付 | 必须修完重交：包结构/包络不合规、声明的实体缺失或摘要不符、无可用验证入口或用例结论不通过、包内出现凭据/明文密钥、harbor 任务包缺必需文件或 oracle/nop 不达标 |
| **P1 重要** | 规范强制要求不符，影响复现或验收 | 建议整改后重交：文档引用指向不存在的文件、版本口径不一致、声明与实体不符、文档事实/算术错误、验证说明与用例不一致、覆盖不足 |
| **P2 建议** | 可改进，不构成违规 | 由交付方自行取舍，不影响结论；Sage 校验中失败（`P2-SAGE-FLAKY`）属此级 |

要点：

- **P0/P1 只能来自 `probe-report.json` 的 `check_id`（`assets/audit-checks.json`）或子智能体按维度产出的
  `confirmed[]`（`assets/validation-dimensions.json` 的维度 id）**，级别写死在表里，执行者不得升降级；
  P2 不限制来源，清单外的观察也写进 P2
- **P0 只认资产自带用例/门槛的结论**；核验方补建的用例即使发现问题，最高只算 P1
- 有些情况**明确不判**（写了反而是噪音）：`governance` 取值、包根一级文件内容、`spec.asset_protocol` 字段、
  `lifecycle=draft`、资产内部实现风格、示例包里的占位编号/单位等，详见 [references/validation.md](references/validation.md)

#### 资产可交付标准

| 判定 | 条件 |
|---|---|
| **可交付** | `P0 = 0`，且维度覆盖达标（每个资产的 P1 维度都有结论），且没有未说明的未执行项 |
| **不可交付** | 出现任一 P0，或用例与 expected output 不一致，或覆盖不足却宣称完成 |
| **附条件交付** | `P0 = 0` 但存在 P1：按 P1 清单整改后重交；P2 仅作建议 |

Sage A1.5 兼容性测试是**附加项**，单独成节，不计入上述交付判定。**校验开始前**由预审把关 Sage 需求与连通性
（需要却未配置或探测不通 → 暂停并索取配置，不建批次）；**校验过程中** Sage 后端不稳定导致的失败（超时/限流）
只记 P2 建议（`P2-SAGE-FLAKY`），不阻断交付，也不允许以「未测」结案。

#### 可复现性

同一份包 + 同一版 skill + 同一用途（`--intent`）⇒ 同一结论。报告的 front matter 记录了 `skill_version`/`skill_commit`，
`probe-report.json` 记录了 `probe_fingerprint`：**指纹相同而结论不同，说明执行偏离，不是资产变了**，应重跑而不是改判。

## 执行流程

七步，分三段：**初始化**（1–5，主进程，秒级；出错就停）→ **动态检查**（6，逐资产派子智能体）→
**汇总复核**（7，门禁闭环）。

**实线框＝脚本自动执行（框内是脚本名）；紫色虚线框＝子智能体/AI 自主执行；红框＝会停下来等人。**

### ① 初始化（主进程）

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontSize": "13px", "lineColor": "#52606d"}}}%%
flowchart LR
    A["1 版本检查<br/>update_skill.py"] --> B["2 建批次 + 状态机<br/>verify_entry.py"] --> C["3 静态预审<br/>preflight.py + probe --static-only"] --> D["4 建副本（含挂载+可信性）<br/>work_copy / external_refs / mount_external / check_copy"] --> E["5 盘点台账<br/>build_inventory.py"]

    classDef script fill:#f8fafc,stroke:#94a3b8,stroke-width:1.5px;
    classDef stop fill:#fff1f0,stroke:#ef4444;
    class A,B,C,D,E script
    class C stop
```

| # | 步骤 | 脚本 | 关键点 |
|---|---|---|---|
| 1 | 版本检查与更新 | `scripts/update_skill.py` | 有新版且**不能**自动更新（非 git / 无写权限 / 工作区脏 / 开发分支）→ **停下**，提示手动更新后继续 |
| 2 | 建批次目录 + 状态机 | `scripts/entry.py` | `asset-runs/run-YYYYMMDD-hhmmss/`；`state.json` 记 13 个阶段的状态（pending/running/completed/failed/blocked/not_applicable），支持中断续跑 |
| 3 | 静态预审 | `scripts/gate/preflight.py` | ① 环境（harness / docker / harbor / **Sage 需求判定**）；② 通用检查；③ 按**资产**并行跑各类型 `asset_types/<type>/static.py` 拿判据；④ 统一判级。**主智能体复核筛除程序性误报**；仍有 P0 → 阻断并反馈用户修订后重跑 |
| 4 | 建资产副本 | `work_copy.py` → `external_refs.py` / `mount_external.py` → `check_copy.py` | 复制（自带文件数/字节自检）→ 校验并挂载外部资产 → 副本可信性（文件集忠实 / 软链不越出副本 / required 已挂载） |
| 5 | 盘点台账 | `scripts/package/inventory.py` | 基于副本静态事实产出 `inventory.json`（资产清单 + 关键文件摘要 + 待补项） |

**两处人工介入点（都不会被静默跳过）**

| 情形 | 行为 |
|---|---|
| 有新版但无法自动更新 | **终止**，提示「手动更新 skill 后重试」（`--ignore-update` 可强行继续） |
| 包**需要** Sage A1.5 但环境未配置或连通性探测不通 | **暂停核验**，附上索取清单（`SAGE_BASE_URL` / `SAGE_API_KEY`，模型名固定 `Sage-A1.5`，只放环境变量）；用户配好后重跑同一条命令即可继续 |

### ② 动态检查（逐资产派子智能体）

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontSize": "13px", "lineColor": "#52606d"}}}%%
flowchart LR
    G0["6.1 生成派活合约<br/>dispatch_asset.py --all"] --> G1["6.2 每资产一个子智能体<br/>agents/<资产>/contract.md<br/>（按类型合约执行）"] --> G2["6.3 自查误判 + 落盘<br/>findings.json / usage.md / deployment.json"] --> G3["6.4 汇总<br/>collect_asset_reports.py"]

    classDef script fill:#f8fafc,stroke:#94a3b8,stroke-width:1.5px;
    classDef ai fill:#f5f3ff,stroke:#8b5cf6,stroke-width:1.5px,stroke-dasharray:4 3;
    class G0,G3 script
    class G1,G2 ai
```

**校验口径按维度**：**不规定 validate 的形式**——资产可以没有 `validate/` 目录。
唯一的例外是 `task`：结构 / `oracle=1` / `nop=0` / lint 仍由 `asset_types/task/run_harbor.py` **机器判定**，
agent 只判它的语义层维度（指令可执行 / verifier 可判定 / 环境可建）。
子智能体按 `assets/validation-dimensions.json` 里的**类型维度表**逐条给结论：P1 必查（缺一条汇总报不合规），
P2 为建议，**级别写死、不得自创 P0**（P0 只来自机检）。维度表见
[references/validation-dimensions.md](references/validation-dimensions.md)。

子智能体在**独立会话**里只读自己那份合约（`asset_types/<类型>/contract.md` 渲染，已内联该类型维度表），做四件事：

1. **配置独立运行环境**（只在资产目录或 `agents/<资产>/env/` 内）；
2. **按维度验证**（不要求固定 validate 形式：可执行入口/示例命令/自带 cases.json/仅文档则手写最小复现）；
3. **核验结果** + **部署核验**（model 权重加载+一次推理 / environment 环境+探针 / MCP `initialize`+`tools/list`+最小调用）；
4. **按维度逐条给结论**（`dimensions[]`）+ **写 `usage.md`** + **自查误判**（证据是否落实、是否属「明确不判」范围、是否其实是环境问题）。

并发 ≤8；**harbor 与 Sage 必须串行**（抢 docker 端口 / 触发服务端限流）。结果由
`collect_asset_reports.py` 汇总成 `asset-findings.json`：只计 `confirmed`，`dismissed`（自查排除的误报）单列留档，
`blocked` 不算通过。

### ③ 汇总复核（门禁闭环）

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontSize": "13px", "lineColor": "#52606d"}}}%%
flowchart LR
    H1["7.1 重跑判定<br/>probe_package --run-dir --evaluate"] --> H2["7.2 写报告 + 登记填表<br/>asset_ids / external_refs / build_list / check_list"] --> H3["7.3 两道门禁<br/>check_coverage + check_report"] --> H4["7.4 裁剪 + 打戳<br/>prune_evidence / stamp_report"] --> H5["7.5 清副本并复核原包<br/>work_copy clean --verify"]

    classDef script fill:#f8fafc,stroke:#94a3b8,stroke-width:1.5px;
    classDef ai fill:#f5f3ff,stroke:#8b5cf6,stroke-width:1.5px,stroke-dasharray:4 3;
    class H1,H3,H4,H5 script
    class H2 ai
```

| # | 步骤 | 说明 |
|---|---|---|
| 7.1 | 重跑判定 | 静态那份里依赖运行产物的项记 `na`；harbor 两项由子智能体执行 `run_harbor.py` 后写入 `findings.json`，Sage 失败只记 P2 |
| 7.2 | 报告 + 登记 | 问题清单素材取 `asset-findings.json` 的 `confirmed`，`dismissed` 进附录；清单 23 列由脚本生成并自检 |
| 7.3 | 两道门禁 | 覆盖度（每类型用例下限，不足必须写「覆盖不足」）+ 报告结构（分级/归属/竖线/措辞/是否真跑过），**都 error 0 才结案** |
| 7.4 | 裁剪与打戳 | `prune_evidence` 瘦身；`stamp_report` 写 front matter 与证据版本戳 |
| 7.5 | 清副本并复核 | `clean --verify` 删副本并用 `manifest-before.json` 确认**原包未被改动**；差异必须写进报告 |

**P0 之后的处理**：只改 `asset.json`/说明性文件 → `entry.py --init --reuse-from <旧批次>` 增量复核
（实体指纹未变的资产继承旧动态结论，静态全部重查，清单与报告重出）；改了代码/数据/用例 → 该资产动态结论失效，
`reuse.json` 会把它放进 `rerun_assets`，必须重跑。
`P0 = 0` 且 `P1 > 0` 记「**附条件交付**」（按 P1 清单整改后重交）；P2 只是建议。

## Harness 支持

目前已实现以下 harness 的支持，默认优先级如下：

`dsh` → `codex` → `claude` → `opencode` → `kimi` → `qwen` → `zcode` → `cursor`

核验入口默认按优先级自动检测和调起宿主机上已经安装的 harness，使用该 harness 的默认端点和模型配置执行核验流程。也可以通过参数 `--harness <harness>` 指定要调用的 harness。

优先级写在每个适配器的 `priority=` 字段（`scripts/harnesses/*.py`），调一行即可改变排序。

## 测试与验证环境

除 `tests/selftest.py`（`216` 项断言，含正例与负例）外，还有一份**正向命中自检** `tests/probe_hits.py`：
为 `probe_package.py` 的每项检查各造一个**故意违规的合成包**，断言对应字段必须命中。

它防的不是覆盖率，而是**"检查永远不触发"的静默失效**——这类 bug 不会让测试变红，只会让报告漏问题。
已实测有效性：把 `absolute_symlinks` 判定手动关掉后，自检立刻报 `FAIL 越界：绝对路径软链`。


本 skill 已在下列环境完成完整流程测试，各项检查全部通过。

| 项目 | 环境 |
|---|---|
| 操作系统 | Linux x86_64，24 核 CPU，无 GPU |
| 运行时 | Python 3.12 |
| agent | DeepSeek Harness（DSH），Web 会话 |
| 驱动模型 | DeepSeek-V4.1-Flash-1017（DS-4.1） |

测试内容如下。

一、脚本自测。`tests/selftest.py` 覆盖全部 26 个可执行脚本（另有 3 个内部模块），共 216 项断言，含正例与负例，全部通过。该套件不依赖真实资产包、不需要网络。断言校验至具体报错字段与提示文案，不以退出码作为唯一依据。

```
python tests/selftest.py
```

二、完整流程验证。在数据、工具、工作流三类交付包上执行完整流程（当时为六阶段，现行七步），159 条用例与判据全部完成判定，无遗留项；覆盖度门禁各类型均达标；数据侧逐文件核验 327 个实体、534,694 行记录，与声明不符 0 处。

三、附加测试路径验证。涉及大模型调用的资产已完成 Sage A1.5 附加测试，15 组用例通过 8 组。失败集中在问答与报告正文生成环节，原因在于被核验资产所依赖的后端服务，按既定规则不计入交付结论。

## 仓库结构

```
SKILL.md                    作业手册，agent 按此执行
references/                 登记字段口径与示例、比较规则与报告格式、资产发现方法
scripts/
├── entry.py                统一入口：版本检查 → 预审 → 建批次/副本 → 拉起 agent
├── gate/                   门禁：preflight / check_copy / check_coverage / check_report / check_selfcontained
├── package/                资产包操作：probe（机检）/ validate_envelope / inventory / work_copy /
│                           mount_external / external_refs / new_run / fingerprints（实体指纹）
├── harnesses/              harness 适配器（一个 harness 一个文件）
└── *.py                    其余：dispatch_asset / collect_asset_reports / harbor_run / sage_probe /
                            run_skill_agent / build_list / check_list / asset_ids / stamp_report /
                            prune_evidence / update_skill
asset_types/                按资产类型：<type>/{static.py, contract.md, tools/}；skill 类型另含 check_spec.py
prompts/                    固定执行合同模板
assets/                     内置标准：23 列清单 schema、包络 JSON Schema、P0/P1 清单、校验维度表
tests/                      selftest.py（行为断言）+ probe_hits.py（每项检查的违规样本）+ harness_contract.py
vendor/                     随包分发的依赖库
```

**`asset_types/` 的定位**：一个类型一个**目录**，内含静态检查脚本、动态检查合约与本类型工具：

```
asset_types/<type>/
├── static.py      静态检查（判据生成，可独立运行；不判 P0/P1）
├── contract.md    动态检查合约（子智能体读；dispatch_asset.py 填充占位符）
└── tools/         该类型动态检查专用的脚本
```

预审阶段：`probe_package.py` **按资产**并行（`--jobs`）：每个资产调用通用检查 + 它自己类型的
`probe_assets()`，合并后统一判级。并发轴是**资产**而不是类型——一种类型的包（如 50 个 data）
同样能并行；实测 120 个同类资产：单进程 5.2s → 8 进程 1.2s，结果逐字节一致。
动态检查阶段：主智能体用 `dispatch_asset.py` 为每个资产生成合约，派**独立子智能体**逐资产执行，
结果由 `collect_asset_reports.py` 汇总（只计自查后确认的问题，误报单列留档）。

| 模块 | 负责的资产类型 | 专项检查 |
|---|---|---|
| `data.py` | data | `metadata.json` 声明 vs 实体（记录数 / 列名 / bbox / 网格 / 公式复算） |
| `tool.py` | tool | 声明的错误码 / 错误名 vs 实现（事实对比） |
| `skill.py` | 全部（含 task） | `validate/readme.md` 是否写清 Agent / 测试任务 / 通过门槛 |
| `task.py` | task | harbor 任务包结构与 oracle/nop（`_harbor`） |
| `model.py` `environment.py` `trajectory.py` `benchmark.py` | 对应类型 | 占位（暂无专项检查，声明层由通用检查覆盖） |

新增类型检查 = 加一个目录（static.py + contract.md）+ 在 `asset_types/__init__.py` 里它会自动被发现（目录扫描），`probe_package.py` 不用改。
输出键名与拆分前完全一致（`data_declaration_profile` 等），对下游脚本与报告透明。

## 版本记录

> 当前开发版 `1.4-beta.1-dev`（未发版）累计：harness 适配器架构（8 个 harness + 优先级）、
> `--isolated` 独立进程执行、类型目录化（`asset_types/<type>/`：静态脚本 + 动态合约 + 工具）、
> 静态检查按**资产**并行、逐资产派子智能体 + 误报自查、执行合同七步闭环（两道门禁 + 清理复核原包）、
> 三份自检（203 项行为断言 / 20 项违规样本命中 / 50 项适配器契约）。

> **跨 harness 统一入口**——`scripts/entry.py` 把核验流程固化成
> 由 skill 生成的「执行合同」（`prompts/verify-task.md.tmpl` → `<run>/verify-task.md`），任何 agent 框架都照同一份合同跑；
> 结论仍由脚本门禁校验，不依赖模型自觉，也不要求对方支持子智能体。


> **Harbor 任务包支持**（合并 PR #1）：识别 task / 显式 dataset / 隐式 dataset 三种形态；静态检查入固定清单
> （`P0-HARB-STRUCT` 必需文件、`P0-HARB-RUN` oracle/nop 双 trial、`P1-HARB-DATASET`/`P1-HARB-ENVELOPE`/`P1-HARB-LINT`）；
> 执行走官方 CLI 全量 oracle+nop（`asset_types/task/run_harbor.py`），跑不了记 blocked（不算 na 不算 fail）；task@harbor 不触发 Sage。

### 1.3-beta.1 — 2026-11-24

**Harbor 任务包校验（合并 PR #1）+ 四项误判修正**

- 新增 harbor / terminal-bench-science 格式支持：`asset_types/task/harbor.py`（形态识别、必需文件、任务 digest）、
  `asset_types/task/run_harbor.py`（官方 CLI 跑 oracle+nop 双 trial，reward 结构化解析，环境不备记 blocked）
- 清单扩到 **P0×8 + P1×8 = 16 条**：`P0-HARB-STRUCT`/`P0-HARB-RUN`、`P1-HARB-DATASET`/`P1-HARB-ENVELOPE`/`P1-HARB-LINT`；
  原 PR 的 P2 项改为建议输出（清单不保留 P2 项）
- **修正 `P0-ENVELOPE` 假阴性**：探测按 `assets[]` 读而校验脚本输出 `results[]`，导致包络缺必填项也判 pass
- **修正 `P0-SECRET` 两处误报**：`task-01-without-knowledge` 被当成 `sk-` 密钥；`LLM_API_KEY=`（空值）跨行吃到下一行变量名
- **放宽 `P1-DOC-REF`**：剥掉 markdown 链接文字只认目标；token 在包内后缀唯一命中即视为存在；补产物目录与 skill 自带脚本路径
- `SKILL.md` 新增 2.6 节、`references/validation.md` 新增 harbor 用例口径；`case-minimums.json` 的 task 行改全量语义

- 自测 132 → **157 项断言**

### 1.2-beta.9 — 2026-11-20

**Sage 配置未就绪不再「只记未测」，改为阻断**

- 新增检查项 **`P2-SAGE-FLAKY`**（清单现为 **P0×6 + P1×5 + P2×1**）：需要 Sage 附加测试的资产
  （包内含 skill/agent 类资产即需要）若因环境变量/连通性等配置原因没跑通，且用户给不出可用配置 → 判 **P0**，
  须先完成配置（**API URL 与 API KEY 可在端砚平台（书生·Intern-Discovery）获取**）才能交付，不得以「未测」结案
- `probe_package.py` 新增 `--run-dir`：读 `sage-need.json` / `sage-config.json` / `sage-a1.5-report.json`，
  区分 `config_missing`（没配）/ `config_invalid`（配了但连不上、401/403）/ `not_run`（根本没用 Sage 跑）
- 索取配置的文案写清：只要在**环境变量**里设置 `SAGE_BASE_URL`/`SAGE_MODEL`/`SAGE_API_KEY`，
  不要把明文密钥贴进对话、写进文件或带进交付包
- `SKILL.md` 第 5 步固定带 `--run-dir` 跑判定；`check_report.py` 加守卫——需要 Sage 却没带 `--run-dir`
  （缺 `sage_profile`）或 Sage 失败却没记 P2，报告结构检查直接告警

- 自测 128 → **132 项断言**

### 1.2-beta.8 — 2026-11-19

**安全修复：核验过程不再把凭据落盘**

隔离 `DSH_HOME` 原先会把 `~/.dsh/.credentials.yaml` 复制进 run 目录，`asset-runs/` 随包外发即等于交付物含明文密钥。

- 隔离 `DSH_HOME` 只复制 profiles 与 node_modules 软链；**凭据在内存中解析** `*_API_KEY`
  （`AGENT_CENTER_API_KEY` / `DEEPSEEK_API_KEY` / `INKSTONE_API_KEY` …）后**经环境变量注入子进程**
- 新增 `scrub_secrets()`：每次运行结束（含异常分支）清理 `.credentials.yaml`、`.dsh-home-*`、
  `codex-home` / `claude-home` 及其 `auth.json`
- **新增检查项 `P0-SECRET`**（10 条清单里的第 5 条 P0）：包内出现凭据文件（`.credentials.yaml`、`auth.json`、
  带密钥的 `.env`）或明文密钥（`sk-…`、`Bearer …`、`*_API_KEY=<值>`）即**阻断交付**；
  扫描跳过 `asset-runs/`、`.asset-work/`、`node_modules/`、`vendor/`、`.tmp/`，避免插件示例文档误报

- 自测 125 → **128 项断言**

### 1.2-beta.7 — 2026-11-18

**四类误判修正（都来自真实包复核）**

- **容器内绝对路径不再判越界**：资产自身声明容器（`environment_type=docker`、`image`、`base_image`、自带
  `Dockerfile`/`compose.yaml`）或**同包存在声明了容器的 `environment` 资产**时，`/opt/…`、`/data/…` 记为 note；
  `/home/…`、`/Users/…`、`/root/…` 等宿主机路径仍判越界。结果里带 `container_context` 说明豁免依据
- **文档路径 token 不再被截断**：`image/x.tar.sha256` 曾被截成 `…tar.sh`、`a.shp` 曾被截成 `a.sh` 而误报缺失；
  扩展名改为必须落在文件名边界上。仅大小写不同的同名文件单独记 `case_only_mismatch`，不算缺失
- **`sage_probe.py detect` 支持 `catalog.json` 的路径数组**：`assets: ["x/asset.json", …]` 时不再
  `AttributeError`，逐条解析出资产类型
- **覆盖表 na 规则字段名修正**：`P1-VERIFY-DOC` 曾因读旧字段名而永远判 na（理由与事实相反），
  现在按实际 `cases_json` 判定；`validate/cases.json` 缺失时兜底取资产内任一 `cases.json`

- 自测 120 → **125 项断言**

### 1.2-beta.6 — 2026-11-17

**开跑自动对齐版本**

- 新增 `scripts/update_skill.py`：核验第一步检查远端最新 tag，有新版就 `git checkout` 过去，
  更新后自动跑一次自测；版本比较按语义序（`,alpha/beta/rc/正式`，`-dev` 后缀按同号处理）
- **不阻断核验**：非 git 安装、离线无 origin、工作区有未提交改动、目录不可写（如用户级安装但会话只能写工作区）
  → 一律打印状态并继续，`skill-update.json` 记录原因；`--no-update` / `ASSET_VERIFY_NO_UPDATE=1` 可关闭
- 报告 front matter 的 `skill_version`/`skill_commit` 自然反映更新后的版本；同一批核验内不中途切换

**README 新增「安装」章节**（在「使用方法」之前）：git 安装（可 `--branch` 钉版本）、验证安装、
更新方式、离线拷贝安装的限制，以及「装在哪里：权限与自动更新的取舍」（项目级可自动更新 / 用户级视会话权限）

- 自测 114 → **120 项断言**

### 1.2-beta.5 — 2026-11-17

**判定口径固定，结论可复现**

- P0×6 / P1×5 写死：P0 = 包结构、包络合规、资产完整性（含引用包外/绝对路径）、可执行验证入口与结论、不得含凭据/密钥（`P0-SECRET`）；Sage 附加测试未通过降为 P2 建议（`P2-SAGE-FLAKY`）；
  P1 = 文档引用不存在、版本口径不一致、声明与实体/实现不符、文档事实或算术错误、验证说明与用例不一致
- `scripts/package/probe.py` 出**确定性事实**（同包多次运行指纹相同）+ `--evaluate` 按清单判级；
  报告须附 `pass/fail/na` 覆盖表，`na` 必须写理由
- 问题清单**每行必须写明归属**（资产目录名或「包级」），P0/P1 只能引用检查项 id，P2 为自由建议

**不校验（明确排除）**：`governance` 发布口径取值、包根一级文件（其问题一律丢弃，不降 P2）、`spec.asset_protocol`
字段内容、`lifecycle` 取值（`draft` 属正常交付状态）、挂载副本、`asset-runs/`

**其它**：包根出现 `asset.json` 判 `P0-STRUCT`（资产必须作为子目录存在）；文档引用检查只看脚本/文档类 token
并豁免产物目录；`check_report.py` 新增归属、包根文件、lifecycle、检查项引用四项守卫

### 1.2-beta.4 — 2026-11-16

- **外部资产挂载重做**：先在同包内按 `asset_id` 解析，包外才按优先级查找并复制进副本，最后按 `target_path` 建软链（父目录自动创建）；挂载进来的副本不计入本包校验，挂载缺失只报告不中断
- **skill 验收改造**：`validate/readme.md` 写清 Agent（harness + model）、怎么测（任务/输入/输出）、通过门槛；验收用 `run_skill_agent.py` 起**独立 CLI 进程**跑，内置 dsh/codex/claude/cursor/gemini/opencode/aider 预设，声明之外的 harness 就地固化；Sage 测试沿用同一 harness 只换后端（`SAGE_*`），门槛判 agent 产物
- **降噪与口径**：`asset_protocol` 不校验内容；`target_path` 本地缺失不告警；文档里的产物文件名不误判为路径；清单词表缺口（如「敏感级别」无「公开」档）不算缺陷；不参考包内已有核验结果、不做跨批次对比
- 自测 80 → **104 项断言**

### 1.2-beta.3 — 2026-11-14

- `external_assets.json` 从包根改为**每个资产目录**一份；「资产关联」列只填本资产声明的 `asset_id`（去前缀、逗号分隔、无则留空）
- 批次目录统一 `asset-runs/run-[YYYYMMDD]-[hhmmss]/`（`new_run.py` 生成，`work_copy.py` 校验）
- 报告的版本与生成时间改为文件头 YAML front matter，正文不再出现
- 自测 69 → 80 项断言

### 1.2-beta.2 — 2026-11-13

校验口径收紧、报告可追溯、依赖自包含。核心变化是**把"资产能不能独立入库"变成可校验项**。

**新增校验能力**
- **资产自包含校验**：新增 `scripts/gate/check_selfcontained.py`——任何资产只能引用**自己目录内**的文件；唯一允许的外部引用方式是本资产目录下的 `external_assets.json` 按资产编号声明。越界区分「指向包内另一个资产」「指向包内共享位置」「指向包外本机路径」并给整改方向；文档里的路径只算提示。包络校验同步收紧：`spec.artifacts[].uri` 与 `spec.asset_protocol` 的本地路径越出资产目录即 error
- **实体核对**：`validate_envelope.py` 逐条核对 `spec.artifacts` 的实体是否存在、`size_bytes`（兼容 `bytes`/`size` 别名）与 `sha256`（≤64MB 实测，大文件只提示）是否一致
- 修复 `task_classes` 漏检：字段整体缺失时不再被跳过（skill/task/trajectory/benchmark 至少一个任务概念）
- schema 交叉校验不再可能静默跳过：环境无 `jsonschema` 时回退内置轻量实现，并如实标注所用引擎
- `sage_probe.py detect` 改为递归读取子目录 `asset.json`，资产类型只作提示、是否需 Sage 测试只由大模型 API 证据决定；新增 `--assume-llm` 人工强制

**报告**
- 问题清单固定三级：**P0 阻断 / P1 重要 / P2 建议**，每条带编号与证据；某级为空写「无」，三级全空写「未发现问题」；新增 `scripts/gate/check_report.py` 自查
- **校验 skill 版本可追溯**：`VERSION` 文件为版本唯一来源，所有证据 JSON 带 `skill: {name, version, commit}`，报告末尾由 `scripts/stamp_report.py` 写入「校验工具版本」小节
- `asset_id` 类问题的整改要求必须照抄完整格式规范（`sciasset://{project-id}/{namespace}/{asset-type}/{slug}`，及 project-id/namespace/asset-type/slug 各自的含义）
- 写 md 时表格单元格内的竖线须转义成 `\|`（反引号内同样）

**依赖与产物约定**
- `jsonschema` 4.26.0 连同依赖一并 vendor，包络交叉校验不再依赖环境
- 按专项约定：**不核验、也不生成包根 `SHA256SUMS`**；完整性以文件数/字节数 + `asset.json` 声明的实体摘要为准
- 修复 `prune_evidence.py` 在 `actual_output` 为列表时的崩溃（此前会删了中间产物却没有清理记录）
- `SKILL.md` 增加「历史批次只增不改」：每批新建 `asset-runs/<run_id>/`，任何已有批次不得删除或覆盖

**验证**
- 自测 40 → **69 项断言**，覆盖四个真实包的核验（地球科学数据/工具/工作流、生物育种 sample_skills）


### 1.2-beta.1 — 2026-11-12

清单精简与外部资产引用支持。

- 对外清单由 25 列精简为 **23 列**，移除「联系人」「项目负责人」两列，对接人与责任归属改由项目台账维护；「资产关联」仍为末列
- 新增可选文件 `external_assets.json`（当时定义在**包根目录**；`1.2-beta.3` 起改为**每个资产目录**各一份），用于声明包内未随附、需平台按资产编号解析的外部资产
- 新增 `scripts/package/external_refs.py`：校验该文件的 schema_version、asset_id 四段格式、asset_version、target_path（相对 POSIX 路径、不得越出包根）、重复引用；通过后自动把引用明细写入清单「资产关联」列；文件不存在时合规跳过
- 新增内置标准 `assets/external-assets.schema.json`（schema_version + assets[]，不含 task_id）
- `check_list` 增加「资产关联」列内资产编号的格式校验
- 自测套件扩到 **40 项断言**（新增外部引用正例与四类负例）

### 1.0-beta.2 — 2026-11-10

跟进规范 v1.1：明确资产编号规范，清单增加「资产ID」列。

- 包络 `asset_id` 校验改为四段格式 `sciasset://{project-id}/{namespace}/{asset-type}/{slug}`，三段旧格式直接报错并提示补 project-id
- 新增 `scripts/asset_ids.py`：从包络生成清单「资产ID」（`asset_id` 去掉 `sciasset://` 前缀，不含版本号），支持 `--inject` 写回 rows.json、`--check` 校验
- 清单 schema 由 24 列扩为 25 列，资产ID 列为首列且必填；`check_list` 校验其格式、不得含版本号、类型段与「资产类型」列一致
- 行标识改为「资产ID + 版本」
- 修复 `check_coverage` 只认三段 asset_id、导致四段格式无法归类的问题
- 自测套件扩到 34 项断言（新增四段格式、带版本号、清单资产ID 拼接与写回等）

### 1.0-beta.1 — 2026-11-09

首个可用版本，由纯文档作业手册升级为可执行的核验工具链。

- 内置三份标准：对外清单 23 列 schema、资产包络 JSON Schema、各类资产用例数量下限
- 七个脚本：包络校验、清单生成与复检、覆盖度门禁、副本管理与完整性自检、证据清理、Sage 探测
- 自测套件 27 项断言，不依赖真实资产包
- 新增第六阶段 Sage A1.5 附加测试，结果不计入交付结论；配置缺失时中止并索取，不作跳过
- openpyxl 随包分发，缺失时自动安装作为兜底
- 判定口径：一资产一行、通过率注明分母、覆盖不足明确标注、不适用情形分类记录
- 完成三类交付包的完整流程验证

版本号说明：`1.0-beta.1` 合并了开发期的两轮改动（可执行化、依赖自包含），对外仅发布此版本。

### 1.0-alpha.1 — 2026-11-04

初版，仅含文档：五阶段流程（盘点、登记、部署、用例执行、报告），`references/` 四篇（28 字段登记规则、逐列示例、比较规则、资产发现），无脚本与内置标准，判定依赖人工执行。

## 相关文档

- [完整作业手册（SKILL.md）](SKILL.md)
- [对外清单 23 个字段与用例填写规则](references/registration.md)
- [逐列填写示例与常见错误](references/registration-examples.md)
- [比较规则、覆盖下限与验证报告格式](references/validation.md)
- [资产发现与入口确认](references/local-assets.md)

## 维护

本仓库分开发（dev）和部署（main）两条分支，不可混用：

| 分支 | 用途 | 版本要求 |
|-----|-----|---------|
| dev | 开发：只在这里改代码 | VERSION 带 -dev 后缀 |
| main | 部署：用户实际跑的那份 |	只放已发布 tag（git clone --branch <tag>），由 scripts/update_skill.py 自动跟进 |

脚本变更后应先执行 `python tests/selftest.py`（203 项断言）、`tests/probe_hits.py`、
`tests/harness_contract.py`，全部通过方可提交。版本号遵循：口径发生破坏性变更时递增次版本号，仅文档或脚本修补时递增修订号；发布时同步更新 tag 与本文档的版本记录。

---
上海人工智能实验室领域 - 知识集成团队。仓库：`KnowledgeXLab/sci-asset-verify-skill`。
