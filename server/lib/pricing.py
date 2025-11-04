import pandas as pd
import numpy as np
from server.lib.sub_module import DateHandler, MDateHandler, CpnSchedule
from server.lib.sub_module.types import BondCpnDataFrame
import pickle
from server.lib import market_data
import server
from server.db.query_pkg.fic_numeric_pack import FicNumericPack
from server.lib.sub_module import easily_used, BmCurve
from dateutil.relativedelta import relativedelta
from server.db.query_pkg.test_mh import TEST_MH
from server.db.ficc_sql import read_sql
from server.lib import pricing

def trans_margin_rate(rows, dict_build_curve_data: dict, f0: float, date_cls, t_date):
    """
    FX 마진 -> 고정금리 변환

    :param rows:
    :param dict_build_curve_data: key: build_curve_id, value: df_cfwd, df_instrument 구성 Dictionary
    :param f0: 환율(스팟)
    :param date_cls: date convention
    :param t_date: 일자
    :return: 고정금리
    """

    cls_irs_ccy_0 = server.api.get_curve(dict_build_curve_data["IRS_CCY_0"]["id"])
    cls_irs_ccy_1 = server.api.get_curve(dict_build_curve_data["IRS_CCY_1"]["id"])
    cls_ccs = server.api.get_curve(dict_build_curve_data["CCS"]["id"])

    fx_margin = rows["rate"]
    dcf = cls_irs_ccy_0.get_dcf(rows["end_date"])

    a = (fx_margin * dcf) / f0

    if rows["rate_len"] > 3:

        swap_sch = CpnSchedule()
        swap_sch.schedule_ini(date_cls)
        swap_sch.let_swp_convention(dcb=rows["dcb"], rollconv=rows["roll_conv"],
                                    resetlag=rows["reset_lag"],
                                    paylag=rows["paylag"])
        swap_sch.let_swp_freq(rows["fixed_freq"])
        swap_sch.let_rate_convention(rows["dcb"], rows["roll_conv"], rows["reset_lag"])
        swap_sch.get_swp_schedule_bylen(pd.to_datetime(str(t_date)), rows["start_date"], rows["rate_len"], 3)

        df_cfwd = dict_build_curve_data["IRS_CCY_1"]["cfwd"]
        list_dcf_start = list(map(lambda start_date: cls_irs_ccy_1.get_dcf(start_date), swap_sch.list_start_date))
        list_dcf_end = list(map(lambda end_date: cls_irs_ccy_1.get_dcf(end_date), swap_sch.list_end_date))
        list_swp_cvg = np.array(swap_sch.list_swp_cvg)
        list_swp_rate = (np.array(list_dcf_start) / np.array(list_dcf_end) - 1) / list_swp_cvg

        list_dcf_ccy = np.array(list(map(lambda pay_date: cls_ccs.get_dcf(pay_date), swap_sch.list_pay_date)))
        b = (list_swp_rate * list_swp_cvg * list_dcf_ccy).sum()

        list_swp_cvg = np.array(swap_sch.list_swp_cvg)
        list_dcf_ccy = np.array(list(map(lambda pay_date: cls_irs_ccy_0.get_dcf(pay_date), swap_sch.list_pay_date)))
        c = (list_swp_cvg * list_dcf_ccy).sum()

    else:

        dcf_end = cls_irs_ccy_1.get_dcf(rows["end_date"])
        dcf_start = cls_irs_ccy_1.get_dcf(rows["start_date"])
        rate = (dcf_start / dcf_end - 1) / (rows["end_date_cvg"] - rows["start_date_cvg"]) # SOFR 금리 산정
        dcf_ccs = cls_ccs.get_dcf(rows["end_date"])
        cvg = rows["end_date_cvg"] - rows["start_date_cvg"]
        b = rate * cvg * dcf_ccs

        cvg = rows["end_date_cvg"] - rows["start_date_cvg"]
        dcf = cls_irs_ccy_0.get_dcf(rows["end_date"])
        c = cvg * dcf

    rate = (a + b) / c

    return rate

def set_ccy_spread(t_date: int, ccy_0: str, ccy_1: str):
    """
    ccs basis (=ccy spread) 데이터 생성

    :param t_date: 일자
    :param ccy_0: 통화_0
    :param ccy_1: 통화_1
    :return:
    """

    def set_col_spread(df):
        """
        ccy spread 생성
        """

        if df["rate_type"].values[0] == "XCCY":

            # KRW LIBOR
            query = f'''
            select * from mmkt_rate
            where 1=1
            and tdate = {t_date}
            and ccy = '{ccy_0}'
            and ccy2 = '{ccy_0}'
            and tenor_name in ('1D', '1W', '1M', '2M')
            and rate_type = 'LIBORKBP'
            '''
            df_libor = read_sql(query, server.conn)
            df_libor.columns = list(map(lambda x: x.lower(), df_libor.columns))
            df_libor = df_libor.rename(columns={'tenor_name': 'tenor_nm', 'mid': 'rate'})
            df_libor["tenor_nm"] = df_libor["tenor_nm"].replace('1D', 'ON')
            df_libor = df_libor.append(df_libor.loc[0]).reset_index(drop=True)[["tenor_nm", 'rate']]
            df_libor.loc[4, "tenor_nm"] = 'TN'  # 임시..TN tenor 도 '1D' 값과 동일하게 설정

            # KRW LIBOR 차분
            list_tenor = ['ON', 'TN', '1W', '1M', '2M', '3M', '6M', '9M', '12M']
            df_instrument = dict_build_curve_data["IRS_CCY_0"]["instruments"][["tenor_nm", "rate"]]
            df_instrument["tenor_nm"] = df_instrument["tenor_nm"].replace('1Y', '12M')
            df_instrument = pd.concat([df_libor, df_instrument])

            df_res = pd.merge(left=df.loc[df["tenor_nm"].isin(list_tenor)], right=df_instrument[["tenor_nm", "rate"]], on="tenor_nm", how="left")
            df_res["spread"] = df_res["rate_x"] - df_res["rate_y"]
            df_res = df_res[["rate_type", "tenor_nm", "rate_len", "spread"]]

        elif df["rate_type"].values[0] == "CCBS":

            # IRS 고정 금리 차분
            df_instrument = dict_build_curve_data["IRS_CCY_0"]["instruments"][["tenor_nm", "rate"]]
            list_tenor = df_instrument["tenor_nm"].to_list()
            df_res = pd.merge(left=df.loc[df["tenor_nm"].isin(list_tenor)], right=df_instrument, on="tenor_nm", how="left")
            df_res["spread"] = df_res["rate_x"] - df_res["rate_y"]

            df_res =df_res[["rate_type", "tenor_nm", "rate_len", "spread"]]

        return df_res

    df_ccy_spread = pd.DataFrame(columns=["rate_type", "tenor_nm", "rate_len", "spread"])

    # 통화별 통합 휴일
    f0 = market_data.get_rate(t_date, ccy_0 + ccy_1)

    c_date_handler = MDateHandler()
    c_date_handler.get_ccy_holiday(ccy_0, ccy_0, ccy_0)
    holidays_ccy_0 = c_date_handler.list_holidate

    c_date_handler.get_ccy_holiday(ccy_1, ccy_1, ccy_1)
    holidays_ccy_1 = c_date_handler.list_holidate
    del c_date_handler

    list_holidays = set(holidays_ccy_0) | set(holidays_ccy_1)
    date_cls = DateHandler()
    date_cls.let_holiday(list_holidays)

    # 커브 ID별 CFWD 값 생성
    # 이종 통화 조합에 따라 필요한 커브 리스트 초기화
    if ccy_0 + ccy_1 == "KRWUSD":
        dict_build_curve_data = {
            "CCS": {
                "id": "KRWUSD_CCS_3F_SOFR",
                "instruments": pd.DataFrame(),
                "cfwd": pd.DataFrame()
            },
            "IRS_CCY_0": {
                "id": "KRW_SWAP_CD3M",
                "instruments": pd.DataFrame(),
                "cfwd": pd.DataFrame()
            },
            "IRS_CCY_1": {
                "id": "USD_SWAP_SOFR",
                "instruments": pd.DataFrame(),
                "cfwd": pd.DataFrame()
            }
        }
    else:
        # KRWUSD 외의 조합은 따로 list_build_curve_id 초기화 해야 한다.
        raise "미지정 커브 ERROR"

    # build_curve_id 별 instrument 와 cfwd 데이터 생성
    for curve_type in dict_build_curve_data.keys():
        build_curve_id = dict_build_curve_data[curve_type]["id"]

        build_curve_class = server.api.curves.get_curve(build_curve_id, t_date)
        df_instruments_ccy = build_curve_class.df_instruments.reset_index(drop=True)
        df_cfwd = build_curve_class.df_cfwd

        dict_build_curve_data[curve_type]["instruments"] = df_instruments_ccy
        dict_build_curve_data[curve_type]["cfwd"] = df_cfwd

    # 1. CCBS 에 해당되는 instrument 값 ccy spread 데이터 생성
    df_instrument_ccs = dict_build_curve_data["CCS"]["instruments"]
    df_ccbs = df_instrument_ccs[df_instrument_ccs["rate_type"] == "CCBS"][["rate_type", "tenor_nm", "rate_len", "rate"]].reset_index(drop=True)
    df_ccy_spread = pd.concat([df_ccy_spread, set_col_spread(df_ccbs)])

    # 2. FX 에 해당되는 instrument 값 ccy spread 데이터 생성
    # 2-1. FX 마진 포인트 -> CCY_0고정(by.CCY_1 변동) 금리로 변환
    df_xccy = df_instrument_ccs[df_instrument_ccs["rate_type"] == "XCCY"]

    for i, rows in df_xccy.iterrows():
        rate = trans_margin_rate(rows, dict_build_curve_data, f0, date_cls, t_date)
        df_xccy.loc[i, "rate"] = rate

    # 2-2. spread 데이터 생성
    df_ccy_spread = pd.concat([df_ccy_spread, set_col_spread(df_xccy)]).sort_values("rate_len")

    return df_ccy_spread

