from server.db.query_pkg import *
import pandas as pd
import numpy as np
import server
from server.lib.sub_module import DateHandler, MDateHandler, CpnSchedule
import pickle
from datetime import timedelta
from server.lib.sub_module import easily_used
from server.db.ficc_sql import read_sql

CURVE_ID_MAP = {
        "KRW_SWAP_CD3M": "KRWQ3L"
        , "USD_SWAP_SOFR": "USDASFR"
        , "EUR_SWAP_ESTR": "EURASTR"
    }


def get_swap_sch(swap_conv, date_cls, value_date, tenor_len=None, mty_date=None):

    # KRW-IRS 3M 스케줄에 0으로 박혀있음
    fixed_freq = 3 if swap_conv["fixed_freq"] == 0 else swap_conv["fixed_freq"]

    # swp_sch 초기화
    swap_sch = CpnSchedule()
    swap_sch.schedule_ini(date_cls)
    swap_sch.let_swp_convention(dcb=swap_conv["dcb"], rollconv=swap_conv["roll_conv"], resetlag=swap_conv["reset_lag"],
                                paylag=swap_conv["paylag"])

    if tenor_len is None:
        swap_sch.get_swp_schedule(pd.to_datetime(value_date), pd.to_datetime(value_date),
                                  pd.to_datetime(mty_date), fixed_freq)
    else:
        swap_sch.get_swp_schedule_bylen(pd.to_datetime(value_date), swap_conv["start_date"],
                                        tenor_len, fixed_freq)

    return swap_sch

def get_rate(rate_date, rate_id, tenor_nm=None, is_ccy_basic=False):
    """
    환율 반환
    :param rate_date: 기준일자
    :param rate_id: 환율ID
    :param tenor_nm: 스팟 환율 여부
    :param is_ccy_basic: 매매 기준율 여부
    :return:
    """

    rate = FicMktData().rate_return(rate_date, rate_id, is_ccy_basic)

    # 스팟 환율이 아닌 경우 현시점 환율로 반환
    if tenor_nm is not None:

        query = f'''
        select mid from mmkt_rate
            where 1=1
            and curve_id = 'KRWXUSD'
            and rate_id = 'KRWXUSDON'
            and tdate = {rate_date}
        '''
        on = read_sql(query, server.conn)["MID"].values[0]

        query = f'''
                select mid from mmkt_rate
                    where 1=1
                    and curve_id = 'KRWXUSD'
                    and rate_id = 'KRWXUSDTN'
                    and tdate = {rate_date}
                '''
        tn = read_sql(query, server.conn)["MID"].values[0]

        if tenor_nm == "ON":
            rate = rate - on - tn
        elif tenor_nm == "TN":
            rate = rate - tn

    return rate

def irs_3m_cal(value_date, build_curve_id):

    def get_df_irs(q_):

        df_irs = pd.DataFrame(
            columns=["tdate", "ccy", "ccy2", "rate_type", "curve_id", "rate_id", "tenor_name", "tenor_month", "mid"]
            , data=q_)

        df = df_instruments[(df_instruments["rate_len"] < 12) & (df_instruments["rate_len"] >= 3)][
            ["ccy", "ccy2", "rate_type", "tenor_nm", "rate_len", "rate"]]

        df = df[df["rate_len"] % 3 == 0]
        df = df.rename(columns={"rate_len": "tenor_month", "tenor_nm": "tenor_name", "rate": "mid"})
        df_irs = pd.concat([df, df_irs]).reset_index(drop=True)

        df_irs["tdate"] = df_irs["tdate"].fillna(method="bfill")
        df_irs["curve_id"] = df_irs["curve_id"].fillna(method="bfill")
        df_irs["tenor_month"] = df_irs["tenor_month"].astype("int32")
        df_irs.loc[df_irs["rate_id"].isna(), "rate_id"] = df_irs["curve_id"] + df_irs["tenor_month"].astype("str") + "M"
        df_irs = df_irs[
            ["tdate", "ccy", "ccy2", "rate_type", "curve_id", "rate_id", "tenor_name", "tenor_month", "mid"]]

        return df_irs

    list_tenor_len = list(range(12, 363, 3))

    # 1. IRS 금리 생성
    curve_id = CURVE_ID_MAP[build_curve_id]
    build_curve_class = server.api.get_curve(build_curve_id)
    df_instruments = build_curve_class.df_instruments.reset_index(drop=True)

    # 1-1. 휴일 세팅
    ccy = df_instruments.loc[0, "ccy2"]
    date_cls = easily_used.get_date_cls(ccy)

    # 1-2. tenor 별 IRS Rate 생성
    q_ = []
    for tenor_len in list_tenor_len:

        rows = df_instruments.loc[df_instruments["rate_len"] <= tenor_len].iloc[-1]

        # swap_sch 생성
        swap_sch = get_swap_sch(rows, date_cls, value_date, tenor_len)

        # IRS Rate 연산
        irs_rate = get_irs_rate(swap_sch, build_curve_id)

        # tenor_nm 생성
        tenor_nm = FicNumericPack().get_tenor_nm(tenor_len)
        # rate_id 생성
        rate_id = curve_id + tenor_nm

        q_.append([value_date, ccy, ccy, "IRS", curve_id, rate_id, tenor_nm, tenor_len, irs_rate])

    # 1-3. 데이터 전처리 및 기존 12개월 이전 IRS 데이터 병합
    df_irs = get_df_irs(q_)

    return df_irs

