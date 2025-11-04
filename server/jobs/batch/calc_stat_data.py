
from server.db.query_pkg.stat_data_manage import StatDataManage
from server.db.query_pkg.test_mh import TEST_MH
from server.jobs.batch.task import Task
from server.lib.sub_module import easily_used
from server.db.ficc_sql import execute
import pandas as pd
import server

#
# class CalcStatData(Task):
#
#     def __init__(self, logger, close_date):
#
#         super().__init__(logger, close_date, self.__class__.__name__)
#
#         # spread base curve
#         self.list_raw_curve_id = ["KRWTSYR", "KRWQ3L", "MSB", "USDTSY", "USDASFR", "KRWUSD3LSFR"]
#
#         # spread base curve
#         self.list_spread_base_curve_id = ["KRWTSYR", "KRWQ3L", "MSB", "KNHB1", "BANKKDB", "BANKAAA",
#                               "SPAAA", "CARDAA+", "CARDAA", "FINAA-", "FINA+", "CORPAAA",
#                               "CORPAA+", "CORPAA", "CORPAA-", "CORPA+", "USDTSY",
#                                    "USDASFR"]
#
#         # 개별 credit 비교군
#         self.list_cmp_credit_set = [
#             ["CORPAAA", "BANKAAA"]
#             , ["CORPAA+", "CARDAA+"]
#             , ["CORPAA", "CARDAA"]
#             , ["CORPAA-", "FINAA-"]
#             , ["CORPA+", "FINA+"]
#             , ["CORPAAA", "CORPAA+"]
#             , ["CORPAA+", "CORPAA"]
#             , ["CORPAA", "CORPAA-"]
#             , ["USDTSY", "USDASFR"]
#         ]
#
#         # butterfly 용 데이터셋
#         self.list_bfy_spread = [
#             ["KRWTSYR", "KRWQ3L"]
#             , ["USDTSY", "USDASFR"]
#         ]
#
#         self.list_bfy_raw = [
#             "KRWUSD3LSFR"
#             , "KRWTSYR"
#             , "MSB"
#             , "KRWQ3L"
#             , "USDTSY"
#             , "USDASFR"
#         ]
#
#         self.list_bfy_tenor_set = [
#             ["1M", "2M", "3M"]
#             , ["1M", "3M", "6M"]
#             , ["6M", "12M", "18M"]
#
#             , ["3M", "6M", "9M"]
#             , ["6M", "9M", "1Y"]
#             , ["6M", "1Y", "18M"]
#             , ["1Y", "18M", "2Y"]
#             , ["1Y", "2Y", "3Y"]
#
#             , ["1Y", "3Y", "5Y"]
#             , ["2Y", "30M", "3Y"]
#             , ["2Y", "3Y", "4Y"]
#             , ["3Y", "4Y", "5Y"]
#             , ["3Y", "5Y", "7Y"]
#
#             , ["3Y", "5Y", "10Y"]
#             , ["2Y", "5Y", "7Y"]
#             , ["2Y", "5Y", "10Y"]
#             , ["5Y", "7Y", "10Y"]
#             , ["5Y", "10Y", "15Y"]
#
#             , ["5Y", "10Y", "20Y"]
#             , ["5Y", "10Y", "30Y"]
#             , ["10Y", "15Y", "20Y"]
#             , ["10Y", "20Y", "30Y"]
#         ]
#
#         # USD SOFR 업데이트 기간이 비교적 짧다 보니 없는 구간은 제거 한다.
#         if self.close_date <= '20211223':
#             self.list_spread_base_curve_id.remove("USDASFR")
#             self.list_cmp_credit_set.remove(["USDTSY", "USDASFR"])
#             self.list_raw_curve_id.remove("USDASFR")
#
#             self.list_bfy_spread.remove(["USDTSY", "USDASFR"])
#             self.list_bfy_raw.remove("USDASFR")
#
#         if self.close_date <= '20220117':
#             self.list_raw_curve_id.remove("KRWUSD3LSFR")
#             self.list_bfy_raw.remove("KRWUSD3LSFR")
#
#         self.list_base_tenor = ["1M", "2M", "3M", "6M", "9M", "12M", "1Y", "18M", "2Y", "30M", "3Y", "4Y", "5Y", "6Y", "7Y", "8Y", "9Y", "10Y", "15Y", "20Y", "30Y"]
#
#     def get_df_spread(self, df_data, curve_id_2):
#
#         df_spread = pd.DataFrame()
#         for curve_id, rows in df_data.T.iterrows():
#             df_spread = pd.concat([df_spread, rows - df_data.T.loc[curve_id_2]], axis=1)
#
#         df_spread.columns = df_data.columns
#
#         return df_spread
#
#     def get_total_return(self, period, df_raw):
#
#         df_pv01 = market_data.get_df_pv01("KRWQ3L", self.close_date)
#         df_tenor_map = pricing.get_tenor_map(self.list_base_tenor)
#
#         period_len = FicNumericPack().get_tenor_len(period)
#
#         # period 기간 전은 동일한 total_return
#         df_total_return = pd.DataFrame()
#         df_total_return = pd.concat([df_total_return, df_raw[:period]])
#
#         df_ = df_raw[period:].iloc[1:].T
#
#         for curve_id, curve_rate in df_[:].iterrows():
#
#             for i in range(0, len(curve_rate[:])):
#                 t_0 = curve_rate.index[i]
#                 y_0 = curve_rate[i]
#
#                 # target_Tenor 연산
#                 t_T = FicNumericPack().calc_ternor(t_0, period)
#
#                 # t_1 은 t_T 보다 작은 가장 가까운 tenor
#                 t_1 = df_tenor_map[df_tenor_map["tenor_len"] <= FicNumericPack().get_tenor_len(t_T)].iloc[-1]["tenor"]
#                 y_1 = df_raw.loc[t_1, curve_id]
#
#                 y_t = FicNumericPack().line_interpolation(t_0, t_1, y_0, y_1, t_T)
#
#                 # 경과시간
#                 target_date = pd.to_datetime(str(self.close_date)) + relativedelta(months=period_len)
#                 target_cvg = FicNumericPack().getcvg(pd.to_datetime(str(self.close_date)), target_date, dcb=1)
#
#                 # Carry(이자수익)
#                 carry = y_0 * target_cvg
#
#                 # Rolling
#                 diff_ytm = y_0 - y_t
#                 duration = df_pv01.loc[df_pv01["tenor"] == FicNumericPack().get_tenor_len(t_T), "pv01"].values[0]
#
#                 rolling = duration * diff_ytm
#
#                 total_return = carry + rolling
#                 total_return = total_return / target_cvg
#                 total_return = round(total_return, 3)
#
#                 df_total_return.loc[t_0, curve_id] = total_return
#
#         return df_total_return
#
#     def set_spread_spot(self, df_spread_spot, df_raw, data_type):
#
#         q_ = []
#         if data_type == "SPREAD":
#
#             # 1. 국채, IRS 비교
#             for curve_id_2 in ["KRWTSYR", "KRWQ3L"]:
#
#                 # 1. tr_spread 생성
#                 df_spread = self.get_df_spread(df_raw, curve_id_2)
#
#                 # 2. 데이터 병합
#                 for curve_id_1 in df_spread.columns:
#                     curve_id_1_ = [curve_id_1 for i in range(len(df_spread.index))]
#                     curve_id_2_ = [curve_id_2 for i in range(len(df_spread.index))]
#                     data_type_ = ["SPREAD" for i in range(len(df_spread.index))]
#                     tenor_1_ = df_spread.index
#                     tenor_2_ = ['0' for i in range(len(df_spread.index))]
#                     spot_ = df_spread[curve_id_1]
#
#                     q_.append(pd.DataFrame([curve_id_1_, curve_id_2_, data_type_, tenor_1_, tenor_2_, spot_]).T)
#
#             # 2. 개별 credit 비교
#             for cmp_credit_set in self.list_cmp_credit_set:
#                 curve_id_1 = cmp_credit_set[0]
#                 curve_id_2 = cmp_credit_set[1]
#
#                 df_spread = self.get_df_spread(df_raw, curve_id_2)
#
#                 curve_id_1_ = [curve_id_1 for i in range(len(df_spread.index))]
#                 curve_id_2_ = [curve_id_2 for i in range(len(df_spread.index))]
#                 data_type_ = ["SPREAD" for i in range(len(df_spread.index))]
#                 tenor_1_ = df_spread.index
#                 tenor_2_ = ['0' for i in range(len(df_spread.index))]
#                 spot_ = df_spread[curve_id_1]
#
#                 q_.append(pd.DataFrame([curve_id_1_, curve_id_2_, data_type_, tenor_1_, tenor_2_, spot_]).T)
#
#         elif data_type == "TOTAL_RETURN":
#
#             for tr_tenor in ["6M", "1Y"]:
#
#                 # 1. total_return 생성
#                 df_tr = self.get_total_return(tr_tenor, df_raw)
#
#                 # 1. 국채, IRS 비교
#                 for curve_id_2 in ["KRWTSYR", "KRWQ3L"]:
#
#                     # 1. tr_spread 생성
#                     df_spread = self.get_df_spread(df_tr, curve_id_2)
#
#                     # 2. 데이터 병합
#                     for curve_id_1 in df_spread.columns:
#                         curve_id_1_ = [curve_id_1 for i in range(len(df_spread.index))]
#                         curve_id_2_ = [curve_id_2 for i in range(len(df_spread.index))]
#                         data_type_ = ["TR_" + tr_tenor for i in range(len(df_spread.index))]
#                         tenor_1_ = df_spread.index
#                         tenor_2_ = ['0' for i in range(len(df_spread.index))]
#                         spot_ = df_spread[curve_id_1]
#
#                         q_.append(pd.DataFrame([curve_id_1_, curve_id_2_, data_type_, tenor_1_, tenor_2_, spot_]).T)
#
#                 # 2. 개별 credit 비교
#                 for cmp_credit_set in self.list_cmp_credit_set:
#                     curve_id_1 = cmp_credit_set[0]
#                     curve_id_2 = cmp_credit_set[1]
#
#                     df_spread = self.get_df_spread(df_tr, curve_id_2)
#
#                     curve_id_1_ = [curve_id_1 for i in range(len(df_spread.index))]
#                     curve_id_2_ = [curve_id_2 for i in range(len(df_spread.index))]
#                     data_type_ = ["TR_" + tr_tenor for i in range(len(df_spread.index))]
#                     tenor_1_ = df_spread.index
#                     tenor_2_ = ['0' for i in range(len(df_spread.index))]
#                     spot_ = df_spread[curve_id_1]
#
#                     q_.append(pd.DataFrame([curve_id_1_, curve_id_2_, data_type_, tenor_1_, tenor_2_, spot_]).T)
#
#         elif data_type == "SLOPE":
#
#             for curve_id_2 in ["KRWTSYR", "KRWQ3L"]:
#
#                 # 1. spread 생성
#                 df_spread = self.get_df_spread(df_raw, curve_id_2)
#                 for tenor_base in self.list_base_tenor:
#
#                     # 2. slope 생성
#                     df_slope = self.get_df_spread(df_spread.T, tenor_base).T
#
#                     # 3. 데이터 병합
#                     for curve_id_1 in df_spread.columns:
#                         curve_id_1_ = [curve_id_1 for i in range(len(df_slope.index))]
#                         curve_id_2_ = [curve_id_2 for i in range(len(df_slope.index))]
#                         data_type_ = ["SLOPE" for i in range(len(df_slope.index))]
#                         tenor_1_ = df_slope.index
#                         tenor_2_ = [tenor_base for i in range(len(df_slope.index))]
#                         spot_ = df_slope[curve_id_1] * (-1)
#
#                         q_.append(pd.DataFrame([curve_id_1_, curve_id_2_, data_type_, tenor_1_, tenor_2_, spot_]).T)
#
#             for cmp_credit_set in self.list_cmp_credit_set:
#
#                 curve_id_1 = cmp_credit_set[0]
#                 curve_id_2 = cmp_credit_set[1]
#
#                 # 1. spread 생성
#                 df_spread = self.get_df_spread(df_raw, curve_id_2)
#                 for tenor_base in self.list_base_tenor:
#                     # 2. slope 생성
#                     df_slope = self.get_df_spread(df_spread.T, tenor_base).T
#
#                     # 3. 데이터 병합
#                     curve_id_1_ = [curve_id_1 for i in range(len(df_slope.index))]
#                     curve_id_2_ = [curve_id_2 for i in range(len(df_slope.index))]
#                     data_type_ = ["SLOPE" for i in range(len(df_slope.index))]
#                     tenor_1_ = df_slope.index
#                     tenor_2_ = [tenor_base for i in range(len(df_slope.index))]
#                     spot_ = df_slope[curve_id_1] * (-1)
#
#                     q_.append(pd.DataFrame([curve_id_1_, curve_id_2_, data_type_, tenor_1_, tenor_2_, spot_]).T)
#
#         else:
#             raise
#
#         df = pd.concat(q_)
#         df.columns = ["curve_id_1", "curve_id_2", "data_type", "tenor_1", "tenor_2", "spot"]
#
#         # 불필요한 데이터 제거(1) 기준 Tenor(tenor_1) 보다 비교 Tenor(tenor_2)가 더 긴 경우 제거
#         if data_type == "SLOPE":
#             df["tenor_1_len"] = df["tenor_1"].apply(lambda x: FicNumericPack().get_tenor_len(x))
#             df["tenor_2_len"] = df["tenor_2"].apply(lambda x: FicNumericPack().get_tenor_len(x))
#             df = df[df["tenor_2_len"] > df["tenor_1_len"]]
#             df = df[["curve_id_1", "curve_id_2", "data_type", "tenor_1", "tenor_2", "spot"]]
#
#         df_spread_spot = pd.concat([df_spread_spot, df]).reset_index(drop=True)
#
#         return df_spread_spot
#
#     def set_raw_spot(self, df_raw_spot, df_raw, data_type):
#
#         q_ = []
#         if data_type == "SLOPE":
#
#             for tenor_base in self.list_base_tenor:
#
#                 # 2. slope 생성
#                 df_slope = self.get_df_spread(df_raw.T, tenor_base).T
#
#                 for curve_id in self.list_raw_curve_id:
#
#                     curve_id_ = [curve_id for _ in range(len(df_slope.index))]
#                     data_type_ = ["SLOPE" for i in range(len(df_slope.index))]
#                     tenor_1_ = df_slope.index
#                     tenor_2_ = [tenor_base for i in range(len(df_slope.index))]
#                     spot_ = df_slope[curve_id] * (-1)
#
#                     q_.append(pd.DataFrame([curve_id_, data_type_, tenor_1_, tenor_2_, spot_]).T)
#         else:
#             raise
#
#         df = pd.concat(q_)
#         df.columns = ["curve_id", "data_type", "tenor_1", "tenor_2", "spot"]
#
#         # 불필요한 데이터 제거(1) 기준 Tenor(tenor_1) 보다 비교 Tenor(tenor_2)가 더 긴 경우 제거
#         if data_type == "SLOPE":
#             df["tenor_1_len"] = df["tenor_1"].apply(lambda x: FicNumericPack().get_tenor_len(x))
#             df["tenor_2_len"] = df["tenor_2"].apply(lambda x: FicNumericPack().get_tenor_len(x))
#             df = df[df["tenor_2_len"] > df["tenor_1_len"]]
#             df = df[["curve_id", "data_type", "tenor_1", "tenor_2", "spot"]]
#
#         df_raw_spot = pd.concat([df_raw_spot, df]).reset_index(drop=True)
#
#         return df_raw_spot
#
#     def set_butterfly_spot(self, df_butterfly, df_raw, data_type):
#
#         q_ = []
#         if data_type == "SPREAD":
#
#             for curve_id_spread in self.list_bfy_spread:
#
#                 curve_id_1 = curve_id_spread[0]
#                 curve_id_2 = curve_id_spread[1]
#
#                 df = df_raw[(df_raw["curve_id_1"] == curve_id_1) & (df_raw["curve_id_2"] == curve_id_2)]
#
#                 for butterfly_set in self.list_bfy_tenor_set:
#
#                     if len(df[df["tenor_1"].isin(butterfly_set)]) < 3:
#                         continue
#
#                     spot_0 = df.loc[df["tenor_1"] == butterfly_set[0], "spot"].values[0]
#                     spot_1 = df.loc[df["tenor_1"] == butterfly_set[1], "spot"].values[0]
#                     spot_2 = df.loc[df["tenor_1"] == butterfly_set[2], "spot"].values[0]
#
#                     butterfly_spot = spot_1 * 2 - (spot_0 + spot_2)
#
#                     q_.append(pd.DataFrame(data=[
#                         [curve_id_1, curve_id_2, "SPREAD", butterfly_set[0], butterfly_set[1], butterfly_set[2],
#                          butterfly_spot]]))
#
#         elif data_type == "RAW":
#             for curve_id in self.list_bfy_raw:
#
#                 # df = df_raw[df_raw["curve_id"] == curve_id]
#
#                 for butterfly_set in self.list_bfy_tenor_set:
#
#                     spot_0 = df_raw.loc[butterfly_set[0], curve_id]
#                     spot_1 = df_raw.loc[butterfly_set[1], curve_id]
#                     spot_2 = df_raw.loc[butterfly_set[2], curve_id]
#
#                     # spot_0 = df.loc[df["tenor_name"] == butterfly_set[0], "rate"].values[0]
#                     # spot_1 = df.loc[df["tenor_name"] == butterfly_set[1], "rate"].values[0]
#                     # spot_2 = df.loc[df["tenor_name"] == butterfly_set[2], "rate"].values[0]
#
#                     butterfly_spot = spot_1 * 2 - (spot_0 + spot_2)
#
#                     q_.append(pd.DataFrame(data=[
#                         [curve_id, curve_id, "RAW", butterfly_set[0], butterfly_set[1], butterfly_set[2],
#                          butterfly_spot]]))
#
#         df = pd.concat(q_)
#         df.columns = ["curve_id_1", "curve_id_2", "data_type", "tenor_1", "tenor_2", "tenor_3", "spot"]
#         df_butterfly = pd.concat([df_butterfly, df]).reset_index(drop=True)
#
#         return df_butterfly
#
#     def create_spread_spot(self):
#
#         df_spread_spot = pd.DataFrame(
#             columns=["tdate", "curve_id_1", "curve_id_2", "data_type", "tenor_1", "tenor_2", "spot"])
#
#         df_raw = market_data.get_df_curve_raw(self.close_date, self.list_base_tenor, self.list_spread_base_curve_id)
#
#         df_spread_spot = self.set_spread_spot(df_spread_spot, df_raw, "SPREAD")
#         df_spread_spot = self.set_spread_spot(df_spread_spot, df_raw, "TOTAL_RETURN")
#         df_spread_spot = self.set_spread_spot(df_spread_spot, df_raw, "SLOPE")
#
#         # 불필요한 데이터 제거(2) 기준 Curve(curve_id_1) 과 비교 Curve(curve_id_2) 가 같은 경우 제거
#         df_spread_spot = df_spread_spot[~(df_spread_spot["curve_id_1"] == df_spread_spot["curve_id_2"])].reset_index(
#             drop=True)
#         df_spread_spot["tdate"] = self.close_date
#         df_spread_spot = df_spread_spot[~df_spread_spot["spot"].isna()]
#
#         return df_spread_spot
#
#     def create_raw_spot(self):
#
#         df_raw_spot = pd.DataFrame(columns=["tdate", "curve_id", "data_type", "tenor_1", "tenor_2", "spot"])
#
#         df_raw = market_data.get_df_curve_raw(self.close_date, self.list_base_tenor, self.list_raw_curve_id)
#
#         df_raw_spot = self.set_raw_spot(df_raw_spot, df_raw, "SLOPE")
#
#         df_raw_spot["tdate"] = self.close_date
#         df_raw_spot = df_raw_spot[~df_raw_spot["spot"].isna()]
#
#         return df_raw_spot
#
#     def create_butterfly_spot(self):
#
#         df_butterfly = pd.DataFrame(columns=["tdate", "curve_id_1", "curve_id_2", "data_type", "tenor_1", "tenor_2", "tenor_3", "spot"])
#
#         if len(self.list_bfy_spread) > 1:
#             query = f'''
#             select * from fic_spread_stat
#             where 1=1
#             and tdate = '{self.close_date}'
#             and curve_id_1 in {tuple(np.array(self.list_bfy_spread).T[0])}
#             and curve_id_2 in {tuple(np.array(self.list_bfy_spread).T[1])}
#             and data_type = 'SPREAD'
#             '''
#         else:
#             query = f'''
#             select * from fic_spread_stat
#             where 1=1
#             and tdate = '{self.close_date}'
#             and curve_id_1 = '{self.list_bfy_spread[0][0]}'
#             and curve_id_2 = '{self.list_bfy_spread[0][1]}'
#             and data_type = 'SPREAD'
#             '''
#         df = read_sql(query, server.conn)
#         df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
#         df_spread_spot = df.copy()
#
#         df_raw = market_data.get_df_curve_raw(self.close_date, self.list_base_tenor, self.list_raw_curve_id)
#
#         df_butterfly = self.set_butterfly_spot(df_butterfly, df_spread_spot, "SPREAD")
#         df_butterfly = self.set_butterfly_spot(df_butterfly, df_raw, "RAW")
#
#         df_butterfly["tdate"] = self.close_date
#         df_butterfly = df_butterfly[~df_butterfly["spot"].isna()]
#
#         return df_butterfly
#
#
#     def insert_data(self, df_insert_data, table_nm):
#
#         insert_data = []
#
#         for _, rows in df_insert_data.iterrows():
#             insert_data.append(list(rows))
#         if table_nm == "fic_spread_stat":
#             query = '''insert into fic_spread_stat values (:1, :2, :3, :4, :5, :6, :7)'''
#         elif table_nm == "fic_raw_stat":
#             query = '''insert into fic_raw_stat values (:1, :2, :3, :4, :5, :6)'''
#         elif table_nm == "fic_butterfly_stat":
#             query = '''insert into fic_butterfly_stat values (:1, :2, :3, :4, :5, :6, :7, :8)'''
#         else:
#             raise
#
#         executemany(query, insert_data)
#
#     def create_data(self):
#
#         # 1. Spread Spot 데이터
#         df_insert_data = self.create_spread_spot()
#         self.insert_data(df_insert_data, "fic_spread_stat")
#
#         # 2. Raw Spot 데이터 (현재 SLOPE만 생성)
#         df_insert_data = self.create_raw_spot()
#         self.insert_data(df_insert_data, "fic_raw_stat")
#
#         # 3. Butterfly Spot 데이터 (현재 SLOPE만 생성)
#         df_insert_data = self.create_butterfly_spot()
#         self.insert_data(df_insert_data, "fic_butterfly_stat")
#
#     def run(self, **kwargs):
#
#         super().run()
#         try:
#
#             self.create_data()
#
#         except Exception as e:
#
#             self.fail(e)
#
#         self.success()
#


