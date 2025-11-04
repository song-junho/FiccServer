from server.lib.sub_module import DateHandler
from server.lib.sub_module.m_numeric import *
from datetime import timedelta


class CpnSchedule:

    def __init__(self):

        self.date_cls = DateHandler()

        # swap schedule information
        self.swp_pay_count = 0
        self.list_swp_fix_date = []
        self.list_swp_start_date = []
        self.list_swp_end_date = []
        self.list_swp_pay_date = []
        self.list_swp_fix = []
        self.list_swp_start = []
        self.list_swp_end = []
        self.list_swp_pay = []
        self.list_swp_cvg = []

        # krw market conventions
        self.swp_dcb = 1  # default actual/365(fixed)
        self.swp_roll_conv = 2  # default modified following
        self.swp_adjusted = 1  # default adjusted
        self.swp_end_adjust = 1  # default adjust maturity

        self.swp_reset_lag = 1  # default ond business day before
        self.swp_pay_lag = 0  # default no payment lag

        self.swp_freq = 3  # index is CD3M
        self.swp_arrears = 0  # standard swap is not in-arrears
        self.swp_pay_end = 1  # standard swap is pay-at-end
        self.swp_from_end = 1  # standard swap schedule is generated from maturity date
        self.swp_long_period = 0  # standard swap allows stub period

        self.lib_conv = 2  # default modified following
        self.lib_dcb = 1  # default actual/365(fixed)
        self.lib_reset_lag = 1  # default ond business day reset lag

        self.swp_fix_date = 0
        self.swp_start_date = 0
        self.swp_end_date = 0
        self.swp_pay_date = 0
        self.swp_cvg = 0

        self.list_fix_date = []
        self.list_start_date = []
        self.list_end_date = []
        self.list_pay_date = []
        self.list_cvg = []

    def let_swp_freq(self, freq):
        self.swp_freq = freq

    def let_rate_convention(self, daycountbasis, endconvention, resetlag):
        self.lib_dcb = daycountbasis
        self.lib_conv = endconvention
        self.lib_reset_lag = resetlag

    def schedule_ini(self, date_handler:DateHandler):
        self.date_cls = DateHandler()
        self.date_cls.let_holiday(date_handler.get_holiday())

    def let_swp_convention(self, dcb=1, rollconv=2, adjusted=1, endadjust=1, resetlag=1, paylag=0, fromend=1, longperiod=0, arrears=0, payend=1):

        self.swp_dcb = dcb
        self.swp_roll_conv = rollconv
        self.swp_adjusted = adjusted
        self.swp_end_adjust = endadjust
        self.swp_reset_lag = resetlag
        self.swp_pay_lag = paylag
        self.swp_from_end = fromend
        self.swp_long_period = longperiod
        self.swp_arrears = arrears
        self.swp_pay_end = payend

    def get_swp_schedule(self, curvedate, effectivedate, maturitydate, fix_period, closefix=0, decay=0, eom=0):

        self.get_schedule(curvedate, effectivedate, maturitydate, self.swp_dcb, self.swp_roll_conv, self.swp_adjusted, self.swp_end_adjust, fix_period,
                          fix_period, self.swp_reset_lag, self.swp_pay_lag, self.swp_from_end, self.swp_long_period, self.swp_arrears, self.swp_pay_end, closefix, decay, eom)

        self.swp_pay_count = len(self.list_end_date)

        self.list_swp_fix_date = self.list_fix_date
        self.list_swp_start_date = self.list_start_date
        self.list_swp_end_date = self.list_end_date
        self.list_swp_pay_date = self.list_pay_date

        date1 = curvedate + timedelta(days=decay)

        for i in range(0, self.swp_pay_count):

            self.list_swp_fix.append(getinterval(date1, self.list_fix_date[i] + timedelta(days=closefix)))
            self.list_swp_start.append(getinterval(date1, self.list_start_date[i]))
            self.list_swp_end.append(getinterval(date1, self.list_end_date[i]))
            self.list_swp_pay.append(getinterval(date1, self.list_pay_date[i]))
            self.list_swp_cvg.append(getcvg(self.list_start_date[i], self.list_end_date[i], self.swp_dcb))

    def get_swp_schedule_bylen(self, curvedate, effectivedate, swaptenorlen, fix_period, closefix=0, decay=0):

        date1 = self.date_cls.month_add(effectivedate, swaptenorlen, 0)

        self.get_schedule(curvedate, effectivedate, date1, self.swp_dcb, self.swp_roll_conv, self.swp_adjusted, self.swp_end_adjust, fix_period,
                          fix_period, self.swp_reset_lag, self.swp_pay_lag, self.swp_from_end, self.swp_long_period, self.swp_arrears, self.swp_pay_end, closefix, decay)

        self.swp_pay_count = len(self.list_end_date)

        self.list_swp_fix_date = self.list_fix_date
        self.list_swp_start_date = self.list_start_date
        self.list_swp_end_date = self.list_end_date
        self.list_swp_pay_date = self.list_pay_date

        date1 = curvedate + timedelta(days=decay)

        for i in range(0, self.swp_pay_count):

            # swap_schedule 쿠폰 계산을 위한 CVG -> list_swp_cvg
            self.list_swp_fix.append(getinterval(date1, self.list_fix_date[i] + timedelta(days=closefix)))
            self.list_swp_start.append(getinterval(date1, self.list_start_date[i]))
            self.list_swp_end.append(getinterval(date1, self.list_end_date[i]))
            self.list_swp_pay.append(getinterval(date1, self.list_pay_date[i]))
            self.list_swp_cvg.append(getcvg(self.list_start_date[i], self.list_end_date[i], self.swp_dcb))


    def get_schedule(self, curvedate, effectivedate, maturitydate, dcb, rollconv, adjusted, endadjust, pay_period, fix_period, resetlag, paylag, fromend, longperiod, inarrears=0, payatend=1, closefix=0, decay=0, eom=0):

        #comments by hangseob#######################################
        # curvedate: not used at all
        # dcb: not used in real codes

        list_nom_date = []

        if (fix_period % pay_period) != 0:
            exit()

        if effectivedate >= maturitydate:
            print(effectivedate, maturitydate, dcb, rollconv, adjusted, endadjust, pay_period, fix_period, resetlag, paylag, fromend, longperiod)
            exit()

        if fromend == 1:
            j = 1
            list_nom_date2 = []
            list_nom_date2.append(maturitydate)

            date1 = self.date_cls.month_add(maturitydate, -pay_period * j, 0)

            if date1 < effectivedate:
                dn = j+1
                list_nom_date2.append(effectivedate)
            else:
                while date1 >= effectivedate:
                    j+=1
                    list_nom_date2.append(date1)
                    date1 = self.date_cls.month_add(maturitydate, -pay_period * j, 0)
                if longperiod == 1:
                    dn = j
                    list_nom_date2.append(effectivedate)
                else:
                    if adjusted == 1:
                        date1 = self.date_cls.get_good_day(list_nom_date2[j-1], rollconv)
                        if date1 <= effectivedate:
                            dn = j
                            list_nom_date2.append(effectivedate)
                        else:
                            dn = j + 1
                            list_nom_date2.append(effectivedate)
                    else:
                        if list_nom_date2[j-1] == effectivedate:
                            dn = j
                        else:
                            dn = j + 1
                            list_nom_date2.append(effectivedate)

            for i in range(1, dn+1):
                # 역순 저장
                list_nom_date.append(list_nom_date2[dn-i])

        else:
            j=1
            list_nom_date.append(effectivedate)
            date1 = self.date_cls.month_add(effectivedate, pay_period * j, 0)

            if date1 > maturitydate:
                dn = j + 1
                list_nom_date.append(maturitydate)
            else:
                while date1 <= maturitydate:
                    j+=1
                    list_nom_date.append(date1)
                    date1 = self.date_cls.month_add(effectivedate, pay_period * j, 0)

                if longperiod == 1:
                    dn = j
                    list_nom_date.append(maturitydate)
                else:
                    if adjusted == 1:
                        date1 = self.date_cls.get_good_day(list_nom_date[j-1], rollconv)
                        if date1 >= maturitydate:
                            dn = j
                            list_nom_date.append(maturitydate)
                        else:
                            dn = j + 1
                            list_nom_date.append(maturitydate)
                    else:
                        if list_nom_date[j-1] == maturitydate:
                            dn = j
                        else:
                            dn = j + 1
                            list_nom_date.append(maturitydate)


        self.list_act_date = [0 for i in range(dn)]
        self.list_fix_date = [0 for i in range(dn-1)]
        self.list_start_date = [0 for i in range(dn-1)]
        self.list_end_date = [0 for i in range(dn-1)]
        self.list_pay_date = [0 for i in range(dn-1)]

        if eom != 0:
            for i in range(1, dn):
                list_nom_date[i-1] = self.date_cls.end_of_month(list_nom_date[i-1], 0)

        if rollconv == 0:
            self.list_act_date = list_nom_date
        else:
            for i in range(1, dn+1):
                self.list_act_date[i-1] = self.date_cls.get_good_day(list_nom_date[i-1], rollconv)

        if adjusted == 0:
            self.list_start_date = list_nom_date[0:dn-1]
            self.list_end_date = list_nom_date[1:dn-1+1]
        else:
            self.list_start_date = self.list_act_date[0:dn-1]
            self.list_end_date = self.list_act_date[1:dn-1 + 1]

        if endadjust == 0:
            self.list_end_date[dn - 1 - 1] = list_nom_date[dn - 1]
        else:
            self.list_end_date[dn - 1 - 1] = self.list_act_date[dn - 1]

        n = int(fix_period / pay_period)
        q = int((dn-1) // n)
        r = int((dn-1) % n)

        if fromend == 1:
            if inarrears == 0:
                if resetlag == 0:
                    for i in range(1, r+1):
                        self.list_fix_date[i-1] = self.list_start_date[1-1]

                    for i in range(r+1, dn-1+1):
                        m = n * ((i - r - 1) // n) + r + 1
                        self.list_fix_date[i-1] = self.list_start_date[m-1]

                else:
                    for i in range(1, r+1):
                        self.list_fix_date[i-1] = self.date_cls.day_add(self.list_start_date[1-1], -resetlag, 1)
                    for i in range(r+1, dn-1+1):
                        m = n * ((i - r - 1) // n) + r + 1
                        self.list_fix_date[i-1] = self.date_cls.day_add(self.list_start_date[m-1], -resetlag, 1)

            else:
                if payatend == 1:
                    raise "schedule error: fix-in-arrears, but pay-at-begin"  #버그: pay at end인데 pay at begin이라며 error raise 하고 있음
                else:
                    if resetlag == 0:

                        for i in range(1, r+1):
                            self.list_fix_date[i-1] = self.list_end_date[1-1]

                        for i in range(r+1, dn-1+1):
                            m = n * ((i - r - 1) // n) + r + 1
                            self.list_fix_date[i-1] = self.list_end_date[m-1]

                    else:
                        for i in range(1, r+1):
                            self.list_fix_date[i-1] = self.date_cls.day_add(self.list_end_date[1-1], -resetlag, 1)

                        for i in range(r+1, dn-1+1):
                            m = n * ((i - r - 1) // n) + r + 1
                            self.list_fix_date[i - 1] = self.list_end_date[m - 1]

        else:
            if inarrears == 0:
                if resetlag == 0:
                    for i in range(1, q*n+1):
                        m = n * ((i - 1) // n) + 1
                        self.list_fix_date[i-1] = self.list_start_date[m-1]
                    for i in range(q*n+1, dn-1+1):
                        self.list_fix_date[i-1] = self.list_start_date[dn-r-1]
                else:
                    for i in range(1, q*n+1):
                        m = n * ((i - 1) // n) + 1
                        self.list_fix_date[i - 1] = self.date_cls.day_add(self.list_start_date[m-1], -resetlag, 1)
                    for i in range(q*n+1, dn-1+1):
                        self.list_fix_date[i-1] = self.date_cls.day_add(self.list_start_date[dn-r-1], -resetlag, 1)

            else:
                if payatend == 0:
                    raise "schedule error: fix-in-arrears, but pay-at-begin"
                else:
                    if resetlag == 0:

                        for i in range(1, q*n+1):
                            m = n * ((i - 1) // n) + 1
                            self.list_fix_date[i - 1] = self.list_end_date[m - 1]

                        for i in range( q * n + 1, dn - 1+1):
                            self.list_fix_date[i - 1] = self.list_end_date[dn-r - 1]

                    else:

                        for i in range(1, q*n+1):
                            m = n * ((i - 1) // n) + 1
                            self.list_fix_date[i - 1] = self.date_cls.day_add(self.list_end_date[m-1], -resetlag, 1)

                        for i in range( q * n + 1, dn - 1+1):
                            self.list_fix_date[i - 1] = self.date_cls.day_add(self.list_end_date[dn-r-1], -resetlag, 1)

        if paylag == 0:
            if payatend == 1:
                self.list_pay_date = self.list_act_date[1:dn-1+1]
            else:
                self.list_pay_date = self.list_act_date[0:dn-1]
        else:
            if payatend == 1:
                for i in range(1, dn-1+1):
                    self.list_pay_date[i-1] = self.date_cls.day_add(self.list_act_date[i+1-1], paylag, 1)
            else:
                for i in range(1, dn-1+1):
                    self.list_pay_date[i-1] = self.date_cls.day_add(self.list_act_date[i-1], paylag, 1)

        #뒤쪽부터 start_date == end_date 인 coupon period 를 삭제한다.
        #   List idx는 항상 0부터 시작하도록 재정렬된다함.
        #   list_act_date이 다른 녀석들과 index가 안 맞아서 주의를 요함

        for idx in reversed( range(len(self.list_end_date)) ):

            if self.list_start_date[idx] == self.list_end_date[idx]:
                del self.list_act_date[idx+1]
                del self.list_fix_date[idx]
                del self.list_start_date[idx]
                del self.list_end_date[idx]
                del self.list_pay_date[idx]
                dn -= 1
