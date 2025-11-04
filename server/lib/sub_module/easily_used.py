import pandas as pd
import server
from server.db.query_pkg.fic_numeric_pack import FicNumericPack
from server.lib.sub_module import DateHandler, MDateHandler
import inspect
from datetime import timedelta
import pickle
from server.db.ficc_sql import read_sql, execute, executemany
from server.lib.sub_module.types import BondCpnDataFrame
from datetime import datetime, date
import numpy as np
import re
import cx_Oracle
import config
import socket
from typing import List
import bisect
import xlwings as xw


"""
자주 사용 및 가공되는 쿼리들을 모아 놓은 공간
"""


def request_query(sql_str):
    query = sql_str
    df = read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

    return df

def get_repo_book(t_date, ccy="ALL"):

    query = f'''
    select * from fic_bond_book
    where 1=1
    and tdate = '{t_date}'
    and fund_code in (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)
    and ccy = (case '{ccy}' when 'ALL' then ccy else '{ccy}' end)
    and bond_code in (
        select bond_code from fic_bond_info
        where 1=1
        and asset_type = 11
    )
    '''

    df = read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

    return df

def get_bond_book(t_date, is_only_ficc=True, ccy="ALL", asset_type=0):
    func_nm = inspect.currentframe().f_code.co_name
    output_id = func_nm + "," + str(t_date) + "," + str(is_only_ficc) + "," + str(ccy) + "," + str(asset_type)

    if server.redis_client.get(output_id) is None:

        if is_only_ficc:

            query = f'''
            select * from fic_bond_book
            where 1=1
            and tdate = '{t_date}'
            and fund_code in (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)
            and notional <> 0
            and ccy = (case '{ccy}' when 'ALL' then ccy else '{ccy}' end)
            and bond_code in (
                select bond_code from fic_bond_info
                where 1=1
                -- and issue_date <= '{t_date}'  -- 선매출 채권인 경우가 있음
                and mty_date > '{t_date}'
                and asset_type = (case {asset_type} when 0 then asset_type else {asset_type} end)
            )
            '''
        else:

            query = f'''
            select * from fic_bond_book
            where 1=1
            and tdate = '{t_date}'
            and notional <> 0
            and ccy = (case '{ccy}' when 'ALL' then ccy else '{ccy}' end)
            and bond_code in (
                select bond_code from fic_bond_info
                where 1=1
                -- and issue_date <= '{t_date}'  -- 선매출 채권인 경우가 있음
                and mty_date > '{t_date}'
                and asset_type = (case {asset_type} when 0 then asset_type else {asset_type} end)
            )
            '''

        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=600))
    else:
        df = pickle.loads(server.redis_client.get(output_id))

    return df


def get_bond_info(t_date, is_only_ficc=True):
    func_nm = inspect.currentframe().f_code.co_name
    output_id = func_nm + "," + str(t_date) + "," + str(is_only_ficc)

    cache = server.redis_client.get(output_id)
    if cache is None:

        if is_only_ficc:

            query = f'''
            select * from FIC_BOND_INFO
            where 1=1
            and bond_code in (
                select bond_code from fic_bond_book where tdate = '{t_date}' and notional <> 0 and fund_code in (select fund_code from fic_fund_code where dep_type = 352)
            )
            and mty_date >= '{t_date}'
            '''
        else:
            query = f'''
            select * from FIC_BOND_INFO
            where 1=1
            and mty_date >= '{t_date}'
            -- and issue_date <= '{t_date}'  -- 선매출 채권인 경우가 있음
            '''

        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=1800))

    else:
        df = pickle.loads(cache)

    return df

def get_bond_info_sub(t_date):
    def get_serial_num(bond_nm):
        pattern = r'(\d+-\d+)'
        res = ''

        match = re.search(pattern, bond_nm)
        if match:
            res = match.group()

        return res

    func_nm = inspect.currentframe().f_code.co_name
    output_id = func_nm + "," + str(t_date)

    cache = server.redis_client.get(output_id)
    if cache is None:

        query = f'''
        select bond_code
               , utl_raw.cast_to_raw(bond_name) as bond_name
               , utl_raw.cast_to_raw(issuer_name) as issuer_name
               , bond_ccy
               , issue_date
               , mty_date
               , bond_sector
               , cpn_rate
               , add_margin
               , utl_raw.cast_to_raw(bond_sector_name) as bond_sector_name
               , credit_grade
               , asset_type
               , abs_type
               , issue_type
               , rate_id
               , seniority
               , term_opt_type
               , equity_opt_type
               from fic_bond_info
        where 1=1
        and mty_date > '{t_date}'
        -- and bond_ccy = 'KRW'
        '''
        df = pd.read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        df["bond_name"] = df["bond_name"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
        df["issuer_name"] = df["issuer_name"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
        df["bond_sector_name"] = df["bond_sector_name"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)

        df["issuer_name"] = df["issuer_name"].apply(lambda x: x.replace('(주)', ''))
        df["issuer_name"] = df["issuer_name"].apply(lambda x: x.replace('(재)', ''))
        df["issuer_name"] = df["issuer_name"].apply(lambda x: x.replace('(유)', ''))
        df["issuer_name"] = df["issuer_name"].apply(lambda x: x.replace('유한회사', ''))
        df["issuer_name"] = df["issuer_name"].apply(lambda x: x.replace('주식회사', ''))

        df["serial_num"] = df["bond_name"].apply(lambda x: get_serial_num(x))

        server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=300))

    else:
        df = pickle.loads(cache)

    return df

def get_bond_curve_info():
    query = f'''
    select * from mmkt_bond_curve_new
    '''
    df = read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

    return df


def get_bond_cpn_from_db(bond_code, t_date):
    func_nm = inspect.currentframe().f_code.co_name
    output_id = func_nm + "," + str(bond_code) + "," + str(t_date)

    if server.redis_client.get(output_id) is None:
        query = f'''
        select * from fic_bond_cpn
        where 1=1
        and bond_code = '{bond_code}'
        and pay_date > '{t_date}'
        order by pay_date
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        if len(df) == 0:
            df = get_bond_cpn_by_info(bond_code, t_date)

        server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=3000))
    else:
        df = pickle.loads(server.redis_client.get(output_id))

    return df


def get_bond_cpn_all(t_date):
    func_nm = inspect.currentframe().f_code.co_name
    output_id = func_nm + "," + str(t_date)

    if server.redis_client.get(output_id) is None:
        query = f'''
        select * from fic_bond_cpn
        where 1=1
        and pay_date > '{t_date}'
        and bond_code in (
                select bond_code from fic_bond_book where tdate = '{t_date}' and notional <> 0 and fund_code in (select fund_code from fic_fund_code where dep_type = 352)
            )
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=1800))

    else:
        df = pickle.loads(server.redis_client.get(output_id))

    return df


def get_bond_cpn_by_info(bond_code, t_date):
    df_cpn_date = get_bond_cpn_schedule(bond_code, t_date)

    df_cpn_date.loc[:, 'fixing_date'] = df_cpn_date.loc[:, 'fixing_date'].apply(lambda x: x.strftime("%Y%m%d"))
    df_cpn_date.loc[:, 'start_date'] = df_cpn_date.loc[:, 'start_date'].apply(lambda x: x.strftime("%Y%m%d"))
    df_cpn_date.loc[:, 'end_date'] = df_cpn_date.loc[:, 'end_date'].apply(lambda x: x.strftime("%Y%m%d"))
    df_cpn_date.loc[:, 'pay_date'] = df_cpn_date.loc[:, 'pay_date'].apply(lambda x: x.strftime("%Y%m%d"))

    return df_cpn_date


def get_daily_mmkt_rate(t_date):
    func_nm = inspect.currentframe().f_code.co_name
    output_id = func_nm + "," + str(t_date)

    if server.redis_client.get(output_id) is None:

        query = f'''
        select * from mmkt_rate
        where 1=1
        and tdate = '{t_date}'
        '''
        df_0 = read_sql(query, server.conn)

        query = f'''
        select * from mmkt_rate_self
        where 1=1
        and tdate = '{t_date}'
        and ccy = 'USD'
        '''
        df_1 = read_sql(query, server.conn)

        df = pd.concat([df_0, df_1])

        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df["tenor_len"] = df["tenor_name"].apply(
            lambda x: FicNumericPack().get_tenor_len(x) if ("M" in x) or ("Y" in x) else x)
    else:
        df = pickle.loads(server.redis_client.get(output_id))

    server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=1800))

    return df


def get_fic_curve_vrate_new(t_date):
    func_nm = inspect.currentframe().f_code.co_name
    output_id = func_nm + "," + str(t_date)

    if server.redis_client.get(output_id) is None:

        query = f'''
        select * from fic_curve_vrate_new
        where 1=1
        and tdate = '{t_date}'
        '''
        df = read_sql(query, server.conn)

        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df["tenor_len"] = df["tenornm"].apply(
            lambda x: FicNumericPack().get_tenor_len(x) if ("M" in x) or ("Y" in x) else x)
        server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=1800))
    else:
        df = pickle.loads(server.redis_client.get(output_id))

    return df


def get_bond_analytics(t_date):
    query = f'''
    select * from FIC_BOND_ANALYTICS
    where 1=1
    and tdate = {t_date}
    and fund_code in (
        select fund_code from fic_fund_code where dep_type = 352
    )
    '''
    df = read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

    return df

def get_bond_anal(t_date, bond_code=None, date_sign='='):

    """
    채권 통계 정보 추출

    :param t_date:
    :param bond_code:
    :param date_sign:
    :return:
    """

    if bond_code is None:
        query = f'''
        select * from FIC_BOND_ANALYTICS
        where 1=1
        and tdate {date_sign} '{t_date}'
        '''
        df = request_query(query)

    else:
        query = f'''
        select * from FIC_BOND_ANALYTICS
        where 1=1
        and tdate {date_sign} '{t_date}'
        and asset_code = '{bond_code}'
        '''
        df = request_query(query)

    return df


def get_bond_price(t_date, bond_code=None, date_sign='='):
    """
    채권 가격 정보 추출

    :param t_date:
    :param bond_code:
    :param date_sign:
    :return:
    """
    if bond_code is None:
        query = f'''
        select a.tdate 
                , a.code as bond_code
                , a.ytm
                , a.duration
               from if_bond_data a
        where 1=1
        and tdate {date_sign} '{t_date}'
        and datasource = 'KAP'
        '''
        df = request_query(query)
    else:
        query = f'''
        select a.tdate 
                , a.code as bond_code
                , a.ytm
                , a.duration
               from if_bond_data a
        where 1=1
        and tdate {date_sign} '{t_date}'
        and code = '{bond_code}'
        and datasource = 'KAP'
        '''
        df = request_query(query)

    return df

