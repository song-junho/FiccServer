# define bond schedule

# 간결한 인풋에서 출발하여 프라이싱을 하자
import logging
logging.basicConfig(
    filename='../hangseob_test/test_log.log',
    level=logging.INFO,
    format='%(asctime)s.%(msecs)03d - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logging.info("start")

import pandas as pd
from server.lib.sub_module import easily_used
from hangseob_test.bond_pricer_wo_curve import pv_bond_by_ytm
import datetime
from server.lib.sub_module.cpn_schedule import CpnSchedule
from server.lib.sub_module.date_handler import DateHandler

logging.info("import end")

simple_input = {
    'settlement_date': datetime.date(2023,6,10),
    'maturity_date': datetime.date(2027,9,10),
    'coupon': 0.03,
    'yield': 0.032,
    'coupon frequency per year': 2,
    'day count basis': 6
}

default_convenstion = {
    'rollover': 2,
    'adjusted': 1,
    'end adjusted': 1,
    'reset lag': 0,
    'pay lag': 0,
    'from end': 0,
    'long period': 0
}

date_cls = DateHandler()
schedule = CpnSchedule()
schedule.schedule_ini(date_cls)
schedule.let_swp_convention(simple_input['day count basis'], conv, adjusted, endadjust, reset_lag, paylag, fromend, long_period, 0, 1)
schedule.get_swp_schedule(issue_date, issue_date, mty_date, 12 / cpn_freq, 0, 0, eom)

# day count basis 전수 나열
# rollover co

####################################################

bond_sch = easily_used.get_bond_cpn_schedule('KR103501GA92', '20230610')

print(bond_sch)

logging.info("\n" + bond_sch.to_string(index=False))

result = pv_bond_by_ytm(bond_sch, 0.03, datetime.datetime(2023, 6, 10), 0)

print(result['price'])
print(result['detail'])

logging.info("end")