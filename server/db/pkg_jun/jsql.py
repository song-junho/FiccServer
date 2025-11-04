import re
import inspect
import functools
import pandas as pd
from pandas.api.extensions import register_dataframe_accessor

# ---------- 유틸: LRU 캐시 ----------
@functools.lru_cache(maxsize=512)
def _compiled_regex(pattern: str, flags: int):
    return re.compile(pattern, flags)


# ---------- LIKE 패턴 분석 ----------
def _split_like(pattern: str, escape_char: str = "\\"):
    """escape를 고려하며 패턴을 토큰화하고 와일드카드 위치를 분석"""
    parts = []
    buf = []
    i, n = 0, len(pattern)
    wildcards = []  # ('%', idx) or ('_', idx)
    while i < n:
        ch = pattern[i]
        if ch == escape_char and i + 1 < n:
            buf.append(pattern[i+1])
            i += 2
            continue
        if ch in ('%', '_'):
            # 지금까지의 리터럴 flush
            if buf:
                parts.append(''.join(buf))
                buf.clear()
            wildcards.append((ch, len(parts)))  # 위치는 리터럴 청크 기준
            parts.append(None)  # 와일드카드 자리 표시
        else:
            buf.append(ch)
        i += 1
    if buf:
        parts.append(''.join(buf))
    return parts, wildcards  # parts: [literal|None], wildcards: list of ('%'|'_', pos)


def _like_simple_shape(pattern: str, escape_char: str = "\\"):
    """
    LIKE 패턴이 다음 중 하나인지 판별:
      - startswith: 'abc%'
      - endswith  : '%abc'
      - contains  : '%abc%'
    위 3가지는 '_' 포함 없어야 함.
    반환: ('startswith'|'endswith'|'contains', literal) or (None, None)
    """
    parts, wild = _split_like(pattern, escape_char)
    # '_'가 있으면 단순형 아님
    if any(k == '_' for k, _ in wild):
        return None, None
    # 와일드카드 개수/위치로 판정
    if len(wild) == 1:
        k, pos = wild[0]
        # 'abc%' : parts == ['abc', None]
        if k == '%' and pos == 1 and parts[-1] is None and isinstance(parts[0], str):
            return 'startswith', parts[0]
        # '%abc' : parts == [None, 'abc']
        if k == '%' and pos == 0 and parts[0] is None and isinstance(parts[1], str):
            return 'endswith', parts[1]
    if len(wild) == 2:
        # '%abc%' : parts == [None, 'abc', None]
        if (wild[0][0] == wild[1][0] == '%'
            and parts[0] is None and parts[-1] is None
            and len(parts) == 3 and isinstance(parts[1], str)):
            return 'contains', parts[1]
    return None, None


# ---------- LIKE/SIMILAR TO 변환 ----------
_REGEX_METAS = set(r'.^$*+?{}[]\|()')


def _like_to_regex(pattern: str, escape_char: str = "\\") -> str:
    out = []
    i = 0
    n = len(pattern)
    while i < n:
        ch = pattern[i]
        if ch == escape_char and i + 1 < n:
            out.append(re.escape(pattern[i+1])); i += 2; continue
        if ch == '%':
            out.append('.*')
        elif ch == '_':
            out.append('.')
        else:
            out.append(re.escape(ch))
        i += 1
    return '^' + ''.join(out) + '$'


def _similar_to_to_regex(pattern: str, escape_char: str = "\\") -> str:
    out = []; i = 0; n = len(pattern)
    while i < n:
        ch = pattern[i]
        if ch == escape_char and i + 1 < n:
            out.append(re.escape(pattern[i+1])); i += 2; continue
        if ch == '%': out.append('.*')
        elif ch == '_': out.append('.')
        else:
            out.append(ch if ch in _REGEX_METAS else re.escape(ch))
        i += 1
    return '^' + ''.join(out) + '$'


# ---------- 마스크 주입기 공통 ----------
def _get_string_series(df, col, _series_cache):
    s = _series_cache.get(col)
    if s is not None:
        return s
    # string 변환 1회만
    s = df[col].astype('string')
    _series_cache[col] = s
    return s


