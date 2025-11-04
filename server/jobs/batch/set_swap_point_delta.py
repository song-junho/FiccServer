from server.lib.curve import IrsCurve
import server

from datetime import datetime
import pandas as pd
import server.api.curves
import server.jobs.batch.set_pv
from server.db.query_pkg import CurveBuilding
from server.lib.sub_module import DateHandler, MDateHandler, CpnSchedule
import pickle
from server.lib import market_data, pricing
from server.lib.sub_module import easily_used
from server.jobs.batch.task import Task
from server.db.ficc_sql import execute, executemany

class SetSwapPointDelta(Task):

    """
    CCY SPREAD에 대한 FX Margin DELTA 테이블 생성
    """

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

        # 추후 변경 필요! 타 Procedure 에 자주 활용 되는 함수 집합군을 모아 놓자. 2023-09-08
        self.set_pv = server.jobs.batch.set_pv.SetPv(server.logger, self.close_date)

    def get_swp_sch(self, rows, date_cls):

        # 1. KRW 현금흐름
        curve_conv = CurveBuilding().get_crs_conv(rows["curve_id"])
        curve_conv.columns = list(map(lambda x: x.lower(), curve_conv.columns))  # 칼럼명 소문자 변환
        curve_conv = curve_conv.loc[0]

        # 1. ccy0 swap_sch 생성
        swap_sch_0 = CpnSchedule()
        swap_sch_0.schedule_ini(date_cls)
        swap_sch_0.let_swp_convention(dcb=curve_conv["dcb1"], rollconv=curve_conv["rollconv1"],
                                      resetlag=curve_conv["resetlag1"],
                                      paylag=2)
        swap_sch_0.let_swp_freq(curve_conv["freq1"])

        # 2. ccy1 swap_sch 생성
        swap_sch_1 = CpnSchedule()
        swap_sch_1.schedule_ini(date_cls)
        swap_sch_1.let_swp_convention(dcb=curve_conv["dcb2"], rollconv=curve_conv["rollconv2"],
                                      resetlag=curve_conv["resetlag2"],
                                      paylag=2)
        swap_sch_1.let_swp_freq(curve_conv["freq2"])

        swap_sch_0.get_swp_schedule_bylen(pd.to_datetime(str(self.close_date)), rows["start_date"],
                                          rows["rate_len"], swap_sch_0.swp_freq)
        swap_sch_1.get_swp_schedule_bylen(pd.to_datetime(str(self.close_date)), rows["start_date"],
                                          rows["rate_len"], swap_sch_1.swp_freq)

        return swap_sch_0, swap_sch_1

    def get_swp_point(self, swap_sch_0, swap_sch_1, f0, shift, rows, curve_id_0, curve_id_1):

        shift = shift * 0.0001 # bp 단위 변환

        # 1. KRW(ccy_0) 현금흐름
        list_pay_date = swap_sch_0.list_pay_date
        list_start_date = swap_sch_0.list_start_date
        list_end_date = swap_sch_0.list_end_date
        list_swp_cvg = swap_sch_0.list_swp_cvg

        pv_ccy_0 = 0
        for pay_date, start_date, end_date, cvg in zip(list_pay_date, list_start_date, list_end_date, list_swp_cvg):

            dcf_0 = server.api.curves.get_curve(curve_id_0).get_dcf(start_date)
            dcf_1 = server.api.curves.get_curve(curve_id_0).get_dcf(end_date)

            r = (dcf_0 / dcf_1 - 1) / cvg + rows["rate"] + shift

            dcf = server.api.curves.get_curve(curve_id_0).get_dcf(pay_date)

            # PV: 원화
            pv_ccy_0 += r * cvg * dcf

        # 2. 달러(변동)(ccy_1)
        list_pay_date = swap_sch_1.list_pay_date
        list_start_date = swap_sch_1.list_start_date
        list_end_date = swap_sch_1.list_end_date
        list_swp_cvg = swap_sch_1.list_swp_cvg

        pv_ccy_1 = 0
        for pay_date, start_date, end_date, cvg in zip(list_pay_date, list_start_date, list_end_date, list_swp_cvg):

            dcf_0 = server.api.curves.get_curve(curve_id_1).get_dcf(start_date)
            dcf_1 = server.api.curves.get_curve(curve_id_1).get_dcf(end_date)

            r = (dcf_0 / dcf_1 - 1) / cvg

            dcf = server.api.curves.get_curve(curve_id_1).get_dcf(pay_date)

            # PV: 원화
            pv_ccy_1 += r * cvg * dcf

        fx_margin = (pv_ccy_0 - pv_ccy_1) * f0 / server.api.curves.get_curve(curve_id_0).get_dcf(list_pay_date[-1])

        return fx_margin

    def calc_data(self, ccy_0, ccy_1):

        curve_id_0 = pricing.get_build_curve_id("IRS", ccy_0)
        curve_id_1 = pricing.get_build_curve_id("IRS", ccy_1)
        curve_id_2 = pricing.get_build_curve_id("CRS", ccy_0, ccy_1)

        build_curve_class = pickle.loads(server.redis_client.get(curve_id_2))
        df_instrument = build_curve_class.df_instruments.reset_index(drop=True)

        # 스팟 환율
        f0 = market_data.get_rate(self.close_date, ccy_0 + ccy_1)

        # 통화별 통합 휴일
        date_cls = easily_used.get_date_cls(ccy_0, ccy_1)

        # swap_point 생성
        q_ = []
        # list_column = ["tenor_nm", "tenor_len", "ccy_shift", "swap_point"]
        list_column = ["tenor_nm", "tenor_len", "ccy_chg", "swap_point_chg"]

        for i, rows in df_instrument.iterrows():

            swap_sch_0, swap_sch_1 = self.get_swp_sch(rows, date_cls)

            swp_point_main = self.get_swp_point(swap_sch_0, swap_sch_1, f0, 0, rows, curve_id_0, curve_id_1)
            for shift in [1]:
                swp_point = self.get_swp_point(swap_sch_0, swap_sch_1, f0, shift, rows, curve_id_0, curve_id_1)
                swp_point_chg = swp_point - swp_point_main
                swp_point_chg = round(swp_point_chg, 3)
                q_.append(
                    pd.DataFrame(columns=list_column, data=[[rows["tenor_nm"], rows["rate_len"], shift, swp_point_chg]]))
        df_swap_point_delta = pd.concat(q_).reset_index(drop=True)


        return df_swap_point_delta

    def insert_db(self, df):

        rows = [tuple(x) for x in df.to_records(index=False)]
        execute("DELETE FROM FIC_SWAP_POINT_DELTA")
        executemany("INSERT INTO FIC_SWAP_POINT_DELTA (TENOR_NM, TENOR_LEN, CCY_SPREAD_CHG, SWAP_POINT_CHG) VALUES (:1, :2, :3, :4)", df.values.tolist())

    def run(self, **kwargs):

        super().run()
        try:

            df = self.calc_data("KRW", "USD")
            self.insert_db(df)

        except Exception as e:

            self.fail(e)

        self.success()
