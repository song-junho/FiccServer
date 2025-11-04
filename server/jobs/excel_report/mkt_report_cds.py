import server
import pandas as pd
import numpy as np
from scipy.stats import percentileofscore
import xlwings as xw
from server.lib.sub_module import easily_used
from typing import Dict, List, Tuple, Optional

# ----------------------------------------------------------------------
# 공통 유틸
# ----------------------------------------------------------------------

def _nearest_on_or_before(df: pd.DataFrame, date_col: str, val_col: str, tdate: str) -> Optional[float]:
    """tdate 이하에서 가장 최근의 값을 안전하게 반환. 없으면 None."""
    s = df.loc[df[date_col] <= tdate, val_col].tail(1)
    return None if s.empty else float(s.values[0])

def _winsorize_z(arr: np.ndarray, z=3.0) -> np.ndarray:
    if arr.size == 0:
        return arr
    mu, sd = np.mean(arr), np.std(arr)
    if sd == 0:
        return arr
    z_scores = np.abs((arr - mu) / sd)
    return arr[z_scores < z]

def _percentile_rank_of_latest(arr: np.ndarray, latest: float) -> float:
    """현재값(latest)의 백분위. 상위=높을수록 크다고 가정 → 상위 백분위로 변환."""
    if len(arr) == 0:
        return np.nan
    return round(100 - percentileofscore(arr, latest, kind='rank'), 0)

# ----------------------------------------------------------------------
# 데이터 로더
# ----------------------------------------------------------------------
class MarketDataLoader:
    def __init__(self, conn, close_date: str):
        self.conn = conn
        self.close_date = close_date
        # 외부 유틸
        self.date_cls = easily_used.get_date_cls('KRW')

        # 기간 경계
        self.ex_1y = self.date_cls.month_add(pd.to_datetime(close_date), -12, 1).strftime('%Y%m%d')
        self.ex_3y = self.date_cls.month_add(pd.to_datetime(close_date), -36, 1).strftime('%Y%m%d')

        self.df_cds_info = self._load_cds_info()
        self.df_cds_1y = self._load_cds(self.ex_1y)
        self.df_cds_3y = self._load_cds(self.ex_3y)
        self.df_usdts_1y = self._load_usdts(self.ex_1y)
        self.df_usdts_3y = self._load_usdts(self.ex_3y)

    def _load_cds_info(self) -> pd.DataFrame:
        sql = "SELECT CDS_ID, UNIT FROM FIC_CDS_INFO"
        df = pd.read_sql(sql, server.conn)
        return df

    def _load_cds(self, from_date: str) -> pd.DataFrame:
        sql = f"""
        SELECT TDATE, CDS_ID, VALUE
        FROM FIC_CDS_DATA
        WHERE TDATE >= '{from_date}'
        """
        df = pd.read_sql(sql, server.conn)
        df['TDATE'] = pd.to_datetime(df['TDATE'])
        return df.sort_values(['CDS_ID', 'TDATE'])

    def _load_usdts(self, from_date: str) -> pd.DataFrame:
        # 앞서 클래스에서 사용하던 기준( curve_id='USDTSY', tenor_name='10Y' )으로 통일
        sql = f"""
        SELECT TDATE, MID
        FROM mmkt_rate
        WHERE TDATE >= '{from_date}'
          AND curve_id = 'USDTSY'
          AND tenor_name = '10Y'
        """
        df = pd.read_sql(sql, server.conn)
        df['TDATE'] = pd.to_datetime(df['TDATE'])
        # 스케일 통일: bp(= *100) 혹은 % 중 택1. 여기선 **bp**로 통일 예시
        df['VALUE'] = df['MID'] * 10000  # raw -> bp 전환
        return df[['TDATE', 'VALUE']].sort_values('TDATE')

