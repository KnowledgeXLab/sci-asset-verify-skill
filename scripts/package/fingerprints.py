#!/usr/bin/env python3
"""按资产计算内容指纹（实体 vs 说明性/声明性文件），用于跨批次增量复核。

为什么要分两类：
  * **实体**（数据、权重、代码、验证脚本、用例与真值…）：变了就必须重跑动态校验；
  * **说明性/声明性**（asset.json、README*、*.md、docs/）：只改这些时实体没变，
    上一批次的动态结论（dimensions / deployment / usage）仍然成立，可以继承。

用法：
  python3 scripts/package/fingerprints.py --package <包根> --json-out <run>/fingerprints.json
  python3 scripts/package/fingerprints.py --package <包根> --compare <旧 fingerprints.json> \
      [--json-out <run>/reuse-diff.json]

判据（逐资产）：
  identical            实体与声明都没变
  declaration_only     仅说明性/声明性文件变了 → 可继承旧动态结论
  entity_changed       实体文件变了 → 必须重跑该资产
  asset_type_changed   资产类型变了（声明变了但维度表不同）→ 必须重跑
  added                新增资产 → 必须重跑
  removed              旧批次有、本批次没有（不再核验）

退出码：0 成功；2 参数/IO 错误。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
try:
    from _layout import SKIP_PARTS, package_asset_dirs      # noqa: WPS433
except Exception:                                            # noqa: BLE001
    SKIP_PARTS = {'asset-runs', '.git', '__pycache__', 'node_modules', '.asset-work'}
    package_asset_dirs = None

SCHEMA_VERSION = "1.0.0"
MAX_ENTITY_FILES = 2000          # 实体文件清单超过这个数只存汇总哈希
SKIP_FILES = {'.DS_Store', '.mounted-external.json'}
DECLARATION_SUFFIXES = ('.md', '.markdown', '.rst')
DECLARATION_PREFIXES = ('readme', 'changelog', 'license', 'notice')
DECLARATION_DIRS = {'docs', 'doc'}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def _load_asset_json(d: Path) -> dict:
    try:
        doc = json.loads((d / 'asset.json').read_text(encoding='utf-8'))
        return doc if isinstance(doc, dict) else {}
    except Exception:                                        # noqa: BLE001
        return {}


DOC_ROLES = {'readme', 'documentation', 'doc', 'metadata', 'license', 'description'}
ENTITY_ROLES = {'primary-data', 'data', 'weights', 'model', 'implementation', 'source-code',
                'code', 'script', 'entrypoint', 'executable'}


def _declared_artifacts(meta: dict) -> list[tuple[str, str]]:
    out = []
    for a in ((meta.get('spec') or {}).get('artifacts') or []):
        if isinstance(a, dict) and a.get('uri'):
            out.append((str(a['uri']).lstrip('./'), str(a.get('role') or '').lower()))
    return out


def is_declaration(rel: Path, declared: list[tuple[str, str]]) -> bool:
    """该文件是说明性/声明性文件吗？

    优先级：
      1. 声明为产物的实体：`spec.artifacts` 里 role 是实体类（primary-data / data / weights /
         implementation / source-code / …）→ **实体**，哪怕文件名像文档；
      2. 声明为文档类（readme / documentation / metadata / license）→ **说明性文件**；
      3. 其余按路径名判断：asset.json、README*/CHANGELOG*/LICENSE*/NOTICE*、usage.md、
         validate/readme.md、docs/ 下的 markdown → 说明性；
      4. 其它任何文件（含 SKILL.md、未知 .md）→ 实体（保守：宁可多跑一次）。
    """
    posix = rel.as_posix()
    role = ''
    for u, r in declared:
        if posix == u or posix.startswith(u.rstrip('/') + '/'):
            role = r
            break
    if role in ENTITY_ROLES:
        return False
    if role in DOC_ROLES:
        return True
    low = rel.name.lower()
    if low == 'asset.json':
        return True
    if low.startswith(DECLARATION_PREFIXES):
        return True
    if low == 'usage.md':
        return True
    if posix == 'validate/readme.md':
        return True
    if rel.suffix.lower() in DECLARATION_SUFFIXES:
        if DECLARATION_DIRS & {p.lower() for p in rel.parts[:-1]}:
            return True
    return False


def _iter_files(asset_dir: Path):
    for f in sorted(asset_dir.rglob('*')):
        if not f.is_file():
            continue
        rel = f.relative_to(asset_dir)
        if SKIP_PARTS & set(rel.parts) or any(p.startswith('.') for p in rel.parts):
            continue
        if f.name in SKIP_FILES or f.suffix == '.pyc':
            continue
        yield rel, f


def asset_fingerprint(asset_dir: Path) -> dict:
    meta = _load_asset_json(asset_dir)
    declared = _declared_artifacts(meta)
    entity_files, decl_files = {}, []
    for rel, f in _iter_files(asset_dir):
        try:
            sha = _sha256(f)
        except OSError:
            continue
        if is_declaration(rel, declared):
            decl_files.append({'path': rel.as_posix(), 'sha256': sha})
        else:
            entity_files[rel.as_posix()] = sha
    entity_hash = hashlib.sha256(json.dumps(sorted(entity_files.items()),
                                            ensure_ascii=False).encode('utf-8')).hexdigest()
    decl_hash = hashlib.sha256(json.dumps(sorted((d['path'], d['sha256']) for d in decl_files),
                                          ensure_ascii=False).encode('utf-8')).hexdigest()
    stored_entities = dict(list(sorted(entity_files.items()))[:MAX_ENTITY_FILES])
    return {
        'asset_type': str(meta.get('asset_type') or ''),
        'asset_id': str(meta.get('asset_id') or ''),
        'asset_version': str(meta.get('asset_version') or ''),
        'entity_hash': entity_hash,
        'entity_file_count': len(entity_files),
        'entity_files': stored_entities,
        'entity_files_truncated': len(entity_files) > MAX_ENTITY_FILES,
        'declaration_hash': decl_hash,
        'declaration_files': [d['path'] for d in decl_files],
    }


def compute(package: Path) -> dict:
    package = Path(package).resolve()
    assets = {}
    if package_asset_dirs is not None:
        dirs = package_asset_dirs(package)
    else:
        dirs = sorted(f.parent for f in package.rglob('asset.json')
                      if not (SKIP_PARTS & set(f.parent.relative_to(package).parts)))
    for d in dirs:
        rel = d.relative_to(package).as_posix()
        assets[rel] = asset_fingerprint(d)
    return {'tool': 'fingerprints.py', 'schema_version': SCHEMA_VERSION,
            'package': str(package),
            'generated_at': datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds'),
            'assets': assets}


def compare(old: dict, new: dict) -> dict:
    old_a = old.get('assets') or {}
    new_a = new.get('assets') or {}
    rows = {}
    for name in sorted(set(old_a) | set(new_a)):
        if name not in old_a:
            rows[name] = {'status': 'added', 'inherit': False, 'reason': '新增资产，必须重跑'}
            continue
        if name not in new_a:
            rows[name] = {'status': 'removed', 'inherit': False, 'reason': '本批次已无此资产'}
            continue
        o, n = old_a[name], new_a[name]
        if o.get('asset_type') != n.get('asset_type'):
            rows[name] = {'status': 'asset_type_changed', 'inherit': False,
                          'reason': f"类型从 {o.get('asset_type')!r} 变为 {n.get('asset_type')!r}"}
            continue
        if o.get('entity_hash') != n.get('entity_hash'):
            changed = []
            of, nf = o.get('entity_files') or {}, n.get('entity_files') or {}
            if of and nf:
                changed = sorted(k for k in set(of) | set(nf) if of.get(k) != nf.get(k))
                changed = changed[:20]
            rows[name] = {'status': 'entity_changed', 'inherit': False, 'changed_files': changed,
                          'reason': '实体文件变了，必须重跑该资产'}
            continue
        if o.get('declaration_hash') != n.get('declaration_hash'):
            rows[name] = {'status': 'declaration_only', 'inherit': True,
                          'reason': '仅说明性/声明性文件变化，实体未变'}
        else:
            rows[name] = {'status': 'identical', 'inherit': True, 'reason': '实体与声明均未变'}
    inherit = [k for k, v in rows.items() if v.get('inherit')]
    rerun = [k for k, v in rows.items() if v['status'] not in ('identical', 'declaration_only', 'removed')]
    return {'tool': 'fingerprints.py', 'mode': 'compare',
            'old_package': old.get('package'), 'new_package': new.get('package'),
            'assets': rows, 'inherit_assets': inherit, 'rerun_assets': rerun}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='按资产计算内容指纹 / 与旧批次比对')
    ap.add_argument('--package', required=True)
    ap.add_argument('--compare', help='旧批次 fingerprints.json')
    ap.add_argument('--json-out')
    a = ap.parse_args(argv)
    pkg = Path(a.package).expanduser()
    if not pkg.is_dir():
        print(f'包目录不存在：{pkg}', file=sys.stderr)
        return 2
    new = compute(pkg)
    out = new
    if a.compare:
        try:
            old = json.loads(Path(a.compare).read_text(encoding='utf-8'))
        except Exception as exc:                             # noqa: BLE001
            print(f'读取旧指纹失败：{exc}', file=sys.stderr)
            return 2
        out = compare(old, new)
        print(f"比对：继承 {len(out['inherit_assets'])} 个，需重跑 {len(out['rerun_assets'])} 个")
        for name, r in out['assets'].items():
            print(f"  {name}: {r['status']}（{r['reason']}）")
    if a.json_out:
        dest = Path(a.json_out)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    else:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