def get_build_curve_id(curve_type, ccy_0, ccy_1=None):
    """
    입력 변수에 해당되는 build_curve_id 반환
    :param curve_type:
    :param ccy_0:
    :param ccy_1:
    :return:
    """

    if curve_type == "IRS":
        if ccy_0 == "KRW":
            return "KRW_SWAP_CD3M"
        elif ccy_0 == "USD":
            return "USD_SWAP_SOFR"
        else:
            raise ccy_0 + ", 미지정 통화 커브"

    elif curve_type == "CRS":
        if ccy_0+ccy_1 == "KRWUSD":
            return "KRWUSD_CCS_3L_SOFR"
        else:
            raise ccy_0 + ", 미지정 통화 커브"
    else:
        raise curve_type + ", 미지정 타입 커브"

def get_carry(eval_amt, ytm, cvg):
    return eval_amt * ytm * cvg

def get_rolling(eval_amt, pv01, ytm):
    return eval_amt * pv01 * ytm

def get_ytm_sector_curve(remain_mty, df_curve, is_krwtsy=False, close_date='', mty_date='',issue_date='',cpn_rate=0, freq=4, bond_code=''):

    """
    잔존만기에 따른 Sector YTM
     . 3개월 미만 잔존 만기의 YTM은 3개월에 가장 가까운 YTM 반환
    :param remain_mty: 잔존만기 float 타입..
    :param df_curve: sector curve
    :return:
    """

    # 1. 국채 커브는 Swap Curve 로 커브 빌딩한 이후 ytm 산출
    if is_krwtsy:
        if 'KR10350' not in bond_code or bond_code == '':
            date_cls = easily_used.get_date_cls("KRW", close_date)
            tsy_curve = server.api.get_curve("KRWTSYR", close_date)
            ytm = tsy_curve.get_par_bond(close_date, mty_date, freq)
        else:
            if issue_date == '':
                issue_date = close_date

            date_cls = easily_used.get_date_cls("KRW", close_date)
            tsy_curve = server.api.get_curve("KRWTSYR", close_date)
            if bond_code != '':
                bond_cpn = easily_used.get_bond_cpn_schedule(bond_code, close_date)
                if len(bond_cpn) == 0:
                    bond_cpn = easily_used.gen_bond_cpn_schedule(issue_date, mty_date, 'KRW', cpn_rate)
            else:
                bond_cpn = easily_used.gen_bond_cpn_schedule(issue_date, mty_date, 'KRW', cpn_rate)

            dirty_price = pricing.get_ytm_by_curve_and_sche(close_date, bond_cpn, tsy_curve, 2)
            schd_remn = bond_cpn[bond_cpn.pay_len >= 0]
            ytm = easily_used.calculate_fixed_bond_ytm(close_date, 'x', schd_remn, dirty_price, 0.03, 2)

    # 2. 이외는 Linear Interpolation
    else:
        df_curve = df_curve.rename(columns={"mid":"rate"}) if "mid" in df_curve.columns else df_curve

        # 1. 잔존만기가 커브 max tenor 이상인 경우
        if remain_mty > df_curve["tenor_len"].max():

            t_0 = df_curve.loc[df_curve["tenor_len"] <= remain_mty].iloc[-2]["tenor_len"]
            y_0 = df_curve.loc[df_curve["tenor_len"] <= remain_mty].iloc[-2]["rate"]

            t_1 = df_curve.loc[df_curve["tenor_len"] <= remain_mty].iloc[-1]["tenor_len"]
            y_1 = df_curve.loc[df_curve["tenor_len"] <= remain_mty].iloc[-1]["rate"]

            slope = (y_0 - y_1) / (t_0 - t_1)
            ytm = y_1 + slope * (remain_mty - t_1)

        # 2. 잔존만기가 3개월 이하인 경우
        elif remain_mty <= 3:
            ytm = df_curve.loc[df_curve["tenor_len"] <= 3].iloc[-1]["rate"]

        # 3. 잔존만기가 커브 범위 내에 있는 경우
        else:

            t_0 = df_curve.loc[df_curve["tenor_len"] <= remain_mty].iloc[-1]["tenor_len"]
            y_0 = df_curve.loc[df_curve["tenor_len"] <= remain_mty].iloc[-1]["rate"]

            t_1 = df_curve.loc[df_curve["tenor_len"] >= remain_mty].iloc[0]["tenor_len"]
            y_1 = df_curve.loc[df_curve["tenor_len"] >= remain_mty].iloc[0]["rate"]

            ytm = FicNumericPack().line_interpolation(t_0, t_1, y_0, y_1, remain_mty)

    return ytm

