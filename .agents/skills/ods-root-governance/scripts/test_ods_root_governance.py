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

import baidu_suggest
import common
import unknown_terms_publish
import unknown_terms_scan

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


class BaiduSuggestTests(unittest.TestCase):
    def test_normalize_english_fragment(self) -> None:
        self.assertEqual(baidu_suggest.normalize_english_fragment('Actual Paid Amount'), 'actual_paid_amount')
        self.assertEqual(baidu_suggest.normalize_english_fragment('  Order-No. (SKU)! '), 'order_no_sku')
        self.assertEqual(baidu_suggest.normalize_english_fragment(''), '')
        self.assertEqual(baidu_suggest.normalize_english_fragment('a' * 64), '')

    def test_disabled_and_missing_credentials_degrade_gracefully(self) -> None:
        sug, warns = baidu_suggest.suggest_terms(['空差'], enabled=False)
        self.assertEqual(sug, {'空差': ''})
        self.assertEqual(warns, [])

        sug2, warns2 = baidu_suggest.suggest_terms(['空差'], enabled=True, env_config={})
        self.assertEqual(sug2, {'空差': ''})
        self.assertEqual(len(warns2), 1)
        self.assertIn('平滑降级', warns2[0])

    def test_mock_api_and_sqlite_cache_reuse(self) -> None:
        calls: list[bytes] = []

        def fake_request(req: object, *, timeout: int) -> _FakeHttpResponse:
            calls.append(getattr(req, 'data', b''))
            payload = json.dumps({
                'from': 'zh',
                'to': 'en',
                'trans_result': [{'src': '空差', 'dst': 'Fabric Variance'}],
            }).encode('utf-8')
            return _FakeHttpResponse(payload, status=200)

        with tempfile.TemporaryDirectory() as td:
            cache_file = Path(td) / 'baidu_cache.sqlite3'
            env = {
                'BAIDU_TRANSLATION_APP_ID': 'mock_app_id',
                'BAIDU_TRANSLATION_SECRET': 'mock_secret_xyz',
                'BAIDU_TRANSLATION_CACHE_PATH': str(cache_file),
            }
            now = [100.0]

            def clock() -> float:
                now[0] += 2.0
                return now[0]

            sug1, warns1 = baidu_suggest.suggest_terms(
                ['空差'],
                enabled=True,
                env_config=env,
                request=fake_request,
                clock=clock,
                sleeper=lambda _: None,
            )
            self.assertEqual(sug1, {'空差': 'fabric_variance'})
            self.assertEqual(warns1, [])
            self.assertEqual(len(calls), 1)
            self.assertTrue(cache_file.is_file())

            # 第二次直接命中 sqlite 缓存，不再发 HTTP 请求
            sug2, warns2 = baidu_suggest.suggest_terms(
                ['空差'],
                enabled=True,
                env_config=env,
                request=fake_request,
                clock=clock,
                sleeper=lambda _: None,
            )
            self.assertEqual(sug2, {'空差': 'fabric_variance'})
            self.assertEqual(warns2, [])
            self.assertEqual(len(calls), 1)

    def test_api_errors_degrade_without_leaking_secrets(self) -> None:
        secret = 'very_secret_baidu_key_777'
        app_id = 'app_id_888'

        def boom_request(req: object, *, timeout: int) -> _FakeHttpResponse:
            raise RuntimeError(f'network failed for {app_id} / {secret}')

        with tempfile.TemporaryDirectory() as td:
            env = {
                'BAIDU_TRANSLATION_APP_ID': app_id,
                'BAIDU_TRANSLATION_SECRET': secret,
                'BAIDU_TRANSLATION_CACHE_PATH': str(Path(td) / 'c.sqlite3'),
            }
            sug, warns = baidu_suggest.suggest_terms(
                ['空差'],
                enabled=True,
                env_config=env,
                request=boom_request,
                clock=lambda: 100.0,
                sleeper=lambda _: None,
            )
            self.assertEqual(sug, {'空差': ''})
            self.assertEqual(len(warns), 1)
            self.assertNotIn(secret, warns[0])
            self.assertNotIn(app_id, warns[0])