def _inject_like_masks(df: pd.DataFrame, expr: str, local_dict: dict, _series_cache: dict):
    like_re = re.compile(
        r'(?P<col>`[^`]+`|[A-Za-z_]\w*)\s+'
        r'(?P<not>NOT\s+)?'
        r'(?P<kind>I?LIKE)\s+'
        r'(?P<patquote>"[^"]*"|\'[^\']*\')'
        r'(\s+ESCAPE\s+(?P<escquote>"[^"]*"|\'[^\']*\'))?',
        re.IGNORECASE
    )
    used = False
    mask_idx = 0

    def repl(m):
        nonlocal used, mask_idx
        col_tok = m.group('col')
        not_tok = (m.group('not') or '').strip().upper()
        kind    = m.group('kind').upper()     # LIKE / ILIKE
        patq    = m.group('patquote')
        escq    = m.group('escquote')

        col = col_tok[1:-1] if col_tok.startswith('`') else col_tok
        if col not in df.columns:
            return m.group(0)

        pattern = patq[1:-1]
        esc = escq[1:-1] if escq else '\\'
        s = _get_string_series(df, col, _series_cache)

        # 1) 단순형 최적화 (LIKE 전용)
        shape, lit = _like_simple_shape(pattern, esc)
        if shape and kind == 'LIKE':
            if shape == 'startswith':
                mask = s.str.startswith(lit, na=False)
            elif shape == 'endswith':
                mask = s.str.endswith(lit, na=False)
            else:  # contains
                mask = s.str.contains(lit, regex=False, na=False)
        elif shape and kind == 'ILIKE':
            # 대소문자 무시는 startswith/endswith가 옵션이 없어 regex로 처리
            if shape == 'startswith':
                cre = _compiled_regex('^' + re.escape(lit), re.IGNORECASE)
                mask = s.str.contains(cre, na=False)
            elif shape == 'endswith':
                cre = _compiled_regex(re.escape(lit) + '$', re.IGNORECASE)
                mask = s.str.contains(cre, na=False)
            else:  # contains
                mask = s.str.contains(lit, regex=False, na=False, case=False)
        else:
            # 2) 복잡형: 정규식으로 변환 + 컴파일 캐시
            regex = _like_to_regex(pattern, esc)
            flags = 0 if kind == 'LIKE' else re.IGNORECASE
            cre = _compiled_regex(regex, flags)
            mask = s.str.contains(cre, na=False)

        if not_tok == 'NOT':
            mask = ~mask

        name = f'__mask{mask_idx}'; mask_idx += 1
        local_dict[name] = mask
        used = True
        return f'@{name}'

    new_expr = like_re.sub(repl, expr)
    return new_expr, used


def _inject_similar_masks(df: pd.DataFrame, expr: str, local_dict: dict, _series_cache: dict):
    sim_re = re.compile(
        r'(?P<col>`[^`]+`|[A-Za-z_]\w*)\s+'
        r'(?P<not>NOT\s+)?'
        r'(?P<kind>I?SIMILAR\s+TO)\s+'
        r'(?P<patquote>"[^"]*"|\'[^\']*\')'
        r'(\s+ESCAPE\s+(?P<escquote>"[^"]*"|\'[^\']*\'))?',
        re.IGNORECASE
    )
    used = False
    mask_idx = 0

    def repl(m):
        nonlocal used, mask_idx
        col_tok = m.group('col')
        not_tok = (m.group('not') or '').strip().upper()
        kind    = m.group('kind').upper().replace('  ', ' ')
        patq    = m.group('patquote')
        escq    = m.group('escquote')

        col = col_tok[1:-1] if col_tok.startswith('`') else col_tok
        if col not in df.columns:
            return m.group(0)

        pattern = patq[1:-1]
        esc = escq[1:-1] if escq else '\\'
        s = _get_string_series(df, col, _series_cache)

        regex = _similar_to_to_regex(pattern, esc)
        flags = 0 if kind == 'SIMILAR TO' else re.IGNORECASE
        cre = _compiled_regex(regex, flags)
        mask = s.str.contains(cre, na=False)

        if not_tok == 'NOT':
            mask = ~mask

        name = f'__mask{mask_idx}'; mask_idx += 1
        local_dict[name] = mask
        used = True
        return f'@{name}'

    new_expr = sim_re.sub(repl, expr)
    return new_expr, used


