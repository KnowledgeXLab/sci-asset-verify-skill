# 按类型的校验维度（agent 自主验证，宽松形式）

> 2026-12-01 定稿。**除 `task` 外，不规定 validate 的形式**：
> 资产可以没有 `validate/` 目录、可以只有 readme、可以只有一段示例命令。
> 校验由**子智能体在动态检查阶段按本文件的维度自主执行**，结论落到 `findings.json`。

## 0. 三条规则

1. **维度固定，形式自由**：核验方只看"这些维度有没有被查过、结论是什么"，不看交付方用了什么脚本/框架。
2. **级别固定**：每个维度自带级别。重要维度 = **P1**（规范强制、影响复现或验收）；其余 = **P2**（建议）。
   - 子智能体**不得自创级别**，也不得把 P1 降成 P2、P2 升成 P1。
   - P0 仍只来自机检（`probe_package --evaluate`）；agent 维度检查不出 P0。
3. **查不了要说明**：环境不具备（缺依赖/GPU/服务）→ `blocked`；包内无相关信息 → `na` 并写理由。
   **不得把"没查"写成"通过"**。

## 1. 通用维度（所有类型，全部 P1）

| 维度 | 查什么 | 级别 |
|---|---|---|
| `d-entry` 可用入口 | 资产有可用入口：文档写清怎么用，或自带脚本/命令能跑起来 | P1 |
| `d-decl` 声明与实体一致 | `asset.json` 声明的文件/字段/版本与实际一致（不存在、摘要不符、数量不符） | P1 |
| `d-run` 可执行性 | 按文档的示例命令/入口实际跑一次，不报致命错误 | P1 |
| `d-usage` 使用说明完整 | 用途、输入、输出、环境、入口、限制六项写清（`usage.md` 或资产 readme） | P1 |
| `d-doc-ref` 文档引用可信 | 文档提到的包内路径/命令真实存在 | P2 |

## 2. 类型专项维度

### 2.1 data
| 维度 | 查什么 | 级别 |
|---|---|---|
| `data-integrity` | 每个 `artifacts[].uri` 存在，`sha256`/`size_bytes` 一致 | **P1** |
| `data-structure` | 声明的结构与实体一致（表格：行数/列名/类型；栅格/影像：尺寸/波段/dtype；其他：能解码） | **P1** |
| `data-spec-consistency` | `spec.metadata` 里声明的条目与实际文件对得上（声明的文件存在；`role=primary-data` 的文件有说明） | **P1** |
| `data-domain` | 取值域/单位/缺失值策略/空间参考与声明一致 | P2 |
| `data-scientific` | 数值合理性（物理范围、量纲、时间连续性等）需领域判断 | P2 |

### 2.2 tool
| 维度 | 查什么 | 级别 |
|---|---|---|
| `tool-invoke` | 按文档做一次合法调用，返回结构符合声明 | **P1** |
| `tool-error` | 非法输入得到声明过的错误语义（错误码/消息/退出码） | **P1** |
| `tool-contract` | 声明的接口类型、参数、返回值与实现一致 | **P1** |
| `tool-edge` | 边界（空输入/极值/大批量/并发）行为合理 | P2 |
| `tool-mcp` | 声明 MCP 时：注册 + `initialize` + `tools/list` + 最小业务调用 | **P1** |

### 2.3 model
| 维度 | 查什么 | 级别 |
|---|---|---|
| `model-load` | 权重/预处理/词表可加载，架构声明与实现一致 | **P1** |
| `model-infer` | 给定输入能推理，输出形状/字段符合声明 | **P1** |
| `model-error` | 错误输入得到预期错误，不崩溃 | **P1** |
| `model-determinism` | 同输入两次输出一致（或声明了随机性则给分布证据） | P2 |
| `model-quality` | 精度/指标是否达声明阈值 | P2 |

### 2.4 skill
| 维度 | 查什么 | 级别 |
|---|---|---|
| `skill-e2e` | 按 `validate/readme.md` 的测试任务端到端跑通，产物齐备 | **P1** |
| `skill-gate` | readme 里声明的通过门槛（指标/阈值）达成 | **P1** |
| `skill-usage-doc` | 说明文档能让另一个 agent 独立完成任务（不依赖口头补充） | **P1** |
| `skill-robust` | 缺输入/错输入时给出可理解提示而非静默失败 | P2 |