# ----------------------------------------------------------------------
# 테이블 생성기
# ----------------------------------------------------------------------
class CdsTable:
    CATEGORY = {
        "SOVERIGN": {
            "EUROPE": ["DEUCDS5Y","GBRCDS5Y","FRACDS5Y","ESPCDS5Y","ITACDS5Y"],
            "ASIA": ["KRWCDS5Y","JPYCDS5Y","CNHCDS5Y","MALCDS5Y","TWDCDS5Y","PHPCDS5Y","IDNCDS5Y"],
            "OCEANIA": ["AUSCDS5Y"]
            , "SOUTH_AMERICA": ["CHLCDS5Y", "MEXCDS5Y", "BRZCDS5Y"]
            , "MIDDLE_EAST": ["SAUCDS5Y", "ARECDS5Y"]
        },
        "CDS INDEX": {
            "NORTH_AMERICA": ["MKTIG","MKTHY"],
            "EUROPE": ["ITXEURIG","ITXEURHY"],
            "ASIA": ["ITXJPYIG","ITXJPYEXIG"],
            "EM": ["MKTEMIG"]
        },
        "OAS INDEX": {
            "GROUP": ["SPIGOAS","SPHYOAS"],
            "SECTOR": ["USOAIGMA", "USOAIGFS", "USOAIGFI", "USOAIGUT"
                       ,"USOAIGHC", "USOAIGCD", "USOAIGCS", "USOAIGEN"
                       ,"USOAIGIN", "USOAIGCO", "USOAIGTC"]
        }
    }

    SPREAD_PAIR = {
        "BOND_INDICATOR": [
            ["MDYAAA","USDTSY10Y"],
            ["MDYAA" ,"USDTSY10Y"],
            ["MDYA"  ,"USDTSY10Y"],
            ["MDYBA" ,"USDTSY10Y"],
        ],
        "HY_IG": [
            ["MKTHY", "MKTIG"],
            ["ITXEURHY", "ITXEURIG"],
            ["MDYBA", "MDYAAA"],
            ["SPHYOAS", "SPIGOAS"]
        ],
    }

    def __init__(self, loader: MarketDataLoader):
        self.ld = loader
        self.close_date = loader.close_date
        self.date_cls = loader.date_cls
        self.info = loader.df_cds_info.set_index('CDS_ID')['UNIT'].to_dict()

    # ---------- 기본 헬퍼 ----------
    def _scale_series(self, df: pd.DataFrame, cds_id: str) -> pd.DataFrame:
        """UNIT에 따라 스케일 통일 (%→bp 등). 여기선 bp 기준으로 통일."""
        df = df.copy()
        if cds_id == 'USDTSY10Y':
            df['VALUE'] = df['VALUE'] * 10000  # raw -> bp
        else:
            unit = self.info.get(cds_id, None)
            if unit == 'PCT':
                df['VALUE'] = df['VALUE'] * 100  # % -> bp
        return df

    def _get_series(self, cds_id: str, period: int, scaling=False) -> pd.DataFrame:
        if period == 1:
            base = self.ld.df_cds_1y
            usd  = self.ld.df_usdts_1y
        elif period == 3:
            base = self.ld.df_cds_3y
            usd  = self.ld.df_usdts_3y
        else:
            raise ValueError("period must be 1 or 3")

        if cds_id == 'USDTSY10Y':
            df = usd.copy()
        else:
            df = base.loc[base['CDS_ID'] == cds_id, ['TDATE','VALUE']].copy()
            if scaling:
                df = self._scale_series(df, cds_id)

        return df.sort_values('TDATE').reset_index(drop=True)

    def _latest_value_on_or_before(self, df: pd.DataFrame, tdate: str) -> Optional[float]:
        return _nearest_on_or_before(df, 'TDATE', 'VALUE', pd.to_datetime(tdate))

    # ---------- 공개 메서드 ----------
    def get_value(self, tdate: str, cds_id: str, period: int = 1) -> Optional[float]:
        df = self._get_series(cds_id, period)
        return self._latest_value_on_or_before(df, tdate)

    def get_index_data(self, cds_id: str, period: int = 1, scaling=False) -> pd.DataFrame:
        return self._get_series(cds_id, period, scaling=scaling)

    def get_spread_data(self, id_0: str, id_1: str, period: int = 1) -> pd.DataFrame:
        df0 = self.get_index_data(id_0, period, scaling=True)
        df1 = self.get_index_data(id_1, period, scaling=True)
        # 최근 영업일 기준 정합성 확보: inner merge + 최근값 보간(앞방향)
        df = pd.merge(df0, df1, on='TDATE', how='outer', suffixes=('_x','_y'))
        df = df.sort_values('TDATE').ffill()
        df['SPREAD'] = df['VALUE_x'] - df['VALUE_y']
        return df[['TDATE','SPREAD']].dropna()

    def get_price_table(self, category="SOVERIGN", sub_category="EUROPE") -> pd.DataFrame:
        t0 = pd.to_datetime(self.close_date)
        one_d = self.date_cls.day_add(t0, -1, 1).strftime('%Y%m%d')
        one_w = self.date_cls.week_add(t0, -1, conv=1).strftime('%Y%m%d')
        one_m = self.date_cls.month_add(t0, -1, conv=1).strftime('%Y%m%d')

        rows = []
        for cid in self.CATEGORY[category][sub_category]:
            v0 = self.get_value(self.close_date, cid, period=1)
            v1d = self.get_value(one_d, cid, period=1)
            v1w = self.get_value(one_w, cid, period=1)
            v1m = self.get_value(one_m, cid, period=1)
            # 결측 방어
            rows.append([v0, None if v1d is None else v0 - v1d,
                              None if v1w is None else v0 - v1w,
                              None if v1m is None else v0 - v1m])
        return pd.DataFrame(rows, columns=['VALUE','1D','1W','1M'])

    def _stat_list(self, arr: np.ndarray) -> List[float]:
        arr = np.asarray(arr, dtype=float)
        arr = arr[~np.isnan(arr)]
        if arr.size == 0:
            return [np.nan]*5
        latest = arr[-1]
        arr_hist = _winsorize_z(arr[:-1], z=3.0)  # 최신값 제외하고 분포 통계
        if arr_hist.size == 0:
            arr_hist = arr[:-1]
        avg = float(np.mean(arr_hist)) if arr_hist.size else np.nan
        std = float(np.std(arr_hist)) if arr_hist.size else np.nan
        q05 = float(np.quantile(arr_hist, 0.05)) if arr_hist.size else np.nan
        q95 = float(np.quantile(arr_hist, 0.95)) if arr_hist.size else np.nan
        perc = _percentile_rank_of_latest(arr_hist, latest) if arr_hist.size else np.nan
        return [avg, q05, q95, std, perc]

    def get_stat_table(self, category="SOVERIGN", sub_category="EUROPE", period=1) -> pd.DataFrame:
        rows = []
        for cid in self.CATEGORY[category][sub_category]:
            df = self.get_index_data(cid, period)
            rows.append(self._stat_list(df['VALUE'].values))
        return pd.DataFrame(rows, columns=['AVG','P05','P95','STD','PERC'])

    def get_spread_price_table(self, category="BOND_INDICATOR") -> pd.DataFrame:
        t0 = pd.to_datetime(self.close_date)
        one_d = self.date_cls.day_add(t0, -1, 1).strftime('%Y%m%d')
        one_w = self.date_cls.week_add(t0, -1, conv=1).strftime('%Y%m%d')
        one_m = self.date_cls.month_add(t0, -1, conv=1).strftime('%Y%m%d')

        rows = []
        for id0, id1 in self.SPREAD_PAIR[category]:
            df = self.get_spread_data(id0, id1, period=1)
            v0 = self._latest_on_or_before(df, self.close_date, 'SPREAD')
            v1d = self._latest_on_or_before(df, one_d, 'SPREAD')
            v1w = self._latest_on_or_before(df, one_w, 'SPREAD')
            v1m = self._latest_on_or_before(df, one_m, 'SPREAD')
            rows.append([v0,
                         None if v1d is None else v0 - v1d,
                         None if v1w is None else v0 - v1w,
                         None if v1m is None else v0 - v1m])
        return pd.DataFrame(rows, columns=['VALUE','1D','1W','1M'])

    @staticmethod
    def _latest_on_or_before(df: pd.DataFrame, tdate: str, col: str) -> Optional[float]:
        return _nearest_on_or_before(df, 'TDATE', col, pd.to_datetime(tdate))

    def get_spread_stat_table(self, category="BOND_INDICATOR", period=1) -> pd.DataFrame:
        rows = []
        for id0, id1 in self.SPREAD_PAIR[category]:
            df = self.get_spread_data(id0, id1, period=period).sort_values('TDATE')
            rows.append(self._stat_list(df['SPREAD'].values))
        return pd.DataFrame(rows, columns=['AVG','P05','P95','STD','PERC'])