def get_tenor_map(list_base_tenor):

    df_tenor_map = pd.DataFrame(columns=["tenor", "tenor_len"])
    df_tenor_map["tenor"] = list_base_tenor
    df_tenor_map["tenor_len"] = df_tenor_map["tenor"].apply(lambda x: int(x[:-1]) * 12 if x[-1] == "Y" else int(x[:-1]))

    return df_tenor_map

def get_flt_rate(start_date, end_date, swap_curve_id="KRW_SWAP_CD3M"):
    """
    un fixed_rate 구간의 변동금리 추정

    :param swap_curve_id:
    :param start_date:
    :param end_date:
    :return:
    """

    cls_swap_curve = server.api.get_curve(swap_curve_id)

    dcf_t0 = cls_swap_curve.get_dcf(pd.to_datetime(start_date), rate_len=None, shift=0, dcb=1)
    dcf_t1 = cls_swap_curve.get_dcf(pd.to_datetime(end_date), rate_len=None, shift=0, dcb=1)

    cvg = FicNumericPack().getcvg(pd.to_datetime(start_date), pd.to_datetime(end_date), dcb=1)

    flt_rate = (dcf_t0 / dcf_t1 - 1) / cvg
    flt_rate = flt_rate

    return flt_rate


def get_pv_bond(bond_code, ytm, t_date, p_df_bond_info=None, p_df_bond_cpn=None, day_add=0):
    """
    채권 가격 계산

    :param p_df_bond_info:
    :param p_df_bond_cpn:
    :param bond_code:
    :param ytm:
    :param t_date:
    :return:
    """

    date_cls = easily_used.get_date_cls("KRW")

    t_date_add = date_cls.day_add(pd.to_datetime(t_date), day_add, flag=1).strftime("%Y%m%d")

    if p_df_bond_info is None:

        df_bond_info = easily_used.get_bond_info(t_date, True)
        df_bond_info = df_bond_info[df_bond_info['bond_code'] == bond_code]

    else:
        df_bond_info = p_df_bond_info[p_df_bond_info["bond_code"] == bond_code].copy()

    if p_df_bond_cpn is None:

        df_fic_bond_cpn = easily_used.get_bond_cpn_all(t_date)
        df_fic_bond_cpn = df_fic_bond_cpn[df_fic_bond_cpn['bond_code'] == bond_code]
        df_fic_bond_cpn["fixing_rate"] = df_fic_bond_cpn["fixing_rate"].fillna(0)
    else:
        df_fic_bond_cpn = p_df_bond_cpn[p_df_bond_cpn["bond_code"] == bond_code].copy()

    # 쿠폰이 없는 경우(만기가 찬 경우)
    if len(df_fic_bond_cpn) == 0:
        df_fic_bond_cpn = easily_used.get_bond_cpn_schedule(bond_code, t_date)
        if len(df_fic_bond_cpn) == 0:
            return 0

    asset_type = df_bond_info.loc[df_bond_info["bond_code"] == bond_code, "asset_type"].values[0]
    if asset_type == 2:
        pay_date = df_fic_bond_cpn["pay_date"].values[0]
        cvg = FicNumericPack().getcvg(t_date_add, pay_date)

        pv_bond = 1 - ytm * cvg
        freq = 4 # 할인율 말고 분기 지급 쿠폰으로 가정해서 산출

        date_cls = easily_used.get_date_cls("KRW")

        arr_dcf = np.array([(1 / (1 + ytm / freq)) ** x for x in range(0, len(df_fic_bond_cpn))])
        next_date = pd.to_datetime(df_fic_bond_cpn["pay_date"].values[-1])
        prev_date = date_cls.month_add(next_date, -12/freq, 0)

        while prev_date > pd.to_datetime(t_date):
            next_date = prev_date
            prev_date = date_cls.month_add(next_date, -12/freq, 0)

        pay_cvg = (next_date - pd.to_datetime(t_date_add)) / (next_date - prev_date)
        notional_pv = arr_dcf[-1] / (1 + ytm * pay_cvg / freq)

        return notional_pv
    else:
        # 쿠폰 금리 생성
        ccy = df_bond_info.loc[df_bond_info["bond_code"] == bond_code, "bond_ccy"].values[0]
        for i, rows in df_fic_bond_cpn.iterrows():
            # 변동금리인 경우 fixing_rate 를 채워준다.
            if (rows["fixing_rate"] == 0) or (np.isnan(rows["fixing_rate"])):

                if ccy == "KRW":
                    build_curve_id = "KRW_SWAP_CD3M"
                    rate_id = 'KRWCD3M'
                elif ccy == "USD":
                    build_curve_id = "USD_SWAP_SOFR"
                    rate_id = 'USDSOFRON'
                else:
                    raise

                cls_swap_curve = server.api.curves.get_curve(build_curve_id, close_date=t_date, day_add=day_add)

                # fixing_date 이후 fixing_rate 가 부재한 경우.
                if rows["fixing_date"] < t_date:
                    df_mmkt_rate = easily_used.get_daily_mmkt_rate(t_date)
                    fixing_rate = df_mmkt_rate.loc[df_mmkt_rate["rate_id"] == "KRWCD3M", "mid"].values[0]
                    df_fic_bond_cpn.loc[i, "fixing_rate"] = fixing_rate
                else:
                    cd_cp_spread = market_data.get_cp_cd_spread(t_date)

                    df_fic_bond_cpn.loc[i, "fixing_rate"] = cls_swap_curve.get_flt_rate(rows["fixing_date"], rows['end_date'], 3) + (cd_cp_spread if rows["rate_id"] == "CPA13M" else 0) #get_flt_rate(rows["start_date"], MDateHandler().tenor_add(rows["start_date"], rows['rate_id'].replace("KRWQ3L","").replace("USDASFR","").replace('KRWCD',""))) \

                    if "KRWQ3L" in rows['rate_id'] or "USDASFR" in rows['rate_id'] :
                        df_fic_bond_cpn.loc[i, "fixing_rate"] = cls_swap_curve.get_par_swap_by_tenor(rows["start_date"], easily_used.get_tenor_nm(t_date, rows['rate_id']), 4)

        df_fic_bond_cpn["rate"] = df_fic_bond_cpn["add_margin"] + df_fic_bond_cpn["fixing_rate"]

        # 지급 주기
        freq = df_bond_info.loc[df_bond_info["bond_code"] == bond_code, "cpn_freq"].values[0]

        df = df_fic_bond_cpn.sort_values("pay_date").reset_index().copy()

        next_cpn = df.loc[0, "pay_date"]
        prev_cpn = df.loc[0, "start_date"]

        # 2-1. 쿠폰(CF) PV
        #arr_cpn = np.array(df["rate"] / freq)
        arr_cpn = np.array([FicNumericPack().getcvg(x[0], x[1], dcb=x[2]) * x[3] for x in df[['start_date', 'end_date', 'day_cnt_basis', 'rate']].to_numpy()])
        arr_dcf = np.array([(1 / (1 + ytm / freq)) ** x for x in range(0, len(arr_cpn))])
        try:
            arr_dcf = np.array([(1 / (1 + ytm / (12 / ((pd.to_datetime(x[1]).year - pd.to_datetime(x[0]).year) * 12 + pd.to_datetime(x[1]).month - pd.to_datetime(x[0]).month)))) for x in df[['start_date', 'end_date']].to_numpy()])
            if pd.to_datetime(prev_cpn) > pd.to_datetime(t_date):
                arr_dcf = arr_dcf.cumprod()
            else:
                arr_dcf = arr_dcf.cumprod() / arr_dcf[0]
        except:
            print(bond_code)

        cpn_pv = (arr_cpn * arr_dcf).sum()
        notional_pv = arr_dcf[-1]

        # 관행적 복할인
        if ccy == "KRW":
            dcb = 1
        else:
            dcb = df_bond_info.loc[df_bond_info["bond_code"] == bond_code, "day_cnt_basis"].values[0]

        if pd.to_datetime(prev_cpn) > pd.to_datetime(t_date):
            next_cpn = prev_cpn
            prev_cpn = date_cls.month_add(pd.to_datetime(prev_cpn), -12 / freq, 0)
        term_cvg = FicNumericPack().getcvg(date_cls.get_good_day(pd.to_datetime(prev_cpn),1), next_cpn, dcb=dcb)
        pay_cvg = FicNumericPack().getcvg(t_date_add, next_cpn, dcb=dcb) / term_cvg / freq

        if ccy == "KRW":
            custom_dcf = 1 / (1 + ytm * pay_cvg)
        elif ccy == "USD":
            custom_dcf = 1 / (1 + ytm) ** pay_cvg
        else:  # 기타 통화는 USD 동일 방식으로 처리
            custom_dcf = 1 / (1 + ytm) ** pay_cvg

        pv_bond = custom_dcf * (cpn_pv + notional_pv)

    return pv_bond


