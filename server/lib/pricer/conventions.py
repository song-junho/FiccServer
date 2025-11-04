from enum import Enum

from typing import Iterable, Union, Sequence
import numpy as np
import pandas as pd
from datetime import date, datetime, timedelta

class Direction(Enum):
    IN = 1
    OUT = -1

class DayCount(Enum):
    ACT_365 = 1
    ACT_ACT = 2
    ACT_360 = 3
    THIRTY_360 = 4        # 30/360(Bond Basis)
    THIRTY_360_EB = 5     # 30/360(Eurobond Basis)
    THIRTYE_360 = 6       #30E/360(ISDA)

class BusinessDay(Enum): #체크완
    NONE = 0
    FOLLOWING = 1
    MODFOLLOW = 2
    PRECEDING = 3
    MODPRECED = 4

class PayPeriod(Enum):
    ANNUAL = 12
    SEMIANNUAL = 6
    QUART = 3
    MONTH = 1

# ---------- type aliases ----------
DateLike = Union[str, date, datetime, np.datetime64, pd.Timestamp]
ArrayLike = Union[DateLike, Sequence[DateLike], np.ndarray, pd.Series]

# ---------- public API ----------
def cvg(
    starts: ArrayLike,
    ends: ArrayLike,
    convention = DayCount.ACT_365.value
) -> np.ndarray:
    """
    Compute day count fraction (CVG) for pairs of start/end dates under the given convention.
    Vectorized: starts, ends can be scalars or arrays (list/np.array/Series) of equal length (broadcast allowed).

    Supported conventions (case-insensitive, common aliases):
      - "ACT/365", "ACT/365F", "A/365F"
      - "ACT/360", "A/360"
      - "ACT/ACT", "ACT/ACT-ISDA", "A/A-ISDA"
      - "30/360", "30/360US", "30U/360"   (US NASD/PSA)
      - "30E/360", "30/360EU"             (Eurobond basis)
      - "30E/360 ISDA", "30E/360-ISDA", "30/360E-ISDA"

    Returns
      np.ndarray of float64
    Notes
      - Day counts use "start included, end excluded" (e.g., 2025-04-01 → 2025-04-02 = 1 day).
      - For ACT/ACT-ISDA: split by year; denominator is 365 or 366 depending on the subperiod year.
      - If end < start, result is negative (mirrors many libraries). Adjust if you prefer clamp to 0.
    """
    conv = convention
    if conv == DayCount.ACT_365.value:
        mode = "ACT365"
    elif conv == DayCount.ACT_360.value:
        mode = "ACT360"
    elif conv == DayCount.ACT_ACT.value:
        mode = "ACTACT_ISDA"
    elif conv == DayCount.THIRTY_360.value:
        mode = "30US"
    elif conv == DayCount.THIRTY_360_EB.value:
        mode = "30EU"
    elif conv == DayCount.THIRTYE_360.value:
        mode = "30E_ISDA"
    else:
        raise ValueError(f"Unsupported convention: {convention}")

    s = _to_datetime_array(starts)
    e = _to_datetime_array(ends)
    if s.shape != e.shape:
        s, e = np.broadcast_arrays(s, e)

    # raw actual days for ACT/x
    actual_days = (e - s).astype("timedelta64[D]").astype(np.int64)

    if mode == "ACT365":
        ret = actual_days.astype(np.float64) / 365.0
    elif mode == "ACT360":
        ret = actual_days.astype(np.float64) / 360.0
    elif mode == "ACTACT_ISDA":
        ret = _act_act_isda_array(s, e)
    # 30/360 variants are pairwise formulas; use list comprehension for clarity
    elif mode == "30US":
        ret = np.array([_dcf_30_360_us(si, ei) for si, ei in zip(s, e)], dtype=float)
    elif mode == "30EU":
        ret = np.array([_dcf_30e_360(si, ei) for si, ei in zip(s, e)], dtype=float)
    elif mode == "30E_ISDA":
        ret = np.array([_dcf_30e_360_isda(si, ei) for si, ei in zip(s, e)], dtype=float)

    if len(ret) == 1:
        ret = ret[0]

    return ret
    # should not reach here
    raise RuntimeError("unhandled mode")

# ---------- helpers: parsing & year utils ----------
def _to_datetime_array(x: ArrayLike) -> np.ndarray:
    """Convert input to numpy datetime64[D] array (1D)."""
    arr = pd.to_datetime(x)

    if isinstance(arr, (pd.Timestamp,datetime,date,np.datetime64)):
        return np.array([np.datetime64(arr,"D")])

    return arr.to_numpy(dtype="datetime64[D]")

def _py_is_leap(y: int) -> bool:
    return (y % 4 == 0 and y % 100 != 0) or (y % 400 == 0)

def _is_last_day_of_feb(d: date) -> bool:
    return d.month == 2 and ((d.day == 29) if _py_is_leap(d.year) else (d.day == 28))