def bond_3m_cal(value_date, curve_id):

    # 1. mmkt_rate_exp 최신일자 데이터 초기화
    query = f'''
    select * from mmkt_rate
    where 1=1
    and tdate = '{value_date}'
    and rate_type = 'BOND'
    '''

    df_mmkt_rate = read_sql(query, server.conn)
    df_mmkt_rate.columns = list(map(lambda x: x.lower(), df_mmkt_rate.columns))  # 칼럼명 소문자 변환

    # 3. tenor_len 초기화
    list_tenor_len = list(range(3, 363, 3))

    # 4. mmkt_rate 전처리
    df_mmkt_rate = df_mmkt_rate[~df_mmkt_rate["tenor_name"].str.contains("N")]
    df_mmkt_rate["tenor_len"] = df_mmkt_rate["tenor_name"].apply(lambda x: FicNumericPack().get_tenor_len(x))
    df_mmkt_rate = df_mmkt_rate.sort_values(["curve_id", "tenor_len"]).reset_index(drop=True)

    # 5. update_data 생성
    update_data = {
        "tdate": []
        , "ccy": []
        , "ccy2": []
        , "rate_type": []
        , "curve_id": []
        , "rate_id": []
        , "tenor_name": []
        , "tenor_month": []
        , "mid": []
    }

    df_mmkt_curve = df_mmkt_rate[df_mmkt_rate["curve_id"] == curve_id].copy()
    for tenor_len in list_tenor_len:

        if (len(df_mmkt_curve[df_mmkt_curve["tenor_len"] <= tenor_len]) == 0) | (len(df_mmkt_curve[df_mmkt_curve["tenor_len"] >= tenor_len]) == 0):
            continue

        t_0 = df_mmkt_curve[df_mmkt_curve["tenor_len"] <= tenor_len].iloc[-1]["tenor_name"]
        t_1 = df_mmkt_curve[df_mmkt_curve["tenor_len"] >= tenor_len].iloc[0]["tenor_name"]

        y_0 = df_mmkt_curve[df_mmkt_curve["tenor_len"] <= tenor_len].iloc[-1]["mid"]
        y_1 = df_mmkt_curve[df_mmkt_curve["tenor_len"] >= tenor_len].iloc[0]["mid"]

        tenor_name = str(tenor_len // 12) + "Y" if tenor_len % 12 == 0 else str(tenor_len) + "M"
        rate_id = curve_id + tenor_name

        taget_ytm = FicNumericPack().line_interpolation(t_0, t_1, y_0, y_1, tenor_len)
        taget_ytm = round(taget_ytm, 5)

        update_data["tdate"].append(value_date)
        update_data["ccy"].append(df_mmkt_curve["ccy"].values[0])
        update_data["ccy2"].append(df_mmkt_curve["ccy2"].values[0])
        update_data["rate_type"].append(df_mmkt_curve["rate_type"].values[0])
        update_data["curve_id"].append(curve_id)
        update_data["rate_id"].append(rate_id)
        update_data["tenor_name"].append(tenor_name)
        update_data["tenor_month"].append(tenor_len)
        update_data["mid"].append(taget_ytm)

    df_update_data = pd.DataFrame(update_data)
    df_update_data = df_update_data[df_update_data["tenor_month"] % 3 == 0]

    return df_update_data

def get_infomax_imr(t_date):

    query = f'''
        select * from MMKT_INFOMAX_IMR
        where 1=1
        and tdate = '{t_date}'
        '''
    df = read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))

    return df

