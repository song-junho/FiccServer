import pandas as pd
import server
from server.db.ficc_sql import read_sql

__all__ = ["TEST_CM"]


class TEST_CM:

    def __init__(self, close_date=None):

        self.close_date = server.close_date if close_date is None else close_date

    def ktb_info(self, value_date, start_date):

        query = f'''
        SELECT 
        I.bond_code, 
        I.bond_name,  
        NVL(I.list_amt,0) AS LIST_AMT, 
        I.BOND_CCY,
        fic_numeric_pack.fdate10(I.ISSUE_DATE) AS ISSUE_DATE,
        fic_numeric_pack.fdate10(I.MTY_DATE) AS MTY_DATE, 
        CASE I.CPN_PAYMENT_TYPE
            WHEN 4 THEN 0
            ELSE I.CPN_RATE      
        END AS CPN_RATE,
        I.CPN_FREQ,
        I.ASSET_TYPE,
        I.cpn_payment_type,
        I.rate_id, 
        nvl(R.TENOR_NAME,'N') as TENOR_NAME,
        CASE I.cpn_payment_type 
            when 2 then 1 
            else I.cpn_freq 
        END as YLD_FREQ,
        NVL(I.day_cnt_basis,5) as DCB,
        NVL(I.reset_lag, 0) as RESET_LAG,
        case I.bond_ccy 
            WHEN 'KRW' THEN 7 
            ELSE 5 
        END as ACCBASIS,
        nvl(I.fromend, 1) as FROMEND,
        nvl(I.longperiod, 1) as LONGPERIOD,
        nvl(I.eom, 1) as EOM,
        NVL(KAP.ytm/100, 0) AS YTM,
        NVL(KAP0.ytm/100, 0) AS YTM0,        
        NVL(KAP.ytm/100 - KAP0.ytm/100, 0) AS YTM_CHG,
        KAP.DIRTYPRICE,
        10000 AS NOTIONAL    
        FROM   
            FIC_BOND_INFO I
            INNER JOIN if_bond_data KAP
                ON  KAP.code = I.bond_code 
                AND KAP.tdate = '{value_date}'
                AND KAP.datasource = 'KAP'
            LEFT OUTER JOIN if_bond_data KAP0
                ON  KAP0.code = I.bond_code 
                AND KAP0.tdate = '{start_date}'
                AND KAP0.datasource = 'KAP' 
            LEFT OUTER JOIN mmkt_curve_member R
                on R.rate_id = I.rate_id                   
        WHERE  
            I.bond_sector = 'A100' 
             -- AND  I.bond_name LIKE '%국고채권%'
            and substr(bond_name,1, 6) = substr(bond_sector_name, 5, 6)
            AND  I.mty_date > '{value_date}'
        ORDER BY 
            I.MTY_DATE ASC,
            I.ISSUE_DATE
        '''

        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        return df

    def msb_info(self, value_date, start_date):

        query = f'''
        SELECT 
        I.bond_code, 
        I.bond_name,  
        NVL(I.list_amt,0) AS LIST_AMT, 
        I.BOND_CCY,
        fic_numeric_pack.fdate10(I.ISSUE_DATE) AS ISSUE_DATE,
        fic_numeric_pack.fdate10(I.MTY_DATE) AS MTY_DATE, 
        CASE I.CPN_PAYMENT_TYPE
            WHEN 4 THEN 0
            ELSE I.CPN_RATE      
        END AS CPN_RATE,
        I.CPN_FREQ,
        I.ASSET_TYPE,
        I.cpn_payment_type,
        I.rate_id, 
        nvl(R.TENOR_NAME,'N') as TENOR_NAME,
        CASE I.cpn_payment_type 
            when 2 then 1 
            else I.cpn_freq 
        END as YLD_FREQ,
        NVL(I.day_cnt_basis,5) as DCB,
        NVL(I.reset_lag, 0) as RESET_LAG,
        case I.bond_ccy 
            WHEN 'KRW' THEN 7 
            ELSE 5 
        END as ACCBASIS,
        nvl(I.fromend, 1) as FROMEND,
        nvl(I.longperiod, 1) as LONGPERIOD,
        nvl(I.eom, 1) as EOM,
        NVL(KAP.ytm/100, 0) AS YTM,
        NVL(KAP0.ytm/100, 0) AS YTM0,        
        NVL(KAP.ytm/100 - KAP0.ytm/100, 0) AS YTM_CHG,
        KAP.DIRTYPRICE,
        10000 AS NOTIONAL    
        FROM   
            FIC_BOND_INFO I
            LEFT OUTER JOIN if_bond_data KAP
                ON  KAP.code = I.bond_code 
                AND KAP.tdate = '{value_date}'
                AND KAP.datasource = 'KAP'
            LEFT OUTER JOIN if_bond_data KAP0
                ON  KAP0.code = I.bond_code 
                AND KAP0.tdate = '{start_date}'
                AND KAP0.datasource = 'KAP' 
            LEFT OUTER JOIN mmkt_curve_member R
                on R.rate_id = I.rate_id                   
        WHERE  
            I.bond_sector = 'D000' 
            AND  I.mty_date > '{value_date}'
            
            AND (
                I.CPN_FREQ = 4 
                OR I.BOND_CODE IN (
                    SELECT
                        CODE
                    FROM
                        RAS.KBP_STDBOND
                    WHERE
                        TDATE = '{value_date}'
                )
            )
        ORDER BY 
            I.MTY_DATE ASC,
            I.ISSUE_DATE
        '''

        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        return df

    def ktb_fut_info(self, value_date, start_date, futures_id):
        query = f'''
        SELECT 
        I.bond_code, 
        I.BOND_SHORT_CODE,
        I.bond_name,  
        NVL(I.list_amt,0) AS LIST_AMT, 
        I.BOND_CCY,
        fic_numeric_pack.fdate10(I.ISSUE_DATE) AS ISSUE_DATE,
        fic_numeric_pack.fdate10(I.MTY_DATE) AS MTY_DATE, 
        I.CPN_RATE,
        I.CPN_FREQ,
        I.ASSET_TYPE,
        I.cpn_payment_type,
        I.rate_id, 
        I.BOND_SECTOR,
        nvl(R.TENOR_NAME,'N') as TENOR_NAME,
        CASE I.cpn_payment_type 
            when 2 then 1 
            else I.cpn_freq 
        END as YLD_FREQ,
        NVL(I.day_cnt_basis,5) as DCB,
        NVL(I.reset_lag, 0) as RESET_LAG,
        case I.bond_ccy 
            WHEN 'KRW' THEN 7 
            ELSE 5 
        END as ACCBASIS,
        nvl(I.fromend, 1) as FROMEND,
        nvl(I.longperiod, 1) as LONGPERIOD,
        nvl(I.eom, 1) as EOM,
        M.MID AS DIRTYPRICE,
        M0.MID AS DIRTYPRICE0,
        NVL(M.MID - M0.MID, 0) AS PRICE_CHG,        
        100 AS NOTIONAL    
        FROM   
            FIC_BOND_INFO I
            LEFT OUTER JOIN MMKT_RATE M
                ON  M.RATE_ID = I.bond_code 
                AND M.TDATE = '{value_date}'
            LEFT OUTER JOIN MMKT_RATE M0
                ON  M0.RATE_ID = I.bond_code 
                AND M0.TDATE = '{start_date}'
            LEFT OUTER JOIN mmkt_curve_member R
                on R.rate_id = I.rate_id                   
        WHERE  
            I.ASSET_TYPE = 4
            AND REGEXP_LIKE(I.BOND_SECTOR, '{futures_id}')
            AND I.ISSUE_DATE <= '{value_date}'
            AND I.MTY_DATE > '{value_date}'
        ORDER BY 
            I.MTY_DATE ASC,
            I.BOND_CODE ASC
        '''

        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        return df