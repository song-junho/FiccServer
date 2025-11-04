from pydantic import BaseModel
from typing import List, Union, Dict
from server.lib.pricer import conventions
class SwapLegInfo(BaseModel):
    notional: int
    ccy: str
    eff_date: str
    mty_date: str
    rate_id: str
    init_notional: str = 'False'
    final_notional: str = 'False'
    direction: int = conventions.Direction.IN.value
    pay_freq: str = conventions.PayPeriod.QUART.value
    businessDay: str = conventions.BusinessDay.MODFOLLOW.value
    dcb: str = conventions.DayCount.ACT_365.value
    pay_leg: int = 0
    fixed_rate: float = 0
    add_margin: float = 0

class CurveInfo(BaseModel):
    curve_id: str
    tdate: str #yyyymmdd

class Swapdcf(BaseModel):
    data_market: Dict[str, List[Union[str, int, float, None]]]
    curve_id: str
    tdate: str
    mty_date: str

class FwdRate(BaseModel):
    data_market: Dict[str, List[Union[str, int, float, None]]]
    curve_id: str
    tdate: str

    start_date: str
    end_date: str
    dcb: str

class ParRate(BaseModel):
    data_market: Dict[str, List[Union[str, int, float, None]]]
    curve_id: str
    tdate: str

    trade_date: str
    mty_date: str
    freq: int = conventions.PayPeriod.QUART.value

class ParRateByTenor(BaseModel):
    #data: List[List[Union[str,str,str,int]]] = None
    data_market: Dict[str, List[Union[str, int, float, None]]]
    curve_id: str
    tdate: str

    trade_date: str
    tenor: str
    freq: int = conventions.PayPeriod.QUART.value

class SwapPV(BaseModel):
    tdate: str
    data_schedule1: Union[str, Dict[str, List[Union[str, int, float, None]]]] # List[List[Union[int,str,int,int,str,str,str,str,int,str,int,int,str]]] = None
    data_schedule2: Union[str, Dict[str, List[Union[str, int, float, None]]]]  # List[List[Union[int,str,int,int,str,str,str,str,int,str,int,int,str]]] = None
    data_market: Dict[str, List[Union[str, int, float, None]]] # List[List[Union[str,str,str,int]]] = None
    curve_id: str
    data_fwd_market: Union[str,Dict[str, List[Union[str, int, float, None]]]] = None
    fwd_curve_id: str = None

class SwapDelta(BaseModel):
    data_schedule1: Union[str, Dict[str, List[Union[str, int, float, None]]]]
    data_schedule2: Union[str, Dict[str, List[Union[str, int, float, None]]]]
    data_market: Dict[str, List[Union[str, int, float, None]]]
    curve_id: str
    tdate: str

    tenor: str = 'ALL'
    shift: float = 0.0001

class EffDate(BaseModel):
    trade_date: str
    reset_leg: int
    build_curve_id: str

class MtyDate(BaseModel):
    eff_date: str
    tenor: str
    build_curve_id: str
    roll_conv: str

class SwapInfo(BaseModel):
    curve_id: str
    notional: str
    coupon: str
    pay_rec: str
    tenor: str
    trade_date: str
    type: str

class FXInfo(BaseModel):
    base_ccy: str
    quote_ccy: str
    sell_buy: str
    base_notional: float
    fx_forward: float
    settle_date: str

class CCYData(BaseModel):
    tdate: str
    base_ccy: str
    quote_ccy: str

class FXPV(BaseModel):
    valuation_date: str
    data_schedule: Union[str, Dict[str, List[Union[str, int, float, None]]]] # List[List[Union[int,str,int,int,str,str,str,str,int,str,int,int,str]]] = None
    data_market_base: Dict[str, List[Union[str, int, float, None]]] # List[List[Union[str,str,str,int]]] = None
    data_market_quote: Dict[str, List[Union[str, int, float, None]]]  # List[List[Union[str,str,str,int]]] = None
    fx_rate_t_2: float

class CcsInfo(BaseModel):
    ccy_leg1: str
    ccy_leg2: str
    leg_num: str
    notional: str
    rate_type: str
    coupon: str
    exchg_rate: str
    pay_rec: str
    tenor: str
    trade_date: str

class DcfCurveInfo(BaseModel):
    ccy: str

class FwdCurveInfo(BaseModel):
    index: str

class CCSPV(BaseModel):
    tdate: str
    type: str
    data_schedule1: Union[str, Dict[str, List[Union[str, int, float, None]]]]
    data_schedule2: Union[str, Dict[str, List[Union[str, int, float, None]]]]
    data_dcf_market1: Dict[str, List[Union[str, int, float, None]]]
    dcf_curve_id1: str
    data_fwd_market1: Union[str,Dict[str, List[Union[str, int, float, None]]]] = None
    fwd_curve_id1: str = None

    data_dcf_market2: Dict[str, List[Union[str, int, float, None]]]
    dcf_curve_id2: str
    data_fwd_market2: Union[str,Dict[str, List[Union[str, int, float, None]]]] = None
    fwd_curve_id2: str = None

    fx_rate: str