def _inject_regexp_masks(df: pd.DataFrame, expr: str, local_dict: dict, _series_cache: dict):
    re_re = re.compile(
        r'(?P<col>`[^`]+`|[A-Za-z_]\w*)\s+'
        r'(?P<not>NOT\s+)?'
        r'(?P<kind>I?REGEXP)\s+'
        r'(?P<patquote>"[^"]*"|\'[^\']*\')',
        re.IGNORECASE
    )
    used = False
    mask_idx = 0

    def repl(m):
        nonlocal used, mask_idx
        col_tok = m.group('col')
        not_tok = (m.group('not') or '').strip().upper()
        kind    = m.group('kind').upper()
        patq    = m.group('patquote')

        col = col_tok[1:-1] if col_tok.startswith('`') else col_tok
        if col not in df.columns:
            return m.group(0)

        pattern = patq[1:-1]
        flags = re.IGNORECASE if kind == 'IREGEXP' else 0
        try:
            cre = _compiled_regex(pattern, flags)
        except re.error:
            return m.group(0)

        s = _get_string_series(df, col, _series_cache)
        mask = s.str.contains(cre, na=False)  # 부분일치
        if not_tok == 'NOT':
            mask = ~mask

        name = f'__mask{mask_idx}'; mask_idx += 1
        local_dict[name] = mask
        used = True
        return f'@{name}'

    new_expr = re_re.sub(repl, expr)
    return new_expr, used


def _normalize_sql_operators(expr: str) -> str:
    """
    SQL 친화 연산자를 pandas.query 친화 연산자로 치환:
      - 단독 '='  -> '=='
      - '<>'     -> '!='
      - '^='     -> '!='
    따옴표(',"), 백틱(`) 내부는 변경하지 않음.
    이미 존재하는 '==', '!=', '<=', '>=', '=>', '=<' 등은 건드리지 않음.
    """
    out = []
    i, n = 0, len(expr)
    stack = []  # 현재 열려 있는 인용부호: "'", '"', '`'

    def in_string():
        return bool(stack)

    while i < n:
        ch = expr[i]

        # 문자열/백틱 진입/종료 처리
        if ch in ("'", '"', '`'):
            out.append(ch)
            if in_string():
                # 같은 quote면 종료(이스케이프 예외 처리)
                if stack[-1] == ch and (i == 0 or expr[i-1] != '\\'):
                    stack.pop()
            else:
                stack.append(ch)
            i += 1
            continue

        if not in_string():
            # 1) '<>' -> '!='
            if ch == '<' and i + 1 < n and expr[i+1] == '>':
                out.append('!=')
                i += 2
                continue

            # 2) '^=' -> '!='
            if ch == '^' and i + 1 < n and expr[i+1] == '=':
                out.append('!=')
                i += 2
                continue

            # 3) 단독 '=' -> '=='
            # 앞뒤가 '='나 '!'나 '<'나 '>' 가 아닐 때만 '='를 '=='로 치환
            if ch == '=':
                prev = expr[i-1] if i > 0 else ''
                nxt  = expr[i+1] if i + 1 < n else ''
                if prev not in ('=', '!', '<', '>') and nxt != '=':
                    out.append('==')
                    i += 1
                    continue

        # 기본: 그대로 출력
        out.append(ch)
        i += 1

    return ''.join(out)


