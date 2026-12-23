"""第二套 · 分支 B（明确的）：校验并生成可审阅执行的词根新版本发布 SQL 与离线模型快照（绝不自动写库）。"""
from __future__ import annotations

import argparse
from collections import Counter
import copy
import csv
from pathlib import Path
import sys
from typing import Any

if __package__:
    from . import common
else:
    _DIR = str(Path(__file__).resolve().parent)
    if _DIR not in sys.path:
        sys.path.insert(0, _DIR)
    import common

ALLOWED_CSV_ACTIONS = frozenset({'', 'add_root', 'ignore', 'skip', 'review_ambiguity', 'manual_review'})
ADVISORY_LOCK_KEY = 712048309055143


def parse_csv_additions(csv_path: str | Path) -> tuple[list[tuple[str, str, str]], Counter[str]]:
    """解析分支 A 人工补全后的 CSV。

    返回 ([(term, english_fragment, source_desc), ...], skipped_action_counts)。
    若 action=add_root 但 english_fragment 为空，直接报错拦截防止漏填。
    """
    path = Path(csv_path).expanduser()
    if not path.is_file():
        raise ValueError(f'输入 CSV 不存在: {path}')

    additions: list[tuple[str, str, str]] = []
    skipped: Counter[str] = Counter()

    with path.open('r', encoding='utf-8-sig', newline='') as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            raise ValueError(f'输入 CSV 为空或缺少表头: {path}')
        required = {'term', 'english_fragment'}
        missing_cols = required - set(reader.fieldnames)
        if missing_cols:
            raise ValueError(f'输入 CSV 缺少必要列: {", ".join(sorted(missing_cols))}')

        for lineno, row in enumerate(reader, 2):
            raw_term = row.get('term')
            term = '' if raw_term is None else raw_term
            eng = (row.get('english_fragment') or '').strip()
            action = (row.get('action') or '').strip().lower()

            if action not in ALLOWED_CSV_ACTIONS:
                raise ValueError(
                    f'{path.name} 第 {lineno} 行包含未知 action={action!r}'
                    f'（仅支持 add_root / ignore / skip / review_ambiguity / manual_review 或留空）'
                )

            if action == 'add_root':
                if not eng:
                    raise ValueError(
                        f'{path.name} 第 {lineno} 行 ({term!r}) 的 action=add_root 但 english_fragment 为空，'
                        '请补全英文片段或将 action 改为 ignore'
                    )
                additions.append((term, eng, f'{path.name}:{lineno}'))
            elif action == '':
                if eng:
                    additions.append((term, eng, f'{path.name}:{lineno}'))
                else:
                    skipped['blank'] += 1
            else:
                skipped[action] += 1

    return additions, skipped


def parse_cli_additions(items: list[str]) -> list[tuple[str, str, str]]:
    """解析 --add 词根=英文片段 参数。"""
    parsed: list[tuple[str, str, str]] = []
    for idx, raw in enumerate(items, 1):
        if '=' not in raw:
            raise ValueError(f'--add 第 {idx} 项格式错误（应为 词根=英文片段）: {raw!r}')
        term, eng = raw.split('=', 1)
        parsed.append((term, eng.strip(), f'--add#{idx}'))
    return parsed


