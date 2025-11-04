from ficcserver_connect import *
from bds_calcrisk import Bds_CalcRisk
import numpy as np
import pickle
import jsql
import re
import bds_export


def pl_segment(sdate, edate, only_closed=True, only_total=False):
    if only_closed:
        ttime_filter = "TTIME = 'closed'"
    else:
        ttime_filter = "1=1"

    if only_total:
        type_filter = "ASSET_TYPE = 'TOTAL'"
    else:
        type_filter = "1=1"

    query = \
        f'''    
    SELECT
        TDATE, TTIME, CONFIG, SGMT, ASSET_TYPE, PLS_KRW
    FROM
        JUN_PL_SEGMENT
    WHERE
        TDATE BETWEEN '{sdate}' AND '{edate}'
        AND {ttime_filter}
        AND {type_filter}
    '''
    return easily_used.request_query(query)

def risk_theta(sdate, edate, fx_update=False):    # RP, MARKET RP 미반영
    # 1. CARRY and ROLLING
    query = \
        f'''    
    SELECT
        TDATE, FUND_CODE, (CASE ASSET_TYPE WHEN 'FEE' THEN ASSET_CODE ||'_FEE'
                            ELSE ASSET_CODE END) AS ID,
        RISK_CCY, RISK_TYPE, SUM(RISK_VALUE) AS RISK_VALUE
    FROM 
        FIC_THETA 
    WHERE
        TDATE >= '{sdate}' and TDATE <= '{edate}'
        AND RISK_TYPE in ('CARRY', 'ROLLING')
        AND FUND_CODE IN (
            SELECT
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
    GROUP BY TDATE, FUND_CODE, ASSET_TYPE, ASSET_CODE, RISK_CCY, RISK_TYPE
    '''
    df_1 = easily_used.request_query(query)
    df_1 = df_1[~df_1['id'].isin(['KR703949K031','KR350801GBB8'])]
    mapping = {'CARRY': 'CR', 'ROLLING': 'RL'}
    df_1['risk_id'] = df_1['risk_ccy'] + df_1['risk_type'].map(mapping) + '000T0Y'
    df_1 = df_1[['tdate', 'fund_code', 'id', 'risk_id', 'risk_value']]

    # 2. 본지점
    date_cls = easily_used.get_date_cls("KRW")

    query = \
        f'''    
    SELECT 
        TDATE, SUM(FUNDING_AMT) AS RISK_VALUE
    FROM 
        FIC_FUNDING_HOUSE
    WHERE 
        TDATE >= '{sdate}' and TDATE <= '{edate}'
    GROUP BY TDATE
    '''
    df_2 = easily_used.request_query(query)

    for i, row in df_2.iterrows():
        thisday = df_2.loc[i]['tdate']
        nextday = date_cls.day_add(pd.to_datetime(thisday), 1, 1).strftime('%Y%m%d')
        cvg = FicNumericPack().getcvg(pd.to_datetime(thisday), pd.to_datetime(nextday), 1)
        df_2.loc[i, 'risk_value'] = df_2.loc[i, 'risk_value'] * funding_rate(thisday) * cvg

    df_2['fund_code'] = 'N/A'
    df_2['id'] = 'FUNDING_HOUSE'
    df_2['risk_id'] = 'KRWCR000T0Y'

    # 3. CCP 조정이자 (임시)
    query = \
        f'''    
    SELECT 
        VALDATE AS TDATE, FUND_CODE, CCY, SUM(ADJUST_AMT) AS RISK_VALUE
    FROM 
        FIC_PL_ADJUST
    WHERE 
        VALDATE >= '{sdate}' and VALDATE <= '{edate}' AND CPARTY_FUND = 'CCP'
    GROUP BY VALDATE, FUND_CODE, CCY
    '''
    df_3 = easily_used.request_query(query)
    for i, row in df_3.iterrows():
        thisday = df_3.loc[i]['tdate']
        nextday = date_cls.day_add(pd.to_datetime(thisday), 1, 1).strftime('%Y%m%d')
        nextday2 = date_cls.day_add(pd.to_datetime(thisday), 2, 1).strftime('%Y%m%d')
        cvg1 = FicNumericPack().getcvg(pd.to_datetime(thisday), pd.to_datetime(nextday), 1)
        cvg2 = FicNumericPack().getcvg(pd.to_datetime(nextday), pd.to_datetime(nextday2), 1)
        df_3.loc[i, 'risk_value'] = df_3.loc[i, 'risk_value'] * cvg2 / cvg1
    df_3['id'] = 'CCP_ADJ'
    df_3['risk_id'] = 'KRWCR000T0Y'

    # 4. FX 포워드 (KRW, USD 제외)
    # ccy_list = ['EUR', 'JPY', 'CNH']
    # q_ = []
    # q_update = []
    # try:
    #     fx_theta_temp = pd.read_pickle("fx_theta_temp.pkl")
    # except (FileNotFoundError, EOFError, pickle.UnpicklingError):
    #     # 피클이 없거나 비었거나(EOFError) 깨졌으면 빈 DataFrame
    #     fx_theta_temp = pd.DataFrame(columns=['tdate'])
    #
    # for tdate in df_1['tdate'].drop_duplicates().values:
    #     df = fx_theta_temp.query('tdate == @tdate')
    #     if len(df) == 0 or fx_update:
    #         cls_calc_risk = Bds_CalcRisk(tdate)
    #         for ccy in ccy_list:
    #             df = cls_calc_risk.get_data("CARRY,ROLLING", "FX", "KRW", ccy)
    #             q_.append(df)
    #             q_update.append(df)
    #     else:
    #         q_.append(df)
    #
    # df_4 = pd.concat(q_).rename(columns={'asset_code': 'id'})
    #
    # if len(q_update) != 0:
    #     q_update.append(fx_theta_temp)
    #     pd.concat(q_update).to_pickle("fx_theta_temp.pkl")
    dates = []
    if not fx_update:
        query = \
            f'''
        SELECT DISTINCT(TDATE)
        FROM JUN_FX_THETA
        WHERE TDATE BETWEEN '{sdate}' AND '{edate}'
        '''
        dates = easily_used.request_query(query)['tdate'].values

    ccy_list = ['EUR', 'JPY', 'CNH']
    for tdate in df_1['tdate'].drop_duplicates().values:
        if tdate not in dates:
            cls_calc_risk = Bds_CalcRisk(tdate)
            for ccy in ccy_list:
                df = cls_calc_risk.get_data("CARRY,ROLLING", "FX", "KRW", ccy)
                if fx_update:
                    bds_export.delete_data("JUN_FX_THETA", tdate)
                bds_export.upload_data("JUN_FX_THETA", df)

    query = \
        f'''    
    SELECT
        TDATE, FUND_CODE, ASSET_CODE AS ID,
        RISK_CCY, RISK_TYPE, SUM(RISK_VALUE) AS RISK_VALUE
    FROM 
        JUN_FX_THETA
    WHERE
        TDATE >= '{sdate}' and TDATE <= '{edate}'
        AND RISK_TYPE in ('CARRY', 'ROLLING')
        AND FUND_CODE IN (
            SELECT
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
    GROUP BY TDATE, FUND_CODE, ASSET_TYPE, ASSET_CODE, RISK_CCY, RISK_TYPE
    '''
    df_4 = easily_used.request_query(query)

    if len(df_4) > 0:
        mapping = {'CARRY': 'CR', 'ROLLING': 'RL'}
        df_4['risk_id'] = df_4['risk_ccy'] + df_4['risk_type'].map(mapping) + '000T0Y'
        df_4 = df_4[['tdate', 'fund_code', 'id', 'risk_id', 'risk_value']]

    # 7. 대고객 RP
    query = \
        f'''    
    SELECT 
        TDATE, CRCD AS CCY, -SUM(0.01*REMN_AMT*(STPL_INTRT+ITGT_INRT)) AS RISK_VALUE
    FROM 
        FIC_RP_CUSTOMER
    WHERE
        TDATE BETWEEN '{sdate}' AND '{edate}'
    GROUP BY TDATE, CRCD
    '''
    df_7 = easily_used.request_query(query)
    df_7.loc[df_7['ccy'] == 'CNY', 'ccy'] = 'CNH'
    df_7['risk_id'] = df_7['ccy'] + 'CR000T0Y'
    df_7['fund_code'] = 'OI999'
    df_7['id'] = 'CUSTOMERRP' + df_7['ccy']
    for i, row in df_7.iterrows():
        thisday = df_7.loc[i]['tdate']
        nextday = date_cls.day_add(pd.to_datetime(thisday), 1, 1).strftime('%Y%m%d')
        cvg1 = FicNumericPack().getcvg(pd.to_datetime(thisday), pd.to_datetime(nextday), 1)
        df_7.loc[i, 'risk_value'] = df_7.loc[i, 'risk_value'] * cvg1

    df = pd.concat([df_1, df_2, df_3, df_4, df_7])
    df['date'] = df['tdate'].astype(int)
    return df[['date', 'fund_code', 'id', 'risk_id', 'risk_value']]\
        .groupby(['date', 'fund_code', 'id', 'risk_id']).sum().reset_index()

