"""可选百度通用文本翻译建议模块（带本机 sqlite 缓存与平滑降级，绝不泄露密钥）。"""
from __future__ import annotations

from collections.abc import Callable
from contextlib import closing, suppress
import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
from threading import Lock
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

BAIDU_URL = 'https://fanyi-api.baidu.com/api/trans/vip/translate'
BAIDU_CACHE_PROFILE = 'baidu-general-text-vip:zh:en'
DEFAULT_CACHE_PATH = Path.home() / '.config' / 'ods-ddl-toolkit' / 'baidu-translation-cache.sqlite3'
MAX_RESPONSE = 16 * 1024
TIMEOUT = 15

HAN_RE = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff]')
FRAGMENT_RE = re.compile(r'^[a-z0-9]+(?:_[a-z0-9]+)*$')

BUSINESS_ERRORS: dict[str, str] = {
    '52001': '服务超时',
    '52002': '服务暂不可用',
    '52003': '未授权用户，请检查 APPID 与服务开通状态',
    '54000': '请求缺少必要参数',
    '54001': '签名错误，请检查 APPID 与密钥配对',
    '54003': '访问频率受限',
    '54004': '账户余额或免费额度不足',
    '54005': '长查询请求过于频繁',
    '58000': '客户端 IP 非法',
    '58001': '译文语言方向不支持',
    '58002': '服务当前已关闭',
    '90107': '认证未通过或未生效',
}

_CACHE_SCHEMA = '''CREATE TABLE IF NOT EXISTS root_translations (
    profile TEXT NOT NULL,
    term TEXT NOT NULL,
    translation TEXT NOT NULL,
    PRIMARY KEY (profile, term)
)'''


class _NoRedirect(HTTPRedirectHandler):
    def http_error_302(self, req: Any, fp: Any, code: int, msg: str, headers: Any) -> Any:
        return None

    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302


def _default_open(req: Request, *, timeout: int) -> Any:
    return build_opener(_NoRedirect()).open(req, timeout=timeout)


class _RateLimiter:
    def __init__(self, clock: Callable[[], float], sleeper: Callable[[float], None]) -> None:
        self._clock = clock
        self._sleep = sleeper
        self._last_start: float | None = None
        self._lock = Lock()

    def launch(self, send: Callable[[], bytes]) -> bytes:
        with self._lock:
            now = self._clock()
            if self._last_start is not None:
                while (remaining := self._last_start + 1.0 - now) > 0:
                    self._sleep(remaining)
                    now = self._clock()
            self._last_start = now
            return send()


_PROCESS_LIMITER = _RateLimiter(time.monotonic, time.sleep)


def _valid_credential(value: str | None) -> bool:
    return isinstance(value, str) and bool(value) and all('!' <= ch <= '~' for ch in value)


def _eligible_term(term: str) -> bool:
    if not isinstance(term, str) or not (1 <= len(term) <= 32):
        return False
    if any(ord(ch) < 32 or 0xD800 <= ord(ch) <= 0xDFFF for ch in term):
        return False
    return bool(HAN_RE.search(term))


def normalize_english_fragment(raw_translation: str) -> str:
    """将英文原译保守规范为小写下划线英文片段（超过 63 字节或非法返回空）。"""
    if not isinstance(raw_translation, str):
        return ''
    lowered = raw_translation.strip().lower()
    cleaned = re.sub(r'[^a-z0-9]+', '_', lowered).strip('_')
    cleaned = re.sub(r'_+', '_', cleaned)
    if not cleaned or len(cleaned.encode('utf-8')) > 63 or not FRAGMENT_RE.fullmatch(cleaned):
        return ''
    return cleaned


def _valid_cached_text(text: Any) -> bool:
    return (
        isinstance(text, str)
        and 0 < len(text) <= 1024
        and bool(text.strip())
        and not any(ord(ch) < 32 and ch not in '\r\n\t' for ch in text)
    )


def _safe_cache_path(path: Path) -> Path:
    expanded = path.expanduser()
    if expanded.is_symlink() or (expanded.exists() and not expanded.is_file()):
        raise ValueError('翻译缓存必须是本机普通文件且不能是符号链接')
    target = expanded.parent.resolve() / expanded.name
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise ValueError('翻译缓存必须是本机普通文件且不能是符号链接')
    return target