def get_acc_rate(bond_code, t_date, cal_type="MktConv", p_df_bond_info=None, p_df_bond_cpn=None, day_add=0):
    """
    채권 미지급 이자(경과이자) 계산

    :param bond_code:
    :param t_date:
    :param cal_type: MktConv(기본값) , BizOne(외화 채권 BizOne 계산 방식)
    :return:
    """

    date_cls = easily_used.get_date_cls("KRW")
    t_date = date_cls.day_add(pd.to_datetime(t_date), day_add, flag=1).strftime("%Y%m%d")

    # 일자 조정
    if cal_type == "BizOne":

        date_cls = easily_used.get_date_cls("KRW")

        t_date = pd.to_datetime(t_date)

        # 1. day_add 실행
        add_date = date_cls.oneday_add(t_date)

        # 2. add 일자와 기준 일자의 차이가 1 day 이상이면 기준 일자를 add 일자로 변경
        diff_date = (add_date - t_date).days
        if diff_date > 1:
            # 그러나, add 일자와 기준 일자 '월'이 다른 경우 -> 월말로 변경
            if add_date.month > t_date.month:
                t_date = date_cls.end_of_month(t_date)
            else:
                t_date = add_date - relativedelta(days=1)

        t_date = t_date.strftime("%Y%m%d")

    if p_df_bond_info is None:
        query = f'''
        select * from FIC_BOND_INFO
        where 1=1
        and bond_code = '{bond_code}'
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df_bond_info = df.copy()
    else:
        df_bond_info = p_df_bond_info[p_df_bond_info["bond_code"] == bond_code].copy()

    if p_df_bond_cpn is None:
        query = f'''
        select * from fic_bond_cpn
        where 1=1
        and bond_code = '{bond_code}'
        and pay_date > '{t_date}'
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df_fic_bond_cpn = df.copy()
        df_fic_bond_cpn["fixing_rate"] = df_fic_bond_cpn["fixing_rate"].fillna(0)

    else:
        df_fic_bond_cpn = p_df_bond_cpn[p_df_bond_cpn["bond_code"] == bond_code].copy()


    # 쿠폰 금리 생성
    ccy = df_bond_info.loc[df_bond_info["bond_code"] == bond_code, "bond_ccy"].values[0]

    df_fic_bond_cpn["rate"] = df_fic_bond_cpn["add_margin"] + df_fic_bond_cpn["fixing_rate"]

    df = df_fic_bond_cpn.sort_values("pay_date").reset_index().copy()

    # 관행적 복할인
    # BizOne인 경우 Act/365 로 강제한다.
    if ccy == "KRW" or cal_type == "BizOne":
        dcb = 1
    else:
        dcb = df_bond_info.loc[df_bond_info["bond_code"] == bond_code, "day_cnt_basis"].values[0]

    cpn_rate = df.loc[0, "rate"]
    term_cvg = FicNumericPack().getcvg(df.loc[0, "start_date"], df.loc[0, "end_date"], dcb=dcb)
    acc_cvg = FicNumericPack().getcvg(df.loc[0, "start_date"], t_date, dcb=dcb)

    # 로직: acc_rate = (cpn_rate * term_cvg) * (acc_cvg/term_cvg)
    acc_rate = cpn_rate * acc_cvg

    return acc_rate

def get_pv_diff(bond_code, ytm, t_date, cal_type="MktConv"):
    """
    KAP PRICE 와 채권 가격 계산의 차이

    :param bond_code:
    :param ytm:
    :param t_date:
    :return:
    """

    query = f'''
    select * from IF_BOND_DATA
    where 1=1
    and tdate = '{t_date}'
    and code = '{bond_code}'
    and datasource = 'KAP'
    '''
    df = read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

    dirty_price = df["dirtyprice"].values[0]

    if dirty_price == 0:
        df_dirty_clean_price = TEST_MH().get_df_dirty_clean_price(t_date)
        df_dirty_clean_price = df_dirty_clean_price[df_dirty_clean_price["bondcode"] == bond_code]

        clean_price = df_dirty_clean_price.loc[df_dirty_clean_price["source"] == 0, "cleanprice"].values[0] * 10000
        acc_int = get_acc_rate(bond_code, t_date, cal_type)

        dirty_price = clean_price + acc_int

    pv_diff = dirty_price - (get_pv_bond(bond_code, ytm, t_date) * 10000)

    return pv_diff