def risk_theta_marketrp(today):
    # 5. MARKETRP
    query = \
        f'''    
    SELECT 
        A.FNCD AS FUND_CODE, 'RP'||A.TR_DATE||A.TR_SRNO AS ID, B.CRCD AS CCY,
        TRUNC((FRCR_CCLS_MNRT+A.ADTN_MNRT)*FRCR_UNAS_NOMN_AMT/100/360,2) AS RISK_VALUE     
    FROM   SPT.TBFNBR001L00 A 
    LEFT OUTER JOIN SPT.TBFNBR005L00 B
                ON  A.TR_DATE = B.TR_DATE
                AND A.TR_SRNO = B.TR_SRNO
    WHERE  B.INT_CALC_STA_DATE <= '{today}'
      AND  B.INT_CALC_FIN_DATE > '{today}'
      AND  B.PRVS_DATE> '{today}'
      AND  A.FNCD IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE =352)
    '''
    df_5 = easily_used.request_query(query)
    df_5['date'] = today
    df_5['risk_id'] = df_5['ccy'] + 'CR000T0Y'
    date_cls = easily_used.get_date_cls("KRW")
    nextday = date_cls.day_add(pd.to_datetime(str(today)), 1, 1).strftime('%Y%m%d')
    cvg = FicNumericPack().getcvg(pd.to_datetime(str(today)), pd.to_datetime(nextday), 1) * 365
    df_5['risk_value'] = df_5['risk_value'] * cvg * (-1)

    return df_5[['date', 'fund_code', 'id', 'risk_id', 'risk_value']]\
        .groupby(['date', 'fund_code', 'id', 'risk_id']).sum().reset_index()

def risk_delta(sdate, edate):
    # 2. DELTA
    query = \
        f'''    
    SELECT
        TDATE, FUND_CODE, ASSET_CODE AS ID, RISK_CCY, RATE_ID, SUM(RISK_VALUE) AS RISK_VALUE
    FROM 
        FIC_CURVE_RISK
    WHERE
        TDATE >= '{sdate}' and TDATE <= '{edate}'
        AND RISK_TYPE = 'DELTA'
        AND RISK_VALUE <> 0
        AND FUND_CODE IN (
            SELECT
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
        AND ASSET_TYPE NOT IN ('LONGTERM_RP', 'REPO')
    GROUP BY TDATE, FUND_CODE, ASSET_CODE, RISK_CCY, RATE_ID
    '''
    df = easily_used.request_query(query)

    # KRWUSD3LSFR12M -> KRWUSD3LSFR1Y로 바꾸기
    mask = (df["rate_id"] == "KRWUSD3LSFR12M")
    df.loc[mask, 'rate_id'] = "KRWUSD3LSFR1Y"

    #CPSTB 는 KRWTSY 대신 KRWTSYM 사용
    mask = df['id'].str.startswith('KRZ')
    df.loc[mask, 'rate_id'] = df.loc[mask, 'rate_id'].str.replace('KRWTSY', 'KRWTSYM', regex=False)

    df['risk_value'] = df['risk_value'] * 10000     # DV01 -> 단위 맞추기
    df['date'] = df['tdate'].astype(int)
    return df[['date', 'fund_code', 'id', 'risk_ccy', 'rate_id', 'risk_value']]\
        .groupby(['date', 'fund_code', 'id', 'risk_ccy', 'rate_id']).sum().reset_index()


def sector_id(ccy):
    # 섹터 커브 id
    query = \
        f'''    
    SELECT
        MIN(TDATE) AS TDATE, CURVE_ID AS SECTOR_NAME
    FROM 
        MMKT_CURVE_MEMBER
    WHERE CCY = '{ccy}' AND CCY2 = '{ccy}'
        AND RATE_TYPE = 'BOND'
    GROUP BY CURVE_ID
    ORDER BY TDATE, CURVE_ID
    '''
    df = easily_used.request_query(query)
    df['sector_id'] = (df.index + 1).astype(str).str.zfill(3)
    return dict(zip(df['sector_name'], df['sector_id']))  # {'FINA+': '001', ...}

def eq_id(ccy, to_dict = True):
    if ccy == 'KRW':
        query = \
            f'''    
        SELECT
            ID_ISIN AS CURVE_ID
        FROM 
            MMKT_EQUITY_LIST
        WHERE
            UL_CURRENCY = 'KRW'
        ORDER BY UPDATE_DT, ID_ISIN
        '''
        df_1 = easily_used.request_query(query).drop_duplicates('curve_id').reset_index(drop=True)

        query = \
            f'''    
        SELECT
            B.ASSET_CODE AS CURVE_ID
        FROM
            MMKT_EQUITY_LIST A
        INNER JOIN
            FIC_EQTY_INFO B
        ON
            A.ID_ISIN = B.UL_CODE
            AND B.MTY_DATE > '20250401'
        WHERE
            A.UL_CURRENCY = 'KRW'
            AND B.ASSET_CODE <> B.UL_CODE
        ORDER BY B.MTY_DATE, A.UPDATE_DT, A.ID_ISIN
        '''
        df_2 = easily_used.request_query(query).drop_duplicates('curve_id').reset_index(drop=True)

        df = pd.concat([df_1, df_2])
        df['curve_code'] = (df.index + 1).astype(str).str.zfill(3)
        if to_dict:
            return dict(zip(df['curve_id'], df['curve_code']))  # {'KRxxx': '001', ...}
        else:
            return df


def fut_id(ccy, to_dict = True):
    # 국채, 미국채, 달러선물 id
    if ccy == 'KRW':
        query = \
            f'''    
        SELECT
            BOND_CODE AS CURVE_ID
        FROM 
            FIC_BOND_INFO
        WHERE ASSET_TYPE IN (4,5)
        ORDER BY ISSUE_DATE
        '''
        df = easily_used.request_query(query).drop_duplicates('curve_id').reset_index(drop=True)
        df['curve_code'] = (df.index + 1).astype(str).str.zfill(3)
        if to_dict:
            return dict(zip(df['curve_id'], df['curve_code']))  # {'KRxxx': '001', ...}
        else:
            return df
    if ccy == 'USD':
        query = \
            f'''    
        SELECT
            DISTINCT(CODE) AS CURVE_ID
        FROM 
            MMKT_BONDFUT_RM
        '''
        df = easily_used.request_query(query).sort_values('curve_id').reset_index(drop=True)
        df['curve_code'] = (df.index + 1).astype(str).str.zfill(3)
        if to_dict:
            return dict(zip(df['curve_id'], df['curve_code']))  # {'KRxxx': '001', ...}
        else:
            return df


