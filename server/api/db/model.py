from pydantic import BaseModel
from typing import Optional
class TsyBenchmark(BaseModel):
    tenor: str
    bond_code: str
    bond_name: str
    issue_date: str
    mty_date: str
    roll_start: str
    roll_end: str

class MmktBlBondInfo(BaseModel):
    data_source: Optional[str] = ''
    bond_code: Optional[str] = None
    ccy: Optional[str] = None
    name: Optional[str] = None
    issuer: Optional[str] = ''
    country: Optional[str] = ''
    issue_date: Optional[str] = ''
    mty_date: Optional[str] = ''
    mty_type: Optional[str] = ''
    cpn_type: Optional[str] = ''
    cpn: Optional[float] = None
    reset_index: Optional[str] = ''
    basic_spread: Optional[float] = None
    amt_standing: Optional[float] = None
    collat_type: Optional[str] = ''
    rating: Optional[str] = ''
    industry: Optional[str] = ''
    market_issue: Optional[str] = ''
    cpn_freq: Optional[str] = ''
    day_cnt: Optional[str] = ''
    gurantor: Optional[str] = ''
    pricing_date: Optional[str] = ''
    rtg_sp: Optional[str] = ''
    rtg_moody: Optional[str] = ''
    rtg_fitch: Optional[str] = ''
    series: Optional[str] = ''
    bb_ticker: Optional[str] = ''
    bnchmrk_tsy_issue: Optional[str] = ''
    issue_spread_bnchmrk: Optional[float] = None
    issuer_equity_ticker: Optional[str] = ''
    issue_asw: Optional[float] = None
    is_add_report: Optional[str] = ''
    update_date: Optional[str] = ''
    cusip: Optional[str] = ''

class BondOptionInfo(BaseModel):
    bond_code: str
    bond_name: str
    issue_date: str
    mty_date: str
    term_opt_type: str
    expected_mty_date: str
    update_date: str
    is_cpn_schedule: Optional[int] = None