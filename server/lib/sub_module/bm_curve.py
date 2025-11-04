import pandas as pd
from server.lib.sub_module import easily_used
import server
from server.db.ficc_sql import read_sql

class BmCurve:
    """
    밴치마크 커브 클래스
    """
    def __init__(self, close_date):

        self.close_date = close_date

        self.df_curve_issue = easily_used.get_curve_issue(close_date)
        self.df_curve_mmkt = self.get_curve_mmkt()
        self.df_bond_curve_map = self.get_bond_curve_map()

    def get_curve_mmkt(self):

        df_curve_mmkt = easily_used.get_daily_mmkt_rate(self.close_date)
        df_curve_mmkt = df_curve_mmkt[["tdate", "ccy", "curve_id", "tenor_len", "mid"]].rename(columns={"mid": "rate"})

        return df_curve_mmkt

    def get_bond_curve_map(self):
        query = f'''
        select * from FIC_BOND_INFO
        where 1=1
        and bond_code in (
            select bond_code from fic_fund_code where dep_type = 352
        )
        and mty_date >= {self.close_date}
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df_bond_info = df.copy()

        q_ = []
        # 1. KRW 인 경우
        df_bond_krw = df_bond_info[df_bond_info["bond_ccy"] == "KRW"].reset_index(drop=True)

        query = f'''
        select * from mmkt_bond_curve_new
        where 1=1
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df_bond_curve = df.copy()

        df_bond_curve_map = pd.merge(left=df_bond_krw[["bond_code", "bond_sector"]],
                                     right=df_bond_curve[["curve_id_kbp", "curve_id"]], left_on="bond_sector",
                                     right_on="curve_id_kbp", how="left")
        df_bond_curve_map = df_bond_curve_map[["bond_code", "curve_id"]]
        q_.append(df_bond_curve_map)

        # 2. USD 인 경우
        df_bond_usd = df_bond_info[df_bond_info["bond_ccy"] == "USD"].reset_index(drop=True)

        query = f'''
                select a.bond_code, b.sector as curve_id
                from mmkt_bl_bond_info a, kp_sector_issuer b
                where 1=1
                and a.issuer = b.issuer
                and a.ccy = 'USD'
                '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df_bond_curve = df.copy()

        df_bond_curve_map = pd.merge(left=df_bond_usd[["bond_code", "bond_sector"]],
                                     right=df_bond_curve[["bond_code", "curve_id"]], on="bond_code", how="left")
        df_bond_curve_map = df_bond_curve_map[["bond_code", "curve_id"]]
        q_.append(df_bond_curve_map)

        # 3. 통합
        df_bond_curve_map = pd.concat(q_)

        return df_bond_curve_map

    def get_bm_curve(self, bond_code, ccy):

        # 1. 발행사
        df_curve = self.get_issuer_curve(bond_code, ccy)

        # 2. 섹터 or 국채
        if len(df_curve) <= 4:

            # 2-1. 섹터
            df_curve = self.get_sector_curve(bond_code, ccy)

            # 2-2. 국채
            if len(df_curve) <= 4:
                df_curve = self.get_tsy_curve(bond_code, ccy)

        return df_curve

    def get_issuer_curve(self, bond_code, ccy):

        df_curve_issue = self.df_curve_issue
        df_curve = df_curve_issue[df_curve_issue["bond_code"] == bond_code].copy()

        df_curve["bond_code"] = bond_code
        df_curve["curve_type"] = "issuer"
        df_curve["ccy"] = ccy

        df_curve = df_curve[["tdate", "bond_code", "ccy", "curve_type", "tenor_len", "rate"]].sort_values(
            "tenor_len").reset_index(drop=True)
        df_curve["bond_code"] = bond_code

        return df_curve

    def get_sector_curve(self, bond_code, ccy, curve_id=None):

        df_bond_curve_map = self.df_bond_curve_map
        df_curve_mmkt = self.df_curve_mmkt

        if curve_id is None:
            curve_id = df_bond_curve_map.loc[df_bond_curve_map["bond_code"] == bond_code, "curve_id"].values[0]
        df_curve = df_curve_mmkt[(df_curve_mmkt["curve_id"] == curve_id) & (df_curve_mmkt["ccy"] == ccy)].copy()
        df_curve = df_curve.drop_duplicates(["tenor_len"], keep="last").reset_index(drop=True)

        df_curve["bond_code"] = bond_code
        df_curve["curve_type"] = "sector"
        df_curve["ccy"] = ccy

        df_curve = df_curve[["tdate", "bond_code", "ccy", "curve_type", "tenor_len", "rate"]].sort_values(
            "tenor_len").reset_index(drop=True)
        df_curve["bond_code"] = bond_code

        return df_curve

    def get_tsy_curve(self, bond_code, ccy):

        df_curve_mmkt = self.df_curve_mmkt

        if ccy == "KRW":
            df_curve = df_curve_mmkt[df_curve_mmkt["curve_id"] == "KRWTSYR"].copy()
        elif ccy == "USD":
            # 미국 채권은 KP SECTOR CURVE 생성 후 업데이트 필요!!
            df_curve = df_curve_mmkt[df_curve_mmkt["curve_id"] == "USDTSY"].copy()
        else:
            raise

        df_curve["bond_code"] = bond_code
        df_curve["curve_type"] = "tsy"
        df_curve["ccy"] = ccy

        df_curve = df_curve[["tdate", "bond_code", "ccy", "curve_type", "tenor_len", "rate"]].sort_values(
            "tenor_len").reset_index(drop=True)
        df_curve["bond_code"] = bond_code

        return df_curve

    def get_issuer_curve_imr(self, name):

        hexed_value = name.encode('euc-kr').hex().upper()

        query = f'''
        select * from RAS.KBP_IMR
        where 1=1
        and tdate = '{self.close_date}'
        and name = UTL_RAW.CAST_TO_VARCHAR2('{hexed_value}')
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df_curve = df.copy()

        df_curve['tenor_len'] = df_curve['vertex'].apply(lambda x: int(x.replace('M', '')))
        df_curve['rate'] = df_curve['rate'].apply(lambda x: x / 100)

        df_curve = df_curve[['tenor_len', 'rate']].sort_values('tenor_len').reset_index(drop=True)

        return df_curve