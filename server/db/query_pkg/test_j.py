import numpy as np
from numba import njit, prange
import pandas as pd


@njit
def ymd_to_jdn_scalar(ymd):
    y = ymd // 10000
    m = (ymd - 10000 * y) // 100
    d = (ymd - 10000 * y - 100 * m)
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + a // 4
    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + b - 1524


@njit
def jdn_to_ymd_scalar(jdn):
    a = jdn + 32044
    b = (4 * a + 3) // 146097
    c = a - (146097 * b) // 4
    d = (4 * c + 3) // 1461
    e = c - (1461 * d) // 4
    m = (5 * e + 2) // 153
    day = e - (153 * m + 2) // 5 + 1
    month = m + 3 - 12 * (m // 10)
    year = 100 * b + d - 4800 + (m // 10)
    return year * 10000 + 100 * month + day

@njit
def month_shift(ymd, delta_months):
    y = ymd//10000
    m = (ymd - 10000 * y) // 100
    d = (ymd - 10000 * y - 100 * m)
    total_months = y * 12 + (m - 1) + delta_months
    new_y = total_months // 12
    new_m = (total_months - 12 * new_y) + 1
    return new_y * 10000 + new_m * 100 + d

@njit
def calc_day_count_jdn(freq, ymd_someday, ymd_today):
    interval = int(12 // freq)
    k = 0
    today_jdn = ymd_to_jdn_scalar(ymd_today)

    while True:
        ymd_1 = month_shift(ymd_someday, - interval * k)
        ymd_0 = month_shift(ymd_someday, - interval * (k + 1))
        d1_jdn = ymd_to_jdn_scalar(ymd_1)
        d0_jdn = ymd_to_jdn_scalar(ymd_0)

        if d0_jdn < today_jdn <= d1_jdn:
            denom = d1_jdn - d0_jdn
            numer = d1_jdn - today_jdn
            return k + (numer / denom if denom != 0 else 0.0)

        k += 1
        if d1_jdn < today_jdn:
            return np.nan


class jdate:
    @staticmethod
    def ymd_to_jdn_scalar(ymd):
        return ymd_to_jdn_scalar(ymd)

    @staticmethod
    def jdn_to_ymd_scalar(jdn):
        return jdn_to_ymd_scalar(jdn)

    @staticmethod
    @njit(parallel=True)
    def ymd_to_jdn_array(ymds):
        n = len(ymds)
        out = np.empty(n, dtype=np.int64)
        for i in prange(n):
            out[i] = ymd_to_jdn_scalar(ymds[i])
        return out

    @staticmethod
    @njit(parallel=True)
    def jdn_to_ymd_array(jdns):
        n = len(jdns)
        ymds = np.empty(n, dtype=np.int32)
        for i in prange(n):
            ymds = jdn_to_ymd_scalar(jdns[i])
        return ymds

    @staticmethod
    def month_shift(ymd, delta_months):
        return month_shift(ymd, delta_months)

    @staticmethod
    def calc_day_count_jdn(freq, ymd_someday, ymd_today):
        return calc_day_count_jdn(freq, ymd_someday, ymd_today)

    @staticmethod
    @njit(parallel=True)
    def batch_day_count_jdn(freqs, ymd_somedays, ymd_todays):
        n = len(freqs)
        out = np.empty(n, dtype=np.float64)
        for i in prange(n):
            out[i] = calc_day_count_jdn(freqs[i], ymd_somedays[i], ymd_todays[i])
        return out

    @staticmethod
    def ymd_to_jdn(ymd):
        if np.isscalar(ymd):
            return jdate.ymd_to_jdn_scalar(ymd)
        else:
            return jdate.ymd_to_jdn_array(np.asarray(ymd))

    @staticmethod
    def jdn_to_ymd(jdn):
        if np.isscalar(jdn):
            return jdate.jdn_to_ymd_scalar(jdn)
        else:
            return jdate.jdn_to_ymd_array(np.asarray(jdn))

    @staticmethod
    def gen_time(freqs, mty_dates, date_dates):
        """
        freqs, mty_dates, date_dates: 스칼라 or array-like
        - 스칼라는 자동으로 브로드캐스팅됨
        - 브로드캐스트 후 길이 불일치 시 ValueError 발생
        - 반환: numpy array or float (스칼라 입력이면 스칼라 출력)
        """
        # 입력 길이 파악
        flag = all(np.isscalar(x) for x in (freqs, mty_dates, date_dates))
        def get_len(x):
            return 1 if np.isscalar(x) else len(x)

        n = max(get_len(freqs), get_len(mty_dates), get_len(date_dates))

        def broadcast(x, name):
            if np.isscalar(x):
                return np.full(n, x)
            x = np.asarray(x)
            if len(x) != n:
                raise ValueError(f"'{name}' 길이({len(x)})가 다른 입력과 맞지 않습니다 (expected {n})")
            return x

        # Broadcast and convert
        freqs = broadcast(freqs, "freqs").astype(np.float64)
        mty_dates = broadcast(mty_dates, "mty_dates")
        date_dates = broadcast(date_dates, "date_dates")

        # Run core computation
        times = jdate.batch_day_count_jdn(freqs, mty_dates, date_dates)

        return times[0] if flag else times

    @staticmethod
    def from_to(from_date, to_date, no_weekend=True, holiday='KRW'):
        jdn_start = jdate.ymd_to_jdn_scalar(from_date)
        jdn_end = jdate.ymd_to_jdn_scalar(to_date)

        holiday_list=[]

        if holiday:
            from server.lib.sub_module import easily_used
            query = \
                f'''
            SELECT DATE_CD
            FROM HOLIDAY
            WHERE DATE_CD >= '{from_date}' and  DATE_CD <= '{to_date}'
              AND CCY = '{holiday}' AND BANK_FLAG = 0
            '''
            holiday_list = jdate.ymd_to_jdn(easily_used.request_query(query)['date_cd'].values.astype(int))

        result = []
        for jdn in range(jdn_start, jdn_end + 1):
            wd = jdn % 7 # 0=Monday, 6=Sunday
            if no_weekend and wd >= 5:
                continue
            if jdn in holiday_list:
                continue
            result.append(jdate.jdn_to_ymd_scalar(jdn))

        return result

    @staticmethod
    def ymd_num(df, inplace = False):
        df_copy = df if inplace else df.copy()

        for col in df_copy.columns:
            # datetime64 열 처리
            if np.issubdtype(df_copy[col].dtype, np.datetime64):
                df_copy[col] = df_copy[col].dt.strftime('%Y%m%d').astype(int)

            # 문자열 중 'yyyymmdd' 형식 확인
            elif df_copy[col].dtype == object:
                sample = df_copy[col].dropna().astype(str).head(10)
                if sample.str.fullmatch(r'\d{8}').all():
                    df_copy[col] = df_copy[col].astype(int)

        return df_copy if not inplace else None
    @staticmethod
    def ymd_str(df, inplace = False):
        df_ = df if inplace else df.copy()

        for col in df_.columns:
            # 숫자형 또는 숫자 문자열
            if np.issubdtype(df_[col].dtype, np.integer) or df_[col].astype(str).str.fullmatch(r"\d{8}").all():
                try:
                    df_[col] = pd.to_datetime(df_[col].astype(str), format='%Y%m%d').dt.strftime('%Y-%m-%d')
                except Exception:
                    pass  # 변환 실패한 열은 무시

        return df_ if not inplace else None

