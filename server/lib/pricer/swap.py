import server
from server.lib.sub_module import CpnSchedule
from server.lib import easily_used
import pandas as pd
from server.db.query_pkg.fic_numeric_pack import FicNumericPack
from server.lib.sub_module import MDateHandler
from server.lib.pricer import conventions
from server.lib import easily_used

def swap_schedule(
        notional, eff_date, mty_date, rate_id, direction=conventions.Direction.IN.value,
        fixing_rate=0, add_margin=0, init_pay=False, final_pay=False, ccy='KRW',
        freq=conventions.PayPeriod.QUART.value, dcb=conventions.DayCount.ACT_365.value, rollconv=conventions.BusinessDay.MODFOLLOW.value,
        adjusted=1, endadjust=1, resetlag=1, paylag=0, fromend=1, longperiod=0, arrears=0, payend=1
):

    ls_ret = []
    date_cls = easily_used.get_date_cls(ccy)

    # swap_convention 정의
    swap_sch = CpnSchedule()
    swap_sch.schedule_ini(date_cls)
    swap_sch.let_swp_convention(dcb=dcb, rollconv=rollconv, adjusted=adjusted, endadjust=endadjust, resetlag=resetlag,
                                  paylag=paylag, fromend=fromend, longperiod=longperiod, arrears=arrears, payend=payend)
    swap_sch.let_swp_freq(freq=freq)


    nom_mty_date = date_cls.month_add(pd.to_datetime(eff_date), round(FicNumericPack().getcvg(eff_date, mty_date, dcb=1) *12, 0), 0)
    nom_mty_date = pd.to_datetime(nom_mty_date)

    # end_of_month 유무에 따라 swap_sch 초기화
    if MDateHandler().is_eom(nom_mty_date, 0) is True:
        swap_sch.get_swp_schedule(pd.to_datetime(eff_date), pd.to_datetime(eff_date), nom_mty_date, freq, 0, 0, 1)
    else:
        swap_sch.get_swp_schedule(pd.to_datetime(eff_date), pd.to_datetime(eff_date), nom_mty_date, freq)

    sch_count = swap_sch.swp_pay_count

    periodseq = 0

    if init_pay.upper() == 'TRUE':
        ls_ret.append([periodseq, ccy, direction*(-1), notional, '', '', '', pd.to_datetime(eff_date).strftime('%Y-%m-%d'), 1, '', 'FIXED', 1, 0, 'Initial Notional'])
        periodseq += 1

    for j in range(sch_count):

        fixdate = swap_sch.list_swp_fix_date[j].strftime('%Y-%m-%d')
        startdate = swap_sch.list_swp_start_date[j].strftime('%Y-%m-%d')
        enddate = swap_sch.list_swp_end_date[j].strftime('%Y-%m-%d')
        paydate = swap_sch.list_swp_pay_date[j].strftime('%Y-%m-%d')
        cvg = swap_sch.list_swp_cvg[j] # conventions.cvg(startdate, enddate, dcb)
        daycnt = (pd.to_datetime(enddate) - pd.to_datetime(startdate)).days

        if rate_id == 'KRWCD3M':
            rate = get_mmkt_rate(swap_sch.list_swp_fix_date[j].strftime('%Y%m%d'), rate_id)
        else:
            rate = fixing_rate
        ls_ret.append([periodseq, ccy, direction, notional, fixdate, startdate, enddate, paydate, cvg, daycnt, rate_id, rate, add_margin, 'Interest'])
        periodseq += 1

    if final_pay.upper() == 'TRUE':
        ls_ret.append([periodseq, ccy, direction, notional, '', '', '', pd.to_datetime(mty_date).strftime('%Y-%m-%d'), 1, '', 'FIXED', 1, 0, 'Final Notional'])

    return ls_ret

def get_mmkt_rate(t_date, rate_id):

    query = f'''
    select * from mmkt_rate
    where 1=1
    and tdate ='{t_date}'
    and rate_id = '{rate_id}'
    '''
    df = easily_used.request_query(query)

    val = df['mid'].values
    if len(val) == 0:
        return 0
    else:
        return val[0]