class ScanAndPublishWorkflowTests(unittest.TestCase):
    def test_scan_classifies_all_issue_types_and_deduplicates_unknowns(self) -> None:
        meta = make_full_metadata(roots={**BASE_ROOTS, '商品编码': 'sku', '系统标识': 'id'})
        batches = [
            ('file1.xlsx!Headers', ['商品空差金额', '订单空差数量', '商品编码', '系统标识', '订单号', '订单号', '999']),
        ]
        rows, stats, warns = unknown_terms_scan.scan_header_batches(batches, meta, translate=False)
        self.assertEqual(warns, [])
        self.assertEqual(stats['unknown_terms'], 1)
        self.assertEqual(stats['ambiguous_splits'], 1)

        by_type = {}
        for r in rows:
            by_type.setdefault(r['issue_type'], []).append(r)

        # 空差在两列出现，合并为 1 条 unknown_term 并记录两处位置
        self.assertEqual(len(by_type['unknown_term']), 1)
        unk = by_type['unknown_term'][0]
        self.assertEqual(unk['term'], '空差')
        self.assertIn('第1列(商品空差金额)', unk['source_locations'])
        self.assertIn('第2列(订单空差数量)', unk['source_locations'])
        self.assertEqual(unk['action'], 'add_root')
        self.assertEqual(unk['english_fragment'], '')

        # 切分歧义列出全部方案
        amb = by_type['ambiguous_split'][0]
        self.assertEqual(amb['term'], '商品编码')
        self.assertIn('商品+编码', amb['matched_context'])
        self.assertIn('商品编码', amb['matched_context'])
        self.assertEqual(amb['action'], 'review_ambiguity')

        # 其余分类均归 manual_review
        self.assertEqual(by_type['reserved_conflict'][0]['action'], 'manual_review')
        self.assertEqual(by_type['duplicate_column'][0]['action'], 'manual_review')
        self.assertEqual(by_type['numeric_header'][0]['action'], 'manual_review')

    def test_scan_zero_issues_and_translate_degrade_cli(self) -> None:
        meta = make_full_metadata()
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            snap = common.export_metadata_snapshot(meta, d / 'meta.json')
            ok_xlsx = create_xlsx(d / 'ok.xlsx', ['商品编码', '订单金额'])
            out_csv = d / 'empty.csv'

            run = subprocess.run(
                [
                    sys.executable,
                    str(TOOLKIT_DIR / 'unknown_terms_scan.py'),
                    str(ok_xlsx),
                    '--metadata',
                    str(snap),
                    '--output',
                    str(out_csv),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn('0 个未决项', run.stderr)
            self.assertTrue(out_csv.is_file())

            # --translate 无密钥平滑降级，不阻断
            bad_env = {k: v for k, v in os.environ.items() if not k.startswith('BAIDU_TRANSLATION_')}
            run2 = subprocess.run(
                [
                    sys.executable,
                    str(TOOLKIT_DIR / 'unknown_terms_scan.py'),
                    '--header',
                    '商品空差金额',
                    '--metadata',
                    str(snap),
                    '--translate',
                ],
                capture_output=True,
                text=True,
                env=bad_env,
            )
            self.assertEqual(run2.returncode, 0, run2.stderr)
            self.assertIn('平滑降级', run2.stderr)
            parsed = list(csv.DictReader(io.StringIO(run2.stdout)))
            self.assertEqual(len(parsed), 1)
            self.assertEqual(parsed[0]['term'], '空差')
            self.assertEqual(parsed[0]['suggested_english'], '')

    def test_publish_validations_and_ambiguity_guards(self) -> None:
        meta = make_full_metadata()
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            snap = common.export_metadata_snapshot(meta, d / 'meta.json')
            slim = d / 'slim.json'
            slim.write_text(json.dumps({'version': 'v1', 'roots': BASE_ROOTS, 'sources': []}), encoding='utf-8')

            # 1. 精简版 JSON 缺少完整 model 应明确报错
            run_slim = subprocess.run(
                [
                    sys.executable,
                    str(TOOLKIT_DIR / 'unknown_terms_publish.py'),
                    '--add',
                    '空差=fabric_variance',
                    '--new-version',
                    'woar8-v2',
                    '--metadata',
                    str(slim),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(run_slim.returncode, 2)
            self.assertIn('完整的 pilot_meta.releases.model', run_slim.stderr)

            # 2. CSV 中 action=add_root 但 english_fragment 为空应阻断
            missing_csv = d / 'missing_eng.csv'
            missing_csv.write_text(
                'issue_type,term,source_locations,matched_context,suggested_english,english_fragment,action,notes\n'
                'unknown_term,空差,loc,ctx,,,add_root,\n',
                encoding='utf-8-sig',
            )
            run_miss = subprocess.run(
                [
                    sys.executable,
                    str(TOOLKIT_DIR / 'unknown_terms_publish.py'),
                    '--input-csv',
                    str(missing_csv),
                    '--new-version',
                    'woar8-v2',
                    '--metadata',
                    str(snap),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(run_miss.returncode, 2)
            self.assertIn('english_fragment 为空', run_miss.stderr)

            # 3. 可组合词默认阻断，--allow-composable 放行
            run_comp = subprocess.run(
                [
                    sys.executable,
                    str(TOOLKIT_DIR / 'unknown_terms_publish.py'),
                    '--add',
                    '商品编码=sku',
                    '--new-version',
                    'woar8-v2',
                    '--metadata',
                    str(snap),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(run_comp.returncode, 2)
            self.assertIn('防歧义校验未通过', run_comp.stderr)
            self.assertIn('商品+编码', run_comp.stderr)

            run_allow = subprocess.run(
                [
                    sys.executable,
                    str(TOOLKIT_DIR / 'unknown_terms_publish.py'),
                    '--add',
                    '商品编码=sku',
                    '--new-version',
                    'woar8-v2',
                    '--metadata',
                    str(snap),
                    '--allow-composable',
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(run_allow.returncode, 0, run_allow.stderr)
            self.assertIn('已启用 --allow-composable', run_allow.stderr)

            # 4. 保留技术列、冲突已有词、同词同英文无新增均被正确拦截
            for bad_add, expected_err in [
                ('系统号=id', '保留技术列冲突'),
                ('系统载荷=_raw_payload', '保留技术列冲突'),
                ('商品=item', '与现有词典冲突'),
                ('商品=product', '没有可发布的新增词根'),
                ('坏英文=Bad_Case', '英文片段非法'),
            ]:
                with self.subTest(bad_add=bad_add):
                    r = subprocess.run(
                        [
                            sys.executable,
                            str(TOOLKIT_DIR / 'unknown_terms_publish.py'),
                            '--add',
                            bad_add,
                            '--new-version',
                            'woar8-v2',
                            '--metadata',
                            str(snap),
                        ],
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(r.returncode, 2)
                    self.assertIn(expected_err, r.stderr)

            # 5. 回归检测：新词根使既有词根或 model['tables'] 已有唯一切分表头产生新歧义时应阻断
            meta_existing = make_full_metadata(roots={**BASE_ROOTS, '单据编号': 'doc_no'})
            snap_existing = common.export_metadata_snapshot(meta_existing, d / 'existing.json')
            r_exist = subprocess.run(
                [
                    sys.executable,
                    str(TOOLKIT_DIR / 'unknown_terms_publish.py'),
                    '--add',
                    '单据=doc',
                    '--add',
                    '编号=code_no',
                    '--new-version',
                    'woar8-v2',
                    '--metadata',
                    str(snap_existing),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_exist.returncode, 2)
            self.assertIn('使既有词根', r_exist.stderr)

            # model['tables'] 中有 '订单金额'（目前唯一切分为 订单+金额），加入 '订' + '单金额' 会造成回归歧义
            r_reg = subprocess.run(
                [
                    sys.executable,
                    str(TOOLKIT_DIR / 'unknown_terms_publish.py'),
                    '--add',
                    '订=ord',
                    '--add',
                    '单金额=single_amount',
                    '--new-version',
                    'woar8-v2',
                    '--metadata',
                    str(snap),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_reg.returncode, 2)
            self.assertIn('回归冲突', r_reg.stderr)
            self.assertIn('订单金额', r_reg.stderr)

    def test_full_end_to_end_closed_loop(self) -> None:
        meta = make_full_metadata()
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            snap_v1 = common.export_metadata_snapshot(meta, d / 'v1.json')
            xlsx = create_xlsx(d / 'new_table.xlsx', ['商品编码', '商品空差金额', '报次数量'])

            # Step 1: 第一套标准生成 -> 阻断
            r1 = subprocess.run(
                [
                    sys.executable,
                    str(TOOLKIT_DIR / 'standard_ddl.py'),
                    str(xlsx),
                    '--table',
                    'ods_new_demo',
                    '--schema',
                    'amila_integration',
                    '--metadata',
                    str(snap_v1),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(r1.returncode, 2)
            self.assertEqual(r1.stdout, '')

            # Step 2: 第二套分支 A 扫描 -> 导出 UTF-8 BOM CSV
            scan_csv = d / 'scan.csv'
            r2 = subprocess.run(
                [
                    sys.executable,
                    str(TOOLKIT_DIR / 'unknown_terms_scan.py'),
                    str(xlsx),
                    '--metadata',
                    str(snap_v1),
                    '--output',
                    str(scan_csv),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(r2.returncode, 0, r2.stderr)
            self.assertTrue(scan_csv.read_bytes().startswith(b'\xef\xbb\xbf'))

            # 人工补全 english_fragment，并额外追加一条 ignore 行验证跳过统计
            with scan_csv.open('r', encoding='utf-8-sig', newline='') as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual([r['term'] for r in rows], ['空差', '报次'])
            fill_map = {'空差': 'fabric_variance', '报次': 'scrap'}
            for r in rows:
                r['english_fragment'] = fill_map[r['term']]
            rows.append({
                'issue_type': 'manual_note',
                'term': '忽略项',
                'source_locations': '',
                'matched_context': '',
                'suggested_english': '',
                'english_fragment': '',
                'action': 'ignore',
                'notes': '跳过测试',
            })
            with scan_csv.open('w', encoding='utf-8-sig', newline='') as fh:
                writer = csv.DictWriter(fh, fieldnames=list(unknown_terms_scan.CSV_COLUMNS))
                writer.writeheader()
                writer.writerows(rows)

            # Step 3: 第二套分支 B 生成发布 SQL + 合并快照 + 试跑验表
            pub_sql = d / 'publish_v2.sql'
            snap_v2 = d / 'v2.json'
            r3 = subprocess.run(
                [
                    sys.executable,
                    str(TOOLKIT_DIR / 'unknown_terms_publish.py'),
                    '--input-csv',
                    str(scan_csv),
                    '--new-version',
                    'woar8-test-v2',
                    '--metadata',
                    str(snap_v1),
                    '--verify-xlsx',
                    str(xlsx),
                    '--verify-table',
                    'ods_new_demo',
                    '--sql-out',
                    str(pub_sql),
                    '--snapshot-out',
                    str(snap_v2),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(r3.returncode, 0, r3.stderr)
            self.assertIn('试跑验表通过', r3.stderr)
            self.assertIn('ignore=1', r3.stderr)

            # 核查发布 SQL 关键内容
            sql_text = pub_sql.read_text(encoding='utf-8')
            self.assertIn('BEGIN;', sql_text)
            self.assertIn('DO $$', sql_text)
            self.assertIn('INSERT INTO pilot_meta.releases (version, digest, model)', sql_text)
            self.assertIn("WHERE r.version = 'woar8-test-v2'::text;", sql_text)
            self.assertIn("('12'::text,'twelve'::text)", sql_text)
            self.assertIn('COMMIT;', sql_text)
            self.assertIn("-- WHERE r.version = 'woar8-test-v1'::text;", sql_text)

            # 核查新快照无损继承完整模型字段且摘要匹配
            v2_meta = common.load_metadata_from_file(snap_v2)
            self.assertEqual(v2_meta['version'], 'woar8-test-v2')
            self.assertEqual(v2_meta['model']['parent'], 'woar8-test-v1')
            self.assertEqual(v2_meta['model']['types'], meta['model']['types'])
            self.assertEqual(v2_meta['model']['standards'], meta['model']['standards'])
            self.assertEqual(v2_meta['model']['tables'], meta['model']['tables'])
            self.assertEqual(v2_meta['roots']['空差'], 'fabric_variance')
            self.assertEqual(v2_meta['roots']['报次'], 'scrap')
            self.assertIn(v2_meta['digest'], sql_text)

            # Step 4: 用新快照在 common.build_ddl 中生成完整 v3 DDL（不依赖外部技能目录）
            _, v2_headers = common.read_xlsx_headers(xlsx)
            ddl = common.build_ddl(v2_headers, 'ods_new_demo', v2_meta, schema='amila_integration')
            self.assertIn('"product_code" TEXT', ddl)
            self.assertIn('"product_fabric_variance_amount" TEXT', ddl)
            self.assertIn('"scrap_qty" TEXT', ddl)
            self.assertIn('"_raw_payload" TEXT', ddl)
            self.assertIn("IS E'商品空差金额';", ddl)


if __name__ == '__main__':
    unittest.main()