# 따옴표 안의 내용은 무시하고 @var만 추출
'''
def _extract_at_vars(expr: str) -> set[str]:
    # 따옴표 구간 제거
    expr_wo_quotes = re.sub(r'("([^"\\]|\\.)*"|\'([^\'\\]|\\.)*\')', '', expr)
    return set(re.findall(r'@([A-Za-z_]\w*)', expr_wo_quotes))
'''
def _extract_at_vars(expr: str) -> set[str]:
    # 따옴표 제거 후 @name(.attr|[...]|())* 에서 name만 추출
    stripped = re.sub(r'("([^"\\]|\\.)*"|\'([^\'\\]|\\.)*\')', ' ', expr)
    return set(m.group(1) for m in re.finditer(
        r'@([A-Za-z_]\w*)(?:\s*(?:\.\s*[A-Za-z_]\w*|\[\s*[^]\n]+\s*\]|\(\s*[^)]*\s*\)))*',
        stripped
    ))


def _auto_bind_at_vars(
    expr: str,
    local_dict: dict | None,
    global_dict: dict | None,
    *,
    df_obj=None,                 # 현재 쿼리 대상 DF (이 값은 바인딩에서 제외)
    skip_frames: int = 1,        # ✅ 호출자 프레임을 몇 단계 건너뛸지(내부 메서드 self 회피)
    max_depth: int = 6,
    ignore_objs: tuple = (),     # ✅ 바인딩에서 무시할 객체들(id 기준)
) -> dict:
    need = _extract_at_vars(expr)
    ctx = {} if local_dict is None else dict(local_dict)
    gkeys = set(global_dict.keys()) if isinstance(global_dict, dict) else set()
    existing = set(ctx.keys()) | gkeys
    missing = [name for name in need if name not in existing]
    if not missing:
        return ctx

    ignore_ids = {id(o) for o in ignore_objs if o is not None}
    if df_obj is not None:
        ignore_ids.add(id(df_obj))

    fr = inspect.currentframe().f_back
    # ✅ 내부 메서드 프레임 건너뛰기 (jquery / accessor .j.query)
    for _ in range(skip_frames):
        if fr is not None:
            fr = fr.f_back

    depth = 0
    while fr and depth < max_depth and missing:
        for name in list(missing):
            found = False
            if name in fr.f_locals:
                val = fr.f_locals[name]
                if id(val) not in ignore_ids:
                    ctx.setdefault(name, val)
                    found = True
            if not found and name in fr.f_globals:
                val = fr.f_globals[name]
                if id(val) not in ignore_ids:
                    ctx.setdefault(name, val)
                    found = True
            if found:
                missing.remove(name)
        fr = fr.f_back
        depth += 1
    return ctx


def _needs_python_engine(expr_text: str, bound_locals: dict) -> bool:
    t = expr_text

    # 1) 문자열/시계열 메서드 체인, 임의의 메서드 호출 흔적
    if ".str." in t or ".dt." in t or re.search(r"\.\w+\s*\(", t):
        return True

    # 2) ' in ' / ' not in ' 구문이 있는지 (집합/리스트 포함 검사)
    #    numexpr는 in/not in을 지원하지 않으므로 파이썬 엔진이 안전
    if re.search(r"\bnot\s+in\b|\bin\b", t):
        return True

    # 3) 바인딩된 @변수 타입 점검: 일반 스칼라/배열/시리즈/인덱스/문자열/숫자는 OK
    #    그 외(예: dict, 객체 등)면 python이 안전
    import numpy as np
    import pandas as pd
    allowed = (int, float, bool, str, np.ndarray, pd.Series, pd.Index, type(None))
    for v in bound_locals.values():
        if not isinstance(v, allowed):
            return True

    return False


# ---------- safe_query ----------
'''
_BOOL_OP = re.compile(r'\b(and|or|not)\b', re.IGNORECASE)
# _BOOL_OP = re.compile(r'\b(?:and|or|not(?!\s+in\b))\b', re.IGNORECASE)

def _smart_split(expr: str):
    tokens, buf, stack = [], [], []
    i, n = 0, len(expr)
    def flush():
        s = ''.join(buf).strip(); buf.clear()
        if s: tokens.append(('COND', s))
    while i < n:
        ch = expr[i]
        if stack and stack[-1] in ("'", '"', '`'):
            buf.append(ch)
            if ch == stack[-1] and (i == 0 or expr[i-1] != '\\'):
                stack.pop()
            i += 1; continue
        if ch in ("'", '"', '`'):
            stack.append(ch); buf.append(ch); i += 1; continue
        if ch in '()':
            buf.append(ch); i += 1; continue
        if ch.isspace():
            j = i
            while j < n and expr[j].isspace(): j += 1
            m = _BOOL_OP.match(expr[j:])
            if m and not stack:
                flush(); tokens.append(('OP', m.group(1).lower()))
                i = j + m.end(); continue
            else:
                buf.append(' '); i = j; continue
        buf.append(ch); i += 1
    flush()
    return tokens
'''


