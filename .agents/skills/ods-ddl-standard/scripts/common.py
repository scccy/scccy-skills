"""共用词典配置、只读数据库加载、.xlsx 严格表头校验、DP 切词引擎与 DDL 构建模块。"""
from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import dataclass, field
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import sys
from typing import Any

TOOLKIT_ROOT = Path(__file__).resolve().parent
SKILL_ROOT = TOOLKIT_ROOT.parent
DEFAULT_ENV_PATH = SKILL_ROOT / '.env'
FALLBACK_ENV_PATH = TOOLKIT_ROOT / '.env'

AUDIT_COLUMNS: tuple[tuple[str, str, str], ...] = (
    ('id', 'BIGINT', '原始行标识'),
    ('created_by', 'BIGINT', '创建人标识'),
    ('create_at', 'TIMESTAMPTZ', '创建时间'),
    ('update_by', 'BIGINT', '更新人标识'),
    ('update_at', 'TIMESTAMPTZ', '更新时间'),
)
PAYLOAD_COLUMN: tuple[str, str, str] = ('_raw_payload', 'TEXT', 'Excel 原始行载荷')
RESERVED: frozenset[str] = frozenset(name for name, _, _ in (*AUDIT_COLUMNS, PAYLOAD_COLUMN))

IDENT = re.compile(r'^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$')
FRAGMENT_RE = re.compile(r'^[a-z0-9]+(?:_[a-z0-9]+)*$')
VERSION_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$')

NUMBER_SPELLING: tuple[tuple[str, str], ...] = (
    ('1', 'one'), ('2', 'two'), ('3', 'three'), ('4', 'four'),
    ('5', 'five'), ('6', 'six'), ('7', 'seven'), ('8', 'eight'),
    ('9', 'nine'), ('10', 'ten'), ('11', 'eleven'), ('12', 'twelve'),
)

DISALLOWED_PG_KEYS: tuple[str, ...] = ('PGSERVICE', 'PGSERVICEFILE', 'PGHOSTADDR')
REQUIRED_PG_KEYS: tuple[str, ...] = ('PGHOST', 'PGPORT', 'PGDATABASE', 'PGUSER')
BAIDU_ENV_KEYS: tuple[str, ...] = (
    'BAIDU_TRANSLATION_APP_ID',
    'BAIDU_TRANSLATION_SECRET',
    'BAIDU_TRANSLATION_APP_SECRET',
    'BAIDU_TRANSLATION_CACHE_PATH',
)


@dataclass
class ColumnAnalysis:
    position: int
    raw_header: Any
    status: str  # ok | unknown_term | ambiguous_split | reserved_conflict | duplicate_column | numeric_header | invalid_identifier | source_conflict | invalid_header
    column_name: str = ''
    via: str = ''  # source | roots
    tokens: list[str] = field(default_factory=list)
    reason: str = ''
    unknown_terms: list[str] = field(default_factory=list)
    matched_terms: list[str] = field(default_factory=list)
    segments: list[tuple[str, str]] = field(default_factory=list)
    candidate_paths: list[list[str]] = field(default_factory=list)
    paths_truncated: bool = False
    duplicate_first_pos: int | None = None


def qi(name: str) -> str:
    """安全引用 PostgreSQL 标识符并校验 63 字节 UTF-8 上限。"""
    if not isinstance(name, str) or not name or '\x00' in name or len(name.encode('utf-8')) > 63:
        raise ValueError(f'标识符为空、含 NUL 或超过 PostgreSQL 63 字节: {name!r}')
    return '"' + name.replace('"', '""') + '"'


def lit(text: str) -> str:
    """生成 PostgreSQL 转义字符串字面量 E'...'。"""
    if not isinstance(text, str) or '\x00' in text:
        raise ValueError('字符串字面量非法或包含 NUL')
    return "E'" + text.replace('\\', '\\\\').replace("'", "''") + "'"


def sql_str(text: str) -> str:
    """生成标准 PostgreSQL 单引号字符串字面量 '...'。"""
    if not isinstance(text, str) or '\x00' in text:
        raise ValueError('SQL 字符串非法或包含 NUL')
    return "'" + text.replace("'", "''") + "'"


