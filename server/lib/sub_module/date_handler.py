import pandas as pd
from server.lib.sub_module.m_numeric import *


class DateHandler:

    def __init__(self):

        self.holiday_count = 0
        self.holiday = []

    def let_holiday(self, date_seq):

        try:
            self.holiday_count = len(date_seq)
            self.holiday = date_seq
        except:
            self.holiday_count = 0

    def get_holiday(self):

        return self.holiday

    def get_holiday_cnt(self):

        return self.holiday_count

    def oneday_add(self, date1):

        return nextbizday(self.holiday, date1)

    def oneday_sub(self, date1):

        return prevbizday(self.holiday, date1)

    def day_add(self, date1, k, flag=0):

        return incbizday(self.holiday, date1, k, flag)

    def week_add(self, date1, k, conv):

        return incweekbyconv(self.holiday, date1, k, conv)

    def month_add(self, date1, k, conv):
        # 개발 필요 (05.04)
        return incmonthbyconv(self.holiday, date1, k, conv)

    def is_good_day(self, date1):

        return isbizday(self.holiday, date1)

    def get_good_day(self, date1, conv):

        return bizdaybyconv(self.holiday, date1, conv)

    def get_date_seq(self, start_date, end_date, date_seq, flag, freq, start_inc=1, end_inc=0)->int:

        return bizdateseq(self.holiday, start_date, end_date, date_seq, flag, freq, start_inc, end_inc)

    def get_day_count(self, start_date, end_date, flag, start_inc=1, end_inc=0):

        return bizdaycount(self.holiday, start_date, end_date, flag, start_inc, end_inc)

    def is_eom(self, date1, flag):

        return isendofmonth(self.holiday,date1, flag)

    def end_of_month(self, date1, flag=0):

        return lastbizdayofmonth(self.holiday, date1, flag)

    def end_of_week(self, date1, flag=0):

        return lastbizdayofweek(self.holiday,date1, flag)

    def get_acc_date_seq(self, start_date, end_date, date_seq, date_wt, biz_flag, frozen_day_cnt, freq, start_inc=1, end_inc=0):

        return accbizdateseq(self.holiday, start_date, end_date, date_seq, date_wt, biz_flag, frozen_day_cnt, freq, start_inc, end_inc)

    def tenor_add(self, date1, tenornm, conv=2):

        if tenornm == "ON":
            tenoradd = incbizday(self.holiday, date1, 1, 1)
        elif tenornm == "TN":
            tenoradd = incbizday(self.holiday, date1, 1, 1)  # date1에 t+1 된 일자가 들어올 것
        elif tenornm == "SN":
            tenoradd = incbizday(self.holiday, date1, 3, 1)
        elif tenornm == "SW":
            tenoradd = incweekbyconv(self.holiday, date1, 1, conv)
        else:
            freq = tenornm[-1]
            k = int(tenornm[:-1])
            if freq == "D":
                tenoradd = incbizday(self.holiday, date1, k, 1)
            elif freq == "W":
                tenoradd = incweekbyconv(self.holiday, date1, k, conv)
            elif freq == "M":
                tenoradd = incmonthbyconv(self.holiday, date1, k, conv)
            else:
                tenoradd = incmonthbyconv(self.holiday, date1, 12 * k, conv)

        return tenoradd
