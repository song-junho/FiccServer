import server
from server.jobs.batch.task import Task
from server.db.query_pkg.fic_close_main import FicCloseMain
from server.db.query_pkg.fic_close_write import FicCloseWrite
from server.db.query_pkg.fic_close_read import FicCloseRead
from server.lib.sub_module import DateHandler, MDateHandler, CpnSchedule
from server.lib.sub_module import easily_used, BmCurve
from server.db.query_pkg.fic_numeric_pack import FicNumericPack
from server.lib import market_data, pricing
from server.db.query_pkg.test_mh import TEST_MH
from server.lib.ois import OIS
import pandas as pd
from tqdm import tqdm
from server.db.ficc_sql import execute


class Ccypart1closeRenewal(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

        self.dict_trade_type = {
            "KRW_SWAP_CD3M": [0, 13]
            , "USD_SWAP_SOFR": [3, 4]
            , "KRWUSD_CCS_3F_SOFR": [1, 2]
            , "KRWUSD_CCS_3L_SOFR": [1, 2]
            , "EUR_SWAP_ESTR": [5]
            , "KRW_SWAP_KOFR": [99]
        }

    @staticmethod
    def tb_ratefix(close_date, ccy=".", rate_id="."):

        FicCloseWrite().tb_rate_fix(MDateHandler().day_add(pd.to_datetime(close_date), -5, 1).strftime("%Y%m%d"),
                                    close_date, ccy, rate_id)
        FicCloseWrite().payment_cal(close_date)

    def load_swap_schedule(self, close_date):

        # 신규 swap 거래
        df_new_swap = FicCloseRead.ccy_new_swap(close_date, "ALL", "ALL", pswaptype=0)

        date_cls = easily_used.get_date_cls("KRW")

        # CD3M , swap_convention 정의
        swap_sch_cd3m = CpnSchedule()
        swap_sch_cd3m.schedule_ini(date_cls)
        swap_sch_cd3m.let_swp_convention(dcb=1, rollconv=2, adjusted=1, endadjust=1, resetlag=1,
                                      paylag=0, fromend=1, longperiod=0, arrears=0, payend=1)
        swap_sch_cd3m.let_swp_freq(freq=3)

        # KOFR , swap_convention 정의 , paylag = 2
        swap_sch_kofr = CpnSchedule()
        swap_sch_kofr.schedule_ini(date_cls)
        swap_sch_kofr.let_swp_convention(dcb=1, rollconv=2, adjusted=1, endadjust=1, resetlag=1,
                                         paylag=2, fromend=1, longperiod=0, arrears=0, payend=1)
        swap_sch_kofr.let_swp_freq(freq=3)

        # 신규 swap 거래 schedule insert
        for i, rows in df_new_swap.iterrows():

            assetcode = rows["assetcode"]
            fundcode = rows["fundcode"]
            notional = rows["notional"]
            eff_date = rows["eff_date"]
            mty_date = rows["mty_date"]
            trade_type = rows["trade_type"]

            # Trade Type 에 따라 swap_sch 지정
            if trade_type in self.dict_trade_type["KRW_SWAP_CD3M"]:
                swap_sch = swap_sch_cd3m
            elif trade_type in self.dict_trade_type["KRW_SWAP_KOFR"]:
                swap_sch = swap_sch_kofr
            else:
                swap_sch = swap_sch_cd3m

            nom_mty_date = date_cls.month_add(pd.to_datetime(eff_date), round(FicNumericPack().getcvg(eff_date, mty_date, dcb=1) *12, 0), 0)
            nom_mty_date = pd.to_datetime(nom_mty_date)

            # end_of_month 유무에 따라 swap_sch 초기화
            if MDateHandler().is_eom(pd.to_datetime(close_date), 0) is True:
                swap_sch.get_swp_schedule(pd.to_datetime(eff_date), pd.to_datetime(eff_date), nom_mty_date, 3, 0, 0, 1)
            else:
                swap_sch.get_swp_schedule(pd.to_datetime(eff_date), pd.to_datetime(eff_date), nom_mty_date, 3)

            sch_count = swap_sch.swp_pay_count

            for j in range(sch_count):

                periodseq = j
                fixdate = swap_sch.list_swp_fix_date[j].strftime('%Y%m%d')
                startdate = swap_sch.list_swp_start_date[j].strftime('%Y%m%d')
                enddate = swap_sch.list_swp_end_date[j].strftime('%Y%m%d')
                paydate = swap_sch.list_swp_pay_date[j].strftime('%Y%m%d')

                daycnt = (pd.to_datetime(enddate) - pd.to_datetime(startdate)).days
                ccy = 'KRW'
                addmargin = 0

                # 고정 및 변동 금리 schedule leg insert
                for k in range(2):

                    if k == 0:
                        payrec = rows["payrec"]
                        rateid = "FIXED"
                        fixed_rate = rows["fixed_rate"]
                    else:
                        payrec = rows["payrec"] * (-1)
                        rateid = "KRWCD3M"
                        fixed_rate = 0

                    FicCloseWrite.swap_schedule_load(passetcode=assetcode, pfundcode=fundcode, ppayrec=payrec, pperiodseq=periodseq, pccy='KRW',
                                                     pnotional=notional, prateid=rateid, pfixingdate=fixdate, pstartdate=startdate, penddate=enddate,
                                                     ppaydate=paydate, pdaycnt=daycnt, prate=fixed_rate, paddmargin=addmargin)

    @ staticmethod
    def rate_fixing(value_date, rate_id):

        date_cls = easily_used.get_date_cls("USD")

        last_date = date_cls.day_add(pd.to_datetime(value_date), -2, 1)

        # swap_sch 호출
        # 마감일에 지급일인 경우에도 스케쥴 불러오기
        df_swap_sch = easily_used.get_swap_sch(last_date.strftime("%Y%m%d"))
        df_swap_sch = df_swap_sch[df_swap_sch["rate_id"] == rate_id].reset_index(drop=True)

        # SOFR 금리 호출
        cls_ois = OIS(value_date)

        df_swap_sch = df_swap_sch[df_swap_sch["start_date"] <= last_date.strftime("%Y%m%d")].reset_index(drop=True)
        for i, swap_sch in tqdm(df_swap_sch.iterrows(), total=len(df_swap_sch)):

            start_date = pd.to_datetime(swap_sch["start_date"])
            end_date = pd.to_datetime(swap_sch["end_date"])
            pay_date = pd.to_datetime(swap_sch["pay_date"])

            obs_period_shift = swap_sch["obs_period_shift"]
            look_back = swap_sch["look_back"]
            add_margin = swap_sch["add_margin"]
            compounding_methd = swap_sch["compounding_methd"]

            if (end_date <= last_date) | (pay_date == pd.to_datetime(value_date)):
                rate_fixing_date = end_date
                calc_end_date = end_date
            else:
                rate_fixing_date = last_date
                calc_end_date = value_date

            rate = cls_ois.compounding_rate(start_date, rate_fixing_date, obs_period_shift, look_back, add_margin,
                                            compounding_methd)
            cvg = FicNumericPack().getcvg(swap_sch["start_date"], calc_end_date, swap_sch["day_cnt_basis"])

            swap_sch["fixing_rate"] = rate
            swap_sch["pay_amt"] = rate * cvg * swap_sch["notional"]

            # swap_sch 업데이트
            TEST_MH().update_swap_rfr_schedule(passet_code=swap_sch["asset_code"],
                                               pperiod_seq=swap_sch["period_seq"],
                                               pccy=swap_sch["ccy"],
                                               prate_id=swap_sch["rate_id"],
                                               pstart_date=swap_sch["start_date"],
                                               pend_date=swap_sch["end_date"],
                                               pfixing_rate=swap_sch["fixing_rate"],
                                               ppay_amt=swap_sch["pay_amt"],
                                               )


    @ staticmethod
    def get_swap_pv(df_swap_trade, df_swap_sch, dict_trade_type, build_curve_id, close_date):

        def preprocessing(df_):

            df_ = df_.copy()

            df_["tdate"] = close_date
            df_["base_ccy"] = 'KRW'
            df_["model_nm"] = 'BLACKLR'
            df_["ntl_pv"] = 0
            df_["acc_int"] = 0

            df_ = df_.rename(columns={"rate_id": "leg_nm", "pv": "leg_pv"})

            df_["leg_nm"] = df_["leg_nm"].replace({"KRWCD3M": "FLT"})
            df_ = df_[["tdate", "fund_code", "asset_code", "base_ccy", "ccy", "leg_nm", "pay_rec", "model_nm", "ntl_pv",
                 "leg_pv", "acc_int"]]

            return df_

        list_asset_code = df_swap_trade.loc[
            df_swap_trade["trade_type"].isin(dict_trade_type[build_curve_id]), "asset_code"].unique()

        if build_curve_id in ["KRW_SWAP_CD3M", 'KRW_SWAP_KOFR']:

            cls_swap_curve = server.api.get_curve(build_curve_id, close_date)
            df_swap_pv = pricing.get_irs_pv(cls_swap_curve, list_asset_code, df_swap_sch, close_date)
            df_swap_pv = df_swap_pv.groupby(["asset_code", "fund_code", "pay_rec", "rate_id", "ccy"]).sum()[["pv"]].reset_index(drop=False)

        elif build_curve_id in ["KRWUSD_CCS_3L_SOFR", "USD_SWAP_SOFR"]:

            cls_swap_curve_crs = server.api.get_curve("KRWUSD_CCS_3L_SOFR", close_date)
            cls_swap_curve_irs_ccy_0 = server.api.get_curve("KRW_SWAP_CD3M", close_date)
            cls_swap_curve_irs_ccy_1 = server.api.get_curve("USD_SWAP_SOFR", close_date)

            df_swap_pv = pricing.get_crs_pv(cls_swap_curve_crs, cls_swap_curve_irs_ccy_0, cls_swap_curve_irs_ccy_1, list_asset_code, df_swap_sch, close_date, ccy_0="KRW", ccy_1="USD")
            df_swap_pv = df_swap_pv.groupby(["asset_code", "fund_code", "pay_rec", "rate_id", "ccy"]).sum()[["pv"]].reset_index(drop=False)

        elif build_curve_id in ['EUR_SWAP_ESTR']:
            cls_swap_curve_crs = server.api.get_curve("EUR_SWAP_ESTR", close_date)
            cls_swap_curve_irs_ccy_0 = server.api.get_curve("KRW_SWAP_CD3M", close_date)
            cls_swap_curve_irs_ccy_1 = server.api.get_curve("EUR_SWAP_ESTR", close_date)

            df_swap_pv = pricing.get_crs_pv(cls_swap_curve_crs, cls_swap_curve_irs_ccy_0, cls_swap_curve_irs_ccy_1,list_asset_code, df_swap_sch, close_date, ccy_0="KRW", ccy_1="EUR")
            df_swap_pv = df_swap_pv.groupby(["asset_code", "fund_code", "pay_rec", "rate_id", "ccy"]).sum()[
                ["pv"]].reset_index(drop=False)

        else:
            raise

        # insert 전에 전처리
        df_swap_pv = preprocessing(df_swap_pv)

        return df_swap_pv

    def create_swap_schedule(self):
        """
        신규 swap_trade에 대한 swap_sch 생성
        :return:
        """
        self.load_swap_schedule(self.close_date)

    def update_fixing_rate(self):
        """
        fixing_rate  생성
        :return:
        """
        date_cls = easily_used.get_date_cls("KRW")

        self.tb_ratefix(self.close_date, "KRW")
        self.tb_ratefix(date_cls.day_add(pd.to_datetime(self.close_date), -1, 0).strftime("%Y%m%d"), "USD")
        self.rate_fixing(self.close_date, "USDSOFRON")

        # swap_book 업데이트 (오전에 어차피 돌아감)
        # FicCloseMain().ccy_swap_close(self.close_date, "KRW", 0, "ALL", "ALL")

    def delete_swap_value(self):

        query = f'''
        DELETE FROM FIC_SWAP_VALUE    
        WHERE 1=1
        AND TDATE = '{self.close_date}' 
        AND model_nm = 'BLACKLR'
        '''
        execute(query)


    def update_swap_value(self):
        """
        swap_value 생성
        :return:
        """

        # 당일자 데이터 초기화
        self.delete_swap_value()

        # swap 거래(보유) 및 swap schedule 초기화
        df_swap_trade = easily_used.get_swap_trade(self.close_date, False)
        df_swap_sch = easily_used.get_swap_sch(self.close_date, False)

        df_swap_pv = self.get_swap_pv(df_swap_trade, df_swap_sch, self.dict_trade_type, "KRW_SWAP_CD3M", self.close_date)
        server.lib.easily_used.insert_many("FIC_SWAP_VALUE", df_swap_pv)

        df_swap_pv = self.get_swap_pv(df_swap_trade, df_swap_sch, self.dict_trade_type, "USD_SWAP_SOFR", self.close_date)
        server.lib.easily_used.insert_many("FIC_SWAP_VALUE", df_swap_pv)

        df_swap_pv = self.get_swap_pv(df_swap_trade, df_swap_sch, self.dict_trade_type, "KRWUSD_CCS_3L_SOFR", self.close_date)
        server.lib.easily_used.insert_many("FIC_SWAP_VALUE", df_swap_pv)

        #df_swap_pv = self.get_swap_pv(df_swap_trade, df_swap_sch, self.dict_trade_type, "EUR_SWAP_ESTR", self.close_date)
        #server.lib.easily_used.insert_many("FIC_SWAP_VALUE", df_swap_pv)

        #df_swap_pv = self.get_swap_pv(df_swap_trade, df_swap_sch, self.dict_trade_type, "KRW_SWAP_KOFR", self.close_date)
        #server.lib.easily_used.insert_many("FIC_SWAP_VALUE", df_swap_pv)

    def run(self, **kwargs):

        super().run()
        try:

            # 1. 신규 swap_trade에 대한 swap_sch 생성
            self.create_swap_schedule()

            # 2. fixing_rate 생성
            self.update_fixing_rate()

            # # 3. swap_value 생성
            self.update_swap_value()

        except Exception as e:

            self.fail(e)

        self.success()