def dollar_quote(text: str, base_tag: str = 'ods_model') -> str:
    """生成不会与正文冲突的 PostgreSQL dollar-quoted 字符串。"""
    if not isinstance(text, str) or '\x00' in text:
        raise ValueError('SQL 文本非法或包含 NUL')
    tag = f'${base_tag}$'
    counter = 1
    while tag in text:
        tag = f'${base_tag}_{counter}$'
        counter += 1
    return f'{tag}{text}{tag}'


def canonical_json(model: dict[str, Any]) -> str:
    """按 tools/ods_pilot/db.py 规范生成确定性紧凑 JSON。"""
    return json.dumps(model, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def canonical_digest(model: dict[str, Any]) -> str:
    """按 tools/ods_pilot/db.py 规范计算模型 canonical SHA-256 摘要。"""
    return hashlib.sha256(canonical_json(model).encode('utf-8')).hexdigest()


def extract_sources_from_model(model: dict[str, Any]) -> list[dict[str, Any]]:
    """从完整的 releases.model 中提取 sources 列表，兼容第一套与旧版 excel_ods_ddl。"""
    tables = model.get('tables', [])
    if not isinstance(tables, list):
        return []
    sources: list[dict[str, Any]] = []
    for item in tables:
        if isinstance(item, dict) and item.get('source_id'):
            sources.append({
                'id': item.get('source_id'),
                'table': item.get('en'),
                'schema': item.get('schema'),
                'mappings': item.get('mappings', []),
            })
    return sources


def load_dotenv_file(env_file: str | Path | None = None) -> dict[str, str]:
    """仅读取指定 --env-file 或工具包根目录 .env（不读取 os.environ）。"""
    from dotenv import dotenv_values

    if env_file:
        path = Path(env_file).expanduser()
        if not path.is_file():
            raise ValueError(f'配置文件不存在: {path}')
    elif DEFAULT_ENV_PATH.is_file():
        path = DEFAULT_ENV_PATH
    elif FALLBACK_ENV_PATH.is_file():
        path = FALLBACK_ENV_PATH
    else:
        return {}
    raw = dotenv_values(path, interpolate=False)
    result: dict[str, str] = {}
    for key, value in raw.items():
        if value is None:
            continue
        if key.startswith('PG') or key in BAIDU_ENV_KEYS:
            result[key] = value
    return result


def load_env_config(env_file: str | Path | None = None, *, include_os_env: bool = True) -> dict[str, str]:
    """统一加载 .env 与进程环境变量（进程环境变量优先）。"""
    config = load_dotenv_file(env_file)
    if include_os_env:
        for key, value in os.environ.items():
            if key.startswith('PG') or key in BAIDU_ENV_KEYS:
                config[key] = value
    return config


def build_readonly_pg_kwargs(config: dict[str, str]) -> dict[str, Any]:
    """校验并构造强制只读的 PostgreSQL 连接参数（允许本机与远程主机）。"""
    missing = [key for key in REQUIRED_PG_KEYS if not config.get(key) or not config[key].strip()]
    if missing:
        raise ValueError('PostgreSQL 配置缺少或为空: ' + ', '.join(missing))

    if any(config.get(key) for key in DISALLOWED_PG_KEYS):
        raise ValueError('拒绝 PGSERVICE、PGSERVICEFILE 或 PGHOSTADDR 覆盖')

    host = config['PGHOST'].strip()
    if ',' in host or any(ch.isspace() or ord(ch) < 32 for ch in host):
        raise ValueError('PGHOST 不允许包含逗号、空白或控制字符')

    try:
        port = int(config['PGPORT'].strip())
    except ValueError:
        raise ValueError('PGPORT 必须是整数') from None
    if not 1 <= port <= 65535:
        raise ValueError('PGPORT 必须在 1 至 65535')

    dbname = config['PGDATABASE'].strip()
    user = config['PGUSER'].strip()
    if any(ord(ch) < 32 for ch in dbname + user):
        raise ValueError('PGDATABASE 或 PGUSER 包含非法控制字符')

    kwargs: dict[str, Any] = {
        'host': host,
        'port': port,
        'dbname': dbname,
        'user': user,
        'connect_timeout': 10,
        'application_name': 'ods_ddl_toolkit_readonly',
        'options': '-c default_transaction_read_only=on -c search_path=pg_catalog',
    }
    if config.get('PGPASSFILE') and config['PGPASSFILE'].strip():
        kwargs['passfile'] = str(Path(config['PGPASSFILE'].strip()).expanduser())
    if config.get('PGPASSWORD'):
        kwargs['password'] = config['PGPASSWORD']
    if config.get('PGSSLMODE') and config['PGSSLMODE'].strip():
        kwargs['sslmode'] = config['PGSSLMODE'].strip()
    return kwargs


def _validate_roots_map(roots: Any) -> dict[str, str]:
    if not isinstance(roots, dict) or not roots:
        raise ValueError('词典词根集合为空或格式非法')
    validated: dict[str, str] = {}
    for term, fragment in roots.items():
        if (
            not isinstance(term, str)
            or not term
            or term.strip() != term
            or '\x00' in term
            or not isinstance(fragment, str)
            or not FRAGMENT_RE.fullmatch(fragment)
        ):
            raise ValueError(f'词根记录无效: {term!r} -> {fragment!r}')
        validated[term] = fragment
    return validated


def load_metadata_from_db(env_file: str | Path | None = None) -> dict[str, Any]:
    """只读连接 PostgreSQL（仅访问 woar8_current_roots 与 releases）加载完整词典元数据。"""
    import psycopg

    config = load_env_config(env_file, include_os_env=True)
    kwargs = build_readonly_pg_kwargs(config)
    try:
        connection = psycopg.connect(**kwargs)
    except Exception as exc:
        raise ValueError(f'只读词典数据库连接失败 ({type(exc).__name__})') from None

    try:
        with connection as conn:
            conn.execute('SET TRANSACTION READ ONLY')
            root_rows = conn.execute(
                'SELECT version, term, fragment, english '
                'FROM pilot_meta.woar8_current_roots '
                'ORDER BY term'
            ).fetchall()
            versions = {row[0] for row in root_rows if row[0]}
            if len(versions) != 1 or len(root_rows) != len([row for row in root_rows if row[0]]):
                raise ValueError('当前词根视图版本为空或有歧义')
            version = versions.pop()

            release_row = conn.execute(
                'SELECT digest, model FROM pilot_meta.releases WHERE version = %s',
                (version,),
            ).fetchone()
            if not release_row:
                raise ValueError(f'当前词根版本未关联发布模型: {version}')
            stored_digest, model = release_row
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f'只读词典查询失败 ({type(exc).__name__})') from None

    if not isinstance(model, dict):
        raise ValueError('发布模型格式无效（非 JSON 对象）')
    if model.get('version') != version:
        raise ValueError(f'发布模型 version 字段不匹配: {model.get("version")!r} != {version!r}')
    if not isinstance(stored_digest, str) or not hmac.compare_digest(canonical_digest(model), stored_digest):
        raise ValueError('发布模型 SHA-256 摘要校验失败')

    roots: dict[str, str] = {}
    for _, term, fragment, english in root_rows:
        if (
            not isinstance(term, str)
            or not term
            or term.strip() != term
            or '\x00' in term
            or term in roots
            or not isinstance(fragment, str)
            or not FRAGMENT_RE.fullmatch(fragment)
            or not isinstance(english, str)
            or not FRAGMENT_RE.fullmatch(english)
        ):
            raise ValueError(f'当前词根记录无效或重复: {term!r}')
        roots[term] = fragment
    if not roots:
        raise ValueError('当前词典无词根')
    if roots != model.get('roots', {}):
        raise ValueError('当前词根视图与关联发布模型不一致')

    return {
        'version': version,
        'digest': stored_digest,
        'roots': roots,
        'sources': extract_sources_from_model(model),
        'model': model,
        'source_kind': 'database',
    }


