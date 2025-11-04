from server.lib.sub_module import easily_used
import pandas as pd

def check_dts(tdate):
    query = f'''
        select *
        from otc_pl
        where tdate = '{tdate}'
        '''
    df = easily_used.request_query(query)

    is_ok = True if len(df) > 0 else False
    msg = 'Done' if len(df) > 0 else f'{tdate}, dts 전송 오류 확인 비즈원 #30121 -> DTS전송'
    return {'status': is_ok, 'msg': msg}

def check_kap_price(tdate, bond_code = 'ALL', dep_type = 352):
    if bond_code == 'ALL':
        query = f'''
            select B.TDATE, B.BOND_CODE, I.BOND_NAME, B.FUND_CODE, KAP.YTM, KAP.ENDPRICE, KAP.DIRTYPRICE
            from fic_bond_book b
            left outer join if_bond_data kap on kap.code = b.bond_code and kap.datasource = 'KAP' AND b.tdate = kap.tdate
            left outer join fic_bond_info i on i.bond_code = b.bond_code
            where B.tdate = '{tdate}'
              and I.asset_type in (1,2,3)
              and B.fund_code in (select fund_code from fic_fund_code where dep_type = '{dep_type}')
              AND B.NOTIONAL> 0
              AND KAP.YTM IS NULL
            '''
        df = easily_used.request_query(query)

        ls = list(df.bond_code)
        is_ok = True if len(df) == 0 else False
        msg = 'Done' if len(df) == 0 else f'{tdate}, {ls} kap price is empty(IF_BOND_DATA)'
    else:
        query = f'''
            select *
            from if_bond_data
            where tdate = '{tdate}'
              and code = '{bond_code}'
        '''
        df = easily_used.request_query(query)
        is_ok = True if len(df) > 0 else False
        msg = 'Done' if len(df) > 0 else f'{tdate}, {bond_code} kap price is empty(IF_BOND_DATA)'
    return {'status': is_ok, 'msg': msg}

def check_bond_risk(tdate, asset_code = 'ALL', dep_type = 352):

    query = f'''
          select b.bond_code, I.BOND_NAME, i.bond_ccy, B.FUND_CODE, nvl(count(r.risk_value), 0) AS CNT, nvl(sum(r.risk_value), 0) AS risk
          from fic_bond_book b
          left outer join fic_bond_info i on b.bond_code = i.bond_code
          left outer join fic_curve_risk r on i.bond_code= r.asset_code and r.tdate = B.tdate
          where B.tdate = '{tdate}'
            and i.asset_type in (1,2,3)
            and B.fund_code in (select fund_code from fic_fund_code where dep_type = {dep_type})
            AND B.NOTIONAL> 0
          group by b.bond_code, I.BOND_NAME, B.FUND_CODE, i.bond_ccy
    '''
    df = easily_used.request_query(query)
    if len(df) == 0:
        return {'status': False, 'msg': f'{tdate}, fic_bond_book is empty'}

    df = df[df['cnt'] == 0]
    if asset_code != 'ALL':
        df = df[df['bond_code'] == asset_code]
    ls = list(df.bond_code)
    cnt = len(ls)
    if cnt >= 2:
        ls = ls[:2]
    is_ok = True if len(df) == 0 else False
    msg = 'Done' if len(df) == 0 else f'{tdate}, {ls} .. # of {cnt} curve risk is empty(FIC_CURVE_RISK)'

    return {'status': is_ok, 'msg': msg}

def check_bond_theta(tdate, asset_code = 'ALL', dep_type = 352):

    query = f'''
          select b.bond_code, I.BOND_NAME, i.bond_ccy, B.FUND_CODE, nvl(count(r.risk_value), 0) AS CNT, nvl(sum(r.risk_value), 0) AS risk
          from fic_bond_book b
          left outer join fic_bond_info i on b.bond_code = i.bond_code
          left outer join fic_theta r on i.bond_code= r.asset_code and r.tdate = B.tdate
          where B.tdate = '{tdate}'
            and i.asset_type in (1,2,3)
            and B.fund_code in (select fund_code from fic_fund_code where dep_type = {dep_type})
            AND B.NOTIONAL> 0
          group by b.bond_code, I.BOND_NAME, B.FUND_CODE, i.bond_ccy
    '''
    df = easily_used.request_query(query)
    if len(df) == 0:
        return {'status': False, 'msg': f'{tdate}, fic_bond_book is empty'}

    df = df[df['cnt'] == 0]
    if asset_code != 'ALL':
        df = df[df['bond_code'] == asset_code]
    ls = list(df.bond_code)

    is_ok = True if len(df) == 0 else False
    msg = 'Done' if len(df) == 0 else f'{tdate}, {ls} curve risk is empty(FIC_CURVE_RISK)'

    return {'status': is_ok, 'msg': msg}