def get_assetholder(bond_code=None):
    """
    채권 신용보강 및 발행주체 정보
    :param bond_code:
    :return:
    """

    if bond_code is None:
        query = f'''
        select bond_code, asset_cd, utl_raw.cast_to_raw(asset_holder) as asset_holder, utl_raw.cast_to_raw(u_asset_type) as u_asset_type from fic_bond_issuer
        where 1=1
        '''
    else:
        query = f'''
        select bond_code, asset_cd, utl_raw.cast_to_raw(asset_holder) as asset_holder, utl_raw.cast_to_raw(u_asset_type) as u_asset_type from fic_bond_issuer
        where 1=1
        and bond_code = '{bond_code}'
        '''

    df = request_query(query)

    df["asset_holder"] = df["asset_holder"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    df["u_asset_type"] = df["u_asset_type"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)

    df["asset_holder"] = df["asset_holder"].apply(lambda x: x.replace('(주)', ''))
    df["asset_holder"] = df["asset_holder"].apply(lambda x: x.replace('(재)', ''))
    df["asset_holder"] = df["asset_holder"].apply(lambda x: x.replace('(유)', ''))
    df["asset_holder"] = df["asset_holder"].apply(lambda x: x.replace('유한회사', ''))
    df["asset_holder"] = df["asset_holder"].apply(lambda x: x.replace('주식회사', ''))
    df["asset_holder"] = df["asset_holder"].apply(lambda x: x.replace('서비스코리아', ''))

    return df

def get_last_fixing(bond_code):

    query = f'''
    select * from fic_bond_cpn
    where 1=1
    and bond_code = '{bond_code}'
    '''
    df = request_query(query)

    val = df['fixing_date'].max()

    return val

def get_bond_conv(t_date):
    query = f'''
    select
    a.bond_code as bond_code,
    a.issue_date as issuedate,
    a.mty_date as mtydate, 
    a.cpn_type as cpntype, 
    a.rate_id as cpnrateid, 
    a.cpn_rate as cpnrate,  
    a.cpn_freq as cpnfreq, 
    (case a.cpn_type when 2 then 1 else a.cpn_freq end) as yldfreq,
    a.roll_conv,
    a.reset_lag,
    nvl(a.mult_margin,1) as multmargin,
    nvl(a.add_margin,0) as addmargin,
    nvl(a.day_cnt_basis,5) as dcb,
    nvl(a.reset_lag, 0) as resetlag,
    nvl(a.fromend, 1) as fromend,
    nvl(a.longperiod, 1) as longperiod,
    nvl(a.eom, 1) as eom
    from fic_bond_info a
    where 1=1
    and a.mty_date > {t_date}
    '''
    df = read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
    df["fixed_freq"] = 12 / df["cpnfreq"]

    return df


def get_swap_trade(t_date, is_ficc_fund=True):
    func_nm = inspect.currentframe().f_code.co_name
    output_id = func_nm + "," + str(t_date) + "," + str(is_ficc_fund)

    if server.redis_client.get(output_id) is None:
        if is_ficc_fund:
            query = f'''
                select * from fic_swap_trade
                where 1=1
                and (trade_status = 1 or ( trade_status = 0 and trade_end_date > {t_date}))
                and MTY_DATE > {t_date}
                and TRADE_DATE <= {t_date}
                and fund_code in (
                    select fund_code from fic_fund_code
                    where 1=1
                    and dep_type = 352
                )
            '''
        else:
            query = f'''
            select * from fic_swap_trade
            where 1=1
            and (trade_status = 1 or ( trade_status = 0 and trade_end_date > {t_date}))
            and MTY_DATE > {t_date}
            and TRADE_DATE <= {t_date}
            '''

        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=1000))
    else:
        df = pickle.loads(server.redis_client.get(output_id))

    return df


def get_ccy_trade(t_date, trade_type='ALL', ccy="KRW", ccy2="USD"):
    query = f'''
    select * from fic_ccy_trade
    where 1=1
    and ccy = '{ccy}'
    and ccy2 = '{ccy2}'
    and tdate <= {t_date}
    and valdate > {t_date}
    and trade_type = 
    (
        case '{trade_type}' 
        when 'ALL' then trade_type
        else '{trade_type}' end
    )
    and fund_code in (
        select fund_code from fic_fund_code
        where 1=1
        and dep_type = 352
    )
    '''
    df = read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

    return df


def get_swap_sch(t_date, is_ficc_fund=True):
    func_nm = inspect.currentframe().f_code.co_name
    output_id = func_nm + "," + str(t_date) + "," + str(is_ficc_fund)

    if server.redis_client.get(output_id) is None:

        if is_ficc_fund:
            query = f'''
            select * from fic_swap_schedule
            where 1=1 
            and pay_date > {t_date}
            and fund_code in (
                select fund_code from fic_fund_code
                where 1=1
                and dep_type = 352
            )
            and asset_code in (
            select asset_code from fic_swap_trade
                where 1=1
                and (trade_status = 1 or ( trade_status = 0 and trade_end_date > {t_date}))
                and MTY_DATE > {t_date}
                and TRADE_DATE <= {t_date}
            )
            order by RATE_ID , pay_date
            '''
            df = read_sql(query, server.conn)
        else:

            query = f'''
            select * from fic_swap_schedule
            where 1=1 
            and pay_date > {t_date}
            and asset_code in (
            select asset_code from fic_swap_trade
                where 1=1
                and (trade_status = 1 or ( trade_status = 0 and trade_end_date > {t_date}))
                and MTY_DATE > {t_date}
                and TRADE_DATE <= {t_date}
            )
            order by RATE_ID , pay_date
            '''
            df = read_sql(query, server.conn)

        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=1800))

    else:
        df = pickle.loads(server.redis_client.get(output_id))

    return df


def get_funding_book(t_date):
    func_nm = inspect.currentframe().f_code.co_name
    output_id = func_nm + "," + str(t_date)

    if server.redis_client.get(output_id) is None:

        query = f'''
        select * from fic_funding_book
        where 1=1
        and funding_amt <> 0
        and pay_date >= '{t_date}'
        and tdate = '{t_date}'
        and fixing_date <= '{t_date}'
        and start_date <> end_date
        and fund_code in (
            select fund_code from fic_fund_code
            where 1=1
            and dep_type = 352
        )
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=1800))
    else:
        df = pickle.loads(server.redis_client.get(output_id))

    return df


def get_cp_funding(tdate):
    func_nm = inspect.currentframe().f_code.co_name
    output_id = func_nm

    if server.redis_client.get(output_id) is None:

        query = f'''
        select * from FIC_CP_FUNDING
        where '{tdate}' > ISSUE_DATE
          and '{tdate}' <= MTY_DATE
        '''

        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=1800))
    else:
        df = pickle.loads(server.redis_client.get(output_id))
    return df

def get_longterm_rp(tdate):
    func_nm = inspect.currentframe().f_code.co_name
    output_id = func_nm

    if server.redis_client.get(output_id) is None:

        query = f'''
        select
          A.*, 
          ROW_NUMBER() OVER (ORDER BY MTRT_DATE DESC) AS NUM,
          'RP998' AS FUND_CODE,
          'RP' || ROW_NUMBER() OVER (ORDER BY MTRT_DATE DESC) AS ASSET_CODE
        from fic_rp_customer A
        where tdate = '{tdate}'
          and crcd = 'USD'
          AND ISCD = 'RP8100001'
          AND MTRT_DATE > '{tdate}'
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=1800))
    else:
        df = pickle.loads(server.redis_client.get(output_id))

    return df

