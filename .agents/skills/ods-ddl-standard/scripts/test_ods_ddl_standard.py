"""tools/ods_ddl_toolkit 完整单元测试套件。"""
from __future__ import annotations

import csv
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

from openpyxl import Workbook

TOOLKIT_DIR = Path(__file__).resolve().parent
if str(TOOLKIT_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLKIT_DIR))

import common
import standard_ddl

BASE_ROOTS = {
    '1': '1',
    '商品': 'product',
    '编码': 'code',
    '名称': 'name',
    '订单': 'order',
    '号': 'no',
    '金额': 'amount',
    '数量': 'qty',
    '月': 'month',
    '已批准': 'approved',
}
SPECIAL_HEADER = "备注'路径\\字段"


def make_full_model(version: str = 'woar8-test-v1', roots: dict[str, str] | None = None) -> dict:
    actual_roots = dict(BASE_ROOTS if roots is None else roots)
    return {
        'version': version,
        'parent': 'woar8-test-v0',
        'parent_digest': '0' * 64,
        'roots': actual_roots,
        'basis': {k: 'seed-test' for k in actual_roots},
        'types': {'text': {'kind': 'string'}},
        'standards': {'product_code': {'zh': '商品编码'}},
        'tables': [
            {
                'source_id': 'src_demo',
                'schema': 'amila_integration',
                'en': 'ods_demo_src',
                'mappings': [
                    {'header': '完全不同', 'new_column': 'registered_name'},
                    {'header': SPECIAL_HEADER, 'new_column': 'special_field'},
                    {'header': '商品编码', 'new_column': 'product_code'},
                    {'header': '订单金额', 'new_column': 'order_amount'},
                ],
                'excluded': [],
            }
        ],
    }


def make_full_metadata(version: str = 'woar8-test-v1', roots: dict[str, str] | None = None) -> dict:
    model = make_full_model(version=version, roots=roots)
    return {
        'version': version,
        'digest': common.canonical_digest(model),
        'roots': dict(model['roots']),
        'sources': common.extract_sources_from_model(model),
        'model': model,
        'source_kind': 'snapshot_full',
    }


def create_xlsx(
    path: Path,
    headers: list[object],
    *,
    sheet_name: str = 'Headers',
    header_row: int = 1,
    formula: str | None = None,
    merged: bool = False,
    extra_row: tuple[int, int, object] | None = None,
    extra_sheet: str | None = None,
) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name
    for idx, val in enumerate(headers, 1):
        ws.cell(header_row, idx, val)
    if formula:
        ws[formula] = '=1+1'
    if merged:
        ws.merge_cells('A1:B1')
    if extra_row is not None:
        r, c, v = extra_row
        ws.cell(r, c, v)
    if extra_sheet:
        wb.create_sheet(extra_sheet)
    wb.save(path)
    return path


class _FakeHttpResponse:
    def __init__(self, payload: bytes, status: int = 200) -> None:
        self._payload = payload
        self.status = status

    def __enter__(self) -> _FakeHttpResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self, size: int = -1) -> bytes:
        return self._payload if size < 0 else self._payload[:size]


class _FakeCursor:
    def __init__(self, rows: list[tuple] | None = None, one: tuple | None = None) -> None:
        self._rows = rows or []
        self._one = one

    def fetchall(self) -> list[tuple]:
        return list(self._rows)

    def fetchone(self) -> tuple | None:
        return self._one


class _FakeConn:
    def __init__(self, model: dict, digest: str) -> None:
        self.model = model
        self.digest = digest
        self.executed: list[tuple[str, tuple | None]] = []

    def __enter__(self) -> _FakeConn:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def execute(self, sql: str, params: tuple | None = None) -> _FakeCursor:
        self.executed.append((sql, params))
        if 'SET TRANSACTION READ ONLY' in sql:
            return _FakeCursor()
        if 'pilot_meta.woar8_current_roots' in sql:
            ver = self.model['version']
            rows = []
            for term, frag in sorted(self.model['roots'].items()):
                eng = 'one' if term == '1' else frag
                rows.append((ver, term, frag, eng))
            return _FakeCursor(rows=rows)
        if 'pilot_meta.releases' in sql:
            return _FakeCursor(one=(self.digest, self.model))
        raise AssertionError(f'Unexpected SQL executed: {sql}')


