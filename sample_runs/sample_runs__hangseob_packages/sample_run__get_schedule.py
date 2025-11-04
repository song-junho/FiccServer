import datetime
import pandas as pd
from server.lib.sub_module.cpn_schedule import CpnSchedule
from server.lib.sub_module.date_handler import DateHandler
import logging

logging.basicConfig(
    filename='test_log.log',
    level=logging.INFO,
    format='%(asctime)s.%(msecs)03d - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

#일관성 있게 전부 Timestamp 사용하자
holiday_Series = pd.Series([pd.Timestamp(2025, 1, 1), pd.Timestamp(2026, 1, 1)])
DateHandler1 = DateHandler()
DateHandler1.let_holiday(holiday_Series)
schedule = CpnSchedule()
schedule.schedule_ini(DateHandler1)


# holiday 목록으로 date handler를 만들고
# datehander를 CpnSchedule에 붙여줘야한다.



schedule.get_schedule(
    curvedate=pd.Timestamp(1900,1,1),
    effectivedate=pd.Timestamp(2023, 9, 11),
    maturitydate=pd.Timestamp(2024, 9, 11),
    dcb=1, # 1:act/365F, 2:ACT/ACT, 3:ACT/360, 4:30/360B, 5:30/360EUR, 6:30/360ISDA 출처: FIC_BOND_INFO_FIC_BOND_TRADE_생성정보20150724.xlsx
    rollconv=2, # 1:following, 2:mod following, 3:preceding 출처: 상동
    adjusted=1, # 0: unadjusted, 1: adjusted 출처: 상동
    endadjust=1, # 0: unadjusted, 1: adjusted 출처: 상동
    pay_period=3, # number of months between payment
    fix_period=3, # number of months between fixing
    resetlag=1, # number of days between rate observed date and fixing date
    payatend=1, # 0, 1 test 해보자
    paylag=0, # 0 1 -1 test 해보자
    inarrears=0, # 0 1 test 해보자
    fromend=1, # 0 1 test 해보자
    longperiod=0 # 0 1 test 해보자
)

coupon_schedule = pd.DataFrame(columns=['fix date', 'start date', 'end date', 'pay date'])

for index in range(0,len(schedule.list_pay_date)):
    coupon_schedule.loc[index, 'fix date'] = schedule.list_fix_date[index]
    coupon_schedule.loc[index, 'start date'] = schedule.list_start_date[index]
    coupon_schedule.loc[index, 'end date'] = schedule.list_end_date[index]
    coupon_schedule.loc[index, 'pay date'] = schedule.list_pay_date[index]

print(type(coupon_schedule.loc[0, 'fix date']))

for index in coupon_schedule.index:
    coupon_schedule.loc[index, 'fix date'] = coupon_schedule.loc[index, 'fix date'].date()
    coupon_schedule.loc[index, 'start date'] = coupon_schedule.loc[index, 'start date'].date()
    coupon_schedule.loc[index, 'end date'] = coupon_schedule.loc[index, 'end date'].date()
    coupon_schedule.loc[index, 'pay date'] = coupon_schedule.loc[index, 'pay date'].date()


logging.info("\n" + coupon_schedule.to_string(index=False))

print(coupon_schedule)