def risk_fx_position(sdate, edate):
    # 3-1. FX 포지션_스팟    id = FXUSDSPOT
    query = \
        f'''    
    SELECT 
        TDATE, FUND_CODE, CCY AS RISK_CCY, SPOT_POSITION AS RISK_VALUE
    FROM
        FIC_CCY_BOOK
    WHERE
        TDATE >= '{sdate}' and TDATE <= '{edate}'
        AND FUND_CODE IN (
            SELECT
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
    '''
    df_1 = easily_used.request_query(query)
    df_1['id'] = 'FX' + df_1['risk_ccy'] + 'SPOT'

    # 3-2. FX 포지션_펀딩 스팟     id = FX_FSPOT
    query = \
        f'''    
    SELECT 
        TDATE, FUND_CODE, CCY AS RISK_CCY, SPOT_POSITION AS RISK_VALUE
    FROM
        FIC_FUNDING_SPOT
    WHERE
        TDATE >= '{sdate}' and TDATE <= '{edate}'
        AND FUND_CODE IN (
            SELECT
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
    '''
    df_2 = easily_used.request_query(query)
    df_2['id'] = 'FX' + df_2['risk_ccy'] + 'FUND'

    # 3-3. FX 포지션_포워드   id = asset_code
    query = \
        f'''    
    SELECT
        TDATE, FUND_CODE, CCY2 AS RISK_CCY, ASSET_CODE AS ID, CCY2_AMT_PV AS RISK_VALUE
    FROM
        FIC_CCY_VALUE
    WHERE
        TDATE >= '{sdate}' and TDATE <= '{edate}'
        AND CCY = 'KRW'
        AND FUND_CODE IN (
            SELECT 
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'    
        )
    '''
    df_3 = easily_used.request_query(query)

    # 3-4. FX 포지션_스왑
    query = \
        f'''    
    SELECT
        TDATE, FUND_CODE, CCY AS RISK_CCY, ASSET_CODE AS ID, SUM(LEG_PV+ACC_INT) AS RISK_VALUE
    FROM
        FIC_SWAP_VALUE
    WHERE
        TDATE >= '{sdate}' and TDATE <= '{edate}'
        AND CCY ^= 'KRW'
        AND FUND_CODE IN (
            SELECT 
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'    
        )
    GROUP BY TDATE, FUND_CODE, CCY, ASSET_CODE
    '''
    df_4 = easily_used.request_query(query)

    # 3-5. FX 포지션_채권, 기관RP, 선물
    query = \
        f'''    
    SELECT 
        TDATE, FUND_CODE, BOND_CODE AS ID, CCY AS RISK_CCY, EVAL_PL AS RISK_VALUE
    FROM 
        FIC_BOND_BOOK
    WHERE
        (NOTIONAL <> 0 OR EVAL_PL <> 0) 
        AND TDATE >= '{sdate}' and TDATE <= '{edate}'
        AND CCY ^= 'KRW'
        AND FUND_CODE IN (
            SELECT 
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
    '''
    df_5 = easily_used.request_query(query)

    # 3-6. FX 포지션_펀딩 -> funding_book_copy가 맞는건가..?
    query = \
        f'''    
    SELECT 
        TDATE, FUND_CODE, ASSET_CODE AS ID, CCY AS RISK_CCY, EVAL_PL AS RISK_VALUE
    FROM 
        FIC_FUNDING_BOOK
    WHERE
        FUNDING_AMT <> 0 
        AND TDATE >= '{sdate}' and TDATE <= '{edate}'
        AND CCY ^= 'KRW'
        AND FUND_CODE IN (
            SELECT 
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
    '''
    df_6 = easily_used.request_query(query)

    # 3-7. FX 포지션_대고객RP     id = CUSTOMERRP+'CCY'
    query = \
        f'''    
        SELECT PROS_DATE AS TDATE, CRCD AS RISK_CCY, FRCR_GNRL_INT * (-1) AS RISK_VALUE
        FROM   TBRTDA021L02_RE
        WHERE  PROS_DATE >= '{sdate}' and PROS_DATE <= '{edate}'
    '''
    df_7 = easily_used.request_query(query)
    df_7.loc[df_7['risk_ccy'] == 'CNY', 'risk_ccy'] = 'CNH'  # 이 테이블은 왠지 CNY라 되어 있음...
    df_7['id'] = 'CUSTOMERRP' + df_7['risk_ccy']
    df_7['fund_code'] = 'OI999'  # 확인 필요

    df = pd.concat([df_1, df_2, df_3, df_4, df_5, df_6, df_7])
    df['risk_id'] = df['risk_ccy'] + 'FX000M0Y'
    df['date'] = df['tdate'].astype(int)

    return df[['date', 'fund_code', 'id', 'risk_id', 'risk_value']]\
        .groupby(['date', 'fund_code', 'id', 'risk_id']).sum().reset_index()

def risk_fut(sdate, edate):
    # 기초자산 기반 선물 리스크 (여기서 나중에 다른 MTM RISK들을 빼주어야 함)
    query = \
        f'''
    SELECT
        A.TDATE, A.FUND_CODE, A.BOND_CODE AS ID,
        (CASE B.ASSET_TYPE WHEN 4 THEN A.NOTIONAL/100
                            WHEN 5 THEN A.NOTIONAL
                            WHEN 10 THEN A.NOTIONAL/100
                            ELSE 0 END) AS RISK_VALUE
    FROM 
        FIC_BOND_BOOK A
    LEFT OUTER JOIN
        FIC_BOND_INFO B
        ON A.BOND_CODE = B.BOND_CODE
    WHERE
        A.TDATE BETWEEN '{sdate}' AND '{edate}'
        AND B.ASSET_TYPE IN (4, 5, 10)
        AND A.NOTIONAL <> 0
        AND A.FUND_CODE IN (
            SELECT
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
    '''
    df = easily_used.request_query(query)
    df['date'] = df['tdate'].astype(int)
    df['risk_id'] = df['id']

    return df[['date', 'fund_code', 'id', 'risk_id', 'risk_value']] \
        .groupby(['date', 'fund_code', 'id', 'risk_id']).sum().reset_index()


def risk_eq(sdate, edate):
    query = \
        f'''
    SELECT A.TDATE, A.FUND_CODE, A.BOND_CODE AS ID, C.ID_ISIN AS RISK_ID, A.NOTIONAL AS RISK_VALUE
    FROM FIC_BOND_BOOK A
    INNER JOIN FIC_CONV_BOND_INFO B
    ON A.BOND_CODE = B.BOND_CODE
    INNER JOIN MMKT_EQUITY_LIST C
    ON B.EQTY_CODE = 'A' || C.UL_CODE
    WHERE 1=1
        AND A.TDATE BETWEEN '{sdate}' AND '{edate}'
        AND A.NOTIONAL <> 0
        AND A.FUND_CODE IN (
            SELECT
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
    '''
    df_1 = easily_used.request_query(query)
    df_1.loc[df_1['id'] == 'KR350801GBB8', 'risk_value'] *= 1.034e-05
    df_1.loc[df_1['id'] == 'KR703949K031', 'risk_value'] *= (1/150417)
    df_1.loc[df_1['id'] == 'KR6185751FA4', 'risk_value'] *= 5.0e-06

    #임시 -> 나중에 반드시 수정할 것
    # query = \
    #     f'''
    # SELECT A.TDATE, A.FUND_CODE, A.ASSET_CODE AS ID, A.ASSET_CODE AS RISK_ID, A.POSITION AS RISK_VALUE
    # FROM FIC_EQTY_BOOK A
    # WHERE 1=1
    #     AND A.TDATE BETWEEN '{sdate}' AND '{edate}'
    #     AND A.POSITION <> 0
    #     AND A.FUND_CODE IN (
    #         SELECT
    #             FUND_CODE
    #         FROM
    #             FIC_FUND_CODE
    #         WHERE
    #             DEP_TYPE = '352'
    #     )
    # '''
    query = \
        f'''
    SELECT A.TDATE, A.FUND_CODE, A.ASSET_CODE AS ID, b.ASSET_CODE AS RISK_ID, B.conversion_ratio * A.POSITION AS RISK_VALUE
    FROM FIC_EQTY_BOOK A
    left outer join
        fic_eqty_info b
    on a.asset_code = b.asset_code
    WHERE 1=1
        AND A.TDATE BETWEEN '{sdate}' AND '{edate}'
        AND A.POSITION <> 0
        AND A.FUND_CODE IN (
            SELECT
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
    '''
    df_2 = easily_used.request_query(query)

    df = pd.concat([df_1, df_2])
    df['date'] = df['tdate'].astype(int)

    return df[['date', 'fund_code', 'id', 'risk_id', 'risk_value']] \
        .groupby(['date', 'fund_code', 'id', 'risk_id']).sum().reset_index()

def mkt_vrate_close(sdate, edate):
    query = \
        f'''    
    SELECT
        TDATE, CCY2 AS RISK_CCY, RATEID AS RATE_ID, RATE AS MKT_VALUE
    FROM 
        FIC_CURVE_VRATE_NEW
    WHERE
        TDATE >= '{sdate}' and TDATE <= '{edate}'
    '''
    df = easily_used.request_query(query)
    df['date'] = df['tdate'].astype(int)

    # KRWUSD3LSFR12M -> KRWUSD3LSFR1Y로 바꾸기
    mask = (df["rate_id"] == "KRWUSD3LSFR12M")
    df.loc[mask, 'rate_id'] = "KRWUSD3LSFR1Y"

    # KRWTSYM (2년 초과 : 국고 / 2년 이하: 통안)
    m_any = df["rate_id"].str.startswith(("KRWTSY", "MSB"))
    df1 = df.loc[m_any, ["date", "risk_ccy", "rate_id", "mkt_value"]].copy()

    tenor = df1["rate_id"].str.extract(r'(?P<num>\d+)(?P<unit>[MY])$')
    if tenor.isna().any().any():
        bad = df1.loc[tenor.isna().any(axis=1), "rate_id"].unique()
        raise ValueError(f"만기 표기(끝의 nM/nY)를 찾지 못한 rate_id가 있습니다: {bad[:10]}"
                         + (" ..." if len(bad) > 10 else ""))

    num = tenor["num"].astype(int)
    unitM = tenor["unit"].eq("M")
    months = np.where(unitM, num, num * 12).astype(int)
    tenornm = tenor["num"] + tenor["unit"]

    is_tsy = df1["rate_id"].str.startswith("KRWTSY")
    is_msb = df1["rate_id"].str.startswith("MSB")
    mask_final = (is_tsy & (months > 24)) | (is_msb & (months <= 24))
    df1 = df1.loc[mask_final].copy()

    df1["rate_id"] = "KRWTSYM" + tenornm.loc[mask_final].values

    # FINAAA -> FINAA+와 동일한 값으로 부여
    m_any = df["rate_id"].str.startswith("FINAA+")
    df2 = df.loc[m_any, ["date", "risk_ccy", "rate_id", "mkt_value"]].copy()
    df2['rate_id'] = df2['rate_id'].str.replace("FINAA+", "FINAAA", regex=False)

    df = pd.concat([df, df1[["date", "risk_ccy", "rate_id", "mkt_value"]], df2], ignore_index=True)

    return df[['date', 'risk_ccy', 'rate_id', 'mkt_value']]

