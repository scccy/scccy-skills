"""第二套 · 分支 A（不明确的）：扫描未知词根、切分歧义及非法表头并导出待人工确认 CSV。"""
from __future__ import annotations

import argparse
from collections import OrderedDict
import csv
import io
from pathlib import Path
import re
import sys
from typing import Any

if __package__:
    from . import baidu_suggest, common
else:
    _DIR = str(Path(__file__).resolve().parent)
    if _DIR not in sys.path:
        sys.path.insert(0, _DIR)
    import baidu_suggest
    import common

CSV_COLUMNS: tuple[str, ...] = (
    'issue_type',
    'term',
    'source_locations',
    'matched_context',
    'suggested_english',
    'english_fragment',
    'action',
    'notes',
)

HAN_ONLY_RE = re.compile(r'^[\u3400-\u4dbf\u4e00-\u9fff]+$')


def _format_decomposition(raw_header: str, segments: list[tuple[str, str]]) -> str:
    parts = [f'[{piece}]' if kind == 'known' else f'<{piece}>' for kind, piece in segments]
    return f'{raw_header} => ' + ' + '.join(parts)


def _unknown_term_note(term: str) -> str:
    notes: list[str] = []
    if len(term) == 1:
        notes.append('单字残片，建议结合业务表头确认是否应作为完整词组入库')
    if not HAN_ONLY_RE.fullmatch(term):
        notes.append('包含非纯中文字符或标点，请核对表头规范')
    return '；'.join(notes)


def _manual_review_note(status: str) -> str:
    mapping = {
        'reserved_conflict': '与 6 个保留技术列冲突，请调整业务表头或通过来源映射重命名',
        'duplicate_column': '同表生成列名重复，请区分业务表头语义或通过来源映射处理',
        'numeric_header': '纯数字表头禁止作为列名，请补充明确中文业务名称',
        'invalid_identifier': '生成列名不符合小写蛇形标识符规范或超过 63 字节，请人工调整',
        'source_conflict': '同来源已登记映射存在冲突，请核对词典来源映射配置',
        'invalid_header': '表头为空白、首尾含空格或含非法字符，请清洗原表头',
    }
    return mapping.get(status, '需人工复核处理')


def scan_header_batches(
    batches: list[tuple[str, list[Any]]],
    metadata: dict[str, Any],
    *,
    source: str | None = None,
    translate: bool = False,
    env_config: dict[str, str] | None = None,
    baidu_request: Any = None,
    baidu_clock: Any = None,
    baidu_sleeper: Any = None,
) -> tuple[list[dict[str, str]], dict[str, int], list[str]]:
    """扫描一批或多批表头，返回 (结构化 CSV 行列表, 统计摘要, 告警信息列表)。"""
    roots = metadata['roots']
    unknown_map: OrderedDict[str, dict[str, Any]] = OrderedDict()
    ambiguous_map: OrderedDict[str, dict[str, Any]] = OrderedDict()
    other_rows: list[dict[str, str]] = []

    total_headers = 0
    ok_headers = 0
    issue_headers = 0

    for batch_label, headers in batches:
        analyses = common.analyze_headers(headers, metadata, source=source, max_ambiguous_paths=5)
        for item in analyses:
            total_headers += 1
            if item.status == 'ok':
                ok_headers += 1
                continue

            issue_headers += 1
            loc = f'{batch_label}!第{item.position}列({item.raw_header})'

            if item.status == 'unknown_term':
                context_str = _format_decomposition(str(item.raw_header), item.segments)
                for frag in item.unknown_terms:
                    entry = unknown_map.setdefault(frag, {'locations': [], 'contexts': []})
                    if loc not in entry['locations']:
                        entry['locations'].append(loc)
                    if context_str not in entry['contexts']:
                        entry['contexts'].append(context_str)
            elif item.status == 'ambiguous_split':
                header_key = str(item.raw_header)
                candidates = [
                    f'{"+".join(path)} ({common.tokens_to_column_name(path, roots)})'
                    for path in item.candidate_paths
                ]
                if item.paths_truncated:
                    candidates.append('...（超过 5 种切法已截断）')
                cand_str = ' | '.join(candidates)
                entry = ambiguous_map.setdefault(header_key, {'locations': [], 'context': cand_str})
                if loc not in entry['locations']:
                    entry['locations'].append(loc)
            else:
                matched_ctx = item.reason
                if item.status == 'reserved_conflict':
                    matched_ctx = f'冲突列名: {item.column_name}'
                elif item.status == 'duplicate_column':
                    matched_ctx = f'重名列: {item.column_name}（首次出现在第 {item.duplicate_first_pos} 列）'
                other_rows.append({
                    'issue_type': item.status,
                    'term': str(item.raw_header),
                    'source_locations': loc,
                    'matched_context': matched_ctx,
                    'suggested_english': '',
                    'english_fragment': '',
                    'action': 'manual_review',
                    'notes': _manual_review_note(item.status),
                })

    suggestions, warnings = baidu_suggest.suggest_terms(
        list(unknown_map.keys()),
        enabled=translate,
        env_config=env_config,
        request=baidu_request,
        clock=baidu_clock,
        sleeper=baidu_sleeper,
    )

    rows: list[dict[str, str]] = []
    for term, entry in unknown_map.items():
        rows.append({
            'issue_type': 'unknown_term',
            'term': term,
            'source_locations': ' ; '.join(entry['locations']),
            'matched_context': ' ; '.join(entry['contexts']),
            'suggested_english': suggestions.get(term, ''),
            'english_fragment': '',
            'action': 'add_root',
            'notes': _unknown_term_note(term),
        })

    for header_key, entry in ambiguous_map.items():
        rows.append({
            'issue_type': 'ambiguous_split',
            'term': header_key,
            'source_locations': ' ; '.join(entry['locations']),
            'matched_context': entry['context'],
            'suggested_english': '',
            'english_fragment': '',
            'action': 'review_ambiguity',
            'notes': '存在多种词根切分方案，需人工确认词典或通过来源映射指定列名',
        })

    rows.extend(other_rows)

    stats = {
        'total_headers': total_headers,
        'ok_headers': ok_headers,
        'issue_headers': issue_headers,
        'unknown_terms': len(unknown_map),
        'ambiguous_splits': len(ambiguous_map),
        'other_issues': len(other_rows),
        'total_rows': len(rows),
    }
    return rows, stats, warnings