def _smart_split(expr: str):
    """
    따옴표/백틱/괄호를 보존하면서
    - 논리 and / or / not 을 OP로 토큰화
    - 단, 'not in'은 하나의 비교 연산으로 간주하여 COND에 포함
    반환: [("COND", ...), ("OP","and"), ...]
    """
    tokens = []
    buf = []
    i, n = 0, len(expr)
    stack = []  # 현재 열린 quote: ', ", `
    def flush():
        s = ''.join(buf).strip(); buf.clear()
        if s:
            tokens.append(('COND', s))

    def ahead_word(pos):
        j = pos
        while j < n and expr[j].isspace():
            j += 1
        k = j
        while k < n and expr[k].isalpha():
            k += 1
        return expr[j:k].lower(), j, k  # (word, start, end)

    while i < n:
        ch = expr[i]

        # 문자열/백틱 영역 처리
        if stack:
            buf.append(ch)
            if ch == stack[-1] and (i == 0 or expr[i-1] != '\\'):
                stack.pop()
            i += 1
            continue

        if ch in ("'", '"', '`'):
            stack.append(ch); buf.append(ch); i += 1; continue

        if ch in '()':
            buf.append(ch); i += 1; continue

        if ch.isspace():
            # 공백 다음에 나올 키워드 확인
            word, ws_start, word_end = ahead_word(i)
            if word in ('and', 'or', 'not'):
                # 'not in'은 하나의 비교로 취급 → OP로 쪼개지 않음
                if word == 'not':
                    # not 뒤에 in 이 바로 따라오면 비교연산자로 간주
                    w2, _, _ = ahead_word(word_end)
                    if w2 == 'in':
                        # 공백 자체만 보존하고 계속 진행
                        buf.append(expr[i:word_end])  # " not" 까지 포함
                        i = word_end
                        continue
                # 여기까지 왔으면 진짜 논리 OP
                flush()
                tokens.append(('OP', word))
                i = word_end
                continue
            else:
                buf.append(' ')
                i = ws_start if ws_start > i else i + 1
                # 위에서 ahead_word가 뛰어갔으면 ws_start로 점프, 아니면 한 칸
                continue

        # 일반 문자
        buf.append(ch); i += 1

    flush()
    return tokens

'''
def _extract_column_tokens(cond: str):
    """
    cond에서 '컬럼처럼 보이는 토큰'을 모두 추출:
      - 백틱: `col name`
      - 베어워드: 직전이 @나 . 가 아닌 \b[A-Za-z_]\w*\b  (예: risk_id, type)
    반환: set[str]
    """
    cols = set(re.findall(r'`([^`]+)`', cond))
    reserved = {'and', 'or', 'not', 'in', 'notin', 'true', 'false'}
    for m in re.finditer(r'(?<![@.`])\b([A-Za-z_]\w*)\b', cond):
        w = m.group(1)
        if w.lower() in reserved:
            continue
        cols.add(w)
    return cols
'''