# ----------------------------------------------------------------------
# 리포트 작성
# ----------------------------------------------------------------------
class MktReportCDS:
    def __init__(self, close_date: str, file_path: str):
        self.close_date = close_date
        self.file_path = file_path

    def insert_table(self, tbl: CdsTable, ws: xw.main.Sheet):
        opt = dict(index=False, header=False)
        # Sovereign
        ws.range("I8").options(**opt).value  = tbl.get_price_table("SOVERIGN","EUROPE")
        ws.range("M8").options(**opt).value  = tbl.get_stat_table("SOVERIGN","EUROPE",period=1)
        ws.range("R8").options(**opt).value  = tbl.get_stat_table("SOVERIGN","EUROPE",period=3)

        ws.range("I14").options(**opt).value = tbl.get_price_table("SOVERIGN","ASIA")
        ws.range("M14").options(**opt).value = tbl.get_stat_table("SOVERIGN","ASIA",period=1)
        ws.range("R14").options(**opt).value = tbl.get_stat_table("SOVERIGN","ASIA",period=3)

        ws.range("I22").options(**opt).value = tbl.get_price_table("SOVERIGN","OCEANIA")
        ws.range("M22").options(**opt).value = tbl.get_stat_table("SOVERIGN","OCEANIA",period=1)
        ws.range("R22").options(**opt).value = tbl.get_stat_table("SOVERIGN","OCEANIA",period=3)

        ws.range("I24").options(**opt).value = tbl.get_price_table("SOVERIGN", "SOUTH_AMERICA")
        ws.range("M24").options(**opt).value = tbl.get_stat_table("SOVERIGN", "SOUTH_AMERICA", period=1)
        ws.range("R24").options(**opt).value = tbl.get_stat_table("SOVERIGN", "SOUTH_AMERICA", period=3)

        ws.range("I28").options(**opt).value = tbl.get_price_table("SOVERIGN", "MIDDLE_EAST")
        ws.range("M28").options(**opt).value = tbl.get_stat_table("SOVERIGN", "MIDDLE_EAST", period=1)
        ws.range("R28").options(**opt).value = tbl.get_stat_table("SOVERIGN", "MIDDLE_EAST", period=3)

        # CDS INDEX
        ws.range("I35").options(**opt).value = tbl.get_price_table("CDS INDEX","NORTH_AMERICA")
        ws.range("M35").options(**opt).value = tbl.get_stat_table("CDS INDEX","NORTH_AMERICA",period=1)
        ws.range("R35").options(**opt).value = tbl.get_stat_table("CDS INDEX","NORTH_AMERICA",period=3)

        ws.range("I38").options(**opt).value = tbl.get_price_table("CDS INDEX","EUROPE")
        ws.range("M38").options(**opt).value = tbl.get_stat_table("CDS INDEX","EUROPE",period=1)
        ws.range("R38").options(**opt).value = tbl.get_stat_table("CDS INDEX","EUROPE",period=3)

        ws.range("I41").options(**opt).value = tbl.get_price_table("CDS INDEX","ASIA")
        ws.range("M41").options(**opt).value = tbl.get_stat_table("CDS INDEX","ASIA",period=1)
        ws.range("R41").options(**opt).value = tbl.get_stat_table("CDS INDEX","ASIA",period=3)

        ws.range("I44").options(**opt).value = tbl.get_price_table("CDS INDEX","EM")
        ws.range("M44").options(**opt).value = tbl.get_stat_table("CDS INDEX","EM",period=1)
        ws.range("R44").options(**opt).value = tbl.get_stat_table("CDS INDEX","EM",period=3)

        # OAS INDEX
        ws.range("F49").options(**opt).value = tbl.get_price_table("OAS INDEX","GROUP")
        ws.range("J49").options(**opt).value = tbl.get_stat_table("OAS INDEX","GROUP",period=1)
        ws.range("O49").options(**opt).value = tbl.get_stat_table("OAS INDEX","GROUP",period=3)

        ws.range("F51").options(**opt).value = tbl.get_price_table("OAS INDEX", "SECTOR")
        ws.range("J51").options(**opt).value = tbl.get_stat_table("OAS INDEX", "SECTOR", period=1)
        ws.range("O51").options(**opt).value = tbl.get_stat_table("OAS INDEX", "SECTOR", period=3)

        # RELATIVE COMPARISON
        ws.range("G67").options(**opt).value = tbl.get_spread_price_table("HY_IG")
        ws.range("K67").options(**opt).value = tbl.get_spread_stat_table("HY_IG",period=1)
        ws.range("P67").options(**opt).value = tbl.get_spread_stat_table("HY_IG",period=3)

    def run(self):
        wb = xw.Book(self.file_path)
        ws = wb.sheets['CDS']
        ws.range('AB3').value = pd.to_datetime(self.close_date).strftime('%Y-%m-%d')

        loader = MarketDataLoader(server.conn, self.close_date)
        table = CdsTable(loader)
        self.insert_table(table, ws)