def validate_candidate_roots(
    candidates: list[tuple[str, str, str]],
    existing_roots: dict[str, str],
) -> tuple[dict[str, str], list[tuple[str, str]]]:
    """严格校验批次词根：格式、保留技术列冲突、批次重名、与现有词典冲突/重复。"""
    new_roots: dict[str, str] = {}
    batch_seen: dict[str, str] = {}
    already_existing: list[tuple[str, str]] = []

    for term, eng, origin in candidates:
        if not isinstance(term, str) or not term or term != term.strip() or '\x00' in term:
            raise ValueError(f'{origin} 词根非法（为空、首尾含空格或含 NUL）: {term!r}')
        if eng in common.RESERVED:
            raise ValueError(f'{origin} 词根 {term!r} 的英文片段与保留技术列冲突: {eng}')
        if not eng or not common.FRAGMENT_RE.fullmatch(eng) or len(eng.encode('utf-8')) > 63:
            raise ValueError(
                f'{origin} 词根 {term!r} 的英文片段非法（需匹配 ^[a-z0-9]+(?:_[a-z0-9]+)*$ 且 <= 63 字节）: {eng!r}'
            )
        if term in batch_seen:
            raise ValueError(f'批次内重复提交词根: {term!r}（首次来源：{batch_seen[term]}，重复来源：{origin}）')
        batch_seen[term] = origin

        if term in existing_roots:
            if existing_roots[term] != eng:
                raise ValueError(
                    f'{origin} 词根 {term!r} 与现有词典冲突：现有={existing_roots[term]!r}，新提交={eng!r}'
                )
            already_existing.append((term, eng))
            continue

        new_roots[term] = eng

    return new_roots, already_existing


def check_ambiguity_and_regressions(
    base_roots: dict[str, str],
    new_roots: dict[str, str],
    merged_roots: dict[str, str],
    base_model: dict[str, Any],
) -> list[str]:
    """检测新增词根是否可被现有词根组合出歧义，以及是否导致已有表头映射回退为歧义。"""
    issues: list[str] = []

    # 1. 新增词根本身可由其他词根组合出来 -> 直接加入会在切分时制造多义路径
    for term in new_roots:
        others = {k: v for k, v in merged_roots.items() if k != term}
        paths, truncated = common.find_all_segmentations(term, others, max_paths=5)
        if paths:
            formatted = ' | '.join(
                f'{"+".join(p)} ({common.tokens_to_column_name(p, merged_roots)})'
                for p in paths
            )
            if truncated:
                formatted += ' | ...'
            issues.append(f'新增词根 {term!r} 已可由其他词根切分组合出: {formatted}')

    # 2. 原有词根原本不可被其他词根组合，加入本批新词后变得可组合 -> 制造新歧义
    new_terms_list = list(new_roots.keys())
    for existing_term in base_roots:
        if not any(nt in existing_term for nt in new_terms_list):
            continue
        merged_others = {k: v for k, v in merged_roots.items() if k != existing_term}
        new_paths, _ = common.find_all_segmentations(existing_term, merged_others, max_paths=2)
        if not new_paths:
            continue
        base_others = {k: v for k, v in base_roots.items() if k != existing_term}
        old_paths, _ = common.find_all_segmentations(existing_term, base_others, max_paths=2)
        if not old_paths:
            formatted = ' | '.join('+'.join(p) for p in new_paths)
            issues.append(f'新增词根使既有词根 {existing_term!r} 出现新的切分歧义: {existing_term} | {formatted}')

    # 3. 回归校验 model['tables'] 中原本唯一切分的表头，不允许因新增词根回退为歧义
    seen_headers: set[str] = set()
    base_index = common._index_roots_by_first_char(base_roots)
    merged_index = common._index_roots_by_first_char(merged_roots)
    for table in base_model.get('tables', []):
        if not isinstance(table, dict):
            continue
        for mapping in table.get('mappings', []):
            if not isinstance(mapping, dict):
                continue
            header = mapping.get('header')
            if (
                not isinstance(header, str)
                or not header.strip()
                or header != header.strip()
                or '\x00' in header
                or header in seen_headers
            ):
                continue
            seen_headers.add(header)
            if not any(nt in header for nt in new_terms_list):
                continue
            old_paths, _ = common.find_all_segmentations(header, base_roots, max_paths=2, _by_first=base_index)
            if len(old_paths) != 1:
                continue
            new_paths, _ = common.find_all_segmentations(header, merged_roots, max_paths=5, _by_first=merged_index)
            if len(new_paths) > 1:
                formatted = ' | '.join('+'.join(p) for p in new_paths)
                issues.append(f'回归冲突：已有表头 {header!r} 从唯一切分变为歧义: {formatted}')

    return issues


