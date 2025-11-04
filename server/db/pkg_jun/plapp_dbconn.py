from ficcserver_connect import *
import numpy as np
from server.db.ficc_sql import execute


def get_bond_px(tdate, code):
    query = \
        f'''
            select nvl(DIRTYPRICE, 0) AS VAL
            from if_bond_data
            where TDATE = '{tdate}' and CODE='{code}' AND DATASOURCE='KAP'
            '''
    try:
        return easily_used.request_query(query).values[0][0]
    except:
        return np.nan


def get_equity_p(tdate, code):
    query = \
        f'''
            select sum(position) AS VAL
            from FIC_EQTY_BOOK
            where TDATE = '{tdate}' and asset_code = '{code}'
            AND FUND_CODE IN (
            SELECT
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
            )
            '''
    try:
        return easily_used.request_query(query).values[0][0]
    except:
        return 0

def get_rcps_conv(tdate, code):
    query = \
        f'''
            select SUM(DEAL_QTY) AS VAL
            FROM MAC60T12
            where DEAL_DT = '{tdate}' and STD_STK_CODE = '{code}' AND TRDE_TP = 2
            AND C_FUND_CODE IN (
            SELECT
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
            )
            '''
    try:
        return easily_used.request_query(query).values[0][0]
    except:
        return 0

def get_yesterday_data(tdate, name):
    query = \
        f'''
            SELECT VAL
            FROM JUN_PL_ETCDATA
            WHERE TDATE = '{tdate}'
            AND NAME = '{name}'
            '''
    try:
        return easily_used.request_query(query).values[0][0]
    except:
        return 0


def delete_etcdata(tdate):
    query = f'''
    delete from JUN_PL_ETCDATA
    where tdate = '{tdate}'
    '''
    execute(query)


def export_etcdata(tdate, name, val):

    query = f"""
    INSERT INTO JUN_PL_ETCDATA (TDATE, NAME, VAL)
    VALUES ('{tdate}', '{name}', {val})
    """

    execute(query)
    server.conn.commit()