def load_metadata_from_file(path: str | Path) -> dict[str, Any]:
    """加载离线词典 JSON，兼容完整模型快照、原始 releases.model 及旧版精简 roots/sources JSON。"""
    file_path = Path(path).expanduser()
    if not file_path.is_file():
        raise ValueError(f'离线词典文件不存在: {file_path}')
    try:
        raw = json.loads(file_path.read_text(encoding='utf-8'))
    except Exception as exc:
        raise ValueError(f'离线词典 JSON 解析失败 ({type(exc).__name__}): {file_path}') from None

    if not isinstance(raw, dict):
        raise ValueError('离线词典 JSON 顶层必须是对象')

    # 形态 1：本工具包导出的完整快照（含 model 字段）
    if isinstance(raw.get('model'), dict):
        model = raw['model']
        version = raw.get('version') or model.get('version')
        if not version or model.get('version') != version:
            raise ValueError('离线快照 version 与 model.version 不一致')
        roots = _validate_roots_map(raw.get('roots') if 'roots' in raw else model.get('roots'))
        if roots != model.get('roots', {}):
            raise ValueError('离线快照 roots 与 model.roots 不一致')
        calc_digest = canonical_digest(model)
        stored_digest = raw.get('digest')
        if stored_digest is not None:
            if not isinstance(stored_digest, str) or not hmac.compare_digest(calc_digest, stored_digest):
                raise ValueError('离线快照 SHA-256 摘要校验失败')
        sources = raw.get('sources') if isinstance(raw.get('sources'), list) else extract_sources_from_model(model)
        return {
            'version': version,
            'digest': calc_digest,
            'roots': roots,
            'sources': sources,
            'model': model,
            'source_kind': 'snapshot_full',
        }

    # 形态 2：原始 releases.model JSON（顶层含 tables / types / standards 等，无外层 model 包装）
    if 'tables' in raw and 'roots' in raw and 'version' in raw:
        model = raw
        roots = _validate_roots_map(model['roots'])
        return {
            'version': str(model['version']),
            'digest': canonical_digest(model),
            'roots': roots,
            'sources': extract_sources_from_model(model),
            'model': model,
            'source_kind': 'snapshot_raw_model',
        }

    # 形态 3：精简版离线 JSON（仅有 version / roots / sources，如旧版 excel-ods-ddl 格式）
    if 'roots' in raw:
        roots = _validate_roots_map(raw['roots'])
        sources = raw.get('sources', [])
        if not isinstance(sources, list):
            raise ValueError('离线词典 sources 字段必须是数组')
        return {
            'version': str(raw.get('version') or 'offline-unknown'),
            'digest': None,
            'roots': roots,
            'sources': sources,
            'model': None,
            'source_kind': 'snapshot_slim',
        }

    raise ValueError('离线词典 JSON 缺少必要的 roots 或 model 字段')