def build_next_release(
    base_metadata: dict[str, Any],
    new_roots: dict[str, str],
    *,
    new_version: str,
    basis: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """无损继承完整 releases.model，构建新版本模型与元数据快照包。"""
    base_model = base_metadata.get('model')
    if not isinstance(base_model, dict):
        raise ValueError(
            '生成发布 SQL 需要完整的 pilot_meta.releases.model（包含 tables/types/standards 等完整字段）；'
            '请直连只读数据库，或改用 --export-metadata / --snapshot-out 导出的完整离线模型快照。'
        )
    if not common.VERSION_RE.fullmatch(new_version):
        raise ValueError(f'新版本号格式非法（仅允许字母/数字/._-，最长 128 字符）: {new_version!r}')

    base_version = str(base_metadata['version'])
    if new_version == base_version:
        raise ValueError(f'新版本号不能与当前基线版本相同: {new_version!r}')

    base_digest = base_metadata.get('digest') or common.canonical_digest(base_model)

    new_model = copy.deepcopy(base_model)
    new_model['version'] = new_version
    new_model['parent'] = base_version
    new_model['parent_digest'] = base_digest

    roots = new_model.setdefault('roots', {})
    basis_map = new_model.get('basis') if isinstance(new_model.get('basis'), dict) else None
    basis_note = basis or f'ods-ddl-toolkit:{new_version}'

    for term, eng in new_roots.items():
        roots[term] = eng
        if basis_map is not None:
            basis_map[term] = basis_note

    new_digest = common.canonical_digest(new_model)
    merged_metadata = {
        'version': new_version,
        'digest': new_digest,
        'roots': dict(roots),
        'sources': common.extract_sources_from_model(new_model),
        'model': new_model,
        'source_kind': 'snapshot_full',
    }
    return new_model, merged_metadata


def render_publish_sql(
    *,
    base_version: str,
    base_digest: str,
    new_version: str,
    new_digest: str,
    new_model: dict[str, Any],
    added_roots: dict[str, str],
) -> str:
    """渲染可审阅手动执行的 PostgreSQL 词根新版本发布 SQL（含前置断言、视图切换与注释版回滚）。"""
    model_json = common.canonical_json(new_model)
    quoted_model = common.dollar_quote(model_json, base_tag='ods_model')
    view_sql = common.render_current_roots_view_sql(new_version)
    rollback_view_sql = common.render_current_roots_view_sql(base_version)

    added_lines = [f'--   + {term} = {eng}' for term, eng in added_roots.items()]
    rollback_commented = '\n'.join(f'-- {line}' for line in rollback_view_sql.splitlines())

    sections = [
        '-- ============================================================================',
        '-- ODS 词根词典新版本发布 SQL（仅供人工审阅后手动执行，脚本绝不自动写库）',
        f'-- 基线版本: {base_version}',
        f'-- 基线摘要: {base_digest}',
        f'-- 目标版本: {new_version}',
        f'-- 目标摘要: {new_digest}',
        f'-- 新增词根数: {len(added_roots)}（发布后总词根数: {len(new_model["roots"])}）',
        *added_lines,
        '-- ============================================================================',
        '',
        'BEGIN;',
        '',
        f'SELECT pg_advisory_xact_lock({ADVISORY_LOCK_KEY});',
        '',
        'DO $$',
        'DECLARE',
        '  v_active_versions text[];',
        'BEGIN',
        f'  IF EXISTS (SELECT 1 FROM pilot_meta.releases WHERE version = {common.sql_str(new_version)}) THEN',
        f"    RAISE EXCEPTION '目标版本已存在，禁止重复发布: %', {common.sql_str(new_version)};",
        '  END IF;',
        '',
        '  SELECT array_agg(DISTINCT version ORDER BY version)',
        '    INTO v_active_versions',
        '    FROM pilot_meta.woar8_current_roots;',
        f'  IF v_active_versions IS DISTINCT FROM ARRAY[{common.sql_str(base_version)}::text] THEN',
        '    RAISE EXCEPTION \'当前生效词根版本与预期基线不符（当前=%，预期=%），中止发布\',',
        f'      v_active_versions, {common.sql_str(base_version)};',
        '  END IF;',
        '',
        '  IF NOT EXISTS (',
        '    SELECT 1 FROM pilot_meta.releases',
        f'     WHERE version = {common.sql_str(base_version)}',
        f'       AND digest = {common.sql_str(base_digest)}',
        '  ) THEN',
        f'    RAISE EXCEPTION \'基线版本 % 的摘要与预期不符，中止发布\', {common.sql_str(base_version)};',
        '  END IF;',
        'END $$;',
        '',
        'INSERT INTO pilot_meta.releases (version, digest, model)',
        'VALUES (',
        f'  {common.sql_str(new_version)},',
        f'  {common.sql_str(new_digest)},',
        f'  {quoted_model}::jsonb',
        ');',
        '',
        view_sql,
        '',
        'COMMIT;',
        '',
        '-- ============================================================================',
        '-- 发布后只读校验 SQL（按需手动执行）',
        '-- ============================================================================',
        '-- SELECT version, digest, published_at',
        f'--   FROM pilot_meta.releases WHERE version = {common.sql_str(new_version)};',
        '-- SELECT version, count(*) AS root_count',
        '--   FROM pilot_meta.woar8_current_roots GROUP BY version;',
        '-- SELECT term, fragment, english',
        '--   FROM pilot_meta.woar8_current_roots',
        f'--  WHERE term IN ({", ".join(common.sql_str(t) for t in added_roots)})',
        '--  ORDER BY term;',
        '',
        '-- ============================================================================',
        '-- 回滚 SQL（pilot_meta.releases 禁止 DELETE/UPDATE，仅需将视图切回基线版本）',
        '-- ============================================================================',
        '-- BEGIN;',
        rollback_commented,
        '-- COMMIT;',
        '',
    ]
    return '\n'.join(sections)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description='第二套·分支 B：校验明确词根并生成可审阅执行的发布 SQL 与新离线快照（绝不自动写库）。'
    )
    parser.add_argument('--input-csv', action='append', default=[], help='分支 A 人工填完 english_fragment 的 CSV 路径（可重复）')
    parser.add_argument('--add', action='append', default=[], help='直接提交明确词根，格式为 词根=英文片段（可重复）')
    parser.add_argument('--new-version', required=True, help='新词典版本号（如 woar8-20261222-xxx）')
    parser.add_argument('--basis', help='可选：记录到 model.basis 的修订说明（默认 ods-ddl-toolkit:<new-version>）')
    parser.add_argument('--env-file', help='可选：指定 PostgreSQL .env 配置文件路径')
    parser.add_argument('--metadata', help='可选：完整离线词典模型 JSON 路径（不连接数据库）')
    parser.add_argument('--sql-out', help='可选：输出可审阅执行的发布 SQL 文件路径（未指定则输出 stdout）')
    parser.add_argument('--snapshot-out', help='可选：同步导出合并新词根后的离线模型 JSON 快照')
    parser.add_argument('--verify-xlsx', help='可选：使用合并后的新词典对指定仅表头 .xlsx 试跑第一套标准建表校验')
    parser.add_argument('--verify-table', default='ods_verify_preview', help='--verify-xlsx 试跑目标表名（默认 ods_verify_preview）')
    parser.add_argument('--verify-schema', default='amila_integration', help='--verify-xlsx 试跑模式名（默认 amila_integration）')
    parser.add_argument('--verify-sheet', help='--verify-xlsx 页签名')
    parser.add_argument('--verify-header-row', type=int, default=1, help='--verify-xlsx 表头行号（默认 1）')
    parser.add_argument('--verify-source', help='--verify-xlsx 来源 ID')
    parser.add_argument(
        '--allow-composable',
        action='store_true',
        default=False,
        help='允许新增可被现有词根组合出的词条（默认阻断以防切分歧义）',
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.input_csv and not args.add:
        parser.error('请至少通过 --input-csv 或 --add 提供待发布的明确词根')

    base_metadata = common.load_metadata(metadata_path=args.metadata, env_file=args.env_file)
    if not isinstance(base_metadata.get('model'), dict):
        raise ValueError(
            '生成发布 SQL 需要完整的 pilot_meta.releases.model；'
            '当前加载的离线 JSON 仅为精简版（缺少 model），请直连只读数据库或改用完整模型快照。'
        )

    candidates: list[tuple[str, str, str]] = []
    total_skipped: Counter[str] = Counter()
    for csv_path in args.input_csv:
        rows, skipped = parse_csv_additions(csv_path)
        candidates.extend(rows)
        total_skipped.update(skipped)
    candidates.extend(parse_cli_additions(args.add))

    if total_skipped:
        skipped_desc = ', '.join(f'{k}={v}' for k, v in sorted(total_skipped.items()))
        print(f'已跳过 CSV 中的非入库行：{skipped_desc}', file=sys.stderr)

    base_roots = base_metadata['roots']
    new_roots, already_existing = validate_candidate_roots(candidates, base_roots)

    if already_existing:
        dup_desc = ', '.join(f'{t}={e}' for t, e in already_existing)
        print(f'提示：以下词根已存在于当前词典且英文一致，已跳过重复入库：{dup_desc}', file=sys.stderr)

    if not new_roots:
        raise ValueError('没有可发布的新增词根（全部已存在或 CSV 中无有效的 add_root 行），已停止生成发布 SQL')

    new_model, merged_metadata = build_next_release(
        base_metadata,
        new_roots,
        new_version=args.new_version,
        basis=args.basis,
    )

    ambiguity_issues = check_ambiguity_and_regressions(
        base_roots,
        new_roots,
        merged_metadata['roots'],
        base_metadata['model'],
    )
    if ambiguity_issues:
        detail = '\n'.join(f'  - {msg}' for msg in ambiguity_issues)
        if not args.allow_composable:
            raise ValueError(
                f'防歧义校验未通过（如确需独立成词请显式传入 --allow-composable）：\n{detail}'
            )
        print(f'警告（已启用 --allow-composable）：\n{detail}', file=sys.stderr)

    if args.verify_xlsx:
        sheet_name, headers = common.read_xlsx_headers(
            args.verify_xlsx,
            sheet=args.verify_sheet,
            header_row=args.verify_header_row,
        )
        common.build_ddl(
            headers,
            args.verify_table,
            merged_metadata,
            schema=args.verify_schema,
            source=args.verify_source,
        )
        print(
            f'试跑验表通过：{Path(args.verify_xlsx).name}!{sheet_name}（{len(headers)} 个业务列全部通过 v3 规范校验）',
            file=sys.stderr,
        )

    base_version = str(base_metadata['version'])
    base_digest = str(base_metadata.get('digest') or common.canonical_digest(base_metadata['model']))
    publish_sql = render_publish_sql(
        base_version=base_version,
        base_digest=base_digest,
        new_version=args.new_version,
        new_digest=merged_metadata['digest'],
        new_model=new_model,
        added_roots=new_roots,
    )

    if args.snapshot_out:
        snap_path = common.export_metadata_snapshot(merged_metadata, args.snapshot_out)
        print(f'已导出合并后的离线模型快照：{snap_path}', file=sys.stderr)

    print(
        f'已生成发布 SQL（未自动执行）：{base_version} -> {args.new_version}，'
        f'新增 {len(new_roots)} 个词根，新模型摘要 {merged_metadata["digest"]}',
        file=sys.stderr,
    )

    if args.sql_out:
        out_path = Path(args.sql_out).expanduser()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(publish_sql, encoding='utf-8')
        print(f'发布 SQL 已写入：{out_path}', file=sys.stderr)
    else:
        sys.stdout.write(publish_sql)
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f'错误：{exc}', file=sys.stderr)
        raise SystemExit(2)