def get_ytm(bond_code, t_date, rate_id='', p_df_bond_info=None):

    if p_df_bond_info is None:
        df_bond_info = easily_used.get_bond_info(t_date, True)
    else:
        df_bond_info = p_df_bond_info[p_df_bond_info["bond_code"] == bond_code].copy()

    # 1. rate_id 를 통해 Fix, Flt 인지 판별
    # 다수의 bond_code 의 ytm을 추출하는 경우라면, rate_id를 외부에서 전달하는 것이 속도 향상에 좋음.
    if rate_id == '':
        df_bond_info = easily_used.get_bond_info(t_date, True)
        rate_id = df_bond_info.loc[df_bond_info["bond_code"] == bond_code, "rate_id"].values[0]

    # 2. KAP의 YTM 호출
    df_kap_data = easily_used.get_kap_data(t_date)

    ytm = df_kap_data.loc[df_kap_data["code"] == bond_code, "ytm"].values[0] / 100

    # 3-1. FIXED라면 KAP 데이터 return, 이외(FRN)라면 spot_rate 추정
    if rate_id == "FIXED":
        return ytm

    # 3-2. CP/STB 라면 dirtyprice로 ytm 역산
    elif df_bond_info.loc[df_bond_info["bond_code"] == bond_code, "asset_type"].values[0] == 2:

        mty_date = df_bond_info.loc[df_bond_info["bond_code"] == bond_code, "mty_date"].values[0]
        cvg = FicNumericPack().getcvg(t_date, mty_date)
        dirtyprice = df_kap_data.loc[df_kap_data["code"] == bond_code, "dirtyprice"].values[0]

        ytm = (1 - dirtyprice / 10000) / cvg

        cpn_schd = easily_used.get_bond_cpn_schedule(bond_code, t_date)
        ytm = easily_used.calculate_fixed_bond_ytm(t_date, bond_code, cpn_schd, dirtyprice/10000)
        return ytm

    # 3-3. 이외(FRN)라면 spot_rate 추정
    else:
        return calculate_ytm(bond_code, ytm, t_date, rate_id)


def get_fut_price_by_curve(
        settle_date,
        bond_code,
        notional,
        curve_cls_dcf
):
    df_bond_cpn = easily_used.get_bond_cpn_from_db(
        bond_code,
        settle_date
    )

    arr_cpn_amt = np.array([FicNumericPack().getcvg(x[0], x[1], dcb=x[2]) * (x[3] + x[4]) for x in df_bond_cpn[
        ['start_date', 'end_date', 'day_cnt_basis', 'add_margin', 'fixing_rate']].to_numpy()])
    arr_cpn_amt = np.nan_to_num(np.append(arr_cpn_amt, 1))

    arr_dcf = np.array([curve_cls_dcf.get_dcf(x[0]) for x in df_bond_cpn[['pay_date']].to_numpy()])
    arr_dcf = np.append(arr_dcf, arr_dcf[-1])

    pv = sum(arr_cpn_amt * arr_dcf * notional)
    price = pv / curve_cls_dcf.get_dcf(settle_date)

    return price

def get_ust_fut_price_by_curve(
        settle_date,
        cpn_rate,
        ccy,
        mty_date,
        notional,
        curve_cls_dcf
):
    # 발행일자가 없는경우 적당히 넣어도 무방하다(보통 만기일 기준으로 스케줄링)
    date_cls = easily_used.get_date_cls("KRW", ccy)
    issue_date = date_cls.month_add(pd.to_datetime(settle_date), -3 * 12, conv=1).strftime('%Y%m%d')

    df_bond_cpn = easily_used.gen_bond_cpn_schedule(issue_date, mty_date, ccy, cpn_rate, bond_type='USDTSY')
    df_bond_cpn = df_bond_cpn[df_bond_cpn.pay_date >= easily_used.fdate10(settle_date).strftime("%Y-%m-%d")]
    arr_cpn_amt = np.array([FicNumericPack().getcvg(x[0], x[1], dcb=1) * (x[2] + x[3]) for x in df_bond_cpn[
        ['start_date', 'end_date', 'add_margin', 'fixing_rate']].to_numpy()])
    arr_cpn_amt = np.nan_to_num(np.append(arr_cpn_amt, 1))

    arr_dcf = np.array([curve_cls_dcf.get_dcf(x[0]) for x in df_bond_cpn[['pay_date']].to_numpy()])
    arr_dcf = np.append(arr_dcf, arr_dcf[-1])

    pv = sum(arr_cpn_amt * arr_dcf * notional)
    price = pv / curve_cls_dcf.get_dcf(settle_date)

    return price

def calculate_ytm_by_price(bond_code, dirty_price, t_date, rate_id, ytm = 0.04, cal_type="MktConv"):
    """
    채권 YTM 추정
    :param bond_code:
    :param ytm:
    :param t_date:
    :return:
    """

    cd_cp_spread = market_data.get_cp_cd_spread(t_date)

    # 1. bond_info 호출
    df_bond_info = easily_used.get_bond_info(t_date, is_only_ficc=False)
    df_bond_info = df_bond_info[df_bond_info["bond_code"] == bond_code]

    # 2. bond_cpn 호출
    df_bond_cpn = easily_used.get_bond_cpn_from_db(bond_code, t_date)

    # 3. 뉴턴법 해찾기
    while True:

        pv_diff = dirty_price / 10000 - get_pv_bond(bond_code, ytm, t_date, p_df_bond_info=df_bond_info, p_df_bond_cpn=df_bond_cpn)
        if abs(pv_diff) < 0.000001:
            break
        else:
            pv01 = (-get_pv_bond(bond_code, ytm + 0.0001, t_date, p_df_bond_info=df_bond_info,
                                 p_df_bond_cpn=df_bond_cpn) + get_pv_bond(bond_code, ytm, t_date,
                                                                          p_df_bond_info=df_bond_info,
                                                                          p_df_bond_cpn=df_bond_cpn)) / 0.0001

            ytm = ytm - pv_diff / pv01

    # CP인 경우 cd_cp_spread를 가산 한다.
    ytm = ytm + cd_cp_spread if "CP" in rate_id else ytm

    return ytm

def calculate_ytm(bond_code, ytm, t_date, rate_id, cal_type="MktConv"):
    """
    채권 YTM 추정
    :param bond_code:
    :param ytm:
    :param t_date:
    :return:
    """

    # cd_cp_spread = market_data.get_cp_cd_spread(t_date) #20240508

    # 뉴턴법 해찾기
    while True:

        pv_diff = get_pv_diff(bond_code, ytm, t_date, cal_type=cal_type)
        if abs(pv_diff) < 0.000001:
            break
        else:
            pv01 = (pv_diff - get_pv_diff(bond_code, ytm - 0.0001, t_date, cal_type=cal_type)) / 0.0001
            ytm = ytm - pv_diff / pv01

    # CP인 경우 cd_cp_spread를 가산 한다.
    ytm = ytm # + cd_cp_spread if "CP" in rate_id else ytm

    return ytm