def load_metadata(
    *,
    metadata_path: str | Path | None = None,
    env_file: str | Path | None = None,
) -> dict[str, Any]:
    """统一元数据加载入口：优先 --metadata 离线快照，否则只读连接数据库。"""
    if metadata_path:
        return load_metadata_from_file(metadata_path)
    return load_metadata_from_db(env_file)


def export_metadata_snapshot(metadata: dict[str, Any], output_path: str | Path) -> Path:
    """导出离线词典 JSON 快照（同时兼容 standard_ddl / unknown_terms_* 与旧版 excel_ods_ddl）。"""
    out = Path(output_path).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = {
        'version': metadata.get('version', 'offline-unknown'),
        'roots': metadata['roots'],
        'sources': metadata.get('sources', []),
    }
    if isinstance(metadata.get('model'), dict):
        payload['digest'] = metadata.get('digest') or canonical_digest(metadata['model'])
        payload['model'] = metadata['model']
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return out


def read_xlsx_headers(
    xlsx_path: str | Path,
    *,
    sheet: str | None = None,
    header_row: int = 1,
) -> tuple[str, list[Any]]:
    """严格读取仅表头 .xlsx 工作簿（拒绝非 .xlsx、合并单元格、公式、表头外数据、空表头列）。"""
    path = Path(xlsx_path)
    if path.suffix.lower() != '.xlsx':
        raise ValueError(f'仅支持 .xlsx 工作簿: {path.name}')
    if header_row < 1:
        raise ValueError('--header-row 必须大于 0')
    if not path.is_file():
        raise ValueError(f'工作簿文件不存在: {path}')

    from openpyxl import load_workbook

    wb = load_workbook(path, read_only=False, data_only=False, keep_links=False)
    try:
        if sheet:
            if sheet not in wb.sheetnames:
                raise ValueError(f'指定页签不存在: {sheet!r}（可用页签：{", ".join(wb.sheetnames)}）')
            ws = wb[sheet]
        elif len(wb.sheetnames) == 1:
            ws = wb[wb.sheetnames[0]]
        else:
            raise ValueError(f'工作簿含多个页签，请指定 --sheet（可用页签：{", ".join(wb.sheetnames)}）')

        if ws.merged_cells.ranges:
            raise ValueError(f'页签存在合并单元格: {next(iter(ws.merged_cells.ranges))}')

        for row in ws.iter_rows():
            for cell in row:
                if cell.data_type == 'f' or (isinstance(cell.value, str) and cell.value.startswith('=')):
                    raise ValueError(f'发现公式单元格 {ws.title}!{cell.coordinate}，拒绝处理')
                if cell.row != header_row and cell.value is not None:
                    raise ValueError(f'{ws.title}!第{cell.row}行有表头以外内容；仅支持仅表头工作簿')

        if ws.max_column < 1:
            raise ValueError(f'{ws.title}!第{header_row}行为空')

        raw_row = [ws.cell(header_row, col).value for col in range(1, ws.max_column + 1)]
        if not raw_row or all(val is None for val in raw_row):
            raise ValueError(f'{ws.title}!第{header_row}行为空')

        headers: list[Any] = []
        for col, value in enumerate(raw_row, 1):
            if value is None or (isinstance(value, str) and not value.strip()):
                raise ValueError(f'{ws.title}!{header_row}行第{col}列为空')
            headers.append(value)
        return ws.title, headers
    finally:
        wb.close()