def irs_pv01_cal(value_date, build_curve_id):
    """
    3M ~ 30Y 구간의 3M 단위 tenor별 PV01을 DataFrame으로 반환
    :param value_date:
    :param build_curve_id:
    :return:
    """

    # 1. IRS 금리 생성
    curve_id = CURVE_ID_MAP[build_curve_id]
    build_curve_class = server.api.get_curve(build_curve_id, close_date=value_date)
    df_instruments = build_curve_class.df_instruments.reset_index(drop=True)

    # 1-1. 휴일 세팅
    ccy = df_instruments.loc[0, "ccy2"]
    date_cls = easily_used.get_date_cls(ccy)

    # 1-2. tenor 별 IRS Rate 생성
    list_tenor_len = list(range(3, 363, 3))
    q_ = []
    for tenor_len in list_tenor_len[:]:

        rows = df_instruments.loc[df_instruments["rate_len"] <= tenor_len].iloc[-1]

        # swap_sch 생성
        swap_sch = get_swap_sch(rows, date_cls, value_date, tenor_len)
        pv01 = get_irs_pv01(swap_sch, build_curve_id, close_date=value_date)

        q_.append([tenor_len, pv01])

    df_pv01 = pd.DataFrame(columns=["tenor", "pv01"], data=q_)
    df_pv01["tdate"] = value_date
    df_pv01["curve_id"] = curve_id
    df_pv01["ccy"] = ccy
    df_pv01 = df_pv01[["tdate", "curve_id", "ccy", "tenor", "pv01"]]

    return df_pv01

def get_irs_pv01(swap_sch, build_curve_id, close_date=''):

    pv01 = get_pv_fix(swap_sch, build_curve_id, 1, close_date=close_date)
    return pv01

def get_irs_rate(swap_sch, build_curve_id):
    """
    IRS 고정금리 반환
    :param swap_sch:
    :param build_curve_id:
    :return:
    """

    # IRS Rate 연산

    # 1) PV_FLT (IRS-KRW), 분자(dcf*cvg*cfwd 합)
    data_a = get_pv_flt(swap_sch, build_curve_id)

    # 2) PV_FIX 의 irs_rate를 떼어낸 좌변값, 분모(dcf*cvg 합)
    data_b = get_pv_fix(swap_sch, build_curve_id, 1)

    # 3) irs_rate 생성
    irs_rate = data_a / data_b

    return irs_rate

def get_pv_flt(swap_sch, build_curve_id):

    pv_flt = 0

    # 1) PV_FLT (IRS-KRW)
    if build_curve_id == "KRW_SWAP_CD3M":

        # 1) PV_FLT (IRS-KRW)
        dcf_0 = server.api.curves.get_curve(build_curve_id).get_dcf(swap_sch.list_start_date[0], t_cvg=swap_sch.list_swp_start[0])
        dcf_n = server.api.curves.get_curve(build_curve_id).get_dcf(swap_sch.list_end_date[-1], t_cvg=swap_sch.list_swp_end[-1])

        pv_flt = dcf_0 - dcf_n

    # 2) PV_FLT (IRS-USD)
    elif build_curve_id == "USD_SWAP_SOFR":

        for i in range(0, len(swap_sch.list_swp_cvg)):
            cvg = swap_sch.list_swp_cvg[i]

            dcf_t0 = server.api.curves.get_curve(build_curve_id).get_dcf(swap_sch.list_start_date[i])
            dcf_t1 = server.api.curves.get_curve(build_curve_id).get_dcf(swap_sch.list_end_date[i])
            dcf_p1 = server.api.curves.get_curve(build_curve_id).get_dcf(swap_sch.list_pay_date[i])

            r = (dcf_t0 / dcf_t1 - 1) / cvg

            pv_flt += cvg * dcf_p1 * r

    return pv_flt

def get_pv_fix(swap_sch, build_curve_id, fix_rate, close_date=''):

    pv_fix = 0
    for i in range(0, len(swap_sch.list_swp_cvg)):

        cvg = swap_sch.list_swp_cvg[i]
        dcf = server.api.curves.get_curve(build_curve_id, close_date=close_date).get_dcf(swap_sch.list_pay_date[i])

        pv_fix += fix_rate * cvg * dcf

    return pv_fix

