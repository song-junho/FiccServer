from server.lib import easily_used
import pandas as pd
from datetime import datetime
def get_bond_schedule(isin_code):
    query = f"""
    select 
        BOND_CODE,
        utl_raw.cast_to_raw(BOND_NAME) as BOND_NAME,
        PERIOD_SEQ,
        RATE_ID,
        FIXING_DATE,
        START_DATE,
        END_DATE,
        PAY_DATE,
        DAY_CNT_BASIS,
        MULT_MARGIN,
        ADD_MARGIN,
        FIXING_RATE
    from fic_bond_cpn 
    where bond_code = '{isin_code}'
    """
    df = easily_used.request_query(query)
    if len(df) > 0:
        ls = []
        for i, row in df.iterrows():
            dict = {
                'fixing_date': datetime.strptime(row['fixing_date'], '%Y%m%d').strftime("%Y-%m-%d"),
                'start_date': datetime.strptime(row['start_date'], '%Y%m%d').strftime("%Y-%m-%d"),
                'end_date': datetime.strptime(row['end_date'], '%Y%m%d').strftime("%Y-%m-%d"),
                'pay_date': datetime.strptime(row['pay_date'], '%Y%m%d').strftime("%Y-%m-%d"),
                'day_cnt_basis': str(row['day_cnt_basis']),
                'add_margin': "{:.3f}%".format(row['add_margin']*100),
                'fixing_rate': "{:.3f}%".format(row['fixing_rate']*100),
            }
            ls.append(dict)
    else:
        ls = [{'error': isin_code + " not found"}]
    return ls

def get_bond_info(isin_code):
    query = f"""
    select 
        BOND_CODE,
        utl_raw.cast_to_raw(BOND_NAME) as BOND_NAME,
        BOND_CCY,
        ISSUE_DATE,
        MTY_DATE
    from fic_bond_info 
    where bond_code = '{isin_code}'
    """
    df = easily_used.request_query(query)
    df["bond_name"] = df["bond_name"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)

    if len(df) > 0:
        dict = {
            'bond_code': df['bond_code'].values[0],
            'bond_name' : df['bond_name'].values[0],
            'ccy': df['bond_ccy'].values[0],
            'issue_date': df['issue_date'].values[0],
            'mty_date': df['mty_date'].values[0]
        }

    else:
        dict = {'error': isin_code + " not found"}
    return dict

def get_swap_schedule(code):
    query = f"""
    select 
        ASSET_CODE,
        FUND_CODE,
        PAY_REC,
        PERIOD_SEQ,
        CCY,
        NOTIONAL,
        RATE_ID,
        FIXING_DATE,
        START_DATE,
        END_DATE,
        PAY_DATE,
        DAY_CNT,
        DAY_CNT_BASIS,
        MULT_MARGIN,
        ADD_MARGIN,
        FIXING_RATE,
        PAY_AMT
    from fic_swap_schedule 
    where asset_code = '{code}'
    """
    df = easily_used.request_query(query)
    df["pay_rec"] = df["pay_rec"].apply(lambda x: '지급' if x==1 else '수취')
    if len(df) > 0:
        ls = []
        for i, row in df.iterrows():
            dict = {
                'pay_rec': str(row['pay_rec']),
                'period_seq': str(row['period_seq']),
                'ccy': str(row['ccy']),
                'notional': str(row['notional']),
                'rate_id': str(row['rate_id']),
                'fixing_date': datetime.strptime(row['fixing_date'], '%Y%m%d').strftime("%Y-%m-%d"),
                'start_date': datetime.strptime(row['start_date'], '%Y%m%d').strftime("%Y-%m-%d"),
                'end_date': datetime.strptime(row['end_date'], '%Y%m%d').strftime("%Y-%m-%d"),
                'pay_date': datetime.strptime(row['pay_date'], '%Y%m%d').strftime("%Y-%m-%d"),
                'DAY_CNT' : str(row['day_cnt']),
                'day_cnt_basis': str(row['day_cnt_basis']),
                'add_margin': "{:.4f}%".format(row['add_margin']*100),
                'fixing_rate': "{:.4f}%".format(row['fixing_rate']*100),
            }
            ls.append(dict)
    else:
        ls = [{'error': code + " not found"}]
    return ls

def get_swap_info(code):
    query = f"""
    select 
        ASSET_CODE,
        utl_raw.cast_to_raw(ASSET_NAME) as ASSET_NAME,
        FUND_CODE,
        TRADE_TYPE,
        TRADE_STATUS,
        PAY_REC,
        FIXED_RATE,
        CCY2,
        NOTIONAL,
        DEAL_TENORNM,
        TRADE_DATE,
        EFF_DATE,
        MTY_DATE,
        utl_raw.cast_to_raw(CPARTY_NAME) as CPARTY_NAME
    from fic_swap_trade 
    where asset_code = '{code}'
    """
    df = easily_used.request_query(query)
    df["asset_name"] = df["asset_name"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    df["cparty_name"] = df["cparty_name"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    if len(df) > 0:
        dict = {
            'asset_code': df['asset_code'].values[0],
            'asset_name' : df['asset_name'].values[0],
            'fund_code': df['fund_code'].values[0],
            'trade_type': str(df['trade_type'].values[0]),
            'trade_status': str(df['trade_status'].values[0]),
            'pay_rec': str(df['pay_rec'].values[0]),
            'fixed_rate': "{:.4f}%".format(df['fixed_rate'].values[0]*100),
            'ccy2': df['ccy2'].values[0],
            'notional': str(df['notional'].values[0]),
            'deal_tenornm': str(df['deal_tenornm'].values[0]),
            'trade_date': datetime.strptime(df['trade_date'].values[0], '%Y%m%d').strftime("%Y-%m-%d"),
            'eff_date': datetime.strptime(df['eff_date'].values[0], '%Y%m%d').strftime("%Y-%m-%d"),
            'mty_date': datetime.strptime(df['mty_date'].values[0], '%Y%m%d').strftime("%Y-%m-%d"),
            'cparty_name': df['cparty_name'].values[0]
        }

    else:
        dict = {'error': code + " not found"}
    return dict