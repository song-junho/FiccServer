from server.lib import easily_used
import pandas as pd
import numpy as np
from server.lib import bb_client
from .config import fields
from . import model
from typing import List
from server.lib.asset_group_config import ASSET_GROUP_INFO
from server.lib.screen import Screener
from server.lib import easily_used
def fetch_tsy_benchmark():
    qeury = f"""
        select
            tenor,
            bond_code,
            bond_name,  
            issue_date,
            mty_date,
            roll_start,
            roll_end
        from 
            MMKT_TSY_BENCHMARK
        order by
            MTY_DATE
    """
    df = easily_used.request_query(qeury)

    df['issue_date'] = df['issue_date'].map(easily_used.fdate10).map(str)
    df['mty_date'] = df['mty_date'].map(easily_used.fdate10).map(str)
    df['roll_start'] = df['roll_start'].map(easily_used.fdate10).map(str)
    df['roll_end'] = df['roll_end'].map(easily_used.fdate10).map(str)

    return df.to_dict(orient="records")

def fetch_foreign_bond(tdate):
    qeury = f"""
        select  
            bond_code,
            ccy,
            name,
            utl_raw.cast_to_raw(issuer) as issuer,
            country,
            issue_date,
            mty_date,
            mty_type,
            cpn_type,
            cpn,
            reset_index,
            basic_spread*100 AS basic_spread,
            amt_standing,
            collat_type,
            rating,
            industry,
            market_issue,
            cpn_freq,
            day_cnt,
            gurantor,
            pricing_date,
            rtg_sp,
            rtg_moody,
            rtg_fitch,
            series,
            bb_ticker,
            bnchmrk_tsy_issue,
            issue_spread_bnchmrk,
            issuer_equity_ticker,
            round(issue_asw,5) issue_asw,
            is_add_report,
            update_date,
            cusip
        from mmkt_bl_bond_info
        where mty_date >= '{tdate}'
        
        order by nvl(update_date,'20200101') desc, issue_Date desc
    """
    df = easily_used.request_query(qeury)
    df["issuer"] = df["issuer"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    df['issue_date'] = df['issue_date'].map(easily_used.fdate10).map(str)
    df['mty_date'] = df['mty_date'].map(easily_used.fdate10).map(str)
    df['update_date'] = df['update_date'].map(easily_used.fdate10).map(str)
    df = df.replace({np.nan:None})

    return df.to_dict(orient="records")

def fetch_swap_trade(trade_date):
    qeury = f"""
        select
            'DB' as data_source,
            asset_code,
            asset_name,
            fund_code,
            trade_status,
            pay_rec,
            fixed_rate,
            ccy,
            ccy2,
            notional,
            deal_tenornm,
            trade_date,
            eff_date,
            mty_date,
            nom_mty_date,
            utl_raw.cast_to_raw(cparty_name) as cparty_name
        from 
            fic_swap_trade
        where
            trade_date = '{trade_date}'
        order by
            deal_seq
    """
    df = easily_used.request_query(qeury)

    df['eff_date'] = df['eff_date'].map(easily_used.fdate10).map(str)
    df['mty_date'] = df['mty_date'].map(easily_used.fdate10).map(str)
    df['nom_mty_date'] = df['nom_mty_date'].map(easily_used.fdate10).map(str)
    df["cparty_name"] = df["cparty_name"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)


    return df.to_dict(orient="records")

def fetch_request_bond_info(isin_codes):
    isin_list = isin_codes.split(',')
    if len(isin_codes) == 0:
        return 0

    if True:
        ls_db_res = fetch_sample(isin_list)
        ls_not_in_db = []
        if len(ls_db_res) != 0:
            ls_in_db = list(pd.DataFrame(ls_db_res)['bond_code'].values)
        else:
            ls_in_db = []

        for isin in isin_list:
            if isin not in ls_in_db:
                ls_not_in_db.append(isin)
        if len(ls_not_in_db) == 0:
            return ls_db_res
    if True:
        client = bb_client.BloombergClient()
        isin_list_for_bb = [x + '@cbbt Corp' for x in ls_not_in_db]
        df = client.get_data('END_POINT', isin_list_for_bb, list(fields.keys()), '')

        ls_bb_res = []
        for i in ls_not_in_db:
            temp_dict = {'data_source': 'NEW(블룸버그)'}
            df_isin = df[df['name'] == i]
            for key, item in fields.items():
                res = df_isin[df_isin['field'] == key].get('value').values
                if len(res) != 0:
                    if item in ['issue_date', 'mty_date', 'pricing_date']:
                        temp_dict[item] = str(res[0])
                    elif item in ['issue_spread_bnchmrk', 'basic_spread']:
                        temp_dict[item] = float(res[0])
                    else:
                        temp_dict[item] = res[0]
                else:
                    if item in ['issue_spread_bnchmrk', 'basic_spread']:
                        temp_dict[item] = None
                    else:
                        temp_dict[item] = ''
            ls_bb_res.append(temp_dict)

    return ls_db_res + ls_bb_res

def fetch_sample(isin_list):
    isin_list
    qeury = f"""
        select 
            'DB' as data_source,
            bond_code,
            ccy,
            name,
            utl_raw.cast_to_raw(issuer) as issuer,
            country,
            issue_date,
            mty_date,
            mty_type,
            cpn_type,
            cpn,
            reset_index,
            basic_spread*100 AS basic_spread,
            amt_standing,
            collat_type,
            rating,
            industry,
            market_issue,
            cpn_freq,
            day_cnt,
            gurantor,
            pricing_date,
            rtg_sp,
            rtg_moody,
            rtg_fitch,
            series,
            bb_ticker,
            bnchmrk_tsy_issue,
            issue_spread_bnchmrk,
            issuer_equity_ticker,
            round(issue_asw,5) issue_asw,
            is_add_report,
            update_date,
            cusip
        from mmkt_bl_bond_info
        where bond_code in {tuple(isin_list+ ['',''])}
    """
    df = easily_used.request_query(qeury)
    df["issuer"] = df["issuer"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    df['issue_date'] = df['issue_date'].map(easily_used.fdate10).map(str)
    df['mty_date'] = df['mty_date'].map(easily_used.fdate10).map(str)
    df['update_date'] = df['update_date'].map(easily_used.fdate10).map(str)
    df = df.replace({np.nan:None})

    return df.to_dict(orient="records")

def upsert_foreign_bond(rows: List[model.MmktBlBondInfo]):
    try:
        conn = easily_used.create_connection()
        for row in rows:
            sql = easily_used.upsert_data_sql("MMKT_BL_BOND_INFO", ['BOND_CODE'], conn)
            dict = row.dict()
            dict.pop('data_source')
            conn.cursor().execute(sql, dict)

            hacked_value = dict["issuer"].encode('euc-kr').hex().upper()
            conn.cursor().execute(f"UPDATE MMKT_BL_BOND_INFO SET ISSUER = UTL_RAW.CAST_TO_VARCHAR2('{hacked_value}') WHERE BOND_CODE = '{dict['bond_code']}'")
        conn.commit()
    except Exception as e:
        if conn:
            conn.rollback()
        raise e
    finally:
        if conn:
            conn.close()

def delete_foreign_bond(rows: List[model.MmktBlBondInfo]):
    try:
        conn = easily_used.create_connection()
        for row in rows:
            dict = row.dict()

            bond_code = dict["bond_code"]
            conn.cursor().execute(f"DELETE FROM MMKT_BL_BOND_INFO WHERE BOND_CODE = '{bond_code}'")
        conn.commit()
    except Exception as e:
        if conn:
            conn.rollback()
        raise e
    finally:
        if conn:
            conn.close()


def fetch_bond_list_for_option(tdate, bond_name, bond_code, group_types, etc_types):
    qeury = f"""
      select 
        i.bond_code, 
        utl_raw.cast_to_raw(i.bond_name) as bond_name, 
        i.issue_date, 
        i.mty_date, 
        nvl(i.TERM_OPT_TYPE,4) as TERM_OPT_TYPE, 
        opt.expected_mty_date,
        opt.update_date
      from fic_bond_info i
      left outer join
          ( 
            select *
            from (
                (select BOND_CODE, EXPECTED_MTY_DATE, update_date, RANK() OVER (PARTITION BY BOND_CODE ORDER BY update_date desc) as ORD
                  from fic_bond_option
                 ) 
             )
             where ORD = 1 
          ) opt on i.bond_code = opt.bond_code
      where mty_date >= '{tdate}'
      order by mty_date, issue_date, bond_name
    """
    df = easily_used.request_query(qeury)
    df["bond_name"] = df["bond_name"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    #한글 like는 쿼리에서 안먹힘. 아래처럼 처리해야 됨.

    df = df[df['bond_name'].str.contains(bond_name)]
    df = df[df['bond_code'].str.contains(bond_code)]

    group_type_list = group_types.split(',')
    etc_type_list = etc_types.split(',')
    # 종목 스크리너

    if group_types != '':
        ls = []
        ls_etc = []
        for typ in group_type_list:
            cls_screener = Screener(easily_used.get_prev_date())
            list_bond = cls_screener.get_combined_list(ASSET_GROUP_INFO[typ]['filter_type'])
            ls = ls + list_bond

        if etc_types != '':
            for typ in etc_type_list:
                cls_screener = Screener(easily_used.get_prev_date())
                list_bond = cls_screener.get_combined_list(ASSET_GROUP_INFO[typ]['filter_type'])
                ls_etc = ls_etc + list_bond
                ls = list(set(ls) & set(ls_etc))
        df = df[df['bond_code'].isin(ls)]

    df['issue_date'] = df['issue_date'].map(easily_used.fdate10).map(str)
    df['mty_date'] = df['mty_date'].map(easily_used.fdate10).map(str)
    df['expected_mty_date'] = df['expected_mty_date'].map(easily_used.fdate10).map(str)
    df['update_date'] = df['update_date'].map(str)
    mapping = {'1': 'CALL', '2': 'PUT', '3':'ETC', '4':''}
    df['term_opt_type'] = df['term_opt_type'].map(mapping).map(str)
    df = df.replace({np.nan: ''})
    df = df.replace({'None': ''})

    return df.to_dict(orient="records")

def insert_bond_option_schedule(rows: List[model.BondOptionInfo]):
    try:
        conn = easily_used.create_connection()
        for row in rows:
            dict = row.dict()
            tup = tuple([dict[i] for i in ['bond_code','expected_mty_date','update_date', 'is_cpn_schedule']])

            conn.cursor().execute(f"insert into fic_bond_option values {tup}")
            if dict['term_opt_type'] == "CALL":
                conn.cursor().execute(f"UPDATE FIC_BOND_INFO SET TERM_OPT_TYPE = 1 WHERE BOND_CODE = '{dict['bond_code']}'")
            elif dict['term_opt_type'] == "PUT":
                conn.cursor().execute(f"UPDATE FIC_BOND_INFO SET TERM_OPT_TYPE = 2 WHERE BOND_CODE = '{dict['bond_code']}'")
            else:
                conn.cursor().execute(f"UPDATE FIC_BOND_INFO SET TERM_OPT_TYPE = '' WHERE BOND_CODE = '{dict['bond_code']}'")

        conn.commit()
    except Exception as e:
        if conn:
            conn.rollback()
        raise e
    finally:
        if conn:
            conn.close()