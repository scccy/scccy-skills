"""第一套脚本：根据仅表头 .xlsx 与只读词典生成审核用 amila_integration v3 PostgreSQL DDL。"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

if __package__:
    from . import common
else:
    _DIR = str(Path(__file__).resolve().parent)
    if _DIR not in sys.path:
        sys.path.insert(0, _DIR)
    import common


def generate_ddl(
    headers: list[object],
    table: str,
    metadata: dict[str, object],
    *,
    schema: str | None = None,
    source: str | None = None,
) -> str:
    """生成 amila_integration v3 规范 DDL（任一列失败即抛出 ValueError，绝不输出半成品）。"""
    return common.build_ddl(headers, table, metadata, schema=schema, source=source)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description='标准生成：从仅表头 .xlsx 生成审核用 amila_integration v3 PostgreSQL DDL（不自动执行）。'
    )
    parser.add_argument('xlsx', help='仅含一行表头的 .xlsx 工作簿路径')
    parser.add_argument('--table', required=True, help='目标表名（小写蛇形标识符，如 ods_example_daily）')
    parser.add_argument('--schema', help='目标模式名（推荐 amila_integration）')
    parser.add_argument('--source', help='可选：同来源已登记 source_id（优先复用同来源字段映射）')
    parser.add_argument('--sheet', help='可选：工作表页签名（多页签时必填）')
    parser.add_argument('--header-row', type=int, default=1, help='表头所在行号，从 1 开始（默认 1）')
    parser.add_argument('--env-file', help='可选：指定 PostgreSQL .env 配置文件路径')
    parser.add_argument('--metadata', help='可选：离线词典 JSON 快照路径（不连接数据库）')
    parser.add_argument('--output', help='可选：输出 UTF-8 .sql 文件路径（未指定则输出到 stdout）')
    parser.add_argument('--export-metadata', help='可选：同步导出本次读取的词典离线快照 JSON')
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    sheet_name, headers = common.read_xlsx_headers(
        args.xlsx,
        sheet=args.sheet,
        header_row=args.header_row,
    )
    metadata = common.load_metadata(metadata_path=args.metadata, env_file=args.env_file)
    if args.export_metadata:
        snap = common.export_metadata_snapshot(metadata, args.export_metadata)
        print(f'已导出离线词典快照：{snap}', file=sys.stderr)

    try:
        sql = generate_ddl(
            headers,
            args.table,
            metadata,
            schema=args.schema,
            source=args.source,
        )
    except ValueError as exc:
        raise ValueError(
            f'{exc}\n提示：存在未通过校验的表头，未输出 SQL。'
            '请转入 ods-root-governance 技能（运行 unknown_terms_scan.py）扫描未知词根或切分歧义并整理补词清单。'
        ) from None

    source_note = '离线快照（未核验在线库）' if args.metadata else '只读数据库'
    print(
        f'词典版本：{metadata.get("version", "offline-unknown")}（来源：{source_note}；'
        f'页签：{sheet_name}；业务列：{len(headers)}；总列数：{len(headers) + 6}）',
        file=sys.stderr,
    )

    if args.output:
        out_path = Path(args.output).expanduser()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(sql, encoding='utf-8')
        print(f'已写入审核用 DDL（未执行）：{out_path}', file=sys.stderr)
    else:
        sys.stdout.write(sql)
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f'错误：{exc}', file=sys.stderr)
        raise SystemExit(2)