def mkt_fut_close(sdate, edate):
    query = \
        f'''
    WITH FUT_LIST AS (SELECT DISTINCT(BOND_CODE) FROM FIC_BOND_INFO WHERE MTY_DATE >= '{sdate}' AND ASSET_TYPE IN (4, 5))
    SELECT
        TDATE, CODE AS RISK_ID, DIRTYPRICE AS MKT_VALUE
    FROM 
        IF_BOND_DATA
    WHERE
        TDATE >= '{sdate}' and TDATE <= '{edate}'
        AND CODE IN (SELECT BOND_CODE FROM FUT_LIST)
    '''
    df_1 = easily_used.request_query(query)

    query = \
        f'''
    SELECT
        TDATE, CODE AS RISK_ID, ENDPRICE AS MKT_VALUE
    FROM 
        MMKT_BONDFUT_RM
    WHERE
        TDATE >= '{sdate}' and TDATE <= '{edate}'
    '''
    df_2 = easily_used.request_query(query)
    df_2['mkt_value'] = df_2['mkt_value'] // 1 + (df_2['mkt_value'] % 1) * 100 / 32

    df = pd.concat([df_1, df_2])
    df['date'] = df['tdate'].astype(int)
    return df[['date', 'risk_id', 'mkt_value']]

def mkt_eq_close(sdate, edate):
    # query = \
    #     f'''
    # WITH EQ_LIST AS (SELECT DISTINCT(EQTY_CODE) FROM FIC_CONV_BOND_INFO)
    # SELECT
    #     TRADE_DATE AS TDATE, ID_ISIN AS RISK_ID, PX_LAST AS MKT_VALUE
    # FROM
    #     MMKT_EQUITY
    # WHERE
    #     TRADE_DATE BETWEEN '{sdate}' AND '{edate}'
    #     AND 'A' || TICKER IN (SELECT EQTY_CODE FROM EQ_LIST)
    # '''
    query = \
        f'''
    SELECT
        A.TRADE_DATE AS TDATE, A.ID_ISIN AS RISK_ID, A.PX_LAST AS MKT_VALUE
    FROM 
        MMKT_EQUITY A
    LEFT JOIN MMKT_EQUITY_LIST B
        ON A.TICKER = B.UL_CODE
    WHERE
        A.TRADE_DATE BETWEEN '{sdate}' AND '{edate}'
        AND B.UL_CURRENCY = 'KRW'
    UNION
    SELECT TDATE, ID, PRICE AS MKT_VALUE
    FROM(
        SELECT A.TDATE, A.G_CODE AS ID, (A.MARKETPRICE/A.POSITION1)/B.CONVERSION_RATIO AS PRICE, ROW_NUMBER() OVER (PARTITION BY A.TDATE, A.G_CODE ORDER BY A.BUYORDER) AS RN
        FROM MAC60T00 A
        INNER JOIN FIC_EQTY_INFO B
        ON A.G_CODE = B.ASSET_CODE
        INNER JOIN MMKT_EQUITY_LIST C
        ON B.UL_CODE = C.ID_ISIN
        WHERE A.TDATE BETWEEN '{sdate}' AND '{edate}' AND A.POSITION1 <> 0 AND B.ASSET_TYPE = 1
        AND C.UL_CURRENCY = 'KRW'
        )
    WHERE RN = 1
    '''
    df = easily_used.request_query(query)

    df['date'] = df['tdate'].astype(int)
    return df[['date', 'risk_id', 'mkt_value']]

def mkt_ccy_basic(sdate, edate, fsdate):
    query = \
        f'''    
    SELECT
        TDATE, CCY2, BASIC AS MKT_VALUE
    FROM 
        MMKT_CCY_BASIC
    WHERE
        ((TDATE >= '{sdate}' and TDATE <= '{edate}') OR TDATE = '{fsdate}')
        AND CCY = 'KRW'
    '''
    df = easily_used.request_query(query)
    df['date'] = df['tdate'].astype(int)
    df['risk_id'] = df['ccy2'] + 'FX000M0Y'
    return df[['date', 'risk_id', 'mkt_value']]


def book_pl_daily(sdate, edate, fsdate):
    # 1. FX 스팟 거래   id = FXUSDSPOT / FXUSDFSET
    query = \
        f'''    
    SELECT
        TDATE, FUND_CODE, CCY, CCY2, -SUM(CCY_AMT) AS BOOK_PL_DAILY, SUM(NOTIONAL) AS BOOK_PL_DAILY2
    FROM
        FIC_CCY_TRADE
    WHERE
        TDATE >= '{sdate+1}' and TDATE <= '{edate}'
        AND TRADE_TYPE = 's'
        AND FUND_CODE IN (
            SELECT
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
    GROUP BY TDATE, FUND_CODE, CCY, CCY2
    '''
    df_1a = easily_used.request_query(query)
    df_1a['id'] = 'FX' + df_1a['ccy2'] + 'SPOT'
    query = \
        f'''    
    SELECT
        VALDATE AS TDATE, FUND_CODE, CCY, CCY2, -SUM(CCY_AMT) AS BOOK_PL_DAILY, SUM(NOTIONAL) AS BOOK_PL_DAILY2
    FROM
        FIC_CCY_TRADE
    WHERE
        VALDATE >= '{sdate+1}' and VALDATE <= '{edate}'
        AND TRADE_TYPE = 'f'
        AND FUND_CODE IN (
            SELECT
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
    GROUP BY VALDATE, FUND_CODE, CCY, CCY2
    '''
    df_1b = easily_used.request_query(query)
    df_1b['id'] = 'FX' + df_1b['ccy2'] + 'FSET'
    df_1 = pd.concat([df_1a, df_1b])
    df_1_1 = df_1[['tdate', 'fund_code', 'id', 'ccy', 'book_pl_daily']]
    df_1_2 = df_1[['tdate', 'fund_code', 'id', 'ccy2', 'book_pl_daily2']]
    df_1_2.columns = df_1_1.columns
    df_1 = pd.concat([df_1_1, df_1_2])
    # df_1 = df_1.sort_values(['fund_code', 'id', 'ccy', 'tdate']).groupby(['fund_code', 'id', 'ccy']).cumsum()

    # 2. FX 펀딩 스팟 -> 0

    # 4-2. 스왑 현금 흐름
    query = \
        f'''    
    SELECT 
        CF.TDATE, CF.FUND_CODE, CF.CPARTY_CODE AS ID, CF.CCY, SUM(CF.NOTIONAL) AS BOOK_PL_DAILY
    FROM 
        FIC_CASH_FLOW CF
        INNER JOIN FIC_SWAP_TRADE T
            ON CF.CPARTY_CODE = T.ASSET_CODE
    WHERE
        ((CF.TDATE BETWEEN '{sdate+1}' AND '{edate}') OR CF.TDATE = '{fsdate}')
        AND CF.BOOK_TYPE <> 3
        AND T.FUND_CODE IN (
            SELECT
                FUND_CODE 
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
    GROUP BY CF.TDATE, CF.FUND_CODE, CF.CPARTY_CODE, CF.CCY
    '''
    df_4 = easily_used.request_query(query)

    # 5-2. 채권, 기관간 RP, 선물 non-KRW TRD_PL
    query = \
        f'''    
    WITH BOND_LIST AS (
        SELECT BOND_CODE
        FROM FIC_BOND_BOOK
        WHERE TDATE BETWEEN '{sdate}' AND '{edate}'
          AND (NOTIONAL <> 0 OR EVAL_PL <> 0)
          AND CCY ^= 'KRW'
          AND FUND_CODE IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)
    
        UNION
    
        SELECT BOND_CODE
        FROM FIC_BOND_TRADE
        WHERE TDATE >= '{sdate}' AND TDATE <= '{edate}'
          AND NOTIONAL <> 0
          AND CCY ^= 'KRW'
          AND FUND_CODE IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)
        )
    SELECT A.TDATE, A.FUND_CODE, A.CPARTY_CODE AS ID, A.CCY2 AS CCY, SUM(A.CCY_AMT/FX.BASIC) AS BOOK_PL_DAILY
    FROM FIC_CCY_TRADE A
    LEFT OUTER JOIN MMKT_CCY_BASIC FX
        ON FX.TDATE = A.TDATE
        AND FX.CCY = 'KRW'
        AND FX.CCY2 = A.CCY2
    WHERE
        A.TDATE BETWEEN '{sdate+1}' AND '{edate}'
        AND A.CPARTY_CODE IN (SELECT BOND_CODE FROM BOND_LIST)
        AND A.TRADE_SOURCE <> 6
        AND A.FUND_CODE IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)
    GROUP BY A.TDATE, A.FUND_CODE, A.CPARTY_CODE, A.CCY2
    '''
    df_5 = easily_used.request_query(query)

    # 9. CCP 조정이자   id = CCP_ADJ
    query = \
        f'''    
    SELECT 
        VALDATE AS TDATE, FUND_CODE, CCY, SUM(ADJUST_AMT) AS BOOK_PL_DAILY
    FROM 
        FIC_PL_ADJUST
    WHERE 
        VALDATE >= '{sdate+1}' and VALDATE <= '{edate}'
    GROUP BY VALDATE, FUND_CODE, CCY
    '''
    df_9 = easily_used.request_query(query)
    df_9['id'] = 'CCP_ADJ'

    # 11. 거래 / 대차비용     id = COST_TYPE
    query = \
        f'''    
    SELECT
        TDATE, FUND_CODE, DES AS ID, CCY, SUM(AMOUNT) AS BOOK_PL_DAILY
    FROM
        FIC_PL_COST
    WHERE
        TDATE >= '{sdate+1}' and TDATE <= '{edate}'
        AND FUND_CODE IN (
            SELECT 
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
    GROUP BY TDATE, FUND_CODE, DES, CCY
    '''
    df_11 = easily_used.request_query(query)
    df_11['id'] = df_11['id'] + '_FEE'

    # 12. CP 발행     id = BOND_CODE
    query = \
        f'''
    SELECT
        TDATE, FUND_CODE, BOND_CODE AS ID, FUNDING_COST AS BOOK_PL_DAILY
    FROM
        FIC_CP_FUNDING_COST
    WHERE
        TDATE BETWEEN '{sdate+1}' AND '{edate}'
        AND FUND_CODE IN (
            SELECT 
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
    '''
    df_12 = easily_used.request_query(query)
    df_12['ccy'] = 'KRW'

    df = pd.concat([df_1, df_4, df_5, df_9, df_11, df_12])
    df['date'] = df['tdate'].astype(int)
    return df[['date', 'fund_code', 'id', 'ccy', 'book_pl_daily']]