class CalcStatData(Task):
    def get_fwd_stat(self):
        df = easily_used.request_query(
            f'''
            select *
            from stat_fwd_spread_input
            '''
        )
        return df

    def insert_data(self, table_nm, insert_data):
        query = \
            f'''
            insert into {table_nm} values {insert_data}
            '''
        execute(query)

    def delete_data(self, table_nm):

        query = f'''
        delete from {table_nm} 
        where 1=1
        and tdate = '{self.close_date}'
        '''
        execute(query)
    def update_fwd_stat(self):

        self.delete_data('STAT_FWD_SPREAD')

        df_data = self.get_fwd_stat()

        date_cls = easily_used.get_date_cls("KRW")
        curve_cls_dcf_irs = server.api.curves.get_curve(
            'KRW_SWAP_CD3M',
            self.close_date,
            is_delta=True,
            curve_ccy='KRW'
        )
        curve_cls_dcf_tsy = server.api.curves.get_curve(
            'KRWTSYR',
            self.close_date,
            is_delta=True,
            curve_ccy='KRW'
        )

        for i, row in df_data.iterrows():
            start_date = date_cls.month_add(pd.to_datetime(self.close_date),
                                            easily_used.tenor_to_month(row.tenor_long_start), 1)
            end_date = date_cls.month_add(pd.to_datetime(self.close_date), easily_used.tenor_to_month(row.tenor_long_end), 1)
            if row.curve_id_long == 'KRWQ3L':
                long_rate = curve_cls_dcf_irs.get_par_swap(start_date, end_date, 3)
            elif row.curve_id_long == 'KRWTSYR':
                long_rate = curve_cls_dcf_tsy.get_par_swap(start_date, end_date, 3)

            start_date = date_cls.month_add(pd.to_datetime(self.close_date),
                                            easily_used.tenor_to_month(row.tenor_short_start), 1)
            end_date = date_cls.month_add(pd.to_datetime(self.close_date), easily_used.tenor_to_month(row.tenor_short_end),
                                          1)
            if row.curve_id_short == 'KRWQ3L':
                short_rate = curve_cls_dcf_irs.get_par_swap(start_date, end_date, 3)
            elif row.curve_id_short == 'KRWTSYR':
                short_rate = curve_cls_dcf_tsy.get_par_swap(start_date, end_date, 3)

            row.tdate = self.close_date
            row['mid'] = long_rate - short_rate
            self.insert_data("STAT_FWD_SPREAD", tuple(row))

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def run(self, **kwargs):

        super().run()
        try:

            self.update_fwd_stat()

            date_cls = easily_used.get_date_cls("KRW")

            end_date = self.close_date

            list_tenor_len = [12*5, 12*3, 12*1]

            list_start_date = [date_cls.month_add(pd.to_datetime(end_date), (-1) * list_tenor_len[0], conv=0),
                              date_cls.month_add(pd.to_datetime(end_date), (-1) * list_tenor_len[1], conv=0),
                              date_cls.month_add(pd.to_datetime(end_date), (-1) * list_tenor_len[2], conv=0)]

            StatDataManage.calc_stat_rate_data(end_date, end_date)
            StatDataManage.calc_stat_tr_data(end_date, end_date)

            for tenor_len, start_date in zip(list_tenor_len, list_start_date):

                start_date = start_date.strftime("%Y%m%d")

                StatDataManage.calc_stat_rate_data_statistics(start_date, end_date, tenor_len)
                StatDataManage.calc_stat_rate_tr_data_stat(start_date, end_date, tenor_len)
                TEST_MH().calc_stat_fwd_spread_stat(start_date, end_date, tenor_len)

        except Exception as e:

            self.fail(e)

        self.success()
