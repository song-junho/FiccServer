import pandas as pd
import server
from server.db.query_pkg.fic_mkt_data import FicMktData
from server.db.query_pkg.fic_numeric_pack import FicNumericPack
from server.db.ficc_sql import read_sql, execute

__all__ = ["TEST_SJH"]


class TEST_SJH:

    def __init__(self, close_date=None):

        self.close_date = server.close_date if close_date is None else close_date

    def rp_accured_interest_amount(self, ptdate) -> pd.DataFrame:
        '''
        외화 기관간 REPO , 미지급금 이자
        '''

        query = \
        f'''
        SELECT BOND_CODE, nvl(sum(FRCR_TDAY_DEAL_PRLS_AMT), 2) as FRCR_TDAY_DEAL_PRLS_AMT
        FROM (
            SELECT CONCAT(CONCAT('RP', A.TR_DATE), A.TR_SRNO) as BOND_CODE
             , ROUND(FRCR_BYNG_AMT * (FRCR_STPL_INRT/100) * (to_Date('{ptdate}','yyyymmdd')  - to_date(BYNG_DATE,'yyyymmdd')  ) / 360, 2)                               
               FRCR_TDAY_DEAL_PRLS_AMT                 
             FROM BSYS.TBFNBR001L00@GDW A
                 , BSYS.TBFNXA001I00@GDW B
             WHERE BYNG_DATE <= '{ptdate}' AND  RPRC_DATE > '{ptdate}'
             AND NVL(REPO_TR_CRCD, 'KRW') <> 'KRW'                             
             AND B.EXRT_STND_DATE =  FSYS.FBCPP_BSOP_DATE_CALC@GDW(FSYS.FBCPP_BSOP_DATE_CALC@GDW('{ptdate}', 1 ,'C003','410'),-1,'C003','410')
             AND B.CRCD = NVL(A.REPO_TR_CRCD, 'KRW')                             
             AND NVL(A.INT_PRVS_PNTM_CODE, 1)  = '1'
             union all
             SELECT CONCAT(CONCAT('RP', A.TR_DATE), A.TR_SRNO) as BOND_CODE
                 , ROUND(FRCR_UNAS_NOMN_AMT
                        * ((CF.FRCR_CCLS_MNRT+CF.ADTN_MNRT)/100)
                        * ((CASE WHEN to_Date(CF.INT_CALC_FIN_DATE,'yyyymmdd') >= to_Date('{ptdate}','yyyymmdd') THEN to_Date('{ptdate}','yyyymmdd') ELSE to_Date(CF.INT_CALC_FIN_DATE,'yyyymmdd') END)  - to_date(CF.INT_CALC_STA_DATE,'yyyymmdd')  ) / 360, 2)
                   FRCR_TDAY_DEAL_PRLS_AMT              
             FROM BSYS.TBFNBR001L00@GDW A
                 , BSYS.TBFNXA001I00@GDW B
                 , BSYS.TBFNBR005L00@GDW CF
             WHERE CF.INT_CALC_STA_DATE  <= '{ptdate}' AND  CF.PRVS_DATE  > '{ptdate}'
             AND NVL(REPO_TR_CRCD, 'KRW') <> 'KRW'
             AND B.EXRT_STND_DATE =  FSYS.FBCPP_BSOP_DATE_CALC@GDW(FSYS.FBCPP_BSOP_DATE_CALC@GDW('{ptdate}', 1 ,'C003','410'),-1,'C003','410')
             AND B.CRCD = NVL(A.REPO_TR_CRCD, 'KRW')
             AND NVL(A.INT_PRVS_PNTM_CODE, 1)  = '2'
             AND A.TR_DATE = CF.TR_DATE
             AND A.TR_SRNO = CF.TR_SRNO
        ) GROUP BY BOND_CODE
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        return df

    def rp_payed_interest_amount(self, ptdate):
        """
        외화 기관간 REPO , 매도이자
        """

        query = f'''
        SELECT CONCAT(CONCAT('RP', A.TR_DATE), A.TR_SRNO) as BOND_CODE
             , ROUND(FRCR_BYNG_AMT * (FRCR_STPL_INRT/100) * (to_Date(A.RPRC_DATE,'yyyymmdd')  - to_date(BYNG_DATE,'yyyymmdd')  ) / 360,2) FRCR_TDAY_DEAL_PRLS_AMT, REPO_TR_CRCD
         FROM BSYS.TBFNBR001L00@GDW A
             , BSYS.TBFNXA001I00@GDW  B
         WHERE RPRC_DATE = '{ptdate}'
         AND NVL(REPO_TR_CRCD, 'KRW') <> 'KRW'
         --AND B.EXRT_STND_DATE = A.RPRC_DATE
         AND B.EXRT_STND_DATE =  FSYS.FBCPP_BSOP_DATE_CALC@GDW(FSYS.FBCPP_BSOP_DATE_CALC@GDW(A.RPRC_DATE, 1 ,'C003','410'),-1,'C003','410')
         AND B.CRCD = NVL(A.REPO_TR_CRCD, 'KRW')
         AND NVL(A.INT_PRVS_PNTM_CODE, 1)  = '1'
         UNION ALL
         SELECT CONCAT(CONCAT('RP', A.TR_DATE), A.TR_SRNO) as BOND_CODE
            , ROUND(CF.FRCR_INT_AMT,2)
               FRCR_TDAY_DEAL_PRLS_AMT, REPO_TR_CRCD                                
         FROM BSYS.TBFNBR001L00@GDW A
             , BSYS.TBFNXA001I00@GDW B
             , BSYS.TBFNBR005L00@GDW CF
         WHERE CF.PRVS_DATE = '{ptdate}'
         AND NVL(REPO_TR_CRCD, 'KRW') <> 'KRW'
         AND B.EXRT_STND_DATE =  CF.PRVS_DATE
         AND B.CRCD = NVL(A.REPO_TR_CRCD, 'KRW')
         AND NVL(A.INT_PRVS_PNTM_CODE, 1)  = '2'
         AND A.TR_DATE = CF.TR_DATE
         AND A.TR_SRNO = CF.TR_SRNO

        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        return df