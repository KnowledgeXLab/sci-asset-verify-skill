#!/usr/bin/env python3
"""task 类型向通用判级器（scripts/package/probe.py）贡献的包级事实与检查项。

harbor 任务包的识别、解析与 5 条 harbor 检查（P0-HARB-STRUCT / P0-HARB-RUN /
P1-HARB-DATASET / P1-HARB-ENVELOPE / P1-HARB-LINT）全部内聚在本类型目录：
  harbor.py      事实抽取（不判级别）
  contribute.py  事实 → 检查项（本文件）
  run_harbor.py  oracle/nop 执行
  static.py      静态判据入口

约定见 asset_types/__init__.py 的 contributions 说明。
"""
from __future__ import annotations

from pathlib import Path

try:
    from asset_types.task.harbor import probe_harbor, static_issues
except Exception:                                        # noqa: BLE001
    probe_harbor = None
    static_issues = None


def probe(package_root: Path) -> dict:
    """包级事实：harbor 资产画像（无 harbor 内容时返回 {}）。"""
    if probe_harbor is None:
        return {}
    return probe_harbor(Path(package_root)) or {}


def checks(facts: dict, add, notes: list) -> None:
    """把 harbor 事实折成固定清单里的 5 条检查项。"""
    if not static_issues:
        return
    assets = facts.get('assets') or {}
    if not (assets or facts.get('unregistered_task_dirs')):
        return
    iss = static_issues(facts)
    if iss.get('missing_files'):
        add('P0-HARB-STRUCT', {'missing_files': iss['missing_files']})
    dataset_mismatch = iss.get('dataset_mismatch') or {}
    if dataset_mismatch:
        add('P1-HARB-DATASET', {'dataset_mismatch': dataset_mismatch})
    envelope = {}
    if iss.get('unregistered_task_dirs'):
        envelope['unregistered_task_dirs'] = iss['unregistered_task_dirs']
    wrong_type = {n: str(e.get('declared_asset_type')) for n, e in assets.items()
                  if e.get('declared_asset_type') != 'task'}
    if wrong_type:
        envelope['declared_asset_type_not_task'] = wrong_type
    if envelope:
        add('P1-HARB-ENVELOPE', envelope)
    if iss.get('implicit_no_manifest'):
        notes.append({'level': 'P2', 'topic': '隐式数据集缺 dataset.toml',
                      'detail': iss['implicit_no_manifest']})
    hints = {}
    for n, e in assets.items():
        tasks = ([e['task']] if e.get('task') else []) \
            + list(((e.get('dataset') or {}).get('local_tasks') or {}).values())
        for t in tasks:
            if t.get('verifier_llm_hints'):
                hints[n] = t['verifier_llm_hints']
    if hints:
        notes.append({'level': 'P2', 'topic': 'verifier 可能依赖大模型（reward 未必确定）',
                      'detail': hints})
