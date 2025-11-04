from server.lib import easily_used
from server.lib.sub_module import els_schedule
import pandas as pd
import datetime

def fetch_vbond_list(date):
    if date == "last":
        tdate = datetime.datetime.today().date().strftime('%Y%m%d')
        date_cls = easily_used.get_date_cls('KRW')
        date = date_cls.day_add(pd.to_datetime(tdate), -1).strftime('%Y%m%d')

    qeury = f"""
       select 
          ASSET_CODE, 
          utl_raw.cast_to_raw(asset_name) as asset_name,
          v.CCY, 
          ISSUE_DATE, 
          MTY_DATE, 
          ASSET_TYPE, 
          RATE_TYPE, 
          CALL_TYPE, 
          FIXING_RATE, 
          SPREAD, 
          NOTIONAL, 
          NOTIONAL * basic as notional_krw, 
          BARR_HIT_YN,
          NEXT_DET_DATE,
          EXP_DET_DATE,
          EXP_PAY_DATE,
          IS_NEXT_PAY,
          UNDERLYINGS,
          INIT_PRICE,
          UNDERLYING_CNT
        from dash_vbond_list V
        LEFT OUTER JOIN MMKT_CCY_BASIC B ON V.CCY = B.CCY2 AND B.CCY = 'KRW'
        where V.tdate = '{date}'
          AND B.TDATE = '{date}'
        order by EXP_PAY_DATE
    """
    df = easily_used.request_query(qeury)

    df["asset_name"] = df["asset_name"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    df['issue_date'] = df['issue_date'].map(easily_used.fdate10).map(str)
    df['mty_date'] = df['mty_date'].map(easily_used.fdate10).map(str)
    df['next_det_date'] = df['next_det_date'].map(easily_used.fdate10).map(str)
    df['exp_det_date'] = df['exp_det_date'].map(easily_used.fdate10).map(str)
    df['exp_pay_date'] = df['exp_pay_date'].map(easily_used.fdate10).map(str)

    return df.to_dict(orient="records")

def fetch_vbond_inout(start_date, end_date, in_out):
    qeury = f"""
            SELECT ROUND(SUM(TR_AMT_KRW),0) AS NOTIONAL
            FROM 
            (
                SELECT 
                  T.STLM_DATE,
                  T.ISCD,
                  I.STLM_CRCD,
                  TR_AMT,
                  CASE I.STLM_CRCD WHEN 'JPY' THEN TR_AMT / BASIC 
                  ELSE TR_AMT / BASIC END AS TR_AMT_KRW,
                   (CASE WHEN PROD_TR_CODE = '01' THEN 1
                         WHEN PROD_TR_CODE = '02' THEN -1
                         WHEN PROD_TR_CODE = '03' THEN 1
                         WHEN PROD_TR_CODE = '04' THEN -1
                         WHEN PROD_TR_CODE = '05' THEN -1
                         WHEN PROD_TR_CODE IN ('07','08') AND acqs_tr_prls_amt>=0 THEN 1
                         WHEN PROD_TR_CODE IN ('07','08') AND acqs_tr_prls_amt<0 THEN -1
                         ELSE -1
                    END) as in_out
                FROM TBFNOT006L00 T
                LEFT OUTER JOIN tbsimo201m00 I ON T.ISCD = I.INDV_ISCD
                LEFT OUTER JOIN MMKT_CCY_BASIC b on i.STLM_CRCD = b.ccy2 and b.ccy= 'KRW' AND B.TDATE = T.STLM_DATE
                where T.STLM_DATE <= '{end_date}'
                  AND T.STLM_DATE > '{start_date}'
                  and FNCD in (Select fund_code from fic_fund_code where dep_type = 352)
                  and fncd = 'OZ995'
            )
            WHERE IN_OUT = {in_out}
    """
    df = easily_used.request_query(qeury)
    if len(df) == 0:
        df = pd.DataFrame([0], columns=['notional'])
    return df.to_dict(orient="records")

def fetch_vbond_call_schedule(date):
    if date == "last":
        tdate = datetime.datetime.today().date().strftime('%Y%m%d')
        date_cls = easily_used.get_date_cls('KRW')
        date = date_cls.day_add(pd.to_datetime(tdate), -1).strftime('%Y%m%d')

    qeury = f"""
       SELECT 
         B.UNAS_ISCD, 
         B.UNAS_INTL_PRC, 
         CLRD_DTRM_DATE as call_det_date, 
         UNAS_SDRT1, 
         ROUND(B.UNAS_INTL_PRC*C.UNAS_SDRT1 / 100, 2) AS BRR, 
         A.ASSET_CODE, 
         utl_raw.cast_to_raw(A.ASSET_NAME) as ASSET_NAME, 
         A.ASSET_TYPE, 
         A.NOTIONAL, 
         A.IS_NEXT_PAY
       FROM  DASH_VBOND_LIST A
        LEFT OUTER JOIN TBSIMO202D00 B ON A.HEDG_ASSET_CODE = B.INDV_ISCD
        LEFT OUTER JOIN TBSIMO203D00 C ON B.INDV_ISCD = C.INDV_ISCD
      WHERE A.TDATE= '{date}'
        AND CLRD_DTRM_DATE >= '{date}'
    """
    df = easily_used.request_query(qeury)

    df["asset_name"] = df["asset_name"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    df['call_det_date'] = df['call_det_date'].map(easily_used.fdate10).map(str)

    return df.to_dict(orient="records")

def fatch_get_underlying_price(tdate):
    df = els_schedule.get_equity_price(tdate)[['id_isin', 'px_last']]
    return df.to_dict(orient="records")