def _index_roots_by_first_char(roots: dict[str, str]) -> dict[str, list[str]]:
    by_first: dict[str, list[str]] = defaultdict(list)
    for word in roots:
        if word:
            by_first[word[0]].append(word)
    for words in by_first.values():
        words.sort(key=len, reverse=True)
    return by_first


def find_all_segmentations(
    header: str,
    roots: dict[str, str],
    *,
    max_paths: int = 5,
    _by_first: dict[str, list[str]] | None = None,
) -> tuple[list[list[str]], bool]:
    """DP 全覆盖切词：返回最多 max_paths 条合法切分路径以及是否被截断。"""
    if not isinstance(header, str) or not header.strip() or header != header.strip() or '\x00' in header:
        raise ValueError('表头空白、首尾含空格或含 NUL')
    if max_paths < 1:
        raise ValueError('max_paths 必须大于等于 1')

    n = len(header)
    by_first = _by_first if _by_first is not None else _index_roots_by_first_char(roots)

    # 后向 DP 统计从位置 i 到末尾的切分方案数（上限 max_paths + 1，防组合爆炸）
    cap = max_paths + 1
    ways = [0] * (n + 1)
    ways[n] = 1
    edges: list[list[str]] = [[] for _ in range(n)]
    for i in range(n - 1, -1, -1):
        candidates = by_first.get(header[i], ())
        total = 0
        valid_words: list[str] = []
        for word in candidates:
            end = i + len(word)
            if end <= n and ways[end] and header.startswith(word, i):
                valid_words.append(word)
                total = min(cap, total + ways[end])
        ways[i] = total
        edges[i] = valid_words

    if ways[0] == 0:
        return [], False

    paths: list[list[str]] = []

    def dfs(pos: int, current: list[str]) -> None:
        if len(paths) >= max_paths:
            return
        if pos == n:
            paths.append(list(current))
            return
        for word in edges[pos]:
            current.append(word)
            dfs(pos + len(word), current)
            current.pop()
            if len(paths) >= max_paths:
                return

    dfs(0, [])
    return paths, ways[0] > max_paths


def split_header(header: str, roots: dict[str, str], *, _by_first: dict[str, list[str]] | None = None) -> list[str]:
    """唯一全覆盖切词；未知词根或存在切分歧义时抛出 ValueError。"""
    paths, _ = find_all_segmentations(header, roots, max_paths=2, _by_first=_by_first)
    if not paths:
        raise ValueError('未知词根')
    if len(paths) > 1:
        raise ValueError('词根切分歧义')
    return paths[0]