def check_swap_risk(tdate, asset_code = 'ALL', dep_type = 352):

    query = f'''
          select t.asset_code, t.fund_code, t.ccy, t.trade_type, nvl(count(r.risk_value), 0) as cnt, nvl(sum(r.risk_value), 0) as risk
          from fic_swap_trade t
          left outer join fic_curve_risk r on t.asset_code = r.asset_code and r.tdate = '{tdate}'
          where t.trade_date <= '{tdate}'
            and t.mty_date > '{tdate}'
            and t.trade_type in (2,4)
            and t.fund_code in (select fund_code from fic_fund_code where dep_type = {dep_type})
            and t.TRADE_STATUS = 1
          group by t.asset_code, t.fund_code, t.ccy, t.trade_type
    '''
    df = easily_used.request_query(query)
    df = df[df['cnt']==0]
    if asset_code != 'ALL':
        df = df[df['asset_code'] == asset_code]
    ls = list(df.asset_code)

    is_ok = True if len(df) == 0 else False
    msg = 'Done' if len(df) == 0 else f'{tdate}, {ls} curve risk is empty(FIC_CURVE_RISK)'

    return {'status': is_ok, 'msg': msg}

def check_swap_theta(tdate, asset_code = 'ALL', dep_type = 352):

    query = f'''
          select t.asset_code, t.fund_code, t.ccy, t.trade_type, nvl(count(r.risk_value), 0) as cnt, nvl(sum(r.risk_value), 0) as risk
          from fic_swap_trade t
          left outer join fic_theta r on t.asset_code = r.asset_code and r.tdate = '{tdate}'
          where t.trade_date <= '{tdate}'
            and t.mty_date > '{tdate}'
            and t.trade_type in (2,4)
            and r.risk_type in ('CARRY','ROLLING')
            and t.fund_code in (select fund_code from fic_fund_code where dep_type = {dep_type})
            and t.TRADE_STATUS = 1
          group by t.asset_code, t.fund_code, t.ccy, t.trade_type
    '''
    df = easily_used.request_query(query)
    if len(df) == 0:
        return {'status': False, 'msg': f'{tdate}, curve risk is empty(FIC_CURVE_RISK)'}
    df = df[df['cnt']==0]
    if asset_code != 'ALL':
        df = df[df['asset_code'] == asset_code]
    ls = list(df.asset_code)

    is_ok = True if len(df) == 0 else False
    msg = 'Done' if len(df) == 0 else f'{tdate}, {ls} curve risk is empty(FIC_CURVE_RISK)'

    return {'status': is_ok, 'msg': msg}

def check_new_bond_info(tdate, bond_code = 'ALL', dep_type = 352, obs_days = 2):
    """
    최근 obs_days 동안 거래한 채권의 정보가 info에 다 있는지 확인하는 함수
    :param tdate: 'YYYYMMDD' (if bond_code is not all then tdate is not used)
    :param asset_code: bond isin
    :return:
    """
    date_cls = easily_used.get_date_cls("KRW")
    obs_start_date = date_cls.day_add(pd.to_datetime(tdate), -obs_days, 1).strftime('%Y%m%d')

    query = f'''
          select t.bond_code as bond_code
          from fic_bond_trade t
          left outer join fic_bond_info i on t.bond_code = i.bond_code
          where tdate >= '{obs_start_date}'
            and fund_code in (select fund_code from fic_fund_code where dep_type = {dep_type})
            and i.bond_code is null
    '''
    df = easily_used.request_query(query)
    if bond_code != 'ALL':
        df = df[df['bond_code'] == bond_code]
    ls = list(df.bond_code)

    is_ok = True if len(df) == 0 else False
    msg = 'Done' if len(df) == 0 else f'{tdate}, {list(set(ls))} bond info is empty(FIC_BOND_INFO)'

    return {'status': is_ok, 'msg': msg}

