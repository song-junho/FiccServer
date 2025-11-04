import pandas as pd
import pandera as pa

from server.lib.pricer.FICC_data_format import schema_coupon_schedule
from server.lib.pricer.generate_coupon_schedule import generate_coupon_schedule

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
    payatend=1,  # 1: pay date = end date / 0: = start date
    paylag=0,  # number of days between end date and pay date
    inarrears=0,  # 0 1 : fixing in arrears
    fromend=1,  # 0 1 : schedule generated from the nominal maturity date
    longperiod=0,  # 0 1 : stub period should b either long for short period
    coupon_rate = 0.05,
    day_cnt_basis = 1
)
try:
    schema_coupon_schedule.validate(coupon_schedule_here)
    print("✅ Column names match exactly!")
except pa.errors.SchemaError as e:
    print("❌ Column mismatch!")
    print(e.failure_cases)


coupon_schedule_here.loc[0,"dummy_column"] = 1

try:
    schema_coupon_schedule.validate(coupon_schedule_here)
    print("✅ Column names match exactly!")
except pa.errors.SchemaError as e:
    print("❌ Column mismatch!")
    print(e.failure_cases)