def decompose_unknown_header(
    header: str,
    roots: dict[str, str],
    *,
    _by_first: dict[str, list[str]] | None = None,
) -> dict[str, Any]:
    """最小未知残片 DP 拆解：尽可能命中已知词根，精准标出连续缺失的未知片段。

    代价按字典序最小化：(未知字符总数, 未知片段数, 已知词根段数)。
    """
    n = len(header)
    by_first = _by_first if _by_first is not None else _index_roots_by_first_char(roots)
    inf = (10**9, 10**9, 10**9)

    # dp[i][in_unknown]: 到达位置 i 且当前是否处于未知片段中的最优代价
    dp: list[list[tuple[int, int, int]]] = [[inf, inf] for _ in range(n + 1)]
    parent: list[list[tuple[int, int, str, str] | None]] = [[None, None] for _ in range(n + 1)]
    dp[0][0] = (0, 0, 0)

    for i in range(n):
        for in_unk in (0, 1):
            cost = dp[i][in_unk]
            if cost == inf:
                continue
            unk_chars, unk_spans, known_tokens = cost

            # 转移 1：匹配已知词根
            for word in by_first.get(header[i], ()):
                end = i + len(word)
                if end <= n and header.startswith(word, i):
                    cand = (unk_chars, unk_spans, known_tokens + 1)
                    if cand < dp[end][0]:
                        dp[end][0] = cand
                        parent[end][0] = (i, in_unk, 'known', word)

            # 转移 2：当前字符归入未知残片（连续未知字符不重复增加未知片段数）
            cand_unk = (unk_chars + 1, unk_spans + (0 if in_unk else 1), known_tokens)
            if cand_unk < dp[i + 1][1]:
                dp[i + 1][1] = cand_unk
                parent[i + 1][1] = (i, in_unk, 'unknown', header[i])

    end_state = 0 if dp[n][0] <= dp[n][1] else 1
    raw_steps: list[tuple[str, str]] = []
    pos, state = n, end_state
    while pos > 0:
        step = parent[pos][state]
        assert step is not None
        prev_pos, prev_state, kind, piece = step
        raw_steps.append((kind, piece))
        pos, state = prev_pos, prev_state
    raw_steps.reverse()

    # 合并连续未知字符为完整未知片段
    segments: list[tuple[str, str]] = []
    for kind, piece in raw_steps:
        if kind == 'unknown' and segments and segments[-1][0] == 'unknown':
            segments[-1] = ('unknown', segments[-1][1] + piece)
        else:
            segments.append((kind, piece))

    unknown_terms = [piece for kind, piece in segments if kind == 'unknown']
    matched_terms = [piece for kind, piece in segments if kind == 'known']
    return {
        'segments': segments,
        'unknown_terms': unknown_terms,
        'matched_terms': matched_terms,
    }


def tokens_to_column_name(tokens: list[str], roots: dict[str, str]) -> str:
    """将切分好的词根序列转为英文列名，保持与 v3 规范一致的数字前缀后置规则。"""
    parts = [roots[token] for token in tokens]
    for _ in range(len(parts)):
        if not parts or not parts[0][0].isdigit():
            break
        parts = parts[1:] + parts[:1]
    return '_'.join(parts)


def resolve_registered_mappings(metadata: dict[str, Any], source: str | None) -> dict[str, set[str]]:
    """按 --source 解析同来源已登记表头映射。"""
    sources = metadata.get('sources', [])
    if not source:
        return {}
    source_rows = [item for item in sources if isinstance(item, dict) and item.get('id') == source]
    if len(source_rows) > 1:
        raise ValueError(f'来源元数据重复: {source}')
    if not source_rows:
        raise ValueError(f'未知来源 ID: {source}')

    registered: dict[str, set[str]] = defaultdict(set)
    for mapping in source_rows[0].get('mappings', []):
        header = mapping.get('header')
        name = mapping.get('new_column')
        if header and name:
            registered[header].add(name)
    return dict(registered)


