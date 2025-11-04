import datetime

from server.db.query_pkg import FicMktData
import pandas as pd
from server.lib.sub_module import CpnSchedule, DateHandler
import server


class MDateHandler:

    def __init__(self):

        self.g_date_handler = DateHandler()
        self.g_date_setup = 0
        self.cpn_schedule = CpnSchedule()

        self.list_holidate = []
        self.list_holidatedes = []

        self.pn = 0
        self.schseq = []
        self.fixdate = []
        self.startdate = []
        self.enddate = []
        self.paydate = []
        self.daycount = []
        self.cvg = []

        self.start_date = server.close_date
        self.end_date = server.close_date

    def get_base_holiday(self):
        if self.g_date_setup == 0:
            self.load_holiday(self.g_date_handler, "bank", "krw", "krw", "krw")
            self.g_date_setup = 1

    def load_holiday(self, date_cls, bank_falg = "bank", ccy1="KRW", ccy2="KRW", ccy3="KRW"):

        df_holiday = FicMktData().holiday_retrv(ccy1, ccy2, ccy3, bank_falg)
        rn = len(df_holiday)

        if rn > 0:

            list_holidate = pd.to_datetime(df_holiday["HOLIDATE"])
            list_holidatedes = df_holiday.values

            # list_holidate = [0] * rn
            # list_holidatedes = [[0] * 4] * rn
            # for i, rows in df_holiday.iterrows():
            #
            #     list_holidate[i] = pd.to_datetime(rows["HOLIDATE"])
            #     list_holidatedes[i][0] = rows["HOLIDATE"]
            #     list_holidatedes[i][1] = rows["DES1"]
            #     list_holidatedes[i][2] = rows["DES2"]
            #     list_holidatedes[i][3] = rows["DES3"]

            date_cls.let_holiday(list_holidate)

            self.list_holidate = list_holidate
            self.list_holidatedes = list_holidatedes


    def get_holiday_list(self, ccy1, ccy2, ccy3):
        date_cls = DateHandler()
        self.load_holiday(date_cls, "bank", ccy1, ccy2, ccy3)

        return self.list_holidatedes

    def get_ccy_holiday(self, ccy1, ccy2, ccy3):

        self.load_holiday(self.g_date_handler, "bank", ccy1, ccy2, ccy3)

    def ccy_tenor_add(self, date1, tenor_nm, ccy1, ccy2, ccy3 = "USD", conv=2):

        self.get_ccy_holiday(ccy1, ccy2, ccy3)
        res = self.g_date_handler.tenor_add(date1, tenor_nm, conv)

        return res

    def day_add(self, date1, k, flag=1):

        self.get_base_holiday()
        res = self.g_date_handler.day_add(date1, k, flag)

        return res

    def week_add(self, date1, k, flag=2):

        self.get_base_holiday()
        res = self.g_date_handler.week_add(date1, k, flag)

        return res

    def month_add(self, date1, k, flag=2):

        self.get_base_holiday()
        res = self.g_date_handler.month_add(date1, k, flag)

        return res

    def tenor_add(self, date1, tenor_nm, conv=2):

        self.get_base_holiday()
        res = self.g_date_handler.tenor_add(date1, tenor_nm, conv)

        return res

    def is_good_day(self, date1) -> str:
        self.get_base_holiday()
        if self.g_date_handler.is_good_day(date1) == 1:
            res = "y"
        else:
            res = "n"
        return res

    def get_day_count(self, date1, date2, flag=1, start_inc=1, end_inc=0) -> int:
        self.get_base_holiday()
        res = self.g_date_handler.get_day_count(date1, date2, flag, start_inc, end_inc)

        return res

    def get_good_day(self, date1, busconvention) -> str:
        self.get_base_holiday()
        res = self.g_date_handler.get_good_day(date1, busconvention)

        return res

    def end_of_month(self, date1, flag=1) -> str:
        self.get_base_holiday()
        res = self.g_date_handler.end_of_month(date1, flag)

        return res

    def end_of_week(self, date1, flag=1) -> str:
        self.get_base_holiday()
        res = self.g_date_handler.end_of_week(date1, flag)

        return res

    def is_eom(self, date1, flag=1) -> int:
        self.get_base_holiday()
        res = self.g_date_handler.is_eom(date1, flag)

        return res

    def get_krw_schedule(self, trade_date, maturity, freq):

        return 0

    def get_bond_cpn_date(self, date_cls, issue_date, mty_date, cpn_freq, conv=1, dcb=5, reset_lag=0, adjusted=0,
                          paylag=0, endadjust=1, fromend=1, long_period=0):

        # 스케줄 클래스 생성 필요 05.02
        schedule = CpnSchedule()

        schedule.schedule_ini(date_cls)
        schedule.let_swp_convention(dcb, conv, adjusted, endadjust, reset_lag, paylag, fromend, long_period, 0, 1)
        schedule.get_swp_schedule(issue_date, issue_date, mty_date, 12 / cpn_freq)

        df_cpn_date = pd.DataFrame(columns=["cpnfixdate", "cpnstartdate", "cpnenddate", "cpndate", "cpncvg"])
        df_cpn_date["cpnfixdate"] = schedule.list_swp_fix_date
        df_cpn_date["cpndate"] = schedule.list_swp_pay_date
        df_cpn_date["cpncvg"] = schedule.list_swp_cvg

        return df_cpn_date

    def get_bond_cpn_date_2(self, date_cls, issue_date, mty_date, cpn_freq, conv=1, dcb=5, reset_lag=0, adjusted=0,
                          paylag=0, endadjust=1, fromend=1, long_period=0, eom=0):
        # cpn_freq : number of coupons in a year
        # 스케줄 클래스 생성 필요 05.02
        schedule = CpnSchedule()

        schedule.schedule_ini(date_cls)
        schedule.let_swp_convention(dcb, conv, adjusted, endadjust, reset_lag, paylag, fromend, long_period, 0, 1)
        schedule.get_swp_schedule(issue_date, issue_date, mty_date, 12 / cpn_freq, 0, 0, eom)

        df_cpn_date = pd.DataFrame(columns=["cpnfixdate", "cpnstartdate", "cpnenddate", "cpndate", "cpncvg"])
        df_cpn_date["cpnfixdate"] = schedule.list_swp_fix_date
        df_cpn_date["cpnstartdate"] = schedule.list_swp_start_date
        df_cpn_date["cpnenddate"] = schedule.list_swp_end_date
        df_cpn_date["cpndate"] = schedule.list_swp_pay_date
        df_cpn_date["cpncvg"] = schedule.list_swp_cvg

        return df_cpn_date

    def get_schedule(self, rate_ccy, ccy1, ccy2, ccy3, issue_date, maturity_date, cpn_freq, conv, dcb, reset_lag, adjusted, pay_lag, end_adjust=1, from_end=1, long_period=0):

        return 0

    def reset_gdate_setup(self):

        self.g_date_setup = 0