# ---------- ACT/ACT-ISDA ----------
def _act_act_isda_array(s: np.ndarray, e: np.ndarray) -> np.ndarray:
    out = np.empty(s.shape, dtype=float)
    # same-year fast path
    s_year = pd.to_datetime(s).year.values
    e_year = pd.to_datetime(e).year.values
    same = (s_year == e_year)
    if np.any(same):
        idx = np.where(same)
        days = (e[idx] - s[idx]).astype("timedelta64[D]").astype(np.int64).astype(float)
        denom = np.where([_py_is_leap(int(y)) for y in s_year[idx]], 366.0, 365.0)
        out[idx] = days / denom
    # cross-year general path
    if np.any(~same):
        for i in np.where(~same)[0]:
            out[i] = _act_act_isda_single(s[i], e[i])
    return out

def _act_act_isda_single(s: np.datetime64, e: np.datetime64) -> float:
    if e == s:
        return 0.0
    sign = 1.0
    if e < s:
        s, e = e, s
        sign = -1.0
    ts = pd.to_datetime(s).date()
    te = pd.to_datetime(e).date()
    cur = ts
    frac = 0.0
    while cur < te:
        year_end = date(cur.year, 12, 31)
        sub_end = min(year_end + timedelta(days=1), te)  # end-exclusive
        days = (sub_end - cur).days
        denom = 366.0 if _py_is_leap(cur.year) else 365.0
        frac += days / denom
        cur = sub_end
    return sign * frac

# ---------- 30/360 family ----------
# US (NASD/PSA) with February end-of-month handling
def _dcf_30_360_us(start: np.datetime64, end: np.datetime64) -> float:
    ds, de = pd.to_datetime(start).date(), pd.to_datetime(end).date()
    y1, m1, d1 = ds.year, ds.month, ds.day
    y2, m2, d2 = de.year, de.month, de.day

    # Rule 1: If start is the last day of February, set d1 = 30
    if _is_last_day_of_feb(ds):
        d1 = 30
    # Rule 2: If end is the last day of February and d1 >= 30, set d2 = 30
    if _is_last_day_of_feb(de) and d1 >= 30:
        d2 = 30
    # Rule 3: If d2 == 31 and (d1 == 30 or d1 == 31), set d2 = 30
    if d2 == 31 and d1 in (30, 31):
        d2 = 30
    # Rule 4: If d1 == 31, set d1 = 30
    if d1 == 31:
        d1 = 30

    days360 = 360 * (y2 - y1) + 30 * (m2 - m1) + (d2 - d1)
    return days360 / 360.0

# 30E/360 (Eurobond): both 31st -> 30 (no special February rule)
def _dcf_30e_360(start: np.datetime64, end: np.datetime64) -> float:
    ds, de = pd.to_datetime(start).date(), pd.to_datetime(end).date()
    y1, m1, d1 = ds.year, ds.month, ds.day
    y2, m2, d2 = de.year, de.month, de.day

    if d1 == 31: d1 = 30
    if d2 == 31: d2 = 30

    days360 = 360 * (y2 - y1) + 30 * (m2 - m1) + (d2 - d1)
    return days360 / 360.0

# 30E/360 ISDA (2006 ISDA, Feb EOM treated specially)
def _dcf_30e_360_isda(start: np.datetime64, end: np.datetime64) -> float:
    ds, de = pd.to_datetime(start).date(), pd.to_datetime(end).date()
    y1, m1, d1 = ds.year, ds.month, ds.day
    y2, m2, d2 = de.year, de.month, de.day

    # A. If start is last day of Feb, set d1 = 30
    if _is_last_day_of_feb(ds):
        d1 = 30
    # B. If end is last day of Feb, set d2 = 30
    if _is_last_day_of_feb(de):
        d2 = 30
    # C. Else if d2 == 31 and (d1 == 30 or d1 == 31), set d2 = 30
    if d2 == 31 and d1 in (30, 31):
        d2 = 30
    # D. If d1 == 31, set d1 = 30
    if d1 == 31:
        d1 = 30

    days360 = 360 * (y2 - y1) + 30 * (m2 - m1) + (d2 - d1)
    return days360 / 360.0

# ---------- quick examples ----------
if __name__ == "__main__":
    # Vector inputs (1-day span)
    starts = ["2025-04-01", "2025-04-01", "2025-04-01"]
    ends   = ["2025-04-02", "2025-04-02", "2025-04-02"]
    print("ACT/365:", cvg(starts, ends, DayCount.ACT_365.value))      # -> [1/365, 1/365, 1/365]
    print("ACT/360:", cvg(starts, ends, DayCount.ACT_360.value))      # -> [1/360, 1/360, 1/360]
    print("ACT/ACT:", cvg(starts, ends, DayCount.ACT_ACT.value))      # -> [1/365, 1/365, 1/365]

    # Across leap-year boundary (2024 is leap)
    print("ACT/ACT across leap:", cvg("2024-12-30", "2025-01-02", DayCount.ACT_365.value))
    # = 2/366 + 1/365

    # 30/360 family samples
    print("30/360US:", cvg("2025-01-31", "2025-02-28", DayCount.ACT_365.value))
    print("30E/360  :", cvg("2025-01-31", "2025-02-28", DayCount.ACT_365.value))
    print("30E/360 ISDA:", cvg("2025-02-28", "2025-03-31", DayCount.ACT_365.value))

