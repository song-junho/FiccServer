from server.lib import easily_used
import pandas as pd
import datetime
import hashlib
def fetch_customer_list(date):
    if date == "last":
        tdate = datetime.datetime.today().date().strftime('%Y%m%d')
        date_cls = easily_used.get_date_cls('KRW')
        date = date_cls.day_add(pd.to_datetime(tdate), -1).strftime('%Y%m%d')

    qeury = f"""
        select
            tdate,
            utl_raw.cast_to_raw(cust_name) as cust_name,
            iscd,
            crcd,
            byov_date,
            mtrt_date,
            stpl_intrt,
            itgt_inrt,
            remn_amt,
            utl_raw.cast_to_raw(dept_name) as dept_name,
            utl_raw.cast_to_raw(mang_empl_name) as mang_empl_name
        from 
            fic_rp_customer
        where
            tdate = '{date}'
        order by
            crcd desc, remn_amt desc
    """
    df = easily_used.request_query(qeury)

    df["cust_name"] = df["cust_name"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    df["dept_name"] = df["dept_name"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    df["mang_empl_name"] = df["mang_empl_name"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    df['cust_name'] = df['cust_name'].apply(lambda x: hashlib.sha256(str(x).encode()).hexdigest()[:8])

    return df.to_dict(orient="records")

def fetch_customer_amt_hist(date):
    if date == "last":
        tdate = datetime.datetime.today().date().strftime('%Y%m%d')
        date_cls = easily_used.get_date_cls('KRW')
        date = date_cls.day_add(pd.to_datetime(tdate), -1).strftime('%Y%m%d')

    qeury = f"""
        select
            TDATE,
            TOTAL_AMT,
            USD,
            EUR,
            JPY,
            CNH,
            EUR_TO_USD,
            JPY_TO_USD,
            CNH_TO_USD
        from 
            API_RP_CUSTOMER_HISTORY
        where
            tdate = '{date}'
        order by
            TDATE desc
    """
    df = easily_used.request_query(qeury)

    return df.to_dict(orient="records")