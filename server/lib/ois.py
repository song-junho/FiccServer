from server.lib.pricing import *
from server.db.query_pkg import FicNumericPack
from server.lib.sub_module import easily_used

class OIS:
    """
    1. 초기화
        1-1. set_instruments
    2. dcf 호출 (args: rate_id, shift)
        2-1. get_instruments
        2-2. get_cfwd
        2-3. calculate_dcf
    """

    def __init__(self, close_date):

        self.date_cls_us = easily_used.get_date_cls("USD")
        self.date_cls_kr = easily_used.get_date_cls("KRW")

        self.df_ois_rate = TEST_MH().get_ois_rate("USDSOFR", close_date)

    def compounding_rate(self, start_date, end_date, obs_period_shift=0, look_back=0, spread=0, comp_method="ExcludeSprd", margin=1):

        if obs_period_shift == 0:
            day1 = start_date
            day2 = self.date_cls_us.day_add(day1, 1, 1)
            obs_end_date = end_date
        else:
            day1 = self.date_cls_kr.day_add(start_date, -obs_period_shift, 1)
            day2 = self.date_cls_us.day_add(day1, 1, 1)
            obs_end_date = self.date_cls_kr.day_add(end_date, -obs_period_shift, 1)

        last_sofr_rate = self.df_ois_rate.loc[self.df_ois_rate["tdate"] < end_date.strftime("%Y%m%d"), "mid"].iloc[-1]

        rate = 1
        q_ = []
        while True:

            if day2 > obs_end_date:
                break

            if look_back == 0:
                look_day = day1
            else:
                look_day = self.date_cls_kr.day_add(day1, -look_back, 1)

            if look_day.strftime("%Y%m%d") not in self.df_ois_rate["tdate"].to_list():
                rate_id = self.df_ois_rate["rate_id"].values[0]
                self.df_ois_rate = self.df_ois_rate.append({"tdate": look_day.strftime("%Y%m%d"),
                                                            "mid": last_sofr_rate,
                                                            "rate_id": rate_id
                                                           }, ignore_index=True)

            ois_rate = self.df_ois_rate.loc[self.df_ois_rate["tdate"] == look_day.strftime("%Y%m%d"), "mid"].values[0]
            if comp_method == "INCLUDESPRD":
                rate = rate * (1 + (ois_rate * margin + spread) * FicNumericPack().getcvg(day1, day2, 3))
            else:
                rate = rate * (1 + ois_rate * margin * FicNumericPack().getcvg(day1, day2, 3))

            q_.append([ois_rate, day1, day2, FicNumericPack().getcvg(day1, day2, 3)])

            day1 = day2
            day2 = self.date_cls_us.day_add(day1, 1, 1)

        if start_date == end_date:
            return 0

        if comp_method == "INCLUDESPRD":
            compound_rate = (rate-1) / FicNumericPack().getcvg(start_date, end_date, 3)
        else:
            compound_rate = (rate - 1) / FicNumericPack().getcvg(start_date, end_date, 3) + spread

        return compound_rate