def get_kap_data(t_date, use_cash=True):
    func_nm = inspect.currentframe().f_code.co_name
    output_id = func_nm + "," + str(t_date)

    if (server.redis_client.get(output_id) is None) or (use_cash is False):

        query = f'''
        select * from IF_BOND_DATA
        where 1=1
        and tdate = '{t_date}'
        and datasource = 'KAP'
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

    else:
        df = pickle.loads(server.redis_client.get(output_id))

    server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=1000))

    return df


def get_date_cls(ccy, ccy2=None):
    func_nm = inspect.currentframe().f_code.co_name
    output_id = f"{func_nm},{ccy},{('' if ccy2 is None else ccy2)}"

    if server.redis_client.get(output_id) is None:

        ccy2 = ccy if ccy2 is None else ccy2

        c_date_handler = MDateHandler()
        c_date_handler.get_ccy_holiday(ccy, ccy2, ccy)
        holidays_ccy = c_date_handler.list_holidate

        list_holidays = holidays_ccy
        date_cls = DateHandler()
        date_cls.let_holiday(list_holidays)

        print(output_id, type(date_cls))
        server.redis_client.set(output_id, pickle.dumps(date_cls), timedelta(seconds=2000))

    else:
        date_cls = pickle.loads(server.redis_client.get(output_id))
#오류
    return date_cls


def insert_many(table_nm, df_data):
    list_ccy_scale = ["FIC_BOND_BOOK", "FIC_CASH_FLOW", "FIC_CCY_TRADE", "FIC_SWAP_BOOK", "FIC_CCY_BOOK",
                      "FIC_FUNDING_BOOK", "FIC_PL_ADJUST", "FIC_SWAP_VALUE"]

    df = df_data.copy()
    table_nm = table_nm.upper()
    values_str = "("
    for i in range(1, len(df.columns) + 1):
        values_str += ":" + str(i)
        if i != len(df.columns):
            values_str += ","
    values_str += ")"

    # table 칼럼별 data_type
    query = f'''
    select column_name, data_type
    from user_tab_columns
    where table_name = '{table_nm}'
    '''
    df_data_type = pd.read_sql(query, server.conn)
    df_data_type.columns = list(map(lambda x: x.lower(), df_data_type.columns))  # 칼럼명 소문자 변환

    # 형변환
    df.columns = list(map(lambda col_nm: col_nm.upper(), df.columns))
    for column_nm in df.columns.to_list():

        column_nm_upper = column_nm.upper()  # 대문자
        data_type = df_data_type.loc[df_data_type["column_name"] == column_nm_upper, "data_type"].values[0]
        if "CHAR" in data_type:
            df[column_nm] = df[column_nm].astype('str')
            df.loc[df[column_nm].isna(), column_nm] = ''
        elif "NUMBER" in data_type:
            df.loc[df[column_nm].isna(), column_nm] = 0.0
            df[column_nm] = df[column_nm].astype('float64')

    num_columns = df_data_type.loc[df_data_type["data_type"] == "NUMBER", "column_name"].to_list()

    if 'CCY' in list(df.columns) and table_nm in list_ccy_scale:
        df_data_krw = df[df["CCY"] == "KRW"].reset_index(drop=True).copy()
        df_data_etc = df[df["CCY"] != "KRW"].reset_index(drop=True).copy()

        arr_krw = []
        for col_nm in df_data_krw.columns:
            if col_nm in num_columns:
                arr_krw.append([round(val, 0) for val in df_data_krw[col_nm].to_list()])
            else:
                arr_krw.append(df_data_krw[col_nm].to_list())

        arr_etc = []
        for col_nm in df_data_etc.columns:
            if col_nm in num_columns:
                arr_etc.append([round(val, 2) for val in df_data_etc[col_nm].to_list()])
            else:
                arr_etc.append(df_data_etc[col_nm].to_list())

        arr_krw = np.array(arr_krw).T.tolist()
        arr_etc = np.array(arr_etc).T.tolist()

        arr_data = arr_krw.copy()
        arr_data.extend(arr_etc)
    else:
        arr_data = df.values.tolist()

    query = "INSERT INTO " + table_nm + str(tuple(df.columns)).replace("'", '') + " VALUES " + values_str
    executemany(query, arr_data)


def get_curve_issue(t_date):
    """
    발행사 커브가 존재하는 bond_code의 tenor별 ytm 데이터
    :param t_date:
    :return:
    """

    func_nm = inspect.currentframe().f_code.co_name
    output_id = func_nm + "," + t_date

    if server.redis_client.get(output_id) is None:

        query = f'''
                SELECT *
                FROM fic_check_code
                '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df_check_code = df.copy()

        query = f'''
                SELECT *
                FROM KRX_BOND_INFO
                '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df_krx_bond_info = df.copy()

        query = f'''
                SELECT *
                FROM RAS.KBP_IMR
                where 1=1
                and tdate = '{t_date}'
                '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df_KBP_IMR = df.copy()

        query = f'''
                        select * from FIC_BOND_INFO
                        where 1=1
                        and bond_code in (
                            select bond_code from fic_fund_code where dep_type = 352
                        )
                        and mty_date >= {t_date}
                        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df_bond_info = df.copy()

        df_merge = pd.merge(left=df_KBP_IMR, right=df_check_code, left_on="code", right_on="check_code")[
            ["tdate", "code", "vertex", "rate", "krx_code_new"]]
        df_merge = \
            pd.merge(left=df_merge, right=df_krx_bond_info, left_on="krx_code_new", right_on="isur_cd", how="inner")[
                ["tdate", "code", "vertex", "rate", "isu_cd"]]
        df_merge = pd.merge(left=df_merge, right=df_bond_info, left_on="isu_cd", right_on="bond_code", how="inner")[
            ["tdate", "code", "bond_ccy", "vertex", "rate", "bond_code"]]

        df_curve_issue = df_merge.drop_duplicates(["tdate", "code", "vertex", "bond_code"], keep="last")
        df_curve_issue["tenor_len"] = df_curve_issue["vertex"].apply(lambda x: int(x.split("M")[1]))
        df_curve_issue = df_curve_issue.rename(columns={"bond_ccy": "ccy"})
        df_curve_issue["rate"] = df_curve_issue["rate"] / 100
        df_curve_issue = df_curve_issue.drop_duplicates(["tdate", "code", "vertex", "bond_code"], keep="last")
    else:
        df_curve_issue = pickle.loads(server.redis_client.get(output_id))

    server.redis_client.set(output_id, pickle.dumps(df_curve_issue), timedelta(seconds=600))

    return df_curve_issue


def get_table_columns(table_nm):
    query = f''' select * from {table_nm} where rownum = 1 '''
    df = read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

    return list(df.columns)


def tenor_to_year(tenor):
    unit = tenor[-1].upper()
    number = float(tenor[:-1])
    if unit == "Y":
        grid = number
    elif unit == "M":
        grid = number / 12
    elif unit == "W":
        grid = number / 52
    elif unit == "D":
        grid = number / 365
    else:
        grid = 0

    return int(grid)


def tenor_to_month(tenor):
    unit = tenor[-1].upper()
    number = float(tenor[:-1])
    if unit == "Y":
        month = number * 12
    elif unit == "M":
        month = number
    elif unit == "W":
        month = number / 4
    elif unit == "D":
        month = number / 30
    else:
        month = 0

    return int(month)


def tenor_to_day(tenor):
    unit = tenor[-1].upper()
    number = float(tenor[:-1])
    if unit == "Y":
        days = number * 365
    elif unit == "M":
        days = number * 30
    elif unit == "W":
        days = number * 7
    elif unit == "D":
        days = number
    else:
        days = 0

    return int(days)


def get_df_clrd_dtrm_date(list_asset_code, t_date):
    # 1. 조기상환여부
    query = f'''
    select a.indv_iscd as asset_code, C.CLRD_YN AS EARLY_REDEEM
        from tbsimo201m00 a
        left outer join tbsimo201m00 b on a.hedg_iscd = b.indv_iscd
        left outer join tbsimo201m00 c on b.hedg_iscd = c.indv_iscd

        where a.indv_iscd in  {tuple(list_asset_code)}
    '''
    df = read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

    df_0 = df.copy()

    # 2. 결산일
    query = f'''
    select b.asset_code, a.clrd_dtrm_date from TBSIMO203D00 a, (
        select a.hedg_iscd , b.indv_iscd as asset_code
        from TBSIMO201M00 a, (
            select indv_iscd, hedg_iscd
            from TBSIMO201M00
            where indv_iscd in  {tuple(list_asset_code)}
            ) b
        where 1=1
        and a.indv_iscd = b.hedg_iscd

    ) b
    where 1=1
    and a.indv_iscd = b.hedg_iscd

    '''

    df = read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

    df_1 = df.copy()

    df_1 = df_1[df_1["clrd_dtrm_date"] > t_date]
    df_1 = df_1.sort_values(["asset_code", "clrd_dtrm_date"], ascending=True)
    df_1 = df_1.drop_duplicates("asset_code", keep="first").reset_index(drop=True)

    df = pd.merge(left=df_0, right=df_1, on="asset_code", how="left")

    return df


def get_bond_data(close_date, asset_type):
    func_nm = inspect.currentframe().f_code.co_name
    output_id = func_nm + "," + str(close_date) + "," + str(asset_type)

    cache = server.redis_client.get(output_id)
    if cache is None:
        df = request_query(
            f'''
            select b.*, i.RATE_ID, CURVE.CURVE_ID, frn.rate_id as alter_frn_rate_id
            from fic_bond_book b 
            left outer join fic_bond_info i on b.bond_code = i.bond_code
            LEFT OUTER JOIN MMKT_BOND_CURVE_NEW CURVE ON CURVE.CURVE_ID_KBP = i.BOND_SECTOR
            left outer join FIC_ALTERNATIVE_FRN_INFO frn on frn.bond_code = i.bond_code
            where b.tdate = '{close_date}'
              and b.notional <> 0 
              and i.asset_type = {asset_type}
              and b.fund_code in (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)
            '''
        )
        server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=1800))
    else:
        df = pickle.loads(cache)

    return df


def get_vbond_data(close_date):
    df = request_query(
        f'''
        SELECT 
          TDATE, 
          ASSET_CODE, 
          ASSET_NAME, 
          FUND_CODE, 
          BOOK.CCY, 
          FUNDING_AMT, 
          EVAL_PL, 
          FIXING_DATE, 
          START_DATE, 
          END_DATE, 
          PAY_DATE, 
          FIXING_RATE, 
          ADD_MARGIN, 
          R.MID AS SOFR,
          CASE BOOK.CCY WHEN 'KRW' THEN NVL(PRVS_INDT_MNRT_CODE, 'CD')
                   WHEN 'USD' THEN NVL(PRVS_INDT_MNRT_CODE, 'LIBORUSD') 
                   ELSE 'NULL' END AS INDEX_RATE
        FROM 
          FIC_FUNDING_BOOK BOOK
          LEFT OUTER JOIN tbsimo201m00 TB ON BOOK.ASSET_CODE = TB.INDV_ISCD 
          LEFT OUTER JOIN MMKT_RATE R ON R.RATE_ID = 'USDSOFRON' AND R.TDATE = BOOK.TDATE
        WHERE FUNDING_AMT <> 0 
          AND BOOK.TDATE = '{close_date}'
          AND START_DATE <= '{close_date}'
        '''
    )
    return df


def get_bond_cpn_schedule(bond_code, tdate):
    # get_bond_conv 함수 안에서 ccy 가져오도록 바꾸기
    ccy = 'KRW'
    cache = server.redis_client.get("bond_conv")
    if cache is None:
        a = get_bond_conv(tdate)
        server.redis_client.set("bond_conv", pickle.dumps(a), timedelta(seconds=1000))
    else:
        a = pickle.loads(cache)
    a = a[a.bond_code == bond_code]
    if len(a) == 0:
        return BondCpnDataFrame([])
    # CALL인 경우 만기가 변할 수 있음.

    date_cls = get_date_cls(ccy)
    df_cpn_date = MDateHandler().get_bond_cpn_date_2(
        date_cls,
        pd.to_datetime(a.issuedate.values[0]),
        pd.to_datetime(a.mtydate.values[0]),
        a.cpnfreq.values[0],
        a.roll_conv.values[0],
        a.dcb.values[0],
        a.reset_lag.values[0],
        0, 0, 0,
        a.fromend.values[0],
        a.longperiod.values[0]
    )

    df_cpn_date.rename(
        columns={
            'cpnfixdate': 'fixing_date',
            'cpnstartdate': 'start_date',
            'cpnenddate': 'end_date',
            'cpndate': 'pay_date'
        }, inplace=True)

    df_cpn_date.bond_code = a.bond_code.values[0]
    df_cpn_date.loc[:, 'bond_code'] = a.bond_code.values[0]
    df_cpn_date.loc[:, 'rate_id'] = a.cpnrateid.values[0]
    df_cpn_date.loc[:, 'day_cnt_basis'] = a.dcb.values[0]
    df_cpn_date.loc[:, 'mult_margin'] = a.multmargin.values[0]
    df_cpn_date.loc[:, 'add_margin'] = a.addmargin.values[0]
    df_cpn_date.loc[:, 'fixing_rate'] = a.cpnrate.values[0]

    arr = np.array([FicNumericPack().getinterval(pd.to_datetime(tdate), x) for x in df_cpn_date['pay_date']])
    df_cpn_date.loc[:, 'pay_len'] = arr

    return df_cpn_date


def get_fut_book(close_date, ccy="KRW"):
    if ccy == "KRW":
        df = request_query(
            f'''
        SELECT
            a.bond_code, a.fund_code, sum(a.eval_amt) as eval_amt, sum(a.notional) as notional, b.mty_date, b.cpn_rate, 
            (
                case substr(a.bond_code, 5, 2) 
                when '65' then 36 
                when '66' then 60 
                when '67' then 120 
                end
            ) as bondlen from fic_bond_book a 
    
        left outer join fic_bond_info b 
            on b.bond_code=a.bond_code          
    
        left outer join fic_fund_code c
            on c.fund_code=a.fund_code and c.dep_type = 352
    
        where         
            a.tdate='{close_date}' and a.notional<>0 and 
    
            c.fund_type = 
            (
                case -1
                    when -1 then c.fund_type
                    else -1
                end     
            ) and
    
            a.fund_code=
            (
                case 'ALL'
                when 'ALL' then a.fund_code 
                else 'ALL' 
                end
            ) and 
    
           a.bond_code like 
            (
                case -1 
                when 1 then 'KR4165%' 
                when 2 then 'KR4166%' 
                when 3 then 'KR4167%' 
                else 'KR416%' 
                end
            )                            
        group by a.bond_code, a.fund_code, b.mty_date, b.cpn_rate
        '''
        )
    elif ccy == "USD":
        df = request_query(
            f'''
              SELECT A.bond_code AS bond_code,
                   A.fund_code AS fund_code,
                   A.ccy AS ccy,
                   A.notional AS notional,
                   C.TRF_ID,
                   C.ULY_TICKER,
                   C.FND,
                   C.CTD_TICKER,
                   C.CTD_CF,
                   C.CTD_CPN/100 AS CTD_CPN,
                   C.CTD_MTY_DATE
            FROM   fic_bond_book A
            LEFT OUTER JOIN fic_bond_info B
                         ON B.bond_code = A.bond_code
            LEFT OUTER JOIN FIC_TSY_FUTURE_CTD_DATA C
                         ON B.BOND_SHORT_CODE = C.ULY_TICKER
            WHERE  B.asset_type =10
              AND  A.tdate = '{close_date}'
              AND  C.TDATE = '{close_date}'
              AND  A.ccy ='USD'
              AND  A.notional <> 0
              AND  A.FUND_CODE IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)
            '''
        )
    else:
        raise

    return df

def get_borrowing_cost(close_date):
    df = request_query(
        f'''
    SELECT MID AS YIELD, 1/365 AS LEN
    FROM MMKT_RATE
    WHERE TDATE = '{close_date}' AND RATE_ID = 'KRWCALLON'
    
    UNION
    
    SELECT MID AS YIELD, 0.25 AS LEN 
    FROM MMKT_RATE
    WHERE TDATE = '{close_date}' AND RATE_ID = 'KRWCD3M'
    
    UNION
    
    SELECT KAPDATA.YTM/100 AS YIELD, 1 AS LEN
    FROM RAS.KBP_STDBOND IDXBOND
    
        LEFT OUTER JOIN
           (SELECT *
            FROM IF_BOND_DATA
            WHERE TDATE = '{close_date}' AND DATASOURCE = 'KAP') KAPDATA
            ON KAPDATA.CODE = IDXBOND.CODE
    
    WHERE IDXBOND.VERTEX = 'M012' AND 
          IDXBOND.TDATE='{close_date}' AND 
          IDXBOND.CODE LIKE 'KR3%'
          
    ORDER BY LEN
    '''
    )
    return df


def get_kpsector(bond_code):
    df = request_query(
        f'''
    SELECT
    COUNT(*) as cnt
    from mmkt_bl_bond_info bond_info
    where
    BOND_CODE = '{bond_code}'
    '''
    )
    if len(df) == 0:
        sector = 'FINAA'
    else:
        df = request_query(
            f'''
        select nvl(sector, 'FINAA') AS sector
        
        from mmkt_bl_bond_info bond_info
        left outer join kp_sector_issuer sector_info on bond_info.issuer= sector_info.issuer
         
        where BOND_CODE = '{bond_code}'
        '''
        )
        if len(df) != 0:
            sector = df['sector'][0]
        else:
            sector = 'FINAA'
    return sector


def get_fut_basket(close_date, fut_code):
    df = request_query(
        f'''
    SELECT
        INFO.BOND_CODE,
        INFO.BOND_NAME,
        NVL(KAP_PRICE.DIRTYPRICE, 0) AS PRICE,
        NVL(KAP_PRICE.YTM, 0) AS YTM
    FROM
        FIC_BOND_INFO INFO
    
    LEFT OUTER JOIN IF_BOND_DATA KAP_PRICE
        ON INFO.BOND_CODE = KAP_PRICE.CODE
    
    WHERE
        INFO.BOND_SHORT_CODE IN
            (
                SELECT BOND_ISCD
                FROM TBSIMD160I00
                WHERE ISCD = 
                    (
                        SELECT BOND_SHORT_CODE
                        FROM FIC_BOND_INFO
                        WHERE BOND_CODE = '{fut_code}'
                    ) 
            ) AND
        KAP_PRICE.TDATE = '{close_date}' AND
        KAP_PRICE.DATASOURCE = 'KAP'
    
    ORDER BY
        INFO.MTY_DATE
    '''
    )
    return df


def get_swap_value(close_date):
    df = request_query(
        f'''
        select * from fic_swap_value
        where 1=1
        and tdate = '{close_date}'
        '''
    )
    return df


def complete_booking(close_date):
    today = datetime.today().strftime("%Y-%m-%d %H:%M:%S")

    query = f'''
    delete from CHECK_BOOKING
    where 1=1
    and tdate = '{close_date}'
    '''
    execute(query)

    query = f'''
    insert into CHECK_BOOKING
    values('{close_date}', '{today}')
    '''
    execute(query)


def curve_change_date(tdate, bool_next_date):
    '''

    :param tdate(string):
    :param next_date(boolean):
    :return: date
    '''
    tdate_date = datetime.strptime(tdate, "%Y%m%d").date()
    if tdate_date.month % 3 == 0:
        if tdate_date.day > 10:
            if tdate_date.month >= 12:
                next_month = 1
            else:
                next_month = tdate_date.month + 1
            tdate_date = date(tdate_date.year, next_month, 1)
        else:
            tdate_date = date(tdate_date.year, tdate_date.month - 1, 1)

    if bool_next_date == True:
        return datetime(tdate_date.year, tdate_date.month + (3 - tdate_date.month % 3), 10).strftime("%Y%m%d")
    else:
        if tdate_date.month <= 2:
            prev_month = 12
            prev_year = tdate_date.year -1
        else:
            prev_month = tdate_date.month - (tdate_date.month % 3)
            prev_year = tdate_date.year
        return datetime(prev_year, prev_month, 10).strftime("%Y%m%d")


def pre_issue_date(bond_code, minimum_date):
    '''

    :param bond_code: string
    :param minimum_date: fdate8
    :return:
    '''

    df = request_query(
        f'''
        SELECT MIN(TDATE) AS PRE_ISSUE_DATE
        FROM IF_BOND_DATA PRICE
        LEFT OUTER JOIN FIC_BOND_INFO I ON PRICE.CODE = I.BOND_CODE
        WHERE I.BOND_CODE = '{bond_code}'
          AND PRICE.DATASOURCE = 'KAP'
          AND PRICE.TDATE >= '{minimum_date}'
    '''
    )

    if len(df) == 0:
        return 0
    else:
        return df['pre_issue_date'].iloc[0]


def bb_loader_list():
    '''
    ------
    get ticker list
    this function get list of ticker for bloomberg data api requests.

    '''

    df = request_query(
        f'''
        select 
            y.curve_id_bb || x.tenor_name_bb || ' ' || y.contrib_bb || ' ' || y.adhoc_bb  as bbticker,
            x.ccy as ccy, x.ccy2 as ccy2, x.rate_type as ratetype, 
            x.curve_id as curveid, x.rate_id as rateid, x.tenor_name as tenornm , x.rel_rate_tenor_name as reltenornm, y.unit_bb as unit, y.contrib_bb as contrib ,nvl(y.cutoff,0) as cutoff
        from mmkt_curve_member x, mmkt_curve_contrib y
        where x.curve_id=y.curve_id
          and  y.use_flag_bb='Y' 
          and x.data_use_flag = 'Y' 
          AND x.curve_id <> 'USDTSYNY'
          AND x.curve_id <> 'USDASFRNY'
          AND x.curve_id in (select curve_id from MMKT_REQUEST_RESTRICTION where is_restriction = 'N')
        order by x.rate_type asc, x.curve_id asc, x.ccy asc, x.ccy2 asc, y.contrib_bb asc, x.rate_len asc
        '''
    )

    if len(df) == 0:
        return pd.DataFrame([])
    else:
        return df

def bb_loader_basic_list():
    '''
    ------
    get ticker list
    this function get list of ticker for bloomberg data api requests.

    '''

    df = request_query(
        f'''
        select x.ccy as ccy, x.ccy2 as ccy2, x.rate_type as ratetype, 
        x.curve_id as curveid, x.rate_id as rateid, x.tenor_name as tenornm , x.rel_rate_tenor_name as reltenornm, y.unit_bb as unit, y.contrib_bb as contrib ,
        y.curve_id_bb || x.tenor_name_bb || ' ' || y.contrib_bb || ' ' || y.adhoc_bb as bbticker, nvl(y.cutoff,0) as cutoff
        from 
        (select * from mmkt_curve_member where rate_type = 'CCYBASIC')  x, mmkt_curve_contrib y 
        where x.curve_id=y.curve_id and y.use_flag_bb='Y' and x.data_use_flag = 'Y' 
          AND x.curve_id in (select curve_id from MMKT_REQUEST_RESTRICTION where is_restriction = 'N') 
        order by x.rate_type asc, x.curve_id asc, x.ccy asc, x.ccy2 asc, y.contrib_bb asc, x.rate_len asc  
        '''
    )

    if len(df) == 0:
        return pd.DataFrame([])
    else:
        return df

def bb_loader_list_temp():
    '''
    ------
    get ticker list
    this function get list of ticker for bloomberg data api requests.

    '''

    df = request_query(
        f'''
        select 
            y.curve_id_bb || x.tenor_name_bb || ' ' || y.contrib_bb || ' ' || y.adhoc_bb  as bbticker,
            x.ccy as ccy, x.ccy2 as ccy2, x.rate_type as ratetype, 
            x.curve_id as curveid, x.rate_id as rateid, x.tenor_name as tenornm , x.rel_rate_tenor_name as reltenornm, y.unit_bb as unit, y.contrib_bb as contrib ,nvl(y.cutoff,0) as cutoff
        from mmkt_curve_member x, mmkt_curve_contrib y
        where x.curve_id=y.curve_id
          and  y.use_flag_bb='Y' 
          and x.data_use_flag = 'Y' 
          AND (x.curve_id = 'USDTSYNY' OR x.curve_id = 'USDASFRNY')
          AND x.curve_id in (select curve_id from MMKT_REQUEST_RESTRICTION where is_restriction = 'N')
        order by x.rate_type asc, x.curve_id asc, x.ccy asc, x.ccy2 asc, y.contrib_bb asc, x.rate_len asc
        '''
    )

    if len(df) == 0:
        return pd.DataFrame([])
    else:
        return df

def bb_equity_list():
    '''
    ------
    get ticker list
    this function get list of equity ticker for bloomberg data api requests.

    '''

    df = request_query(
        f'''
        SELECT UL_CODE || ' ' || EXCHANGE || ' ' || SECURITY_TYPE as bbticker, UL_NAME_ENG AS NAME, ID_ISIN
        FROM MMKT_EQUITY_LIST
        '''
    )

    if len(df) == 0:
        return pd.DataFrame([])
    else:
        return df

def bb_fx_opt_list():
    '''
    ------
    get ticker list
    this function get list of equity ticker for bloomberg data api requests.

    '''

    df = request_query(
        f'''
        select * from BB_ITEM_TICKERS
        where 1=1
        and CATEGORY = 'FX_OPT'
        '''
    )
    if len(df) == 0:
        return pd.DataFrame([])
    else:
        return df

def bb_tsy_fut_list():
    '''
    ------
    get ticker list
    this function get list of equity ticker for bloomberg data api requests.

    '''

    df = request_query(
        f'''
        select * from FIC_TSY_FUTURE_INFO
        '''
    )
    if len(df) == 0:
        return pd.DataFrame([])
    else:
        return df

def cds_list():
    '''
    ------
    get ticker list
    this function get list of equity ticker for bloomberg data api requests.

    '''

    df = request_query(
        f'''
        select * from FIC_CDS_INFO
        '''
    )
    if len(df) == 0:
        return pd.DataFrame([])
    else:
        return df

def bb_bond_list(tdate, cpn_type='FIXED', source='CBBT'):
    '''
    ------
    get ticker list
    this function get list of bond ticker for bloomberg data api requests.
    '''

    df = request_query(
        f'''
        select bond_code || '@' || '{source}' || ' Corp' as bbticker
        from   mmkt_bl_bond_info
        where  mty_date > '{tdate}'
          and  pricing_date <= '{tdate}'
          AND NVL(SERIES,'N') <> '144A' AND CPN_TYPE = (case '{cpn_type}' when 'ALL' then CPN_TYPE
                                                                          else '{cpn_type}'
                                                        end)
          AND CCY = 'USD'
        '''
    )

    if len(df) == 0:
        return pd.DataFrame([])
    else:
        return df

def bb_bond_list_is_empty(tdate, cpn_type='FIXED', source='CBBT'):
    '''
    ------
    get ticker list
    this function get list of bond ticker for bloomberg data api requests.
    '''

    df = request_query(
        f'''
        select bond_code || '@' || '{source}' || ' Corp' as bbticker
        from   mmkt_bl_bond_info i
        LEFT OUTER JOIN fic_bloomberg_data y ON i.bond_code = y.ticker and  y.tdate = '{tdate}'
        where  mty_date > '{tdate}'
          and  pricing_date <= '{tdate}'
          AND NVL(SERIES,'N') <> '144A' AND CPN_TYPE = (case '{cpn_type}' when 'ALL' then CPN_TYPE
                                                                          else '{cpn_type}'
                                                        end)
          AND CCY = 'USD'
          and y.value is null
        '''
    )

    if len(df) == 0:
        return pd.DataFrame([])
    else:
        return df

def bond_curve_list(tdate):
    '''
    -------
    this function get bond sector rates from mmkt_rate table and mmkt_ccy_curve table
    '''

    df = request_query(
        f'''
        SELECT M.TDATE,M.CCY,CCY2,M.RATE_TYPE,M.CURVE_ID,RATE_ID,TENOR_NAME,MID
        FROM
        (
        select * 
        from mmkt_ccy_curve
        where 
            (primary_flag = 'Y' or primary_flag = 'N') and 
            (use_flag = 'Y' or use_flag = 'Y') and
            (case 'KRW' when 'ALL' then 'KRW' else ccy end)='KRW' and
            (case 2 when 0 then 2 else curve_type end) = 2
         ) CURVE 
         LEFT OUTER JOIN (SELECT * FROM MMKT_RATE WHERE TDATE = '{tdate}') M ON CURVE.CURVE_ID = M.CURVE_ID
        '''
    )

    if len(df) == 0:
        return pd.DataFrame([])
    else:
        return df


def vrate_tenor(instrument='BOND_IRS', ccy='KRW'):
    '''

    :param instrument: str
    :param ccy: str
    :return: pd.DataFrame
    --------------
    get a standarized tenor to make vrate
    '''
    df = request_query(
        f'''
        SELECT *
        FROM FIC_DELTA_UNION_TENOR
        where INSTRUMENT = '{instrument}'
          and ccy = '{ccy}'
        '''
    )

    if len(df) == 0:
        return pd.DataFrame([])
    else:
        return df


def del_fic_curve_vrate_new(tdate, curve_id):
    query = \
        f'''
    DELETE FROM FIC_CURVE_VRATE_NEW
    WHERE  TDATE = '{tdate}'
      AND  CURVEID = '{curve_id}'
    '''
    execute(query)

def del_mmkt_equity(tdate):
    query = \
        f'''
    DELETE FROM MMKT_EQUITY
    WHERE  TRADE_DATE = '{tdate}'
    '''
    execute(query)

def del_fic_std_bond(tdate):
    query = \
        f'''
    DELETE FROM fic_std_bond
    WHERE  TDATE = '{tdate}'
    '''
    execute(query)

def del_mmkt_rate_self(tdate, curve_id):
    query = \
        f'''
    DELETE FROM mmkt_rate_self
    WHERE  TDATE = '{tdate}'
      AND  CURVE_ID = '{curve_id}'
    '''
    execute(query)

def del_rate_raw(tdate, ls_rate_id):
    '''
    delete mmkt_rate_raw where tdate and rate_id in ls_rate_id
    :param tdate: 8 digit date str
    :param ls_rate_id: list of rate_id
    '''
    ls = ', '.join(f"'{i}'" for i in ls_rate_id)

    query = \
        f'''
    DELETE FROM MMKT_RATE_RAW
    WHERE TDATE = '{tdate}'
      AND RATE_ID IN ({ls})
    '''

    execute(query)

def del_mmkt_ccy_basic(tdate):
    '''
    delete mmkt_rate_raw where tdate and rate_id in ls_rate_id
    :param tdate: 8 digit date str
    :param ls_rate_id: list of rate_id
    '''
    query = \
        f'''
    DELETE FROM MMKT_CCY_BASIC
    WHERE TDATE = '{tdate}'
    '''

    execute(query)

def del_mmkt_bl_bond_yield(tdate, typ):
    '''
    delete mmkt_rate_raw where tdate and rate_id in ls_rate_id
    :param tdate: 8 digit date str
    :param ls_rate_id: list of rate_id
    '''
    if typ == 'ALL':
        query = \
            f'''
        DELETE FROM mmkt_bl_bond_yield
        WHERE TDATE = '{tdate}'
        '''

    else:
        query = \
            f'''
        DELETE FROM mmkt_bl_bond_yield
        WHERE TDATE = '{tdate}'
          AND BOND_CODE IN (SELECT BOND_CODE FROM MMKT_BL_BOND_INFO WHERE CPN_TYPE = '{typ}')
        '''

    execute(query)

def get_bloomberg_data(tdate, typ='ALL', sub_typ='ALL'):
    '''
    :param tdate:
    :param typ:
    :return:
    '''

    if typ not in ['ALL', 'CUTOFF', 'WITHOUT_CUTOFF']:
        return pd.DataFrame([])

    if typ == 'ALL':
        cond_str = '1 = 1'
    elif typ == 'CUTOFF':
        cond_str = 'cutoff_time is not null'
    else:
        cond_str = 'cutoff_time is null'

    if sub_typ == 'ALL':
        sub_cond_str = '1 = 1'
    elif typ == 'CUTOFF':
        sub_cond_str = 'cutoff_time is not null'
    else:
        sub_cond_str = 'cutoff_time is null'

    query = \
        f'''
    select *
    from 
        (
        select d.*, row_number() over (partition by ticker, field order by update_time desc) as rn
        from fic_bloomberg_data d
        where tdate = '{tdate}'
          and {cond_str}
        )
    where rn = 1
    '''

    df = request_query(query)
    return df

def get_krwtsy_list(tdate):
    '''
    :param tdate:
    :param typ:
    :return:
    '''

    query = \
    f'''
    SELECT BOND_CODE, BOND_NAME, ISSUE_DATE, MTY_DATE, CPN_RATE
    FROM FIC_BOND_INFO
    WHERE BOND_SECTOR = 'A100'
      AND BOND_CODE LIKE 'KR1035%'
      AND MTY_DATE > '{tdate}' AND ISSUE_DATE <= '{tdate}'
    ORDER BY MTY_DATE
    '''

    df = request_query(query)
    return df

def copy_TBFNBR005L00(tdate):
    query = \
    f'''
    insert into TBFNBR005L00_COPY
    SELECT *, '{tdate}'
    FROM TBFNBR005L00 
    '''
    execute(query)
    return 0

def get_union_tenor():
    '''
    :return:
    '''

    query = \
    f'''
    SELECT *
    FROM FIC_DELTA_UNION_TENOR
    WHERE CCY = 'KRW' AND INSTRUMENT = 'BOND'
    '''

    df = request_query(query)
    return df
def get_curve_bond_sector():
    """
    Sector 매핑 테이블

    :return:
    """

    query = f'''
    select curve_Id_kbp, utl_raw.cast_to_raw(curve_id_nm) as curve_id_nm, curve_id, inner_bond_sector from mmkt_bond_curve_new
    where 1=1
    '''
    df = request_query(query)
    df["curve_id_nm"] = df["curve_id_nm"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)

    return df

def get_fisis_cmp_info():

    # table 칼럼별 data_type
    query = f'''
        select utl_raw.cast_to_raw(sector) as sector, cmp_cd, utl_raw.cast_to_raw(cmp_nm) as cmp_nm, fisis_sector_cd, utl_raw.cast_to_raw(fisis_sector_nm) as fisis_sector_nm, tier
        from fisis_cmp_info
        '''
    df = request_query(query)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
    df["sector"] = df["sector"].apply(lambda x: x.decode('euc-kr'))
    df["cmp_nm"] = df["cmp_nm"].apply(lambda x: x.decode('euc-kr'))
    df["fisis_sector_nm"] = df["fisis_sector_nm"].apply(lambda x: x.decode('euc-kr'))

    return df

def get_conv_bond_info():

    """
    전환채권 정보 반환
    :return:
    """

    # table 칼럼별 data_type
    query = f'''
        select bond_code, utl_raw.cast_to_raw(bond_name) as bond_name, eqty_code, conv_price, conv_start_date, conv_end_date
        from fic_conv_bond_info
        '''
    df = request_query(query)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
    df["bond_name"] = df["bond_name"].apply(lambda x: x.decode('euc-kr'))

    return df

def get_ytm_by_dm(tdate, settle_date, issue_date, mty_date, add_margin, dm, cpn_freq):
    date_cls = get_date_cls("USD")
    curve = server.api.get_curve("USD_SWAP_SOFR", tdate)

    if (pd.to_datetime(mty_date) - pd.to_datetime(tdate)).days <=7:
        return curve.get_zrate(mty_date)
    df_cpn_date = MDateHandler().get_bond_cpn_date_2(date_cls, pd.to_datetime(issue_date), pd.to_datetime(mty_date), cpn_freq, 0, 3, 0, 0, 0, 0, 1, 0)

    cls_ois = server.lib.ois.OIS(tdate)

    df_cpn_date['fixing_rate'] = 0
    df_cpn_date['add_margin'] = add_margin
    df_cpn_date['payment'] = 0
    df_cpn_date['dm'] = dm
    df_cpn_date['discount'] = 0
    df_cpn_date['pv'] = 0

    df_cpn_date = df_cpn_date[df_cpn_date['cpndate'] > pd.to_datetime(settle_date)]
    df_cpn_date.index = range(len(df_cpn_date))

    look_back = 5
    last_index_date = date_cls.day_add(pd.to_datetime(tdate), -2, 1)

    for i, row in df_cpn_date.iterrows():

        if date_cls.day_add(pd.to_datetime(row['cpnenddate']), -look_back, 1) < last_index_date:
            rate = cls_ois.compounding_rate(start_date=row['cpnstartdate'], end_date=row['cpnenddate'],
                                            obs_period_shift=0, look_back=look_back, spread=0)
            cvg = FicNumericPack().getcvg(row['cpnstartdate'], row['cpnenddate'], 3)

        elif date_cls.day_add(pd.to_datetime(row['cpnstartdate']), -look_back, 1) < last_index_date:
            rate_0 = cls_ois.compounding_rate(start_date=row['cpnstartdate'], end_date=last_index_date,
                                              obs_period_shift=0, look_back=look_back, spread=0)
            rate_1 = curve.get_flt_rate(tdate, row['cpnenddate'], 3)

            cvg_0 = FicNumericPack().getcvg(row['cpnstartdate'], last_index_date, 3)
            print(last_index_date, row['cpnstartdate'])
            cvg_1 = FicNumericPack().getcvg(last_index_date, row['cpnenddate'], 3)
            cvg = cvg_0 + cvg_1  # FicNumericPack().getcvg(row['cpnstartdate'], row['cpnenddate'], 3)

            rate = ((1 + rate_0 * cvg_0) * (1 + rate_1 * cvg_1) - 1) / cvg

            if max(rate_0, rate_1) < rate:
                rate = max(rate_0, rate_1)

        else:
            rate = curve.get_flt_rate(row['cpnstartdate'], row['cpnenddate'], 3)
            cvg = FicNumericPack().getcvg(row['cpnstartdate'], row['cpnenddate'], 3)

        df_cpn_date.loc[i, 'fixing_rate'] = rate
        df_cpn_date.loc[i, 'discount'] = 1 / (1 + (rate + df_cpn_date.loc[i, 'dm']) * df_cpn_date.loc[i, 'cpncvg'])

    last_pay_date = date_cls.month_add(df_cpn_date.loc[0, 'cpndate'], -3, 1)
    remn_date = (df_cpn_date.loc[0, 'cpndate'] - pd.to_datetime(settle_date)).days
    pay_interval = (df_cpn_date.loc[0, 'cpndate'] - last_pay_date).days
    df_cpn_date.loc[0, 'discount'] = (1 / (1 + (df_cpn_date.loc[0, 'fixing_rate'] + df_cpn_date.loc[0, 'dm']) / 4)) ** (
                remn_date / pay_interval)

    df_cpn_date['payment'] = (df_cpn_date['fixing_rate'] + df_cpn_date['add_margin']) * df_cpn_date['cpncvg']
    df_cpn_date['discount_cum'] = df_cpn_date['discount'].cumprod()

    dirty_price = sum(df_cpn_date['discount_cum'] * df_cpn_date['payment']) + df_cpn_date['discount_cum'].iloc[-1]
    df_cpn_date = df_cpn_date.rename(columns={'cpndate': 'pay_date'})

    ytm = server.lib.pricing.ytm_by_price(settle_date,df_cpn_date, cpn_freq, dirty_price)
    return ytm

def get_usd_frn_ytm(tdate, settle_date, issue_date, mty_date, add_margin, cpn_freq, price, price_type = 'CLEAN'):
    date_cls = get_date_cls("USD")
    curve = server.api.get_curve("USD_SWAP_SOFR", tdate)

    if (pd.to_datetime(mty_date) - pd.to_datetime(tdate)).days <=7:
        return curve.get_zrate(mty_date)
    df_cpn_date = MDateHandler().get_bond_cpn_date_2(date_cls, pd.to_datetime(issue_date), pd.to_datetime(mty_date), cpn_freq, 0, 3, 0, 0, 0, 0, 1, 0)

    cls_ois = server.lib.ois.OIS(tdate)

    df_cpn_date['fixing_rate'] = 0
    df_cpn_date['add_margin'] = add_margin
    df_cpn_date['payment'] = 0
    df_cpn_date['discount'] = 0
    df_cpn_date['pv'] = 0

    df_cpn_date = df_cpn_date[df_cpn_date['cpndate'] > pd.to_datetime(settle_date)]
    df_cpn_date.index = range(len(df_cpn_date))

    look_back = 5
    last_index_date = date_cls.day_add(pd.to_datetime(tdate), -2, 1)

    for i, row in df_cpn_date.iterrows():

        if date_cls.day_add(pd.to_datetime(row['cpnenddate']), -look_back, 1) < last_index_date:
            rate = cls_ois.compounding_rate(start_date=row['cpnstartdate'], end_date=row['cpnenddate'],
                                            obs_period_shift=0, look_back=look_back, spread=0)

        elif date_cls.day_add(pd.to_datetime(row['cpnstartdate']), -look_back, 1) < last_index_date:
            rate_0 = cls_ois.compounding_rate(start_date=row['cpnstartdate'], end_date=last_index_date,
                                              obs_period_shift=0, look_back=look_back, spread=0)
            rate_1 = curve.get_flt_rate(tdate, row['cpnenddate'], 3)

            cvg_0 = FicNumericPack().getcvg(row['cpnstartdate'], last_index_date, 3)
            print(last_index_date, row['cpnstartdate'])
            cvg_1 = FicNumericPack().getcvg(last_index_date, row['cpnenddate'], 3)
            cvg = cvg_0 + cvg_1  # FicNumericPack().getcvg(row['cpnstartdate'], row['cpnenddate'], 3)

            rate = ((1 + rate_0 * cvg_0) * (1 + rate_1 * cvg_1) - 1) / cvg

            if max(rate_0, rate_1) < rate:
                rate = max(rate_0, rate_1)

        else:
            rate = curve.get_flt_rate(row['cpnstartdate'], row['cpnenddate'], 3)

        df_cpn_date.loc[i, 'fixing_rate'] = rate

    df_cpn_date['payment'] = (df_cpn_date['fixing_rate'] + df_cpn_date['add_margin']) * df_cpn_date['cpncvg']
    df_cpn_date['discount_cum'] = df_cpn_date['discount'].cumprod()

    df_cpn_date = df_cpn_date.rename(columns={'cpndate': 'pay_date'})

    if price_type == "CLEAN":
        dirty_price = price + (pd.to_datetime(settle_date) - df_cpn_date['cpnstartdate'].values[0]).days / 360 * (df_cpn_date['fixing_rate'].values[0] + df_cpn_date['add_margin'].values[0])
    else:
        dirty_price = price
    ytm = server.lib.pricing.ytm_by_price(settle_date, df_cpn_date, cpn_freq, dirty_price)
    return ytm

def insert_ccp_krwirs_mmkt_rate(tdate):

    query = f"""
    INSERT INTO MMKT_RATE
    
    SELECT 
      SDRC_DATE AS TDATE, 
      'KRW' AS CCY, 
      'KRW' AS CCY2, 
      'IRS' AS RATE_TYPE,
      'KRWQ3L' AS CURVE_ID, 
      'KRWQ3L' || CCP_TENOR_CLS AS RATE_ID, 
      CCP_TENOR_CLS AS TENOR_NAME, 
      '3M' AS REL_TENOR_NAME, 
      CCP_SWAP_EXCL_MNRT / 100 AS MID, 
      CCP_SWAP_EXCL_MNRT / 100 AS BID, 
      CCP_SWAP_EXCL_MNRT / 100 AS ASK
    FROM 
      TBFNOC602L00@GDW B
    WHERE 1=1
      AND SDRC_DATE = '{tdate}'
      AND CCP_TENOR_CLS <> '20Y'
      -- 정산금리필터 --
      AND CCP_SRNO IN (SELECT MAX(CCP_SRNO)
                         FROM TBFNOC602L00@GDW 
                         WHERE SDRC_DATE = B.SDRC_DATE
                           AND MRKT_CLS_CODE = 'OIR'
                           AND SCRT_GRP_CLS_CODE = 'SA'
                           AND UNAS_CLS_CODE = 'CD9')   
    """

    execute(query)
    return 0

def delete_ccp_krwirs_mmkt_rate(tdate):
    query = f"""
    delete from mmkt_rate where tdate = '{tdate}' and curve_id = 'KRWQ3L' AND TENOR_NAME IN (SELECT CCP_TENOR_CLS FROM TBFNOC602L00@GDW WHERE SDRC_DATE = '{tdate}' AND CCP_TENOR_CLS <> '20Y')
    """

    execute(query)
    return 0

def get_build_curve_id(build_curve_id):
    func_nm = inspect.currentframe().f_code.co_name
    output_id = func_nm + "," + str(build_curve_id)

    cache = server.redis_client.get(output_id)
    if cache is None:
        query = f'''
            select * from FIC_BUILD_CURVE
            where 1=1
            and build_curve_id = '{build_curve_id}'
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=1800))
    else:
        df = pickle.loads(cache)

    return df

