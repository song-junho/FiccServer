import pandas as pd
import logging
from server.lib.pricer.generate_coupon_schedule import generate_coupon_schedule
from server.lib.pricer.bond import bond_price_from_YTM

logging.basicConfig(
    filename='test_log.log',
    level=logging.INFO,
    format='%(asctime)s.%(msecs)03d - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

holiday_Series = pd.Series([pd.Timestamp(2025, 1, 1), pd.Timestamp(2026, 1, 1)])

coupon_schedule_here =  generate_coupon_schedule(
    holiday_Series= holiday_Series,
    effectivedate=pd.Timestamp(2023, 9, 11),
    maturitydate=pd.Timestamp(2024, 9, 11),
    rollconv=2,  # 1:following, 2:mod following, 3:preceding 출처: 상동
    adjusted=1,  # 0: unadjusted, 1: adjusted 출처: 상동
    endadjust=1,  # 0: unadjusted, 1: adjusted 출처: 상동
    months_btw_pay=3,  # number of months between payment
    months_btw_fix=3,  # number of months between fixing
    resetlag=1,  # number of days between rate observed date and fixing date
    payatend=1,  # 0, 1 test 해보자
    paylag=0,  # 0 1 -1 test 해보자
    inarrears=0,  # 0 1 test 해보자
    fromend=1,  # 0 1 test 해보자
    longperiod=0,  # 0 1 test 해보자
    coupon_rate = 0.05,
    day_cnt_basis = 1
)

print(coupon_schedule_here)
logging.info("\n" + coupon_schedule_here.to_string(index=False))

result = bond_price_from_YTM(coupon_schedule_here, 0.03, pd.Timestamp(2023, 6, 10), True, DCF_convention=0)

logging.info(result['price'])
logging.info("\n" + result['detail'].to_string(index=False))

print(result['price'])
print(result['detail'])