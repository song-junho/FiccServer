import matplotlib.pyplot as plt
import pandas as pd
from dateutil.relativedelta import relativedelta
from scipy.optimize import minimize
import warnings
from collections.abc import Iterable
from functools import reduce
import numpy as np
import re
import inspect
import jdate_old as jd
from copy import deepcopy
from numba import njit
import jsql


def auto_convert_numeric(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in out.columns:
        if out[col].dtype == 'object':
            converted = pd.to_numeric(out[col], errors='coerce')
            # NaN 여부
            has_nan = converted.isna().any()

            # 문자 여부: 숫자로 변환 실패한 값이 있으면 object 유지
            if has_nan and converted.notna().sum() < out[col].notna().sum():
                continue

            non_na = converted.dropna()
            if non_na.empty:  # 전부 NaN이면 변환 안 함
                continue

            # 정수 판별
            is_int = np.all(np.equal(np.mod(non_na, 1), 0))

            if is_int:
                if has_nan:
                    out[col] = converted.astype("Int64")  # nullable int
                else:
                    out[col] = converted.astype("int64")  # 일반 int
            else:
                out[col] = converted.astype("float64")  # float
    return out


@njit
def objective_numba(lnx, A, b, s, n, m, smooth_param):
    x = np.exp(lnx)
    Ax = A @ x
    E = np.sum((b - Ax) ** 2)
    lnx_diff = np.empty(len(lnx) + 1)
    lnx_diff[0] = 0.0
    lnx_diff[1:] = lnx
    lnx_diff = np.diff(lnx_diff)
    P = np.sum((lnx_diff ** 2) / s)
    return E / n + smooth_param * 10000 * 365 * P / m

def solve_dcfs(unique_tdates, price, cash_flow, today=None, smooth_param=1, track=False):
    """
    dcfs의 dcf 열을 계산하는 최적화 수행
    """
    unique_tdates = pd.Series(unique_tdates).sort_values().reset_index(drop=True)
    tdate_to_index = {t: i for i, t in enumerate(unique_tdates)}
    n = len(price)
    m = len(unique_tdates)

    A = np.zeros((n, m))
    id_to_idx = {id_: i for i, id_ in enumerate(price['id'])}

    for _, row in cash_flow.iterrows():
        id_ = row['id']
        tdate = row['tdate']
        if id_ in id_to_idx and tdate in tdate_to_index:
            i = id_to_idx[id_]
            j = tdate_to_index[tdate]
            A[i, j] += row['notional']

    b = price['price'].to_numpy()
    # 간격 s_i 계산
    s = np.diff(jd.ymd_to_jdn(np.concatenate([[today], unique_tdates])))

    # 추적용 로그
    losses = []

    # 래퍼 함수 정의
    def make_objective(A, b, s, n, m, smooth_param):
        def wrapped(lnx):
            return objective_numba(lnx, A, b, s, n, m, smooth_param)

        return wrapped

    objective = make_objective(A, b, s, n, m, smooth_param)

    def callback(lnx):
        if track:
            x = np.exp(lnx)
            Ax = A @ x
            error = np.linalg.norm(b - Ax)
            losses.append(error)

    # 초기값과 제약
    lnx0 = -np.full(m, 1e-4)
    bounds = [(-np.inf, 0)] * m

    result = minimize(
        objective,
        lnx0,
        method='L-BFGS-B',
        bounds=bounds,
        options={'maxiter': 1000000, 'maxfun': 1000000, 'disp': False},
        callback=callback
    )

    if not result.success:
        raise RuntimeError("최적화 실패: " + result.message)

    x_opt = np.exp(result.x)
    dcfs = pd.DataFrame({
        'tdate': unique_tdates,
        'discount_factor': x_opt
    })

    # 시각화
    if track and losses:
        losses2 = losses[25:]
        print(result.message)
        print('Final error: ', losses[-1])
        print('nfev: ', result.nfev)
        print('nit: ', result.nit)
        plt.figure(figsize=(7, 4))
        plt.plot(losses2, marker='o')
        plt.title("||Ax - b|| over iterations")
        plt.xlabel("Iteration")
        plt.ylabel("Error Norm (E = ||Ax - b||)")
        plt.grid(True)
        plt.tight_layout()
        plt.show()

    return dcfs

class Dataset:
    def __init__(self, data=pd.DataFrame()):
        # Save parameters to the object
        if not isinstance(data, pd.DataFrame):
            raise TypeError("data는 pandas DataFrame 이어야 합니다.")
        self.data = data
        self.tables = {'data'}
        self.unit = {'data': []}
        # self.id_map
        # self.id_ref
        '''
        params = locals()
        for k, v in params.items():
            if k != 'self':
                setattr(self, k, v)
             '''

    def __getattr__(self, attr):
        data_attr = getattr(self.data, attr)
        if callable(data_attr):
            def method(*args, **kwargs):
                result = data_attr(*args, **kwargs)

                # inplace=True인 경우에는 self.data가 이미 변경된 것이므로 self 반환
                if kwargs.get('inplace', False):
                    return self

                # DataFrame 반환인 경우 Dataset으로 감싸기
                if isinstance(result, pd.DataFrame):
                    return Dataset(result)
                return result

            return method
        else:
            return data_attr

    def __getitem__(self, key):
        try:
            result = self.data[key]
            return result
        except (KeyError, AttributeError):
            # fallback: 객체 속성 조회
            if hasattr(self, key):
                return getattr(self, key)
            else:
                raise KeyError(f"'{key}'는 data에도 객체 속성에도 존재하지 않습니다.")

    def __setitem__(self, key, value):
        self.data[key] = value

    def __len__(self):
        return len(self.data)

    def __iter__(self):
        return iter(self.data)

    def __contains__(self, item):
        return item in self.data

    def __repr__(self):
        return f"Dataset({repr(self.data)})"

    def __getstate__(self):
        state = self.__dict__.copy()
        return state

    def __setstate__(self, state):
        self.__dict__.update(state)

    def indexing(self, df, name_ds=None):
        # unit 리스트 확보
        unit_cols = self.unit.get(name_ds, []) if name_ds else []

        # 모두 포함되어 있으면 그대로 반환
        if all(col in df.columns for col in unit_cols):
            return df

        # id가 필요한데 없는 경우
        missing_cols = [col for col in unit_cols if col not in df.columns]
        if 'id' in missing_cols:
            # id_ref가 존재하지 않는 경우
            if not hasattr(self, 'id_ref') or self.id_ref not in df.columns:
                raise ValueError(f"'id' 및 '{getattr(self, 'id_ref', None)}' 열이 df에 없습니다.")
            if not hasattr(self, 'id_map'):
                raise ValueError("'id_map' 속성이 정의되어 있지 않습니다.")
            df = df.copy()
            df['id'] = df[self.id_ref].map(self.id_map)
            missing_cols = [col for col in unit_cols if col not in df.columns]
            if missing_cols and 'id' in missing_cols:
                missing_cols.remove('id')

        # 여전히 누락된 열이 있다면 에러
        if missing_cols:
            raise ValueError(f"{missing_cols} 열이 df에 없습니다.")
        return df

    def gen_unit(self, tables=None):
        self.unit = {}

        if not hasattr(self, 'ids'):
            raise AttributeError("self.ids가 정의되어 있지 않습니다.")

        for name, obj in self.__dict__.items():
            if tables is not None and name not in tables:
                continue  # 지정된 table 이름만 처리

            # Dataset 또는 DataFrame 여부 확인
            if isinstance(obj, (Dataset, pd.DataFrame)):
                df = obj.data if isinstance(obj, Dataset) else obj

                # column과 ids의 교집합을 unit으로 설정
                unit_cols = sorted(set(df.columns) & self.ids)
                self.unit[name] = unit_cols

                # Dataset 객체인 경우 내부 속성도 설정
                if isinstance(obj, Dataset):
                    obj.ids = self.ids.copy()
                    obj.gen_unit()

    def update(self, A, B=None, write_option='update', on=None, new_column=False, new_row=True):
        if B is None:
            B = A
            A = 'data'

        # 문자열로 주어진 경우 → self의 속성으로 간주
        if isinstance(A, str):
            attr_name = A
            if not hasattr(self, attr_name):
                setattr(self, attr_name, B)
                return
            A = getattr(self, attr_name)
            # update 대상이 self.data 또는 Dataset인 경우, on = unit이 기본값
            if on is None and attr_name in self.unit:
                on = self.unit[attr_name]
        else:
            attr_name = None  # 나중에 setattr 하지 않도록
            if A.empty:
                A = B.copy()
                return A

        B = B.copy()

        if on is not None:
            A.set_index(on, drop=True, inplace=True)
            B.set_index(on, drop=True, inplace=True)

        # 1. row 처리
        if new_row:
            A = A.reindex(A.index.union(B.index))
        else:
            B = B[B.index.isin(A.index)]

        # 2. column 처리
        if new_column:
            columns_to_use = B.columns
        else:
            columns_to_use = B.columns.intersection(A.columns)

        # 2a. 빈 데이터프레임일 경우 → B의 dtype 보존
        if isinstance(A, pd.DataFrame):
            for col in columns_to_use:
                if A[col].isna().all():
                    dtype = B[col].dtype
                    if pd.api.types.is_integer_dtype(dtype):
                        A[col] = pd.to_numeric(A[col], errors='coerce').astype('Int64')
                    else:
                        A[col] = A[col].astype(dtype)

        # 3. 실제 동작
        if write_option == 'change':
            # new_column=True일 때만 concat을 사용
            if new_column:
                A_dropped = A.drop(columns=columns_to_use, errors='ignore')
                A = pd.concat([A_dropped, B[columns_to_use]], axis=1)
                A = A.loc[:, ~A.columns.duplicated()]  # 중복열 방지
            else:
                # A에 있는 열만 덮어씀
                for col in columns_to_use:
                    A[col] = B[col]

        elif write_option == 'update':
            for col in columns_to_use:
                mask = B[col].notna()
                if col in A.columns:
                    A.loc[mask.index[mask], col] = B.loc[mask.index[mask], col]
                elif new_column:
                    A[col] = B[col]

        elif write_option == 'supplement':
            for col in columns_to_use:
                if col in A.columns:
                    mask = A[col].isna() & B[col].notna()
                    A.loc[mask.index[mask], col] = B.loc[mask.index[mask], col]
                elif new_column:
                    A[col] = B[col]

        elif write_option == 'secondary':
            for col in columns_to_use:
                if col not in A.columns or A[col].isna().all():
                    A[col] = B[col]

        else:
            raise ValueError(f"Invalid write_option: {write_option}")

        if on is not None:
            A.reset_index(drop=False, inplace=True)

        if attr_name:
            setattr(self, attr_name, A)
        else:
            return A

    def drain(self, attr=None):
        """
        self.attr 또는 self.attr.data의 내용을 모두 삭제하되,
        열 구조 및 데이터 타입은 유지합니다.
        """
        if attr is None:
            attr = 'data'
        elif not hasattr(self, attr):
            raise AttributeError(f"'{attr}'는 self에 존재하지 않습니다.")

        obj = getattr(self, attr)

        # Dataset인 경우 내부 data 사용
        if isinstance(obj, Dataset):
            cols = obj.data.columns
            dtypes = obj.data.dtypes
            empty_df = pd.DataFrame({col: pd.Series(dtype=dtypes[col]) for col in cols})
            obj.data = empty_df.reset_index(drop=True)
        elif isinstance(obj, pd.DataFrame):
            cols = obj.columns
            dtypes = obj.dtypes
            empty_df = pd.DataFrame({col: pd.Series(dtype=dtypes[col]) for col in cols})
            setattr(self, attr, empty_df.reset_index(drop=True))
        else:
            raise TypeError(f"'{attr}'는 Dataset 또는 DataFrame이 아닙니다.")

    def upload(self, data_dict, write_option='update'):
        for name_ds, df in data_dict.items():
            if not isinstance(df, pd.DataFrame):
                raise ValueError(f"{name_ds}는 유효한 DataFrame이 아닙니다.")
            else:
                df = auto_convert_numeric(df)

            # 해당 Dataset이 이미 존재하는 경우
            if hasattr(self, name_ds) and isinstance(getattr(self, name_ds), Dataset):
                ds = getattr(self, name_ds)

                # 해당 Dataset의 unit 존재 여부
                unit = self.unit.get(name_ds, [])

                # indexing 실행 필요 여부 판단
                if not all(col in df.columns for col in unit):
                    df = self.indexing(df, name_ds=name_ds)

                df = df.dropna(subset=unit)

                # write_option에 따른 처리
                if write_option == 'renew':
                    ds.drain()
                    ds.update(df)
                elif write_option in {'change', 'update', 'supplement', 'secondary'}:
                    ds.update(df, write_option=write_option)
                else:
                    raise ValueError(f"지원되지 않는 write_option: {write_option}")

            else:
                if hasattr(self, "tables"):
                    self.tables.add(name_ds)
                else:
                    self.tables = {name_ds}
                setattr(self, name_ds, Dataset(df))
                self.gen_unit()

    def _apply_filter(df, filter_dict):
        for col, cond in filter_dict.items():
            if col not in df.columns:
                continue
            # 1. 사용자 함수 // ex. 'id': {'func': lambda x: x % 2 == 0}
            if isinstance(cond, dict) and 'func' in cond:
                df = df[cond['func'](df[col])]
            # 2. 문자열 포함 // ex. 'curve_id': {'contains': 'PAR'}
            elif isinstance(cond, dict) and 'contains' in cond:
                df = df[df[col].astype(str).str.contains(cond['contains'], regex=False)]
            # 3. 정규표현식 // ex. 'curve_id': {'regex': '^PAR_\d'}
            elif isinstance(cond, dict) and 'regex' in cond:
                df = df[df[col].astype(str).str.contains(cond['regex'], regex=True)]
            # 4. 범위 조건 // ex. 'date': ('2025-01-01', '2025-06-30')
            elif isinstance(cond, tuple) and len(cond) == 2:
                lower, upper = cond
                if lower is not None and upper is not None:
                    df = df[(df[col] >= lower) & (df[col] <= upper)]
                elif lower is not None:
                    df = df[df[col] >= lower]
                elif upper is not None:
                    df = df[df[col] <= upper]
            # 5. 리스트 // ex. 'id': [13, 26]
            elif isinstance(cond, (list, set, tuple)):
                df = df[df[col].isin(cond)]
            # 6. 단일 값 // ex. 'id': 13
            else:
                df = df[df[col] == cond]
        return df

    def _safe_query(df, where_expr, local_vars=None):
        """
            안전하게 DataFrame에 조건문을 적용하는 함수.
            - 존재하지 않는 컬럼에 대한 조건은 무시
            - @변수는 호출자의 로컬 변수에서 가져옴
            - 복합 조건 "id in [1,2] and date >= '2024-01-01'" 등을 지원
        """
        if not where_expr:
            return df

        # 사용된 변수 중 @변수 목록 추출
        at_vars = re.findall(r'@([a-zA-Z_][\w]*)', where_expr)

        # 기본적으로 2단계 위의 locals() 사용 (사용자 → gather → _safe_query)
        if local_vars is None:
            frame = inspect.currentframe().f_back
            local_vars = {}
            for _ in range(3):
                if frame is None:
                    break
                for var in at_vars:
                    if var in frame.f_locals and var not in local_vars:
                        local_vars[var] = frame.f_locals[var]
                if len(local_vars) == len(at_vars):
                    break
                frame = frame.f_back

        # 미리 존재하는 컬럼 set
        available_cols = set(df.columns)

        # 조건식들을 분할
        # 괄호는 나중에 지원 고려하고, 기본적으로 단순 and 만 우선
        split_conds = re.split(r'\s+and\s+', where_expr, flags=re.IGNORECASE)

        applicable_conditions = []
        for cond in split_conds:
            cond = cond.strip()
            if not cond:
                continue

            # 조건의 앞쪽에서 컬럼명 후보 추출
            match = re.match(r"([a-zA-Z_][\w]*)\b", cond)
            if match:
                col = match.group(1)
                if col in available_cols:
                    applicable_conditions.append(cond)

        if not applicable_conditions:
            return df

        # 조건들을 다시 and로 연결
        filtered_expr = ' and '.join(applicable_conditions)
        try:
            return df.query(filtered_expr, local_dict=local_vars)
        except Exception as e:
            print(f"[경고] query 실행 실패 (조건: {filtered_expr}) → {e}")
            return df

    def gather(self, *value_cols, filter=None, where=None, source=None, dfs=None, how='inner'):

        # 1. value_cols 평탄화
        flat_cols = []
        for item in value_cols:
            if isinstance(item, str):
                flat_cols.append(item)
            elif isinstance(item, Iterable) and not isinstance(item, (str, bytes)):
                flat_cols.extend(item)

        flat_cols = [x for x in set(flat_cols) if x not in self.ids]

        if isinstance(dfs, pd.DataFrame):
            dfs = [dfs]

        if source is None:
            source = list(self.tables)

        if dfs is not None:
            source = dfs + source

        # 2. 각 column이 어디 dataset에 속하는지 매핑
        column_map = {}
        for name in source:
            if isinstance(name, str):
                dataset = getattr(self, name, None)
                if isinstance(dataset, Dataset):
                    df = dataset.data
                else:
                    continue
            else:
                df = name
                name = '_df_'

            for col in flat_cols:
                if col in df.columns and col not in column_map:
                    column_map[col] = (name, df)

        if not column_map:
            print("[경고] 어떤 column도 dataset에서 찾을 수 없습니다.")
            return pd.DataFrame()

        dfs = []
        for col in flat_cols:
            if col not in column_map:
                print(f"[경고] '{col}' 열을 어떤 Dataset에서도 찾을 수 없습니다.")
                continue

            name, data = column_map[col]
            level_keys = self.unit.get(name, [])
            if not level_keys:
                level_keys = sorted(set(data.columns) & self.ids)
            cols_to_use = level_keys + [col]
            df = data.loc[:, list(dict.fromkeys(cols_to_use))]

            # 3. filter 조건 적용
            if filter:
                df = Dataset._apply_filter(df, filter)

            # 4. DSL 조건문 처리 // ex. where="curve_id == 'ALL' and id in [13, 26, 71] and date >= '2025-01-01'"
            if where:
                # @로 참조된 변수명 추출
                needed_vars = re.findall(r'@([a-zA-Z_]\w*)', where)

                # 상위 프레임에서 필요한 지역변수 수집
                local_vars = {}
                frame = inspect.currentframe().f_back
                for var in needed_vars:
                    if var in frame.f_locals:
                        local_vars[var] = frame.f_locals[var]
                # df = Dataset._safe_query(df, where)
                df = df.jquery(where, safe_print=False)

            dfs.append(df)

        if not dfs:
            return pd.DataFrame()

        # 5. inner join merge
        def func_merge(left, right, how):
            on_cols = list(set(left.columns) & set(right.columns))
            if len(on_cols) > 0:
                return pd.merge(
                    left, right,
                    how=how,
                    on=on_cols,
                    sort=False
                )
            else:
                return pd.merge(
                    left, right,
                    how='cross',
                    sort=False
                )

        result = reduce(lambda left, right: func_merge(left, right, how), dfs)

        return result.reset_index(drop=True)

    @classmethod
    def _rebuild_internal(cls, *sources, where=None):
        """
        클래스 기반 재구성
        - sources: Dataset 인스턴스들 (가변 인자)
        - where: 필터링 조건 (str)
        """
        if not sources:
            raise ValueError("최소 하나의 Dataset 인스턴스를 입력해야 합니다.")

        # 리스트나 단일 Dataset으로 들어온 경우 처리
        if len(sources) == 1 and isinstance(sources[0], (list, tuple)):
            sources = sources[0]

        base_ds = sources[0]

        # @로 참조된 변수명 추출
        if where:
            needed_vars = re.findall(r'@([a-zA-Z_]\w*)', where)

            frame = inspect.currentframe().f_back
            local_vars = {}
            for _ in range(10):
                if frame is None:
                    break
                for var in needed_vars:
                    if var in frame.f_locals and var not in local_vars:
                        local_vars[var] = frame.f_locals[var]
                if len(local_vars) == len(needed_vars):
                    break
                frame = frame.f_back

        # 1. data 재구성
        dfs = []
        for ds in sources:
            if not isinstance(ds, Dataset):
                raise TypeError(f"{ds}는 Dataset 인스턴스가 아닙니다.")
            df = ds.data.copy()
            if where:
                df = df.jquery(where, safe_print=False)
                #df = Dataset._safe_query(df, where, local_vars=local_vars)
            dfs.append(df)

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", FutureWarning)
            data_all = pd.concat(dfs, ignore_index=True)

        # 중복 제거 (base_ds 기준의 unit)
        key_cols = base_ds.unit.get('data', [])
        if key_cols:
            data_all = data_all.drop_duplicates(subset=key_cols, keep='first')

        # 새로운 인스턴스 초기화
        new_ds = base_ds.__class__.__new__(base_ds.__class__)
        for key, val in base_ds.__dict__.items():
            if isinstance(val, Dataset):
                continue  # 하위 Dataset은 아래에서 rebuild
            if key == "data":
                continue  # data는 별도 처리
            setattr(new_ds, key, deepcopy(val) if isinstance(val, (dict, list, set)) else val)
        new_ds.data = data_all.copy()

        # 하위 Dataset 재귀적으로 복사
        for attr in dir(base_ds):
            sub = getattr(base_ds, attr)
            if isinstance(sub, Dataset) and hasattr(sub, "data"):
                others = [getattr(ds, attr, None) for ds in sources[1:] if hasattr(ds, attr)]
                rebuilt = Dataset._rebuild_internal(sub, *others, where=where)
                setattr(new_ds, attr, rebuilt)

        return new_ds

    def rebuild(self, *others, where=None):
        """인스턴스 메서드: ds.rebuild(...) 형태"""
        return Dataset._rebuild_internal(self, *others, where=where)


class BondDataset(Dataset):
    def __init__(self, info=None, price=None, cash_flow=None, curve=None, decimal=1, today=None,
                 std_curve=None, std_ids=None, smooth_param=3000):
        '''
        .today (date)
        .std_curve (str)
        .data (DataFrame) [id] + [bond_name2, issue_date, mty_date, cpn_rate, time, ytm, ytm_fitted, diff]

        .info (Dataset) [id] + [bond_code, bond_name, bond_name2, issue_date, mty_date, cpn_rate, cpn_freq]
        .price (Dataset) [date, id] + [ytm, price]
        .price_fitted (Dataset) [date, id, curve_id] + [ytm_fitted, price_fitted]
        .cash_flow (Dataset) [id, tdate] + [notional]
        .cash_flow_price  (Dataset) [date, id, tdate] + [t, dcr, dcf, pv] (compounding = convention)
        .cash_flow_price_fitted (Dataset) [date, id, tdate, curve_id] + [dcf_fitted, dcr_fitted, pv_fitted] (compounding = continuous)
        .curve (Dataset) [date, curve_id, tdate] + [discount_factor, spot_rate] (compounding = continuous)
        '''
        super().__init__(pd.DataFrame(
            columns=['date', 'id', 'curve_id', 'bond_name2', 'issue_date', 'mty_date', 'cpn_rate', 'time', 'ytm',
                     'ytm_fitted', 'diff']))

        self.today = today
        self.std_curve = std_curve
        self.std_ids = std_ids
        self.smooth_param = smooth_param
        self.info = Dataset(pd.DataFrame(
            columns=['id', 'bond_code', 'bond_name', 'bond_name2', 'issue_date', 'mty_date', 'cpn_rate', 'cpn_freq']))
        self.price = Dataset(pd.DataFrame(columns=['date', 'id', 'time', 'ytm', 'price']))
        self.price_fitted = Dataset(pd.DataFrame(columns=['date', 'id', 'curve_id', 'ytm_fitted', 'price_fitted']))
        self.cash_flow = Dataset(pd.DataFrame(columns=['id', 'tdate', 'notional']))
        self.cash_flow_price = Dataset(pd.DataFrame(columns=['date', 'id', 'tdate', 't', 'dcr', 'dcf', 'pv']))
        self.cash_flow_price_fitted = Dataset(
            pd.DataFrame(columns=['date', 'id', 'curve_id', 'tdate', 'dcr_fitted', 'dcf_fitted', 'pv_fitted']))
        self.curve = Dataset(pd.DataFrame(columns=['date', 'curve_id', 'tdate', 'discount_factor', 'spot_rate']))
        self.std_bond = Dataset(pd.DataFrame(columns=['date', 'curve_id', 'tdate', 'month', 'par_rate']))

        self.ids = {'date', 'id', 'curve_id', 'tdate'}
        self.tables = {'info', 'price', 'price_fitted', 'cash_flow', 'cash_flow_price', 'cash_flow_fitted', 'curve',
                       'std_bond'}

        self.gen_unit()

        self.id_ref = 'bond_code'
        if 'id' not in info.columns:
            self.id_map = dict(zip(info['bond_code'], info.index))
        else:
            self.id_map = dict(zip(info['bond_code'], info['id']))

        self.upload({'info': info, 'price': price})
        if cash_flow is not None:
            self.upload({'cash_flow': cash_flow})
        if curve is not None:
            self.upload({'curve': curve})

        price_time = self.gather('mty_date', 'cpn_freq')
        price_time = price_time.merge(self.price[['id', 'date']], on='id')
        price_time['time'] = jd.gen_time(price_time['cpn_freq'], price_time['mty_date'], price_time['date'])/price_time['cpn_freq']
        self.price.update(price_time)

        if decimal != 1:
            self.info['cpn_rate'] = self.info['cpn_rate'] / decimal
            if 'ytm' in self.price.columns:
                self.price['ytm'] = self.price['ytm'] / decimal

    def upload(self, data_dict, write_option='update'):
        new_data_dict = {}
        for name_ds, df in data_dict.items():
            new_data_dict[name_ds] = jd.ymd_num(df)
        super().upload(new_data_dict, write_option=write_option)
        if 'price' in data_dict:
            price_time = self.gather('mty_date', 'cpn_freq')
            price_time = price_time.merge(self.price[self.price['time'].isna()][['id', 'date']], on='id')
            price_time['time'] = jd.gen_time(price_time['cpn_freq'], price_time['mty_date'], price_time['date']) / \
                                 price_time['cpn_freq']
            self.price.update(price_time)

    def run(self):

        if len(self.cash_flow) == 0:
            self.gen_cash_flow()

        self.ytm_to_pv(cash_flow_price_update=True, price_update=True, output=False)

        if self.std_curve is not None:
            if len(self.curve[(self.curve['curve_id'] == self.std_curve) & (self.curve['date'] == self.today)]) == 0:
                self.pv_to_curve(curve_id = self.std_curve, ids=None, today=None, smooth_param=self.smooth_param, track=False)

            self.curve_to_pv(curve_id=self.std_curve, ids=None, today=None, ytm=True, data_update=True)

            df = self.gather('bond_code', 'bond_name2', 'issue_date', 'mty_date', 'time', 'cpn_rate', 'cpn_freq', 'ytm',
                             'ytm_fitted',
                             where="date == @self.today and curve_id == @self.std_curve")
        else:
            df = self.gather('bond_code', 'bond_name2', 'issue_date', 'mty_date', 'time', 'cpn_rate', 'cpn_freq', 'ytm',
                             where="date == @self.today")
            df['curve_id'] = 'NONE'

        df['time'] = df['time'].round(2)
        df['ytm'] = (df['ytm'] * 100).round(3)
        df['ytm_fitted'] = (df['ytm_fitted'] * 100).round(3)
        df['diff'] = ((df['ytm_fitted'] - df['ytm']) * 100).round(2)
        self.update(df)

    def yesterday_curve(self, yesterday, curve_id=None, ids=None, smooth_param=3000):
        if curve_id is None:
            curve_id = self.std_curve
            ids = self.std_ids
        elif ids is None:
            ids = None
        self.ytm_to_pv(today=yesterday, cash_flow_price_update=True, price_update=True, output=False)
        if len(self.curve[(self.curve['curve_id'] == curve_id) & (self.curve['date'] == yesterday)]) == 0:
            self.pv_to_curve(curve_id=curve_id, ids=ids, today=yesterday, smooth_param=smooth_param, track=False)

    def ytm_to_pv(self, dcr=None, today=None, cash_flow_price_update=False, price_update=False, output=True):
        """
        현재가치를 계산해 self.pv_total에 저장.
        - dcr(discount_rate): 단일 할인율(Numeric), 스팟 커브([id, tdate, dcr], id, 또는 None)
        - today: 기준일자
        - cash_flow: id, tdate, cpn_freq, notional 포함
        """

        if today is None:
            today = self.today

        if dcr is None:
            if 'ytm' not in self.price.columns:
                raise ValueError("dcr=None일 경우, self.price에 ytm 열이 필요합니다.")
            cf = self.gather(['notional', 'cpn_freq', 'ytm'],
                             where="tdate > @today and date == @today")  # unit : (id, tdate)
            cf = cf.rename(columns={'ytm': 'dcr'})
        else:
            cf = self.gather(['notional', 'cpn_freq'], where="tdate > @today")
            if isinstance(dcr, (int, float)):
                cf['dcr'] = dcr
            elif {'id', 'tdate'}.issubset(dcr.columns):
                cf = cf.merge(dcr[['id', 'tdate', 'dcr']], on=['id', 'tdate'], how='left')
            elif 'tdate' in dcr.columns:
                cf = cf.merge(dcr[['tdate', 'dcr']], on='tdate', how='left')
            elif 'id' in dcr.columns:
                cf = cf.merge(dcr[['id', 'dcr']], on='id', how='left')
            cf['date'] = today
        cf['t'] = jd.gen_time(cf['cpn_freq'], cf['tdate'], cf['date'])

        required_cols = ['tdate', 'cpn_freq', 'notional', 'dcr']

        # 결측치가 하나라도 있는 id 식별
        ids_to_drop = cf.groupby('id')[required_cols].apply(lambda g: g.isna().any().any())
        ids_to_drop = ids_to_drop[ids_to_drop].index.tolist()  # 리스트로 변환

        # 메시지 출력
        if ids_to_drop:
            print(f"[skip] 계산 생략: 다음 id들은 필수 값이 누락되어 건너뜀 → {', '.join(map(str, ids_to_drop))}")

        # 제거 수행
        cf = cf[~cf['id'].isin(ids_to_drop)].reset_index(drop=True)

        # 할인요인 및 PV 계산 (discount_rate가 NaN인 경우 pv도 NaN)
        cf['dcf'] = (1 / (1 + (cf['t'] % 1) * cf['dcr'] / cf['cpn_freq'])) * (1 / (1 + cf['dcr'] / cf['cpn_freq'])) ** (
                    cf['t'] // 1)
        cf['pv'] = cf['notional'] * cf['dcf']

        if cash_flow_price_update:
            self.cash_flow_price.update(cf)  # t, dcr, dcf, pv

        # 유효한 pv만 합산
        pv_total = cf.groupby('id')['pv'].sum().reset_index(name='price')
        pv_total['date'] = today

        if price_update:
            self.price.update(pv_total)

        if output:
            return pv_total

    def gen_cash_flow(self, ids=None, write_option='update'):
        '''
        주어진 채권의 집합(ids)에 대해
        채권 정보 (self.info)를 이용하여 현금흐름 스케줄을 생성하고, self.cash_flow에 반영
        * write_option
        1. supplement : 특정 id의 데이터가 cash_flow에 없을때만 생성
        2. change : 기존 cash_flow 데이터를 모두 삭제하고 재생성
        3. update (default) : ids에 해당하는 채권들에 대해서만 업데이트
        '''

        if ids is not None:
            ids = set(ids)
            filtered = self.gather('cpn_rate', 'cpn_freq', 'mty_date', 'issue_date', where="id in @ids")
        else:
            filtered = self.info[['id', 'cpn_rate', 'cpn_freq', 'mty_date', 'issue_date']]

        if write_option == 'supplement':
            filtered = filtered[~filtered['id'].isin(self.cash_flow['id'])]
        elif write_option == 'change':
            self.cash_flow.data = self.cash_flow.iloc[0:0]
        elif write_option == 'update':
            self.cash_flow.data = self.cash_flow[~self.cash_flow['id'].isin(filtered['id'])]
        else:
            raise ValueError("유효하지 않은 write_option")

        records = []

        for idx, row in filtered.iterrows():
            bond_id = row.get('id', idx)

            if ids is not None and bond_id not in ids:
                continue

            # 개별 열 또는 클래스 속성 사용
            cpn_rate = row['cpn_rate']
            cpn_freq = row['cpn_freq']
            # cpn_date_type = row['cpn_date_type'] if 'cpn_date_type' in row else self.cpn_date_type
            mty_date = row['mty_date']
            issue_date = row['issue_date']

            if any(x is None for x in [cpn_rate, cpn_freq, mty_date, issue_date]):
                continue  # 필요한 정보가 없으면 스킵

            # 이자지급일 역산
            if cpn_freq not in [1, 2, 3, 4, 6, 12]:
                continue
            interval = int(12 / cpn_freq)
            payment_date = mty_date
            last_while = False

            while payment_date > issue_date:
                notional = cpn_rate * 10000 / cpn_freq
                if payment_date == mty_date:
                    notional += 10000  # 원금 추가

                records.append({
                    'id': bond_id,
                    'tdate': payment_date,
                    'notional': notional,
                })

                payment_date = jd.month_shift(payment_date, - interval)

        new_cash_flow = pd.DataFrame(records).sort_values(by=['id', 'tdate']).reset_index(drop=True)

        self.cash_flow.update(new_cash_flow)

    def pv_to_dcr(self, price=None, today=None):
        '''
        price (DataFrame) : id, price
        id 별 cash_flow(self.cash_flow 참고)와 입력값인 price를 가지고 ytm을 역산
        '''
        if today is None:
            today = self.today

        if price is None:
            price = self.gather('price', where="date == @today")

        price = price.reset_index()[['id', 'price']]
        dcr = pd.DataFrame(columns=['id', 'dcr'])
        dcr['id'] = price['id']
        dcr['dcr'] = 0.1
        adj_size = 0.2
        max_iter = 20
        i = 0

        while i <= max_iter:
            price_guess = self.ytm_to_pv(dcr=dcr, today=today)
            df = price.merge(price_guess, on='id', suffixes=('_true', '_guess')).merge(dcr, on='id')
            df['direction'] = (df['price_true'] >= df['price_guess']).astype(int) * 2 - 1
            df['dcr'] = df['dcr'] - adj_size * df['direction']
            dcr = df[['id', 'dcr']]
            adj_size = adj_size / 2
            i += 1
        return dcr

    def pv_to_curve(self, curve_id='ALL', ids=None, today=None, smooth_param=1, track=False):
        '''
        데이터 내 채권 전부 또는 일부(ids)를 가지고 curve (curve_id)를 추정
        Track = True 이면 수렴 과정을 확인 가능
        '''
        if today is None:
            today = self.today

        self.curve.data = self.curve[(self.curve['curve_id'] != curve_id) | (self.curve['date'] != today)].reset_index(
            drop=True)

        filtered = self.price[self.price['date'] == today].dropna(subset=['price'])
        filtered_cash_flow = self.cash_flow.dropna(subset=['notional'])
        filtered_cash_flow = filtered_cash_flow[filtered_cash_flow['tdate'] > today]

        if ids is not None:
            ids = set(ids)
            filtered = filtered[filtered['id'].isin(ids)].reset_index(drop=True)
            filtered_cash_flow = filtered_cash_flow[filtered_cash_flow['id'].isin(ids)].reset_index(drop=True)

        filtered = filtered.sort_values(by='id')
        unique_tdates = filtered_cash_flow['tdate'].drop_duplicates().sort_values().reset_index(drop=True)

        dcfs = solve_dcfs(unique_tdates, filtered, filtered_cash_flow, today=today, smooth_param=smooth_param,
                          track=track)
        dcfs['date'] = today
        dcfs['curve_id'] = curve_id
        dcfs['spot_rate'] = -np.log(dcfs['discount_factor']) / ((jd.ymd_to_jdn(dcfs['tdate']) - jd.ymd_to_jdn(dcfs['date'])) / 365)
        init_spot_rate = dcfs.loc[0]['spot_rate']
        end_spot_rate = dcfs.loc[len(dcfs)-1]['spot_rate']

        new_row = pd.DataFrame([{'curve_id': curve_id, 'tdate': today, 'date': today, 'discount_factor': 1.0,
                                 'spot_rate': init_spot_rate}])
        end_row = pd.DataFrame([{'curve_id': curve_id, 'tdate': 99999999, 'date': today, 'discount_factor': 0.0,
                                 'spot_rate': end_spot_rate}])
        dcfs = pd.concat([new_row, dcfs, end_row], ignore_index=True)

        self.curve.update(dcfs)

    def curve_to_pv(self, curve_id='ALL', ids=None, today=None, ytm=True, data_update=False):
        '''
        self.curve 에서 curve_id 에 해당하는 커브를 이용하여 주어진 채권들의 가격을 계산
        '''
        if today is None:
            today = self.today

        # data = self[self['date'] == today].copy()
        cash_flow = self.cash_flow[self.cash_flow['tdate'] > today].copy()

        if ids is not None:
            ids = set(ids)
            # data = data[data['id'].isin(ids)]
            cash_flow = cash_flow[cash_flow['id'].isin(ids)]

        curve = self.curve.data.query("curve_id == @curve_id and date == @today").sort_values(by='tdate')
        unique_tdates = cash_flow['tdate'].drop_duplicates().sort_values().values

        tdates_existing = curve['tdate'].values
        spot_existing = curve['spot_rate'].values.astype(float)

        # 정수형 (일 단위) 변환
        t_numeric = jd.ymd_to_jdn(tdates_existing)
        x_numeric = jd.ymd_to_jdn(unique_tdates)

        min_t, max_t = np.min(t_numeric), np.max(t_numeric)
        below = np.any(x_numeric < min_t)
        above = np.any(x_numeric > max_t)

        if below or above:
            warning_msg = "[경고] cash flow schedule 중 일부가 커브 구간의 범위를 벗어났습니다."
            if below:
                warning_msg += " (앞쪽 범위 초과)"
            if above:
                warning_msg += " (뒷쪽 범위 초과)"
            warnings.warn(warning_msg, stacklevel=2)

        interpolated = np.interp(x_numeric, t_numeric, spot_existing)

        curve_ext = pd.DataFrame({'curve_id': curve_id, 'tdate': unique_tdates, 'date': today,
                                  'discount_factor': 0.0, 'spot_rate': interpolated})

        curve_ext['discount_factor'] = np.exp(
            -curve_ext['spot_rate'] * ((jd.ymd_to_jdn(curve_ext['tdate']) - jd.ymd_to_jdn(curve_ext['date'])) / 365))
        cash_flow = cash_flow.merge(curve_ext[['tdate', 'discount_factor']], on='tdate', how='left')
        cash_flow['pv'] = cash_flow['discount_factor'] * cash_flow['notional']
        pv_total = cash_flow.dropna(subset=['pv']).groupby('id')['pv'].sum().reset_index(name='price')

        if ytm or data_update:
            dcr = self.pv_to_dcr(price=pv_total, today=today)
            pv_total['ytm'] = dcr['dcr']
            pv_total = pv_total.rename(columns={'price': 'price_fitted', 'ytm': 'ytm_fitted'})
        else:
            pv_total = pv_total.rename(columns={'price': 'price_fitted'})

        pv_total['date'] = today
        pv_total['curve_id'] = curve_id

        if data_update:
            self.price_fitted.update(pv_total)

        return pv_total

    def curve_to_std(self, curve_id='ALL', months=None, today=None, cpn_freq=2):

        if today is None:
            today = self.today

        curve = self.curve.data.query("curve_id == @curve_id and date == @today").sort_values(by='tdate')

        tdates_existing = curve['tdate'].values
        spot_existing = curve['spot_rate'].values.astype(float)
        max_tdate = tdates_existing.max()

        interval = int(12 / cpn_freq)

        # Step 0: months 필터링 및 label 생성
        filtered_months = []
        labels = []

        for m in months:
            mty = jd.month_shift(today, m)
            if mty <= max_tdate:
                filtered_months.append(m)
                if m % 12 == 0:
                    label = f"PAR_{curve_id}_{m // 12}Y"
                else:
                    label = f"PAR_{curve_id}_{m}M"
                labels.append(label)

        months = filtered_months

        n = len(months)

        # Step 1: 각 채권의 쿠폰 지급일 목록 계산
        all_coupon_dates = []
        bond_coupon_dates = []  # 리스트 of 리스트

        for m in months:
            mty = jd.month_shift(today, m)
            dates = []
            t = mty
            while t > today:
                if t > today:
                    dates.append(t)
                t = jd.month_shift(t, -interval)
            dates = sorted(dates)
            bond_coupon_dates.append(dates)
            all_coupon_dates.extend(dates)

        # Step 2: unique tdates
        unique_tdates = sorted(set(all_coupon_dates))
        k = len(unique_tdates)

        # Step 2.5: curve_ext 생성
        t_numeric = jd.ymd_to_jdn(tdates_existing)
        x_numeric = jd.ymd_to_jdn(unique_tdates)

        interpolated = np.interp(x_numeric, t_numeric, spot_existing)

        curve_ext = pd.DataFrame({'curve_id': curve_id, 'tdate': unique_tdates, 'date': today,
                                  'discount_factor': 0.0, 'spot_rate': interpolated})

        curve_ext['discount_factor'] = np.exp(
            -curve_ext['spot_rate'] * ((jd.ymd_to_jdn(curve_ext['tdate']) - jd.ymd_to_jdn(curve_ext['date'])) / 365))

        # Step 3: C - Coupon matrix (k by n)
        C = np.zeros((k, n))
        for j, dates in enumerate(bond_coupon_dates):
            for t in dates:
                # if t in unique_tdates:
                i = unique_tdates.index(t)
                if t >= jd.month_shift(today, interval):
                    C[i, j] = 1
                else:
                    # 비례 보정
                    x = jd.month_shift(t, - interval)
                    if x < today:
                        num = jd.ymd_to_jdn(t) - jd.ymd_to_jdn(today)
                        denom = jd.ymd_to_jdn(t) - jd.ymd_to_jdn(x)
                        C[i, j] = num / denom

        # Step 4: F - Face matrix (k x n)
        F = np.zeros((k, n))
        tdates = []
        for j, dates in enumerate(bond_coupon_dates):
            maturity = dates[-1]
            tdates.append(maturity)
            if maturity in unique_tdates:
                i = unique_tdates.index(maturity)
                F[i, j] = 1

        # Step 5: 벡터 v (할인계수)
        v = np.array([
            curve_ext.loc[curve_ext['tdate'] == t, 'discount_factor'].values[0]
            for t in unique_tdates
        ])  # shape: (k,)

        # Step 6: 좌변 계산 → (C R + F).T @ v = 1
        # Let A = (C.T * v) → (n x 1), b = 1 - (F.T @ v)
        A = (C.T @ v)  # shape: (n,)
        b = 1 - (F.T @ v)

        # Step 7: Solve for r: A * r = b → r = b / A
        r = np.divide(b, A)
        r = r * cpn_freq

        df = pd.DataFrame({'date': today, 'curve_id': curve_id, 'tdate': tdates, 'month': months, 'par_rate': r})

        self.std_bond.update(df)