def get_df_pv01(curve_id, t_date):

    query = f'''
    select * from mmkt_rate_pv01
    where 1=1
    and tdate = '{t_date}'
    and curve_id = '{curve_id}'
    '''
    df_pv01 = read_sql(query, server.conn)
    df_pv01.columns = list(map(lambda x: x.lower(), df_pv01.columns))  # 칼럼명 소문자 변환

    return df_pv01

def get_df_curve_raw(t_date, list_base_tenor, list_curve_id):
    """
    index는 Tenor, column은 Curve_id 로 구성된 DataFrame

    :param t_date:
    :param list_base_tenor:
    :param list_curve_id:
    :return:
    """

    df_curve_rate = TEST_WT().curve_rate(t_date, t_date, "ALL", "N")

    # KRWUSD3LSFR 애는 다른 테이블에 적재돼있음(-> mmkt_rate에 적재하면 안돼는지?)
    if "KRWUSD3LSFR" in list_curve_id:
        query = f'''
            select * from mmkt_rate_processed
            where 1=1
            and curve_id = 'KRWUSD3LSFR'
            and tdate = {t_date}
            '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df_mmkt_rate_processed = df.copy()
        df_mmkt_rate_processed = df_mmkt_rate_processed[["tdate", "curve_id", "rate_id", "tenor_name", "val"]]

        # 병합
        df_mmkt_rate_processed = df_mmkt_rate_processed.rename(
            columns={"val": "rate", "curve_id": "curveid", "rate_id": "rateid", "tenor_name": "tenornm"})
        df_curve_rate = df_curve_rate.rename(columns={"curvedate": "tdate"})

        df_curve_rate = pd.concat([df_curve_rate, df_mmkt_rate_processed])

    df_raw = pd.DataFrame(index=list_base_tenor, columns=list_curve_id)
    for curve_id in list_curve_id:

        if curve_id[-3:] != "AVG":

            # BOND 종합

            df = df_curve_rate[df_curve_rate["curveid"] == curve_id]
            df = df.set_index("tenornm") * 100
            df_raw[curve_id] = round(df["rate"], 3)

            if curve_id == "KRWQ3L":
                # IRS 빈값(3M, 30M) 채우기
                df_raw.loc["3M", curve_id] = df_curve_rate.loc[df_curve_rate["rateid"] == "KRWCD3M", "rate"].values[
                                                 0] * 100
                df_raw.loc["30M", curve_id] = FicNumericPack().line_interpolation("3Y", "2Y",
                                                                                  df_raw.loc["3Y", curve_id],
                                                                                  df_raw.loc["2Y", curve_id], "30M")

    df_raw.index = list_base_tenor

    for curve_id in list_curve_id:
        for i, rate in enumerate(df_raw[curve_id][:]):

            if np.isnan(rate):

                if i == len(df_raw) - 1:
                    y_T = df_raw[curve_id].iloc[i - 1]
                else:

                    list(filter(lambda x: ~np.isnan(x), df_raw[i:][curve_id]))

                    t_0 = df_raw.index[i - 1]
                    t_1 = df_raw[i + 1:][~np.isnan(df_raw[i + 1:][curve_id])].iloc[0].name

                    y_0 = df_raw.loc[t_0, curve_id]
                    y_1 = df_raw[i + 1:][~np.isnan(df_raw[i + 1:][curve_id])].iloc[0][curve_id]

                    t_T = df_raw.index[i]
                    t_T = FicNumericPack().get_tenor_len(t_T)

                    y_T = FicNumericPack().line_interpolation(t_0, t_1, y_0, y_1, t_T)
                df_raw.loc[df_raw.index[i], curve_id] = y_T

    return df_raw

def get_cp_cd_spread(t_date):
    """
    CP3M - CD3M 의 최근 5년 중앙값

    :param t_date:
    :return:
    """

    date_ex_5y = str(int(str(t_date)[:4]) - 5) + str(t_date)[4:]

    cp_cd_spread = server.redis_client.get('cp_cd_spread_' + t_date)

    if cp_cd_spread is None:

        query = f'''
        select tdate, mid from mmkt_rate
        where 1=1
        and rate_id = 'KRWCD3M'
        and tdate >= '{date_ex_5y}'
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        df_cd3m = df.copy()

        query = f'''
        select tdate, mid from mmkt_rate
        where 1=1
        and rate_id = 'CPA13M'
        and tdate >= '{date_ex_5y}'
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        df_cp3m = df.copy()

        df_cd3m = df_cd3m.sort_values("tdate").reset_index(drop=True)
        df_cp3m = df_cp3m.sort_values("tdate").reset_index(drop=True)
        df_cdcp = pd.merge(left=df_cd3m, right=df_cp3m, on="tdate", how="inner")
        df_cdcp = df_cdcp.rename(columns={"mid_x": "cd3m", "mid_y": "cp3m"})
        df_cdcp["diff"] = df_cdcp["cp3m"] - df_cdcp["cd3m"]

        #cp_cd_spread = df_cdcp["diff"].median()

        spread = pd.Series(df_cdcp["diff"])
        q1, q3 = np.percentile(spread, [75, 25])
        iqr = q1 - q3
        spread_adj = spread[spread >= q3 - 1.5 * iqr][spread <= q1 + 1.5 * iqr]
        cp_cd_spread = np.average(spread_adj)
    else:
        cp_cd_spread = float(server.redis_client.get('cp_cd_spread_' + t_date).decode("utf-8"))

    server.redis_client.set('cp_cd_spread_' + t_date, cp_cd_spread, timedelta(minutes=10))

    return cp_cd_spread

def get_sofr_compound(start_date, end_date, day_add=0, ccy='USD'):

    output_id = 'get_sofr_compound' + "," + str(start_date) + "," + str(end_date) + "," + str(day_add) + "," + ccy

    # 통화별 RFR curve_id 초기화
    if ccy == 'KRW':
        curve_id = 'KRWKOFR'
    elif ccy == 'USD':
        curve_id = 'USDSOFR'
    elif ccy == 'EUR':
        curve_id = 'EURESTR'
    elif ccy == 'GBP':
        curve_id = 'GBPSONIA'
    else:
        raise

    if server.redis_client.get(output_id) is None:

        date_cls = easily_used.get_date_cls(ccy)

        # 미국 휴일 고려
        end_date = date_cls.get_good_day(pd.to_datetime(end_date), conv=1).strftime('%Y%m%d')

        # 1. T+@ 인 경우, end_date를 day_add 만큼 당겨준다.
        query = f'''
        select * from mmkt_rate
        where 1=1
        and curve_id = '{curve_id}'
        and tdate >= '{start_date}'
        and tdate <= '{date_cls.day_add(pd.to_datetime(end_date), (-1)*day_add, 1).strftime("%Y%m%d")}'
        order by tdate
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        if len(df) == 0:
            print('get_sofr_compound error')
            return 0
        # 2. T+@ 인 경우, day_add 만큼 가장 최근 sofr_rate를 복제한 값을 추가한다.
        last_date = df.iloc[-1]["tdate"]
        for i in range(1, day_add + 1):
            row = df.iloc[-1].copy()
            row["tdate"] = date_cls.day_add(pd.to_datetime(last_date), i, 1).strftime("%Y%m%d")

            df = df.append(row)
        df = df.reset_index(drop=True)

        df["start_date"] = pd.to_datetime(df["tdate"])
        df["end_date"] = df["tdate"].apply(lambda x: date_cls.day_add(pd.to_datetime(x), 1, flag=-1))

        df["cvg"] = list(
            map(lambda start_date, end_date: FicNumericPack().getcvg(start_date, end_date, dcb=3), df["start_date"],
                df["end_date"]))
        df = df.drop_duplicates("end_date", keep="first").reset_index(drop=True)
        df = df[df["end_date"] <= pd.to_datetime(end_date)]

        # OIS 금리 확정 구간 Compounding
        try:
            sofr_rate = (np.prod(1 + df["mid"] * df["cvg"]) - 1) / FicNumericPack().getcvg(df.iloc[0]["start_date"], df.iloc[-1]["end_date"], dcb=3)
        except:
            sofr_rate = 0
            print('get_sofr_compound exception error')
        server.redis_client.set(output_id, sofr_rate, timedelta(seconds=1500))
    else:
        sofr_rate = float(server.redis_client.get(output_id))

    return sofr_rate