def set_fixing_rate(swap_sch, cls_swap_curve, t_date, ccy="USD"):

    # 평가일 생성
    date_cls = easily_used.get_date_cls("KRW")
    close_date = date_cls.day_add(pd.to_datetime(cls_swap_curve.close_date), (-1)*cls_swap_curve.day_add, flag=0)
    close_date = close_date.strftime('%Y%m%d')

    if (swap_sch["rate_id"] != "FIXED") & (swap_sch["ccy"] == "EUR" or swap_sch["ccy"] == "USD" or swap_sch["fixing_date"] > close_date):

        if swap_sch["end_date"] <= t_date:
            fixing_rate = swap_sch["fixing_rate"]

        elif (swap_sch["start_date"] < t_date) & (swap_sch["end_date"] > t_date):

            # schedule에 sofr_compund으로 산출한 rate_0 와 선도금리 rate_1 를 기반으로 fixing_rate 산출
            # t_date: 평가 시점 일자
            # cls_swap_curve.close_date: curve 기준 일자, (* Theta 연산 하는 경우 T+1 이 된 상태라, t_date와 차이가 있을 수 있다.)
            dcb = swap_sch["day_cnt_basis"]

            # 결정된 OIS 금리 구간 Compound Rate
            rate_0 = market_data.get_sofr_compound(swap_sch["start_date"], t_date, day_add=cls_swap_curve.day_add)

            # 미결정된 금리 구간 SWAP 커브를 통한 선도금리 반환
            rate_1 = cls_swap_curve.get_flt_rate(t_date, swap_sch["end_date"], dcb=dcb)

            cvg_0 = FicNumericPack().getcvg(swap_sch["start_date"], t_date, dcb=dcb)
            cvg_1 = FicNumericPack().getcvg(t_date, swap_sch["end_date"], dcb=dcb)

            # Fixing 금리 산출
            fixing_rate = ((1 + rate_0 * cvg_0) * (1 + rate_1 * cvg_1) - 1) / FicNumericPack().getcvg(swap_sch["start_date"], swap_sch["end_date"], dcb=dcb)

        elif swap_sch["rate_id"] == "KRWCD3M":

            date_cls = easily_used.get_date_cls("KRW")
            end_date = date_cls.day_add(pd.to_datetime(swap_sch["start_date"]), 91, flag=0)

            fixing_rate = cls_swap_curve.get_flt_rate(swap_sch["start_date"], end_date,
                                                      dcb=swap_sch["day_cnt_basis"])
        else:
            fixing_rate = cls_swap_curve.get_flt_rate(swap_sch["start_date"], swap_sch["end_date"], dcb=swap_sch["day_cnt_basis"])

    else:
        fixing_rate = swap_sch["fixing_rate"]

    return fixing_rate

def get_irs_pv(cls_swap_curve, list_asset_code, df_swap_sch, t_date, day_add=0):
    """
    상품에 맞는 커브와 asset_code를 바탕으로 각 스케줄별 현금흐름의 PV값을 산출한다.
    """

    df_swap_sch_smp = df_swap_sch[df_swap_sch["asset_code"].isin(list_asset_code)].reset_index(drop=True).copy()
    df_swap_sch_smp["fixing_rate"] = df_swap_sch_smp.apply(lambda x: set_fixing_rate(x, cls_swap_curve, t_date), axis=1,
                                                           result_type="expand")

    # un-fixing rate 추정 & pay_amt 추정 (향후 병렬 연산으로 속도 개선 필요~, 24.04.01)
    for i, rows in df_swap_sch_smp.iterrows():

        if (rows["rate_id"] != "FIXED") & (rows["ccy"] == "USD" or rows["fixing_date"] > t_date):

            cvg = FicNumericPack().getcvg(pd.to_datetime(rows["start_date"]), pd.to_datetime(rows["end_date"]),
                                          dcb=rows["day_cnt_basis"])
            df_swap_sch_smp.loc[i, "pay_amt"] = (df_swap_sch_smp.loc[i, "fixing_rate"] + df_swap_sch_smp.loc[
                i, "add_margin"]) * df_swap_sch_smp.loc[i, "notional"] * cvg

    # dcf 연산
    df_swap_sch_smp["dcf"] = pd.to_datetime(df_swap_sch_smp["pay_date"]).apply(lambda x: cls_swap_curve.get_dcf(x))
    df_swap_sch_smp["pv"] = df_swap_sch_smp["pay_rec"] * df_swap_sch_smp["pay_amt"] * df_swap_sch_smp["dcf"]

    return df_swap_sch_smp


def get_crs_pv(cls_swap_curve_crs, cls_swap_curve_irs_ccy_0, cls_swap_curve_irs_ccy_1, list_asset_code, df_swap_sch, t_date, ccy_0="KRW", ccy_1="USD"):
    """
    상품에 맞는 커브와 asset_code를 바탕으로 각 스케줄별 현금흐름의 PV값을 산출한다.
    """

    df_swap_sch_smp = df_swap_sch[df_swap_sch["asset_code"].isin(list_asset_code)].reset_index(drop=True).copy()

    # un-fixing rate 추정 & pay_amt 추정
    for i, rows in df_swap_sch_smp.iterrows():

        # 각 현금흐름 통화에 맞는 커브 적용
        if rows["ccy"] == ccy_0:
            df_swap_sch_smp.loc[i, "dcf"] = cls_swap_curve_irs_ccy_0.get_dcf(pd.to_datetime(rows["pay_date"]))
            df_swap_sch_smp.loc[i, "fixing_rate"] = set_fixing_rate(rows, cls_swap_curve_irs_ccy_0, t_date, rows["ccy"])
        elif rows["ccy"] == ccy_1:
            df_swap_sch_smp.loc[i, "dcf"] = cls_swap_curve_crs.get_dcf(pd.to_datetime(rows["pay_date"]))
            df_swap_sch_smp.loc[i, "fixing_rate"] = set_fixing_rate(rows, cls_swap_curve_irs_ccy_1, t_date, rows["ccy"])

        cvg = FicNumericPack().getcvg(pd.to_datetime(rows["start_date"]), pd.to_datetime(rows["end_date"]),
                                      dcb=rows["day_cnt_basis"])
        df_swap_sch_smp.loc[i, "pay_amt"] = (df_swap_sch_smp.loc[i, "fixing_rate"] + df_swap_sch_smp.loc[
            i, "add_margin"]) * df_swap_sch_smp.loc[i, "notional"] * cvg

    df_swap_sch_smp["pv"] = df_swap_sch_smp["pay_rec"] * df_swap_sch_smp["pay_amt"] * df_swap_sch_smp["dcf"]

    return df_swap_sch_smp


def get_fx_swap_pv(cls_swap_curve_crs, cls_swap_curve_irs, df_ccy_trade):
    df_res = df_ccy_trade.copy()  # 원본 DataFrame 변화 방지

    df_res["ccy_dcf"] = pd.to_datetime(df_res["valdate"]).apply(lambda x: cls_swap_curve_irs.get_dcf(x))
    df_res["ccy2_dcf"] = pd.to_datetime(df_res["valdate"]).apply(lambda x: cls_swap_curve_crs.get_dcf(x))

    df_res["ccy_amt_pv"] = df_res["ccy_amt"] * df_res["ccy_dcf"] * (-1)
    df_res["ccy2_amt_pv"] = df_res["notional"] * df_res["ccy2_dcf"]

    return df_res

