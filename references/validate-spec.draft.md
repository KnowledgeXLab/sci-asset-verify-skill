# validate 规范（草稿 v1.0 / **已废弃**）

> 状态：**已废弃（2026-12-01）**。经讨论决定：**不再对 validate 形式做规范约束**。
> 除 `task`（沿用 harbor oracle/nop 规范）外，其余 7 类资产由 **agent 按类型化维度自主测试验证**，
> 形式宽松（有无 `validate/`、脚本长什么样都不强制）。
>
> 现行做法见 [validation-dimensions.md](validation-dimensions.md)：按类型给出**检查维度**，
> 重要维度记 **P1**，其余记 **P2**；由子智能体在合约约束下判定。
>
> 本文件仅作为设计过程留档（data 的结构化声明思路可作参考），**不要据此实施约束**。

## 0. 设计原则

1. **规范只约束核验方能机器读到的东西**：入口、环境声明、用例/检查点、下限、判定；不规定实现（语言、框架、日志格式）。
2. **按"谁掌握事实"分工**：
   - **[A] 交付方必须提供**：真值、业务语义、设计意图（设备/网络/依赖锁定）、门槛阈值——只有他掌握
   - **[B] 核验方可自动做**：存在性、摘要、结构、声明 vs 实体、smoke 调用——从包本身可推导
   - **[C] 分情况**：包内**声明了契约**（错误码/字段 schema/单位/阈值）→ 核验方可自动判；没声明 → 只能问交付方
3. **核验方补齐的检查不能给"通过"加分**：现行规则不变——P0 只认资产自带用例/门槛的结论；核验方补建的检查发现问题最高算 P1。
4. **完备但简洁**：每类型只规定"必须能被机器核对"的最小集合，其余留给 P2 建议。

## 1. 通用契约（所有类型）

### 1.1 目录形态

```
<资产>/
├── asset.json            必需：包络 + 类型化声明（见各类型）
├── validate/             按类型要求（见 1.8；data/task 不需要）
│   ├── validate.py       入口
│   ├── run.json          调用契约
│   ├── env.json          环境声明
│   ├── cases.json        用例与真值索引
│   └── readme.md         Agent / 测试任务 / 通过门槛 三段
└── ...
```

### 1.8 哪些类型需要 `validate/`（待逐类确认）

**不在全局强制要求**：`P0-VERIFY` 只在"该类型要求 validate/"时判定；不需要 validate 的类型该检查记 `na`
（理由：采用声明式验证 / harbor 自带验证）。

| 类型 | 需要 validate/ | 验证方式 |
|---|---|---|
| data | ❌ | 声明式：核验方按 `asset.json` 声明自动比对 |
| task | ❌ | harbor oracle/nop |
| tool / model / skill / environment / trajectory / benchmark | 待定 | 逐类梳理时确认 |

### 1.2 调用契约 `validate/run.json`

```json
{"runner": "validate/validate.py", "args": ["--case", "{case}", "--artifact", "{artifact}"]}
```

占位符 5 个：`{case}` `{artifact}` `{asset}` `{work}` `{package}`；单 case 可用 `cases.json` 的 `args` 覆盖。

### 1.3 退出码语义

| 码 | 含义 |
|---|---|
| 0 | 通过 |
| 1 | 不通过（有证据） |
| 2 | 用法错误 |
| 3 | 资产/环境缺失 → 记 `blocked`（不判 fail） |

### 1.4 环境声明 `validate/env.json`（有 validate 目录时必需）

```json
{"python": ">=3.11,<3.13", "deps": ["numpy==2.1.0"], "system": ["ffmpeg"],
 "device": "cpu", "network": "none",
 "env_vars": [{"name": "FOO_KEY", "required": false, "why": "外部服务鉴权"}]}
```

声明即契约：核验方只按它置备；置备不齐 → `blocked_missing_env`。**只写变量名，值不进包。**

### 1.5 用例 `validate/cases.json`

```json
{"asset_version": "1.0.0",
 "cases": [{"id": "C01", "expected_kind": "success", "title": "...",
            "input": "inputs/c01.csv", "truth_path": "expected/c01.json",
            "comparison": {"mode": "numeric", "atol": 0, "rtol": 1e-6},
            "threshold_source": "包内声明"}]}
```

最小必需 `id` / `expected_kind` / `title`；有真值必须给 `truth_path`；无真值 → `not_evaluated`（不算通过）。

### 1.6 判定与覆盖

- `validate.py` 退出 0 才算 pass；`not_evaluated` / `blocked` 都不算 pass
- 覆盖下限按类型（见各节）；低于下限 → 报告写「覆盖不足」，不得宣称闭环
- 核验方自动生成的检查标 `source: verifier_added`，不占交付方下限

