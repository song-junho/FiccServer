import pandas as pd
import pandera as pa
from pandera import DataFrameSchema, Column
#from hangseob_packages.generate_coupon_schedule import generate_coupon_schedule
from typing import Any, Optional
from pydantic import BaseModel, Field, ConfigDict
import server.lib.pricer.conventions as convention
import sys

#### coupon_schedule format #############################################

# dict 와 DataFrame에 공통적으로 적용할수 있도록 정의

class coupon_schedule(BaseModel):
    fixing_date: Optional[Any] = None
    start_date: Optional[Any] = None
    end_date: Optional[Any] = None
    pay_date: Optional[Any] = None
    cpncvg: Optional[Any] = None
    bond_code: Optional[Any] = None
    rate_id: Optional[Any] = None
    day_cnt_basis: Optional[Any] = None
    mult_margin: Optional[Any] = None
    add_margin: Optional[Any] = None
    fixing_rate: Optional[Any] = None
    pay_len: Optional[Any] = None

class coupon_convention(BaseModel):
    holiday_Series: Optional[pd.Series] = None
    #default values are KRW IRS Convention as of 2025.10.24
    rollconv: int = Field(default=convention.BusinessDay.MODFOLLOW.value)
    adjusted: bool = Field(default=True, description="calc period end date is moved to payment date")
    endadjust: bool = Field(default=True, description="Last calc period end date is moved to payment date")
    payPeriod: int = Field(default=convention.PayPeriod.QUART.value, description="number of months between payment")
    fixPeriod: int = Field(default=convention.PayPeriod.QUART.value, description="number of months between fixing")
    resetlag: int = Field(default=1)
    payatend: int = Field(default=1)
    paylag: int = Field(default=0)
    inarrears: int = Field(default=0)
    fromend: bool = Field(default=True, description="schedule generated from the nominal maturity date. if false, from start")
    longperiod: bool = Field(default=False, description="True: short stub period + near stand period = long period")
    day_cnt_basis: int = Field(default= convention.DayCount.ACT_365.value)

    class Config:
            arbitrary_types_allowed = True
def check_keys_only(data: dict, model: type[BaseModel], strict: bool = True):
    model_keys = set(model.__fields__.keys())
    data_keys = set(data.keys())

    missing = model_keys - data_keys
    extra = data_keys - model_keys if strict else set()

    if missing or extra:
        print(f"❌ Key mismatch! Missing={missing or None}, Extra={extra or None}")
        return False
    print("✅ Keys match exactly.")
    return True

################################################################################
# data frame schema with same column names as coupon_schedule

schema_coupon_schedule = DataFrameSchema(
    {col: Column(nullable=True, required=True) for col in set(coupon_schedule.__fields__.keys())},
    strict=True  # 예상 외 컬럼이 있으면 오류
)