def book_pl_cum(sdate, edate, fsdate):
    # 3. 포워드    id = asset_code
    query = \
        f'''    
    SELECT
        TDATE, FUND_CODE, CCY, CCY2, ASSET_CODE AS ID, CCY_AMT_PV AS BOOK_PL_CUM, CCY2_AMT_PV AS BOOK_PL_CUM2
    FROM
        FIC_CCY_VALUE
    WHERE
        ((TDATE >= '{sdate}' and TDATE <= '{edate}') OR TDATE = '{fsdate}')
        AND CCY = 'KRW'
        AND FUND_CODE IN (
            SELECT 
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'    
        )
    '''
    df_3 = easily_used.request_query(query)
    df_3_1 = df_3[['tdate', 'fund_code', 'id', 'ccy', 'book_pl_cum']]
    df_3_2 = df_3[['tdate', 'fund_code', 'id', 'ccy2', 'book_pl_cum2']]
    df_3_2.columns = df_3_1.columns
    df_3 = pd.concat([df_3_1, df_3_2])

    # 4. 스왑 - 현금 흐름 제외     id = asset_code
    query = \
        f'''    
    SELECT
        TDATE, FUND_CODE, ASSET_CODE AS ID, CCY, SUM(LEG_PV+ACC_INT) AS BOOK_PL_CUM
    FROM
        FIC_SWAP_VALUE
    WHERE
        ((TDATE >= '{sdate}' and TDATE <= '{edate}') OR TDATE = '{fsdate}')
        AND FUND_CODE IN (
            SELECT 
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'    
        )
    GROUP BY TDATE, FUND_CODE, ASSET_CODE, CCY
    '''
    df_4 = easily_used.request_query(query)

    # 5. 채권, 기관간 RP, 선물     id = bond_code
    ## KRW가 아닌 자산의 TRD_PL은 ccy_trade에서 가져옴
    query = \
        f'''    
    SELECT
        TDATE, FUND_CODE, BOND_CODE AS ID, CCY, (EVAL_PL + 
        CASE CCY WHEN 'KRW' THEN NVL(TRD_PL,0)
                            ELSE 0 END
        ) AS BOOK_PL_CUM
    FROM
        FIC_BOND_BOOK
    WHERE
        TDATE >= '{sdate}' and TDATE <= '{edate}'
        AND FUND_CODE IN (
            SELECT 
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
    '''
    df_5 = easily_used.request_query(query)

    # 6. 펀딩     id = asset_code  -> TRD_PL, TRD_PL_BASE 차이가 뭔지도 모르겠고 왜 얘는 KRW인지..
    query = \
        f'''    
    SELECT 
        TDATE, FUND_CODE, ASSET_CODE AS ID, CCY, (EVAL_PL + TRD_PL) AS BOOK_PL_CUM
    FROM 
        FIC_FUNDING_BOOK
    WHERE
        ((TDATE >= '{sdate}' and TDATE <= '{edate}') OR TDATE = '{fsdate}')
        AND FUND_CODE IN (
            SELECT 
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
    '''
    df_6 = easily_used.request_query(query)

    # 7. 대고객RP id = CUSTOMERRP+'CCY'
    query = \
        f'''    
    SELECT 
        TDATE, SALES_FEE+EVAL_PL+TRD_PL AS BOOK_PL_CUM
    FROM 
        FIC_RP_COST
    WHERE 
        TDATE >= '{sdate}' and TDATE <= '{edate}'
    '''
    df_7 = easily_used.request_query(query)
    df_7['id'] = 'CUSTOMERRPKRW'
    df_7['ccy'] = 'KRW'
    df_7['fund_code'] = 'OI999'  # 확인 필요

    # 8. 본지점    id = FUNDING_HOUSE
    query = \
        f'''    
    SELECT 
        TDATE, SUM(FUNDING_COST) AS BOOK_PL_CUM
    FROM 
        FIC_FUNDING_HOUSE
    WHERE 
        TDATE >= '{sdate}' and TDATE <= '{edate}'
    GROUP BY TDATE
    '''
    df_8 = easily_used.request_query(query)
    df_8['fund_code'] = 'N/A'
    df_8['id'] = 'FUNDING_HOUSE'
    df_8['ccy'] = 'KRW'

    # 10. 주식 / 주식 선물    id = asset_code
    query = \
        f'''    
    SELECT
        TDATE, FUND_CODE, ASSET_CODE AS ID, CCY, SUM(EVAL_AMT - BOOK_AMT + TRD_PL) AS BOOK_PL_CUM
    FROM
        FIC_EQTY_BOOK
    WHERE
        TDATE >= '{sdate}' and TDATE <= '{edate}'
        AND FUND_CODE IN (
            SELECT 
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
    GROUP BY TDATE, FUND_CODE, ASSET_CODE, CCY
    '''
    df_10 = easily_used.request_query(query)

    df = pd.concat([df_3, df_4, df_5, df_6, df_7, df_8, df_10])
    df['date'] = df['tdate'].astype(int)
    return df[['date', 'fund_code', 'id', 'ccy', 'book_pl_cum']]