### 1.7 与 P0-VERIFY 的关系（待落实）

现行 `P0-VERIFY` 要求"每个资产都要有可执行验证入口"。若允许某些类型**声明式验证**（无 `validate/`，
由核验方按 `asset.json` 声明自动生成检查），需同步修改该检查口径为：
「有可执行入口 **或** 该类型支持声明式验证且声明齐备」。

## 2. 各类型规范

### 2.1 data ✅（已定稿 v0.2）

**入口**：不需要 `validate/` 目录、不需要 `cases.json`、不需要 `env.json`。
数据规范全部写在 `asset.json`，由核验方脚本自动比对。

**声明位置**：`spec.metadata` 改为**以数据文件 uri 为键**的映射（支持一个资产多种格式）：

```json
"spec": {
  "metadata": {
    "payload/points.csv": {
      "format": "csv",
      "data_model": "tabular",
      "encoding": "utf-8",
      "delimiter": ",",
      "row_count": 100,
      "missing": {"policy": "forbid", "sentinel": "NA"},
      "numeric": {"decimal_places": 6, "tolerance": 1e-6},
      "columns": [
        {"name": "id",    "type": "string"},
        {"name": "x",     "type": "integer", "unit": "index"},
        {"name": "value", "type": "number",  "unit": "mm", "range": [-50, 500]}
      ]
    },
    "payload/grid.tif": {
      "format": "geotiff",
      "data_model": "raster",
      "shape": [1024, 1024], "bands": 1, "dtype": "float32",
      "crs": "EPSG:4326", "bbox": [116.0, 39.0, 117.0, 40.0], "nodata": -9999
    }
  },
  "artifacts": [
    {"id": "points", "uri": "payload/points.csv", "media_type": "text/csv",
     "role": "primary-data", "sha256": "…", "size_bytes": 1234},
    {"id": "grid", "uri": "payload/grid.tif", "media_type": "image/tiff",
     "role": "primary-data", "sha256": "…", "size_bytes": 5678}
  ],
  "domain_attributes": {"scientific_objects": ["采样点", "规则网格", "观测值"]}
}
```

规则：
- **`metadata` 是 `artifacts` 的子集**：每个键必须是某条 `spec.artifacts[].uri`（文件必须存在）；
  反之**不要求**——artifacts 里的 `readme.md`、示例脚本、图例等非数据文件没有 metadata 条目属正常
- 反向不一致（metadata 有键但 artifacts 里没有这个文件）→ 判不一致；
  `role=primary-data` 的 artifact 没有 metadata 条目 → P2 提示（可能是漏声明）
- **`columns` 可选**：图片、点阵、轨迹等没有列概念的数据不写；写了才校验
- **不设 `primary_key`**（很多数据没有主键，甚至没有列）
- `metadata.json` **不是规范的一部分**（历史遗留，很多交付包本来就没有）；核验方不再读它，
  若存在仅在报告里记 P2「非规范文件，建议迁入 asset.json」

**为什么不再写"格式 → 检查项"的固定表**：数据格式太多（表格/栅格/点阵/影像/时序/图/轨迹二进制…），
核验方预设一张表永远追不上。改为**声明式原子检查**——包内声明"这个文件要检查什么"，核验方只实现一小组
可复用的**原子检查器**，新格式靠组合覆盖，不动核验方代码。

```json
"payload/grid.tif": {
  "format": "geotiff",
  "checks": [
    {"kind": "decodable", "via": "rasterio"},
    {"kind": "shape",  "expect": [1024, 1024]},
    {"kind": "dtype",  "expect": "float32"},
    {"kind": "crs",    "expect": "EPSG:4326", "via": "rasterio"},
    {"kind": "bbox",   "expect": [116.0, 39.0, 117.0, 40.0]}
  ]
}
```

原子检查器清单（核验方实现，按需扩展）：

| kind | 参数 | 说明 |
|---|---|---|
| `exists` | — | 文件存在（所有条目默认带，可显式关） |
| `hash` | — | sha256/size 与 `artifacts` 一致（默认带） |
| `decodable` | `via?` | 能被指定库打开（pandas / rasterio / PIL / numpy / netCDF4） |
| `row_count` | `expect` | 表格行数 |
| `columns` | `expect[]` | 列名/顺序/类型 |
| `range` | `column`/`expect` | 取值域 |
| `missing` | `policy`/`sentinel` | 空值策略 |
| `encoding` | `encoding`/`delimiter` | 严格解码（含 BOM）、列数一致 |
| `shape` | `expect[]` | 数组/栅格形状 |
| `dtype` | `expect` | 数据类型 |
| `bands` | `expect` | 波段数 |
| `crs` / `bbox` | `expect` | 空间参考 / 范围 |
| `nodata` | `expect` | 缺测值 |
| `image_size` | `expect [w,h]` | 影像宽高/模式 |
| `formula` | `expr`/`tolerance` | 按公式复算（可选） |
| **`custom`** | `command` | **万能兜底**：交付方给一条自检命令，核验方执行、只看退出码（0 通过 / 1 不通过） |