#def get_swap_type_list(swap_type):

def get_union_delta_tenor(ccy):
    func_nm = inspect.currentframe().f_code.co_name
    output_id = func_nm + "," + str(ccy)

    cache = server.redis_client.get(output_id)
    if cache is None:
        query = f'''
            select * from FIC_DELTA_UNION_TENOR
            where 1=1
            and ccy = '{ccy}'
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=1800))
    else:
        df = pickle.loads(cache)

    return df

def insert_fic_slb_info_30049(tdate, dep_type):
    query = \
        f'''
        DELETE FROM FIC_SLB_INFO
        WHERE TDATE = '{tdate}'
          AND FUND_CODE IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = '{dep_type}')
        '''
    execute(query)

    query = f'''
    INSERT INTO FIC_SLB_INFO
    SELECT  A.STND_DATE,--
            A.ISCD,--
            INFO.BOND_NAME,--
            A.DBCR_OCRN_DATE,--대차발생일자
            A.DBCR_SRNO,--대차번호
            A.FNCD,--
            FUND.DES,--
            A.DBCR_CLS_CODE as "대차구분", --DECODE(A.DBCR_CLS_CODE,2,'차입',1,'대여') AS "대차구분",
            A.DBCR_QTY AS "대차수량",-- 
            A.MORG_OFER_QTY AS  "담보수량",
            A.PURT_RMND_QTY AS "순수잔고",
            A.RPRC_QTY AS "환매수량",
            A.RDMP_QTY AS "상환수량",
            A.DBCR_AMT AS "대차금액",
            A.RDMP_AMT AS "상환금액",
            A.DBCR_FERT AS "대차수수료율",
            A.DBCR_FEE_ACML_AMT AS " 대차수수료율 누적금액",
            A.RELA_FERT AS "중개수수룔율" ,
            A.BRKR_ACML_AMT AS "중개수수료율 누적금액",
            A.DBCR_CNOF_CLS_CODE AS "상대처구분코드",
            A.DBCR_TR_CLS_CODE AS "대차거래구분코드" ,
            A.ANPR_GNRL_INT_AMT AS "타인일반이자",
            A.ANPR_GNRL_INT_RMNN_AMT AS "타인일반이자 잔존금액 ",
            A.ANPR_DC_INT_AMT AS "타인할인이자",
            A.ANPR_DC_INT_RMNN_AMT AS "타인할인이자잔존금액",
            A.RDMP_DATE AS "상환일자",
            A.DBCR_MTRT_DATE AS "만기일자",
            A.ACBK_AMT  AS "장부금액",
            A.VLTN_AMT AS "평가금액",
            A.PROD_PSTN_CLS_CODE AS "포지션구분"
    
    FROM TBFNBM010L00 A 
         LEFT OUTER JOIN
          FIC_BOND_INFO INFO ON A.ISCD=  INFO.BOND_SHORT_CODE
         LEFT OUTER JOIN
          FIC_FUND_CODE FUND ON A.FNCD=  FUND.FUND_CODE
    WHERE A.STND_DATE = '{tdate}' --INPUT1: 날짜
          AND REGEXP_LIKE(FUND.DEP_TYPE,'{dep_type}') --INPUT2: 부서코드
          AND (A.RDMP_DATE IS NULL OR RDMP_DATE ='')
    ORDER BY DBCR_OCRN_DATE
    '''

    execute(query)

    sql_str = f'''
    SELECT  *
    FROM FIC_SLB_INFO
    WHERE TDATE = '{tdate}'
    '''
    df = request_query(sql_str)
    for i, row in df.iterrows():
        if row['slb_type'] == '2':
            hacked_value = '차입'.encode('euc-kr').hex().upper()
        elif row['slb_type'] == '1':
            hacked_value = '대여'.encode('euc-kr').hex().upper()
        else:
            hacked_value = ''.encode('euc-kr').hex().upper()
            print("error")
        execute(f"""UPDATE FIC_SLB_INFO SET SLB_TYPE = UTL_RAW.CAST_TO_VARCHAR2('{hacked_value}') 
                    WHERE TDATE = '{row['tdate']}' and  BOND_SHORT_CODE = '{row['bond_short_code']}' and  SLB_DATE = '{row['slb_date']}'
                      and SLB_NUM = '{row['slb_num']}' and FUND_CODE = '{row['fund_code']}'
                """)

    df = request_query(sql_str)
    for i, row in df.iterrows():
        # 1, '예탁원', 2, '증금', 3, '자사', 4, '거래소', 5, '은행', 6, '한국은행', 7, '증금 RP', 8, 'Repo', 9, '기타'
        if row['slb_cparty'] == '1':
            hacked_value = '예탁원'.encode('euc-kr').hex().upper()
        elif row['slb_cparty'] == '2':
            hacked_value = '증금'.encode('euc-kr').hex().upper()
        elif row['slb_cparty'] == '3':
            hacked_value = '자사'.encode('euc-kr').hex().upper()
        elif row['slb_cparty'] == '4':
            hacked_value = '거래소'.encode('euc-kr').hex().upper()
        elif row['slb_cparty'] == '5':
            hacked_value = '은행'.encode('euc-kr').hex().upper()
        elif row['slb_cparty'] == '6':
            hacked_value = '한국은행'.encode('euc-kr').hex().upper()
        elif row['slb_cparty'] == '7':
            hacked_value = '증금 RP'.encode('euc-kr').hex().upper()
        elif row['slb_cparty'] == '8':
            hacked_value = 'Repo'.encode('euc-kr').hex().upper()
        else:
            hacked_value = '기타'.encode('euc-kr').hex().upper()

        execute(f"""UPDATE FIC_SLB_INFO SET SLB_CPARTY = UTL_RAW.CAST_TO_VARCHAR2('{hacked_value}') 
                    WHERE TDATE = '{row['tdate']}' and  BOND_SHORT_CODE = '{row['bond_short_code']}' and  SLB_DATE = '{row['slb_date']}'
                      and SLB_NUM = '{row['slb_num']}' and FUND_CODE = '{row['fund_code']}'
                """)

    df = request_query(sql_str)
    for i, row in df.iterrows():
        # 1,'결제거래',2,'경쟁거래',3,'맞춤거래',4,'지정거래',5,'현금담보부거래',6,'6개월거래',7,'상대거래',8,'변동증거금담보거래'
        if row['slb_deal_type'] == '1':
            hacked_value = '결제거래'.encode('euc-kr').hex().upper()
        elif row['slb_deal_type'] == '2':
            hacked_value = '경쟁거래'.encode('euc-kr').hex().upper()
        elif row['slb_deal_type'] == '3':
            hacked_value = '맞춤거래'.encode('euc-kr').hex().upper()
        elif row['slb_deal_type'] == '4':
            hacked_value = '지정거래'.encode('euc-kr').hex().upper()
        elif row['slb_deal_type'] == '5':
            hacked_value = '현금담보부거래'.encode('euc-kr').hex().upper()
        elif row['slb_deal_type'] == '6':
            hacked_value = '6개월거래'.encode('euc-kr').hex().upper()
        elif row['slb_deal_type'] == '7':
            hacked_value = '상대거래'.encode('euc-kr').hex().upper()
        else:
            hacked_value = '변동증거금담보거래'.encode('euc-kr').hex().upper()

        execute(f"""UPDATE FIC_SLB_INFO SET SLB_DEAL_TYPE = UTL_RAW.CAST_TO_VARCHAR2('{hacked_value}') 
                    WHERE TDATE = '{row['tdate']}' and  BOND_SHORT_CODE = '{row['bond_short_code']}' and  SLB_DATE = '{row['slb_date']}'
                      and SLB_NUM = '{row['slb_num']}' and FUND_CODE = '{row['fund_code']}'
                """)

def fdate10(tdate):
    if tdate == None:
        return None
    if len(tdate) == 8:
        return datetime.strptime(tdate, "%Y%m%d").date()
    else:
        return None

def fdate8(tdate):
    if tdate == None:
        return None
    if len(tdate) == 10:
        return pd.to_datetime(tdate).strftime('%Y%m%d')
    else:
        return None

def get_today():
    return datetime.today().date().strftime('%Y%m%d')

def get_prev_date():
    tdate = get_today()
    date_cls = get_date_cls("KRW")
    last_date = date_cls.day_add(pd.to_datetime(tdate), -1, 1).strftime('%Y%m%d')
    return last_date

def insert_log(text, task_name):
    try:
        conn = create_connection()
        hacked_value = text.encode('euc-kr').hex().upper()
        tdate = datetime.today().strftime("%Y-%m-%d %H:%M:%S")
        query = f'''
            insert into fic_server_message (TIME_STAMP, MESSAGE, TASK_NAME) values ('{tdate}', UTL_RAW.CAST_TO_VARCHAR2('{hacked_value}'), '{task_name}')
        '''
        print(query)
        execute(query, conn.cursor())
        conn.commit()
    except Exception as e:
        if conn:
            conn.rollback()
        raise e
    finally:
        if conn:
            conn.close()

def get_now_task_name():
    server.redis_client.keys()

def create_connection():
    db_type = "OP"
    dsn = cx_Oracle.makedsn(config.DB_INFO[db_type]["IP"], config.DB_INFO[db_type]["PORT"],
                            service_name=config.DB_INFO[db_type]["SERVICE_NAME"])  # 운영 DB
    conn = cx_Oracle.connect(user='SPT', password='SPT', dsn=dsn, encoding='UTF-8')
    conn.callTimeout = 600 * 1000  # milliseconds
    return conn


def get_ccy_rate(tdate, ccy='KRW', ccy2='USD'):

    query = f'''
        select * from MMKT_CCY_BASIC
        where 1=1
        and tdate = '{tdate}'
        and ccy = '{ccy}'
        and ccy2 = '{ccy2}'
    '''
    df = read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

    ccy_rate = df['basic'].values[0]

    return ccy_rate


def get_rate_id(bond_code):

    query = f'''
    select * from fic_bond_cpn
    where 1=1
    and bond_code = '{bond_code}'
    '''
    df = pd.read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

    rate_id = df['rate_id'].values[0]

    return rate_id


def get_bond_opt_schedule(bond_code):

    query = f'''
        select *
        from fic_bond_opt
        where 1=1
        and bond_code = '{bond_code}'
        '''
    df = request_query(query)

    return df

def get_mmkt_equity(tdate):

    query = f'''
        select *
        from mmkt_equity
        where 1=1
        and trade_date = '{tdate}'
        '''
    df = request_query(query)

    return df

def get_mmkt_bb_bond_rate(tdate, bond_code):

    query = f'''
        select * from MMKT_BL_BOND_YIELD
        where 1=1
        and tdate = '{tdate}'
        and bond_code = '{bond_code}'
        '''
    df = request_query(query)

    return df

def get_curve_id(t_date, rate_id):
    query = f'''
    select * from mmkt_rate
    where 1=1
    and tdate = '{t_date}'
    and rate_id = '{rate_id}'
    '''
    df = pd.read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

    curve_id = df['curve_id'].values[0]

    return curve_id


def get_curve_nm(curve_id):
    query = f'''
    select curve_id, utl_raw.cast_to_raw(curve_id_kr) as curve_id_kr from SECTOR_CURVE_GRADE
    where 1=1
    and curve_id = '{curve_id}'
    '''
    df = pd.read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
    df["curve_id_kr"] = df["curve_id_kr"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)

    res = df['curve_id_kr'].values[0]

    return res


def get_tenor_nm(t_date, rate_id):
    query = f'''
    select * from mmkt_rate
    where 1=1
    and tdate = '{t_date}'
    and rate_id = '{rate_id}'
    '''
    df = pd.read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

    tenor_name = df.loc[df['rate_id'] == rate_id, 'tenor_name'].values[0]

    return tenor_name


def get_base_rate_nm(t_date, bond_code):
    """
    변동금리의 기준금리 반환
    """
    rate_id = get_rate_id(bond_code)

    if rate_id == 'FIXED':
        res = ''
    else:
        curve_id = get_curve_id(t_date, rate_id)
        tenor_name = get_tenor_nm(t_date, rate_id)

        curve_nm = get_curve_nm(curve_id)

        res = curve_nm + tenor_name

    return res


def upsert_data_sql(table_name, ls_key_col, conn = None):
    if conn == None:
        conn = create_connection()

    query = f'''
        select column_name, data_type
        from user_tab_columns
        where table_name = '{table_name}'
        '''
    df_data_type = pd.read_sql(query, server.conn)
    ls_col = df_data_type.COLUMN_NAME.values
    update_cols = [col for col in ls_col if col not in ls_key_col]
    using_clause = 'SELECT ' + ', '.join([f":{col} as {col}" for col in ls_col]) + ' FROM dual'
    on_clause = " AND ".join([f"t.{col} = s.{col}" for col in ls_key_col])
    update_clause = ', '.join([f"t.{col} = s.{col}" for col in update_cols])
    insert_cols = ", ".join(ls_col)
    insert_vals = ", ".join([f"s.{col}" for col in ls_col])

    sql = f"""MERGE INTO {table_name} t
    USING ({using_clause}) s
    on ({on_clause})
    when matched then
        update set {update_clause}
    when not matched then
        insert ({insert_cols}) values ({insert_vals})
    """
    return sql

def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
    finally:
        s.close()
    return ip

def pv_bond_by_ytm(bond_schd, ytm, settle_date, freq):

    comp = -1
    cash_pv_amt = 0
    schd_remn = bond_schd[bond_schd.pay_len >= 0]
    for i, row in schd_remn.iterrows():
        comp = -1
        pay_date = row.pay_date
        while pay_date >= pd.to_datetime(settle_date):
            pay_date = get_date_cls("KRW").month_add(pay_date, -12 / freq, 0)
            comp += 1
        cash_pv_amt += (row.fixing_rate + row.add_margin) * row.cpncvg / (1 + ytm / freq) ** comp

    last_pay_date = schd_remn.iloc[-1].end_date

    comp = -1
    while last_pay_date >= pd.to_datetime(settle_date):
        next_pay_date = last_pay_date
        last_pay_date = get_date_cls("KRW").month_add(last_pay_date, -12 / freq, 0)
        comp += 1
    cash_pv_amt += 1 / (1 + ytm / freq) ** comp

    tau = (next_pay_date - pd.to_datetime(settle_date)) / (next_pay_date - last_pay_date)
    short_term_discount = 1 / (1 + ytm * tau / freq)

    return cash_pv_amt * short_term_discount

def calculate_fixed_bond_ytm(tdate, bond_code, bond_schd, dirty_price, ytm=0.03, freq=4):
    """
    채권 YTM 추정
    :param bond_code:
    :param ytm:
    :param t_date:
    :return:
    """
    schd_remn = bond_schd[bond_schd.pay_len >= 0]
    # 3. 뉴턴법 해찾기
    while True:

        pv_diff = dirty_price - pv_bond_by_ytm(schd_remn, ytm, tdate, freq)
        if abs(pv_diff) < 0.000001:
            break
        else:
            pv01 = -(pv_bond_by_ytm(schd_remn, ytm + 0.0001, tdate, freq) - pv_bond_by_ytm(schd_remn, ytm, tdate, freq)) / 0.0001
            ytm = ytm - pv_diff / pv01

    return ytm

def gen_bond_cpn_schedule(issue_date, mty_date, ccy, cpn_rate, bond_type="KRWTSY"):

    date_cls = get_date_cls(ccy)

    # 국채 선물 개별(바스켓) 채권에 대한 Convention은 다르게 적용
    if bond_type == "KRWTSY_FUT":

        cpn_freq = 2
        conv = 0
        dcb = 6
        paylag = 0
        endadjust = 0

        df_cpn_date = MDateHandler().get_bond_cpn_date_2(date_cls, pd.to_datetime(issue_date), pd.to_datetime(mty_date),
                                                         cpn_freq=cpn_freq, conv=conv, dcb=dcb, paylag=paylag, endadjust=endadjust)

    elif bond_type == "KRWTSY":

        cpn_freq = 2
        conv = 0
        dcb = 6
        paylag = 0
        endadjust = 0

        df_cpn_date = MDateHandler().get_bond_cpn_date_2(date_cls, pd.to_datetime(issue_date), pd.to_datetime(mty_date),
                                                         cpn_freq=cpn_freq, conv=conv, dcb=dcb, reset_lag=0, adjusted=0, paylag=paylag, endadjust=endadjust, fromend=1, long_period=0, eom=0)

    elif bond_type in ["USDTSY", "ITATSY", "GBRTSY"]:

        cpn_freq = 2
        conv = 0
        dcb = 2
        paylag = 0
        endadjust = 0

        df_cpn_date = MDateHandler().get_bond_cpn_date_2(date_cls, pd.to_datetime(issue_date), pd.to_datetime(mty_date),
                                                         cpn_freq=cpn_freq, conv=conv, dcb=dcb, reset_lag=0, adjusted=0,
                                                         paylag=paylag, endadjust=endadjust, fromend=1, long_period=0,
                                                         eom=0)
    elif bond_type in ["JPYTSY"]:

        cpn_freq = 2
        conv = 0
        dcb = 1
        paylag = 0
        endadjust = 0

        df_cpn_date = MDateHandler().get_bond_cpn_date_2(date_cls, pd.to_datetime(issue_date), pd.to_datetime(mty_date),
                                                         cpn_freq=cpn_freq, conv=conv, dcb=dcb, reset_lag=0, adjusted=0,
                                                         paylag=paylag, endadjust=endadjust, fromend=1, long_period=0,
                                                         eom=0)
    elif bond_type in ["DEUTSY", "FRATSY"]:

        cpn_freq = 1
        conv = 0
        dcb = 2
        paylag = 0
        endadjust = 0

        df_cpn_date = MDateHandler().get_bond_cpn_date_2(date_cls, pd.to_datetime(issue_date), pd.to_datetime(mty_date),
                                                         cpn_freq=cpn_freq, conv=conv, dcb=dcb, reset_lag=0, adjusted=0,
                                                         paylag=paylag, endadjust=endadjust, fromend=1, long_period=0,
                                                         eom=0)
    else:
        raise

    df_cpn_date.rename(
        columns={
            'cpnfixdate': 'fixing_date',
            'cpnstartdate': 'start_date',
            'cpnenddate': 'end_date',
            'cpndate': 'pay_date'
        }, inplace=True)

    df_cpn_date.loc[:, 'rate_id'] = 'FIXED'
    df_cpn_date.loc[:, 'day_cnt_basis'] = dcb
    df_cpn_date.loc[:, 'mult_margin'] = 1
    df_cpn_date.loc[:, 'add_margin'] = 0
    df_cpn_date.loc[:, 'fixing_rate'] = cpn_rate
    arr = np.array([FicNumericPack().getinterval(pd.to_datetime(issue_date), x) for x in df_cpn_date['pay_date']])
    df_cpn_date.loc[:, 'pay_len'] = arr
    df_cpn_date.loc[:, 'cpn_freq'] = cpn_freq

    return BondCpnDataFrame(df_cpn_date)

def get_borrowing_theta(tdate):
    query = f'''
        SELECT 
          '{tdate}' AS TDATE, 
          'FEE' AS ASSET_TYPE,
          FNCD AS FUND_CODE, 
          ISCD AS ASSET_CODE,
          'TBFNSM020L00' AS ASSET_INFO_TABLE,
          'KRW' AS RISK_CCY, 
          SUM(DBCR_AMT) AS NOTIONAL,
          'CARRY' AS RISK_TYPE,
          SUM(-round(DBCR_AMT*(DBCR_FERT+RELA_FERT)/100 / 365,0)) as RISK_VALUE
           
        FROM TBFNBM010L00 A
        WHERE STND_DATE = '{tdate}' AND FNCD IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)
        AND RDMP_DATE IS NULL
        AND PROD_PSTN_CLS_CODE = '2'
        group by ISCD, FNCD
        
        union
        
        SELECT
          '{tdate}' AS TDATE, 
          'FEE' AS ASSET_TYPE,
          FNCD AS FUND_CODE, 
          ISCD AS ASSET_CODE,
          'TBFNSM020L00' AS ASSET_INFO_TABLE,
          'KRW' AS RISK_CCY, 
          SUM(DBCR_AMT) AS NOTIONAL,
          'CARRY' AS RISK_TYPE,
          SUM(-round(DBCR_AMT*(DBCR_FERT+RELA_FERT)/100 / 365,0)) as RISK_VALUE
           
        FROM TBFNSM020L00 A
        WHERE STND_DATE = '{tdate}' AND FNCD IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)
        AND RDMP_DATE IS NULL
        AND PROD_PSTN_CLS_CODE = '2'
        group by ISCD, FNCD
    '''
    df = request_query(query)
    return df

def insert_if_bond_data(tdate, bond_code):
    query = f'''
      select *
      from if_bond_data
      where code = '{bond_code}'
        and tdate = '{tdate}'
    '''

    df = request_query(query)
    if len(df) > 0:
        print(f'[Warning] 이미 if_bond_data에 {tdate} , {bond_code} KAP 데이터가 존재합니다.')
    else:
        query = f'''
          insert into if_bond_data
          select
            TDATE AS TDATE,
            BOND_CODE AS CODE,
            AVG(UNIT_CLEAN) * 10000 AS ENDPRICE,
            AVG(UNIT_FULL) * 10000 DIRTYPRICE,
            0 AS GAPPRICE,
            0 AS DESCRETURN,
            0 AS CONTRETURN,
            0 AS DURATION,
            0 AS CONVEXITY,
            0 AS PV01,
            '' AS CPIINDEXRATIO,
            AVG(YIELD) AS YTM,
            'KAP' AS DATASOURCE
          from fic_bond_trade
          where tdate = '{tdate}'
            and fund_code not like 'A%'
            AND BOND_CODE = '{bond_code}'
          GROUP BY TDATE, BOND_CODE
        '''
        execute(query)
        print(f'[Done]  if_bond_data에 {tdate} , {bond_code} kap데이터를 입력하였습니다.')
    return 0


def interp_extrap(x_list: List[float]
                  , y_list: List[float]
                  , x_input: float) -> float:
    """
    선형보간 함수

    :param x_list:
    :param y_list:
    :param x_input:
    :return:
    """

    if x_input <= x_list[0]:
        x_0, x_1 = x_list[0], x_list[1]
        y_0, y_1 = y_list[0], y_list[1]

    elif x_input >= x_list[-1]:
        x_0, x_1 = x_list[-2], x_list[-1]
        y_0, y_1 = y_list[-2], y_list[-1]

    else:
        idx = bisect.bisect_right(x_list, x_input)
        x_0, x_1 = x_list[idx - 1], x_list[idx]
        y_0, y_1 = y_list[idx - 1], y_list[idx]

    val = y_0 + (y_1 - y_0) * (x_input - x_0) / (x_1 - x_0)

    return val

def get_mmkt_rate(t_date, curve_id, tenor_name, use_iterp = True):

    query = f'''
    select * from mmkt_rate
    where 1=1
    and tdate ='{t_date}'
    and curve_id = '{curve_id}'
    and tenor_name = '{tenor_name}'
    '''
    df = request_query(query)

    val = df['mid'].values

    if use_iterp is True:

        if len(val) == 0:

            query = f'''
            select * from mmkt_rate
            where 1=1
            and tdate ='{t_date}'
            and curve_id = '{curve_id}'
            '''
            df = pd.read_sql(query, server.conn)
            try:
                df['LEN'] = df['TENOR_NAME'].apply(lambda x: tenor_to_month(x))
                df = df.sort_values('LEN').reset_index(drop=True)
            except:
                print(t_date, curve_id, tenor_name)
            x = df["LEN"].to_list()
            y = df["MID"].to_list()

            if len(y) == 1:
                return y[0]
            else:
                my_len = tenor_to_month(tenor_name)
                return interp_extrap(x, y, my_len)

        else:
            return val[0]

    else:
        if len(val) == 0:
            return ''
        else:
            return val[0]

def exotic_curve_risk_temp(tdate):
    date_cls = get_date_cls("KRW")
    last_date = date_cls.day_add(pd.to_datetime(tdate), -1, 1).strftime('%Y%m%d')

    query = f'''
    INSERT INTO FIC_CURVE_RISK 
      SELECT '{tdate}',ASSET_TYPE,FUND_CODE,ASSET_CODE,ASSET_INFO_TABLE,RISK_CCY,NOTIONAL,CURVE_ID,RATE_ID,BUCKET_CODE,RISK_TYPE,RISK_VALUE
      FROM FIC_CURVE_RISK
      WHERE TDATE = '{last_date}'
        AND ASSET_TYPE = 'EXOTIC_BOND'
        AND ASSET_CODE NOT IN (SELECT ASSET_CODE FROM FIC_CURVE_RISK WHERE TDATE = '{tdate}' AND ASSET_TYPE = 'EXOTIC_BOND')
    '''
    execute(query)

    return 0

def exotic_bond_analytics_temp(tdate):
    date_cls = get_date_cls("KRW")
    last_date = date_cls.day_add(pd.to_datetime(tdate), -1, 1).strftime('%Y%m%d')

    query = f'''
    INSERT INTO FIC_BOND_ANALYTICS 
      SELECT '{tdate}',FUND_CODE,ASSET_TYPE,ASSET_CODE,CCY,ANALYTICS_TYPE,MTY_DATE,ANALYTICS_VAL,OPT_DATE,OPT_VAL
      FROM FIC_BOND_ANALYTICS
      WHERE TDATE = '{last_date}'
        AND ASSET_TYPE = 'EXOTIC_BOND'
        AND ASSET_CODE NOT IN (SELECT ASSET_CODE FROM FIC_CURVE_RISK WHERE TDATE = '{tdate}' AND ASSET_TYPE = 'EXOTIC_BOND')
    '''
    execute(query)

    return 0

def set_excel_mode(file_dir=None):

    hostname = socket.gethostname()
    ip = socket.gethostbyname(hostname)

    if ip == '10.20.6.62':

        # 열려있는 모든 엑셀 app 종료
        for app in xw.apps:
            app.quit()

        # visible False가 되면 인포맥스 함수가 업뎃이 안됨
        app = xw.App(visible=True, add_book=False)

        # excel mode
        app.display_alerts = False
        app.screen_updating = True
        app.enable_events = False

        if file_dir is None:
            wb = app.books.add()
        else:
            wb = app.books.open(file_dir)
    else:

        # visible False가 되면 인포맥스 함수가 업뎃이 안됨
        app = xw.App(visible=True)

        if file_dir is None:
            wb = app.books[0]
        else:
            wb = app.books.open(file_dir)

    return app, wb

def update_rp_cust_name(tdate):
    query = f'''
    UPDATE FIC_RP_CUSTOMER
    SET ASNO = '***', ACNO = '****', CUST_NAME = '******'
    WHERE TDATE = '{tdate}'
    '''
    execute(query)
    return 0


def get_futures_basekts(t_date):
    """
    국고채 선물 바스켓 DataFrame 반환
    :param t_date:
    :return:
    """
    query = f'''
    SELECT 
            B.ISCD,
            I.BOND_CODE
        FROM    
            TBSIMD160I00 B
            LEFT OUTER JOIN FIC_BOND_INFO I
                ON I.BOND_SHORT_CODE = B.BOND_ISCD
        WHERE
            ISCD IN (
                SELECT
                    BOND_SHORT_CODE
                FROM
                    FIC_BOND_INFO I
                WHERE
                    I.ASSET_TYPE = 4
                    AND I.ISSUE_DATE <= '{t_date}'
                    AND I.MTY_DATE > '{t_date}'
            )
        ORDER BY
            ISCD ASC,
            I.MTY_DATE ASC
    '''

    df_0 = pd.read_sql(query, server.conn)

    query = f'''
    select bond_sector, bond_short_code as iscd, mty_date from FIC_BOND_INFO I
    where 1=1
    and asset_type = 4
    and mty_date >= '{t_date}'
    '''
    df_1 = pd.read_sql(query, server.conn)

    df = pd.merge(left=df_0, right=df_1, on='ISCD', how='left')

    return df

def get_effective_date(trade_date, reset_leg, build_curve_id):
    df_0 = get_build_curve_id(build_curve_id)
    on_shr_ccy, off_shr_ccy = df_0.iloc[0]['ccy'], df_0.iloc[0]['ccy2']

    eff_date = get_effective_date_cross_ccy(trade_date, reset_leg, on_shr_ccy, off_shr_ccy)
    return eff_date

def get_effective_date_cross_ccy(trade_date, reset_leg, ccy, ccy2):
    on_shr_ccy, off_shr_ccy = ccy, ccy2

    date_cls_on = get_date_cls(on_shr_ccy)
    date_cls_all = get_date_cls(on_shr_ccy, off_shr_ccy)

    eff_date = date_cls_on.day_add(pd.to_datetime(trade_date), reset_leg, 1)

    if not date_cls_all.is_good_day(eff_date):
        eff_date = date_cls_all.day_add(eff_date, 1, 2)

    return eff_date