def book_pl_otc(sdate, edate, fsdate):
    # 스왑
    query = \
        f'''
    select A.TDATE, B.FUND_CODE, A.ASSET_CODE AS ID, A.VALUE_AMT AS BOOK_PL_OTC
    FROM OTC_PL A
    INNER JOIN FIC_SWAP_TRADE B
    ON A.ASSET_CODE = B.ASSET_CODE
    WHERE ((A.TDATE BETWEEN '{sdate}' AND '{edate}') OR A.TDATE = '{fsdate}')
    AND B.FUND_CODE IN (
                SELECT 
                    FUND_CODE
                FROM
                    FIC_FUND_CODE
                WHERE
                    DEP_TYPE = '352'    
            )
    '''
    df_1 = easily_used.request_query(query)
    # FX
    query = \
        f'''
     SELECT A.STND_DATE AS TDATE, B.ASSET_CODE AS ID, A.WNCR_VLTN_PRLS_AMT AS BOOK_PL_OTC, B.FUND_CODE
     FROM TBFNXM007L00 A
     INNER JOIN FIC_CCY_TRADE_ID B
     ON B.REF_CODE = A.ISCD
     WHERE ((A.STND_DATE BETWEEN '{sdate}' AND '{edate}') OR A.STND_DATE = '{fsdate}')
     AND FUND_CODE IN 
     (
    SELECT 
        FUND_CODE
    FROM
        FIC_FUND_CODE
    WHERE
        DEP_TYPE = '352'    
    )
    '''
    df_2 = easily_used.request_query(query)

    df = pd.concat([df_1, df_2])
    df['date'] = df['tdate'].astype(int)
    return df[['date', 'fund_code', 'id', 'book_pl_otc']]


def book_pl_vbond(sdate, edate, fsdate):
    query = \
        f'''    
    SELECT 
        A.TDATE, A.FUND_CODE, A.ASSET_CODE AS ID, A.CCY, (A.EVAL_PL + A.TRD_PL) AS BOOK_PL_FICC
    FROM 
        FIC_FUNDING_BOOK_COPY A
    LEFT OUTER JOIN
        FIC_FUNDING_BOOK B
    ON A.TDATE = B.TDATE AND A.ASSET_CODE = B.ASSET_CODE AND A.FUND_CODE = B.FUND_CODE
    WHERE
        ((A.TDATE BETWEEN '{sdate}' AND '{edate}') OR A.TDATE = '{fsdate}')
        AND ((A.EVAL_PL <> B. EVAL_PL) OR (A.TRD_PL <> B.TRD_PL))
        AND A.FUND_CODE IN (
            SELECT 
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
    '''
    df = easily_used.request_query(query)
    df['date'] = df['tdate'].astype(int)
    return df[['date', 'fund_code', 'id', 'ccy', 'book_pl_ficc']]

def funding_rate(valdate):

    query = f'''
    SELECT (CASE WHEN AVG(AVG_R.AVG_R) <= AVG(ACT_FUNGIND_R.AVG_R) THEN AVG(ACT_FUNGIND_R.AVG_R)/100
            ELSE AVG(AVG_R.AVG_R)/100
       END) AS FUNDING_RATE
    FROM   (
            SELECT D.CODE_NAME AS R_NAME,
                   AVG(R.CRCL_STND_MNRT) AS AVG_R,
                   'XY' AS JOIN_RULER

            FROM   TBFNBA020I00 R

            LEFT OUTER JOIN DEF_OF_COLUMN D
                    ON D.CODE_TABLE = 'TBFNBA020I00'
                    AND D.CODE = R.PRMR_BOND_MNRT_CLS_CODE

            WHERE  R.PRMR_BOND_MNRT_CLS_CODE IN ('01','04','13')
              AND  R.STND_DATE >= '{valdate}'
              AND  R.STND_DATE <= '{valdate}'

            GROUP BY D.CODE_NAME

            UNION

            SELECT CURVE_ID AS R_NAME,
                   AVG(MID)*100 AS AVG_R,
                   'XY' AS JOIN_RULER
            FROM   MMKT_RATE
            WHERE  CURVE_ID = 'KORIBOR'
              AND  TDATE >= '{valdate}'
              AND  TDATE <= '{valdate}'

            GROUP BY CURVE_ID
           ) AVG_R

    LEFT OUTER JOIN (       
                    SELECT D.CODE_NAME AS R_NAME,
                           AVG(R.CRCL_STND_MNRT) AS AVG_R,
                           'XY' AS JOIN_RULER
                    FROM   TBFNBA020I00 R

                    LEFT OUTER JOIN DEF_OF_COLUMN D
                            ON D.CODE_TABLE = 'TBFNBA020I00'
                            AND D.CODE = R.PRMR_BOND_MNRT_CLS_CODE

                    WHERE  R.PRMR_BOND_MNRT_CLS_CODE = '13'
                      AND  R.STND_DATE >= '{valdate}'
                      AND  R.STND_DATE <= '{valdate}'

                    GROUP BY D.CODE_NAME
                    ) ACT_FUNGIND_R
            ON ACT_FUNGIND_R.JOIN_RULER = AVG_R.JOIN_RULER
    '''
    funding_rate = read_sql(query, server.conn)["FUNDING_RATE"].values[0]

    return funding_rate