def render_csv_text(rows: list[dict[str, str]]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(CSV_COLUMNS), lineterminator='\n')
    writer.writeheader()
    for row in rows:
        writer.writerow({col: row.get(col, '') for col in CSV_COLUMNS})
    return buf.getvalue()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description='第二套·分支 A：扫描未知词根、切分歧义及非法表头并输出人工确认 CSV（绝不写库）。'
    )
    parser.add_argument('xlsx', nargs='*', help='一个或多个仅表头 .xlsx 工作簿路径')
    parser.add_argument('--header', action='append', default=[], help='直接传入中文表头进行排查（可重复）')
    parser.add_argument('--source', help='可选：同来源已登记 source_id')
    parser.add_argument('--sheet', help='可选：工作表页签名（多页签工作簿必填）')
    parser.add_argument('--header-row', type=int, default=1, help='表头所在行号，从 1 开始（默认 1）')
    parser.add_argument('--env-file', help='可选：指定 PostgreSQL / 翻译 .env 配置文件路径')
    parser.add_argument('--metadata', help='可选：离线词典 JSON 快照路径（不连接数据库）')
    parser.add_argument('--export-metadata', help='可选：同步导出本次读取的词典离线快照 JSON')
    parser.add_argument('--output', help='可选：输出 CSV 文件路径（UTF-8 with BOM；未指定则输出到 stdout）')
    parser.add_argument(
        '--translate',
        action='store_true',
        default=False,
        help='可选：启用百度翻译建议（需配置 BAIDU_TRANSLATION_APP_ID/SECRET；缺失或异常自动降级为空）',
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.xlsx and not args.header:
        parser.error('请至少提供一个 .xlsx 文件或至少一个 --header 参数')

    metadata = common.load_metadata(metadata_path=args.metadata, env_file=args.env_file)
    if args.export_metadata:
        snap = common.export_metadata_snapshot(metadata, args.export_metadata)
        print(f'已导出离线词典快照：{snap}', file=sys.stderr)

    env_config = common.load_env_config(args.env_file, include_os_env=True) if args.translate else {}

    batches: list[tuple[str, list[Any]]] = []
    for xlsx_path in args.xlsx:
        sheet_name, headers = common.read_xlsx_headers(
            xlsx_path,
            sheet=args.sheet,
            header_row=args.header_row,
        )
        label = f'{Path(xlsx_path).name}!{sheet_name}'
        batches.append((label, headers))

    if args.header:
        batches.append(('<cli>', list(args.header)))

    rows, stats, warnings = scan_header_batches(
        batches,
        metadata,
        source=args.source,
        translate=args.translate,
        env_config=env_config,
    )

    for warn in warnings:
        print(f'提示：{warn}', file=sys.stderr)

    version = metadata.get('version', 'offline-unknown')
    if stats['total_rows'] == 0:
        print(
            f'词典版本：{version}\n'
            f'扫描完成：共检查 {stats["total_headers"]} 个表头，0 个未决项，全部可直接运行 standard_ddl.py 生成标准 DDL。',
            file=sys.stderr,
        )
        if args.output:
            out_path = Path(args.output).expanduser()
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(render_csv_text([]), encoding='utf-8-sig', newline='')
            print(f'已写入空未决项 CSV：{out_path}', file=sys.stderr)
        return 0

    csv_text = render_csv_text(rows)
    summary = (
        f'词典版本：{version}；共检查 {stats["total_headers"]} 个表头，'
        f'通过 {stats["ok_headers"]} 个，未决 {stats["issue_headers"]} 个'
        f'（未知词根去重 {stats["unknown_terms"]} 条、切分歧义 {stats["ambiguous_splits"]} 条、'
        f'其他人工复核 {stats["other_issues"]} 条）。'
    )
    print(summary, file=sys.stderr)

    if args.output:
        out_path = Path(args.output).expanduser()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(csv_text, encoding='utf-8-sig', newline='')
        print(f'已导出待确认 CSV（UTF-8 with BOM）：{out_path}', file=sys.stderr)
    else:
        sys.stdout.write(csv_text)
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f'错误：{exc}', file=sys.stderr)
        raise SystemExit(2)
