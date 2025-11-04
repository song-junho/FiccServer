import multiprocessing
import server
import pandas as pd
import server.api.curves
import server.jobs.batch.set_pv
from tqdm import tqdm
from server.lib import market_data
from multiprocessing import Pool
from server.jobs.batch.task import Task

class SetRisk(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

        # 추후 변경 필요! 타 Procedure 에 자주 활용 되는 함수 집합군을 모아 놓자. 2023-09-08
        self.set_pv = server.jobs.batch.set_pv.SetPv(server.logger, self.close_date)

    def get_delta_gamma(self, build_curve_id, rate_type, shift_tenor, shift, std_ccy='ALL'):

        def get_swap_pv():
            pv_stack = []
            for asset_code in df_swap["asset_code"].unique():
                df = df_swap.loc[df_swap["asset_code"] == asset_code].copy()

                # 기준 통화에 따른 환율 적용
                f0 = market_data.get_rate(self.close_date, "KRWUSD")
                if std_ccy == "KRW":
                    df.loc[df["ccy"] == "USD", "pv"] = df.loc[df["ccy"] == "USD", "pv"] * f0
                elif std_ccy == "USD":
                    df.loc[df["ccy"] == "KRW", "pv"] = df.loc[df["ccy"] == "KRW", "pv"] / f0
                else:
                    pass

                pv_pay = df.loc[df["pay_rec"] < 0]["pv"].sum()
                pv_rcv = df.loc[df["pay_rec"] > 0]["pv"].sum()
                pv_stack.append(pv_pay + pv_rcv)

            return sum(pv_stack)

        # 1. shift = 0
        df_swap = self.set_pv.evaluate_swp_pv(build_curve_id, rate_type, shift_tenor=shift_tenor, shift=0, std_ccy=std_ccy, is_delta=True)
        pv = get_swap_pv()

        # 2. shift = shift
        df_swap = self.set_pv.evaluate_swp_pv(build_curve_id, rate_type, shift_tenor=shift_tenor, shift=shift, std_ccy=std_ccy, is_delta=True)
        pv_shift = get_swap_pv()

        # 3. shift = shift+1
        df_swap = self.set_pv.evaluate_swp_pv(build_curve_id, rate_type, shift_tenor=shift_tenor, shift=shift+1,
                                              std_ccy=std_ccy, is_delta=True)
        pv_shift_1 = get_swap_pv()

        delta = pv_shift - pv
        delta_1 = pv_shift_1 - pv_shift

        gamma = delta_1 - delta

        return delta, gamma

    def get_theta(self):
        return 0

    def mp_func(self, list_rate_len, build_curve_id, rate_type, std_ccy, unit):

        dict_tmp = {
            "rate_len": []
            , "delta": []
            , "gamma": []
        }

        for rate_len in tqdm(list_rate_len[:]):
            delta, gamma = self.get_delta_gamma(build_curve_id, rate_type, rate_len, 1, std_ccy=std_ccy)
            delta = int(delta / unit)
            gamma = int(gamma)

            dict_tmp["rate_len"].append(rate_len)
            dict_tmp["delta"].append(delta)
            dict_tmp["gamma"].append(gamma)

        df = pd.DataFrame(dict_tmp)

        return df

    def create_curve_risk(self, build_curve_id, rate_type, std_ccy='ALL'):

        # 모든 상품 risk tenor 통일
        list_rate_len = [3, 6, 9, 12, 18, 24, 30, 36, 48, 60, 72, 84, 96, 108, 120]

        if build_curve_id == "KRW_SWAP_CD3M":

           unit = 10000

        elif build_curve_id == "USD_SWAP_SOFR":

            unit = 1

        elif build_curve_id == "KRWUSD_CCS_3L_SOFR":

            if std_ccy == "KRW":
                unit = 10000
            elif std_ccy == "USD":
                unit = 1
            else:
                unit = 1

        else:
            raise ValueError

        # CRS 인 경우에 XCCY -> CCBS 형태로 instrument 셋을 변경한 후 진행해야 한다.
        # 추후 개발 진행이 필요함.
        if rate_type == "CRS":
            pass

        # 1. DELTA & GAMMA 연산
        process_count = 8

        # 입력 값 리스트 생성
        n = int(len(list_rate_len[:]) / process_count)
        input_list = [[list_rate_len[i * n:(i + 1) * n]] for i in range((len(list_rate_len) + n - 1) // n)]
        for i in range(0, len(input_list)):
            input_list[i].extend([build_curve_id, rate_type, std_ccy, unit])

        p = Pool(process_count)

        output_list = p.starmap(self.mp_func, input_list)
        p.close()
        p.join()

        df = pd.concat(output_list)

        return df

    def run(self, **kwargs):

        super().run()
        try:
            #
            df_irs_krw_risk = self.create_curve_risk("KRW_SWAP_CD3M", "IRS")
            df_irs_usd_risk = self.create_curve_risk("USD_SWAP_SOFR", "IRS")

            # crs 는 irs-krw, irs-usd, crs-krwusd 커브 변화에 대한 delta를 구한다.
            df_crs_krw_usd_risk_0 = self.create_curve_risk("KRWUSD_CCS_3L_SOFR", "CCS", "KRW")
            df_crs_krw_usd_risk_1 = self.create_curve_risk("KRWUSD_CCS_3L_SOFR", "CCS", "USD")
            df_crs_krw_usd_risk_2 = self.create_curve_risk("KRWUSD_CCS_3L_SOFR", "CCS", "KRWUSD")

        except Exception as e:
            self.fail(e)
        self.success()