class CommonConfigAndDbTests(unittest.TestCase):
    def test_remote_readonly_pg_kwargs_and_env_precedence(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            env_file = d / 'remote.env'
            passfile = d / 'pgpass'
            secret = 'super_secret_pw_999'
            env_file.write_text(
                f"PGHOST=dev230.internal.example\n"
                f"PGPORT=5432\n"
                f"PGDATABASE=amila\n"
                f"PGUSER=ods_readonly\n"
                f"PGPASSFILE='{passfile}'\n"
                f"PGPASSWORD='{secret}'\n"
                f"PGSSLMODE=require\n",
                encoding='utf-8',
            )
            calls: list[dict] = []

            def failing_connect(**kwargs: object) -> None:
                calls.append(kwargs)
                raise RuntimeError(f'auth failed with password={secret}')

            fake_psycopg = types.SimpleNamespace(connect=failing_connect)
            with patch.dict(os.environ, {'PGPORT': '5439'}, clear=True), patch.dict(
                sys.modules, {'psycopg': fake_psycopg}
            ):
                with self.assertRaisesRegex(ValueError, '只读词典数据库连接失败.*RuntimeError') as ctx:
                    common.load_metadata_from_db(env_file)

            # 错误消息严格脱敏，绝不回显密码
            self.assertNotIn(secret, str(ctx.exception))
            self.assertEqual(len(calls), 1)
            kw = calls[0]
            self.assertEqual(kw['host'], 'dev230.internal.example')
            self.assertEqual(kw['port'], 5439)
            self.assertEqual(kw['dbname'], 'amila')
            self.assertEqual(kw['user'], 'ods_readonly')
            self.assertEqual(kw['passfile'], str(passfile))
            self.assertEqual(kw['password'], secret)
            self.assertEqual(kw['sslmode'], 'require')
            self.assertEqual(kw['options'], '-c default_transaction_read_only=on -c search_path=pg_catalog')

    def test_disallowed_pg_overrides_and_bad_hosts_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            env_file = Path(td) / 'base.env'
            env_file.write_text(
                'PGHOST=dev230.internal\nPGPORT=5432\nPGDATABASE=amila\nPGUSER=ro\n',
                encoding='utf-8',
            )
            bad_cases = [
                {'PGSERVICE': 'prod'},
                {'PGSERVICEFILE': '/tmp/pg_service.conf'},
                {'PGHOSTADDR': '10.0.0.1'},
                {'PGHOST': 'host1,host2'},
                {'PGHOST': 'bad host'},
                {'PGPORT': '0'},
                {'PGPORT': '70000'},
                {'PGPORT': 'not-an-int'},
                {'PGUSER': '   '},
            ]
            for override in bad_cases:
                with self.subTest(override=override), patch.dict(os.environ, override, clear=True):
                    calls: list[dict] = []
                    fake_psycopg = types.SimpleNamespace(connect=lambda **kw: calls.append(kw))
                    with patch.dict(sys.modules, {'psycopg': fake_psycopg}):
                        with self.assertRaises(ValueError):
                            common.load_metadata_from_db(env_file)
                    self.assertEqual(calls, [])

    def test_mocked_db_loads_full_model_and_sets_readonly_tx(self) -> None:
        model = make_full_model()
        digest = common.canonical_digest(model)
        fake_conn = _FakeConn(model, digest)
        fake_psycopg = types.SimpleNamespace(connect=lambda **kw: fake_conn)
        env = {'PGHOST': '10.10.1.230', 'PGPORT': '5432', 'PGDATABASE': 'amila', 'PGUSER': 'ro'}
        with patch.dict(os.environ, env, clear=True), patch.dict(sys.modules, {'psycopg': fake_psycopg}):
            meta = common.load_metadata_from_db()

        self.assertEqual(meta['version'], 'woar8-test-v1')
        self.assertEqual(meta['digest'], digest)
        self.assertEqual(meta['roots'], model['roots'])
        self.assertEqual(meta['model']['types'], model['types'])
        self.assertEqual(meta['model']['standards'], model['standards'])
        self.assertEqual(len(meta['sources']), 1)
        self.assertEqual(meta['sources'][0]['id'], 'src_demo')
        self.assertEqual(fake_conn.executed[0][0], 'SET TRANSACTION READ ONLY')
        self.assertEqual(len(fake_conn.executed), 3)

    def test_metadata_formats_roundtrip_and_tamper_detection(self) -> None:
        meta = make_full_metadata()
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            # 1. 完整快照导出与回读
            full_path = common.export_metadata_snapshot(meta, d / 'full.json')
            reloaded = common.load_metadata_from_file(full_path)
            self.assertEqual(reloaded['version'], meta['version'])
            self.assertEqual(reloaded['digest'], meta['digest'])
            self.assertEqual(reloaded['model'], meta['model'])
            self.assertEqual(reloaded['sources'], meta['sources'])

            # 2. 篡改摘要拦截
            tampered = json.loads(full_path.read_text(encoding='utf-8'))
            tampered['digest'] = 'a' * 64
            tampered_path = d / 'tampered.json'
            tampered_path.write_text(json.dumps(tampered), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'SHA-256 摘要校验失败'):
                common.load_metadata_from_file(tampered_path)

            # 3. 原始 releases.model JSON 加载
            raw_model_path = d / 'raw_model.json'
            raw_model_path.write_text(json.dumps(meta['model'], ensure_ascii=False), encoding='utf-8')
            raw_loaded = common.load_metadata_from_file(raw_model_path)
            self.assertEqual(raw_loaded['source_kind'], 'snapshot_raw_model')
            self.assertEqual(raw_loaded['digest'], meta['digest'])
            self.assertEqual(raw_loaded['sources'][0]['id'], 'src_demo')

            # 4. 精简版旧格式离线 JSON 加载
            slim_path = d / 'slim.json'
            slim_path.write_text(
                json.dumps({'version': 'legacy-v1', 'roots': BASE_ROOTS, 'sources': []}, ensure_ascii=False),
                encoding='utf-8',
            )
            slim_loaded = common.load_metadata_from_file(slim_path)
            self.assertEqual(slim_loaded['source_kind'], 'snapshot_slim')
            self.assertIsNone(slim_loaded['model'])
            self.assertEqual(slim_loaded['roots'], BASE_ROOTS)

            # 5. common.py --export-metadata CLI
            cli_out = d / 'cli_export.json'
            run = subprocess.run(
                [sys.executable, str(TOOLKIT_DIR / 'common.py'), '--metadata', str(raw_model_path), '--export-metadata', str(cli_out)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertTrue(cli_out.is_file())


class SegmentationAndXlsxTests(unittest.TestCase):
    def test_dp_ambiguity_cap_prevents_explosion(self) -> None:
        roots = {'甲': 'a', '甲甲': 'aa', '甲甲甲': 'aaa'}
        paths, truncated = common.find_all_segmentations('甲' * 12, roots, max_paths=5)
        self.assertEqual(len(paths), 5)
        self.assertTrue(truncated)

    def test_minimal_unknown_decomposition(self) -> None:
        decomp = common.decompose_unknown_header('商品空差金额', BASE_ROOTS)
        self.assertEqual(decomp['matched_terms'], ['商品', '金额'])
        self.assertEqual(decomp['unknown_terms'], ['空差'])
        self.assertEqual(decomp['segments'], [('known', '商品'), ('unknown', '空差'), ('known', '金额')])

        decomp_multi = common.decompose_unknown_header('报次商品验布编码', BASE_ROOTS)
        self.assertEqual(decomp_multi['unknown_terms'], ['报次', '验布'])
        self.assertEqual(decomp_multi['matched_terms'], ['商品', '编码'])

    def test_xlsx_strict_validation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            ok_file = create_xlsx(d / 'ok.xlsx', ['商品编码', '订单金额'])
            sheet, headers = common.read_xlsx_headers(ok_file)
            self.assertEqual(sheet, 'Headers')
            self.assertEqual(headers, ['商品编码', '订单金额'])

            with self.assertRaisesRegex(ValueError, '仅支持 .xlsx'):
                common.read_xlsx_headers(d / 'macro.xlsm')

            f_formula = create_xlsx(d / 'formula.xlsx', ['商品编码'], formula='B1')
            with self.assertRaisesRegex(ValueError, '公式单元格'):
                common.read_xlsx_headers(f_formula)

            f_merged = create_xlsx(d / 'merged.xlsx', ['商品编码', '订单号'], merged=True)
            with self.assertRaisesRegex(ValueError, '合并单元格'):
                common.read_xlsx_headers(f_merged)

            f_extra = create_xlsx(d / 'extra.xlsx', ['商品编码'], extra_row=(2, 1, 'data'))
            with self.assertRaisesRegex(ValueError, '第2行有表头以外内容'):
                common.read_xlsx_headers(f_extra)

            f_blank = create_xlsx(d / 'blank.xlsx', ['商品编码', None, '订单号'])
            with self.assertRaisesRegex(ValueError, '第2列为空'):
                common.read_xlsx_headers(f_blank)

            f_multi = create_xlsx(d / 'multi.xlsx', ['商品编码'], extra_sheet='Second')
            with self.assertRaisesRegex(ValueError, '多个页签'):
                common.read_xlsx_headers(f_multi)
            sheet2, headers2 = common.read_xlsx_headers(f_multi, sheet='Headers')
            self.assertEqual(sheet2, 'Headers')
            self.assertEqual(headers2, ['商品编码'])


class StandardDdlTests(unittest.TestCase):
    def test_v3_ddl_format_escaping_and_zero_constraints(self) -> None:
        meta = make_full_metadata()
        sql = standard_ddl.generate_ddl(
            ['完全不同', SPECIAL_HEADER, '商品编码', '1月金额'],
            'ods_demo',
            meta,
            schema='amila_integration',
            source='src_demo',
        )
        target = '"amila_integration"."ods_demo"'
        definition, comments = sql.split(');\n', 1)
        self.assertEqual(
            definition,
            f'''CREATE TABLE {target} (
  "id" BIGINT,
  "created_by" BIGINT,
  "create_at" TIMESTAMPTZ,
  "update_by" BIGINT,
  "update_at" TIMESTAMPTZ,
  "registered_name" TEXT,
  "special_field" TEXT,
  "product_code" TEXT,
  "month_amount_1" TEXT,
  "_raw_payload" TEXT
''',
        )
        self.assertIn("IS E'备注''路径\\\\字段';", comments)
        self.assertEqual(len(comments.splitlines()), 10)
        self.assertNotRegex(
            sql.upper(),
            r'\b(PRIMARY|KEY|INDEX|IDENTITY|UNIQUE|DEFAULT|TRIGGER|REFERENCES|CHECK|CONSTRAINT|NOT NULL)\b',
        )

    def test_reserved_numeric_and_unknown_blocked(self) -> None:
        for name in ('id', 'created_by', 'create_at', 'update_by', 'update_at', '_raw_payload'):
            meta = make_full_metadata(roots={**BASE_ROOTS, '标识': name})
            with self.subTest(reserved=name), self.assertRaisesRegex(ValueError, f'技术列冲突: {name}'):
                standard_ddl.generate_ddl(['商品编码', '标识'], 'ods_x', meta)

        meta_num = make_full_metadata(roots={**BASE_ROOTS, '123': 'allowed'})
        for hdr in ('123', 123, '１２３'):
            with self.subTest(numeric=hdr), self.assertRaisesRegex(ValueError, '纯数字'):
                standard_ddl.generate_ddl([hdr], 'ods_x', meta_num)

        with self.assertRaisesRegex(ValueError, '生成列名非法'):
            standard_ddl.generate_ddl(['甲乙'], 'ods_x', {'version': 'v', 'roots': {'甲': '1', '乙': '2'}, 'sources': []})

    def test_cli_blocks_without_writing_output_and_hints_scan(self) -> None:
        meta = make_full_metadata()
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            snap = common.export_metadata_snapshot(meta, d / 'meta.json')
            xlsx = create_xlsx(d / 'bad.xlsx', ['商品编码', '商品空差金额'])
            out_sql = d / 'should_not_exist.sql'

            run = subprocess.run(
                [
                    sys.executable,
                    str(TOOLKIT_DIR / 'standard_ddl.py'),
                    str(xlsx),
                    '--table',
                    'ods_bad',
                    '--schema',
                    'amila_integration',
                    '--metadata',
                    str(snap),
                    '--output',
                    str(out_sql),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(run.returncode, 2)
            self.assertEqual(run.stdout, '')
            self.assertFalse(out_sql.exists())
            self.assertIn('第 2 列', run.stderr)
            self.assertIn('unknown_terms_scan.py', run.stderr)


    def test_skill_root_dotenv_relocation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            skill_root = Path(td) / 'relocated-skill'
            scripts = skill_root / 'scripts'
            scripts.mkdir(parents=True)
            (scripts / 'common.py').write_text((TOOLKIT_DIR / 'common.py').read_text(encoding='utf-8'), encoding='utf-8')
            (skill_root / '.env').write_text('PGDATABASE=moved_skill_db\n', encoding='utf-8')
            code = 'import sys; sys.path.insert(0, sys.argv[1]); import common; print(common.load_env_config(include_os_env=False)["PGDATABASE"])'
            run = subprocess.run([sys.executable, '-c', code, str(scripts)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(run.stdout.strip(), 'moved_skill_db')


if __name__ == '__main__':
    unittest.main()
