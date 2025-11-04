import pandas
import pandas as pd

from server.lib.sub_module.date_handler import DateHandler
from server.lib.sub_module.cpn_schedule import CpnSchedule
import server.lib.sub_module.m_numeric as mn
from server.lib.pricer.FICC_data_format import coupon_convention
def generate_coupon_schedule(
        convention: coupon_convention,
        effectivedate: pandas.Timestamp,
        maturitydate:  pandas.Timestamp,
        coupon_rate=0

    )-> pd.DataFrame:

    DateHandlerHere = DateHandler()
    DateHandlerHere.let_holiday(convention.holiday_Series)
    scheduleHere = CpnSchedule()
    scheduleHere.schedule_ini(DateHandlerHere)

    curvedate_dummy = pd.Timestamp(1900,1,1)
    DCB_dummy = -99

    scheduleHere.get_schedule(
        curvedate=curvedate_dummy,
        effectivedate=effectivedate,
        maturitydate=maturitydate,
        dcb=DCB_dummy,
        rollconv=convention.rollconv,
        adjusted=convention.adjusted,
        endadjust=convention.endadjust,
        pay_period=convention.payPeriod,
        fix_period=convention.fixPeriod,
        resetlag=convention.resetlag,
        paylag=convention.paylag,
        fromend=convention.fromend,
        longperiod=convention.longperiod,
        inarrears=convention.inarrears,
        payatend=convention.payatend)
    # get_scheule function does not use curvedate and dcb

    coupon_schedule = pd.DataFrame()

    for index in range(0, len(scheduleHere.list_pay_date)):
        coupon_schedule.loc[index, 'fixing_date'] = scheduleHere.list_fix_date[index]
        coupon_schedule.loc[index, 'start_date'] = scheduleHere.list_start_date[index]
        coupon_schedule.loc[index, 'end_date'] = scheduleHere.list_end_date[index]
        coupon_schedule.loc[index, 'pay_date'] = scheduleHere.list_pay_date[index]

    for idx in coupon_schedule.index:
        coupon_schedule.loc[idx, 'cpncvg'] = mn.getcvg(coupon_schedule.loc[idx, 'start_date'],
                                                              coupon_schedule.loc[idx, 'end_date'], convention.day_cnt_basis)
        coupon_schedule.loc[idx, 'bond_code'] = None
        coupon_schedule.loc[idx, 'rate_id'] = 'FIXED'
        coupon_schedule.loc[idx, 'day_cnt_basis'] = convention.day_cnt_basis
        coupon_schedule.loc[idx, 'mult_margin'] = 1
        coupon_schedule.loc[idx, 'add_margin'] = 0
        coupon_schedule.loc[idx, 'fixing_rate'] = coupon_rate
        coupon_schedule.loc[idx, 'pay_len'] = None

    return coupon_schedule