def get_tsy_future(cls_swap_curve, df_fut_book, t_date, ccy="KRW"):

    df_res = df_fut_book.copy()

    if ccy == "KRW":

        for i, fut in df_res.iterrows():

            # basket 생성
            df_basket = easily_used.get_fut_basket(t_date, fut.bond_code)
            settle_date = pd.to_datetime(fut.mty_date)  # date_cls.day_add(pd.to_datetime(fut.mty_date),1,0)

            cpn_freq = 2
            cpn_num = int(fut.bondlen / (12 / cpn_freq))
            cpn_rate = fut.cpn_rate

            # basket 내 채권 ytm 평균값
            ytm = 0
            for j, bond in df_basket.iterrows():
                price = get_fut_price_by_curve(settle_date.strftime("%Y%m%d"), bond.bond_code, 10000, cls_swap_curve)
                ytm += calculate_ytm_by_price(bond.bond_code, price, settle_date.strftime("%Y%m%d"), 'FIXED')

            ytm = ytm / len(df_basket)

            arr_cpn = np.array(cpn_rate / cpn_freq)
            arr_dcf = np.array([(1 / (1 + ytm / cpn_freq)) ** x for x in range(1, 1 + cpn_num)])
            cpn_pv = (arr_cpn * arr_dcf).sum()
            notional_pv = arr_dcf[-1]
            pv = cpn_pv + notional_pv
            fut_price = pv
            fut_price = fut_price * fut.notional

            df_res.loc[i, "pv"] = fut_price

    elif ccy == "USD":

        for i, row in df_res.iterrows():

            price = get_ust_fut_price_by_curve(row.fnd, row.ctd_cpn, row.ccy, row.ctd_mty_date, 100, cls_swap_curve)

            df_res.loc[i, "pv"] = price / row.ctd_cf * row.notional / 100

    return df_res

def get_funding_book_pv(cls_swap_curve, df_funding_book, ccy="KRW"):
    """
    KRW
     . 20240214 로 조회
     . otc_pl 내 가상채권 평가값 Theta 값은  - 2억 4139만
     . funding_book_pv 를 통한 Theta 값은  - 2억 2665만
     . 약 1,500만 오차 발생
       - 개별 종목 오차 중 10만원 이상인 건은 소수
       - 즉, 몇 종목의 오차가 전체 오차를 설명함
       - 중도상환 등 이벤트에 따른 오차로 예상됨

   USD
     . 20240214 로 조회
     . otc_pl 내 가상채권 평가값 Theta 값은 - 53,568 $
     . funding_book_pv 를 통한 Theta 값은 + 59,720 $
       이슈
        1) 리스크팀 로직 이슈인 것으로 보이는데.. 하루 치에 대한 SOFR_COMPOUND 데이터가 0으로 나오는 것으로 보임.
        2) 중도상환 등 이벤트에 따른 오차

        전체 오차에서 2)가 차지하는 비중이 가장 크다.
        1), 2)가 해결되면 위의 오차는 거의 없어질 것으로 확인됨.


    => 향후 개선 필요

    """
    def set_dcf(pay_date, add_margin, adj_sprd, asset_code):

        spot_rate = cls_swap_curve.get_flt_rate(close_date, pay_date)
        cvg = FicNumericPack().getcvg(close_date, pay_date)
        dcf = np.exp((-1) * (spot_rate + add_margin + adj_sprd) * cvg)

        # 만기
        if cvg == 0:
            dcf = 1

        return dcf

    def set_adj_sprd(rows):

        # 각 상품별로 필요한 sprd를 생성해 준다.

        # LIBOR, SOFR, CD 등
        query = f'''
           select PRVS_INDT_MNRT_CODE from TBSIMO201M00
           where 1=1
           and INDV_ISCD = '{rows["asset_code"]}'
       '''
        cpn_type = read_sql(query, server.conn)["PRVS_INDT_MNRT_CODE"].values[0]

        if cpn_type in ["VUS0003M", "LIBORUSD"]:
            adj_sprd = 0.0026161

        # ELB 는 fixing 당시의 spot_rate와의 차이를 sprd로 정의한다.
        elif "ELB" in rows["asset_name"]:

            if ccy == "KRW":
                build_curve_id = "KRW_SWAP_CD3M"
            elif ccy == "USD":
                build_curve_id = "USD_SWAP_SOFR"
            else:
                raise

            cls_swap_curve_tmp = server.api.get_curve(build_curve_id, close_date=rows["fixing_date"], day_add=0)

            spot_rate = cls_swap_curve_tmp.get_flt_rate(rows["fixing_date"], rows["pay_date"])
            adj_sprd = rows["fixing_rate"] - spot_rate

        else:
            adj_sprd = 0

        return adj_sprd

    def set_fixing_rate_(rows):

        # LIBOR, SOFR, CD 등
        query = f'''
           select PRVS_INDT_MNRT_CODE from TBSIMO201M00@GDW
           where 1=1
           and INDV_ISCD = '{rows["asset_code"]}'
       '''
        cpn_type = read_sql(query, server.conn)["PRVS_INDT_MNRT_CODE"].values[0]

        # 1. 과거 LIBOR 방식인 종목 , fixing_date ~ 현시점 구간의 sofr_rate 산출
        if cpn_type in ["VUS0003M", "LIBORUSD"]:
            fixing_rate = market_data.get_sofr_compound(rows["fixing_date"], close_date)
        # 2. 이외
        else:
            fixing_rate = rows["fixing_rate"]

        return fixing_rate

    # 기준일자 정의
    close_date = cls_swap_curve.close_date

    # 1. fixing_rate 정의
    df_funding_book["fixing_rate"] = df_funding_book.apply(set_fixing_rate_, axis=1)

    # 2. adj_sprd 정의
    df_funding_book["adj_sprd"] = df_funding_book.apply(set_adj_sprd, axis=1)

    # KRW 가상채권 pv 생성
    if ccy == "KRW":

        # 2. cpn 산정구간 정의
        df_funding_book["cvg"] = \
            list(
                map(lambda start_date, end_date:
                    FicNumericPack().getcvg(pd.to_datetime(start_date), pd.to_datetime(end_date),
                                            1 if ccy == "KRW" else 3)
                    , df_funding_book["start_date"].to_list()
                    , df_funding_book["end_date"].to_list()
                    )
            )

        df_funding_book["coupon"] = df_funding_book["funding_amt"] * (
                df_funding_book["fixing_rate"] + df_funding_book["add_margin"]) * df_funding_book["cvg"]

        df_funding_book["fv"] = df_funding_book["funding_amt"] + df_funding_book["coupon"]

        df_funding_book["dcf"] = list(
            map(lambda pay_date, add_margin, adj_sprd, asset_code: set_dcf(pay_date, add_margin, adj_sprd, asset_code),
                df_funding_book["pay_date"],
                df_funding_book["add_margin"], df_funding_book["adj_sprd"], df_funding_book["asset_code"]))

        df_funding_book["pv"] = df_funding_book["fv"] * df_funding_book["dcf"]

    # 3. USD 가상채권 pv 생성
    elif ccy == "USD":

        # 3-1. accrued 구간 정의
        df_funding_book["acc_cvg"] = \
            list(
                map(lambda start_date, end_date:
                    FicNumericPack().getcvg(pd.to_datetime(start_date), pd.to_datetime(end_date),
                                            1 if ccy == "KRW" else 3)
                    , df_funding_book["start_date"].to_list()
                    , [close_date] * len(df_funding_book)
                    )
            )

        # 3-2. acc_cpn 정의(경과이자)
        df_funding_book["acc_cpn"] = df_funding_book["funding_amt"] * (
                    df_funding_book["fixing_rate"] + df_funding_book["add_margin"] + df_funding_book["adj_sprd"]) * \
                                     df_funding_book["acc_cvg"]

        df_funding_book["dcf"] = list(
            map(lambda pay_date, add_margin, adj_sprd, asset_code: set_dcf(pay_date, add_margin, adj_sprd, asset_code),
                df_funding_book["pay_date"],
                df_funding_book["add_margin"], df_funding_book["adj_sprd"], df_funding_book["asset_code"]))

        df_funding_book["pv"] = (df_funding_book["funding_amt"] + df_funding_book["acc_cpn"]) * df_funding_book["dcf"]

    else:
        raise

    return df_funding_book

