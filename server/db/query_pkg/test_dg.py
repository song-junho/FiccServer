import pandas as pd
import server
from server.db.ficc_sql import read_sql, execute

__all__ = ["TEST_DG"]


class TEST_DG:

    def __init__(self, close_date=None):

        self.close_date = server.close_date if close_date is None else close_date

    def gen_fx_fwd_position(self, ptdate, pdeptype):

        # FIC_FX_POSITION 금일 데이텨 초기화
        query = f'''
        DELETE FROM FIC_FX_POSITION    
        WHERE 
            TDATE = '{ptdate}' AND 
            FWD_FLAG = 1 AND
            DEP_TYPE = '{pdeptype}'
        '''
        execute(query)

        # 1. FX FWD POSITION
        if pdeptype == "FICCDER":
            query = f'''
            INSERT INTO FIC_FX_POSITION
            (
                    SELECT 
                    FX.TDATE,
                    FX.CCY,
                    FX.ASSET_TYPE,
                    NVL(FX.POSITION,0) AS POSITION,
                    ROUND(EX2.BASIC / EX1.BASIC,4)AS RATE,
                    1 AS FWD_FLAG,
                    '{pdeptype}' AS DEP_TYPE
                FROM
                    (
                        SELECT
                            '{ptdate}' AS TDATE,
                            FX.CCY2 AS CCY,
                            'FX' AS ASSET_TYPE,
                            SUM(FX.NOTIONAL) AS POSITION
                        FROM
                            FIC_CCY_TRADE FX
                        WHERE
                            FX.FUND_CODE IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352) AND
                            FX.TDATE <= '{ptdate}' AND
                            FX.VALDATE > '{ptdate}' AND
                            FX.TRADE_TYPE = 'f' 
                        GROUP BY 
                            FX.CCY2
                    ) FX
                LEFT OUTER JOIN 
                (
                SELECT 
                        CCY,
                        CCY2,
                        BASIC
                FROM MMKT_CCY_BASIC
                WHERE tdate = '{ptdate}'
                      and ccy='KRW' ) EX1 ON FX.CCY = EX1.CCY2
                LEFT OUTER JOIN
                (
                select 
                        CCY,
                        CCY2,
                        BASIC
                from mmkt_ccy_basic
                where tdate = '{ptdate}'
                      and ccy='KRW' and ccy2='USD') EX2 ON EX1.CCY = EX2.CCY  
                             
            )
            '''
            execute(query)

        elif pdeptype == "ALL":
            query = f'''
            INSERT INTO FIC_FX_POSITION
            (
                SELECT 
                    FX.TDATE,
                    FX.CCY,
                    FX.ASSET_TYPE,
                    NVL(FX.POSITION,0) AS POSITION,
                    ROUND(EX2.BASIC / EX1.BASIC,4)AS RATE,
                    1 AS FWD_FLAG,
                    '{pdeptype}' AS DEP_TYPE
                FROM
                    (
                        SELECT
                            '{ptdate}' AS TDATE,
                            FX.CCY2 AS CCY,
                            'FX' AS ASSET_TYPE,
                            SUM(FX.NOTIONAL) AS POSITION
                            
                        FROM
                            FIC_CCY_TRADE FX
                        WHERE
                            --FX.FUND_CODE <> '199' AND -- 선물환한도 초과 보고 기준이 본점(199: 아카시아펀드 헷지용 15 mio B/S)도 포함.
                            FX.TDATE <= '{ptdate}' AND
                            FX.VALDATE > '{ptdate}' AND
                            FX.TRADE_TYPE = 'f' 
                            
                        GROUP BY 
                            FX.CCY2
                    ) FX
                
                LEFT OUTER JOIN 
               (
                SELECT 
                        CCY,
                        CCY2,
                        BASIC
                FROM MMKT_CCY_BASIC
                WHERE tdate = '{ptdate}'
                      and ccy='KRW' ) EX1 ON FX.CCY = EX1.CCY2
                
                LEFT OUTER JOIN
                (
                select 
                        CCY,
                        CCY2,
                        BASIC
                from mmkt_ccy_basic
                where tdate = '{ptdate}'
                      and ccy='KRW' and ccy2='USD') EX2 ON EX1.CCY = EX2.CCY  
                 
            )
            '''
            execute(query)

        # 2. CRS
        query = f'''
        INSERT INTO FIC_FX_POSITION
        (
            SELECT 
                CRS.TDATE,
                CRS.CCY,
                'CRS' AS ASSET_TYPE,
                NVL(CRS.POSITION,0) AS POSITION,
                ROUND(EX2.BASIC / EX1.BASIC,4)AS RATE,
                1 AS FWD_FLAG,
                '{pdeptype}' AS DEP_TYPE
            FROM
                (
                    SELECT 
                        '{ptdate}' AS TDATE,
                        CRS.CCY2 AS CCY,
                        'CRS' AS ASSET_TYPE,
                        -SUM(PAY_REC * NOTIONAL) AS POSITION
                        
                    FROM
                        FIC_SWAP_TRADE CRS 
                    
                    WHERE
                        CRS.MTY_DATE > '{ptdate}' AND
                        CRS.TRADE_DATE <= '{ptdate}' AND
                        CRS.TRADE_TYPE in (1,2) AND
                        CRS.TRADE_STATUS = 1 
                    
                    GROUP BY
                        CRS.CCY2
                ) CRS
        
            LEFT OUTER JOIN 
               (
                SELECT 
                        CCY,
                        CCY2,
                        BASIC
                
                FROM MMKT_CCY_BASIC
                WHERE tdate = '{ptdate}'
                      and ccy='KRW' ) EX1 ON CRS.CCY = EX1.CCY2
                
                LEFT OUTER JOIN
                (
                select 
                        CCY,
                        CCY2,
                        BASIC
                from mmkt_ccy_basic
                where tdate = '{ptdate}'
                      and ccy='KRW' and ccy2='USD') EX2 ON EX1.CCY = EX2.CCY  
        )
            '''
        execute(query)

        # 3. USD FUTURES
        query = f'''
        INSERT INTO FIC_FX_POSITION
        (
            SELECT 
                FUT.TDATE,
                FUT.CCY,
                FUT.ASSET_TYPE,
                NVL(FUT.POSITION,0) AS POSITION,
                ROUND(EX2.BASIC / EX1.BASIC,4)AS RATE,
                1 AS FWD_FLAG,
                '{pdeptype}' AS DEP_TYPE
            FROM
                (
                    SELECT
                        '{ptdate}' AS TDATE,
                        'USD' AS CCY,
                        'USDFUT' AS ASSET_TYPE,
                        SUM(B.NOTIONAL) AS POSITION
                
                    FROM 
                        FIC_BOND_BOOK B
                        
                    LEFT OUTER JOIN 
                        FIC_BOND_INFO I ON 
                            B.BOND_CODE = I.BOND_CODE
                            
                    WHERE
                        I.ASSET_TYPE = 5 AND
                        I.MTY_DATE > '{ptdate}' AND
                        B.NOTIONAL <> 0  AND
                        B.FUND_CODE IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352) AND
                        B.TDATE = '{ptdate}' 
                
                ) FUT
        
            LEFT OUTER JOIN
                      (
                SELECT 
                        CCY,
                        CCY2,
                        BASIC
                
                FROM MMKT_CCY_BASIC
                WHERE tdate = '{ptdate}'
                      and ccy='KRW' ) EX1 ON FUT.CCY = EX1.CCY2
                
                LEFT OUTER JOIN
                (
                select 
                        CCY,
                        CCY2,
                        BASIC
                from mmkt_ccy_basic
                where tdate = '{ptdate}'
                      and ccy='KRW' and ccy2='USD') EX2 ON EX1.CCY = EX2.CCY  
        
        )
        '''
        execute(query)

        # 4. USDKRW FX OPTION:  KRW / KRW 로 부킹되므로 현재 CCY를 'USD', EXRATE는 1로 하드코딩
        query = f'''
        INSERT INTO FIC_FX_POSITION
        (
            SELECT 
                FXO.TDATE,
                'USD' AS CCY,
                'FXO' AS ASSET_TYPE,
                NVL(FXO.POSITION,0) AS POSITION,
                1 AS RATE,
                1 AS FWD_FLAG,
                '{pdeptype}' AS DEP_TYPE
                
            FROM
                (
                    SELECT 
                        '{ptdate}' AS TDATE,
                        FXO.CCY2 AS CCY,
                        'FXO' AS ASSET_TYPE,
                        SUM(PAY_REC * NOTIONAL) AS POSITION
                        
                    FROM
                        FIC_SWAP_TRADE FXO 
                    
                    WHERE
                        FXO.MTY_DATE > '{ptdate}' AND
                        FXO.TRADE_DATE <= '{ptdate}' AND
                        FXO.TRADE_TYPE = 16 AND
                        FXO.TRADE_STATUS = 1 
                    
                    GROUP BY
                        FXO.CCY2
                ) FXO
            
            LEFT OUTER JOIN
               (
                SELECT 
                        CCY,
                        CCY2,
                        BASIC
                
                FROM MMKT_CCY_BASIC
                WHERE tdate = '{ptdate}'
                      and ccy='KRW' ) EX1 ON FXO.CCY = EX1.CCY2
                
                LEFT OUTER JOIN
                (
                select 
                        CCY,
                        CCY2,
                        BASIC
                from mmkt_ccy_basic
                where tdate = '{ptdate}'
                      and ccy='KRW' and ccy2='USD') EX2 ON EX1.CCY = EX2.CCY  
        )        
        '''
        execute(query)

    def update_msb_sectorinfo(self, ptdate):
        query = f'''
        UPDATE
        FIC_BOND_INFO 
        SET
            BOND_SECTOR = 'D000',
            BOND_SECTOR_NAME = '통안채'
        WHERE
            BOND_CODE IN (
                            SELECT CODE
                            FROM RAS.KBP_STDBOND
                            WHERE TDATE = '{ptdate}' AND CODE LIKE 'KR3%'
                         )
        '''
        execute(query)

    def get_bond_list_for_theta(self, ptdate, passettype, pbondccy):

        query = f'''
        SELECT *
        FROM
        (
            SELECT 
                BOOK.TDATE,
                
                CASE WHEN INFO.ASSET_TYPE = 1 THEN 'BOND'
                     WHEN INFO.ASSET_TYPE = 2 THEN 'CPSTB'
                     WHEN INFO.ASSET_TYPE = 4 THEN 'KRWFUT'
                     WHEN INFO.ASSET_TYPE = 6 THEN 'DEPO'                 
                     WHEN INFO.ASSET_TYPE IN (7,8) THEN 'DL'
                     WHEN INFO.ASSET_TYPE = 10 THEN 'USDFUT'
                     WHEN INFO.ASSET_TYPE = 11 THEN 'REPO'
                     ELSE 'ETC'
                END AS ASSET_TYPE,
                
                BOOK.FUND_CODE, 
                BOOK.BOND_CODE, 
                INFO.BOND_CCY, 
                BOOK.NOTIONAL, 
                BOOK.EVAL_AMT,
                NVL(ANAL.ANALYTICS_VAL,0) AS YIELD
                
            FROM 
                FIC_BOND_BOOK BOOK
            
            LEFT OUTER JOIN 
                FIC_BOND_INFO INFO ON 
                    INFO.BOND_CODE = BOOK.BOND_CODE
                    
            LEFT OUTER JOIN 
                MMKT_BOND_CURVE_NEW CURVE ON 
                    INFO.BOND_SECTOR = CURVE.CURVE_ID_KBP
                    
            LEFT OUTER JOIN 
                FIC_BOND_ANALYTICS ANAL ON 
                    BOOK.BOND_CODE = ANAL.ASSET_CODE AND 
                    ANAL.ANALYTICS_TYPE = 'YIELD' AND 
                    ANAL.TDATE = BOOK.TDATE AND
                    ANAL.FUND_CODE = BOOK.FUND_CODE
                    
            WHERE 
                BOOK.TDATE = '{ptdate}' AND 
                BOOK.NOTIONAL <> 0 AND 
                BOOK.FUND_CODE IN (SELECT FUND_CODE 
                                   FROM FIC_FUND_CODE 
                                   WHERE DEP_TYPE = 352) AND 
                
                --4: KRWFUT, 10: USDFUT 나중에 넣기
                INFO.ASSET_TYPE IN (1,2,6,7,8,11) AND 
                INFO.BOND_CCY = '{pbondccy}' AND
                -- 키움파트너스 (DLS638,639 500억씩 맞잡은거)
                BOOK.BOND_CODE NOT IN ('KR6296311840')
            
            UNION
                SELECT 
                    TDATE, 
                    'VBOND' AS ASSET_TYPE, 
                    FUND_CODE, 
                    ASSET_CODE AS BOND_CODE, 
                    CCY AS BOND_CCY, 
                    FUNDING_AMT_SALES AS NOTIONAL, 
                    (FUNDING_AMT_SALES + EVAL_PL)/FUNDING_AMT_SALES * (CASE CCY WHEN 'KRW' THEN 10000 ELSE 100 END) AS EVAL_AMT,
                    0 AS YIELD
                    
                FROM 
                    FIC_FUNDING_BOOK
                
                WHERE 
                    TDATE = '{ptdate}' AND
                    FUNDING_AMT_SALES <> 0 AND
                    CCY = '{pbondccy}' AND
                    FUND_CODE ='OZ995'
        )
        
        WHERE 
            ASSET_TYPE = CASE '{passettype}' WHEN 'ALL' THEN ASSET_TYPE ELSE '{passettype}' END
            
        ORDER BY
            ASSET_TYPE, BOND_CCY, BOND_CODE
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        return df

    def del_basisslope(self, ptdate, pccy1, pccy2):

        query = f'''
        delete from test_rate_spread
        where tdate = '{ptdate}' and
          (
          (curve_id_11 = '{pccy1}' || '{pccy2}' || '3l3lsprd' or curve_id_11 = '{pccy1}' || '{pccy2}' || '3l3lsprdcrs') and 
          (curve_id_12 = '{pccy1}' || '{pccy2}' || '3l3lsprd' or curve_id_12 = '{pccy1}' || '{pccy2}' || '3l3lsprdcrs')
          )
        '''
        execute(query)

    def gen_basisslope(self, ptdate, pccy1, pccy2):

        query = f'''
            INSERT INTO TEST_RATE_SPREAD
            select  
                st.tdate, 
                st.ccy as ccy_11,
                ed.curve_id as curve_id_11,
                ed.tenor_name as tenor_name_11,
                fic_numeric_pack.tenortolen(ed.tenor_name) as tenor_month_11,
                st.ccy2 as ccy_12, 
                st.curve_id as curve_id_12,
                st.tenor_name as tenor_name_12,
                fic_numeric_pack.tenortolen(st.tenor_name) as tenor_month_12,
                ed.val as mid_11,
                st.val as mid_12,
                (ed.val - st.val) as spread

            from mmkt_rate_processed st

            left outer join 
                mmkt_rate_processed ed on 
                    substr(st.curve_id, 1, 14) = substr(ed.curve_id, 1, 14) and 
                    substr(ed.curve_id, 1, 14) = 'krwusd3l3lsprd' and
                    ed.tdate = '{ptdate}'

            where 
                st.tdate = '{ptdate}' and 
                fic_numeric_pack.tenortolen(st.tenor_name) <= fic_numeric_pack.tenortolen(ed.tenor_name) and 
                substr(st.curve_id, 1, 14) = 'krwusd3l3lsprd' and
                st.ccy  = '{pccy1}' and 
                st.ccy2 = '{pccy2}' and 
                ed.ccy  = '{pccy1}' and 
                ed.ccy2 = '{pccy2}' and 
                fic_numeric_pack.tenortolen(st.tenor_name) >= 1 and
                fic_numeric_pack.tenortolen(st.tenor_name) <= 120 and
                fic_numeric_pack.tenortolen(ed.tenor_name) >= 1 and
                fic_numeric_pack.tenortolen(ed.tenor_name) <= 120

            order by
                fic_numeric_pack.tenortolen(st.tenor_name), 
                fic_numeric_pack.tenortolen(ed.tenor_name)
            '''
        execute(query)

