from server.db.query_pkg.test_mh import TEST_MH
import numpy as np
from datetime import datetime
from server.lib.sub_module import bm_curve
from server.lib import pricing

class KpCurve:

    def __init__(self, tdate):
        self.tdate = tdate
        self.ccy = "USD"
        self.notional_bound = 200000000
        self.df_data = self.set_data(self.tdate)
        self.bm_sector = "USDTSY"
        self.cls_bm_curve = bm_curve.BmCurve(tdate)
        self.df_curve = self.cls_bm_curve.get_tsy_curve(None, "USD")

    def set_data(self, tdate):
        df = TEST_MH().get_kp_bond_info(self.tdate, self.ccy, self.notional_bound)
        df['MTY_LEN'] = (df['MTY_DATE'].map(self.fdate10) - self.fdate10(self.tdate)).dt.days
        return df

    def get_sector_ytm(self, sector, t_len):
        t_len = float(t_len)
        if sector not in self.get_sector_list():
            return 0

        n, rate = 0.0, 0.0
        issuer_list = self.get_issuer_list(sector)
        if sector == self.bm_sector:
            rate = self.get_usd_tsy(t_len)
        else:
            for issuer in issuer_list:
                rate += self.get_issuer_ytm_convex(issuer, t_len) * self.get_notional_sum(issuer)
                n += self.get_notional_sum(issuer)
                rate = rate / n
        return rate

    def get_issuer_ytm_linear(self, issuer, t_len):
        df = self.df_data[self.df_data.ISSUER_ISSUER == issuer].sort_values("MTY_LEN")
        x = df.MTY_LEN
        y = df.YIELD
        return np.interp(t_len, x, y)

    def get_issuer_ytm_convex(self, issuer, t_len):
        df = self.df_data
        min_mty_len = np.min(df[df.ISSUER_ISSUER == issuer].MTY_LEN)
        max_mty_len = np.max(df[df.ISSUER_ISSUER == issuer].MTY_LEN)
        t_len = float(t_len)
        if t_len <= min_mty_len:
            min_rate = self.get_issuer_ytm_linear(issuer, min_mty_len)
            min_rate_bm = self.get_usd_tsy(min_mty_len)
            level_adj = min_rate - min_rate_bm
            rate = self.get_usd_tsy(t_len) + level_adj
        elif t_len >= max_mty_len:
            max_rate = self.get_issuer_ytm_linear(issuer, max_mty_len)
            max_rate_bm = self.get_usd_tsy(max_mty_len)
            level_adj = max_rate - max_rate_bm
            rate = self.get_usd_tsy(t_len) + level_adj
        else:
            low, high = self.find_nearest(df[df.ISSUER_ISSUER == issuer].MTY_LEN, t_len)
            rate = self.get_issuer_ytm_linear(issuer, t_len) + self.get_convexity(low, high, t_len)
        return rate

    def get_sector_list(self):
        sector_set = set(self.df_data["ISSUER_SECTOR"].values)
        return list(sector_set)

    def get_issuer_list(self, sector="ALL"):
        if sector == "ALL":
            issuer_set = set(self.df_data["ISSUER_ISSUER"].values)
        else:
            issuer_set = set(self.df_data[self.df_data.ISSUE_SECTOR == sector]["ISSUER_ISSUER"].values)
        return list(issuer_set)

    def get_convexity(self, len_x1, len_x2, t_len):
        y1 = self.get_usd_tsy(float(len_x1))
        y2 = self.get_usd_tsy(float(len_x2))
        y = self.get_usd_tsy(float(t_len))

        x1 = len_x1
        x2 = len_x2
        x = t_len
        return y - np.interp(x, [x1, x2], [y1, y2])

    def get_notional_sum(self, issuer):
        return self.df_data[self.df_data.ISSUER_ISSUER == issuer]['AMT_STANDING'].values.astype(np.int64).sum()

    def fdate10(self, tdate):
        return datetime.strptime(tdate, "%Y%m%d").date()

    def find_nearest(self, array, value):
        array = np.asarray(array).astype(np.int)
        idx = np.where(array - int(value) < 0)[0][-1]
        return str(array[idx]), str(array[idx + 1])

    def get_usd_tsy(self, mty_len):
        #mty_len: 월환산 EX 1개월 =1, 1년=12
        mty_len = mty_len / 365 * 12
        ytm = pricing.get_ytm_sector_curve(mty_len, self.df_curve)
        return ytm