def _open_cache(path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(path, timeout=5)
    try:
        with con:
            con.execute(_CACHE_SCHEMA)
    except BaseException:
        con.close()
        raise
    return con


def _ensure_cache_file(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    except FileExistsError:
        if path.is_symlink() or not path.is_file():
            raise ValueError('翻译缓存必须是本机普通文件') from None
    else:
        os.close(fd)


def _cache_get(path: Path, profile: str, term: str) -> str | None:
    if not path.exists():
        return None
    with closing(_open_cache(path)) as con:
        row = con.execute(
            'SELECT translation FROM root_translations WHERE profile = ? AND term = ?',
            (profile, term),
        ).fetchone()
    if not row:
        return None
    if not _valid_cached_text(row[0]):
        raise ValueError('本机翻译缓存存在无效译文')
    return row[0]


def _cache_put(path: Path, profile: str, term: str, translation: str) -> None:
    if not _valid_cached_text(translation):
        return
    _ensure_cache_file(path)
    with closing(_open_cache(path)) as con, con:
        con.execute(
            'INSERT OR IGNORE INTO root_translations (profile, term, translation) VALUES (?, ?, ?)',
            (profile, term, translation),
        )


def _parse_baidu_response(body: bytes, term: str) -> str:
    try:
        payload = json.loads(body)
    except (ValueError, RecursionError):
        raise ValueError('百度翻译响应不是有效 JSON') from None
    if not isinstance(payload, dict):
        raise ValueError('百度翻译响应格式无效')

    if 'error_code' in payload:
        raw_code = payload['error_code']
        code = str(raw_code) if isinstance(raw_code, (int, str)) else ''
        if code in BUSINESS_ERRORS:
            raise ValueError(f'百度翻译错误 {code}：{BUSINESS_ERRORS[code]}')
        if code != '52000':
            raise ValueError('百度翻译返回未知业务错误')
    elif 'error_msg' in payload:
        raise ValueError('百度翻译返回未知业务错误')

    results = payload.get('trans_result')
    if not isinstance(results, list) or len(results) != 1 or not isinstance(results[0], dict):
        raise ValueError('百度翻译响应未包含单条有效结果')
    if results[0].get('src') != term:
        raise ValueError('百度翻译响应源词不符')
    text = results[0].get('dst')
    if not _valid_cached_text(text) or any(0xD800 <= ord(ch) <= 0xDFFF for ch in text):
        raise ValueError('百度翻译返回空译文或无效译文')
    return text


def _translate_one_baidu(
    term: str,
    app_id: str,
    app_secret: str,
    *,
    opener: Callable[..., Any],
    limiter: _RateLimiter,
) -> str:
    salt = str(secrets.randbelow(2**31))
    sign = hashlib.md5(f'{app_id}{term}{salt}{app_secret}'.encode('utf-8'), usedforsecurity=False).hexdigest()
    body = urlencode({
        'q': term,
        'from': 'zh',
        'to': 'en',
        'appid': app_id,
        'salt': salt,
        'sign': sign,
    }).encode('ascii')
    req = Request(
        BAIDU_URL,
        data=body,
        method='POST',
        headers={
            'Content-Type': 'application/x-www-form-urlencoded',
            'Accept': 'application/json',
        },
    )

    def send() -> bytes:
        try:
            with opener(req, timeout=TIMEOUT) as resp:
                status = getattr(resp, 'status', 200)
                if type(status) is not int or not 200 <= status < 300:
                    raise ValueError(f'百度翻译 HTTP 状态异常 ({status})')
                raw = resp.read(MAX_RESPONSE + 1)
        except HTTPError as exc:
            with suppress(OSError, HTTPException):
                exc.close()
            raise ValueError(f'百度翻译 HTTP {exc.code}，已降级为空建议') from None
        except (URLError, OSError, HTTPException):
            raise ValueError('无法连接百度翻译或读取响应，已降级为空建议') from None
        if not isinstance(raw, bytes) or len(raw) > MAX_RESPONSE:
            raise ValueError('百度翻译响应大小或格式无效')
        return raw

    return _parse_baidu_response(limiter.launch(send), term)


def resolve_baidu_settings(
    env_config: dict[str, str] | None = None,
    *,
    app_id: str | None = None,
    app_secret: str | None = None,
    cache_path: str | Path | None = None,
) -> tuple[str | None, str | None, Path]:
    """解析百度翻译凭据与缓存路径（支持 BAIDU_TRANSLATION_SECRET 及兼容变量名）。"""
    cfg = env_config if env_config is not None else {}
    resolved_id = app_id if app_id is not None else cfg.get('BAIDU_TRANSLATION_APP_ID')
    if app_secret is not None:
        resolved_secret = app_secret
    else:
        resolved_secret = cfg.get('BAIDU_TRANSLATION_SECRET') or cfg.get('BAIDU_TRANSLATION_APP_SECRET')
    if cache_path is not None:
        resolved_cache = Path(cache_path)
    elif cfg.get('BAIDU_TRANSLATION_CACHE_PATH'):
        resolved_cache = Path(cfg['BAIDU_TRANSLATION_CACHE_PATH'])
    else:
        resolved_cache = DEFAULT_CACHE_PATH
    return resolved_id, resolved_secret, resolved_cache


def suggest_terms(
    terms: list[str],
    *,
    enabled: bool = False,
    env_config: dict[str, str] | None = None,
    app_id: str | None = None,
    app_secret: str | None = None,
    cache_path: str | Path | None = None,
    request: Callable[..., Any] | None = None,
    clock: Callable[[], float] | None = None,
    sleeper: Callable[[float], None] | None = None,
) -> tuple[dict[str, str], list[str]]:
    """为未知词列表生成可选英文片段建议。

    未启用、缺密钥或网络/缓存异常时自动平滑降级为空建议，返回 (suggestions, warnings)，绝不抛出未捕获异常或回显密钥。
    """
    unique_terms = list(dict.fromkeys(terms))
    suggestions: dict[str, str] = {term: '' for term in unique_terms}
    warnings: list[str] = []

    if not enabled or not unique_terms:
        return suggestions, warnings

    resolved_id, resolved_secret, resolved_cache = resolve_baidu_settings(
        env_config,
        app_id=app_id,
        app_secret=app_secret,
        cache_path=cache_path,
    )
    if not _valid_credential(resolved_id) or not _valid_credential(resolved_secret):
        warnings.append(
            '已启用 --translate，但未配置完整的 BAIDU_TRANSLATION_APP_ID / BAIDU_TRANSLATION_SECRET，已平滑降级为空建议。'
        )
        return suggestions, warnings

    assert resolved_id is not None and resolved_secret is not None
    opener = _default_open if request is None else request
    limiter = (
        _PROCESS_LIMITER
        if clock is None and sleeper is None
        else _RateLimiter(
            time.monotonic if clock is None else clock,
            time.sleep if sleeper is None else sleeper,
        )
    )

    safe_cache: Path | None = None
    try:
        safe_cache = _safe_cache_path(resolved_cache)
    except ValueError as exc:
        warnings.append(f'翻译缓存路径不可用（{exc}），本次跳过本地缓存。')

    for term in unique_terms:
        if not _eligible_term(term):
            continue

        raw_translation: str | None = None
        if safe_cache is not None:
            try:
                raw_translation = _cache_get(safe_cache, BAIDU_CACHE_PROFILE, term)
            except (sqlite3.Error, ValueError, OSError):
                warnings.append('本机翻译缓存读取失败，已绕过缓存继续。')
                safe_cache = None

        if raw_translation is None:
            try:
                raw_translation = _translate_one_baidu(
                    term,
                    resolved_id,
                    resolved_secret,
                    opener=opener,
                    limiter=limiter,
                )
            except ValueError as exc:
                warnings.append(f'词条 {term!r} 翻译失败：{exc}')
                suggestions[term] = ''
                continue
            except Exception as exc:
                warnings.append(f'词条 {term!r} 翻译异常 ({type(exc).__name__})，已降级为空建议')
                suggestions[term] = ''
                continue

            if safe_cache is not None:
                try:
                    _cache_put(safe_cache, BAIDU_CACHE_PROFILE, term, raw_translation)
                except (sqlite3.Error, ValueError, OSError):
                    warnings.append('本机翻译缓存写入失败，不影响本次翻译建议。')
                    safe_cache = None

        suggestions[term] = normalize_english_fragment(raw_translation)

    return suggestions, list(dict.fromkeys(warnings))