def analyze_headers(
    headers: list[Any],
    metadata: dict[str, Any],
    *,
    source: str | None = None,
    max_ambiguous_paths: int = 5,
) -> list[ColumnAnalysis]:
    """统一分析表头列表，供标准生成、未知词扫描及发布前试跑验表共用。"""
    roots = metadata.get('roots', {})
    if not roots:
        raise ValueError('词根元数据为空')
    registered = resolve_registered_mappings(metadata, source)
    by_first = _index_roots_by_first_char(roots)

    results: list[ColumnAnalysis] = []
    seen_names: dict[str, int] = {}

    for pos, raw_header in enumerate(headers, 1):
        # 纯数字表头禁止通过词典或来源映射绕过
        if (
            (isinstance(raw_header, (int, float)) and not isinstance(raw_header, bool))
            or (isinstance(raw_header, str) and raw_header.strip().isdigit())
        ):
            results.append(ColumnAnalysis(
                position=pos,
                raw_header=raw_header,
                status='numeric_header',
                reason='纯数字表头，生成列名非法',
            ))
            continue

        if not isinstance(raw_header, str) or not raw_header.strip():
            results.append(ColumnAnalysis(
                position=pos,
                raw_header=raw_header,
                status='invalid_header',
                reason='空白表头或非文本表头',
            ))
            continue

        if raw_header != raw_header.strip() or '\x00' in raw_header:
            results.append(ColumnAnalysis(
                position=pos,
                raw_header=raw_header,
                status='invalid_header',
                reason='表头首尾含空格或含 NUL',
            ))
            continue

        known = registered.get(raw_header, set())
        if len(known) > 1:
            results.append(ColumnAnalysis(
                position=pos,
                raw_header=raw_header,
                status='source_conflict',
                reason=f'来源登记中同一表头映射冲突: {sorted(known)}',
            ))
            continue

        if len(known) == 1:
            name = next(iter(known))
            via = 'source'
            tokens: list[str] = []
        else:
            paths, truncated = find_all_segmentations(
                raw_header,
                roots,
                max_paths=max_ambiguous_paths,
                _by_first=by_first,
            )
            if not paths:
                decomp = decompose_unknown_header(raw_header, roots, _by_first=by_first)
                results.append(ColumnAnalysis(
                    position=pos,
                    raw_header=raw_header,
                    status='unknown_term',
                    reason='未知词根: ' + ', '.join(decomp['unknown_terms']),
                    unknown_terms=decomp['unknown_terms'],
                    matched_terms=decomp['matched_terms'],
                    segments=decomp['segments'],
                ))
                continue
            if len(paths) > 1:
                formatted = ' | '.join('+'.join(path) for path in paths)
                if truncated:
                    formatted += ' | ...'
                results.append(ColumnAnalysis(
                    position=pos,
                    raw_header=raw_header,
                    status='ambiguous_split',
                    reason=f'词根切分歧义: {formatted}',
                    candidate_paths=paths,
                    paths_truncated=truncated,
                ))
                continue
            tokens = paths[0]
            name = tokens_to_column_name(tokens, roots)
            via = 'roots'

        if name in RESERVED:
            results.append(ColumnAnalysis(
                position=pos,
                raw_header=raw_header,
                status='reserved_conflict',
                column_name=name,
                via=via,
                tokens=tokens,
                reason=f'与技术列冲突: {name}',
            ))
            continue

        if not IDENT.fullmatch(name) or len(name.encode('utf-8')) > 63:
            results.append(ColumnAnalysis(
                position=pos,
                raw_header=raw_header,
                status='invalid_identifier',
                column_name=name,
                via=via,
                tokens=tokens,
                reason=f'生成列名非法或超过 63 字节: {name!r}',
            ))
            continue

        if name in seen_names:
            results.append(ColumnAnalysis(
                position=pos,
                raw_header=raw_header,
                status='duplicate_column',
                column_name=name,
                via=via,
                tokens=tokens,
                duplicate_first_pos=seen_names[name],
                reason=f'列名重名: {name}（与第 {seen_names[name]} 列冲突）',
            ))
            continue

        seen_names[name] = pos
        results.append(ColumnAnalysis(
            position=pos,
            raw_header=raw_header,
            status='ok',
            column_name=name,
            via=via,
            tokens=tokens,
        ))

    return results


