import pandas as pd
import server
from server.db.ficc_sql import read_sql, execute

__all__ = ["TB_ASSEMBLE"]


class TB_ASSEMBLE:

    def __init__(self, close_date=None):

        self.close_date = server.close_date if close_date is None else close_date

    def get_cash_flow(self, pstartdate, penddate, progress_type):

        if progress_type == "KRW_OTC":

            query = f'''
            INSERT into TEST_CASH_FLOW        
            WITH otc_info AS (SELECT otc_info.indv_iscd AS iscd,
                                     otc_info.indv_iscd AS indv_iscd,
                                     otc_info.prod_kind_code AS prod_kind_code,
                                     otc_info.unas_crcd AS unas_crcd,
                                     otc_info.stlm_crcd AS stlm_crcd
                              FROM TBSIMO201M00 otc_info
                              
                              UNION
                              
                              SELECT otc_info.otc_fund_iscd AS iscd,
                                     otc_info.indv_iscd AS indv_iscd,
                                     otc_info.prod_kind_code AS prod_kind_code,
                                     otc_info.unas_crcd AS unas_crcd,
                                     otc_info.stlm_crcd AS stlm_crcd
                              FROM TBSIMO201M00 otc_info
                             )
                
                SELECT otc_cash.STLM_DATE,
                       otc_cash.TR_DATE,
                       (CASE WHEN otc_cash.PROD_TR_CODE = '01' THEN 1
                             WHEN otc_cash.PROD_TR_CODE = '02' THEN -1
                             WHEN otc_cash.PROD_TR_CODE = '03' THEN 1
                             WHEN otc_cash.PROD_TR_CODE = '04' THEN -1
                             WHEN otc_cash.PROD_TR_CODE = '05' THEN -1
                             WHEN otc_cash.PROD_TR_CODE IN ('07','08') AND otc_cash.acqs_tr_prls_amt>=0 THEN 1
                             WHEN otc_cash.PROD_TR_CODE IN ('07','08') AND otc_cash.acqs_tr_prls_amt<0 THEN -1
                             ELSE -1
                        END) as in_out,
                       'KRW',
                       (CASE WHEN otc_cash.prod_tr_code IN ('07','08') THEN ABS(otc_cash.acqs_tr_prls_amt)
                            ELSE ABS(otc_cash.tr_amt)
                       END) as cash_amt,
                       
                       NVL(cash_des.code_name,'Undefined Cash Code: '||otc_cash.prod_tr_code ) AS CASH_TYPE,
                       otc_cash.fncd,
                       otc_cash.iscd as DEAL_CODE,
                       otc_info.indv_iscd AS asset_code,
                       NVL(info_des.code_name, 'Undefined Cash Code: '||otc_info.prod_kind_code) AS ASSET_TYPE,
                       'TBFNOT006L00' AS source_table,
                       'KRW_OTC' AS PRO_TYPE,
                       NULL AS DESCC
                       
                       
                FROM TBFNOT006L00 otc_cash
                             
                LEFT OUTER JOIN otc_info otc_info
                             ON otc_cash.iscd = otc_info.iscd
                             
                LEFT OUTER JOIN def_of_column cash_des
                             ON cash_des.code_table = 'TBFNOT006L00'
                            AND cash_des.code_column = 'PROD_TR_CODE'
                            AND otc_cash.prod_tr_code = cash_des.code
                            
                LEFT OUTER JOIN def_of_column info_des
                             ON info_des.code_table = 'TBSIMO201M00'
                            AND info_des.code_column = 'PROD_KIND_CODE'
                            AND info_des.code = otc_info.prod_kind_code
                       
                WHERE  otc_cash.stlm_date >= '{pstartdate}'
                  AND  otc_cash.stlm_date <= '{penddate}'
                  AND  otc_cash.fncd IN (SELECT fund_code FROM fic_fund_code WHERE dep_type =352)
                  AND  cash_des.exception_flag <> 'N'
                  AND  info_des.exception_flag <> 'N'
                  AND  ((otc_info.prod_kind_code<> '17' AND NVL(otc_info.unas_crcd, 'KRW') ='KRW')
                        OR otc_info.prod_kind_code = '17')
                
                ORDER BY tr_date, asset_code desc 
            '''
            execute(query)

        elif progress_type == "FOREIGN_OTC":

            query = f'''
            INSERT into TEST_CASH_FLOW       
            WITH otc_info AS (SELECT otc_info.indv_iscd AS iscd,
                                     otc_info.indv_iscd AS indv_iscd,
                                     otc_info.prod_kind_code AS prod_kind_code,
                                     otc_info.unas_crcd AS unas_crcd,
                                     otc_info.stlm_crcd AS stlm_crcd
                              FROM TBSIMO201M00 otc_info
                              
                              UNION
                              
                              SELECT otc_info.otc_fund_iscd AS iscd,
                                     otc_info.indv_iscd AS indv_iscd,
                                     otc_info.prod_kind_code AS prod_kind_code,
                                     otc_info.unas_crcd AS unas_crcd,
                                     otc_info.stlm_crcd AS stlm_crcd
                              FROM TBSIMO201M00 otc_info
                             )
                
                SELECT otc_cash.STLM_DATE,
                       otc_cash.TR_DATE,
                       (CASE WHEN otc_cash.PROD_TR_CODE = '01' THEN 1
                             WHEN otc_cash.PROD_TR_CODE = '02' THEN -1
                             WHEN otc_cash.PROD_TR_CODE = '03' THEN 1
                             WHEN otc_cash.PROD_TR_CODE = '04' THEN -1
                             WHEN otc_cash.PROD_TR_CODE = '05' THEN -1
                             WHEN otc_cash.PROD_TR_CODE IN ('07','08') AND  otc_cash.frcr_acqs_tr_prls_amt>=0 THEN 1
                             WHEN otc_cash.PROD_TR_CODE IN ('07','08') AND  otc_cash.frcr_acqs_tr_prls_amt<0 THEN -1
                             ELSE -1
                        END) as in_out,
                       otc_cash.crcd,
                       (CASE WHEN otc_cash.prod_tr_code IN ('07','08') THEN ABS(otc_cash.frcr_acqs_tr_prls_amt)
                            ELSE ABS(otc_cash.frcr_tr_amt)
                       END) as cash_amt,
                       
                       NVL(cash_des.code_name,'Undefined Cash Code: '||otc_cash.prod_tr_code ) AS CASH_TYPE,
                       otc_cash.fncd,
                       otc_cash.iscd as DEAL_CODE,
                       otc_info.indv_iscd AS asset_code,
                       NVL(info_des.code_name, 'Undefined Cash Code: '||otc_info.prod_kind_code) AS ASSET_TYPE,
                       'TBFNOT006L00',
                       'FOREIGN_OTC' AS PRO_TYPE,
                       NULL AS DESCC
                       
                       
                FROM TBFNOT007L00 otc_cash
                             
                LEFT OUTER JOIN otc_info otc_info
                         ON otc_cash.iscd = otc_info.iscd
            
                LEFT OUTER JOIN def_of_column cash_des
                             ON cash_des.code_table = 'TBFNOT007L00'
                            AND cash_des.code_column = 'PROD_TR_CODE'
                            AND otc_cash.prod_tr_code = cash_des.code
                            
                LEFT OUTER JOIN def_of_column info_des
                             ON info_des.code_table = 'TBSIMO201M00'
                            AND info_des.code_column = 'PROD_KIND_CODE'
                            AND info_des.code = otc_info.prod_kind_code
                       
                WHERE  otc_cash.stlm_date >= '{pstartdate}'
                  AND  otc_cash.stlm_date <= '{penddate}'
                  AND  otc_cash.fncd IN (SELECT fund_code FROM fic_fund_code WHERE dep_type =352)
                  AND  cash_des.exception_flag <> 'N'
                  AND  info_des.exception_flag <> 'N'
                ORDER BY tr_date desc 
            '''
            execute(query)

        elif progress_type == "FX":

            query = f'''
            INSERT into TEST_CASH_FLOW           
            /*FX 외부간 거래*/
            SELECT A.stlm_date,
                   A.deal_date,
                   decode(A.FX_DEAL_CLS_CODE, 1, 1, -1) as in_out,
                   A.crcd,
                   decode(A.FX_DEAL_CLS_CODE, 1, A.FRCR_TR_AMT, A.FRCR_CNFT_AMT) as cash_amt,
                   'FX',
                   B.fund_code,
                   A.FX_DEAL_NO,
                   C.asset_code as asset_code,
                   'FX' AS asset_type,
                   'TBFNXT001L00' AS source_table,
                   'FX' AS PRO_TYPE,
                   NULL AS DESCC
                   
            FROM   SPT.TBFNXT001L00 A
            
            LEFT OUTER JOIN fic_fund_code_matching B
                         ON B.fncd = A.fncd
                         
            LEFT OUTER JOIN fic_ccy_trade_id C
                         ON C.ref_code = A.fx_deal_no
                         
            WHERE  REGEXP_LIKE(A.FNCD,352)
              AND  A.STLM_DATE >= '{pstartdate}'
              AND  A.STLM_DATE <= '{penddate}'
              
            UNION
            
            SELECT A.stlm_date,
                   A.deal_date,
                   decode(A.FX_DEAL_CLS_CODE, 1, -1, 1) as in_out,
                   decode(A.FX_DEAL_CLS_CODE, 1, A.FRCR_CNFT_CRCD, A.FRCR_TR_CRCD) as crcd,
                   decode(A.FX_DEAL_CLS_CODE, 1, A.FRCR_CNFT_AMT, A.FRCR_TR_AMT) as cash_amt,
                   'FX',
                   B.fund_code,
                   A.FX_DEAL_NO,
                   C.asset_code as asset_code,       
                   'FX' AS asset_type,
                   'TBFNXT001L00' AS source_table,
                   'FX' AS PRO_TYPE,
                   NULL as DESCC
                   
            FROM   SPT.TBFNXT001L00 A
            
            LEFT OUTER JOIN fic_fund_code_matching B
                         ON B.fncd = A.fncd
                         
            LEFT OUTER JOIN fic_ccy_trade_id C
                         ON C.ref_code = A.fx_deal_no
                     
            WHERE  REGEXP_LIKE(A.FNCD,352)
              AND  A.STLM_DATE >= '{pstartdate}'
              AND  A.STLM_DATE <= '{penddate}'
        
            UNION
              
            /* FX 내부간 거래 */
            SELECT A.stlm_date,   
                   A.deal_date,
                   (CASE WHEN A.FNCD LIKE '%352%' THEN 1 ELSE -1 END) AS in_out,
                   A.CRCD,
                   A.FRCR_TR_AMT as cash_amt,
                   'FX',
                   (CASE WHEN A.FNCD LIKE '%352%' THEN A.MGRI_FNCD ELSE A.SELN_MGRI_FNCD END) AS fncd,
                   A.fx_deal_no,
                   B.asset_code AS asset_code,          
                   'FX' AS asset_type,
                   'TBFNXT002L00' AS source_table,
                   'FX' AS PRO_TYPE,
                   NULL AS DESCC
            FROM   SPT.TBFNXT002L00 A
            
            LEFT OUTER JOIN fic_ccy_trade_id B
                         ON B.ref_code = A.fx_deal_no            
            
            WHERE  A.STLM_DATE >= '{pstartdate}'
              AND  A.STLM_DATE <= '{penddate}'
              AND  B.fund_code IN (SELECT fund_code FROM fic_fund_code WHERE dep_type = 352)
              AND  (REGEXP_LIKE(A.FNCD,'352') OR REGEXP_LIKE(A.SELN_FNCD,'352')) 
              
            UNION
            
            SELECT A.stlm_date,
                   A.deal_date,
                   (CASE WHEN A.FNCD LIKE '%352%' THEN -1 ELSE 1 END) AS in_out,
                   'KRW', 
                   A.TR_WNCR_UNCH_AMT as cash_amt,
                   'FX',
                   (CASE WHEN A.FNCD LIKE '%352%' THEN A.MGRI_FNCD ELSE A.SELN_MGRI_FNCD END) AS fncd,
                   A.fx_deal_no,
                   B.asset_code AS asset_code,
                   'FX' AS asset_type,
                   'TBFNXT002L00' AS source_table,
                   'FX' AS PRO_TYPE,
                   NULL AS DESCC
            FROM   SPT.TBFNXT002L00 A
            
            LEFT OUTER JOIN fic_ccy_trade_id B
                         ON B.ref_code = A.fx_deal_no            

            WHERE  A.STLM_DATE >= '{pstartdate}'
              AND  A.STLM_DATE <= '{penddate}'
              AND  B.fund_code IN (SELECT fund_code FROM fic_fund_code WHERE dep_type = 352)
              AND  (REGEXP_LIKE(A.FNCD,'352') OR REGEXP_LIKE(A.SELN_FNCD,'352'))
            '''
            execute(query)

        elif progress_type == "FOREIGN_SWAP":

            query = f'''
            INSERT into TEST_CASH_FLOW       
            
            SELECT A.STLM_DATE as stlm_date,
                   A.DEAL_DATE as deal_date,
                   1 as in_out,
                   A.RCVN_CRCD as crcd,
                   A.SWAP_RCVN_AMT as cash_amt,
                   NVL(B.code_name, 'Undefinded Cash Type : '||FX_BSWR_CLS_CODE) AS CASH_TYPE,
                   C.fund_code AS fund_code,
                   A.FX_DEAL_NO,
                   A.INDV_ISCD,
                   NVL(E.code_name, 'Undefinded ASSET Type : '||D.FX_SWAP_KIND_CODE) AS ASSET_TYPE,
                   'TBFNXT008L00',
                   'FOREIGN_SWAP' AS PRO_TYPE,
                   NULL as DESCC
                              
            FROM   SPT.TBFNXT008L00 A
            LEFT OUTER JOIN def_of_column B
                         ON B.code_table = 'TBFNXT008L00'
                        AND B.code_column  = 'FX_BSWR_CLS_CODE'
                        AND B.code = A.FX_BSWR_CLS_CODE
            
            LEFT OUTER JOIN fic_fund_code_matching C
                         ON C.fncd = A.fncd
                         
            LEFT OUTER JOIN TBSIMF300M00 D
                         ON D.indv_iscd = A.indv_iscd
                         
            LEFT OUTER JOIN def_of_column E
                         ON E.code_table = 'TBSIMF300M00'
                        AND E.code_column  = 'FX_SWAP_KIND_CODE'
                        AND E.code = D.FX_SWAP_KIND_CODE
            
            WHERE  REGEXP_LIKE(A.FNCD,352)
              AND  A.STLM_DATE >= '{pstartdate}'
              AND  A.STLM_DATE <= '{penddate}'
              AND  A.RCVN_CRCD IS NOT NULL
              
            UNION
            
            SELECT A.STLM_DATE as stlm_date,
                   A.DEAL_DATE as deal_date,
                   -1 as in_out,
                   A.PRVS_CRCD as crcd,
                   A.SWAP_PRVS_AMT as cash_amt,
                   NVL(B.code_name, 'Undefinded Cash Type : '||FX_BSWR_CLS_CODE) AS CASH_TYPE,
                   C.fund_code AS fund_code,
                   A.FX_DEAL_NO,
                   A.INDV_ISCD,
                   NVL(E.code_name, 'Undefinded ASSET Type : '||D.FX_SWAP_KIND_CODE) AS ASSET_TYPE,
                   'TBFNXT008L00',
                   'FOREIGN_SWAP' AS PRO_TYPE,
                   null as DESCC
                          
            FROM   SPT.TBFNXT008L00 A
            
            LEFT OUTER JOIN def_of_column B
                         ON B.code_table = 'TBFNXT008L00'
                        AND B.code_column  = 'FX_BSWR_CLS_CODE'
                        AND B.code = A.FX_BSWR_CLS_CODE
            
            LEFT OUTER JOIN fic_fund_code_matching C
                         ON C.fncd = A.fncd

            LEFT OUTER JOIN TBSIMF300M00 D
                         ON D.indv_iscd = A.indv_iscd
                         
            LEFT OUTER JOIN def_of_column E
                         ON E.code_table = 'TBSIMF300M00'
                        AND E.code_column  = 'FX_SWAP_KIND_CODE'
                        AND E.code = D.FX_SWAP_KIND_CODE

            
                        
            WHERE  REGEXP_LIKE(A.FNCD,352)
              AND  A.STLM_DATE >= '{pstartdate}'
              AND  A.STLM_DATE <= '{penddate}'
              AND  A.PRVS_CRCD IS NOT NULL
            '''
            execute(query)

        elif progress_type == "FOREIGN_BOND":

            query = f'''
            INSERT into TEST_CASH_FLOW           
        
            SELECT NVL(A.STLM_DATE, A.DEAL_DATE) AS STLM_DATE,
                   A.DEAL_DATE,
--                   DECODE(A.FX_DEAL_CLS_CODE, 1, -1, DECODE(A.FX_BSWR_CLS_CODE,'T', 1, 1)) AS IN_OUT,
                   DECODE(DECODE(A.FX_BSWR_CLS_CODE,'T',2, A.FX_DEAL_CLS_CODE),1, -1, 1) AS IN_OUT,
                   A.CRCD,
                   DECODE(A.FX_BSWR_CLS_CODE, 'T', A.FRCR_INT_SMTN_AMT, 
                                              'N', A.FRCR_TR_AMT, 
                                              'X', A.FRCR_TR_AMT, 
                                              'R', A.FRCR_FCVL_AMT + A.FRCR_INT_ERNN_AMT) AS CASH_AMT,
                   NVL(B.code_name, 'Undefinded Cash Type : '|| A.PROD_TR_CODE) AS CASH_TYPE,
                   C.fund_code AS fund_code,
                   A.FX_DEAL_NO,
                   A.ISCD,
                   'BOND',
                   'TBFNXT005L00',
                   'FOREIGN_BOND' AS PRO_TYPE,
                   NULL AS DESCC
                   
            FROM   SPT.TBFNXT005L00 A
            
            LEFT OUTER JOIN def_of_column B
                         ON B.code_table = 'TBFNXT005L00'
                        AND B.code_column = 'PROD_TR_CODE'
                        AND B.code = A.PROD_TR_CODE
                        
            
            LEFT OUTER JOIN fic_fund_code_matching C
                         ON C.fncd = A.fncd
            
            WHERE  REGEXP_LIKE(A.FNCD,352)
              AND  NVL(A.stlm_date, A.deal_date) >= '{pstartdate}'
              AND  NVL(A.stlm_date, A.deal_date) <= '{penddate}'
              AND  A.CLSN_PROS_YN <> 'Y'
              AND  B.exception_flag <> 'N'
              
            UNION
            
            SELECT NVL(A.STLM_DATE, A.DEAL_DATE) AS STLM_DATE,
                   A.DEAL_DATE,
                   DECODE(A.FX_DEAL_CLS_CODE, -1, 1, DECODE(A.FX_BSWR_CLS_CODE,'T', -1, 1)) AS IN_OUT,
                   A.CRCD,
                   DECODE(A.FX_BSWR_CLS_CODE, 'T', A.FRCR_INT_SMTN_AMT, 
                                              'N', A.FRCR_TR_AMT, 
                                              'X', A.FRCR_TR_AMT, 
                                              'R', A.FRCR_FCVL_AMT + A.FRCR_INT_ERNN_AMT) AS CASH_AMT,
                   NVL(B.code_name, 'Undefinded Cash Type : '|| A.PROD_TR_CODE) AS CASH_TYPE,
                   C.fund_code AS fund_code,
                   A.FX_DEAL_NO,
                   A.ISCD,
                   'BOND',
                   'TBFNXT005L00',
                   'FOREIGN_BOND' AS PRO_TYPE,
                   NULL AS DESCC
                   
            FROM   SPT.TBFNXT005L00 A
            
            LEFT OUTER JOIN def_of_column B
                         ON B.code_table = 'TBFNXT005L00'
                        AND B.code_column = 'PROD_TR_CODE'
                        AND B.code = A.PROD_TR_CODE
                        
            
            LEFT OUTER JOIN fic_fund_code_matching C
                         ON C.fncd = A.seln_fncd
            
            WHERE  REGEXP_LIKE(A.SELN_FNCD,352)
              AND  NVL(A.stlm_date, A.deal_date) >= '{pstartdate}'
              AND  NVL(A.stlm_date, A.deal_date) <= '{penddate}'
              AND  A.CLSN_PROS_YN <> 'Y'
              AND  B.exception_flag <> 'N'
            '''
            execute(query)

        elif progress_type == "KRW_BOND":

            query = f'''
            INSERT INTO TEST_CASH_FLOW

            SELECT A.stlm_date AS valdate,
                   A.tr_date AS dealdate,
                   (CASE WHEN A.prod_tr_code IN ('03','05', '07', '09', '12', '13', '43', '44') THEN 1
                        WHEN A.prod_tr_code IN ('02', '04', '06', '08', '14') THEN -1
                        ELSE 0
                    END) AS in_out,
                   'KRW' AS ccy,
                   A.stlm_amt AS cash_amt,
                   NVL(B.code_name, 'Undefinded Cash Type : ' || A.prod_tr_code) AS cash_type,
                   A.fncd AS fund_code,
                   A.iscd AS biz_deal_code,
                   C.bond_code AS asset_code,
                   'BOND' AS asset_type,
                   'TBFNBT050L00' AS source_table,
                   'KRW_BOND' AS PRO_TYPE,
                   NULL AS DES
            FROM TBFNBT050L00 A
            
            LEFT OUTER JOIN def_of_column B
                         ON B.code_table = 'TBFNBT050L00'
                        AND B.code_column = 'PROD_TR_CODE'
                        AND B.code = A.prod_tr_code
            
            LEFT OUTER JOIN fic_bond_info C
                         ON C.bond_short_code = A.iscd
            
            WHERE A.stlm_date >= '{pstartdate}'
              AND A.stlm_date <= '{penddate}'
              AND B.exception_flag <> 'N'
              AND (A.rela_deal_YN <>'N' OR A.rela_deal_YN IS NULL)
              AND A.FNCD IN (SELECT fund_code FROM fic_fund_code WHERE dep_type = 352)
            '''
            execute(query)

        elif progress_type == "FOREIGN_DEPOSIT":

            query = f'''
            INSERT INTO TEST_CASH_FLOW
    
            SELECT A.DEAL_DATE AS valdate,
                   A.DEAL_DATE AS dealdate,
                   DECODE(A.frcr_tmdp_tr_cls_code, 1, -1, -1) AS in_out,
                   A.crcd AS ccy,
                   A.frcr_tr_amt AS cash_amt,
                   NVL(B.code_name,'Undefinded Cash Type : '||A.frcr_tmdp_tr_cls_code) AS cash_type,
                   C.fund_code AS fund_code,
                   A.fx_deal_no AS biz_deal_code,
                   A.fx_deal_no AS asset_code,
                   'DEPOSIT' AS asset_type,
                   'TBFNXT004L00' AS source_table,
                   'FOREIGN_DEPOSIT' AS PRO_TYPE,
                   null AS des
                   
            FROM   SPT.TBFNXT004L00 A
            
            LEFT OUTER JOIN def_of_column B
                         ON B.code_table = 'TBFNXT004L00'
                        AND B.code_column = 'FRCR_TMDP_TR_CLS_CODE'
                        AND B.code = A.frcr_tmdp_tr_cls_code
            
            LEFT OUTER JOIN fic_fund_code_matching C
                         ON C.fncd = A.fncd
                         
            WHERE  REGEXP_LIKE(A.FNCD,352)
              AND  A.DEAL_DATE >= '{pstartdate}' --실결제 / join_date는 가입일 / MTRT_DATE는 만기일
              AND  A.DEAL_DATE >= '{penddate}'
            '''
            execute(query)

        elif progress_type == "FOREIGN_CASH_DEPOSIT":

            query = f'''
            INSERT INTO TEST_CASH_FLOW
        
            SELECT A.DEAL_DATE AS valdate,
                   A.DEAL_DATE AS dealdate,
                   (CASE WHEN A.MORG_TR_CLS_CODE = 1 AND A.MORG_FLXB_CLS_CODE = 1 THEN -1
                         WHEN A.MORG_TR_CLS_CODE = 1 AND A.MORG_FLXB_CLS_CODE = 2 THEN 1
                         WHEN A.MORG_TR_CLS_CODE = 2 AND A.MORG_FLXB_CLS_CODE = 1 THEN 1
                         WHEN A.MORG_TR_CLS_CODE = 2 AND A.MORG_FLXB_CLS_CODE = 2 THEN -1
                    END) AS in_out,
                   A.crcd AS ccy,
                   A.frcr_tr_amt AS cash_amt,
                   NVL(B.code_name,'Undefinded Cash Type : '||A.MORG_TR_CLS_CODE) AS cash_type,
                   C.fund_code AS fund_code,
                   A.fx_deal_no AS biz_deal_code,
                   NULL AS asset_code,
                   'CASH_DEPOSIT' AS asset_type,
                   'TBFNXT007L00' AS source_table,
                   'FOREIGN_CASH_DEPOSIT' AS PRO_TYPE,
                   '부서DB에 없는 거래' AS des
                   
            FROM   SPT.TBFNXT007L00 A
            
            LEFT OUTER JOIN def_of_column B
                         ON B.code_table = 'TBFNXT007L00'
                        AND B.code_column = 'MORG_TR_CLS_CODE'
                        AND B.code = A.MORG_TR_CLS_CODE
            
            LEFT OUTER JOIN fic_fund_code_matching C
                         ON C.fncd = A.fncd
            
            WHERE  REGEXP_LIKE(A.FNCD,352)
              AND  A.DEAL_DATE >= '{pstartdate}'
              AND  A.DEAL_DATE <= '{penddate}'
            '''
            execute(query)

        elif progress_type == "KRW_DEPOSIT":

            query = f'''
            INSERT INTO TEST_CASH_FLOW
    
            SELECT A.valdate AS valdate,
                   A.tdate AS dealdate,
                   -A.Sell_buy AS in_out,
                   A.ccy AS ccy,
                   ABS(-A.full_amt) AS cash_amt,
                   DECODE(A.sell_buy, 1, '신규매수',-1, '만기상환',0) AS cash_type,
                   A.fund_code AS fund_code,
                   A.bond_code AS biz_deal_code,
                   A.bond_code AS asset_code,
                   'DEPO' AS asset_type,
                   'FIC_BOND_TRADE' AS source_talbe,
                   'KRW_DEPOSIT' AS PRO_TYPE,
                   'DTS전송 시, 원테이블의 일부 칼럼만 전송' AS des
            
            FROM  fic_bond_trade A
            LEFT OUTER JOIN fic_bond_info B
                         ON B.bond_code = A.bond_code
                         
            LEFT OUTER JOIN TBFNOD100M00 C
                         ON C.mndp_iscd = A.bond_code
                        AND C.tdate = A.tdate
            
            WHERE  A.valdate >= '{pstartdate}'
              AND  A.valdate <= '{penddate}'
              AND  B.asset_type = 6
            '''
            execute(query)

        elif progress_type == "FOREIGN_NON_FINANCIAL_RP":

            query = f'''
            INSERT INTO TEST_CASH_FLOW
               
            SELECT A.deal_date AS valdate,
                   A.deal_date AS dealdate,
                   (CASE WHEN D.CODE = 23 THEN 1 
                         WHEN D.CODE = 24 THEN -1
                         WHEN D.CODE = 25 THEN -1
                         ELSE 0
                    END)  AS in_out,
                   A.crcd AS ccy,
                   (CASE WHEN A.DBSD_CRCD = 'KRW' THEN A.crsd_amt
                         ELSE A.dbsd_amt
                    END) AS cash_amt,
                   A.sumr_cntt AS cash_type,
                   NVL(B.fund_code, A.fncd) AS fund_code,
                   fx_deal_no AS biz_deal_code,
                   NULL AS asset_code,
                   'CUSTOMER_RP' AS asset_type,
                   'TBFNXT003L00' AS source_table,
                   'FOREIGN_NON_FINANCIAL_RP' AS PRO_TYPE,
                   NULL AS des
            
            FROM   TBFNXT003L00 A
            
            LEFT OUTER JOIN fic_fund_code_matching B
                         ON B.fncd = A.fncd
            
            LEFT OUTER JOIN def_of_column C
                         ON C.code_table = 'TBFNXT003L00'
                        AND C.code_column = 'ETC_TR_SUMR_CODE'
                        AND C.code = A.ETC_TR_SUMR_CODE
    
            LEFT OUTER JOIN def_of_column D
                         ON D.code_table = 'TBFNXT003L00'
                        AND D.code_column = 'ETC_TR_CLS_CODE'
                        AND D.code = A.ETC_TR_CLS_CODE
            
            WHERE  A.deal_date >= '{pstartdate}'
              AND  A.deal_date <= '{penddate}'
              AND  regexp_like(A.fncd, 352)
              AND  C.exception_flag = 'Y'
              AND  D.exception_flag = 'Y'
            '''
            execute(query)

        elif progress_type == "FOREIGN_FINANCIAL_RP":

            query = f'''
            INSERT INTO TEST_CASH_FLOW

            SELECT A.BYNG_DATE AS VALDATE,
                   A.BYNG_DATE AS DEALDATE, 
                   (CASE WHEN A.REPO_TR_CLS_CODE = 1 THEN 1
                         ELSE -1
                    END) AS IN_OUT,
                   A.REPO_TR_CRCD AS CCY,
                   A.FRCR_BYNG_AMT AS CASH_AMT,
                   '외화기관간 REPO' AS CASH_TYPE,
                   A.FNCD AS FUND_CODE,
                   'RP'||A.tr_date||A.tr_srno AS biz_deal_code,
                   'RP'||A.tr_date||A.tr_srno AS asset_code,
                   'FINANCIAL_RP' as asset_type,
                   'TBFNBR001L00' as source_table,
                   'FOREIGN_FINANCIAL_RP' AS PRO_TYPE,
                   NULL AS des
                 
            FROM   TBFNBR001L00 A
            
            LEFT OUTER JOIN def_of_column B
                         ON B.code_table = 'TBFNBR001L00'
                        AND B.code_column = 'REPO_TR_CLS_CODE'
                        AND B.code = A.REPO_TR_CLS_CODE
            
            WHERE  A.BYNG_DATE >= '{pstartdate}'
              AND  A.BYNG_DATE <= '{penddate}'
              AND  A.FNCD IN (SELECT FUND_CODE FROM fic_fund_code_matching)
            
            
            UNION
            
            SELECT A.RPRC_DATE AS VALDATE,
                   A.RPRC_DATE AS DEALDATE, 
                   (CASE WHEN A.repo_tr_cls_code = 1 THEN -1
                         ELSE 1
                    END) AS IN_OUT,
                   A.REPO_TR_CRCD AS CCY,
                   A.FRCR_RPRC_AMT AS CASH_AMT,
                   '외화기관간 REPO' AS CASH_TYPE,
                   A.FNCD AS FUND_CODE,
                   'RP'||A.tr_date||A.tr_srno AS biz_deal_code,
                   'RP'||A.tr_date||A.tr_srno AS asset_code,
                   'FINANCIAL_RP' as asset_type,
                   'TBFNBR001L00' as source_table,
                   'FOREIGN_FINANCIAL_RP' AS PRO_TYPE,
                   NULL AS des
                 
            FROM   TBFNBR001L00 A
            
            LEFT OUTER JOIN def_of_column B
                         ON B.code_table = 'TBFNBR001L00'
                        AND B.code_column = 'REPO_TR_CLS_CODE'
                        AND B.code = A.REPO_TR_CLS_CODE
            
            WHERE  A.RPRC_DATE >= '{pstartdate}'
              AND  A.RPRC_DATE <= '{penddate}'
              AND  A.FNCD IN (SELECT FUND_CODE FROM fic_fund_code_matching)
            '''
            execute(query)

        elif progress_type == "STOCK":

            query = f'''
            INSERT INTO TEST_CASH_FLOW
    
            SELECT A.valdate AS valdate,
                   A.tdate AS dealdate,
                   -A.Sell_buy AS in_out,
                   A.ccy AS ccy,
                   ABS(A.position*A.price) AS cash_amt,
                   DECODE(A.sell_buy, 1, '매수',-1, '매도',0) AS cash_type,
                   A.fund_code AS fund_code,
                   A.asset_code AS biz_deal_code,
                   A.asset_code AS asset_code,
                   'STOCK' AS asset_type,
                   'FIC_EQTY_TRADE' AS source_talbe,
                   'STOCK' AS PRO_TYPE,
                   'DTS전송 시, 원테이블의 일부 칼럼만 전송' AS des
            
            FROM  FIC_EQTY_TRADE A
            LEFT OUTER JOIN FIC_EQTY_INFO B
                         ON B.ASSET_CODE = A.ASSET_CODE
            
            WHERE  A.valdate >= '{pstartdate}'
              AND  A.valdate <= '{penddate}' 
            '''
            execute(query)

        elif progress_type == "FUT":

            query = f'''
            INSERT INTO TEST_CASH_FLOW
        
            SELECT LAST_STLM_DATE AS VALDATE,
                   LAST_TR_DATE AS DEAL_DATE,
                   (CASE WHEN PSTN_CLS_CODE=1 THEN -1 
                        ELSE 1 
                    END) AS IN_OUT,
                   (CASE substr(iscd,2,3) WHEN '175' THEN 'USD'
                    WHEN '176' THEN 'JPY'
                    WHEN '177' THEN 'EUR'
                    WHEN '178' THEN 'CNY' 
                    END) as CCY,
                   ACDL_STLM_QTY AS CASH_AMT,
                   '실물인수도' AS CASH_TYPE,
                   FNCD AS FUND_CODE,
                   ISCD AS BIZ_DEAL_CODE,
                   ISCD AS ASSET_CODE,
                   '장내선물' AS ASSET_TYPE,
                   'TBFNEP001L00' AS SOURCE_TABLE,
                   'MARKET_FUTURE' AS PRO_TYPE,
                   NULL AS DES
            
            FROM TBFNEP001L00
            
            WHERE FNCD IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE =352)
              AND LAST_STLM_DATE >= '{pstartdate}'
              AND LAST_STLM_DATE <= '{penddate}'
            
            UNION
            
            SELECT LAST_STLM_DATE AS VALDATE,
                   LAST_TR_DATE AS DEAL_DATE,
                   CASE WHEN PSTN_CLS_CODE=1 THEN 1 
                        ELSE -1 
                   END AS IN_OUT,
                   'KRW' AS CCY,
                   ACDL_STLM_AMT AS CASH_AMT,
                   '실물인수도' AS CASH_TYPE,
                   FNCD AS FUND_CODE,
                   ISCD AS BIZ_DEAL_CODE,
                   ISCD AS ASSET_CODE,
                   '장내선물' AS ASSET_TYPE,
                   'TBFNEP001L00' AS SOURCE_TABLE,
                   'MARKET_FUTURE' AS PRO_TYPE,
                   NULL AS DES
            
            FROM TBFNEP001L00
            
            WHERE FNCD IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE =352)
              AND LAST_STLM_DATE >= '{pstartdate}'
              AND LAST_STLM_DATE <= '{penddate}'
            '''
            execute(query)