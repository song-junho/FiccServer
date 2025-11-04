import server

from datetime import datetime, timedelta
import pandas as pd
import server.api.curves
from dateutil.relativedelta import relativedelta
from tqdm import tqdm
from server.db.query_pkg.fic_numeric_pack import FicNumericPack
from server.lib import market_data, pricing
from server.lib.sub_module import easily_used
from server.jobs.batch.task import Task
from server.db.ficc_sql import read_sql


class SetPv(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

        self.cache_swap_pv = {}  # swap 평가 캐시

        # swap trade type
        self.dict_trade_type = {
            "KRW_SWAP_CD3M": [0, 13]
            , "USD_SWAP_SOFR": [3, 4]
            , "KRWUSD_CCS_3F_SOFR": [1, 2]
            , "KRWUSD_CCS_3L_SOFR": [1, 2]
        }

    def get_swp_trade(self, list_trade_type, ccy, ccy2, is_fx=False):

        # fx-swap 거래는 ccy_trade 내역 호출
        if is_fx:
            query = f'''
            select * from fic_ccy_trade
            where 1=1
            and ccy = '{ccy}'
            and ccy2 = '{ccy2}'
            and tdate <= {self.close_date}
            and valdate > {self.close_date}
            and trade_type = 'f'
            and fund_code in (
                select fund_code from fic_fund_code
                where 1=1
                and dep_type = 352
            )
            '''
        # 기타 swap 거래는 swap_trade 내역 호출
        else:
            query = f'''
            select * from fic_swap_trade
            where 1=1
            and (trade_status = 1 or ( trade_status = 0 and trade_end_date > {self.close_date}))
            and MTY_DATE > {self.close_date}
            and TRADE_DATE <= {self.close_date}
            and trade_type in {tuple(list_trade_type)}
            and ccy = '{ccy}'
            and ccy2 = '{ccy2}'
            and fund_code in (
                select fund_code from fic_fund_code
                where 1=1
                and dep_type = 352
            )
            '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        return df

    def get_swp_sch(self, is_ficc_fund=True, std_ccy='ALL'):

        if is_ficc_fund:
            query = f'''
            select * from fic_swap_schedule
            where 1=1 
            and pay_date >= {self.close_date}
            and fund_code in (
                select fund_code from fic_fund_code
                where 1=1
                and dep_type = 352
            )
            and ccy = case '{std_ccy}' when 'ALL' then ccy else '{std_ccy}' end
            order by RATE_ID , pay_date
            '''
            df = read_sql(query, server.conn)
        else:

            query = f'''
            select * from fic_swap_schedule
            where 1=1 
            and pay_date >= {self.close_date}
            and ccy = case '{std_ccy}' when 'ALL' then ccy else '{std_ccy}' end
            order by RATE_ID , pay_date
            '''
            df = read_sql(query, server.conn)

        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        return df

    def get_fixing_rate(self, dict_cache, rows, build_curve_id, shift_tenor=None, shift=0, dcb=2):
        """
        미확정 변동금리 생성
        :param dict_cache:
        :param rows:
        :param build_curve_id:
        :param shift_tenor: 변경 rate_id
        :param shift: 변경값 (bp)
        :param dcb:
        :return:
        """

        start_date = rows["start_date"]
        end_date = rows["end_date"]

        cls_swap_curve = server.api.curves.get_curve(build_curve_id)

        # 변동금리 - 1. CD 3개월 현금흐름 생성
        if (rows["rate_id"] == "KRWCD3M") & (rows["fixing_rate"] == 0):

            dcf_0 = cls_swap_curve.get_dcf(start_date, shift_tenor=shift_tenor, shift=shift)
            dcf_1 = cls_swap_curve.get_dcf(end_date, shift_tenor=shift_tenor, shift=shift)

            cvg = 91 / 365

            fix_r = (1 / cvg) * (dcf_0 / dcf_1 - 1)

        # 변동금리 - 2. USDSOFRON 현금흐름 생성
        elif rows["rate_id"] == "USDSOFRON":

            # 변동금리 - 2-1. 경과이자가 쌓인 경우
            if (self.close_date < end_date) & (self.close_date > start_date):

                dcf_1 = cls_swap_curve.get_dcf(end_date, shift_tenor=shift_tenor, shift=shift)

                cvg_0 = FicNumericPack().getcvg(pd.to_datetime(start_date), pd.to_datetime(self.close_date),
                                                dcb=dcb)
                cvg_1 = FicNumericPack().getcvg(pd.to_datetime(self.close_date), pd.to_datetime(end_date), dcb=dcb)

                r0 = rows["fixing_rate"]  # 기 적용된 금리
                r1 = (1 / dcf_1 - 1) / cvg_1

                cvg = cvg_0 + cvg_1

                fix_r = ((1 + r0 * cvg_0) * (1 + r1 * cvg_1) - 1) / cvg + rows["add_margin"]


            # 변동금리 - 2-2. 금리 픽싱이 안된 경우
            elif (rows["fixing_rate"]) == 0 & (rows["add_margin"] == 0):

                dcf_0 = cls_swap_curve.get_dcf(start_date, shift_tenor=shift_tenor, shift=shift)
                dcf_1 = cls_swap_curve.get_dcf(end_date, shift_tenor=shift_tenor, shift=shift)

                cvg = FicNumericPack().getcvg(pd.to_datetime(start_date), pd.to_datetime(end_date), dcb=dcb)  # 타겟 cvg

                fix_r = (1 / cvg) * (dcf_0 / dcf_1 - 1)

            # 변동금리 - 2-3. add_margin 이 있는 경우
            elif rows["add_margin"] > 0:

                dcf_0 = cls_swap_curve.get_dcf(start_date, shift_tenor=shift_tenor, shift=shift)
                dcf_1 = cls_swap_curve.get_dcf(end_date, shift_tenor=shift_tenor, shift=shift)

                cvg = FicNumericPack().getcvg(pd.to_datetime(start_date), pd.to_datetime(end_date), dcb=dcb)  # 타겟 cvg

                fix_r = (1 / cvg) * (dcf_0 / dcf_1 - 1) + rows["add_margin"]

            else:
                fix_r = rows["fixing_rate"]
                cvg = FicNumericPack().getcvg(pd.to_datetime(start_date), pd.to_datetime(end_date), dcb=dcb)  # 타겟 cvg

        else:
            fix_r = rows["fixing_rate"]
            cvg = FicNumericPack().getcvg(pd.to_datetime(start_date), pd.to_datetime(end_date), dcb=dcb)  # 타겟 cvg

        return fix_r, cvg

    def set_col_dcf(self, df_swap, build_curve_id, item_type, shift_tenor=None, shift=0, std_ccy=None):
        """
        DCF 데이터 칼럼 생성
        :param df_swap: 스왑 거래 스케줄
        :param build_curve_id: build_curve_id
        :param item_type: irs, ccs 구분 값
        :param shift_tenor: 변경 rate_id
        :param shift: 변경값 (bp)
        :return:
        """

        dict_cache = {}  # 캐시 역할

        df_swap["dcf"] = 1
        is_curve_id_krw = False  # 중간 중간 build curve id 적용이 바뀌기 때문에 이를 제어할 변수..
        for i, rows in tqdm(df_swap.iterrows(), total=df_swap.shape[0]):

            pay_date = rows["pay_date"]
            rate_id = rows["rate_id"]
            dcb = rows["day_cnt_basis"]

            if item_type == "IRS":

                dcf = server.api.curves.get_dcf(build_curve_id, pay_date, shift_tenor=shift_tenor, shift=shift)

            elif item_type in ["CCS", "CRS"]:
                """
                1. std_ccy: KRW
                      KRW 현금흐름, IRS-KRW 커브 instrument 변경 후 dcf 산출
                      USD 현금흐름, CCS-KRWUSD 커브의 instrument 중 KRW 변경 후 dcf 산출

                2. std_ccy: USD
                      KRW 현금흐름, 변경 x
                      USD 현금흐름, CCS-KRWUSD 커브의 instrument 중 USD 변경 후 dcf 산출

                3. std_ccy: KRWUSD
                      KRW 현금흐름, 변경 x
                      USD 현금흐름, CCS-KRWUSD 커브의 instrument 중 KRWUSD 변경 후 dcf 산출
                """
                if std_ccy == "KRW":

                    if rows["ccy"] == "KRW":
                        is_curve_id_krw = True
                        dcf = server.api.curves.get_dcf("KRW_SWAP_CD3M", pay_date, shift_tenor=shift_tenor, shift=shift,
                                           std_ccy=std_ccy)

                    elif rows["ccy"] == "USD":
                        dcf = server.api.curves.get_dcf(build_curve_id, pay_date)

                elif std_ccy == "USD":

                    if rows["ccy"] == "KRW":
                        is_curve_id_krw = True
                        dcf = server.api.curves.get_dcf("KRW_SWAP_CD3M", pay_date)

                    elif rows["ccy"] == "USD":
                        dcf = server.api.curves.get_dcf(build_curve_id, pay_date, shift_tenor=shift_tenor,
                                           shift=shift,
                                           std_ccy=std_ccy)

                elif std_ccy == "KRWUSD":

                    if rows["ccy"] == "KRW":
                        is_curve_id_krw = True
                        dcf = server.api.curves.get_dcf("KRW_SWAP_CD3M", pay_date)

                    elif rows["ccy"] == "USD":
                        dcf = server.api.curves.get_dcf(build_curve_id, pay_date, shift_tenor=shift_tenor,
                                           shift=shift,
                                           std_ccy=std_ccy)

                else:
                    if rows["ccy"] == "KRW":
                        is_curve_id_krw = True
                        dcf = server.api.curves.get_dcf("KRW_SWAP_CD3M", pay_date)
                    elif rows["ccy"] == "USD":
                        dcf = server.api.curves.get_dcf(build_curve_id, pay_date)

            if df_swap.loc[i, "fixing_rate"] == 0:
                fix_r, cvg = self.get_fixing_rate(dict_cache, rows,
                                                  build_curve_id if is_curve_id_krw else "KRW_SWAP_CD3M",
                                                  shift_tenor=shift_tenor, shift=shift, dcb=dcb)

                df_swap.loc[i, "fixing_rate"] = fix_r
                df_swap.loc[i, "pay_amt"] = fix_r * cvg * df_swap.loc[i, "notional"]
            else:
                pass

            df_swap.loc[i, "dcf"] = dcf
            is_curve_id_krw = False

        return df_swap

    def evaluate_swp_pv(self, build_curve_id, item_type, shift_tenor=None, shift=0, is_ficc_fund=True, std_ccy='ALL', df_swap_trade=None, is_fx=False, is_delta=False, day_add=0):
        """
        SWAP 상품 평가
        :return:
        """

        df_swap_sch = easily_used.get_swap_sch(self.close_date, is_ficc_fund=is_ficc_fund)

        if df_swap_trade is None:

            if build_curve_id == "KRW_SWAP_CD3M":
                list_trade_type = [0, 13]
                ccy, ccy2 = "KRW", "KRW"
            elif build_curve_id == "USD_SWAP_SOFR":
                list_trade_type = [3, 4]
                ccy, ccy2 = "USD", "USD"
            elif (build_curve_id == "KRWUSD_CCS_3F_SOFR") or (build_curve_id == "KRWUSD_CCS_3L_SOFR"):
                list_trade_type = [1, 2]
                ccy, ccy2 = "KRW", "USD"
            else:
                raise ValueError

            df_swap_trade = self.get_swp_trade(list_trade_type, ccy, ccy2, is_fx=is_fx)

        list_asset_code = df_swap_trade[df_swap_trade["trade_type"].isin(self.dict_trade_type[build_curve_id])]["asset_code"].to_list()
        if item_type == "IRS":
            cls_swap_curve = server.api.curves.get_curve(build_curve_id, self.close_date, std_ccy=std_ccy, shift_tenor_len=shift_tenor, shift=shift, is_delta=is_delta, day_add=day_add)
            df_swap = pricing.get_irs_pv(cls_swap_curve, list_asset_code, df_swap_sch, self.close_date)
        elif item_type == "CCS":

            cls_swap_curve_crs = server.api.curves.get_curve(build_curve_id, self.close_date, std_ccy=std_ccy, shift_tenor_len=shift_tenor, shift=shift, is_delta=is_delta, day_add=day_add)

            cls_swap_curve_irs_ccy0 = server.api.curves.get_curve("KRW_SWAP_CD3M", self.close_date, std_ccy=std_ccy,
                                                             shift_tenor_len=shift_tenor, shift=shift,
                                                             is_delta=is_delta, day_add=day_add)
            cls_swap_curve_irs_ccy1 = server.api.curves.get_curve("USD_SWAP_SOFR", self.close_date, std_ccy=std_ccy,
                                                                  shift_tenor_len=shift_tenor, shift=shift,
                                                                  is_delta=is_delta, day_add=day_add)

            if is_fx:
                df_swap = pricing.get_fx_swap_pv(cls_swap_curve_crs, cls_swap_curve_irs_ccy0, df_swap_trade)
            else:
                df_swap = pricing.get_crs_pv(cls_swap_curve_crs, cls_swap_curve_irs_ccy0, cls_swap_curve_irs_ccy1, list_asset_code, df_swap_sch,
                                             self.close_date, ccy_0=ccy, ccy_1=ccy2)
        else:
            raise

        return df_swap

    def run(self, **kwargs):
        super().run()
        try:

            # Run 로직
            df_irs_krw_pv = self.evaluate_swp_pv("KRW_SWAP_CD3M", "IRS")
            df_irs_usd_pv = self.evaluate_swp_pv("USD_SWAP_SOFR", "IRS")
            df_ccs_krw_usd_pv = self.evaluate_swp_pv("KRWUSD_CCS_3F_SOFR", "CCS")
            df_ccs_krw_usd_pv_0 = self.evaluate_swp_pv("KRWUSD_CCS_3L_SOFR", "CCS")
            df_ccs_krw_usd_pv_0 = self.evaluate_swp_pv("KRWUSD_CCS_3F_SOFR", "CCS", is_fx=True)
            df_ccs_krw_usd_pv_1 = self.evaluate_swp_pv("KRWUSD_CCS_3L_SOFR", "CCS", is_fx=True)

            # 각 SWAP 평가값을 DB에 insert 하는 부분 추가 필요 , 자체 손익 계산시 활용됨 , 2023-09-08

        except Exception as e:
            self.fail(e)

        self.success()
