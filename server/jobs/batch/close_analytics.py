import server
from server.db.query_pkg.test_ob import TEST_OB
from server.db.query_pkg.fic_numeric_pack import FicNumericPack

from server.lib import market_data, pricing
from server.lib.sub_module import easily_used , BmCurve, kp_curve
import pandas as pd
import pickle
from tqdm import tqdm
from server.jobs.batch.task import Task
from server.db.ficc_sql import read_sql, execute
from server.db.query_pkg.test_mh import TEST_MH

class CloseAnalytics(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

        # bond_anal 생성 대상
        self.list_bond_anal_set = [
            ["EXOTIC_BOND", "KRW"]
            , ["BOND", "KRW"]
            , ["CPSTB", "KRW"]
            , ["DEPO", "KRW"]
            , ["DL", "KRW"]
            , ["REPO", "KRW"]

            , ["BOND", "USD"]
            , ["CPSTB", "USD"]
            , ["DEPO", "USD"]
            , ["DL", "USD"]
            , ["REPO", "USD"]
        ]

        # date_cls 생성
        self.dict_date_cls = {
            "KRW": easily_used.get_date_cls("KRW")
            , "USD": easily_used.get_date_cls("USD")
        }

        # 필요 데이터 세팅
        self.df_bond_info = None
        self.df_bond_curve = None
        self.df_bond_conv = None
        self.df_data_set = None

        # 밴치마크 커브 클래스 생성
        self.cls_bm_curve = None

        # irs 클래스 생성
        self.cls_irs_krw_curve = None
        self.cls_irs_usd_curve = None

        self.cls_kp_curve = None
        self.dict_kp_issuer = {}
        self.cls_data = None

    def settting(self):

        # 필요 데이터 세팅
        self.df_bond_info = easily_used.get_bond_info(self.close_date)
        self.df_bond_curve = easily_used.get_bond_curve_info()
        self.df_bond_conv = easily_used.get_bond_conv(self.close_date)
        self.df_data_set = self.get_data_set()

        # 밴치마크 커브 클래스 생성
        self.cls_bm_curve = BmCurve(self.close_date)

        # irs 클래스 생성
        self.cls_irs_krw_curve = server.api.curves.get_curve("KRW_SWAP_CD3M")
        self.cls_irs_usd_curve = server.api.curves.get_curve("USD_SWAP_SOFR")

        self.cls_kp_curve = kp_curve.KpCurve(self.close_date)
        self.dict_kp_issuer = TEST_MH().get_kp_issuer(self.close_date, "USD", 200000000)
        self.cls_data = easily_used.get_date_cls("KRW")
    def get_data_set(self):
        """
        bond_anal 생성을 위한 데이터 셋 생성
        :return:
        """

        df_bond_info = self.df_bond_info
        df_bond_curve = self.df_bond_curve
        df_bond_conv = self.df_bond_conv

        q_ = []
        for bond_anal_set in self.list_bond_anal_set:
            asset_type = bond_anal_set[0]
            ccy = bond_anal_set[1]

            df = TEST_OB().get_bond_deltasum(self.close_date, asset_type, ccy)
            df["asset_type"] = asset_type
            df["ccy"] = ccy

            q_.append(df)

        df_data_set = pd.concat(q_).reset_index(drop=True)
        df_data_set = df_data_set.rename(columns={"asset_code": "bond_code"})

        # 병합
        df_data_set = pd.merge(left=df_data_set,
                               right=df_bond_info[["bond_code", "bond_sector", "issue_date", "rate_id", 'cpn_rate', 'add_margin']],
                               on="bond_code", how="left")
        df_data_set = pd.merge(left=df_data_set,
                               right=df_bond_curve[["curve_id_kbp", "inner_bond_sector", "credit_grade", "curve_id"]],
                               left_on="bond_sector", right_on="curve_id_kbp", how="left")
        df_data_set = df_data_set[
            ["bond_code", "fund_code", "rate_id", 'cpn_rate', "mty_deltasum", "kapytm", "kapprice", "issue_date", "mty_date", "opt_date",
             "asset_type", "ccy", "curve_id", 'add_margin', 'cleanprice']]
        df_data_set = pd.merge(left=df_data_set, right=df_bond_conv[["bond_code", "dcb"]], on="bond_code", how="left")

        # 예외 케이스 YTM 생성
        for i, data_set in df_data_set.iterrows():

            # 1. 할인채
            if data_set["kapytm"] == 0:

                mty_cvg = FicNumericPack().getcvg(pd.to_datetime(self.close_date), pd.to_datetime(data_set["mty_date"]))
                ytm = (10000 / data_set["kapprice"] - 1) / mty_cvg

                df_data_set.loc[i, "kapytm"] = ytm

            # 2. FRN
            elif (data_set["rate_id"] != "FIXED") & (data_set["kapytm"] != 0):
                if data_set['ccy'] == "KRW":
                    ytm = pricing.get_ytm(data_set["bond_code"], self.close_date)  # USD의 경우 잘못된 값이 들어가는 중 향후 수정 필요
                else:
                    ytm = easily_used.get_usd_frn_ytm(self.close_date, self.close_date, data_set['issue_date'], data_set['mty_date'], data_set['add_margin'], 4, data_set['cleanprice']/100, 'CLEAN')
                df_data_set.loc[i, "kapytm"] = ytm

        # dcb 변환
        df_data_set["dcb"] = df_data_set["dcb"].replace({6: 1, 5: 3})

        return df_data_set

    def get_yield(self, data_set):

        ytm = data_set["kapytm"]

        return ytm

    def get_yield_rolled(self, data_set, mty_date_rolled):

        remain_mty = FicNumericPack().getcvg(pd.to_datetime(self.close_date), pd.to_datetime(data_set["mty_date"]),
                                             dcb=data_set["dcb"])
        remain_mty = remain_mty * 12  # 월 환산

        remain_mty_add = FicNumericPack().getcvg(pd.to_datetime(self.close_date), mty_date_rolled, dcb=data_set["dcb"])
        remain_mty_add = remain_mty_add * 12  # 월 환산

        # 밴치마크 커브 호출
        df_curve = self.cls_bm_curve.get_bm_curve(data_set["bond_code"], data_set["ccy"])

        # 밴치마크 스프레드
        banch_spread = data_set["kapytm"] - pricing.get_ytm_sector_curve(remain_mty, df_curve)

        # 밴치마크 rolling 시점에서의 YTM + 밴치마크 스프레드
        yield_rolled = pricing.get_ytm_sector_curve(remain_mty_add, df_curve) + banch_spread

        if data_set["ccy"] == "USD":
            issuer = self.dict_kp_issuer.get(data_set["bond_code"])
            if issuer is None:
                issuer = "한국산업은행"

            remain_mty = (pd.to_datetime(data_set["mty_date"]) - pd.to_datetime(self.close_date)).days
            remain_mty_add = (pd.to_datetime(mty_date_rolled) - pd.to_datetime(self.close_date)).days

            banch_spread = data_set["kapytm"] - self.cls_kp_curve.get_issuer_ytm_convex(issuer, remain_mty)
            yield_rolled = self.cls_kp_curve.get_issuer_ytm_convex(issuer, remain_mty_add) + banch_spread#일 환산

        return yield_rolled

    def get_credit(self, data_set):

        remain_mty = FicNumericPack().getcvg(pd.to_datetime(self.close_date), pd.to_datetime(data_set["mty_date"]), dcb=data_set["dcb"])
        remain_mty = remain_mty * 12  # 월 환산

        # 국채 커브
        df_curve = self.cls_bm_curve.get_tsy_curve(data_set["bond_code"], data_set["ccy"])

        if data_set["ccy"] == "KRW":
            credit = pricing.get_ytm_sector_curve(remain_mty, df_curve, is_krwtsy=True, close_date=self.close_date, mty_date=data_set["mty_date"], issue_date=data_set['issue_date'], cpn_rate=data_set['cpn_rate'], bond_code=data_set['bond_code'])
        else:
            credit = pricing.get_ytm_sector_curve(remain_mty, df_curve)

        return credit

    def get_credit_rolled(self, data_set, mty_date_rolled):

        remain_mty = FicNumericPack().getcvg(pd.to_datetime(self.close_date), pd.to_datetime(data_set["mty_date"]),
                                             dcb=data_set["dcb"])
        remain_mty = remain_mty * 12  # 월 환산

        remain_mty_add = FicNumericPack().getcvg(pd.to_datetime(self.close_date), mty_date_rolled, dcb=data_set["dcb"])
        remain_mty_add = remain_mty_add * 12  # 월 환산

        # 국채 커브
        df_curve = self.cls_bm_curve.get_tsy_curve(data_set["bond_code"], data_set["ccy"])
        if data_set["ccy"] == "KRW":
            if mty_date_rolled <= self.cls_data.month_add(pd.to_datetime(self.close_date), 3, 0):
                mty_date_rolled = self.cls_data.month_add(pd.to_datetime(self.close_date), 3, 0)
            credit_rolled = pricing.get_ytm_sector_curve(remain_mty_add, df_curve, is_krwtsy=True, close_date=self.close_date, mty_date=mty_date_rolled, issue_date=data_set['issue_date'], cpn_rate=data_set['cpn_rate'], bond_code=data_set['bond_code'])
        else:
            credit_rolled = pricing.get_ytm_sector_curve(remain_mty_add, df_curve)

        return credit_rolled

    def get_swap(self, data_set, mty_date):

        date_cls = self.dict_date_cls[data_set["ccy"]]

        if data_set["ccy"] == "KRW":
            swap_conv = self.cls_irs_krw_curve.df_instruments.iloc[3]
            swap_sch = market_data.get_swap_sch(swap_conv, date_cls, self.close_date, mty_date=mty_date)
            swap_rate = market_data.get_irs_rate(swap_sch, "KRW_SWAP_CD3M")

        elif data_set["ccy"] == "USD":
            swap_conv = self.cls_irs_usd_curve.df_instruments.iloc[3]
            swap_conv["fixed_freq"] = 6
            swap_sch = market_data.get_swap_sch(swap_conv, date_cls, self.close_date, mty_date=mty_date)
            swap_rate = market_data.get_irs_rate(swap_sch, "USD_SWAP_SOFR") * 365/360
        else:
            raise

        return swap_rate

    def get_pv01(self, data_set, mty_date):

        date_cls = self.dict_date_cls[data_set["ccy"]]

        if data_set["ccy"] == "KRW":
            swap_conv = self.cls_irs_krw_curve.df_instruments.iloc[3]
            swap_sch = market_data.get_swap_sch(swap_conv, date_cls, self.close_date, mty_date=mty_date)
            pv01 = market_data.get_irs_pv01(swap_sch, "KRW_SWAP_CD3M")

        elif data_set["ccy"] == "USD":
            swap_conv = self.cls_irs_usd_curve.df_instruments.iloc[3]
            swap_sch = market_data.get_swap_sch(swap_conv, date_cls, self.close_date, mty_date=mty_date)
            pv01 = market_data.get_irs_pv01(swap_sch, "USD_SWAP_SOFR")
        else:
            raise

        return pv01

    def get_df_bond_anal(self):
        """
        YIELD: bond_ytm
        CREDIT: bond_ytm - tsy_ytm
        SWAP: bond_ytm - irs_ytm

        YIELD_ROLLED_6M: 해당 기간 Rolling 값 (기간 내 기대수익률)
        CREDIT_ROLLED_6M: YIELD_ROLLED_6M - 해당 기간 Treasury Rolling 값
        SWAP_ROLLED_6M: YIELD_ROLLED_6M - 해당 기간 IRS Rolling 값

        :return:
        """

        list_columns = ["tdate", "fund_code", "asset_type", "bond_code", "ccy", "analytics_type", "mty_date",
                        "analytics_val", "opt_date", "opt_val"]

        list_analytics_type = ["YIELD", "YIELD_ROLLED_6M", "YIELD_ROLLED_12M",
                               "CREDIT", "CREDIT_ROLLED_6M", "CREDIT_ROLLED_12M",
                               "SWAP", "SWAP_ROLLED_6M", "SWAP_ROLLED_12M",
                               "DELTA", "DELTA_ROLLED_6M", "DELTA_ROLLED_12M", ]

        q_ = []
        for _, rows in tqdm(self.df_data_set[:].iterrows(), total=self.df_data_set.shape[0]):

            date_cls = self.dict_date_cls[rows["ccy"]]

            mty_date_rolled = {
                "6M": date_cls.month_add(pd.to_datetime(rows["mty_date"]), -6, 0)
                , "12M": date_cls.month_add(pd.to_datetime(rows["mty_date"]), -12, 0)
            }

            for analytics_type in list_analytics_type:

                tdate = self.close_date

                fund_code = rows["fund_code"]
                asset_type = rows["asset_type"]
                bond_code = rows["bond_code"]

                ccy = rows["ccy"]
                analytics_type = analytics_type
                mty_date = rows["mty_date"]

                val = 0
                opt_date = "N"
                opt_val = 0

                period = analytics_type.split("_")[-1]

                if analytics_type == "YIELD":

                    val = self.get_yield(rows)

                elif analytics_type == "CREDIT":

                    val = self.get_credit(rows)

                elif analytics_type == "SWAP":

                    val = self.get_swap(rows, rows["mty_date"])

                elif analytics_type == "DELTA":

                    val = rows["mty_deltasum"]

                elif "ROLLED" in analytics_type:

                    if mty_date_rolled[period] <= pd.to_datetime(self.close_date):
                        continue

                    if analytics_type.split("_")[0] == "YIELD":
                        val = self.get_yield_rolled(rows, mty_date_rolled[period])

                    elif analytics_type.split("_")[0] == "CREDIT":
                        val = self.get_credit_rolled(rows, mty_date_rolled[period])

                    elif analytics_type.split("_")[0] == "SWAP":
                        val = self.get_swap(rows, mty_date_rolled[period])

                    elif analytics_type.split("_")[0] == "DELTA":
                        val = self.get_pv01(rows, mty_date_rolled[period])

                    else:
                        raise

                    mty_date = mty_date_rolled[period].strftime("%Y%m%d")

                else:
                    raise

                df = pd.DataFrame(columns=list_columns, data=[
                    [tdate, fund_code, asset_type, bond_code, ccy, analytics_type, mty_date, val, opt_date, opt_val]])
                q_.append(df)

        df_bond_anal = pd.concat(q_)
        df_bond_anal = df_bond_anal.rename(columns={"bond_code": "asset_code"})

        return df_bond_anal

    def delete_data(self, table_nm):
        query = f'''
        delete from {table_nm}
        where tdate = '{self.close_date}'
        '''
        execute(query)

    def insert_data(self, table_nm, insert_data):
        query = f'''
        insert into {table_nm} values {insert_data}
        '''
        execute(query)

    def create_bond_anal(self):

        df_update = self.get_df_bond_anal()
        for insert_data in df_update.values:
            self.insert_data("FIC_BOND_ANALYTICS", tuple(insert_data))

    def run(self, **kwargs):

        super().run()
        try:
            self.settting()
            self.delete_data("FIC_BOND_ANALYTICS")  # 업데이트 일자에 존재하는 데이터 삭제
            self.create_bond_anal()
            easily_used.exotic_bond_analytics_temp(self.close_date)
        except Exception as e:

            self.fail(e)

        self.success()
