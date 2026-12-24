#!/usr/bin/env python3
"""汇总各资产的动态检查结果（子智能体写的 findings.json），并把"自查误判"结果一并落盘。

规则
----
* 只把 `confirmed` 计入交付结论；`dismissed` 单独保留（含排除理由），进报告附录可追溯；
* 结构不合规的 findings.json 直接报错（不静默丢弃）：`level` 必须是 P0/P1、
  必须有 `summary` 与 `evidence`；`dismissed` 必须有 `why_false_positive`；
* `status=blocked` 的资产不计入通过，进 `blocked` 列表（附原因）。

用法：
  python3 scripts/collect_asset_reports.py --run <run> [--json-out F]

产物：<run>/asset-findings.json
退出码：0 全部有效；1 存在结构不合规的报告；2 参数/IO 错误。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

LEVELS = ('P0', 'P1', 'P2')
DIM_FILE = Path(__file__).resolve().parents[1] / 'assets' / 'validation-dimensions.json'
CHECK_FILE = Path(__file__).resolve().parents[1] / 'assets' / 'audit-checks.json'


def machine_p0_ids() -> set[str]:
    """清单里级别为 P0 的 check_id —— 只有这些 P0 允许由执行器（如 run_harbor.py）写进 confirmed。"""
    try:
        doc = json.loads(CHECK_FILE.read_text(encoding='utf-8'))
    except Exception:                                    # noqa: BLE001
        return set()
    return {str(c.get('id')) for c in (doc.get('checks') or []) if str(c.get('level')) == 'P0'}


def load_dimensions(asset_type: str) -> dict:
    """返回 {dim_id: {level, name}}——该类型的通用维度 + 专项维度（含 task）。"""
    try:
        spec = json.loads(DIM_FILE.read_text(encoding='utf-8'))
    except Exception:                                    # noqa: BLE001
        return {}
    rows = {}
    for d in (spec.get('common') or []) + (spec.get('by_type', {}).get(asset_type) or []):
        if d.get('id'):
            rows[d['id']] = {'level': d.get('level'), 'name': d.get('name') or ''}
    return rows


def load(p: Path):
    try:
        return json.loads(p.read_text(encoding='utf-8'))
    except Exception:                                  # noqa: BLE001
        return None


def validate(doc: dict, asset: str, reuse: dict | None = None) -> list[str]:
    errs = []
    if doc.get('asset') != asset:
        errs.append(f'asset 字段应为 {asset!r}，实际 {doc.get("asset")!r}')
    if doc.get('status') not in ('completed', 'blocked'):
        errs.append(f'status 必须是 completed/blocked，实际 {doc.get("status")!r}')
    if doc.get('status') == 'blocked' and not str(doc.get('blocked_reason') or '').strip():
        errs.append('status=blocked 必须写 blocked_reason')
    for i, f in enumerate(doc.get('confirmed') or []):
        lv = str(f.get('level'))
        if lv not in LEVELS:
            errs.append(f'confirmed[{i}].level 必须是 P0/P1/P2')
        cid = str(f.get('check_id') or '')
        if cid and not cid.startswith(('P0-', 'P1-', 'P2-')):
            errs.append(f'confirmed[{i}].check_id 必须以 P0-/P1-/P2- 开头（实际 {cid!r}）')
        if lv == 'P0' and cid not in machine_p0_ids():
            errs.append(f'confirmed[{i}] 不得自行判 P0（P0 只来自机检；'
                        '仅 run_harbor.py 等执行器产出的清单内 P0 可透传）')
        for k in ('summary', 'evidence'):
            if not str(f.get(k) or '').strip():
                errs.append(f'confirmed[{i}] 缺 {k}')
    for i, f in enumerate(doc.get('dismissed') or []):
        if not str(f.get('why_false_positive') or '').strip():
            errs.append(f'dismissed[{i}] 缺 why_false_positive（自查误报必须写排除理由）')

    # 维度检查：P1 必须都出现；级别必须与维度表一致；na/blocked 必须写理由
    dims = load_dimensions(str(doc.get('asset_type') or ''))
    if dims:
        got = {str(x.get('id')): x for x in (doc.get('dimensions') or [])}
        missing = [k for k, v in dims.items() if v['level'] == 'P1' and k not in got]
        if missing:
            errs.append('缺少必查维度（P1）：' + ', '.join(missing))
        for k, x in got.items():
            if k not in dims:
                errs.append(f'dimensions 出现未定义的维度 id：{k}')
                continue
            if str(x.get('level')) != dims[k]['level']:
                errs.append(f'维度 {k} 级别应为 {dims[k]["level"]}，实际 {x.get("level")}')
            st = str(x.get('status'))
            if st not in ('pass', 'fail', 'na', 'blocked'):
                errs.append(f'维度 {k} status 必须是 pass/fail/na/blocked，实际 {st!r}')
            if st in ('na', 'blocked') and not str(x.get('reason') or '').strip():
                errs.append(f'维度 {k} 为 {st} 必须写 reason')
        # confirmed 的 dimension 必须落在该类型维度表里
        for i, f in enumerate(doc.get('confirmed') or []):
            if f.get('dimension') and f['dimension'] not in dims:
                errs.append(f'confirmed[{i}].dimension 未定义：{f["dimension"]}')

    # 增量复核：继承标记必须与 reuse.json 一致
    inh = str(doc.get('inherited_from') or '')
    if reuse:
        allow = set(reuse.get('inherit_assets') or [])
        src = str(reuse.get('source_run') or '')
        if asset in allow:
            if inh != src:
                errs.append(f'按 reuse.json 该资产应继承自 {src!r}，但 findings.json 未标 inherited_from（或标错：{inh!r}）')
            elif doc.get('inherited_entity_hash') != (reuse.get('inherit_entity_hashes') or {}).get(asset):
                errs.append('inherited_entity_hash 与 reuse.json 记录的实体指纹不一致（继承标记被改动？）')
        elif inh:
            errs.append(f'该资产不在 reuse.json 的 inherit_assets 里，却标记了 inherited_from={inh!r}（必须重跑）')
    elif inh:
        errs.append(f'findings.json 标记了 inherited_from={inh!r}，但本批次没有 reuse.json（不能口头继承）')
    return errs


def collect(run: Path) -> dict:
    confirmed, dismissed, blocked, per_asset, errors = [], [], [], [], []
    usage_parts: list[str] = []
    reuse = load(run / 'reuse.json')
    if not isinstance(reuse, dict):
        reuse = None
    seen = set()
    for f in sorted((run / 'agents').glob('*/findings.json')):
        asset = f.parent.name
        seen.add(asset)
        doc = load(f)
        if not isinstance(doc, dict):
            errors.append({'asset': asset, 'errors': ['findings.json 不可解析']})
            continue
        errs = validate(doc, asset, reuse)
        if errs:
            errors.append({'asset': asset, 'errors': errs})
        cases = doc.get('cases') or {}
        adir = f.parent
        usage_f, deploy_f = adir / 'usage.md', adir / 'deployment.json'
        if usage_f.is_file():
            usage_parts.append(usage_f.read_text(encoding='utf-8').strip())
        elif doc.get('status') == 'completed':
            errors.append({'asset': asset, 'errors': ['status=completed 但缺 usage.md（使用说明是交付物之一）']})
        deploy = {}
        if deploy_f.is_file():
            deploy = load(deploy_f) or {}
        _dims = doc.get('dimensions') or []
        per_asset.append({'asset': asset, 'asset_type': doc.get('asset_type'),
                          'inherited_from': doc.get('inherited_from') or '',
                          'dimensions': {'total': len(_dims),
                                         'pass': sum(1 for x in _dims if x.get('status') == 'pass'),
                                         'fail': sum(1 for x in _dims if x.get('status') == 'fail'),
                                         'na': sum(1 for x in _dims if x.get('status') == 'na'),
                                         'blocked': sum(1 for x in _dims if x.get('status') == 'blocked')},
                          'usage': str(usage_f.name) if usage_f.is_file() else '',
                          'deployment_status': (deploy or {}).get('status', ''),
                          'status': doc.get('status'), 'cases': cases,
                          'confirmed': len(doc.get('confirmed') or []),
                          'dismissed': len(doc.get('dismissed') or [])})
        for x in doc.get('confirmed') or []:
            confirmed.append({'asset': asset, **x})
        for x in doc.get('dismissed') or []:
            dismissed.append({'asset': asset, **x})
        if doc.get('status') == 'blocked':
            blocked.append({'asset': asset, 'reason': doc.get('blocked_reason')})
    # 覆盖率自查：包内每个资产都必须有 findings.json（漏派/未产出不能被静默忽略）
    missing_assets: list[str] = []
    inv = load(run / 'inventory.json')
    if isinstance(inv, dict):
        want = [str(a.get('dir') or a.get('name') or '') for a in (inv.get('assets') or [])]
        missing_assets = sorted(x for x in want if x and x not in seen)
        for x in missing_assets:
            errors.append({'asset': x, 'errors': ['缺少 findings.json（未派子智能体或未完成）']})
    if usage_parts:
        (run / 'usage.md').write_text('\n\n'.join(usage_parts) + '\n', encoding='utf-8')
    totals = {lv: sum(1 for c in confirmed if c.get('level') == lv) for lv in LEVELS}
    inherited = sorted(a['asset'] for a in per_asset if a.get('inherited_from'))
    return {'tool': 'collect_asset_reports.py', 'run': str(run),
            'assets': per_asset, 'confirmed': confirmed, 'dismissed': dismissed,
            'blocked': blocked, 'errors': errors, 'totals': totals,
            'missing_assets': missing_assets,
            'inherited': inherited,
            'incremental': ({'source_run': reuse.get('source_run'),
                             'inherit_assets': reuse.get('inherit_assets') or [],
                             'rerun_assets': reuse.get('rerun_assets') or []} if reuse else None),
            'usage': str(run / 'usage.md') if usage_parts else '',
            'case_totals': {k: sum(int((a['cases'] or {}).get(k) or 0) for a in per_asset)
                            for k in ('planned', 'executed', 'passed', 'failed', 'blocked')}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='汇总各资产动态检查结果（含自查误报筛除）')
    ap.add_argument('--run', required=True)
    ap.add_argument('--json-out')
    args = ap.parse_args(argv)
    run = Path(args.run).expanduser().resolve()
    if not (run / 'agents').is_dir():
        print(f'没有 agents 目录：{run / "agents"}（先跑 dispatch_asset.py 派活）', file=sys.stderr)
        return 2
    out = collect(run)
    dest = Path(args.json_out) if args.json_out else (run / 'asset-findings.json')
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    t = out['totals']
    print(f"汇总：资产 {len(out['assets'])} 个（blocked {len(out['blocked'])}"
          + (f"，继承 {len(out['inherited'])} 个" if out.get('inherited') else '') + "）；"
          f"确认问题 P0 {t['P0']} / P1 {t['P1']} / P2 {t['P2']}；"
          f"自查排除误报 {len(out['dismissed'])} 条 → {dest}")
    for e in out['errors']:
        print(f"  [不合规] {e['asset']}：{'；'.join(e['errors'])}", file=sys.stderr)
    return 0 if not out['errors'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