def _extract_column_tokens(cond: str):
    """
    cond에서 '컬럼처럼 보이는 토큰'만 추출:
      - 백틱 컬럼: `col name`
      - 베어워드 컬럼: 직전이 @ / . / ` 가 *아닌* \b[A-Za-z_]\w*\b
      - 예약어(and, or, not, in, true, false) 제외
      - @var(.attr|[idx]|())* 같은 체인은 통째로 가려서 내부 토큰이 컬럼으로 오인되지 않게 함
        예: @self.today, @ctx["k"].val, @obj.m()
    """
    # 0) 백틱 컬럼은 먼저 수집
    cols = set(re.findall(r'`([^`]+)`', cond))

    # 1) 따옴표 내용 가리기 (안의 단어들은 무시)
    masked = re.sub(r'("([^"\\]|\\.)*"|\'([^\'\\]|\\.)*\')', ' ', cond)

    # 2) @변수 체인 통째로 가리기: @name ( . name | [ ... ] | ( ... ) )*
    #    공백 허용(@name . name  같은 패턴도 커버)
    masked = re.sub(
        r'@([A-Za-z_]\w*)(?:\s*(?:\.\s*[A-Za-z_]\w*|\[\s*[^]\n]+\s*\]|\(\s*[^)]*\s*\)))*',
        '@VAR',
        masked
    )

    # 3) 베어워드 스캔: 직전이 @ . ` 가 아닌 토큰만
    RESERVED = {'and', 'or', 'not', 'in', 'notin', 'true', 'false'}
    for m in re.finditer(r'(?<![@.`])\b([A-Za-z_]\w*)\b', masked):
        w = m.group(1)
        if w.lower() in RESERVED:
            continue
        cols.add(w)

    return cols


def _filter_expr_by_existing_cols(expr: str, cols: list[str], safe_mode: str = "drop"):
    """
    - 없는 컬럼만 참조하는 COND를 drop/keep
    - 연산자 브리징: and/or/not는 양쪽(또는 뒤쪽)에 남는 COND가 있을 때만 유지
    """
    tokens = _smart_split(expr)
    available = set(map(str, cols))

    # 어떤 COND를 남길지 먼저 결정
    keep_flags = []           # COND 토큰과 1:1
    cond_idx_map = {}   # token index -> index within keep
    ci = 0
    for i, (kind, val) in enumerate(tokens):
        if kind == 'COND':
            cond_idx_map[i] = ci
            cond = val.strip()
            if not cond:
                keep_flags.append(False);
                ci += 1;
                continue

            has_at = bool(re.search(r'@\w+', cond))
            cand_cols = _extract_column_tokens(cond)
            has_any_col_token = len(cand_cols) > 0
            has_existing_col = any(c in available for c in cand_cols)

            # 결정 로직:
            # 1) 컬럼 토큰이 있다면 → 실제 존재 컬럼이 하나도 없으면 drop
            # 2) 컬럼 토큰이 없다면 → @만 있으면 keep (마스크/스칼라 변수 조건)
            if has_any_col_token:
                keep = has_existing_col or (safe_mode == 'keep')
            else:
                keep = has_at or (safe_mode == 'keep')
            keep_flags.append(keep)
            ci += 1

    # helper: i 이후로 남는 COND가 있는가
    def has_next_kept_cond(start_token_idx: int) -> bool:
        for j in range(start_token_idx+1, len(tokens)):
            if tokens[j][0] == 'COND':
                kidx = cond_idx_map.get(j, None)
                if kidx is not None and keep_flags[kidx]:
                    return True
        return False

    # 재구성(연산자 브리징)
    out, prev_included_is_cond = [], False
    ci = 0
    for i, (kind, val) in enumerate(tokens):
        if kind == 'COND':
            if keep_flags[ci]:
                out.append(val.strip())
                prev_included_is_cond = True
            else:
                prev_included_is_cond = False
            ci += 1
        else:  # OP: and/or/not
            op = val
            if op in ('and', 'or'):
                if prev_included_is_cond and has_next_kept_cond(i):
                    out.append(op)
                    prev_included_is_cond = False  # 다음에 바로 COND가 올 것
                # else: 스킵 (선두/후행 or 양옆 중 하나라도 없음)
            else:  # 'not' 은 뒤에 남는 COND가 있을 때만 유지
                if has_next_kept_cond(i):
                    out.append(op)
                    prev_included_is_cond = False
                # else: 스킵

    filtered = ' '.join(out).strip()
    changed = (filtered != expr.strip())
    # 모든 COND가 드롭되어 빈 식이면 호출측에서 원본 DF를 반환하도록 빈 문자열 리턴
    return filtered, changed