def check_new_bond_sector(tdate, bond_code = 'ALL', dep_type = 352, obs_days = 2):
    """
    최근 obs_days 동안 거래한 채권의 정보가 info에 다 있는지 확인하는 함수
    :param tdate: 'YYYYMMDD' (if bond_code is not all then tdate is not used)
    :param asset_code: bond isin
    :return:
    """
    date_cls = easily_used.get_date_cls("KRW")
    obs_start_date = date_cls.day_add(pd.to_datetime(tdate), -obs_days, 1).strftime('%Y%m%d')

    query = f'''
          select t.bond_code as bond_code
          from fic_bond_trade t
          left outer join fic_bond_info i on t.bond_code = i.bond_code
          where tdate >= '{obs_start_date}'
            and fund_code in (select fund_code from fic_fund_code where dep_type = {dep_type})
            and i.asset_type in (1,2,3)
            and i.bond_sector is null
    '''
    df = easily_used.request_query(query)
    if bond_code != 'ALL':
        df = df[df['bond_code'] == bond_code]
    ls = list(df.bond_code)

    is_ok = True if len(df) == 0 else False
    msg = 'Done' if len(df) == 0 else f'{tdate}, {list(set(ls))} bond sector is null(FIC_BOND_INFO -> bond_sector)'

    return {'status': is_ok, 'msg': msg}

def check_bond_cpn(tdate, bond_code = 'ALL', dep_type = 352, obs_days = 10):
    date_cls = easily_used.get_date_cls("KRW")
    obs_start_date = date_cls.day_add(pd.to_datetime(tdate), -obs_days, 1).strftime('%Y%m%d')

    """
    :param tdate: 'YYYYMMDD' (if bond_code is not all then tdate is not used)
    :param asset_code: bond isin
    :return:
    """

    query = f'''
          select t.bond_code as bond_code, count(c.bond_code) as cnt
          from fic_bond_trade t
          left outer join fic_bond_info i on t.bond_code = i.bond_code 
          left outer join fic_bond_cpn c on t.bond_code = c.bond_code
          where tdate >= '{obs_start_date}'
            and fund_code in (select fund_code from fic_fund_code where dep_type = {dep_type})
            and i.asset_type not in (4,5)
          group by t.bond_code
    '''
    df = easily_used.request_query(query)
    df = df[df['cnt'] == 0]
    if bond_code != 'ALL':
        df = df[df['bond_code'] == bond_code]
    ls = list(df.bond_code)

    is_ok = True if len(df) == 0 else False
    msg = 'Done' if len(df) == 0 else f'{tdate}, {ls} FIC_BOND_CPN is empty(table: FIC_BOND_CPN, task: cpn_schedule)'

    return {'status': is_ok, 'msg': msg}


def check_swap_schedule(tdate, asset_code = 'ALL', dep_type = 352):
    """
    :param tdate: 'YYYYMMDD' (if asset_code is not all then tdate is not used)
    :param asset_code: IO code
    :return:
    """

    query = f'''
      select t.asset_code, t.fund_code, t.ccy, t.trade_type, nvl(count(s.PERIOD_SEQ), 0) as cnt
      from fic_swap_trade t
      left outer join fic_swap_schedule s on t.asset_code = s.asset_code
      where t.trade_date <= '{tdate}'
        and t.mty_date > '{tdate}'
        and t.trade_type in (2,4)
        and t.fund_code in (select fund_code from fic_fund_code where dep_type = {dep_type})
        and t.TRADE_STATUS = 1
      group by t.asset_code, t.fund_code, t.ccy, t.trade_type
    '''
    df = easily_used.request_query(query)
    df = df[df['cnt']==0]
    if asset_code != 'ALL':
        df = df[df['asset_code'] == asset_code]
    ls = list(df.asset_code)

    is_ok = True if len(df) == 0 else False
    msg = 'Done' if len(df) == 0 else f'{tdate}, {ls} swap schedule is empty(table: FIC_SWAP_SCHEDULE, task: SWAP_VALUE)'

    return {'status': is_ok, 'msg': msg}

def check_bond_analytics(tdate, bond_code = 'ALL', dep_type = 352):
    """
    :param tdate: 'YYYYMMDD' (if bond_code is not all then tdate is not used)
    :param asset_code: bond isin
    :return:
    """

    query = f'''
      select b.bond_code, I.BOND_NAME, i.bond_ccy, B.FUND_CODE, nvl(count(a.ANALYTICS_VAL), 0) AS CNT
      from fic_bond_book b
      left outer join fic_bond_info i on b.bond_code = i.bond_code
      left outer join fic_bond_analytics a on i.bond_code= a.asset_code and a.tdate = B.tdate
      where B.tdate = '{tdate}'
        and i.asset_type in (1,2,3)
        and B.fund_code in (select fund_code from fic_fund_code where dep_type = {dep_type})
        AND B.NOTIONAL> 0
      group by b.bond_code, I.BOND_NAME, B.FUND_CODE, i.bond_ccy
    '''
    df = easily_used.request_query(query)
    if len(df) == 0:
        return {'status': False, 'msg': f'{tdate}, fic_bond_book is empty'}
    df = df[df['cnt'] == 0]
    if bond_code != 'ALL':
        df = df[df['bond_code'] == bond_code]
    ls = list(df.bond_code)
    cnt = len(ls)
    if cnt >= 2:
        ls = ls[:2]
    is_ok = True if len(df) == 0 else False
    msg = 'Done' if len(df) == 0 else f'{tdate}, {ls}.. # of {cnt}  bond analytic values(ytm,swap etc.) are empty(table: FIC_BOND_ANALYTICS, task: BOND_ANALYTICS)'

    return {'status': is_ok, 'msg': msg}