def get_cp_funding_pv(cls_swap_curve, df_cp_funding):

    q_ = []
    for _, rows in df_cp_funding.iterrows():

        bond_code = rows["bond_code"]
        dcf = cls_swap_curve.get_dcf(rows["mty_date"])
        pv = rows["notional"] * dcf
        q_.append(pd.DataFrame([[bond_code, pv]]))

    df_res = pd.concat(q_)

    return df_res

def get_longterm_rp_pv(cls_swap_curve, df_longterm_rp):

    q_ = []
    for _, rows in df_longterm_rp.iterrows():

        bond_code = rows["asset_code"]
        int = (pd.to_datetime(rows["mtrt_date"]) - pd.to_datetime(rows["byov_date"])).days / 365 * (rows["stpl_intrt"] + rows["itgt_inrt"]) / 100
        dcf = cls_swap_curve.get_dcf(rows["mtrt_date"])
        pv = rows["remn_amt"] * (1+int) * dcf
        q_.append(pd.DataFrame([[bond_code, pv]]))

    df_res = pd.concat(q_)

    return df_res
def get_ytm_chg(bond_code, t_date, day_add=1, df_bond_info=None, cls_bm_curve=None):

    date_cls = easily_used.get_date_cls("KRW")
    cls_bm_curve = BmCurve(t_date) if cls_bm_curve is None else cls_bm_curve

    target_date = date_cls.day_add(pd.to_datetime(t_date), day_add, flag=1).strftime("%Y%m%d")

    df_bond_info = easily_used.get_bond_info(target_date, True) if df_bond_info is None else df_bond_info
    rows = df_bond_info.loc[df_bond_info["bond_code"] == bond_code].iloc[-1]

    # 잔존만기 연산(1. 당일(T), 2. 익일(T+1))
    remain_mty = FicNumericPack().getcvg(pd.to_datetime(t_date), pd.to_datetime(rows["mty_date"]))
    remain_mty = remain_mty * 12  # 월 환산

    remain_mty_add = FicNumericPack().getcvg(pd.to_datetime(target_date), pd.to_datetime(rows["mty_date"]))
    remain_mty_add = remain_mty_add * 12  # 월 환산

    df_curve = cls_bm_curve.get_bm_curve(bond_code, rows["bond_ccy"])

    # 만기일 변화에 따른 ytm_chg
    ytm_chg = get_ytm_sector_curve(remain_mty_add, df_curve) - get_ytm_sector_curve(remain_mty, df_curve)

    return ytm_chg


def get_ytm_by_curve_and_sche(settle_date, bond_cpn, dcf_curve, freq) -> float:
    '''
    :param settle_date: datetime
    bond_cpn: BondCpnDataFrame
    '''
    pv = 0
    for i, row in bond_cpn.iterrows():
        if row.pay_date > pd.to_datetime(settle_date):
            pv += (row.fixing_rate + row.add_margin) * row.cpncvg * dcf_curve.get_dcf(row.pay_date)
    pv += dcf_curve.get_dcf(row.pay_date)
    return pv


def get_price_by_ytm(settle_date, bond_cpn, freq, ytm):
    date_cls = easily_used.get_date_cls('KRW')
    if len(bond_cpn) == 0:
        return 0

    tau = (bond_cpn.iloc[0].pay_date - pd.to_datetime(settle_date)) / (
            bond_cpn.iloc[0].pay_date - date_cls.month_add(bond_cpn.iloc[0].pay_date, -12/freq, 0))
    short_term_discount = 1 / (1 + ytm * tau / freq)

    comp = -1
    cash_pv_amt = 0
    for i, row in bond_cpn.iterrows():
        comp += 1
        cash_pv_amt += (row.fixing_rate + row.add_margin) * row.cpncvg / (1 + ytm / freq) ** comp
    cash_pv_amt += 1 / (1 + ytm / freq) ** comp

    return cash_pv_amt * short_term_discount


def ytm_by_price(settle_date, bond_cpn, freq, price):
    '''
    :param settle_data:
    :param bond_cpn: BondCpnDataFrame
    :param price: face amount is 1
    :return:
    '''
    eps = 0.1 ** 10

    if len(bond_cpn) == 0:
        return 0
    ytm = bond_cpn.fixing_rate.values[-1]

    pv = get_price_by_ytm(settle_date, bond_cpn, freq, ytm)

    while abs(price - pv) > eps:
        delta = get_price_by_ytm(settle_date, bond_cpn, freq, ytm + 0.0001) - pv
        ytm = ytm + (price - pv) / delta / 10000
        pv = get_price_by_ytm(settle_date, bond_cpn, freq, ytm)

    return ytm


def par_bond_ytm(settle_date, bond_cpn, dcf_curve):
    ytm = 0
    freq = 2
    bond_cpn.fixing_rate = ytm

    price = get_ytm_by_curve_and_sche(settle_date, bond_cpn, dcf_curve, 2)
    pv = get_price_by_ytm(settle_date, bond_cpn, freq, ytm)

    delta = get_price_by_ytm(settle_date, bond_cpn, freq, ytm + 0.0001) - pv
    ytm = ytm + 0.0001 * (price - pv) / delta

    return ytm

def hypo_bond_schedule(issue_date, mty_date):
    ccy = 'KRW'
    date_cls = easily_used.get_date_cls('KRW')

    df_cpn_date = MDateHandler().get_bond_cpn_date_2(
        date_cls,
        pd.to_datetime(issue_date),
        pd.to_datetime(mty_date),
        2,
        3,
        6,
        0,
        0, 0, 0,
        1,
        0
    )

    df_cpn_date.rename(
        columns={
            'cpnfixdate': 'fixing_date',
            'cpnstartdate': 'start_date',
            'cpnenddate': 'end_date',
            'cpndate': 'pay_date'
        }, inplace=True)

    df_cpn_date.loc[:, 'bond_code'] = 'none'
    df_cpn_date.loc[:, 'rate_id'] = 'fixed'
    df_cpn_date.loc[:, 'day_cnt_basis'] = 5
    df_cpn_date.loc[:, 'mult_margin'] = 1
    df_cpn_date.loc[:, 'add_margin'] = 0
    df_cpn_date.loc[:, 'fixing_rate'] = 0
    arr = np.array([FicNumericPack().getinterval(pd.to_datetime(issue_date), x) for x in df_cpn_date['pay_date']])
    df_cpn_date.loc[:, 'pay_len'] = arr
    df_cpn_date.loc[:, 'cpn_freq'] = 2

    return BondCpnDataFrame(df_cpn_date)