import server
from server.lib.sub_module import easily_used, BmCurve
from server.lib import market_data, pricing
import pandas as pd
from functools import reduce
from tqdm import tqdm
from multiprocessing import Pool
from server.db.ficc_sql import execute, read_sql
import pickle
from datetime import timedelta
from server.db.query_pkg.fic_numeric_pack import FicNumericPack


class Bds_CalcRisk:

    def __init__(self, close_date):

        self.close_date = close_date
        # self.cls_bm_curve = BmCurve(self.close_date)

        self.risk_type = "DELTA"

        self.dict_trade_type = {
            "KRW_SWAP_CD3M": [0, 13]
            , "USD_SWAP_SOFR": [3, 4]
            , "KRWUSD_CCS_3F_SOFR": [1, 2]
            , "KRWUSD_CCS_3L_SOFR": [1, 2]
        }

        self.ccy_build_curve_id = {
            "KRW": "KRW_SWAP_CD3M"
            , "USD": "USD_SWAP_SOFR"
            , "EUR": 'EUR_SWAP_ESTR'
            , "JPY": 'JPY_SWAP_TONA'
            , "CNH": 'CNY_SWAP_LIBOR'
            , "KRWUSD": {
                "DELTA": "KRWUSD_CCS_3L_SOFR"
                , "THETA": "KRWUSD_CCS_3L_SOFR"  # FX-SWAP 에서는 swap_point dcf를 쓰는 것이 좀 더 정확하다.
                , "CARRY,ROLLING": "KRWUSD_CCS_3L_SOFR"  # FX-SWAP 에서는 swap_point dcf를 쓰는 것이 좀 더 정확하다.
            }
            , "KRWEUR": {'CARRY,ROLLING': 'EURUSD_CCS_ESTR_SOFR'}
            , "KRWJPY": {'CARRY,ROLLING': 'JPYUSD_CCS_TONA_SOFR'}
            , "KRWCNH": {'CARRY,ROLLING': 'CNHUSD_CCS_LIBOR_SOFR'}
        }

        self.ccy_curve_id = {
            "KRW": "KRWQ3L"
            , "USD": "USDASFR"
            , "KRWUSD": "KRWUSD3LSFR"
        }

        query = f'''
        select * from mmkt_curve_member
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        self.df_mmkt_curve_member = df.copy()

    def get_df_acc_bond(self, list_bond_code, t_date, day_add, cal_type="MktConv"):

        # 1. bond_info
        df_bond_info = easily_used.get_bond_info(t_date, True)
        df_bond_info = df_bond_info.loc[df_bond_info["bond_code"].isin(list_bond_code)]

        # 2. 쿠폰 스케줄
        df_bond_cpn = easily_used.get_bond_cpn_all(self.close_date)
        df_bond_cpn = df_bond_cpn[df_bond_cpn["bond_code"].isin(list_bond_code)].reset_index(drop=True)
        df_bond_cpn["fixing_rate"] = df_bond_cpn["fixing_rate"].fillna(0)

        q_ = []
        for bond_code in tqdm(list_bond_code):
            acc_int = pricing.get_acc_rate(bond_code, t_date, cal_type, df_bond_info, df_bond_cpn, day_add=day_add)

            q_.append(pd.DataFrame([bond_code, acc_int]).T)

        df = pd.concat(q_)
        df.columns = ["bond_code", "acc_int"]

        return df

    def get_df_pv_bond_x(self, list_bond_code, t_date, day_add, is_ytm_chg=False):
        """
        채권(KRW, USD) PV 연산 (Theta 용)
        """

        # 1. bond_info
        df_bond_info = easily_used.get_bond_info(t_date, True)
        df_bond_info = df_bond_info.loc[df_bond_info["bond_code"].isin(list_bond_code)]

        # 2. 쿠폰 스케줄
        df_bond_cpn = easily_used.get_bond_cpn_all(self.close_date)
        df_bond_cpn = df_bond_cpn[df_bond_cpn["bond_code"].isin(list_bond_code)].reset_index(drop=True)
        df_bond_cpn["fixing_rate"] = df_bond_cpn["fixing_rate"].fillna(0)

        q_ = []
        for bond_code in tqdm(list_bond_code):
            rate_id = df_bond_info.loc[df_bond_info["bond_code"] == bond_code, "rate_id"].values[0]
            ytm = pricing.get_ytm(bond_code, t_date, rate_id)

            ytm_chg = pricing.get_ytm_chg(bond_code, t_date, day_add, df_bond_info,
                                          self.cls_bm_curve) if is_ytm_chg else 0

            pv = pricing.get_pv_bond(bond_code, ytm + ytm_chg, t_date, df_bond_info, df_bond_cpn, day_add=day_add)

            q_.append(pd.DataFrame([bond_code, pv]).T)
        df = pd.concat(q_)
        df.columns = ["bond_code", "pv"]

        return df

    def get_df_pv_bond(self, df_bond_data, df_bond_cpn, t_date, day_add, ccy="KRW", shift_tenor=0, shift=0):
        """
        채권(KRW, USD) PV 연산
        """

        # 3. 쿠폰 PV 생성
        df_0 = df_bond_data[["bond_code", "fund_code", "ccy", "notional", "rate_id", "curve_id"]]
        df_1 = df_bond_cpn[
            ["bond_code", "start_date", "end_date", "pay_date", "day_cnt_basis", "add_margin", "fixing_rate"]]

        df_cpn_pv = pd.merge(left=df_0, right=df_1, on="bond_code", how="inner")

        # 각 bond_code 스케줄 쿠폰에 해당되는 pv를 산출
        df_cpn_pv["cvg"] = list(
            map(lambda start_date, end_date, dcb: FicNumericPack().getcvg(start_date, end_date, dcb=dcb),
                df_cpn_pv["start_date"],
                df_cpn_pv["end_date"], df_cpn_pv["day_cnt_basis"]))

        df_cpn_pv["dcf"] = list(
            map(lambda curve_id, end_date, ccy: server.api.get_curve(curve_id, t_date, day_add=day_add, shift=shift,
                                                                     shift_tenor_len=shift_tenor, curve_ccy=ccy,
                                                                     is_delta=True).get_dcf(end_date),
                df_cpn_pv["curve_id"],
                df_cpn_pv["end_date"], df_cpn_pv["ccy"])
        )

        df_cpn_pv["cpn_pv"] = df_cpn_pv["notional"] * (df_cpn_pv["fixing_rate"] + df_cpn_pv["add_margin"]) * df_cpn_pv[
            "cvg"] * df_cpn_pv["dcf"]

        # 4. notional_pv 생성
        # 각 bond_code 스케줄 마지막 pay_date에 해당되는 dcf를 notional 에 곱해준다.
        df_notional_pv = df_cpn_pv.groupby(["bond_code", "fund_code"]).agg(
            {"notional": "min", "dcf": "min"}).reset_index(drop=False)
        df_notional_pv["notional_pv"] = df_notional_pv["notional"] * df_notional_pv["dcf"]

        df_cpn_pv = df_cpn_pv.groupby(["bond_code", "fund_code", "curve_id"]).sum().reset_index(drop=False)[
            ["bond_code", "fund_code", "curve_id", "cpn_pv"]]

        # 5. merge
        df = pd.merge(left=df_cpn_pv, right=df_notional_pv, on=["bond_code", "fund_code"], how="left")

        df["pv"] = df["cpn_pv"] + df["notional_pv"]

        df = df[["bond_code", "fund_code", "curve_id", "pv"]]

        return df

    def get_df_pv_cpstb(self, list_bond_code, t_date, day_add, is_ytm_chg=False):
        """
        CP/STB PV 연산
        """

        # 1. bond_info
        df_bond_info = easily_used.get_bond_info(t_date, True)
        df_bond_info = df_bond_info.loc[df_bond_info["bond_code"].isin(list_bond_code)]

        # 2. 쿠폰 스케줄
        df_bond_cpn = easily_used.get_bond_cpn_all(self.close_date)
        df_bond_cpn = df_bond_cpn[df_bond_cpn["bond_code"].isin(list_bond_code)].reset_index(drop=True)
        df_bond_cpn["fixing_rate"] = df_bond_cpn["fixing_rate"].fillna(0)

        q_ = []
        for bond_code in tqdm(list_bond_code):
            ytm = pricing.get_ytm(bond_code, t_date, "CPSTB", p_df_bond_info=df_bond_info)
            ytm_chg = pricing.get_ytm_chg(bond_code, t_date, day_add, df_bond_info,
                                          self.cls_bm_curve) if is_ytm_chg else 0
            pv = pricing.get_pv_bond(bond_code, ytm + ytm_chg, t_date, df_bond_info, df_bond_cpn, day_add=day_add)

            q_.append(pd.DataFrame([bond_code, pv]).T)
        df = pd.concat(q_)
        df.columns = ["bond_code", "pv"]

        return df

    def get_df_pv_funding(self, df_funding_book, t_date, day_add, ccy, shift_tenor=0, shift=0):

        """
        가상채권 연산
        """

        if ccy == "KRW":
            build_curve_id = "KRW_SWAP_CD3M"
        elif ccy == "USD":
            build_curve_id = "USD_SWAP_SOFR"
        else:
            build_curve_id = "KRW_SWAP_CD3M"

        cls_swap_curve = server.api.get_curve(build_curve_id, close_date=t_date, day_add=day_add,
                                              shift_tenor_len=shift_tenor, shift=shift)

        df = pricing.get_funding_book_pv(cls_swap_curve, df_funding_book, ccy)
        df = df[["asset_code", "pv"]]
        df.columns = ["bond_code", "pv"]

        return df

    def get_df_pv_cp_funding(self, df_cp_funding, t_date, day_add, shift_tenor=0, shift=0):

        cls_swap_curve = server.api.get_curve("KRW_SWAP_CD3M", close_date=t_date, day_add=day_add,
                                              shift_tenor_len=shift_tenor, shift=shift)

        df = pricing.get_cp_funding_pv(cls_swap_curve, df_cp_funding)
        df.columns = ["bond_code", "pv"]

        return df

    def get_df_pv_longterm_rp(self, df_longterm_rp, t_date, day_add, shift_tenor=0, shift=0):

        cls_swap_curve = server.api.get_curve("USD_SWAP_SOFR", close_date=t_date, day_add=day_add,
                                              shift_tenor_len=shift_tenor, shift=shift)

        df = pricing.get_longterm_rp_pv(cls_swap_curve, df_longterm_rp)
        df.columns = ["bond_code", "pv"]

        return df

    def get_df_tsy_future(self, df_fut_book, t_date, day_add, ccy, shift_tenor=0, shift=0):

        """
        국채 선물 PV
        """

        if ccy == "KRW":
            build_curve_id = "KRWTSY"
        elif ccy == "USD":
            build_curve_id = "USDTSY"
        else:
            raise

        cls_swap_curve = server.api.curves.get_curve(build_curve_id, close_date=t_date,
                                                     day_add=day_add, is_delta=True,
                                                     shift_tenor_len=shift_tenor, shift=shift,
                                                     curve_ccy=ccy)

        df = pricing.get_tsy_future(cls_swap_curve, df_fut_book, t_date, ccy=ccy)

        df["curve_id"] = build_curve_id
        df = df[["bond_code", "fund_code", "curve_id", "pv"]]

        return df

    def get_df_pv_irs(self, df_swap_trade, df_swap_sch, t_date, day_add, ccy, shift_tenor=0, shift=0):

        """
        IRS 연산
        """

        build_curve_id = self.ccy_build_curve_id[ccy]

        list_asset_code = df_swap_trade.loc[
            df_swap_trade["trade_type"].isin(self.dict_trade_type[build_curve_id]), "asset_code"].to_list()

        cls_swap_curve = server.api.get_curve(build_curve_id, close_date=t_date, day_add=day_add,
                                              shift_tenor_len=shift_tenor, shift=shift)
        df = pricing.get_irs_pv(cls_swap_curve, list_asset_code, df_swap_sch, self.close_date)
        df = df.groupby(["asset_code", "ccy"]).sum()["pv"].reset_index(drop=False)

        df = df[["asset_code", "pv"]]
        df.columns = ["bond_code", "pv"]

        return df

    def get_df_pv_ccs(self, df_swap_trade, df_swap_sch, t_date, day_add, ccy, ccy2, shift_tenor=0, shift=0,
                      std_ccy=None, asset_type="CCS"):

        """
        CCS 연산
         . ccy2 를 튕기는 경우, CCS instrument 의 tenor 구성과 달라 잘못된 delta가 산출된다.
         . 따라서, ccy2를 튕기는 경우 is_delta=True 를 통해 tenor 구성을 일치 시켜야 한다.
        """

        build_curve_id = self.ccy_build_curve_id[ccy + ccy2][self.risk_type]
        build_curve_id_0 = self.ccy_build_curve_id[ccy]
        build_curve_id_1 = self.ccy_build_curve_id[ccy2]

        # USDIRS 인 경우
        if asset_type == "IRS":
            list_asset_code = df_swap_trade.loc[
                df_swap_trade["trade_type"].isin(self.dict_trade_type[build_curve_id_1]), "asset_code"].to_list()
        # CCS 인 경우
        else:
            list_asset_code = df_swap_trade.loc[
                df_swap_trade["trade_type"].isin(self.dict_trade_type[build_curve_id]), "asset_code"].to_list()
        # shift 기준 통화별 커브 초기화
        if std_ccy == ccy:
            cls_swap_curve_crs = server.api.get_curve(build_curve_id, t_date, day_add=day_add,
                                                      shift_tenor_len=shift_tenor,
                                                      shift=shift, std_ccy=std_ccy)
            cls_swap_curve_irs_ccy0 = server.api.get_curve(build_curve_id_0, t_date, day_add=day_add,
                                                           shift_tenor_len=shift_tenor,
                                                           shift=shift, std_ccy=std_ccy)
            cls_swap_curve_irs_ccy1 = server.api.get_curve(build_curve_id_1, t_date, day_add=day_add, is_delta=True)
        elif std_ccy == ccy2:
            cls_swap_curve_crs = server.api.get_curve(build_curve_id, t_date, day_add=day_add,
                                                      shift_tenor_len=shift_tenor,
                                                      shift=shift, std_ccy=std_ccy)
            cls_swap_curve_irs_ccy0 = server.api.get_curve(build_curve_id_0, t_date, day_add=day_add)
            cls_swap_curve_irs_ccy1 = server.api.get_curve(build_curve_id_1, t_date, day_add=day_add,
                                                           shift_tenor_len=shift_tenor,
                                                           shift=shift, std_ccy=std_ccy, is_delta=True)
        elif std_ccy == ccy + ccy2:
            cls_swap_curve_crs = server.api.get_curve(build_curve_id, t_date, day_add=day_add,
                                                      shift_tenor_len=shift_tenor,
                                                      shift=shift, std_ccy=std_ccy, is_delta=True)
            cls_swap_curve_irs_ccy0 = server.api.get_curve(build_curve_id_0, t_date, day_add=day_add)
            cls_swap_curve_irs_ccy1 = server.api.get_curve(build_curve_id_1, t_date, day_add=day_add, is_delta=True)
        else:
            cls_swap_curve_crs = server.api.get_curve(build_curve_id, t_date, day_add=day_add)
            cls_swap_curve_irs_ccy0 = server.api.get_curve(build_curve_id_0, t_date, day_add=day_add)
            cls_swap_curve_irs_ccy1 = server.api.get_curve(build_curve_id_1, t_date, day_add=day_add)

        df = pricing.get_crs_pv(cls_swap_curve_crs, cls_swap_curve_irs_ccy0, cls_swap_curve_irs_ccy1,
                                list_asset_code, df_swap_sch, t_date, ccy_0=ccy, ccy_1=ccy2)
        df = df.groupby(["asset_code", "ccy"]).sum()["pv"].reset_index(drop=False)

        df = df[["asset_code", "ccy", "pv"]]
        df.columns = ["bond_code", "ccy", "pv"]

        return df

    def get_df_pv_fx_swap(self, df_ccy_trade, t_date, day_add, ccy, ccy2, shift_tenor=0, shift=0, std_ccy=None):

        """
        FX-SWAP 연산
        """

        build_curve_id = self.ccy_build_curve_id[ccy + ccy2][self.risk_type]
        build_curve_id_0 = self.ccy_build_curve_id[ccy]
        build_curve_id_1 = self.ccy_build_curve_id[ccy2]

        # shift 기준 통화별 커브 초기화
        if std_ccy == ccy:
            cls_swap_curve_crs = server.api.get_curve(build_curve_id, t_date, day_add=day_add,
                                                      shift_tenor_len=shift_tenor,
                                                      shift=shift, std_ccy=std_ccy)
            cls_swap_curve_irs_ccy0 = server.api.get_curve(build_curve_id_0, t_date, day_add=day_add,
                                                           shift_tenor_len=shift_tenor,
                                                           shift=shift, std_ccy=std_ccy)
        elif std_ccy == ccy2:
            cls_swap_curve_crs = server.api.get_curve(build_curve_id, t_date, day_add=day_add,
                                                      shift_tenor_len=shift_tenor,
                                                      shift=shift, std_ccy=std_ccy)
            cls_swap_curve_irs_ccy0 = server.api.get_curve(build_curve_id_0, t_date, day_add=day_add)

        elif std_ccy == ccy + ccy2:
            cls_swap_curve_crs = server.api.get_curve(build_curve_id, t_date, day_add=day_add,
                                                      shift_tenor_len=shift_tenor,
                                                      shift=shift, std_ccy=std_ccy)
            cls_swap_curve_irs_ccy0 = server.api.get_curve(build_curve_id_0, t_date, day_add=day_add)
        else:
            cls_swap_curve_crs = server.api.get_curve(build_curve_id, t_date, day_add=day_add)
            cls_swap_curve_irs_ccy0 = server.api.get_curve(build_curve_id_0, t_date, day_add=day_add)

        df = pricing.get_fx_swap_pv(cls_swap_curve_crs, cls_swap_curve_irs_ccy0, df_ccy_trade)
        df = pd.concat([df[["asset_code", "ccy", "ccy_amt_pv"]].rename(columns={"ccy_amt_pv": "pv"}),
                        df[["asset_code", "ccy2", "ccy2_amt_pv"]].rename(
                            columns={"ccy2_amt_pv": "pv", "ccy2": "ccy"})])

        df = df[["asset_code", "ccy", "pv"]]
        df.columns = ["bond_code", "ccy", "pv"]

        return df

    def get_df_pv_fx_future(self, df_bond_trade, t_date, day_add, ccy, ccy2):

        """
        FX-SWAP 연산
        """

        build_curve_id = self.ccy_build_curve_id[ccy + ccy2][self.risk_type]
        build_curve_id_0 = self.ccy_build_curve_id[ccy]

        cls_swap_curve_crs = server.api.get_curve(build_curve_id, t_date, day_add=day_add)
        cls_swap_curve_irs = server.api.get_curve(build_curve_id_0, t_date, day_add=day_add)

        f0 = market_data.get_rate(t_date, ccy + ccy2, is_ccy_basic=False)

        df = df_bond_trade.copy()
        df["pv"] = 0

        for i, rows in df.iterrows():
            mty_date = rows["mty_date"]
            notional = rows["notional"]

            dcf_ccs = cls_swap_curve_crs.get_dcf(mty_date)
            dcf_irs = cls_swap_curve_irs.get_dcf(mty_date)

            eval_amt = (f0 * dcf_ccs / dcf_irs) * notional

            df.loc[i, "pv"] = eval_amt

        return df

    def get_df_risk_value(self, df_0, df_1, is_cc=False):

        if is_cc:
            # 이종통화 상품인 경우
            df_risk_value = pd.merge(left=df_1, right=df_0, on=["bond_code", "ccy"])
            df_risk_value["risk_value"] = (df_risk_value["pv_x"] - df_risk_value["pv_y"])
            df_risk_value = df_risk_value[["bond_code", "ccy", "risk_value"]]
        else:
            if 'curve_id' in list(df_0.columns):
                df_risk_value = pd.merge(left=df_1, right=df_0, on=["bond_code", "fund_code", "curve_id"])
                df_risk_value["risk_value"] = (df_risk_value["pv_x"] - df_risk_value["pv_y"])
                df_risk_value = df_risk_value[["bond_code", "fund_code", "curve_id", "risk_value"]]

            elif 'fund_code' in list(df_0.columns):
                df_risk_value = pd.merge(left=df_1, right=df_0, on=["bond_code", "fund_code"])
                df_risk_value["risk_value"] = (df_risk_value["pv_x"] - df_risk_value["pv_y"])
                df_risk_value = df_risk_value[["bond_code", "fund_code", "risk_value"]]

            else:
                df_risk_value = pd.merge(left=df_1, right=df_0, on="bond_code")
                df_risk_value["risk_value"] = (df_risk_value["pv_x"] - df_risk_value["pv_y"])
                df_risk_value = df_risk_value[["bond_code", "risk_value"]]

        return df_risk_value

    def get_df_acc_int(self, list_bond_code, cal_type="MktConv"):

        # 1. 경과이자(AccruedInt), PV(T), PV(T+1)
        df_0 = self.get_df_acc_bond(list_bond_code, self.close_date, 0, cal_type=cal_type)
        df_1 = self.get_df_acc_bond(list_bond_code, self.close_date, 1, cal_type=cal_type)

        # 2. Theta_acc_int = PV(T+1) - PV(T)
        df_acc_int = pd.merge(left=df_1, right=df_0, on="bond_code")
        df_acc_int["theta_acc_int"] = (df_acc_int["acc_int_x"] - df_acc_int["acc_int_y"])
        df_acc_int = df_acc_int[["bond_code", "theta_acc_int"]]

        return df_acc_int

    def get_theta_bond(self, ccy, asset_type, theta_type="THETA"):

        if asset_type == "BOND":
            asset_type_cd = 1
        elif asset_type == "CPSTB":
            asset_type_cd = 2
        elif asset_type == "DP":
            asset_type_cd = 6
        elif asset_type == "USD_F":
            asset_type_cd = 6
        elif asset_type == "REPO":
            asset_type_cd = 11
        else:
            raise

        df_bond_book = easily_used.get_bond_book(self.close_date, is_only_ficc=True, ccy=ccy, asset_type=asset_type_cd)

        list_bond_code = df_bond_book["bond_code"].unique()
        if len(list_bond_code) == 0:
            return None

        # T+0, T+1 평가 데이터 생성
        # 1-1. 일반 채권
        if asset_type in ["BOND"]:
            df_0 = self.get_df_pv_bond_x(list_bond_code, self.close_date, 0, is_ytm_chg=False)

            if theta_type == "THETA":
                df_1 = self.get_df_pv_bond_x(list_bond_code, self.close_date, 1, is_ytm_chg=True)
            elif theta_type == "CARRY":
                df_1 = self.get_df_pv_bond_x(list_bond_code, self.close_date, 1, is_ytm_chg=False)
            elif theta_type == "ROLLING":
                df_1 = self.get_df_pv_bond_x(list_bond_code, self.close_date, 0, is_ytm_chg=True)
            else:
                raise
        # 1-2. CP/STB 전단채
        elif asset_type in ["CPSTB"]:
            df_0 = self.get_df_pv_cpstb(list_bond_code, self.close_date, 0)
            if theta_type == 'THETA':
                df_1 = self.get_df_pv_cpstb(list_bond_code, self.close_date, 1, is_ytm_chg=True)
            elif theta_type == "CARRY":
                df_1 = self.get_df_pv_cpstb(list_bond_code, self.close_date, 1)
            elif theta_type == 'ROLLING':
                df_1 = self.get_df_pv_cpstb(list_bond_code, self.close_date, 0, is_ytm_chg=True)

        # 1-3. 예금 or RP (경과 이자만 발생)
        elif asset_type in ["DP", "REPO"]:
            df_0 = self.get_df_acc_bond(list_bond_code, self.close_date, 0).rename(columns={"acc_int": "pv"})
            df_1 = self.get_df_acc_bond(list_bond_code, self.close_date, 1).rename(columns={"acc_int": "pv"})
        else:
            raise

        # 1. 외화채권
        if (ccy == "USD") & (asset_type == "BOND"):
            """
            USD 채권 평가 방식
            ( * 평가 방식이 복잡스럽다..)

            국내 채권처럼 dirty를 구하는 방식으로 진행하는 것이 Market Convention에 부합하나..
            BizOne 에서 평가하는 방식은 이와 다르다.

            BizOne 평가방식은 KAP 로부터 CleanPrice를 받고, AccInterest를 연산해 둘을 더한다.
             * Dirty = CleanPrice + AccInterest

            위와 같은 평가 방식이기 때문에 Theta 연산도 상이하게 진행된다.
             * Theta = CleanPrice(Theta) + AccInterest(Theta)

            CleanPrice(Theta) - BizOne
             - CleanPrice = Dirty - Acc
             - CleanPrice(Th) = Dirty(Th) - ACC(Th)
             - Dirty(Th)는 기존 로직으로 연산
             - ACC(Th)는 BizOne 방식으로 연산

             - 정상_ACC
               - 30/360 방식
               - Bloomberg, YAS 화면서 결과값 확인 가능

             - 비정_ACC
               - ACT/365
               - 주말/공휴일 땡겨서 산정
               - 주말/공휴일 중간에 월말이 껴있다면 잘라서 산정

            """

            q_ = [self.get_df_risk_value(df_0, df_1).rename(columns={"risk_value": "theta_dirty"}),
                  self.get_df_acc_int(list_bond_code, cal_type="MktConv").rename(columns={"theta": "theta_dirty"}),
                  self.get_df_acc_int(list_bond_code, cal_type="BizOne").rename(columns={"theta": "theta_dirty"})]

            df_theta = reduce(lambda x, y: pd.merge(left=x, right=y, on="bond_code", how="left"), q_)
            df_theta["risk_value"] = df_theta["theta_dirty"] - df_theta["theta_acc_int_x"] + df_theta["theta_acc_int_y"]
        # 2. 이외
        else:
            df_theta = self.get_df_risk_value(df_0, df_1)

        return df_theta

    def get_risk_irs(self, ccy, day_add=0, shift_tenor=0, shift=0, only_main_curve=False):

        """
        USD-IRS 같은 경우에 ccs 커브까지 활용해서 risk를 연산한다.
        Theta는 각 커브를 day_add 해서 구해야하는데, ccs day_add 에 대한 risk 노출은 미미하므로 theta 연산에 대해서는 임시로 USD-IRS 커브만 활용한다.

        :param ccy:
        :param day_add:
        :param shift_tenor:
        :param shift:
        :param only_main_curve:
        :return:
        """

        # swap 거래(보유) 및 swap schedule 초기화(KRWIRS는 채운부도 필요!)
        if ccy == 'KRW':
            df_swap_trade = easily_used.get_swap_trade(self.close_date, is_ficc_fund=False)
            df_swap_sch = easily_used.get_swap_sch(self.close_date, is_ficc_fund=False)
        else:
            df_swap_trade = easily_used.get_swap_trade(self.close_date, is_ficc_fund=True)
            df_swap_sch = easily_used.get_swap_sch(self.close_date, is_ficc_fund=True)

        if len(df_swap_trade) == 0:
            return None

        # T+0, T+1 평가 데이터 생성
        if only_main_curve:
            df_0 = self.get_df_pv_irs(df_swap_trade, df_swap_sch, self.close_date, 0, ccy)
            df_1 = self.get_df_pv_irs(df_swap_trade, df_swap_sch, self.close_date, day_add, ccy,
                                      shift_tenor=shift_tenor, shift=shift)
        else:
            if ccy == "USD":
                df_0 = self.get_df_pv_ccs(df_swap_trade, df_swap_sch, self.close_date, 0, "KRW", ccy, asset_type="IRS")
                df_1 = self.get_df_pv_ccs(df_swap_trade, df_swap_sch, self.close_date, day_add, "KRW", ccy,
                                          shift_tenor=shift_tenor, shift=shift, asset_type="IRS")
            else:
                df_0 = self.get_df_pv_irs(df_swap_trade, df_swap_sch, self.close_date, 0, ccy)
                df_1 = self.get_df_pv_irs(df_swap_trade, df_swap_sch, self.close_date, day_add, ccy,
                                          shift_tenor=shift_tenor, shift=shift)

        # Risk 생성
        df_risk = self.get_df_risk_value(df_0, df_1)

        return df_risk

    def get_risk_bond(self, ccy, day_add=0, shift_tenor=0, shift=0, asset_type=1, is_frn=False):

        """
        USD-IRS 같은 경우에 ccs 커브까지 활용해서 risk를 연산한다.
        Theta는 각 커브를 day_add 해서 구해야하는데, ccs day_add 에 대한 risk 노출은 미미하므로 theta 연산에 대해서는 임시로 USD-IRS 커브만 활용한다.

        :param ccy:
        :param day_add:
        :param shift_tenor:
        :param shift:
        :param only_main_curve:
        :return:
        """

        # 1. 채권 book
        if is_frn:
            df_bond_data = easily_used.get_bond_data(self.close_date, asset_type)
            df_bond_data = df_bond_data[df_bond_data.ccy == ccy]
            df_bond_data = df_bond_data[df_bond_data["rate_id"] != "FIXED"]
        else:
            df_bond_data = easily_used.get_bond_data(self.close_date, asset_type)
            df_bond_data = df_bond_data[df_bond_data.ccy == ccy]
            # df_bond_data = df_bond_data[df_bond_data["rate_id"] == "FIXED"]

        if df_bond_data is None:
            return None

        # 채권 리스트
        list_bond_code = df_bond_data["bond_code"].to_list()
        print(list_bond_code)

        # EXOTIC_BOND 제외
        query = f''' select * from FIC_EXOTIC_PRODUCT '''
        df = pd.read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        list_bond_code = list(set(list_bond_code) - set(df["asset_code"]))

        # 2. 쿠폰 스케줄
        df_bond_cpn = easily_used.get_bond_cpn_all(self.close_date)
        df_bond_cpn = df_bond_cpn[df_bond_cpn["bond_code"].isin(list_bond_code)].reset_index(drop=True)
        # 2-1. REPO 인 경우, 예외처리(변동금리 쿠폰이 'FIXED'로 오기입 된 상황)
        if asset_type == 11:
            df_bond_info = easily_used.get_bond_info(self.close_date, True)
            df_bond_cpn = pd.merge(left=df_bond_cpn, right=df_bond_info[["bond_code", "cpn_type"]], on="bond_code",
                                   how="left")
            df_bond_cpn.loc[
                (df_bond_cpn["cpn_type"] == 2) & (df_bond_cpn["rate_id"] == "FIXED"), "rate_id"] = "USDSOFRON"

        if is_frn:

            df = df_bond_cpn[(df_bond_cpn["rate_id"] != "FIXED") & (df_bond_cpn["fixing_date"] > self.close_date)]

            # 3-1. 변동금리(r) fixing_rate 산출
            df_bond_cpn_r0 = df_bond_cpn.copy()
            cls_swap_curve = server.api.get_curve(self.ccy_build_curve_id[ccy], self.close_date, curve_ccy=ccy,
                                                  is_delta=True)
            df_bond_cpn_r0.loc[
                (df_bond_cpn_r0["rate_id"] != "FIXED") & (
                            df_bond_cpn_r0["fixing_date"] > self.close_date), "fixing_rate"] = \
                list(map(lambda start_date, end_date: cls_swap_curve.get_flt_rate(start_date, end_date),
                         df["start_date"],
                         df["end_date"]))
            # test 2
            for _, row in df_bond_cpn_r0.iterrows():
                if row['rate_id'] == "KRWQ3L10Y":
                    df_bond_cpn_r0.at[_, "fixing_rate"] = cls_swap_curve.get_par_swap_by_tenor(row["start_date"], '10Y',
                                                                                               4)

            # 3-2. 변동금리(r+1) fixing_rate 산출
            df_bond_cpn_r1 = df_bond_cpn.copy()
            cls_swap_curve = server.api.get_curve(self.ccy_build_curve_id[ccy], self.close_date, curve_ccy=ccy,
                                                  is_delta=True, shift_tenor_len=shift_tenor, shift=shift)
            df_bond_cpn_r1.loc[
                (df_bond_cpn_r1["rate_id"] != "FIXED") & (
                        df_bond_cpn_r1["fixing_date"] > self.close_date), "fixing_rate"] = \
                list(map(lambda start_date, end_date: cls_swap_curve.get_flt_rate(start_date, end_date),
                         df["start_date"],
                         df["end_date"]))
            # 테스트 시작
            for _, row in df_bond_cpn_r1.iterrows():
                if row['rate_id'] == "KRWQ3L10Y":
                    df_bond_cpn_r1.at[_, "fixing_rate"] = cls_swap_curve.get_par_swap_by_tenor(row["start_date"], '10Y',
                                                                                               4)
                    # print('2',df_bond_cpn_r1.at[_,"fixing_rate"])

            # T+0, T+1 평가 데이터 생성
            df_0 = self.get_df_pv_bond(df_bond_data, df_bond_cpn_r0, self.close_date, day_add=0, ccy=ccy)
            df_1 = self.get_df_pv_bond(df_bond_data, df_bond_cpn_r1, self.close_date, day_add=day_add, ccy=ccy)

        else:

            # 3. 변동 금리 fixing_rate 산출
            df = df_bond_cpn[(df_bond_cpn["rate_id"] != "FIXED") & (df_bond_cpn["fixing_date"] > self.close_date)]
            cls_swap_curve = server.api.get_curve(self.ccy_build_curve_id[ccy], self.close_date, curve_ccy=ccy,
                                                  is_delta=True)

            df_bond_cpn.loc[
                (df_bond_cpn["rate_id"] != "FIXED") & (df_bond_cpn["fixing_date"] > self.close_date), "fixing_rate"] = \
                list(map(lambda start_date, end_date: cls_swap_curve.get_flt_rate(start_date, end_date),
                         df["start_date"],
                         df["end_date"]))

            # T+0, T+1 평가 데이터 생성
            df_0 = self.get_df_pv_bond(df_bond_data, df_bond_cpn, self.close_date, day_add=0, ccy=ccy)
            df_1 = self.get_df_pv_bond(df_bond_data, df_bond_cpn, self.close_date, day_add=day_add, ccy=ccy,
                                       shift_tenor=shift_tenor, shift=shift)

            if shift_tenor == 'ALL' and asset_type == 1:
                df_0 = pd.merge(left=df_0, right=df_bond_data, on=["bond_code", "fund_code"], how="left",
                                suffixes=('', '_df2'))
                df_0['ytm'] = list(
                    map(lambda bond_code: pricing.get_ytm(bond_code, self.close_date), df_0['bond_code']))
                df_0['pv'] = list(map(lambda bond_code, ytm, notional: notional * pricing.get_pv_bond(bond_code, ytm,
                                                                                                      self.close_date),
                                      df_0['bond_code'], df_0['ytm'], df_0['notional']))

                df_1['pv'] = list(
                    map(lambda bond_code, ytm, notional: notional * pricing.get_pv_bond(bond_code, ytm + 0.0001,
                                                                                        self.close_date),
                        df_0['bond_code'], df_0['ytm'], df_0['notional']))

        # Risk 생성
        df_risk = self.get_df_risk_value(df_0, df_1)

        return df_risk

    def get_risk_vbond(self, ccy, day_add=0, shift_tenor=0, shift=0, risk_type='DELTA'):

        """
        USD-IRS 같은 경우에 ccs 커브까지 활용해서 risk를 연산한다.
        Theta는 각 커브를 day_add 해서 구해야하는데, ccs day_add 에 대한 risk 노출은 미미하므로 theta 연산에 대해서는 임시로 USD-IRS 커브만 활용한다.

        :param ccy:
        :param day_add:
        :param shift_tenor:
        :param shift:
        :param only_main_curve:
        :return:
        """
        if risk_type == "DELTA":
            # 1. 가상 채권 book
            df_funding_book = easily_used.get_funding_book(self.close_date)
            df_funding_book = df_funding_book[df_funding_book["ccy"] == ccy].reset_index(drop=True)

            if len(df_funding_book) == 0:
                return None

            # T+0, T+1 평가 데이터 생성
            df_0 = self.get_df_pv_funding(df_funding_book, self.close_date, 0, ccy)
            df_1 = self.get_df_pv_funding(df_funding_book, self.close_date, day_add=day_add, ccy=ccy,
                                          shift_tenor=shift_tenor,
                                          shift=shift)

            # Risk 생성
            df_risk = self.get_df_risk_value(df_0, df_1)
        elif risk_type in ["THETA", "CARRY"]:
            df_funding_book = easily_used.get_funding_book(self.close_date)
            df_funding_book = df_funding_book[df_funding_book["ccy"] == ccy].reset_index(drop=True)

            q_ = []
            date_cls = easily_used.get_date_cls("KRW")
            end_date = date_cls.day_add(pd.to_datetime(self.close_date), 1, flag=1)
            for _, rows in df_funding_book.iterrows():
                risk_value = rows["funding_amt"] * (rows["fixing_rate"] + rows["add_margin"]) * FicNumericPack().getcvg(
                    self.close_date,
                    end_date, dcb=1)
                q_.append(pd.DataFrame([[rows["asset_code"], risk_value]]))

            df_risk = pd.concat(q_)
            df_risk.columns = ["bond_code", "risk_value"]
        else:
            df_risk = None
        return df_risk

    def get_risk_cp_funding(self, ccy, day_add=0, shift_tenor=0, shift=0, risk_type='DELTA'):

        """
        USD-IRS 같은 경우에 ccs 커브까지 활용해서 risk를 연산한다.
        Theta는 각 커브를 day_add 해서 구해야하는데, ccs day_add 에 대한 risk 노출은 미미하므로 theta 연산에 대해서는 임시로 USD-IRS 커브만 활용한다.

        :param ccy:
        :param day_add:
        :param shift_tenor:
        :param shift:
        :param only_main_curve:
        :return:
        """

        # 1. cp_funding book
        df_cp_funding = easily_used.get_cp_funding(self.close_date)

        if len(df_cp_funding) == 0:
            return None

        if risk_type == "DELTA":
            # T+0, T+1 평가 데이터 생성
            df_0 = self.get_df_pv_cp_funding(df_cp_funding, self.close_date, 0, ccy)
            df_1 = self.get_df_pv_cp_funding(df_cp_funding, self.close_date, day_add=day_add,
                                             shift_tenor=shift_tenor,
                                             shift=shift)

            # Risk 생성
            df_risk = self.get_df_risk_value(df_1, df_0)

        elif risk_type in ["THETA", "CARRY"]:

            q_ = []
            date_cls = easily_used.get_date_cls("KRW")
            end_date = date_cls.day_add(pd.to_datetime(self.close_date), 1, flag=1)
            for _, rows in df_cp_funding.iterrows():
                risk_value = (-1) * rows["notional"] * rows["issue_rate"] * FicNumericPack().getcvg(self.close_date,
                                                                                                    end_date, dcb=1)
                q_.append(pd.DataFrame([[rows["bond_code"], risk_value]]))

            df_risk = pd.concat(q_)
            df_risk.columns = ["bond_code", "risk_value"]

        return df_risk

    def get_theta_borrowing(self):
        date_cls = easily_used.get_date_cls("KRW")
        end_date = date_cls.day_add(pd.to_datetime(self.close_date), 1, flag=1)
        calc_days = FicNumericPack().getcvg(self.close_date, end_date, dcb=1)
        df_risk = easily_used.get_borrowing_theta(self.close_date)
        df_risk['risk_value'] = df_risk['risk_value'] * calc_days * 365
        return df_risk

    def get_risk_longterm_rp(self, ccy, day_add=0, shift_tenor=0, shift=0, risk_type='DELTA'):

        """
        USD-IRS 같은 경우에 ccs 커브까지 활용해서 risk를 연산한다.
        Theta는 각 커브를 day_add 해서 구해야하는데, ccs day_add 에 대한 risk 노출은 미미하므로 theta 연산에 대해서는 임시로 USD-IRS 커브만 활용한다.

        :param ccy:
        :param day_add:
        :param shift_tenor:
        :param shift:
        :param only_main_curve:
        :return:
        """

        # 1. cp_funding book
        df_longterm_rp = easily_used.get_longterm_rp(self.close_date)

        if len(df_longterm_rp) == 0:
            return None

        if risk_type == "DELTA":
            # T+0, T+1 평가 데이터 생성
            df_0 = self.get_df_pv_longterm_rp(df_longterm_rp, self.close_date, 0, ccy)
            df_1 = self.get_df_pv_longterm_rp(df_longterm_rp, self.close_date, day_add=day_add,
                                              shift_tenor=shift_tenor,
                                              shift=shift)

            # Risk 생성
            df_risk = self.get_df_risk_value(df_1, df_0)

        return df_risk

    def get_risk_tsy_future(self, ccy, day_add=0, shift_tenor=0, shift=0):

        """
        USD-IRS 같은 경우에 ccs 커브까지 활용해서 risk를 연산한다.
        Theta는 각 커브를 day_add 해서 구해야하는데, ccs day_add 에 대한 risk 노출은 미미하므로 theta 연산에 대해서는 임시로 USD-IRS 커브만 활용한다.

        :param ccy:
        :param day_add:
        :param shift_tenor:
        :param shift:
        :param only_main_curve:
        :return:
        """

        # 1. 국채 선물 book 생성
        df_fut_book = easily_used.get_fut_book(self.close_date, ccy=ccy)

        if len(df_fut_book) == 0:
            return None

        # T+0, T+1 평가 데이터 생성
        df_0 = self.get_df_tsy_future(df_fut_book, self.close_date, 0, ccy)
        df_1 = self.get_df_tsy_future(df_fut_book, self.close_date, day_add=day_add, ccy=ccy,
                                      shift_tenor=shift_tenor,
                                      shift=shift)

        # Risk 생성
        df_risk = self.get_df_risk_value(df_0, df_1)

        return df_risk

    def get_risk_ccs(self, ccy, ccy2, day_add=0, shift_tenor=0, shift=0, std_ccy=None, asset_type="CCS"):

        # swap 거래(보유) 및 swap schedule 초기화
        df_swap_trade = easily_used.get_swap_trade(self.close_date)
        df_swap_sch = easily_used.get_swap_sch(self.close_date)

        if len(df_swap_trade) == 0:
            return None

        # T+0, T+1 평가 데이터 생성
        df_0 = self.get_df_pv_ccs(df_swap_trade, df_swap_sch, self.close_date, 0, ccy, ccy2, std_ccy=std_ccy,
                                  asset_type=asset_type)
        df_1 = self.get_df_pv_ccs(df_swap_trade, df_swap_sch, self.close_date, day_add, ccy, ccy2,
                                  shift_tenor=shift_tenor, shift=shift, std_ccy=std_ccy, asset_type=asset_type)

        # Theta 생성
        df_risk = self.get_df_risk_value(df_0, df_1, is_cc=True)

        return df_risk

    def get_risk_fx_swap(self, ccy, ccy2, day_add=0, shift_tenor=0, shift=0, std_ccy=None):

        # swap 거래(보유) 및 swap schedule 초기화
        df_ccy_trade = easily_used.get_ccy_trade(self.close_date, trade_type='f', ccy=ccy, ccy2=ccy2)

        if len(df_ccy_trade) == 0:
            return None

        # T+0, T+1 평가 데이터 생성
        df_0 = self.get_df_pv_fx_swap(df_ccy_trade, self.close_date, 0, ccy, ccy2, std_ccy=std_ccy)
        df_1 = self.get_df_pv_fx_swap(df_ccy_trade, self.close_date, day_add, ccy, ccy2, shift_tenor=shift_tenor,
                                      shift=shift, std_ccy=std_ccy)

        # Theta 생성
        df_risk = self.get_df_risk_value(df_0, df_1, is_cc=True)

        return df_risk

    def mp_func_bond(self, input_list):

        list_rate_len = input_list[0]
        ccy = input_list[1]
        bucket_code = input_list[2]
        risk_type = input_list[3]
        asset_type = input_list[4]

        q_ = []
        for n, rate_len in enumerate(tqdm(list_rate_len)):

            if rate_len == "ALL":
                df_delta = self.get_risk_bond(ccy, shift_tenor=rate_len, shift=1, asset_type=asset_type)

                # FRN 채권 제거
                df_bond_data = easily_used.get_bond_data(self.close_date, 1)
                list_bond_code = df_bond_data.loc[df_bond_data["rate_id"] != "FIXED", "bond_code"].to_list()

                df_delta = df_delta[~df_delta["bond_code"].isin(list_bond_code)]

                df_delta["curve_id"] = "YTM"
                df_delta["rate_id"] = "YTM"
                df_delta["bucket_code"] = 99
                q_.append(df_delta)
            else:

                if rate_len % 12 == 0:
                    tenor_m = str(int(rate_len / 12)) + "Y"
                else:
                    tenor_m = str(int(rate_len)) + "M"

                if risk_type == "DELTA":
                    df_delta = self.get_risk_bond(ccy, shift_tenor=rate_len, shift=1, asset_type=asset_type)
                else:
                    raise

                if len(df_delta) == 0:
                    continue

                df_delta["rate_id"] = df_delta["curve_id"] + tenor_m
                df_delta["bucket_code"] = bucket_code + n

                # CP 인 경우, curve_id , rate_id 변경
                if asset_type == 2:
                    df_delta["rate_id"] = list(
                        map(lambda curve_id, rate_id: rate_id.replace(curve_id, 'KRWTSY'), df_delta["curve_id"],
                            df_delta["rate_id"]))
                    df_delta["curve_id"] = "__KRWTSY__" + "(" + df_delta["curve_id"].str.replace('CP', '') + ")"

                q_.append(df_delta)

        if len(q_) == 0:
            return pd.DataFrame()
        else:
            return pd.concat(q_)

    def mp_func_bond_frn(self, input_list):

        list_rate_len = input_list[0]
        ccy = input_list[1]
        bucket_code = input_list[2]
        risk_type = input_list[3]
        asset_type = input_list[4]

        if ccy == "KRW":
            curve_id = 'KRWQ3L'
        elif ccy == "USD":
            curve_id = 'USDASFR'
        else:
            raise

        q_ = []
        for n, rate_len in enumerate(tqdm(list_rate_len)):

            if rate_len == "ALL":
                pass
            else:

                if rate_len % 12 == 0:
                    tenor_m = str(int(rate_len / 12)) + "Y"
                else:
                    tenor_m = str(int(rate_len)) + "M"

                if risk_type == "DELTA":
                    df_delta = self.get_risk_bond(ccy, shift_tenor=rate_len, shift=1, asset_type=asset_type,
                                                  is_frn=True)
                else:
                    raise

                if df_delta is None:
                    continue

                df_delta["rate_id"] = df_delta["curve_id"] + tenor_m
                df_delta["bucket_code"] = bucket_code + n

                # fixing_rate 산정용 커브로 고정!!
                df_delta["rate_id"] = list(
                    map(lambda curve_id_, rate_id: rate_id.replace(curve_id_, curve_id), df_delta["curve_id"],
                        df_delta["rate_id"]))
                df_delta["curve_id"] = curve_id

                q_.append(df_delta)

        if len(q_) == 0:
            return pd.DataFrame()
        else:
            return pd.concat(q_)

    def mp_func_vbond(self, input_list):

        list_rate_len = input_list[0]
        ccy = input_list[1]
        bucket_code = input_list[2]
        risk_type = input_list[3]

        q_ = []
        for rate_len in tqdm(list_rate_len):

            if rate_len % 12 == 0:
                tenor_m = str(int(rate_len / 12)) + "Y"
            else:
                tenor_m = str(int(rate_len)) + "M"

            if risk_type == "DELTA":
                df_delta = self.get_risk_vbond(ccy, shift_tenor=rate_len, shift=1)
            else:
                raise

            if len(df_delta) == 0:
                continue

            df_delta["curve_id"] = self.ccy_curve_id[ccy]
            df_delta["rate_id"] = df_delta["curve_id"] + tenor_m
            df_delta["bucket_code"] = bucket_code
            q_.append(df_delta)

        if len(q_) == 0:
            return pd.DataFrame()
        else:
            return pd.concat(q_)

    def mp_func_cp_funding(self, input_list):

        list_rate_len = input_list[0]
        ccy = input_list[1]
        bucket_code = input_list[2]
        risk_type = input_list[3]

        q_ = []
        for rate_len in tqdm(list_rate_len):

            if rate_len % 12 == 0:
                tenor_m = str(int(rate_len / 12)) + "Y"
            else:
                tenor_m = str(int(rate_len)) + "M"

            if risk_type == "DELTA":
                df_delta = self.get_risk_cp_funding(ccy, shift_tenor=rate_len, shift=1)
            else:
                raise

            if len(df_delta) == 0:
                continue

            df_delta["curve_id"] = self.ccy_curve_id[ccy]
            df_delta["rate_id"] = df_delta["curve_id"] + tenor_m
            df_delta["bucket_code"] = bucket_code
            q_.append(df_delta)

        if len(q_) == 0:
            return pd.DataFrame()
        else:
            return pd.concat(q_)

    def mp_func_longterm_rp(self, input_list):

        list_rate_len = input_list[0]
        ccy = input_list[1]
        bucket_code = input_list[2]
        risk_type = input_list[3]

        q_ = []
        for rate_len in tqdm(list_rate_len):

            if rate_len % 12 == 0:
                tenor_m = str(int(rate_len / 12)) + "Y"
            else:
                tenor_m = str(int(rate_len)) + "M"

            if risk_type == "DELTA":
                df_delta = self.get_risk_longterm_rp(ccy, shift_tenor=rate_len, shift=1)
            else:
                raise

            if len(df_delta) == 0:
                continue

            df_delta["curve_id"] = self.ccy_curve_id[ccy]
            df_delta["rate_id"] = df_delta["curve_id"] + tenor_m
            df_delta["bucket_code"] = bucket_code
            q_.append(df_delta)

        if len(q_) == 0:
            return pd.DataFrame()
        else:
            return pd.concat(q_)

    def mp_func_tsy_future(self, input_list):

        list_rate_len = input_list[0]
        ccy = input_list[1]
        bucket_code = input_list[2]
        risk_type = input_list[3]

        q_ = []
        for rate_len in tqdm(list_rate_len):

            if rate_len % 12 == 0:
                tenor_m = str(int(rate_len / 12)) + "Y"
            else:
                tenor_m = str(int(rate_len)) + "M"

            if risk_type == "DELTA":
                df_delta = self.get_risk_tsy_future(ccy, shift_tenor=rate_len, shift=1)
            else:
                raise

            if len(df_delta) == 0:
                continue

            df_delta["rate_id"] = df_delta["curve_id"] + tenor_m
            df_delta["bucket_code"] = bucket_code
            q_.append(df_delta)

        if len(q_) == 0:
            return pd.DataFrame()
        else:
            return pd.concat(q_)

    def mp_func_irs(self, input_list):

        list_rate_len = input_list[0]
        curve_id = input_list[1]
        ccy = input_list[2]
        bucket_code = input_list[3]
        risk_type = input_list[4]

        q_ = []
        for rate_len in tqdm(list_rate_len):

            if rate_len % 12 == 0:
                rate_id = curve_id + str(int(rate_len / 12)) + "Y"
            else:
                rate_id = curve_id + str(int(rate_len)) + "M"

            if risk_type == "DELTA":
                df_delta = self.get_risk_irs(ccy, shift_tenor=rate_len, shift=1)

            elif risk_type == "GAMMA":
                df_delta_0 = self.get_risk_irs(ccy, shift_tenor=rate_len, shift=1)
                df_delta_1 = self.get_risk_irs(ccy, shift_tenor=rate_len, shift=-1)

                df_delta = pd.merge(left=df_delta_0, right=df_delta_1, on=["bond_code"], how="left")
                df_delta["risk_value"] = df_delta["risk_value_x"] + df_delta["risk_value_y"]
                df_delta = df_delta.drop(columns=["risk_value_x", "risk_value_y"])

            elif risk_type == "DELTA,GAMMA":

                df_delta_0 = self.get_risk_irs(ccy, shift_tenor=rate_len, shift=1)
                df_delta_1 = self.get_risk_irs(ccy, shift_tenor=rate_len, shift=-1)

                # risk_value_x: delta, risk_value: gamma
                df_delta = pd.merge(left=df_delta_0, right=df_delta_1, on=["bond_code"], how="left")
                df_delta["gamma"] = df_delta["risk_value_x"] + df_delta["risk_value_y"]
                df_delta["delta"] = df_delta["risk_value_x"]
                df_delta = df_delta.drop(columns=["risk_value_x", "risk_value_y"])
            else:
                raise

            if len(df_delta) == 0:
                continue

            df_delta["curve_id"] = curve_id
            df_delta["rate_id"] = rate_id
            df_delta["bucket_code"] = bucket_code
            q_.append(df_delta)

        if len(q_) == 0:
            return pd.DataFrame()
        else:
            return pd.concat(q_)

    def mp_func_ccs(self, input_list):

        list_rate_len = input_list[0]
        curve_id = input_list[1]
        ccy = input_list[2]
        bucket_code = input_list[3]
        risk_type = input_list[4]
        ccy2 = input_list[5]
        std_ccy = input_list[6]

        if len(input_list) > 7:
            asset_type = input_list[7]
        else:
            asset_type = "CCS"

        q_ = []
        curve_id = self.ccy_curve_id[std_ccy]
        for n, rate_len in enumerate(tqdm(list_rate_len)):

            if rate_len % 12 == 0:
                if curve_id == 'KRWUSD3LSFR' and rate_len == 12:
                    rate_id = self.ccy_curve_id[std_ccy] + str(int(rate_len)) + "M"
                else:
                    rate_id = self.ccy_curve_id[std_ccy] + str(int(rate_len / 12)) + "Y"
            else:
                rate_id = self.ccy_curve_id[std_ccy] + str(int(rate_len)) + "M"

            if risk_type == "DELTA":
                df_delta = self.get_risk_ccs(ccy, ccy2, shift_tenor=rate_len, shift=1, std_ccy=std_ccy,
                                             asset_type=asset_type)

            elif risk_type == "GAMMA":
                df_delta_0 = self.get_risk_ccs(ccy, ccy2, shift_tenor=rate_len, shift=1, std_ccy=std_ccy)
                df_delta_1 = self.get_risk_ccs(ccy, ccy2, shift_tenor=rate_len, shift=-1)

                df_delta = pd.merge(left=df_delta_0, right=df_delta_1, on=["bond_code"], how="left")
                df_delta["risk_value"] = df_delta["risk_value_x"] + df_delta["risk_value_y"]
                df_delta = df_delta.drop(columns=["risk_value_x", "risk_value_y"])

            elif risk_type == "DELTA,GAMMA":

                df_delta_0 = self.get_risk_ccs(ccy, ccy2, shift_tenor=rate_len, shift=1, std_ccy=std_ccy)
                df_delta_1 = self.get_risk_ccs(ccy, ccy2, shift_tenor=rate_len, shift=-1, std_ccy=std_ccy)

                # risk_value_x: delta, risk_value: gamma
                df_delta = pd.merge(left=df_delta_0, right=df_delta_1, on=["bond_code", "ccy"], how="left")
                df_delta["gamma"] = df_delta["risk_value_x"] + df_delta["risk_value_y"]
                df_delta["delta"] = df_delta["risk_value_x"]
                df_delta = df_delta.drop(columns=["risk_value_x", "risk_value_y"])
            else:
                raise

            if len(df_delta) == 0:
                continue

            # 유효한 통화만 남긴다.
            if std_ccy == ccy:
                df_delta = df_delta[df_delta["ccy"] == ccy]
            elif std_ccy == ccy2:
                df_delta = df_delta[df_delta["ccy"] == ccy2]
            else:
                df_delta = df_delta[df_delta["ccy"] == ccy2]

            df_delta["curve_id"] = curve_id
            df_delta["rate_id"] = rate_id
            df_delta["bucket_code"] = bucket_code + n
            q_.append(df_delta)

        if len(q_) == 0:
            return pd.DataFrame()
        else:
            return pd.concat(q_)

    def mp_func_fx_swap(self, input_list):

        list_rate_len = input_list[0]
        curve_id = input_list[1]
        ccy = input_list[2]
        bucket_code = input_list[3]
        risk_type = input_list[4]
        ccy2 = input_list[5]
        std_ccy = input_list[6]

        q_ = []
        curve_id = self.ccy_curve_id[std_ccy]
        for n, rate_len in enumerate(tqdm(list_rate_len)):

            if rate_len % 12 == 0:
                if curve_id == 'KRWUSD3LSFR' and rate_len == 12:
                    rate_id = self.ccy_curve_id[std_ccy] + str(int(rate_len)) + "M"
                else:
                    rate_id = self.ccy_curve_id[std_ccy] + str(int(rate_len / 12)) + "Y"
            else:
                rate_id = self.ccy_curve_id[std_ccy] + str(int(rate_len)) + "M"

            if risk_type == "DELTA":
                df_delta = self.get_risk_fx_swap(ccy, ccy2, shift_tenor=rate_len, shift=1, std_ccy=std_ccy)

            elif risk_type == "GAMMA":
                df_delta_0 = self.get_risk_fx_swap(ccy, ccy2, shift_tenor=rate_len, shift=1, std_ccy=std_ccy)
                df_delta_1 = self.get_risk_fx_swap(ccy, ccy2, shift_tenor=rate_len, shift=-1)

                df_delta = pd.merge(left=df_delta_0, right=df_delta_1, on=["bond_code"], how="left")
                df_delta["risk_value"] = df_delta["risk_value_x"] + df_delta["risk_value_y"]
                df_delta = df_delta.drop(columns=["risk_value_x", "risk_value_y"])

            elif risk_type == "DELTA,GAMMA":

                df_delta_0 = self.get_risk_fx_swap(ccy, ccy2, shift_tenor=rate_len, shift=1, std_ccy=std_ccy)
                df_delta_1 = self.get_risk_fx_swap(ccy, ccy2, shift_tenor=rate_len, shift=-1, std_ccy=std_ccy)

                # risk_value_x: delta, risk_value: gamma
                df_delta = pd.merge(left=df_delta_0, right=df_delta_1, on=["bond_code", "ccy"], how="left")
                df_delta["gamma"] = df_delta["risk_value_x"] + df_delta["risk_value_y"]
                df_delta["delta"] = df_delta["risk_value_x"]
                df_delta = df_delta.drop(columns=["risk_value_x", "risk_value_y"])

            else:
                raise

            if len(df_delta) == 0:
                continue

            # 유효한 통화만 남긴다.
            if std_ccy == ccy:
                df_delta = df_delta[df_delta["ccy"] == ccy]
            elif std_ccy == ccy2:
                df_delta = df_delta[df_delta["ccy"] == ccy2]
            else:
                df_delta = df_delta[df_delta["ccy"] == ccy2]

            df_delta["curve_id"] = curve_id
            df_delta["rate_id"] = rate_id
            df_delta["bucket_code"] = bucket_code + n
            q_.append(df_delta)

        if len(q_) == 0:
            return pd.DataFrame()
        else:
            return pd.concat(q_)

    def rate_delta(self, asset_type, ccy, ccy2, risk_type):

        # 모든 상품 risk tenor 통일
        if asset_type in ["FX", "VBOND", "CP_FUNDING", "LONGTERM_RP"]:
            list_rate_len = [3, 6, 9, 12]
        elif asset_type in ["CPSTB", "REPO"]:
            list_rate_len = [3, 6, 9, 12, 18, 24, 'ALL']
        elif asset_type in ["BOND"]:
            list_rate_len = [3, 6, 9, 12, 18, 24, 30, 36, 48, 60, 72, 84, 96, 108, 120, 144, 180, 240, 300, 360, 'ALL']
        else:
            list_rate_len = [3, 6, 9, 12, 18, 24, 30, 36, 48, 60, 72, 84, 96, 108, 120]

        q_delta = []
        if asset_type == "IRS":

            curve_id = self.ccy_curve_id[ccy]

            if ccy == "USD":
                # 입력 값 리스트 생성
                input_list = []
                gap = 2
                for i in range(0, len(list_rate_len), gap):

                    for std_ccy in ["USD", "KRWUSD"]:
                        sub_list = list_rate_len[i:i + gap]
                        input_list.append([[sub_list, curve_id, "KRW", i, risk_type, "USD", std_ccy, asset_type]])

                process_count = len(input_list)
                p = Pool(process_count)

                q_delta.extend(p.starmap(self.mp_func_ccs, input_list))
            else:

                # 입력 값 리스트 생성
                input_list = []
                for i in range(0, len(list_rate_len), 1):
                    sub_list = list_rate_len[i:i + 1]
                    input_list.append([[sub_list, curve_id, ccy, i + 1, risk_type]])

                process_count = len(input_list)
                p = Pool(process_count)

                q_delta.extend(p.starmap(self.mp_func_irs, input_list))

            p.close()
            p.join()

        elif asset_type == "CCS":

            curve_id = self.ccy_curve_id[ccy + ccy2]

            # 입력 값 리스트 생성
            input_list = []
            gap = 2
            for i in range(0, len(list_rate_len), gap):

                for std_ccy in [ccy, ccy2, ccy + ccy2]:
                    sub_list = list_rate_len[i:i + gap]
                    input_list.append([[sub_list, curve_id, ccy, i, risk_type, ccy2, std_ccy]])

            process_count = len(input_list)
            p = Pool(process_count)

            q_delta.extend(p.starmap(self.mp_func_ccs, input_list))
            p.close()
            p.join()

        elif asset_type == "FX":

            curve_id = self.ccy_curve_id[ccy + ccy2]

            # 입력 값 리스트 생성
            input_list = []
            gap = 2
            for i in range(0, len(list_rate_len), gap):

                for std_ccy in [ccy, ccy2, ccy + ccy2]:
                    sub_list = list_rate_len[i:i + gap]
                    input_list.append([[sub_list, curve_id, ccy, i, risk_type, ccy2, std_ccy]])

            process_count = len(input_list)
            p = Pool(process_count)

            q_delta.extend(p.starmap(self.mp_func_fx_swap, input_list))
            p.close()
            p.join()

        elif asset_type in ["BOND", "CPSTB", "REPO"]:

            dict_asset_type = {
                "BOND": 1,
                "CPSTB": 2,
                "REPO": 11
            }

            # 입력 값 리스트 생성
            input_list = []
            gap = 2
            for i in range(0, len(list_rate_len), gap):
                sub_list = list_rate_len[i:i + gap]
                input_list.append([[sub_list, ccy, i, risk_type, dict_asset_type[asset_type]]])

            process_count = len(input_list)
            p = Pool(process_count)

            q_delta.extend(p.starmap(self.mp_func_bond, input_list))

            p.close()
            p.join()

            # BOND 인 경우에 FRN DELTA 도 생성해준다.
            if asset_type == "BOND":

                # 입력 값 리스트 생성
                input_list = []
                gap = 2
                for i in range(0, len(list_rate_len), gap):
                    sub_list = list_rate_len[i:i + gap]
                    input_list.append([[sub_list, ccy, i, risk_type, dict_asset_type[asset_type]]])

                process_count = len(input_list)
                p = Pool(process_count)

                q_delta.extend(p.starmap(self.mp_func_bond_frn, input_list))

                p.close()
                p.join()

        elif asset_type == "VBOND":

            # 입력 값 리스트 생성
            input_list = []
            for i in range(0, len(list_rate_len), 1):
                sub_list = list_rate_len[i:i + 1]
                input_list.append([[sub_list, ccy, i + 1, risk_type]])

            process_count = len(input_list)
            p = Pool(process_count)

            q_delta.extend(p.starmap(self.mp_func_vbond, input_list))

            p.close()
            p.join()

        elif asset_type == "CP_FUNDING":

            # 입력 값 리스트 생성
            input_list = []
            for i in range(0, len(list_rate_len), 1):
                sub_list = list_rate_len[i:i + 1]
                input_list.append([[sub_list, ccy, i + 1, risk_type]])

            process_count = len(input_list)
            p = Pool(process_count)

            q_delta.extend(p.starmap(self.mp_func_cp_funding, input_list))

            p.close()
            p.join()

        elif asset_type == "LONGTERM_RP":

            # 입력 값 리스트 생성
            input_list = []
            for i in range(0, len(list_rate_len), 1):
                sub_list = list_rate_len[i:i + 1]
                input_list.append([[sub_list, ccy, i + 1, risk_type]])

            process_count = len(input_list)
            p = Pool(process_count)

            q_delta.extend(p.starmap(self.mp_func_longterm_rp, input_list))  # 시작

            p.close()
            p.join()

        elif asset_type in ["KRWFUT", "USDFUT"]:

            # 입력 값 리스트 생성
            input_list = []
            for i in range(0, len(list_rate_len), 1):
                sub_list = list_rate_len[i:i + 1]
                input_list.append([[sub_list, ccy, i + 1, risk_type]])

            process_count = len(input_list)
            p = Pool(process_count)

            q_delta.extend(p.starmap(self.mp_func_tsy_future, input_list))

            p.close()
            p.join()

        else:
            raise

        df_rate_delta = pd.concat(q_delta)

        return df_rate_delta

    def get_theta_fx_swap(self, ccy, ccy2, risk_type="THETA"):

        # swap 거래(보유) 및 swap schedule 초기화
        df_ccy_trade = easily_used.get_ccy_trade(self.close_date, trade_type='f', ccy="KRW", ccy2=ccy2)

        if len(df_ccy_trade) == 0:
            return None

        if risk_type == "THETA":
            # T+0, T+1 평가 데이터 생성
            df_0 = self.get_df_pv_fx_swap(df_ccy_trade, self.close_date, 0, ccy, ccy2)
            df_1 = self.get_df_pv_fx_swap(df_ccy_trade, self.close_date, 1, ccy, ccy2)

            # Theta 생성
            df_theta = self.get_df_risk_value(df_0, df_1, is_cc=True)
        elif risk_type == "CARRY":
            q_ = []
            date_cls = easily_used.get_date_cls("KRW")
            end_date = date_cls.day_add(pd.to_datetime(self.close_date), 1, flag=1)

            for _, rows in df_ccy_trade.iterrows():
                risk_value_ccy = rows["notional"] * server.api.get_curve(self.ccy_build_curve_id[rows['ccy']],
                                                                         self.close_date).get_zrate(
                    rows['valdate']) * FicNumericPack().getcvg(self.close_date, end_date, dcb=1)
                risk_value_ccy2 = rows["notional"] * server.api.get_curve(self.ccy_build_curve_id[rows['ccy2']],
                                                                          self.close_date).get_zrate(
                    rows['valdate']) * FicNumericPack().getcvg(self.close_date, end_date, dcb=1)

                q_.append(pd.DataFrame([[rows["asset_code"], rows["ccy"], risk_value_ccy]]))
                q_.append(pd.DataFrame([[rows["asset_code"], rows["ccy2"], risk_value_ccy2]]))
            df_theta = pd.concat(q_)
            df_theta.columns = ["bond_code", "ccy", "risk_value"]

        return df_theta

    def get_theta_fx_future(self, ccy, ccy2):

        # swap 거래(보유) 및 swap schedule 초기화
        df_bond_info = easily_used.get_bond_info(self.close_date, True)
        query = f'''
        select * from fic_bond_trade
        where 1=1
        and tdate <= '{self.close_date}'
        and bond_code in (
            select bond_code from fic_bond_info
            where 1=1
            and asset_type = 5
            and mty_date >= '{self.close_date}'
            and bond_code in (
                select bond_code from fic_fund_code where dep_type = 352
            )
        )
        '''
        df = pd.read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df_bond_trade = df.copy()

        df_bond_trade = df_bond_trade.groupby("bond_code").sum().reset_index(drop=False)[["bond_code", "notional"]]
        df_bond_trade = pd.merge(left=df_bond_trade, right=df_bond_info[["bond_code", "mty_date"]], on="bond_code")

        if len(df_bond_trade) == 0:
            return None

        # T+0, T+1 평가 데이터 생성
        df_0 = self.get_df_pv_fx_future(df_bond_trade, self.close_date, 0, ccy, ccy2)
        df_1 = self.get_df_pv_fx_future(df_bond_trade, self.close_date, 1, ccy, ccy2)

        # Theta 생성
        df_theta = self.get_df_risk_value(df_0, df_1, is_cc=False)

        return df_theta

    def preprocessing(self, asset_type, ccy, ccy2, df_risk, risk_type):

        if asset_type in ["BOND", "CPSTB", "DP", "REPO", "KRWFUT", "USDFUT"]:
            asset_info_table = "FIC_BOND_INFO"
        elif asset_type in ["VBOND"]:
            asset_info_table = "FIC_FUNDING_BOOK"
        elif asset_type in ["IRS", "CCS"]:
            asset_info_table = "FIC_SWAP_TRADE"
        elif asset_type in ["FX", "FX_FUTURE"]:
            asset_info_table = "FIC_CCY_TRADE"
        elif asset_type in ["CP_FUNDING"]:
            asset_info_table = "FIC_CP_FUNDING"
        elif asset_type in ['LONGTERM_RP']:
            asset_info_table = "FIC_RP_CUSTOMER"
        elif asset_type in ['FEE']:
            asset_info_table = "BIZ"
        else:
            raise

        if df_risk is None:
            return None

        if risk_type in ["THETA", 'CARRY', 'ROLLING']:

            df_risk["tdate"] = self.close_date
            df_risk["asset_type"] = asset_type
            df_risk["asset_info_table"] = asset_info_table
            if (ccy2 is None) or (asset_type == "FX_FUTURE"):
                df_risk["risk_ccy"] = ccy
            else:
                df_risk = df_risk.rename(columns={"ccy": "risk_ccy"})
            df_risk["risk_type"] = risk_type

            if asset_info_table == "FIC_BOND_INFO":

                df_bond_book = easily_used.get_bond_book(self.close_date, is_only_ficc=True)

                df_risk = pd.merge(left=df_risk, right=df_bond_book[["bond_code", "fund_code", "notional"]],
                                   on="bond_code",
                                   how="left")
                df_risk["risk_value"] = df_risk["notional"] * df_risk["risk_value"]
                df_risk = df_risk.rename(columns={"bond_code": "asset_code"})

            elif asset_info_table == "FIC_FUNDING_BOOK":

                df_funding_book = easily_used.get_funding_book(self.close_date)
                df_funding_book = df_funding_book.rename(columns={"asset_code": "bond_code", "funding_amt": "notional"})

                df_risk = pd.merge(left=df_risk, right=df_funding_book[["bond_code", "fund_code", "notional"]],
                                   on="bond_code", how="left")
                df_risk["risk_value"] = df_risk["risk_value"]
                df_risk = df_risk.rename(columns={"bond_code": "asset_code"})

            elif asset_info_table == "FIC_CP_FUNDING":

                df_cp_funding = easily_used.get_cp_funding(self.close_date)

                df_risk = pd.merge(left=df_risk, right=df_cp_funding[["bond_code", "fund_code", "notional"]],
                                   on="bond_code", how="left")

                df_risk = df_risk.rename(columns={"bond_code": "asset_code"})

            elif asset_info_table in "FIC_SWAP_TRADE":

                if ccy == 'KRW':
                    df_swap_trade = easily_used.get_swap_trade(self.close_date, is_ficc_fund=False)
                else:
                    df_swap_trade = easily_used.get_swap_trade(self.close_date, is_ficc_fund=True)

                df_swap_trade = df_swap_trade.rename(columns={"asset_code": "bond_code", "funding_amt": "notional"})

                df_risk = pd.merge(left=df_risk, right=df_swap_trade[["bond_code", "fund_code", "notional"]],
                                   on="bond_code", how="left")
                df_risk["risk_value"] = df_risk["risk_value"]
                df_risk = df_risk.rename(columns={"bond_code": "asset_code"})

                # 기존 asset_type name convention에 일치 시킴
                if asset_type == "IRS":
                    df_risk["asset_type"] = ccy + df_risk["asset_type"]
                elif asset_type == "CCS":
                    df_risk["asset_type"] = "CRS"

            elif asset_info_table in "FIC_CCY_TRADE":

                if asset_type == "FX_FUTURE":

                    query = f'''
                    select * from fic_bond_trade
                    where 1=1
                    and tdate <= '{self.close_date}'
                    and bond_code in (
                        select bond_code from fic_bond_info
                        where 1=1
                        and asset_type = 5
                        and mty_date >= '{self.close_date}'
                        and bond_code in (
                            select bond_code from fic_fund_code where dep_type = 352
                        )
                    )
                    '''
                    df = pd.read_sql(query, server.conn)
                    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
                    df_trade = df.copy()
                    df_trade = df_trade.groupby(["bond_code", "fund_code"]).sum().reset_index(drop=False)[
                        ["bond_code", "fund_code", "notional"]]

                else:

                    df_trade = easily_used.get_ccy_trade(self.close_date, trade_type='f', ccy=ccy, ccy2=ccy2)
                    df_trade = df_trade.rename(columns={"asset_code": "bond_code", "funding_amt": "notional"})

                df_risk = pd.merge(left=df_risk, right=df_trade[["bond_code", "fund_code", "notional"]],
                                   on="bond_code", how="left")

                df_risk["risk_value"] = df_risk["risk_value"]
                df_risk = df_risk.rename(columns={"bond_code": "asset_code"})

            df_risk = df_risk[
                ["tdate", "asset_type", "fund_code", "asset_code", "asset_info_table", "risk_ccy", "notional",
                 "risk_type",
                 "risk_value"]]

        elif risk_type in ["DELTA", "GAMMA"]:

            df_risk["tdate"] = self.close_date
            df_risk["asset_type"] = asset_type
            df_risk["asset_info_table"] = asset_info_table

            if (ccy2 is None) or (asset_type == "FX_FUTURE"):
                df_risk["risk_ccy"] = ccy
            else:
                df_risk = df_risk.rename(columns={"ccy": "risk_ccy"})
            df_risk["risk_type"] = risk_type

            if asset_info_table == "FIC_BOND_INFO":

                df_bond_book = easily_used.get_bond_book(self.close_date, is_only_ficc=False)

                df_risk = pd.merge(left=df_risk, right=df_bond_book[["bond_code", "fund_code", "notional"]],
                                   on=["bond_code", "fund_code"],
                                   how="left")
                # df_risk["risk_value"] = df_risk["notional"] * df_risk["risk_value"]
                df_risk["risk_value"] = df_risk["risk_value"]
                df_risk = df_risk.rename(columns={"bond_code": "asset_code"})

                # delta_ytm risk_type 생성(기존 형식)
                df_risk.loc[df_risk["curve_id"] == "YTM", "risk_type"] = "DELTA_YTM"

            elif asset_info_table == "FIC_FUNDING_BOOK":

                df_funding_book = easily_used.get_funding_book(self.close_date)
                df_funding_book = df_funding_book.rename(columns={"asset_code": "bond_code", "funding_amt": "notional"})

                df_risk = pd.merge(left=df_risk, right=df_funding_book[["bond_code", "fund_code", "notional"]],
                                   on="bond_code", how="left")
                df_risk["risk_value"] = df_risk["risk_value"]
                df_risk = df_risk.rename(columns={"bond_code": "asset_code"})

            elif asset_info_table == "FIC_RP_CUSTOMER":

                df_longterm_rp = easily_used.get_longterm_rp(self.close_date)
                df_longterm_rp = df_longterm_rp.rename(columns={"asset_code": "bond_code", "remn_amt": "notional"})

                df_risk = pd.merge(left=df_risk, right=df_longterm_rp[["bond_code", "fund_code", "notional"]],
                                   on="bond_code", how="left")
                df_risk["risk_value"] = df_risk["risk_value"]
                df_risk = df_risk.rename(columns={"bond_code": "asset_code"})

            elif asset_info_table == "FIC_CP_FUNDING":

                df_cp_funding = easily_used.get_cp_funding(self.close_date)

                df_risk = pd.merge(left=df_risk, right=df_cp_funding[["bond_code", "fund_code", "notional"]],
                                   on="bond_code", how="left")

                df_risk = df_risk.rename(columns={"bond_code": "asset_code"})

            elif asset_info_table in "FIC_SWAP_TRADE":
                if ccy == 'KRW':
                    df_swap_trade = easily_used.get_swap_trade(self.close_date, is_ficc_fund=False)
                else:
                    df_swap_trade = easily_used.get_swap_trade(self.close_date, is_ficc_fund=True)

                df_swap_trade = df_swap_trade.rename(columns={"asset_code": "bond_code", "funding_amt": "notional"})

                df_risk = pd.merge(left=df_risk, right=df_swap_trade[["bond_code", "fund_code", "notional"]],
                                   on="bond_code", how="left")
                df_risk["risk_value"] = df_risk["risk_value"]
                df_risk = df_risk.rename(columns={"bond_code": "asset_code"})

                # 기존 asset_type name convention에 일치 시킴
                if asset_type == "IRS":
                    df_risk["asset_type"] = ccy + df_risk["asset_type"]
                elif asset_type == "CCS":
                    df_risk["asset_type"] = "CRS"

            elif asset_info_table in "FIC_CCY_TRADE":

                if asset_type == "FX_FUTURE":

                    query = f'''
                                select * from fic_bond_trade
                                where 1=1
                                and tdate <= '{self.close_date}'
                                and bond_code in (
                                    select bond_code from fic_bond_info
                                    where 1=1
                                    and asset_type = 5
                                    and mty_date >= '{self.close_date}'
                                    and bond_code in (
                                        select bond_code from fic_fund_code where dep_type = 352
                                    )
                                )
                                '''
                    df = pd.read_sql(query, server.conn)
                    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
                    df_trade = df.copy()
                    df_trade = df_trade.groupby(["bond_code", "fund_code"]).sum().reset_index(drop=False)[
                        ["bond_code", "fund_code", "notional"]]

                else:

                    df_trade = easily_used.get_ccy_trade(self.close_date, trade_type='f')
                    df_trade = df_trade.rename(columns={"asset_code": "bond_code", "funding_amt": "notional"})

                df_risk = pd.merge(left=df_risk, right=df_trade[["bond_code", "fund_code", "notional"]],
                                   on="bond_code", how="left")
                df_risk["risk_value"] = df_risk["risk_value"]
                df_risk = df_risk.rename(columns={"bond_code": "asset_code"})

            df_risk = df_risk[
                ["tdate", "asset_type", "fund_code", "asset_code", "asset_info_table", "risk_ccy", "notional",
                 "curve_id", "rate_id", "bucket_code", "risk_type",
                 "risk_value"]]

        else:
            raise

        return df_risk

    def get_data(self, risk_type, asset_type, ccy, ccy2=None):

        self.risk_type = risk_type

        # 1. Theta
        if risk_type == "THETA":

            # 1. bond_book에 booking 된 상품
            if asset_type in ["BOND", "CPSTB", "DP", "REPO"]:
                df_res = self.get_theta_bond(ccy, asset_type)
                print(df_res)
            elif asset_type == "IRS":
                df_res = self.get_risk_irs(ccy, day_add=1, only_main_curve=False)
            elif asset_type == "CCS":
                df_res = self.get_risk_ccs(ccy, ccy2, day_add=1)
            elif asset_type == "FX":
                df_res = self.get_theta_fx_swap(ccy, ccy2)
            elif asset_type == "FX_FUTURE":
                df_res = self.get_theta_fx_future(ccy, ccy2)
            elif asset_type == "VBOND":
                df_res = self.get_risk_vbond(ccy, day_add=1, risk_type="THETA")
            elif asset_type == "CP_FUNDING":
                df_res = self.get_risk_cp_funding(ccy, day_add=1, risk_type="THETA")
            elif asset_type == 'FEE':
                df_res = self.get_theta_borrowing()
            else:
                raise

            if df_res is None:
                return None
            else:
                df_res = self.preprocessing(asset_type, ccy, ccy2, df_res, risk_type)
                return df_res

        elif risk_type == "CARRY,ROLLING":

            # 1. bond_book에 booking 된 상품
            if asset_type in ["BOND", "CPSTB", "DP", "REPO"]:
                df_res = self.get_theta_bond(ccy, asset_type, 'THETA')
                df_carry_res = self.get_theta_bond(ccy, asset_type, 'CARRY')

                if df_res is None:
                    return None

                df_merged = pd.merge(df_res, df_carry_res, on='bond_code', suffixes=('_df1', '_df2'))

                df_merged['risk_diff'] = df_merged['risk_value_df1'] - df_merged['risk_value_df2']
                df_rolling_res = df_merged[['bond_code', 'risk_diff']]
                df_rolling_res.columns = ['bond_code', 'risk_value']

            elif asset_type == "IRS":
                df_res = self.get_risk_irs(ccy, day_add=1, only_main_curve=False)
            elif asset_type == "CCS":
                df_res = self.get_risk_ccs(ccy, ccy2, day_add=1)
            elif asset_type == "FX":
                df_res = self.get_theta_fx_swap(ccy, ccy2, risk_type="THETA")
                df_carry_res = self.get_theta_fx_swap(ccy, ccy2, risk_type="CARRY")
                if df_res is None:
                    return None
                df_merged = pd.merge(df_res, df_carry_res, on=['bond_code', 'ccy'], suffixes=('_df1', '_df2'))
                df_merged['risk_diff'] = df_merged['risk_value_df1'] - df_merged['risk_value_df2']
                df_rolling_res = df_merged[['bond_code', 'ccy', 'risk_diff']]
                df_rolling_res.columns = ['bond_code', 'ccy', 'risk_value']

            elif asset_type == "FX_FUTURE":
                df_res = self.get_theta_fx_future(ccy, ccy2)
            elif asset_type == "VBOND":  # CARRY만 산출
                df_res = self.get_risk_vbond(ccy, day_add=1, risk_type="CARRY")
                df_carry_res = df_res
                df_rolling_res = None
            elif asset_type == "CP_FUNDING":  # CARRY만 산출
                df_res = self.get_risk_cp_funding(ccy, day_add=1, risk_type="CARRY")
                df_carry_res = df_res
                df_rolling_res = None
            elif asset_type == 'FEE':  # CARRY만 산출
                df_res = self.get_theta_borrowing()
                df_carry_res = df_res
                df_rolling_res = None
            else:
                raise

            if df_res is None:
                return None
            else:
                q_ = []
                if df_rolling_res is not None:
                    df_res = self.preprocessing(asset_type, ccy, ccy2, df_rolling_res, "ROLLING")
                    q_.append(df_res)

                if df_carry_res is not None:
                    df_carry_res = self.preprocessing(asset_type, ccy, ccy2, df_carry_res, "CARRY")
                    q_.append(df_carry_res)

                df_res = pd.concat(q_)
                return df_res

        # 2. Delta
        elif risk_type in ["DELTA", "GAMMA", "DELTA,GAMMA"]:

            df_res = self.rate_delta(asset_type, ccy, ccy2, risk_type)

            if df_res is None:
                return None
            else:
                if risk_type == "DELTA,GAMMA":
                    q_ = []
                    df = df_res[["bond_code", "curve_id", "rate_id", "bucket_code", "delta"]].rename(
                        columns={"delta": "risk_value"}).copy()
                    q_.append(self.preprocessing(asset_type, ccy, ccy2, df, "DELTA"))

                    df = df_res[["bond_code", "curve_id", "rate_id", "bucket_code", "gamma"]].rename(
                        columns={"gamma": "risk_value"}).copy()
                    q_.append(self.preprocessing(asset_type, ccy, ccy2, df, "GAMMA"))

                    df_res = pd.concat(q_)
                else:
                    df_res = self.preprocessing(asset_type, ccy, ccy2, df_res, risk_type)
                return df_res

    def insert_data(self, table_nm, insert_data):
        query = f'''
        insert into {table_nm} values {insert_data}
        '''
        execute(query)

    def delete_data(self, table_nm, risk_type, asset_type, ccy, ccy2=None):

        asset_type = asset_type.replace('CCS', 'CRS')

        if asset_type == 'IRS':
            query = f'''
            delete from {table_nm} 
            where 1=1
            and tdate = '{self.close_date}'
            and asset_type = '{ccy + asset_type}'  -- KRWIRS , USDIRS DELETE
            and risk_ccy = '{ccy}'
            and risk_type in ('{risk_type}' , 'GAMMA', 'DELTA_YTM')
            '''
            execute(query)
        else:
            query = f'''
            delete from {table_nm} 
            where 1=1
            and tdate = '{self.close_date}'
            and asset_type = '{asset_type}'
            and risk_ccy = '{ccy}'
            and risk_type in ('{risk_type}' , 'GAMMA', 'DELTA_YTM')
            '''
            execute(query)

        # ccs 같은 경우. risk 통화가 두개
        if ccy2 is not None:
            query = f'''
            delete from {table_nm} 
            where 1=1
            and tdate = '{self.close_date}'
            and asset_type = '{asset_type}'
            and risk_ccy = '{ccy2}'
            and risk_type = '{risk_type}'
            '''
            execute(query)

    def set_data(self, risk_type, asset_type, ccy, ccy2=None):

        df_update = self.get_data(risk_type, asset_type, ccy, ccy2)
        print(df_update)
        if df_update is None:
            pass
        else:
            if risk_type == "THETA":
                self.delete_data("FIC_THETA", risk_type, asset_type, ccy, ccy2)
                for insert_data in df_update.values:
                    self.insert_data("FIC_THETA", tuple(insert_data))
            elif risk_type == "CARRY,ROLLING":
                self.delete_data("FIC_THETA", "CARRY", asset_type, ccy, ccy2)
                self.delete_data("FIC_THETA", "ROLLING", asset_type, ccy, ccy2)
                for insert_data in df_update.values:
                    self.insert_data("FIC_THETA", tuple(insert_data))
            elif risk_type == "DELTA":
                self.delete_data("FIC_CURVE_RISK", risk_type, asset_type, ccy, ccy2)
                for insert_data in df_update.values:
                    self.insert_data("FIC_CURVE_RISK", tuple(insert_data))
            elif risk_type == "GAMMA":
                self.delete_data("FIC_CURVE_RISK", risk_type, asset_type, ccy, ccy2)
                for insert_data in df_update.values:
                    self.insert_data("FIC_CURVE_RISK", tuple(insert_data))
            elif risk_type == "DELTA,GAMMA":
                self.delete_data("FIC_CURVE_RISK", "DELTA", asset_type, ccy, ccy2)
                self.delete_data("FIC_CURVE_RISK", "GAMMA", asset_type, ccy, ccy2)
                for insert_data in df_update.values:
                    self.insert_data("FIC_CURVE_RISK", tuple(insert_data))
            else:
                raise