def info_bond(sdate, edate):
    query = \
    f'''
    WITH BOND_LIST AS (
    SELECT BOND_CODE
    FROM FIC_BOND_BOOK
    WHERE TDATE BETWEEN '{sdate}' AND '{edate}'
      AND (NOTIONAL <> 0 OR EVAL_PL <> 0)
      AND FUND_CODE IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)

    UNION

    SELECT BOND_CODE
    FROM FIC_BOND_TRADE
    WHERE TDATE > '{sdate}' AND TDATE <= '{edate}'
      AND NOTIONAL <> 0
      AND FUND_CODE IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)
    )
    SELECT A.*, utl_raw.cast_to_raw(A.BOND_NAME) AS BOND_NAME_TEMP, 
            utl_raw.cast_to_raw(A.ISSUER_NAME) AS ISSUER_NAME_TEMP, C.CURVE_ID,
            utl_raw.cast_to_raw(C.CURVE_ID_NM) AS CURVE_ID_NM_TEMP,
            utl_raw.cast_to_raw(A.BOND_SECTOR_NAME) AS BOND_SECTOR_NAME_TEMP
    FROM FIC_BOND_INFO A
    LEFT OUTER JOIN MMKT_BOND_CURVE_NEW C ON C.CURVE_ID_KBP = A.BOND_SECTOR
    WHERE A.BOND_CODE IN (
        SELECT BOND_CODE FROM BOND_LIST)
    '''
    df = easily_used.request_query(query)
    df["bond_name"] = df["bond_name_temp"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    df["issuer_name"] = df["issuer_name_temp"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    df["curve_id_nm"] = df["curve_id_nm_temp"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    df["bond_sector_name"] = df["bond_sector_name_temp"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    conditions = [
        (df['asset_type'] == 1),
        (df['asset_type'] == 2),
        (df['asset_type'] == 4),
        (df['asset_type'] == 5),
        (df['asset_type'] == 6),
        (df['asset_type'] == 7),
        (df['asset_type'] == 8),
        (df['asset_type'] == 10),
        (df['asset_type'] == 11)
    ]
    choices = ['BOND', 'CPSTB', 'KRWFUT', 'DOLLARFUT', 'DEPO', 'DL', 'DL', 'USDFUT', 'FUNDING']
    df['type'] = np.select(conditions, choices, default='BONDETC')
    df['sector'] = df['curve_id']

    #신보 ABS
    mask = (df['bond_sector'] == 'F111')
    df.loc[mask, 'sector'] = 'SBABS'

    # MBS
    mask = (df['bond_sector'] == 'F141')
    df.loc[mask, 'sector'] = 'MBS'

    #사모는 앞에 P 추가
    mask = df['curve_id_nm'].str.contains("사모", na=False)
    df.loc[mask, 'sector'] = 'P_' + df.loc[mask, 'sector'].fillna("")

    #EXOTIC은 앞에 E 추가
    query = \
    f'''
    SELECT ASSET_CODE
    FROM FIC_EXOTIC_PRODUCT
    '''
    exotics = easily_used.request_query(query)['asset_code'].values
    mask = df['bond_code'].isin(exotics)
    df.loc[mask, 'sector'] = 'E_' + df.loc[mask, 'sector'].fillna("")

    df.loc[df['sector'].isna(), 'sector'] = df.loc[df['sector'].isna(), 'bond_sector']
    df.loc[df['type'] == 'FUNDING', 'sector'] = 'MARKETRP'
    df.loc[df['sector'].isna(), 'sector'] = df.loc[df['sector'].isna(), 'type']
    df['id_ccy'] = df['bond_ccy']
    df = df.query('type != "BONDETC"')
    return df.drop(columns=["bond_name_temp", "issuer_name_temp", "curve_id_nm_temp", "bond_sector_name_temp"])\
        .rename(columns={'bond_code': 'id', 'bond_name': 'asset_name'})


def info_swap(sdate):
    query = \
        f'''
    SELECT A.*, utl_raw.cast_to_raw(A.ASSET_NAME) AS ASSET_NAME_TEMP, 
            utl_raw.cast_to_raw(A.CPARTY_NAME) AS CPARTY_NAME_TEMP
    FROM FIC_SWAP_TRADE A
    WHERE MTY_DATE >= '{sdate}' 
    '''
    df = easily_used.request_query(query)
    df["asset_name"] = df["asset_name_temp"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    df["cparty_name"] = df["cparty_name_temp"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    conditions = [
        (df['trade_type'] == 0),
        (df['trade_type'] == 1),
        (df['trade_type'] == 2),
        (df['trade_type'] == 3),
        (df['trade_type'] == 4),
        (df['trade_type'] == 6),
        (df['trade_type'] == 7),
        (df['trade_type'] == 8),
        (df['trade_type'] == 16),
    ]
    choices = ['IRS', 'CRS', 'CRS', 'IRS', 'IRS', 'SWAPTION', 'CDS', 'IROPTION', 'FXOPT']
    df['type'] = np.select(conditions, choices, default='SWAPETC')
    conditions = [
        (df['pay_rec'] == -1),
        (df['pay_rec'] == 1),
    ]
    choices = ['PAY', 'REC']
    df['sector'] = np.select(conditions, choices, default='XXX')
    df['id_ccy'] = df['ccy2']
    df = df.query('type != "SWAPETC"')
    return df.drop(columns=["asset_name_temp", "cparty_name_temp"]).rename(columns={'asset_code': 'id'})


def info_fx_fwd(sdate):
    query = \
        f'''
    SELECT A.*, utl_raw.cast_to_raw(A.ASSET_CODE) AS ASSET_CODE_TEMP, 
            utl_raw.cast_to_raw(A.CPARTY_NAME) AS CPARTY_NAME_TEMP
    FROM FIC_CCY_TRADE A
    WHERE VALDATE >= '{sdate}' AND TRADE_TYPE = 'f'
    '''
    df = easily_used.request_query(query)
    df["asset_code"] = df["asset_code_temp"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    df["cparty_name"] = df["cparty_name_temp"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    df["type"] = 'FXFWD'
    conditions = [
        (df['sell_buy'] == -1),
        (df['sell_buy'] == 1),
    ]
    choices = ['S', 'B']
    df['sector'] = np.select(conditions, choices, default='XXX')
    df['sector'] = 'FX' + df['ccy2'] + 'FWD' + df['sector']
    df['asset_name'] = '선물환'
    df['id_ccy'] = df['ccy2']
    return df.drop(columns=["asset_code_temp", "cparty_name_temp"]).rename(columns={'asset_code': 'id'})


def info_eqty(sdate, edate):
    query = \
        f'''
    WITH ASSET_LIST AS (
    SELECT ASSET_CODE
    FROM FIC_EQTY_BOOK
    WHERE TDATE BETWEEN '{sdate}' AND '{edate}'
      AND POSITION <> 0
      AND FUND_CODE IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)

    UNION

    SELECT ASSET_CODE
    FROM FIC_EQTY_TRADE
    WHERE TDATE > '{sdate}' AND TDATE <= '{edate}'
      AND POSITION <> 0
      AND FUND_CODE IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)
    )
    SELECT A.*, utl_raw.cast_to_raw(A.ASSET_NAME) AS ASSET_NAME_TEMP, 
            utl_raw.cast_to_raw(A.CPARTY_NAME) AS CPARTY_NAME_TEMP
    FROM FIC_EQTY_INFO A
    WHERE A.ASSET_CODE IN (
        SELECT ASSET_CODE FROM ASSET_LIST)
    '''
    df = easily_used.request_query(query)
    df["asset_name"] = df["asset_name_temp"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    df["cparty_name"] = df["cparty_name_temp"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    conditions = [
        (df['asset_type'] == 1),
        (df['asset_type'] == 2),
        (df['asset_type'] == 3),
        (df['asset_type'] == 4) & (df['cparty_name'] == '장내주식')
    ]
    choices = ['EQFUT', 'EQOPT', 'EQOPT', 'EQUITY']
    df['type'] = np.select(conditions, choices, default='EQETC')
    df['sector'] = df['type']
    df['id_ccy'] = df['ccy']
    df = df.query('type != "EQETC"')
    return df.drop(columns=["asset_name_temp", "cparty_name_temp"]).rename(columns={'asset_code': 'id'})


def info_funding(sdate, edate, fsdate):
    query = \
        f'''
    SELECT *
    FROM (
        SELECT a.*, utl_raw.cast_to_raw(A.ASSET_NAME) AS ASSET_NAME_TEMP,
               ROW_NUMBER() OVER (PARTITION BY ASSET_CODE ORDER BY TDATE) AS RN
        FROM FIC_FUNDING_BOOK A
        WHERE ((A.TDATE BETWEEN '{sdate}' AND '{edate}') OR A.TDATE = '{fsdate}')
    )
    WHERE RN = 1
    '''
    df = easily_used.request_query(query).drop(columns=["rn"])
    df["asset_name"] = df["asset_name_temp"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    df['type'] = "VBOND"
    df['sector'] = "VBOND"
    df['id_ccy'] = df['ccy']
    return df.drop(columns=["asset_name_temp"]).rename(columns={'asset_code': 'id'})


def info_fee(sdate, edate):
    query = \
        f'''
    SELECT *
    FROM (
        SELECT a.*,
               ROW_NUMBER() OVER (PARTITION BY DES ORDER BY TDATE) AS RN
        FROM FIC_PL_COST a
        WHERE TDATE BETWEEN '{sdate}' AND '{edate}'
    )
    WHERE RN = 1
    '''
    df = easily_used.request_query(query).drop(columns=["rn"])
    df['id'] = df['des'] + '_FEE'
    df['type'] = 'FEE'
    df['sector'] = df['cost_type']
    df['asset_name'] = '거래비용'
    df['id_ccy'] = df['ccy']
    df = df.drop_duplicates(subset='id')
    return df.drop(columns=["amount"])


def info_cp_funding():
    query = \
        f'''
    SELECT A.*, utl_raw.cast_to_raw(A.BOND_NAME) AS BOND_NAME_TEMP
    FROM FIC_CP_FUNDING A
    '''
    df = easily_used.request_query(query)
    df["bond_name"] = df["bond_name_temp"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    df['type'] = "INTERNAL"
    df['sector'] = "CP_FUNDING"
    df['id_ccy'] = 'KRW'
    return df.drop(columns=["bond_name_temp"]).rename(columns={'bond_code': 'id', 'bond_name': 'asset_name'})


def deal_newdeal(sdate, edate):

    # 1. NEWDEAL: FX 스팟 거래   id = FXUSDSPOT / FXUSDFSET
    query = \
        f'''    
    SELECT
        TDATE, FUND_CODE, CCY, CCY2, -SUM(CCY_AMT) AS NEWDEAL, SUM(NOTIONAL) AS NEWDEAL2
    FROM
        FIC_CCY_TRADE
    WHERE
        TDATE >= '{sdate}' and TDATE <= '{edate}'
        AND TRADE_TYPE = 's'
        AND FUND_CODE IN (
            SELECT
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
    GROUP BY TDATE, FUND_CODE, CCY, CCY2
    '''
    df_1a = easily_used.request_query(query)
    df_1a['id'] = 'FX' + df_1a['ccy2'] + 'SPOT'
    query = \
        f'''    
    SELECT
        VALDATE AS TDATE, FUND_CODE, CCY, CCY2, ASSET_CODE AS ID, SUM(CCY_AMT) AS NEWDEAL, -SUM(NOTIONAL) AS NEWDEAL2
    FROM
        FIC_CCY_TRADE
    WHERE
        VALDATE >= '{sdate}' and VALDATE <= '{edate}'
        AND TRADE_TYPE = 'f'
        AND FUND_CODE IN (
            SELECT
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
    GROUP BY VALDATE, FUND_CODE, CCY, CCY2, ASSET_CODE
    '''
    df_1b = easily_used.request_query(query)

    if len(df_1b) > 0:
        df_1c = df_1b.groupby(['tdate', 'fund_code', 'ccy', 'ccy2'])[['newdeal', 'newdeal2']].sum().reset_index()
        df_1c['id'] = 'FX' + df_1c['ccy2'] + 'FSET'
        df_1c['newdeal'] = df_1c['newdeal'] * (-1)
        df_1c['newdeal2'] = df_1c['newdeal2'] * (-1)
        df_1 = pd.concat([df_1a, df_1b, df_1c])
    else:
        df_1 = df_1a
    df_1_1 = df_1[['tdate', 'fund_code', 'id', 'ccy', 'newdeal']]
    df_1_2 = df_1[['tdate', 'fund_code', 'id', 'ccy2', 'newdeal2']]
    df_1_2.columns = df_1_1.columns
    df_1 = pd.concat([df_1_1, df_1_2])

    # 3. 포워드    id = asset_code
    query = \
        f'''    
    SELECT
        A.TDATE, A.FUND_CODE, A.CCY, A.CCY2, A.ASSET_CODE AS ID, A.CCY_AMT_PV AS NEWDEAL, A.CCY2_AMT_PV AS NEWDEAL2
    FROM
        FIC_CCY_VALUE A
    LEFT OUTER JOIN FIC_CCY_TRADE B
        ON A.ASSET_CODE = B.ASSET_CODE
    WHERE
        A.TDATE >= '{sdate}' and A.TDATE <= '{edate}'
        AND A.CCY = 'KRW'
        AND A.TDATE = B.TDATE
        AND A.FUND_CODE IN (
            SELECT 
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'    
        )
    '''
    df_3 = easily_used.request_query(query)
    df_3_1 = df_3[['tdate', 'fund_code', 'id', 'ccy', 'newdeal']]
    df_3_2 = df_3[['tdate', 'fund_code', 'id', 'ccy2', 'newdeal2']]
    df_3_2.columns = df_3_1.columns
    df_3 = pd.concat([df_3_1, df_3_2])

    # 4. NEWDEAL: 스왑
    query = \
        f'''    
    SELECT
        A.TDATE, A.FUND_CODE, A.ASSET_CODE AS ID, A.CCY, SUM(A.LEG_PV+A.ACC_INT) AS NEWDEAL
    FROM
        FIC_SWAP_VALUE A
    LEFT OUTER JOIN FIC_SWAP_TRADE B
        ON A.ASSET_CODE = B.ASSET_CODE
    WHERE
        A.TDATE BETWEEN '{sdate}' AND '{edate}'
        AND A.TDATE = B.TRADE_DATE
        AND A.FUND_CODE IN (
            SELECT 
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'    
        )
    GROUP BY A.TDATE, A.FUND_CODE, A.ASSET_CODE, A.CCY
    '''
    df_4 = easily_used.request_query(query)

    # 5_1. NEWDEAL: 채권류 (USDFUT 제외) -> T.VALDATE 를 T.TDATE로 수정함 (250911) -> BOND_ACC2로 변경하고, T.VALDATE로 복귀 (250929)
    query = \
        f'''    
    SELECT
            T.TDATE, T.BOND_CODE AS ID, T.CCY, T.FUND_CODE,
            (CASE 
                WHEN I.BOND_CCY <> 'KRW' THEN
                    T.NOTIONAL*(P.ENDPRICE/100 + NVL(FIC_CLOSE_MISC.BOND_ACC2(T.BOND_CODE, T.VALDATE), 0) - T.UNIT_FULL)
                WHEN I.ASSET_TYPE = '4' THEN
                    T.NOTIONAL*(P.DIRTYPRICE/100 - T.UNIT_FULL)
                WHEN I.ASSET_TYPE = '5' THEN
                    T.NOTIONAL*(P.DIRTYPRICE - T.UNIT_FULL)
                ELSE
                    T.NOTIONAL*(P.DIRTYPRICE/10000 - NVL(C.FIXING_RATE * FIC_NUMERIC_PACK.GETCVG(FIC_NUMERIC_PACK.FDATE10(C.START_DATE), FIC_NUMERIC_PACK.FDATE10(C.END_DATE), C.DAY_CNT_BASIS),0) - T.UNIT_FULL)
            END) AS NEWDEAL
        FROM
            FIC_BOND_TRADE T
            LEFT OUTER JOIN FIC_BOND_INFO I
                ON I.BOND_CODE = T.BOND_CODE
            LEFT OUTER JOIN IF_BOND_DATA P
                ON P.CODE = T.BOND_CODE
                AND P.TDATE = T.TDATE
                AND P.DATASOURCE = 'KAP'
            LEFT OUTER JOIN FIC_BOND_CPN C 
                ON C.BOND_CODE = T.BOND_CODE 
                AND C.PAY_DATE = T.VALDATE
                AND C.PAY_DATE > T.TDATE

        WHERE
            T.TDATE BETWEEN '{sdate}' AND '{edate}'
            AND I.ASSET_TYPE <> '10'
            AND T.CPARTY_NAME <> '000'
            AND T.FUND_CODE IN (
                SELECT 
                    FUND_CODE
                FROM
                    FIC_FUND_CODE
                WHERE
                    DEP_TYPE = '352'        
            )
    '''
    df_5_1 = easily_used.request_query(query)

    # 5_2. NEWDEAL: USDFUT
    query = \
        f'''
    SELECT 
        T.TDATE, T.BOND_CODE AS ID, T.CCY, T.FUND_CODE,
        (T.NOTIONAL*(P.MARKETPRICE/(P.POSITION1*I.LIST_AMT)/FX.BASIC - T.UNIT_FULL)) AS NEWDEAL
    FROM
        FIC_BOND_TRADE T
        LEFT OUTER JOIN FIC_BOND_INFO I
            ON I.BOND_CODE = T.BOND_CODE
        LEFT OUTER JOIN MAC60T00 P
            ON P.G_CODE = I.BOND_CODE
            AND P.POSITION1 <> 0
            AND P.TDATE = T.TDATE
        LEFT OUTER JOIN MMKT_CCY_BASIC FX
            ON FX.TDATE = T.TDATE
            AND FX.CCY = 'KRW'
            AND FX.CCY2 = I.BOND_CCY            
    WHERE
        T.TDATE BETWEEN '{sdate}' AND '{edate}'
        AND T.CPARTY_NAME <> '000'
        AND I.ASSET_TYPE = '10'
        AND T.FUND_CODE IN (
            SELECT 
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'        
        )
        '''
    df_5_2 = easily_used.request_query(query)

    # 6. 펀딩     id = asset_code
    query = \
        f'''    
    SELECT 
        A.TDATE, A.FUND_CODE, A.ASSET_CODE AS ID, A.CCY, (A.EVAL_PL + A.TRD_PL) AS NEWDEAL
    FROM 
        FIC_FUNDING_BOOK A
    LEFT OUTER JOIN TBSIMO201M00 B
        ON B.INDV_ISCD = A.ASSET_CODE
    WHERE
        A.TDATE >= '{sdate}' and A.TDATE <= '{edate}'
        AND B.PBLC_DATE = A.TDATE
        AND A.FUND_CODE IN (
            SELECT 
                FUND_CODE
            FROM
                FIC_FUND_CODE
            WHERE
                DEP_TYPE = '352'
        )
    '''
    df_6 = easily_used.request_query(query)

    # 10. 주식 / 주식 선물    id = asset_code
    query = \
        f'''
        WITH EQPRICE AS (
            SELECT TDATE, ID ,PRICE
            FROM(
                SELECT TDATE, G_CODE AS ID, (MARKETPRICE/POSITION1) AS PRICE, ROW_NUMBER() OVER (PARTITION BY TDATE, G_CODE ORDER BY BUYORDER) AS RN
                FROM MAC60T00
                WHERE TDATE BETWEEN '{sdate}' AND '{edate}' AND POSITION1 <> 0
                )
            WHERE RN = 1
        )
        SELECT 
            T.TDATE, T.ASSET_CODE AS ID, T.CCY, T.FUND_CODE,
            SUM(T.POSITION*(P.PRICE - I.CONVERSION_RATIO*T.PRICE)) AS NEWDEAL
        FROM
            FIC_EQTY_TRADE T
            LEFT OUTER JOIN FIC_EQTY_INFO I
                ON I.ASSET_CODE = T.ASSET_CODE
            LEFT OUTER JOIN EQPRICE P
                ON P.ID = T.ASSET_CODE
                AND P.TDATE = T.TDATE           
        WHERE
            T.TDATE BETWEEN '{sdate}' AND '{edate}'
            AND T.FUND_CODE IN (
                SELECT 
                    FUND_CODE
                FROM
                    FIC_FUND_CODE
                WHERE
                    DEP_TYPE = '352'        
            )
        GROUP BY T.TDATE, T.ASSET_CODE, T.CCY, T.FUND_CODE
            '''
    df_10 = easily_used.request_query(query)

    df = pd.concat([df_1, df_3, df_4, df_5_1, df_5_2, df_6, df_10])
    df['date'] = df['tdate'].astype(int)
    return df[['date', 'fund_code', 'id', 'ccy', 'newdeal']]