def check_infomax_data_upload(tdate):
    """
    :param tdate: 'YYYYMMDD' (if bond_code is not all then tdate is not used)
    :param asset_code: bond isin
    :return:
    """

    query = f'''
      select *
      from MMKT_INFOMAX_IMR
      where tdate = '{tdate}'
    '''
    df = easily_used.request_query(query)

    is_ok = True if len(df) > 0 else False
    msg = 'Done' if len(df) > 0 else f'{tdate} 일자의 MMKT_INFOMAX_IMR 데이터가 없습니다. 블룸버그 pc에서 C:\마감파일\인포맥스데이터업로드_True.xlsx 파일을 실행하세요'

    return {'status': is_ok, 'msg': msg}

def check_infomax_slb_data(tdate):
    """
    :param tdate: 'YYYYMMDD' (if bond_code is not all then tdate is not used)
    :param asset_code: bond isin
    :return:
    """

    query = f'''
      select *
      from TEST_SLB_INFO
      where tdate = '{tdate}'
    '''
    df = easily_used.request_query(query)

    is_ok = True if len(df) > 0 else False
    msg = 'Done' if len(df) > 0 else f'{tdate} 일자의 TEST_SLB_INFO 데이터가 없습니다.(외국인보유잔량 등 데이터) 블룸버그 pc에서 C:\마감파일\국고시트upload_True.xlsx 파일을 실행하세요'

    return {'status': is_ok, 'msg': msg}

def check_slb_fee_info(tdate):
    """
    :param tdate: 'YYYYMMDD' (if bond_code is not all then tdate is not used)
    :param asset_code: bond isin
    :return:
    """

    query = f'''
      select *
      from MMKT_SLB_TABLE
      where tdate = '{tdate}'
    '''
    df = easily_used.request_query(query)

    is_ok = True if len(df) > 0 else False
    msg = 'Done' if len(df) > 0 else f'{tdate} 일자의 MMKT_SLB_TABLE 데이터가 없습니다.(대차가능 수량 및 수수료) 일간보고서 - 대차담보보고서 - 대차가능수량LIST에서 업로드하세요'

    return {'status': is_ok, 'msg': msg}

def check_mmkt_ccy_basic(tdate):
    """
    :param tdate: 'YYYYMMDD' (if bond_code is not all then tdate is not used)
    :param asset_code: bond isin
    :return:
    """

    query = f'''
      select *
      from MMKT_CCY_BASIC
      where tdate = '{tdate}'
    '''
    df = easily_used.request_query(query)

    is_ok = True if len(df) == 31 else False
    msg = 'Done' if len(df) == 31 else f'{tdate} 일자의 MMKT_CCY_BASIC 데이터 확인이 필요합니다. 총 31개의 row가 있어야함.(현재 {len(df)}개)'

    return {'status': is_ok, 'msg': msg}

def check_batch(tdate, task_name='UpdateMorningData'):
    """
    :param tdate: 'YYYYMMDD' (if bond_code is not all then tdate is not used)
    :param asset_code: bond isin
    :return:
    """

    query = f'''
      select *
      from fic_server_log
      where close_date = '{tdate}'
        and MODULE_NM = '{task_name}'
        and success = 1
    '''
    df = easily_used.request_query(query)

    is_ok = True if len(df) > 0 else False
    msg = 'Done' if len(df) > 0 else f'{task_name}이 실행되지 않았습니다'

    return {'status': is_ok, 'msg': msg}

def check_data_trans_to_eqty(tdate):
    query = f'''
        select *
        from mmkt_ccy_dcf_eqder
        where tdate = '{tdate}'
    '''
    df = easily_used.request_query(query)

    is_ok = True if len(df) > 0 else False
    msg = 'Done' if len(df) > 0 else f'{tdate}, mmkt_ccy_dcf_eqder 가 생성되지 않았습니다. 엑셀 마감파일을 확인하세요.'

    return {'status': is_ok, 'msg': msg}