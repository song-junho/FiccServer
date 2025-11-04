import pandas as pd
import server
from server.db.query_pkg.fic_mkt_data import FicMktData
from server.db.ficc_sql import read_sql, execute

__all__ = ["TEST_OB"]


class TEST_OB:

    def __init__(self, close_date=None):

        self.close_date = server.close_date if close_date is None else close_date

    def update_kcar_bond_info(self):

        query = f'''
        UPDATE FIC_BOND_INFO
        SET BOND_SECTOR = 'F212', BOND_SECTOR_NAME = '회사채무보증공모채AAA'
        WHERE BOND_CODE in ('KR6476448E27','KR6494558EA2','KR6494559EA0','KR60020J8F39','KR60020J9F38')
        '''
        execute(query)

    def rcps_pl_convert(self):
        '''
        IF_BOND_DATA 업데이트
         - KR703949K031 코드 data 업데이트
        '''

        query = \
        f'''
        delete IF_BOND_DATA
        where 1=1
        and tdate = '{self.close_date}'
        and code = 'KR703949K031'
        '''
        execute(query)

        query = \
        f'''
        insert into IF_BOND_DATA
            select '{self.close_date}',
                'KR703949K031', 
                10000*(marketprice + ACCRUEDINCOME + ACCRUEDINCOME2)/(position1*150417),
                10000*(marketprice + ACCRUEDINCOME + ACCRUEDINCOME2)/(position1*150417),
                0,0,0,0,0,0,0,0,
                'KAP'
            from MAC60T00
            where 1=1
            and tdate = '{self.close_date}'
            and g_code = 'KR703949K031'
        '''
        execute(query)

    def del_fic_bond_info(self, passettype:int):

        query = \
            f'''
        DELETE FROM FIC_BOND_INFO
        WHERE  ISSUE_DATE = {self.close_date}
          AND  asset_type = {passettype}
          AND  data_source > 9
        '''
        execute(query)

    def gen_finantial_rp_info(self):

        kor_name_info = \
            '''
            (select kor_name
            from kor_name_info
            where 1=1
            and eng_name = '{}')
            '''

        query = \
            f'''
        INSERT INTO FIC_BOND_INFO
        SELECT A.bond_code AS bond_code,
        {kor_name_info.format('foreign_repo')} AS bond_name,
        11 as asset_type,
        A.repo_tr_crcd as bond_ccy,
        (CASE WHEN A.repo_tr_cls_code = 1 THEN {kor_name_info.format('shinyoung_security')}
            ELSE B.tr_cnrp_name
        END) AS issuer_name,
        1 AS seniority,
        A.TR_DATE AS issue_date,
        A.rprc_date as mty_date,
        A.rprc_date as act_mty_date,
        A.frcr_byng_amt AS issue_amt,
        A.frcr_byng_amt AS list_amt,
        'RPAA-'AS bond_sector,
        'RPAA-' AS bond_sector_name,
        'AA-' AS credit_grade,
        null AS muni_type,
        null AS cond_capital_type ,
        0 AS hybrid,
        1 as bond_type,
        0 as equity_opt_type,
        null as term_opt_type,
        null as abs_type,
        1 as strip_type,
        1 as cpn_freq,
        FIX_FLXB_CLS_CODE as cpn_type,
        1 as cpn_payment_type,
        A.frcr_stpl_inrt/100 as cpn_rate,
        'FIXED' as rate_id,
        1 as mult_margin,
        ADTN_MNRT/100 as add_margin,
        4 as guarantee_type,
        null AS guarantor_name,
        3 as day_cnt_basis,
        1 as roll_conv,
        0 as adjusted,
        1 as end_roll_conv,
        0 as end_adjust,
        0 as reset_lag,
        0 as longperiod,
        1 as fromend,
        0 as eom,
        1 as payend,
        0 as odd_int_dcb,
        1 as redemption_type,
        null as split_redemption_type,
        null as inflation_bond,
        1 as issue_type,
        0 as delist,
        null as delist_date,
        A.byng_date as update_date,
        A.bond_code as bond_short_code,
        0 as extr_cpn,
        1 as ncr_exclude,
        2 as eval_source,
        10 as data_source,
        0 as manual_flag,
        0 as irregular_cpn
        FROM   (SELECT A.*, 'RP'||A.tr_date||A.tr_srno AS bond_code
                FROM TBFNBR001L00@GDW A
                WHERE  A.fncd IN (SELECT fund_code FROM fic_fund_code WHERE dep_type =352)
                  AND  A.TR_DATE = '{self.close_date}') A
        LEFT OUTER JOIN TBFNIB001M00 B
             ON B.risk_tr_cnrp_code = A.risk_tr_cnrp_code
        '''
        execute(query)

    def del_manual_trade(self):

        query = \
            f'''
        DELETE FROM FIC_BOND_TRADE
        WHERE  TDATE = '{self.close_date}'
          AND  data_source = 2
        '''
        execute(query)

    def gen_rcps_trade(self):
        query = \
            f'''
        INSERT INTO FIC_BOND_TRADE
        select
          99 AS DEAL_SEQ,
          DEAL_DT AS TDATE,
          BOND_CCY AS CCY,
          CASE GDS_TP WHEN '02' THEN -1 ELSE 1 END AS SELL_BUY,
          '99991231' AS VALDATE,
          (CASE GDS_TP WHEN '02' THEN -1 ELSE 1 END) * DEAL_QTY * 150417 AS NOTIONAL,
          1 AS UNIT_CLEAN,
          0 AS UNIT_INT,
          1 AS UNIT_FULL,
          (CASE GDS_TP WHEN '02' THEN -1 ELSE 1 END) * DEAL_QTY * 150417 AS CLEAN_AMT,
          0 AS INT_AMT,
          (CASE GDS_TP WHEN '02' THEN -1 ELSE 1 END) * DEAL_QTY * 150417 AS FULL_AMT,
          'Convert' AS CPARTY_NAME,
          C_FUND_CODE AS FUND_CODE,
          STD_STK_CODE AS BOND_CODE,
          I.BOND_NAME AS BOND_NAME,
          0 AS YIELD,
          2 AS DATA_SOURCE
          
        from MAC60T12 T
        LEFT OUTER JOIN FIC_BOND_INFO I ON T.STD_STK_CODE = I.BOND_CODE
        where deal_dt = '{self.close_date}'
          and STD_STK_CODE = 'KR703949K031'
        '''
        execute(query)

        hacked_value = '키움증권4우선주(전환상환)'.encode('euc-kr').hex().upper()
        execute(f"UPDATE FIC_BOND_TRADE SET BOND_NAME = UTL_RAW.CAST_TO_VARCHAR2('{hacked_value}') WHERE BOND_CODE = 'KR703949K031' AND TDATE = '{self.close_date}'")

    def del_finantial_rp_trade(self):

        query = \
            f'''
        DELETE FROM FIC_BOND_TRADE
        WHERE  TDATE = '{self.close_date}'
          AND  data_source = 10
        '''
        execute(query)

    def gen_finantial_rp_trade(self):

        kor_name_info = \
        '''
        (select kor_name
        from kor_name_info
        where 1=1
        and eng_name = '{}')
        '''

        query = \
            f'''
        INSERT INTO FIC_BOND_TRADE
        /* 외화기관 Repo 가입시 */
        SELECT A.tr_srno as deal_seq,
               A.TR_DATE AS tdate,
               A.repo_tr_crcd AS ccy,
               DECODE(A.repo_tr_cls_code,1,-1, 1) as sell_buy,
               A.byng_date AS valdate,
               DECODE(A.repo_tr_cls_code,1,-1, 1) * A.frcr_byng_amt AS notional,
               1 AS unit_clean,
               0 AS unit_int,
               1 AS unit_full,
               DECODE(A.repo_tr_cls_code,1,-1, 1) * A.frcr_byng_amt AS clean_amt,
               0 AS int_amt,
               DECODE(A.repo_tr_cls_code,1,-1, 1) * A.frcr_byng_amt AS full_amt,
               B.tr_cnrp_name AS cpart_name,
               A.fncd AS fund_code,
               'RP'||A.tr_date||A.tr_srno AS bond_code, /*이게 문제다다다다닫*/
               {kor_name_info.format('foreign_repo')} AS bond_name,
               A.frcr_stpl_inrt/100 AS yield,
               10 AS data_source
        FROM   TBFNBR001L00 A

        LEFT OUTER JOIN TBFNIB001M00 B
                     ON B.risk_tr_cnrp_code = A.risk_tr_cnrp_code

        WHERE  A.fncd IN (SELECT fund_code FROM fic_fund_code WHERE dep_type =352)
          AND  A.TR_DATE = '{self.close_date}'

        UNION

        /* 외화기관 Repo 만기시 */
        SELECT A.tr_srno as deal_seq,
               A.rprc_date AS tdate,
               A.repo_tr_crcd AS ccy,
               DECODE(A.repo_tr_cls_code,1, 1, -1) as sell_buy,
               A.rprc_date AS valdat,
               DECODE(A.repo_tr_cls_code,1, 1, -1) * A.frcr_byng_amt AS notional,
               1 AS unit_clean,
               0 AS unit_int,
               1 AS unit_full,
               DECODE(A.repo_tr_cls_code,1, 1, -1)* A.frcr_byng_amt AS clean_amt,
               0 AS int_amt,
               DECODE(A.repo_tr_cls_code,1, 1, -1) * A.frcr_byng_amt AS full_amt,
               '000' AS cpart_name,
               A.fncd AS fund_code,
               'RP'||A.tr_date||A.tr_srno AS bond_code, /*이게 문제다다다다닫*/
               {kor_name_info.format('foreign_repo')} AS bond_name,
               A.frcr_stpl_inrt/100 AS yield,
               10 AS data_source

        FROM   TBFNBR001L00@GDW A

        LEFT OUTER JOIN TBFNIB001M00 B
                     ON B.risk_tr_cnrp_code = A.risk_tr_cnrp_code

        WHERE  A.fncd IN (SELECT fund_code FROM fic_fund_code WHERE dep_type =352)
          AND  A.rprc_date = '{self.close_date}'
        '''
        execute(query)

    def del_foreign_bond_inner_trade(self):

        query = \
            f'''
        DELETE FROM FIC_BOND_TRADE
        WHERE  TDATE = '{self.close_date}'
          AND  data_source = 11
        '''
        execute(query)

    def gen_foreign_bond_inner_trade(self):

        query = \
        f'''
        INSERT INTO FIC_BOND_TRADE
        WITH BASE AS (
            -- (1) A가 매도/매수일 때 케이스1
            SELECT 
                /*SRC*/ 1 AS SRC,
                A.DEAL_DATE                         AS TDATE,
                A.CRCD                              AS CCY,
                CASE WHEN A.FX_DEAL_CLS_CODE = 1 THEN  1 ELSE -1 END AS SELL_BUY,
                A.STLM_DATE                         AS VALDATE,
                (CASE WHEN A.FX_DEAL_CLS_CODE = 1 THEN  1 ELSE -1 END) * A.FRCR_FCVL_AMT AS NOTIONAL,
                A.FRCR_TR_UNPR_RATE/100             AS UNIT_CLEAN,
                TRUNC(A.FRCR_INT_SMTN_AMT/A.FRCR_FCVL_AMT, 8) AS UNIT_INT,
                TRUNC(A.FRCR_TR_AMT/A.FRCR_FCVL_AMT, 8) AS UNIT_FULL,
                (CASE WHEN A.FX_DEAL_CLS_CODE = 1 THEN  1 ELSE -1 END) * A.FRCR_DEAL_AMT AS CLEAN_AMT,
                (CASE WHEN A.FX_DEAL_CLS_CODE = 1 THEN  1 ELSE -1 END) * A.FRCR_INT_SMTN_AMT AS INT_AMT,
                (CASE WHEN A.FX_DEAL_CLS_CODE = 1 THEN  1 ELSE -1 END) * A.FRCR_TR_AMT AS FULL_AMT,
                A.SELN_MGRI_FNCD                    AS CPARTY_NAME,
                A.MGRI_FNCD                         AS FUND_CODE,
                A.ISCD                              AS BOND_CODE,
                B.BOND_NAME                         AS BOND_NAME,
                0                                   AS YIELD,
                11                                  AS DATA_SOURCE
            FROM TBFNXT005L00 A
            LEFT JOIN FIC_BOND_INFO B ON B.BOND_CODE = A.ISCD
            WHERE A.DEAL_DATE = '{self.close_date}'
              AND A.FX_BSWR_CLS_CODE = 'X'
              AND A.MGRI_FNCD IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)
        
            UNION ALL
        
            -- (2) A가 반대 포지션인 케이스2
            SELECT 
                /*SRC*/ 2 AS SRC,
                A.DEAL_DATE                         AS TDATE,
                A.CRCD                              AS CCY,
                CASE WHEN A.FX_DEAL_CLS_CODE = 1 THEN -1 ELSE  1 END AS SELL_BUY,
                A.STLM_DATE                         AS VALDATE,
                (CASE WHEN A.FX_DEAL_CLS_CODE = 1 THEN -1 ELSE  1 END) * A.FRCR_FCVL_AMT AS NOTIONAL,
                A.FRCR_TR_UNPR_RATE/100             AS UNIT_CLEAN,
                TRUNC(A.FRCR_INT_SMTN_AMT/A.FRCR_FCVL_AMT, 8) AS UNIT_INT,
                TRUNC(A.FRCR_TR_AMT/A.FRCR_FCVL_AMT, 8) AS UNIT_FULL,
                (CASE WHEN A.FX_DEAL_CLS_CODE = 1 THEN -1 ELSE  1 END) * A.FRCR_DEAL_AMT AS CLEAN_AMT,
                (CASE WHEN A.FX_DEAL_CLS_CODE = 1 THEN -1 ELSE  1 END) * A.FRCR_INT_SMTN_AMT AS INT_AMT,
                (CASE WHEN A.FX_DEAL_CLS_CODE = 1 THEN -1 ELSE  1 END) * A.FRCR_TR_AMT AS FULL_AMT,
                A.MGRI_FNCD                         AS CPARTY_NAME,
                A.SELN_MGRI_FNCD                    AS FUND_CODE,
                A.ISCD                              AS BOND_CODE,
                B.BOND_NAME                         AS BOND_NAME,
                0                                   AS YIELD,
                11                                  AS DATA_SOURCE
            FROM TBFNXT005L00 A
            LEFT JOIN FIC_BOND_INFO B ON B.BOND_CODE = A.ISCD
            WHERE A.DEAL_DATE = '{self.close_date}'
              AND A.FX_BSWR_CLS_CODE = 'X'
              AND A.SELN_MGRI_FNCD IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)
        )
        SELECT
            /* 중복행마다 1,2,3… 부여 */
            ROW_NUMBER() OVER (
                PARTITION BY
                    TDATE, CCY, SELL_BUY, VALDATE, NOTIONAL,
                    UNIT_CLEAN, UNIT_INT, UNIT_FULL,
                    CLEAN_AMT, INT_AMT, FULL_AMT,
                    CPARTY_NAME, FUND_CODE, BOND_CODE, BOND_NAME,
                    YIELD, DATA_SOURCE
                ORDER BY SRC
            ) AS DEAL_SEQ,
            TDATE, CCY, SELL_BUY, VALDATE, NOTIONAL,
            UNIT_CLEAN, UNIT_INT, UNIT_FULL,
            CLEAN_AMT, INT_AMT, FULL_AMT,
            CPARTY_NAME, FUND_CODE, BOND_CODE, BOND_NAME,
            YIELD, DATA_SOURCE
        FROM BASE
        '''
        execute(query)

    def funding_spot_close(self, p_start_date, p_value_date, p_base_ccy):

        # 1. 삭제
        query = f'''
        delete from fic_funding_spot
        where  1=1
        and tdate >= '{p_start_date}'
        and tdate <= '{p_value_date}'
        '''
        execute(query)

        # 2. 일자에 해당되는 환율 설정
        valuedate, lastdate, basicrate = FicMktData.ccy_dateseq(p_start_date, p_value_date, p_base_ccy,
                                                                p_base_ccy)

        query = f'''
        WITH fic_spot_data AS
          (
           SELECT *
           FROM   FIC_FUNDING_SPOT
           WHERE  tdate = '{lastdate}'

          ),

          /* fic_cash_flow_funding에서 valuedate에 매칭되는 가상채권의 cash_flow 추출 */
          new_spot_data AS
          (
            SELECT A.TDATE AS tdate,
                   '{p_base_ccy}' AS base_ccy,
                   A.CCY AS ccy,
                   A.FUND_CODE,
                   NVL(SUM(A.notional),0) AS DAILY_SPOT,
                   'vbond_cpn' AS POSITION_SOURCE
    
            FROM   FIC_CASH_FLOW_FUNDING A
            
            WHERE  A.TDATE = '{valuedate}'
              AND  A.CCY <> 'KRW'
            
            GROUP BY A.TDATE, A.FUND_CODE, A.CCY
          ),
          
          /* mmkt_ccy_basic에서 valuedate에 매칭되는 매매기준율을 추출 */
          basic_data AS
          (
           SELECT *
           FROM   mmkt_ccy_basic
           WHERE  tdate = '{valuedate}'
             AND  ccy = '{p_base_ccy}'
          )
          
        /* 만들어진 세 테이블을 이용하여, valuedate의 fic_funding_spot data를 생성
           단, book_rate(장부환율)은 가독성 문제로 뒤에 생성 */
        SELECT '{valuedate}' AS tdate,
               NVL(A.base_ccy,B.base_ccy) AS baseccy,
               NVL(A.ccy, B.ccy) AS ccy,
               NVL(A.fund_code, B.fund_code) AS fundcode,
               NVL(A.spot_position,0) + NVL(B.daily_spot,0) AS spotposition,
               NVL(A.book_amt,0)+NVL(C.basic,0)*NVL(B.daily_spot,0) AS bookamt,
               NVL(C.basic,NVL(D.basic,0)) AS basicrate,
               NVL(C.basic,NVL(D.basic,0))*(NVL(A.spot_position,0) + NVL(B.daily_spot,0)) AS evalamt,
               NVL(B.position_source, A.position_source) AS positionsource
        FROM   fic_spot_data A
        
        FULL OUTER JOIN new_spot_data B
                     ON B.base_ccy = A.base_ccy
                    AND B.ccy = A.ccy
                    AND B.fund_code= A.fund_code
                    
       LEFT OUTER JOIN basic_data C
                    ON C.ccy = A.base_ccy
                   AND C.ccy2 = A.ccy

       LEFT OUTER JOIN basic_data D
                    ON D.ccy = B.base_ccy
                   AND D.ccy2 = B.ccy
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))

        for _, rows in df.iterrows():
            bookrate = 0 if rows["spotposition"] == 0 else round(rows["bookamt"]/rows["spotposition"], 8)

            query = f'''
            INSERT INTO fic_funding_spot
              VALUES('{rows["tdate"]}', '{rows["baseccy"]}', '{rows["ccy"]}', '{rows["fundcode"]}', {rows["spotposition"]}, {bookrate}, {rows["bookamt"]}, 
                     {rows["basicrate"]}, {rows["evalamt"]}, '{rows["positionsource"]}')
            '''
            execute(query)

    def convexity_adjust(self, ptdate):

        query = f'''
        SELECT    
            R_YTM.ASSET_TYPE, 
            R_YTM.FUND_CODE, 
            R_YTM.ASSET_CODE, 
            R_YTM.RISK_CCY, 
            R_YTM.RISK_VALUE/R_CURVE.RISK_SUM AS RATIO
        FROM
            FIC_CURVE_RISK R_YTM

        LEFT OUTER JOIN
            (
                SELECT
                    TDATE, ASSET_TYPE, ASSET_CODE, FUND_CODE, SUM(RISK_VALUE) AS RISK_SUM
                FROM
                    FIC_CURVE_RISK
                WHERE
                    TDATE = '{ptdate}' AND RISK_TYPE = 'DELTA'
                GROUP BY 
                    TDATE, ASSET_TYPE, ASSET_CODE, FUND_CODE
            ) R_CURVE ON R_YTM.ASSET_CODE = R_CURVE.ASSET_CODE AND R_YTM.FUND_CODE = R_CURVE.FUND_CODE

        WHERE
            R_YTM.TDATE = '{ptdate}' AND 
            R_YTM.RISK_TYPE = 'DELTA_YTM' AND
            R_YTM.FUND_CODE IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)

        ORDER BY R_YTM.RISK_CCY, R_YTM.ASSET_TYPE, R_YTM.ASSET_CODE, R_YTM.FUND_CODE
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df_curve_risk = df.copy()

        # Update
        for i, rows in df_curve_risk.iterrows():
            query = f'''
            UPDATE FIC_CURVE_RISK
            SET
                RISK_VALUE = RISK_VALUE * {rows["ratio"]}

            WHERE
                TDATE = '{ptdate}' AND
                RISK_TYPE = 'DELTA' AND
                ASSET_TYPE = '{rows["asset_type"]}' AND
                FUND_CODE = '{rows["fund_code"]}' AND
                ASSET_CODE = '{rows["asset_code"]}' AND
                RISK_CCY = '{rows["risk_ccy"]}'
            '''
            execute(query)

    def delete_flt_repo_delta(self, tdate):
        query = f'''
        DELETE
        FROM FIC_CURVE_RISK
        WHERE TDATE = '{tdate}'
          AND ASSET_TYPE = 'REPO'
          AND ASSET_CODE IN (SELECT BOND_CODE FROM FIC_BOND_INFO WHERE ASSET_TYPE = 11 AND CPN_TYPE = 2)
        '''
        execute(query)
        return 0

    def get_bond_deltasum(self, ptdate, passet_type, pccy):

        query = f'''
        SELECT 
            DELTASUM.ASSET_CODE,
            DELTASUM.FUND_CODE,
            DELTASUM.NOTIONAL,
            NVL(DELTASUM_OPT.DELTASUM, DELTASUM.DELTASUM) AS DELTASUM, 
            DELTASUM_OPT.DELTASUM AS OPT_DELTASUM, 
            DELTASUM.DELTASUM AS MTY_DELTASUM, 
            CASE WHEN KAP.DIRTYPRICE <> 0 THEN KAP.DIRTYPRICE ELSE BOOK.EVAL_AMT/DELTASUM.NOTIONAL* (CASE INFO.BOND_CCY WHEN 'KRW' THEN 10000 ELSE 100 END) END AS KAPPRICE,
            KAP.ENDPRICE AS CLEANPRICE,
            NVL(KAP.YTM/100, 0) AS KAPYTM,
            INFO.MTY_DATE AS MTY_DATE, 
            NVL(OPT.NOM_PAY_DATE, INFO.MTY_DATE) AS OPT_DATE 
        FROM

        (
        SELECT 
            CURVE_RISK.ASSET_CODE, 
            CURVE_RISK.FUND_CODE, 
            CURVE_RISK.NOTIONAL,
            SUM(CURVE_RISK.RISK_VALUE) AS DELTASUM
        FROM 
            FIC_CURVE_RISK CURVE_RISK

        LEFT OUTER JOIN

            (SELECT BOND_CODE, MIN(NOM_PAY_DATE) AS NOM_PAY_DATE
             FROM FIC_BOND_OPT
             WHERE NOM_PAY_DATE > '{ptdate}' AND
                   NVL(IS_BUCKET, 1) <> 0
             GROUP BY BOND_CODE) OPT_MTYDATE ON OPT_MTYDATE.BOND_CODE = CURVE_RISK.ASSET_CODE

        WHERE
            CURVE_RISK.TDATE = '{ptdate}' AND
            CURVE_RISK.ASSET_TYPE = (CASE '{passet_type}' WHEN 'ALL' THEN CURVE_RISK.ASSET_TYPE ELSE '{passet_type}' END) AND
            CURVE_RISK.RISK_TYPE = 'DELTA' AND
            CURVE_RISK.RISK_CCY = '{pccy}' AND
            CURVE_RISK.FUND_CODE IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)
        GROUP BY 
            CURVE_RISK.ASSET_CODE, CURVE_RISK.FUND_CODE, CURVE_RISK.NOTIONAL
        ) DELTASUM


        LEFT OUTER JOIN

        (
         SELECT 
            CURVE_RISK.ASSET_CODE, 
            CURVE_RISK.FUND_CODE, 
            CURVE_RISK.NOTIONAL,
            CURVE_RISK.RISK_TYPE,
            SUM(CURVE_RISK.RISK_VALUE) AS DELTASUM

        FROM 
            FIC_CURVE_RISK CURVE_RISK

        LEFT OUTER JOIN

            (SELECT BOND_CODE, MIN(NOM_PAY_DATE) AS NOM_PAY_DATE
             FROM FIC_BOND_OPT
             WHERE NOM_PAY_DATE > '{ptdate}' AND
                   NVL(IS_BUCKET, 1) <> 0
             GROUP BY BOND_CODE) OPT_MTYDATE ON OPT_MTYDATE.BOND_CODE = CURVE_RISK.ASSET_CODE

        WHERE
            CURVE_RISK.TDATE = '{ptdate}' AND
            CURVE_RISK.ASSET_TYPE = '{passet_type}' AND
            CURVE_RISK.RISK_CCY = '{pccy}' AND
            CURVE_RISK.RISK_TYPE = 'DELTA_OPT'
        GROUP BY 
            CURVE_RISK.ASSET_CODE, CURVE_RISK.FUND_CODE, CURVE_RISK.RISK_TYPE, CURVE_RISK.NOTIONAL
        ) DELTASUM_OPT ON DELTASUM.ASSET_CODE = DELTASUM_OPT.ASSET_CODE AND DELTASUM.FUND_CODE = DELTASUM_OPT.FUND_CODE



        LEFT OUTER JOIN
            IF_BOND_DATA KAP ON KAP.CODE = DELTASUM.ASSET_CODE AND
                                KAP.DATASOURCE = 'KAP' AND
                                KAP.TDATE = '{ptdate}'

        LEFT OUTER JOIN
            (SELECT BOND_CODE, MIN(NOM_PAY_DATE) AS NOM_PAY_DATE
             FROM FIC_BOND_OPT
             WHERE NOM_PAY_DATE > '{ptdate}' AND
                   NVL(IS_BUCKET,1) <> 0
             GROUP BY BOND_CODE) OPT ON OPT.BOND_CODE = DELTASUM.ASSET_CODE

        LEFT OUTER JOIN
            FIC_BOND_INFO INFO ON INFO.BOND_CODE = DELTASUM.ASSET_CODE

        LEFT OUTER JOIN
            FIC_BOND_BOOK BOOK ON BOOK.BOND_CODE = DELTASUM.ASSET_CODE AND BOOK.FUND_CODE = DELTASUM.FUND_CODE AND BOOK.NOTIONAL <> 0 AND BOOK.TDATE = '{ptdate}'
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        return df