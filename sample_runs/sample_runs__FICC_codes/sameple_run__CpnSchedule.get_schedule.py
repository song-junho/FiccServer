import pandas as pd
from server.lib.pricer.FICC_data_format import coupon_convention
from server.lib.pricer.generate_coupon_schedule import generate_coupon_schedule

holiday_Series = pd.Series([pd.Timestamp(2025, 1, 1), pd.Timestamp(2026, 1, 1)])
convention=coupon_convention()
convention.holiday_Series = holiday_Series
coupon_schedule_here = generate_coupon_schedule(
    convention,
    effectivedate=pd.Timestamp(2023, 6, 10),
    maturitydate=pd.Timestamp(2024, 6, 10)
)

print(coupon_schedule_here)