def build_ddl(
    headers: list[Any],
    table: str,
    metadata: dict[str, Any],
    *,
    schema: str | None = None,
    source: str | None = None,
) -> str:
    """按 amila_integration v3 规范生成审核用 PostgreSQL CREATE TABLE + COMMENT SQL。"""
    if not IDENT.fullmatch(table):
        raise ValueError(f'表名需为小写英文安全标识符: {table!r}')
    qi(table)
    if schema is not None:
        if not IDENT.fullmatch(schema):
            raise ValueError(f'模式名非法: {schema!r}')
        qi(schema)
    if not headers:
        raise ValueError('工作表没有表头列')

    analyses = analyze_headers(headers, metadata, source=source)
    failures = [item for item in analyses if item.status != 'ok']
    if failures:
        lines = [f'共 {len(failures)} 列未通过标准建表校验：']
        for item in failures:
            lines.append(f'  - 第 {item.position} 列 {item.raw_header!r}: {item.reason}')
        raise ValueError('\n'.join(lines))

    qualified = (qi(schema) + '.' if schema else '') + qi(table)
    columns: list[tuple[str, str, str]] = list(AUDIT_COLUMNS)
    columns.extend((item.column_name, 'TEXT', str(item.raw_header)) for item in analyses)
    columns.append(PAYLOAD_COLUMN)

    lines = [f'CREATE TABLE {qualified} (']
    lines.append(',\n'.join(f'  {qi(col_name)} {col_type}' for col_name, col_type, _ in columns))
    lines.append(');')
    for col_name, _, comment in columns:
        lines.append(f'COMMENT ON COLUMN {qualified}.{qi(col_name)} IS {lit(comment)};')
    return '\n'.join(lines) + '\n'


def render_current_roots_view_sql(version: str) -> str:
    """渲染与线上/本机完全一致的 pilot_meta.woar8_current_roots 视图定义 SQL。"""
    values_rows = [
        "  ('1'::text,'one'::text), ('2'::text,'two'::text), ('3'::text,'three'::text),",
        "  ('4'::text,'four'::text), ('5'::text,'five'::text), ('6'::text,'six'::text),",
        "  ('7'::text,'seven'::text), ('8'::text,'eight'::text), ('9'::text,'nine'::text),",
        "  ('10'::text,'ten'::text), ('11'::text,'eleven'::text), ('12'::text,'twelve'::text)",
    ]
    return '\n'.join([
        'CREATE OR REPLACE VIEW pilot_meta.woar8_current_roots AS',
        'SELECT r.version,',
        '       r.key AS term,',
        "       r.value #>> '{}'::text[] AS fragment,",
        '       CASE',
        "         WHEN r.key ~ '^[0-9]+$'::text THEN n.spelling",
        "         ELSE r.value #>> '{}'::text[]",
        '       END AS english',
        'FROM pilot_meta.roots r',
        'LEFT JOIN (VALUES',
        *values_rows,
        ') n(number, spelling) ON n.number = r.key',
        f'WHERE r.version = {sql_str(version)}::text;',
    ])


def main(argv: list[str] | None = None) -> int:
    """命令行辅助入口：支持单独导出离线词典快照（--export-metadata）。"""
    parser = argparse.ArgumentParser(description='导出 ODS 词典元数据离线快照（只读）。')
    parser.add_argument('--export-metadata', required=True, help='输出离线词典 JSON 快照路径')
    parser.add_argument('--env-file', help='指定 PostgreSQL .env 配置文件路径')
    parser.add_argument('--metadata', help='从已有离线 JSON 重新规范导出（不连库）')
    args = parser.parse_args(argv)

    metadata = load_metadata(metadata_path=args.metadata, env_file=args.env_file)
    out = export_metadata_snapshot(metadata, args.export_metadata)
    print(
        f'已导出词典快照：{out}（版本：{metadata.get("version")}，词根数：{len(metadata["roots"])}）',
        file=sys.stderr,
    )
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f'错误：{exc}', file=sys.stderr)
        raise SystemExit(2)