**三级降级**（保证"任何格式都能被覆盖"且不误判）：

1. **有 `checks`** → 按声明逐条执行；遇到核验方未实现的 `kind` → `blocked_unsupported_check`（不是 fail）
2. **无 `checks`，但 `format` 是常见类型** → 套用内置默认集（csv/tsv → hash+decodable+row_count+columns+encoding；
   tif/nc → hash+decodable+shape+dtype+crs；png/jpg → hash+decodable+image_size；其余 → hash+decodable）
3. **无 `checks` 且格式未知** → 只做 `exists`+`hash`，并记 P2「该文件未声明具体检查，仅校验完整性」；
   交付方想被深检就补 `checks` 或给 `custom` 命令

**agent 评判的定位**：不用于产出 P0/P1，只做两件事——① 对"声明了但核验方无对应检查器"的条目，
按声明做一次**受约束的核对**（只判"声明 vs 实体"，输出结构化差值与证据），标记 `source: agent_checked`；
② 在报告里作为**补充证据**。它不进覆盖度下限、不改变 P0/P1，原因是不可复现（同包两次可能结论不同）。

**检查清单（全部 [B]，核验方自动）**

| # | 检查 | 判据 |
|---|---|---|
| 1 | 实体存在 + 摘要 | `artifacts[].uri` 存在，`sha256`/`size_bytes` 与磁盘一致 |
| 2 | 声明与实体一致 | metadata 键 ⊆ artifacts uri（反向缺文件判不一致；primary-data 无声明记 P2） |
| 3 | 声明式检查 | 按 `checks[]` 逐条执行（见上）；未实现 → `blocked_unsupported_check` |
| 4 | 取值域 | 实测值 ∈ `range`（tabular 或声明了 range 的字段） |
| 5 | 缺失值 | `policy=forbid` 时不得有空值 |
| 6 | 编码/分隔符 | 严格解码、列数一致 |
| 7 | 空间/网格 | `crs`/`bbox`/`shape`/`grid` 与实测一致 |
| 8 | 单位 | **只能核对"声明存在且非空"**；单位与数值是否匹配无法机判 → 仅 P2 提示 |
| 9 | 公式（可选） | 声明了 `formula` + `tolerance` 才复算 |

**不需要交付方提供的**：业务真值、用例文件、validate 脚本、环境声明、主键。

**遗留（待办，随落地一起做）**
- `validate_envelope` §5.1 现在读顶层 `metadata.format`，要改成"遍历 metadata 各条目，每条需 `format` 或 `data_model`"；
  data 之外的类型 metadata 仍是对象（按类型分支）
- `P0-VERIFY` 增加 `requires_validate` 表（data=false）；无 validate 时该检查记 `na` 而不是 fail
- 覆盖度：data 无 `cases.json`，需核验方按声明生成检查项（标 `source: verifier_added`），
  下限改为"每个 artifact 条目至少覆盖 3 类检查（结构/摘要/域或空间）"，随文件数自适应
- demo 包现有 `metadata.json`（含 formula/bbox/grid）要迁进 `asset.json`

### 2.2 tool ⬜
### 2.3 model ⬜
### 2.4 skill ⬜
### 2.5 environment ⬜
### 2.6 trajectory ⬜
### 2.7 benchmark ⬜
### 2.8 task ✅（harbor 既有规范，不重复）
- 入口：`task.toml` + `solution/` + `tests/`；判定：oracle=1 且 nop=0，全量不抽样；详见 `references/validation.md`。

## 3. 变更记录

| 日期 | 变更 |
|---|---|
| 2026-11-30 | 建立草稿；data 定稿 v0.1（无 validate 目录、规范入 asset.json、全部为核验方自动检查） |
| 2026-11-30 | data v0.2：metadata 改为**按 artifact uri 分条**（支持多格式文件）；去掉 primary_key；columns 可选；废除 metadata.json；validate/ 改为按类型要求（不全局强制） |
| 2026-11-30 | data v0.3：metadata 键与 artifacts 改为**子集**关系（artifacts 含非数据文件）；检查项改为**声明式原子检查**（`checks[]` + `custom` 兜底 + 默认集），不再写死格式表；agent 评判仅作补充证据，不进 P0/P1 |