# ---------- .str. 관련 패치 ----------
# .str.contains / .str.match / .str.startswith / .str.endswith 지원, 속도 개선
_STR_CHAIN_RE = re.compile(
    r'(?P<neg>~\s*)?'
    r'(?P<col>`[^`]+`|[A-Za-z_]\w*)'
    r'\.str\.(?P<fn>contains|match|startswith|endswith)\('
    r'(?P<args>[^)]*)\)',
    re.IGNORECASE | re.DOTALL
)

def _inject_str_chain_masks(df: pd.DataFrame, expr: str, local_dict: dict):
    """
    expr 안의 <~?> <col>.str.<fn>(args)를 @__maskN 으로 치환하고,
    해당 마스크를 local_dict에 주입한다.
    - 패턴 인자는 첫 번째 위치 인자만 파싱(문자열 또는 @var)
    - na 기본값은 na=False (args에 na=가 있으면 그대로 두려면 그때는 파싱 포기하고 원문 유지)
    - 파싱 실패시 원문 유지 (엔진 판단에서 python으로 강제될 수 있음)
    """
    used = False
    idx = 0

    def repl(m):
        nonlocal used, idx
        neg = (m.group('neg') or '').strip()
        col_tok = m.group('col')
        fn = m.group('fn').lower()
        args = m.group('args').strip()

        col = col_tok[1:-1] if col_tok.startswith('`') else col_tok
        if col not in df.columns:
            return m.group(0)  # 존재하지 않는 컬럼 → 건드리지 않음

        # 키워드 인자(na=, regex= 등)가 보이면 안전하게 원문 유지
        if re.search(r'\b(na|regex|case)\s*=', args, re.IGNORECASE):
            return m.group(0)

        # 첫 번째 위치 인자만 추출: "..." 또는 '...' 또는 @var
        mpat = re.match(
            r'\s*(?P<pat>@[A-Za-z_]\w*|"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')\s*(,.*)?$',
            args, flags=re.DOTALL
        )
        if not mpat:
            return m.group(0)

        pat_token = mpat.group('pat')
        if pat_token.startswith('@'):
            varname = pat_token[1:]
            if varname not in local_dict:
                return m.group(0)  # 바인딩 전이면 원문 유지(엔진 판단으로 python 유도)
            pattern = local_dict[varname]
        else:
            pattern = pat_token[1:-1]  # 따옴표 제거

        s = df[col].astype('string')

        # 함수별 마스크 계산 (na=False 기본)
        if fn == 'contains':
            mask = s.str.contains(pattern, na=False)  # 기본 regex=True
        elif fn == 'match':
            mask = s.str.match(pattern, na=False)
        elif fn == 'startswith':
            mask = s.str.startswith(pattern, na=False)
        else:  # endswith
            mask = s.str.endswith(pattern, na=False)

        if neg:
            mask = ~mask

        name = f'__mask{idx}'
        idx += 1
        local_dict[name] = mask
        used = True
        return f'@{name}'

    new_expr = _STR_CHAIN_RE.sub(repl, expr)
    return new_expr, used


# ---------- 엔트리 ----------
def query_like(df: pd.DataFrame, expr: str, *,
               local_dict: dict | None = None,
               global_dict: dict | None = None,
               _skip_frames: int = 1,
               _ignore_objs: tuple = ()):
    """
    고성능 확장 query:
      - LIKE / NOT LIKE / ILIKE  (+ ESCAPE)
      - SIMILAR TO / NOT SIMILAR TO / ISIMILAR TO (+ ESCAPE)
      - REGEXP / NOT REGEXP / IREGEXP (부분일치)
      - =, <>, ^= 등 호환 가능
    """

    expr = _normalize_sql_operators(expr)

    if local_dict is None:
        local_dict = {}

    local_dict = _auto_bind_at_vars(
        expr, local_dict, global_dict,
        df_obj=df, skip_frames=_skip_frames, ignore_objs=_ignore_objs
    )

    # .str. 패치
    expr, _ = _inject_str_chain_masks(df, expr, local_dict)

    # 호출 1회 동안 컬럼별 string 시리즈 캐시
    _series_cache = {}
    expr1, u1 = _inject_like_masks(df, expr, local_dict, _series_cache)
    expr2, u2 = _inject_similar_masks(df, expr1, local_dict, _series_cache)
    expr3, u3 = _inject_regexp_masks(df, expr2, local_dict, _series_cache)

    # 문자열 마스크가 하나라도 있으면 python 엔진(안전/일관성)
    # engine = 'python' if (u1 or u2 or u3 or '.str.' in expr3) else None

    # 컬럼명과 충돌하는 로컬키 제거(가리기 방지)
    for k in list(local_dict.keys()):
        if k in df.columns:
            local_dict.pop(k)

    use_python = _needs_python_engine(expr3, local_dict)
    engine = 'python' if use_python else None
    return df.query(expr3, local_dict=local_dict, global_dict=global_dict, engine=engine)


