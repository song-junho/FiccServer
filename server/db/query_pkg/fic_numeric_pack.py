import pandas as pd

jdnexcel = 2415019
dd366 = 2.73224043715847e-3
dd365 = 2.73972602739726e-3
dd360 = 2.77777777777778e-3
daysinmonth = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

__all__ = ["FicNumericPack"]


class FicNumericPack:

    def ccy_amt_cal(self, ccy, notional, refrate):

        calamt = notional * refrate

        if ccy == "KRW":
            calamt = round(calamt, 0)
        elif ccy == "USD":
            calamt = round(calamt, 2)
        elif ccy == "JPY":
            calamt = round(calamt, 0)
        elif ccy == "EUR":
            calamt = round(calamt, 2)
        elif ccy == "CNH":
            calamt = round(calamt, 2)
        elif ccy == "HKD":
            calamt = round(calamt, 2)

        return calamt

    def book_amt_cal(self, pccy, x, xamt, y, yamt):

        bookamt = 0

        if (x+y) == 0:
            bookamt = 0
        else:
            if x*y >= 0:
                bookamt = xamt+yamt
            elif x*y < 0:
                if abs(x) <= abs(y):
                    bookamt = self.ccy_amt_cal(pccy, yamt, (x+y)/y)
                else:
                    bookamt =self.ccy_amt_cal(pccy, xamt, (x+y)/x)

        return bookamt

    def trd_pl_cal(self, pccy, x, xamt, y, yamt):

        if x*y <0:
            if abs(x) < abs(y):
                trdpl = self.ccy_amt_cal(pccy, yamt, x / y) - xamt
            else:
                trdpl = self.ccy_amt_cal(pccy, xamt, y/x)-yamt
        else:
            trdpl = 0

        return trdpl

    def dateTomfjdn(self, yy, mm, dd):

        return pd.Timestamp(year=yy, month=mm, day=dd)

    def mfjdnTodate(self, jdn):

        yy = jdn.year
        mm = jdn.month
        dd = jdn.day

        return yy, mm, dd

    def leapyear(self, yy):
        if (yy % 400) == 0:
            return True
        elif (yy % 100) == 0:
            return False
        elif (yy % 4) == 0:
            return True
        else:
            return False

    def getinterval(self, startdate, enddate):

        y1, m1, d1 = self.mfjdnTodate(startdate)
        y2, m2, d2 = self.mfjdnTodate(enddate)

        if y1 == y2:
            if self.leapyear(y1):
                return (enddate - startdate).days * dd366
            else:
                return (enddate - startdate).days * dd365
        else:
            if self.leapyear(y1):
                dbltmp = (self.dateTomfjdn(y1 + 1, 1, 1) - startdate).days * dd366
            else:
                dbltmp = (self.dateTomfjdn(y1 + 1, 1, 1) - startdate).days * dd365

            if self.leapyear(y2):
                dbltmp += (enddate - self.dateTomfjdn(y2, 1, 1)).days * dd366
            else:
                dbltmp += (enddate - self.dateTomfjdn(y2, 1, 1)).days * dd365

            return dbltmp + (y2 - y1) - 1

    def trans_to_datetime(self, tdate):

        if tdate == int:
            tdate = pd.to_datetime(str(tdate))
        else:
            tdate = pd.to_datetime(tdate)

        return tdate

    def getcvg(self, startdate, enddate, dcb=1):

        startdate = self.trans_to_datetime(startdate)
        enddate = self.trans_to_datetime(enddate)

        # dcb: 0='1' 1=act/365(fixed), 2=act/act, 3=act/360, 4=30/360(Bond Basis), 5=30/360(Eurobond Basis), 6=30E/360(ISDA)

        if dcb == 0:
            return 1.0
        elif dcb == 1:
            try:
                return (enddate - startdate).days / 365.0
            except:
                pass
        elif dcb == 2:
            return self.getinterval(startdate, enddate)
        elif dcb == 3:
            return (enddate - startdate).days / 360.0
        else:
            y1, m1, d1 = self.mfjdnTodate(startdate)
            y2, m2, d2 = self.mfjdnTodate(enddate)

            if dcb == 4:
                if d1 == 31:
                    d1 = 30
                if d1 == 30 and d2 == 31:
                    d2 = 30
            elif dcb == 5:
                if d1 == 31:
                    d1 = 30
                if d2 == 31:
                    d2 = 30
            elif dcb == 6:
                if m1 == 2:
                    if self.leapyear(y1):
                        if d1 == 29:
                            d1 = 30
                    else:
                        if d1 == 28:
                            d1 = 30
                else:
                    if d1 == 31:
                        d1 = 30

                if m2 == 2:
                    if self.leapyear(y2):
                        if d2 == 29:
                            d2 = 30
                    else:
                        if d2 == 28:
                            d2 = 30
                else:
                    if d2 == 31:
                        d2 = 30

            return ((y2 - y1)*360 + (m2 - m1) * 30 + (d2 - d1)) / 360

    def dblmax(self, x, y):

        if x > y:
            return x
        else:
            return y

    def dblmin(self, x, y):

        if x > y:
            return y
        else:
            return x

    def get_tenor_len(self, tenor):

        if tenor[-1] == 'Y':
            val = int(tenor[:-1]) * 12
        elif tenor[-1] == 'W':
            val = int(tenor[:-1]) / 4
        else:
            val = int(tenor[:-1])

        return val

    def get_tenor_nm(self, tenor_len):

        # tenor_nm 생성
        if tenor_len % 12 == 0:
            tenor_nm = str(int(tenor_len // 12)) + "Y"
        else:
            tenor_nm = str(int(tenor_len)) + "M"

        return tenor_nm

    def calc_ternor(self, t_0, period):
        """
        경과 기간에 따른 Tenor 변화값 반환
        :param t_0: 기준 Tenor
        :param period: 경과기간
        :return:
        """

        t_0 = self.get_tenor_len(t_0)
        period = self.get_tenor_len(period)

        t_T = t_0 - period
        t_T = str(int(t_T / 12)) + "Y" if t_T % 12 == 0 else str(t_T) + "M"

        return t_T

    def line_interpolation(self, t_0, t_1, y_0, y_1, t_T):
        """
        Linear Interpolation
        """

        # 월 단위로 환산
        t_0 = t_0 if type(t_0) is not str else self.get_tenor_len(t_0)
        t_1 = t_1 if type(t_1) is not str else self.get_tenor_len(t_1)
        t_T = t_T if type(t_T) is not str else self.get_tenor_len(t_T)

        if t_0 == t_T:
            # target tenor가 구간 기준점과 동일한 경우
            return y_0
        else:
            # 순서 정렬 (t_0 < t_1)
            df = pd.DataFrame(columns=["T", "YTM"], data=[[t_0, y_0], [t_1, y_1]]).sort_values("T").reset_index(drop=True)

            t_0, y_0 = df.loc[0, "T"], df.loc[0, "YTM"]
            t_1, y_1 = df.loc[1, "T"], df.loc[1, "YTM"]

            # # 기울기
            slope = (y_0 - y_1) / (t_0 - t_1)

            # # target_ytm
            y_t = y_1 + slope * (t_T - t_1)

            return y_t