### 2.5 environment
| 维度 | 查什么 | 级别 |
|---|---|---|
| `env-declare` | 镜像/依赖锁/硬件/网络四项有声明 | **P1** |
| `env-build` | 按声明能建起环境（或声明的镜像可拉取且一致） | **P1** |
| `env-probe` | 运行时探针通过（版本/设备/驱动/关键依赖导入） | **P1** |
| `env-net` | 声明的网络/访问策略与实际一致（需联网却能离线跑 vs 声明离线却要拉包） | P2 |

### 2.6 trajectory
| 维度 | 查什么 | 级别 |
|---|---|---|
| `traj-schema` | 结构合规（ATIF：`schema_version`/`agent`/`steps≥1`） | **P1** |
| `traj-ref` | 步骤内引用的 id/文件/工具调用真实存在且一致 | **P1** |
| `traj-artifact` | 引用的产物可追溯（路径存在、与步骤对应） | P2 |
| `traj-order` | 调用顺序与声明一致 | P2 |

### 2.7 benchmark
| 维度 | 查什么 | 级别 |
|---|---|---|
| `bench-rubric` | `metrics[]{id,direction,aggregation}`、`submission`、`datasets[].split` 齐备 | **P1** |
| `bench-run` | 评测入口可执行，参考解跑通 | **P1** |
| `bench-discriminate` | 比较器能区分好坏（good 得高分、bad 低于阈值） | **P1** |
| `bench-report` | 结果报告含分项指标与聚合口径 | P2 |

### 2.8 task
**机器判定层**（不由 agent 判）：结构 / oracle=1 / nop=0 / lint，见 `references/validation.md`，
由 `asset_types/task/run_harbor.py` + 固定检查项（`P0-HARB-STRUCT`/`P0-HARB-RUN`/`P1-HARB-*`）执行，全量不抽样。

**语义层维度**（agent 判，通用 5 条同样适用）：

| 维度 | 查什么 | 级别 |
|---|---|---|
| `d-entry` 等通用 4 条 P1 | 同 §1 | **P1** |
| `task-instruction` | `instruction.md` 写清目标/输入/预期产物，能据它独立完成 | **P1** |
| `task-verifier` | `tests/test.sh` 有真值且能区分 oracle(1) 与 nop(0) | **P1** |
| `task-env` | `environment/` 或 `[environment].docker_image` 能建起可运行环境 | **P1** |

> agent **不得代替机器判定 oracle/nop**：那是 `asset_types/task/run_harbor.py` 的结论。agent 只在语义层给结论。

## 3. 产出格式

子智能体写 `agents/<资产>/findings.json`：

```json
{"asset": "a1", "asset_type": "data", "status": "completed",
 "dimensions": [
   {"id": "data-integrity", "level": "P1", "status": "pass", "evidence": "docs:12"},
   {"id": "data-domain",   "level": "P2", "status": "fail", "evidence": "payload/d.csv:3 越界值 620 > 500",
    "summary": "value 列有两个点超出声明上限"}
 ],
 "confirmed": [], "dismissed": [], "notes": []}
```

- `dimensions[]` **每个维度一条**，`status` 取 `pass|fail|na|blocked`
- `fail` 的维度若属实质问题，再在 `confirmed[]` 里写一条（`level` 必须与该维度级别一致）
- `na` 必写理由；`blocked` 必写原因

## 4. 汇总与判级

`collect_asset_reports.py` 汇总时：

| 检查 | 规则 |
|---|---|
| 维度覆盖 | 该类型的 P1 维度**必须都出现**，缺一条 → 报不合规（子智能体漏查） |
| 级别一致 | `confirmed[]` 的 `level` 必须等于对应维度的 `level`，不一致 → 报不合规 |
| 自查误报 | `dismissed[]` 必须写 `why_false_positive` |
| 未查说明 | 维度为 `na`/`blocked` 必须有理由 |

## 5. 变化记录

| 日期 | 变更 |
|---|---|
| 2026-12-01 | 建立：8 类资产的校验维度表（通用 5 + 专项 4~5 个/类），P1=P1 级、其余 P2；形式不约束 |
| 2026-12-01 | task 也纳入维度口径：通用 5 条 + 3 条语义层维度（instruction/verifier/env）；oracle-nop 仍归机器判定 |