def jquery(
    self: pd.DataFrame,
    expr: str,
    *,
    local_dict: dict | None = None,
    global_dict: dict | None = None,
    inplace: bool = False,
    errors: str = "raise",
    safe: bool = True,                   # 기본 on
    safe_print: str | bool = "auto",     # "auto"(변경 시만 출력), True(항상), False(출력 안 함)
    safe_mode: str = "drop",             # 기본: 에러 유발 가능 조건 제거
):
    expr_to_run = expr
    changed = False

    if safe:
        filtered, changed = _filter_expr_by_existing_cols(expr, list(self.columns), safe_mode=safe_mode)
        if filtered == "":  # 유효 조건이 하나도 안 남음 → DF 그대로 반환
            if (safe_print == "auto" and changed) or (safe_print is True):
                print("[jquery.safe] original:", expr)
                print("[jquery.safe] filtered: <empty>  (no-op)")
            return None if inplace else self

        if filtered:
            expr_to_run = filtered

        if (safe_print == "auto" and changed) or (safe_print is True):
            print("[jquery.safe] original:", expr)
            print("[jquery.safe] filtered:", expr_to_run)

    try:
        result = query_like(
            self, expr_to_run,
            local_dict=local_dict, global_dict=global_dict,
            _skip_frames=1, _ignore_objs=(self,)
        )
    except Exception:
        if errors == "raise":
            raise
        return self  # ignore 모드: 실패 시 원본 반환

    if inplace:
        self.__init__(result)
        return None
    return result


# 등록
setattr(pd.DataFrame, "jquery", jquery)


@register_dataframe_accessor("j")
class _SqlLikeAccessor:
    def __init__(self, pandas_obj: pd.DataFrame):
        self._df = pandas_obj

    def query(
            self,
            expr: str,
            *,
            local_dict: dict | None = None,
            global_dict: dict | None = None,
            inplace: bool = False,
            errors: str = "raise",
            safe: bool = True,  # 기본 on
            safe_print: str | bool = "auto",  # "auto"(변경 시만 출력), True(항상), False(출력 안 함)
            safe_mode: str = "drop",  # 기본: 에러 유발 가능 조건 제거
    ):
        expr_to_run = expr
        changed = False

        if safe:
            filtered, changed = _filter_expr_by_existing_cols(expr, list(self._df.columns), safe_mode=safe_mode)
            if filtered == "":  # 유효 조건이 하나도 안 남음 → DF 그대로 반환
                if (safe_print == "auto" and changed) or (safe_print is True):
                    print("[jquery.safe] original:", expr)
                    print("[jquery.safe] filtered: <empty>  (no-op)")
                return None if inplace else self._df

            if filtered:
                expr_to_run = filtered

            if (safe_print == "auto" and changed) or (safe_print is True):
                print("[jquery.safe] original:", expr)
                print("[jquery.safe] filtered:", expr_to_run)

        try:
            result = query_like(self._df, expr_to_run,
                                local_dict=local_dict, global_dict=global_dict,
                                _skip_frames=1, _ignore_objs=(self,)
                                )
        except Exception:
            if errors == "raise":
                raise
            return self._df  # ignore 모드: 실패 시 원본 반환

        if inplace:
            self._df.__init__(result)
            return None
        return result

