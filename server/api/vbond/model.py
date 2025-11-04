from pydantic import BaseModel
from typing import Optional

class Vbond(BaseModel):
    asset_code: str
    asset_name: str
    ccy: str
    issue_date: str
    mty_date: str
    asset_type: str
    rate_type: str
    call_type: str
    fixing_rate: str
    spread:  Optional[str] = None
    notional: str
    notional_krw: str
    barr_hit_yn: Optional[str] = None
    next_det_date: Optional[str] = None
    exp_det_date: Optional[str] = None
    exp_pay_date: Optional[str] = None
    is_next_pay: Optional[str] = None
    underlyings: Optional[str] = None
    init_price: Optional[str] = None
    underlying_cnt: Optional[str] = None
class VbondAmount(BaseModel):
    notional: Optional[str] = None

class VbondSchedule(BaseModel):
    unas_iscd: str
    unas_intl_prc: str
    call_det_date: str
    unas_sdrt1: str
    brr: str
    asset_code: str
    asset_name: str
    asset_type: str
    notional: float
    is_next_pay: str

class UnderlyingPrice(BaseModel):
    id_isin: str
    px_last: str
