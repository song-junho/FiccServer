import pandas as pd
import server
from server.db.query_pkg.fic_mkt_data import FicMktData
from server.db.query_pkg.fic_numeric_pack import FicNumericPack
from server.db.ficc_sql import read_sql, execute
import numpy as np
from tqdm import tqdm

__all__ = ["TEST_MH"]


class TEST_MH:

    def __init__(self, close_date=None):

        self.close_date = server.close_date if close_date is None else close_date

    def check_kap_curve_data(self) -> pd.DataFrame:
        '''
        전일자 KAP 커브 데이터 개수

        :param start_date: 시작일자
        :param end_date: 종료일자
        :return: df
        '''

        query = \
            f'''
        select avg(count(*)) as cnt
        from if_rate_data
        where 1=1
            and tdate = '{self.close_date}'
        group by tdate
        '''
        df = read_sql(query, server.conn)

        return df

    def check_kap_stdbond(self) -> pd.DataFrame:
        '''
        전일자 KAP 지표물 데이터 개수

        :return: df
        '''
        query = \
            f'''
        select avg(count(*)) as cnt
        from ras.kbp_stdbond
        where 1=1
            and tdate = '{self.close_date}'
        group by tdate
        '''
        df = read_sql(query, server.conn)

        return df

    def check_bond_info_null(self) -> pd.DataFrame:
        '''
        전일자 신규거래 INFO 확인

        :return: df
        '''
        query = \
        f'''
        select bond_code, bond_name
        from fic_bond_trade
        where 1=1
            and tdate = '{self.close_date}'
            and bond_code not in ( select bond_code from fic_bond_info)
        '''
        df = read_sql(query, server.conn)

        return df

    def check_bond_sector(self) -> pd.DataFrame:
        '''
        전일자 거래 내역 중 채권 Info 유/무 확인
        :return:
        '''
        query = \
            f'''
        select i.bond_code as bond_code, i.bond_name as bond_name
        from fic_bond_trade t
        left outer join fic_bond_info i on t.bond_code = i.bond_code
        where 1=1
            and t.tdate = '{self.close_date}'
            and i.asset_type in (1, 2, 3)
            and t.sell_buy = 1
            and i.bond_ccy = 'KRW'
            and (
                    bond_sector not in ( select curve_id_kbp from MMKT_BOND_CURVE_NEW) 
                and bond_sector not in ('F141')
            )
        '''

        df = read_sql(query, server.conn)

        return df

    def check_ccy_basic(self) -> pd.DataFrame:
        '''
        외환 테이블 호출
        :return:
        '''
        query = \
            f'''
        select *
        from mmkt_ccy_basic
        where 1=1
            and tdate = '{self.close_date}'
        '''

        df = read_sql(query, server.conn)

        return df

    def calc_fvoci_bond(self, close_date):

        query=\
        f'''
        SELECT    
            BOND_CODE, 
            BOOK_CLEAN,
            EVAL_INT
        FROM FIC_BOND_BOOK B
        WHERE B.TDATE = '{close_date}'
          AND FUND_CODE = 'FORP9'
        ORDER BY BOND_CODE
        '''
        df = read_sql(query, server.conn)

        for i, rows in df.iterrows():

            bond_code = rows["BOND_CODE"]
            book_clean = rows["BOOK_CLEAN"]
            eval_int = rows["EVAL_INT"]

            query = \
            f'''
            UPDATE FIC_BOND_BOOK
            SET 
                EVAL_PL_CLEAN = 0,
                EVAL_AMT = {book_clean} + {eval_int},
                EVAL_PL = EVAL_PL_INT
            WHERE
                TDATE = '{close_date}' AND
                BOND_CODE = '{bond_code}' AND
                FUND_CODE = 'FORP9'
            '''
            execute(query)

    def funding_book_close(self, p_base_ccy):

        # 1. fic_funding_book 초기화
        query = f'''
         delete from fic_funding_book
        where  tdate = '{self.close_date}' 
        '''
        execute(query)

        # 2. 일자에 해당되는 환율 설정
        valuedate, lastdate, basicrate = FicMktData.ccy_dateseq(self.close_date, self.close_date, p_base_ccy, p_base_ccy)

        # 3. Funding Book 생성
        query = f''' 
                WITH today_vbond_data AS
                    (SELECT *
                     FROM   (select a.indv_iscd as asset_code, 
                                    e.abbr as asset_name, 
                                    a.prod_fncd as fund_code, 
                                    nvl(a.unas_crcd,'KRW') as ccy, 
                                    nvl(nvl(f.indt_mnrt_adjs_date, f0.indt_mnrt_adjs_date) ,'{valuedate}') as fixing_date, 
                                    nvl(nvl(f.vltn_sta_date, f0.vltn_sta_date),'{valuedate}') as start_date, 
                                    nvl(nvl(f.vltn_fin_date,f0.vltn_fin_date),'{valuedate}') as end_date, 
                                    nvl(nvl(f.prvs_date,f0.prvs_date) ,'{valuedate}') as pay_date, 

                                    nvl(decode(a.unas_crcd, 'KRW', f.ccls_mnrt, f.frcr_ccls_mnrt),0)/100 as fixing_rate, 
                                    nvl(a.prvs_adtn_mnrt,0)/100  as add_margin,                
                                    nvl((case a.deal_cls_code when '1' then -1 when '2' then 1 else 0 end)*a.INIS_MTRT_AMT*
                                        (case when a.stlm_date>'{valuedate}' then 0 else c.RMND_QTY end),0) as funding_amt, 
                                    nvl((case a.deal_cls_code when '1' then -1 when '2' then 1 else 0 end)*a.INIS_MTRT_AMT*
                                        (case when a.stlm_date>'{valuedate}' then 0 
                                              else (case when (a.excl_date<='{valuedate}' and f.vltn_fin_date>'{valuedate}' and decode(a.unas_crcd, 'KRW', f.int_amt, f.frcr_int_amt)<>0 )                           
                                                         then a.total_pblc_qty
                                                         else c.stlm_rmnd_qty 
                                                    end)
                                         end),0) as funding_amt_sp, 
                                    a.PRVS_INDT_MNRT_CODE as index_rate,

                                    1 as funding_source

                             from   tbsimo201m00 a
                             left outer join tbfnom021l00 c 
                                         on c.iscd=a.indv_iscd 
                                         and c.stnd_date='{valuedate}'
                                         and c.fncd = a.prod_fncd -- 속도개선
                             left outer join mha01m00 e 
                                         on e.stk_code=a.otc_fund_iscd             
                             left outer join tbsimo216l00 f 
                                         on f.indv_iscd=a.indv_iscd 
                                         and f.vltn_sta_date<='{valuedate}' 
                                         and f.vltn_fin_date>'{valuedate}'
                             left outer join tbsimo216l00 f0 
                                         on f0.indv_iscd=a.indv_iscd 
                                         and f0.seq_srno = 1
                                         and f0.vltn_fin_date>'{valuedate}'

                             where  a.intrt=0
                             AND  a.prod_kind_code=00
                             and  a.prod_fncd='OZ995'
                             and  a.pblc_date<='{valuedate}' 
                             and (case when f.prvs_date>a.excl_date then f.prvs_date 
                                       else a.excl_date 
                                 end)>'{valuedate}'        

                             union----------------------------------

                             select a.indv_iscd as asset_code, 
                                    e.abbr as asset_name, 
                                    a.prod_fncd as fund_code, 
                                    nvl(a.unas_crcd,'KRW') as ccy, 
                                    a.stlm_date  as fixing_date, 
                                    a.stlm_date  as start_date, 
                                    a.excl_date  as end_date, 
                                    a.excl_date  as pay_date,
                                    a.intrt/100  as fixing_rate, 
                                    0  as add_margin,
                                    nvl((case a.deal_cls_code when '1' then -1 when '2' then 1 else 0 end)*a.frst_prc*
                                        (case when a.stlm_date>'{valuedate}' then 0 else c.RMND_QTY end),0) as funding_amt, 
                                    nvl((case a.deal_cls_code when '1' then -1 when '2' then 1 else 0 end)*a.frst_prc*
                                        (case when a.stlm_date>'{valuedate}' then 0 else c.stlm_rmnd_qty end),0) as funding_amt_sp, 
                                    a.PRVS_INDT_MNRT_CODE as index_rate,
                                    2 as funding_source
                             from   tbsimo201m00 a
                             left outer join tbfnom021l00 c 
                                         on c.iscd=a.indv_iscd 
                                         and c.stnd_date='{valuedate}' 
                                         and nvl(c.stlm_rmnd_qty, 0)<>0
                                         and c.fncd = a.prod_fncd -- 속도개선
                             left outer join mha01m00 e 
                                         on e.stk_code=a.otc_fund_iscd             
                             left outer join tbsimo216l00 f 
                                         on f.indv_iscd=a.indv_iscd 
                                         and f.vltn_sta_date<='{valuedate}' 
                                         and f.vltn_fin_date>'{valuedate}'
                             where  a.prod_kind_code=00 
                             and  a.prod_fncd='OZ995' 
                             and  a.intrt<>0 
                             and  a.pblc_date<='{valuedate}'
                             and  a.excl_date>'{valuedate}'                   

                             UNION---------------------------------------- 신용연계DLS

                             SELECT 
                              INFO1.INDV_ISCD AS ASSET_CODE,
                              INFO_NAME.abbr as asset_name,
                              INFO2.prod_fncd as fund_code,
                              nvl(INFO2.unas_crcd,'KRW') as ccy,
                              PBLC_EXRT_STND_DATE AS FIXING_DATE,
                              PBLC_EXRT_STND_DATE AS START_DATE,
                              NVL(schd_NEXT.PRMM_PNG_DATE,INFO2.MTRT_DATE) AS END_DATE,
                              schd_NEXT.PRMM_PNG_DATE AS PAY_DATE,
                              schd_NEXT.PRMM_DCRT/100 AS FIXING_RATE,
                              0  as add_margin,
                              nvl((case INFO2.deal_cls_code when '1' then -1 when '2' then 1 else 0 end)*INFO2.MLTL*
                                  (case when INFO2.stlm_date>'{valuedate}'  then 0 else c.RMND_QTY end),0) as funding_amt, 
                              nvl((case INFO2.deal_cls_code when '1' then -1 when '2' then 1 else 0 end)*INFO2.MLTL*
                                  (case when INFO2.stlm_date>'{valuedate}'  then 0 else c.stlm_rmnd_qty end),0) as funding_amt_sp,
                                INFO2.PRVS_INDT_MNRT_CODE as index_rate,
                                6 as funding_source

                            FROM tbsimo222D00 INFO1
                            LEFT OUTER JOIN tbsimo201m00 INFO2 ON INFO1.INDV_ISCD = INFO2.INDV_ISCD 
                            LEFT OUTER JOIN tbsimo201m00 INFO_HEDG ON INFO2.HEDG_ISCD = INFO_HEDG.INDV_ISCD
                            LEFT OUTER JOIN mha01m00 INFO_NAME on INFO_NAME.stk_code=INFO2.otc_fund_iscd
                            left outer join tbfnom021l00 c  
                                     on c.iscd=INFO2.indv_iscd 
                                     and c.stnd_date='{valuedate}' 
                                     and nvl(c.stlm_rmnd_qty, 0)<>0
                            LEFT OUTER JOIN 
                                (SELECT * FROM ( SELECT INDV_ISCD, PRMM_PNG_DATE, PRMM_DCRT, RANK() OVER (PARTITION BY INDV_ISCD ORDER BY PRMM_PNG_DATE DESC) ORD FROM tbsimo222L00) WHERE ORD = 1) schd_NEXT ON INFO_HEDG.INDV_ISCD = schd_NEXT.indv_iscd
                            where INFO2.PROD_FNCD = 'OZ995'
                              AND INFO2.MTRT_DATE >= '{valuedate}' 

                             union----------------------------------

                             select a.asset_code, 
                                    a.asset_name, 
                                    a.fund_code, 
                                    a.ccy, 
                                    b.fixing_date, 
                                    b.start_date, 
                                    b.end_date, 
                                    b.pay_date, 
                                    b.fixing_rate, 
                                    b.add_margin, 
                                    -1*a.notional as funding_amt, 
                                    -1*a.notional as funding_amt_sp,
                                    'N' as index_rate, 
                                    5 as funding_source 
                             from   fic_swap_trade a 
                             inner join fic_swap_schedule b 
                                     on b.pay_rec=-1 
                                 and b.asset_code=a.asset_code 
                                 and b.start_date<='{valuedate}' 
                                 and b.end_date>'{valuedate}' 
                             where  a.trade_date<='{valuedate}' 
                             and  a.mty_date>'{valuedate}'  
                             and  nvl(a.trade_end_date,'99999999')>'{valuedate}'
                             and  a.trade_form=3)),

                curve_data AS

                    (SELECT a.asset_code,
                            a.pay_date,
                            max(b.period_seq) AS period_seq
                     FROM   today_vbond_data a
                     LEFT OUTER JOIN mmkt_ccy_dcf_rm b
                                 ON b.ccy = a.ccy
                                 AND b.ccy2 = a.ccy
                                 AND b.tdate = '{valuedate}'
                                 AND b.grid_date <= a.pay_date
                     GROUP BY a.asset_code, a.pay_date)

                 select a.*, 
                       c.spot_rate, 
                       c.fwd_rate, 
                       c.grid_point,
                       case nvl(a.index_rate,'N')
                           WHEN 'USD-SOFR'
                           THEN a.funding_amt_sp + a.funding_amt_sp * (a.fixing_rate + a.add_margin) * (fic_numeric_pack.getcvg(fic_numeric_pack.fdate10(a.start_date), fic_numeric_pack.fdate10('{valuedate}'), 3))
                           ELSE (CASE NVL(a.fixing_rate,0) WHEN 0 THEN a.funding_amt_sp
                                                           ELSE EXP(-c.grid_point*(c.spot_rate + a.add_margin)-(c.fwd_rate + a.add_margin)*(fic_numeric_pack.getcvg(fic_numeric_pack.fdate10('{valuedate}'),fic_numeric_pack.fdate10(a.pay_date), 1)-c.grid_point))
                                                                   *(a.funding_amt_sp + fic_numeric_pack.getcvg(fic_numeric_pack.fdate10(a.start_date),fic_numeric_pack.fdate10(a.end_date),(CASE a.ccy WHEN 'KRW' THEN 1 WHEN 'USD'THEN 3 ELSE 1 END))*a.funding_amt_sp*(a.fixing_rate + a.add_margin))
                                END) 
                       END AS eval_amt,
                       NVL(d.VALUE_AMT,0) as VALUE_AMT ,
                       NVL(d.DAILY_TRADE_PL,0) as DAILY_TRADE_PL,
                       NVL(d.DAILY_UWND_PL,0) as DAILY_UWND_PL,
                       nvl(d.book_amt,0) as otc_book_amt,
                       e.basic as exchange_rate

                FROM today_vbond_data a

                LEFT OUTER JOIN curve_data b
                             ON b.asset_code = a.asset_code

                LEFT OUTER JOIN mmkt_ccy_dcf_rm c
                             ON c.tdate = '{valuedate}'
                            AND c.ccy = a.ccy
                            AND c.ccy2 = a.ccy
                            AND c.grid_date <= a.pay_date
                            AND c.period_seq = b.period_seq          
                LEFT OUTER JOIN OTC_PL d
                             ON d.tdate = '{valuedate}'
                            and d.asset_code = a.asset_code
                LEFT OUTER JOIN MMKT_CCY_BASIC E
                             ON E.tdate = '{valuedate}'
                            AND E.CCY = 'KRW'
                            and E.CCY2 = nvl(a.ccy,'KRW')
                '''
        df_funding_book = read_sql(query, server.conn)
        df_funding_book.columns = list(map(lambda x: x.lower(), df_funding_book.columns))
        df_funding_book = df_funding_book[~df_funding_book["pay_date"].isna()].reset_index(drop=True)

        # 4. fic_funding_book 에 있는것 계산
        query = f''' select * from fic_funding_book where  tdate={lastdate} '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))
        lastdate_book = df.copy()

        q_fic_funding_book = []
        # test
        # df_funding_book = df_funding_book[df_funding_book["asset_code"] == "IO173323A06T"].reset_index(drop=True)
        for i, rows in tqdm(df_funding_book.iterrows(), total=df_funding_book.shape[0]):

            trdpl = 0
            trdplchg = 0
            trdplbase =0
            trdplbasechg = 0

            # aaset_code 가 없는 경우
            asset_funding_info = lastdate_book.loc[df["asset_code"] == rows["asset_code"]]
            if len(asset_funding_info) == 0:
                pass
            else:
                lastamt = asset_funding_info["funding_amt_sales"].values[0]
                trdpl = asset_funding_info["trd_pl"].values[0]
                trdplbase = asset_funding_info["trd_pl_base"].values[0]

                if (rows["daily_trade_pl"] + rows["daily_uwnd_pl"] != 0) & (lastamt != 0):

                    if p_base_ccy != rows["ccy"]:
                        trdplchg = FicNumericPack().ccy_amt_cal(rows["ccy"], rows["daily_trade_pl"] + rows["daily_uwnd_pl"],
                                                                1 / rows["exchange_rate"])
                        trdplchg = trdplchg + FicNumericPack().ccy_amt_cal(rows["ccy"],
                                                                           TEST_MH().vbond_trad_pl_adjust(rows["asset_code"],
                                                                                                        valuedate, lastdate,
                                                                                                        p_base_ccy,
                                                                                                        rows["ccy"]), 1)
                        trdplbasechg = FicNumericPack().ccy_amt_cal(rows["ccy"], trdplchg, rows["exchange_rate"])
                    else:
                        trdplchg = rows["daily_trade_pl"] + rows["daily_uwnd_pl"]
                        trdplchg = trdplchg + TEST_MH().vbond_trad_pl_adjust(rows["asset_code"], valuedate, lastdate,
                                                                           p_base_ccy, rows["ccy"])
                        trdplbasechg = trdplchg

                    trdpl = trdpl + trdplchg
                    trdplbase = trdplbase + trdplbasechg

            if rows["otc_book_amt"] != 0:
                evalpl = FicNumericPack().ccy_amt_cal(rows["ccy"],
                                                      rows["eval_amt"] if rows["value_amt"] is None else rows[
                                                          "value_amt"], 1 / rows["exchange_rate"]) - rows["funding_amt"]
            else:
                evalpl = 0

            q_fic_funding_book.append(pd.DataFrame(
                [valuedate, rows["asset_code"], rows["asset_name"], rows["fund_code"], rows["ccy"], float(rows["funding_amt"]), float(rows["funding_amt_sp"]),
                 rows["fixing_date"], rows["start_date"], rows["end_date"], rows["pay_date"], rows["fixing_rate"], float(rows["add_margin"]),
                 float(evalpl), float(0 if np.isnan(trdpl) else trdpl), float(0 if np.isnan(trdplbase) else trdplbase), float(rows["funding_source"])]).T)

        df = pd.concat(q_fic_funding_book)
        df.columns = server.lib.easily_used.get_table_columns("FIC_FUNDING_BOOK")
        server.lib.easily_used.insert_many("FIC_FUNDING_BOOK", df)

        # 5. fic_funding_book에 없는거 계산
        query = f'''
        select book.asset_code as assetcode, 
               book.asset_name as assetname, 
               book.fund_code as fundcode, 
               ccy, 
               funding_source as fndsource,
               DAILY_TRADE_PL as otc_trade_pl
        from   fic_funding_book BOOK
        LEFT OUTER JOIN OTC_PL OTC ON OTC.ASSET_CODE = BOOK.ASSET_CODE AND OTC.TDATE = {valuedate}
        where  book.tdate= {lastdate}
        '''
        df_funding_book_otc = read_sql(query, server.conn)
        df_funding_book_otc.columns = list(map(lambda x: x.lower(), df_funding_book_otc.columns))

        query = f'''
        select *
        from   fic_funding_book
        where tdate = {valuedate}
        '''
        valuedate_book = read_sql(query, server.conn)
        valuedate_book.columns = list(map(lambda x: x.lower(), valuedate_book.columns))

        q_fic_funding_book = []
        for i, rows in df_funding_book_otc.iterrows():

            trdpl = 0
            trdplchg = 0
            trdplbase = 0
            trdplbasechg = 0

            if len(valuedate_book[valuedate_book["asset_code"] == rows["assetcode"]]) == 0:

                lastamt = lastdate_book.loc[lastdate_book["asset_code"] == rows["assetcode"], "funding_amt"].values[0]
                trdpl = lastdate_book.loc[lastdate_book["asset_code"] == rows["assetcode"], "trd_pl"].values[0]
                trdplbase = lastdate_book.loc[lastdate_book["asset_code"] == rows["assetcode"], "trd_pl_base"].values[0]

                if lastamt != 0:
                    if p_base_ccy != rows["ccy"]:
                        query = f'''
                        select basic as exchgrate
                        from   mmkt_ccy_basic 
                        where  tdate='{valuedate}'
                          and  ccy='{p_base_ccy}'
                          and  ccy2='{rows["ccy"]}'
                        '''
                        exchgrate = read_sql(query, server.conn)["EXCHGRATE"].values[0]

                        trdplchg = FicNumericPack().ccy_amt_cal(rows["ccy"], 0 if rows["otc_trade_pl"] is None else rows[
                            "otc_trade_pl"], 1 / exchgrate)
                        trdplbasechg = FicNumericPack().ccy_amt_cal(rows["ccy"], trdplchg, exchgrate)

                    else:
                        trdplchg = 0 if rows["otc_trade_pl"] is None else rows["otc_trade_pl"]
                        trdplbasechg = trdplchg

                trdpl = trdpl + trdplchg
                trdplbase = trdplbase + trdplbasechg

                # insert
                q_fic_funding_book.append(pd.DataFrame(
                    [valuedate, rows["assetcode"], rows["assetname"], rows["fundcode"], rows["ccy"],
                     0, 0, '', '', '', '', 0, 0, 0, float(trdpl), float(trdplbase), float(rows["fndsource"])]).T)

        df = pd.concat(q_fic_funding_book)
        df.columns = server.lib.easily_used.get_table_columns("fic_funding_book")
        server.lib.easily_used.insert_many("FIC_FUNDING_BOOK", df)

        # 6. 한글 업데이트
        query = f'''
        update 
        (select a.asset_name, b.asset_name as asset_name_kor
         from fic_funding_book a, MAP_ASSET_NAME b
         where 1=1
         and a.tdate = '{valuedate}'
         and a.asset_code = b.asset_code
        ) t
        set t.asset_name = t.asset_name_kor
        '''
        execute(query)

        TEST_MH().update_dlb_vbond(valuedate)
        TEST_MH().generate_funding_cash_flow(valuedate)

    def vbond_trad_pl_adjust(self, pASSET_CODE , pTDATE_A, pTDATE_B, pBASECCY,  PCCY):

        query = f'''
        select count(*) as cnt
        from otc_pl
        where tdate = '{pTDATE_A}'
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))

        if df["cnt"].values[0] == 0:
            return 0
        else:

            query = f'''
            select nvl((OTC_A.BOOK_QTY - OTC_B.BOOK_QTY)*(OTC_B.BOOK_AMT / BASIC_B.BASIC - OTC_B.BOOK_QTY * FRST_PRC) / OTC_B.BOOK_QTY, 0) as calamt
            from otc_pl OTC_A
            LEFT OUTER JOIN otc_pl OTC_B 
                ON OTC_B.ASSET_CODE = OTC_A.ASSET_CODE 
                AND OTC_B.TDATE = '{pTDATE_B}'
            LEFT OUTER JOIN tbsimo201m00 TB 
                ON OTC_A.ASSET_CODE = TB.INDV_ISCD
            LEFT OUTER JOIN MMKT_CCY_BASIC BASIC_B 
                ON BASIC_B.TDATE = '{pTDATE_B}' 
                AND BASIC_B.CCY = '{pBASECCY}' 
                AND BASIC_B.CCY2 = '{PCCY}'
            where OTC_A.tdate = '{pTDATE_A}'
            and OTC_A.asset_code = '{pASSET_CODE}'
            '''
            df = read_sql(query, server.conn)
            df.columns = list(map(lambda x: x.lower(), df.columns))

            return df["calamt"].values[0]

    def update_dlb_vbond(self, PVALUEDATE):

        query = f'''
        UPDATE FIC_FUNDING_BOOK
        SET EVAL_PL = FUNDING_AMT * (fic_numeric_pack.fdate10(TDATE)-fic_numeric_pack.fdate10(START_DATE) )/360 * (FIXING_RATE + ADD_MARGIN)
        WHERE TDATE = {PVALUEDATE}
        AND ASSET_CODE = 'IO141216042D'
        '''
        execute(query)

    def generate_funding_cash_flow(self, PTDATE):

        query = f'''
        DELETE FROM FIC_CASH_FLOW_FUNDING
        WHERE tdate = '{PTDATE}'
        '''
        execute(query)

        query = f'''
        INSERT INTO FIC_CASH_FLOW_FUNDING
    
        SELECT
          ROW_NUMBER() OVER(ORDER BY ASSET_CODE) AS DEAL_SEQ, 
          CASH.STLM_DATE        AS TDATE, 
          'KRW'                 AS CCY, 
          ACQS_TR_PRLS_AMT      AS NOTIONAL,
          CASH.ISCD             AS ASSET_CODE, 
          ASSET_NAME            AS FUND_NAME, 
          FNCD                  AS FUND_CODE, 
          BOOK.FUNDING_SOURCE        AS FUNDING_SOURCE
        from 
          TBFNOT006L00 CASH
          LEFT OUTER JOIN TBSIMO201M00 INFO 
            ON CASH.ISCD = INFO.INDV_ISCD
          LEFT OUTER JOIN FIC_FUNDING_BOOK BOOK 
            ON CASH.ISCD = BOOK.ASSET_CODE AND BOOK.TDATE = {PTDATE}
        where 1=1 
          AND CASH.stlm_date = {PTDATE}
          AND CASH.tr_date <= {PTDATE}
          AND CASH.ACQS_TR_PRLS_AMT <> 0
          AND INFO.PROD_KIND_CODE = '00'
          AND UNAS_CRCD = 'KRW'
          AND FNCD IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)
          
        UNION 
         
        SELECT 
          ROW_NUMBER() OVER(ORDER BY ASSET_CODE) AS DEAL_SEQ, 
          CASH.STLM_DATE        AS TDATE, 
          CRCD                  AS CCY, 
          frcr_acqs_tr_prls_amt AS NOTIONAL,
          CASH.ISCD             AS ASSET_CODE, 
          ASSET_NAME            AS FUND_NAME, 
          FNCD                  AS FUND_CODE, 
          FUNDING_SOURCE        AS FUNDING_SOURCE
        from 
          TBFNOT007L00 CASH
          LEFT OUTER JOIN TBSIMO201M00 INFO 
            ON CASH.ISCD = INFO.INDV_ISCD
          LEFT OUTER JOIN FIC_FUNDING_BOOK BOOK 
            ON CASH.ISCD = BOOK.ASSET_CODE AND BOOK.TDATE = {PTDATE}
        where 1=1
          AND CASH.stlm_date = {PTDATE}
          AND CASH.tr_date <= {PTDATE}
          AND CASH.frcr_acqs_tr_prls_amt <> 0
          AND INFO.PROD_KIND_CODE = '00'
          AND FNCD IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)

        '''
        execute(query)

    def funding_rate(self, valdate):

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

    def update_ccp_adjust_payment(self, pvaluedate):

        self.delete_ccp_adjust_payment(pvaluedate)
        self.insert_ccp_adjust_payment(pvaluedate)

    def delete_ccp_adjust_payment(self, pvaluedate):

        query = f'''
        delete from FIC_PL_ADJUST where tdate = '{pvaluedate}' and CPARTY_FUND = 'CCP'
        '''
        execute(query)

    def insert_ccp_adjust_payment(self, pvaluedate):

        query = f'''
        select A.SDRC_DATE AS TDATE,
               A.SDRC_DATE AS VALDATE,
               'KRW' AS CCY,
               C.FUND_CODE AS FUND_CODE,
               'CCP' AS CPARTY_FUND,
               A.CCP_ADJS_INT
               from TBFNOC401L00 A
        LEFT OUTER JOIN TBSIMO201M00 B
            ON B.CCP_TR_NO = A.CCP_TR_NO
        LEFT OUTER JOIN FIC_SWAP_TRADE C
            ON C.ASSET_CODE = B.INDV_ISCD
        WHERE C.FUND_CODE IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)    
            AND A.SDRC_DATE = '{pvaluedate}'
        '''
        df = pd.read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        df_ccp_adjust = df.copy()

        df_ccp_adjust = df_ccp_adjust.groupby(["tdate", "valdate", "fund_code"]).sum().reset_index(drop=False)
        df_ccp_adjust = df_ccp_adjust.rename(columns={"ccp_adjs_int": "adjust_amt"})
        df_ccp_adjust["in_out"] = df_ccp_adjust["adjust_amt"].apply(lambda x: 1 if x > 0 else -1)
        df_ccp_adjust["ccy"] = "KRW"
        df_ccp_adjust["cparty_fund"] = "CCP"
        df_ccp_adjust["description"] = "CCP IRS ADJUST INTEREST"
        df_ccp_adjust["flag"] = 99

        df_ccp_adjust = df_ccp_adjust[server.lib.easily_used.get_table_columns("FIC_PL_ADJUST")]
        server.lib.easily_used.insert_many("FIC_PL_ADJUST", df_ccp_adjust)


    def delete_sofr_repo(self, ptdate):

        query = f'''
        delete from fic_curve_risk
        where asset_code in (select bond_code from fic_bond_info where asset_type = 11 and cpn_type = 2 and rate_id = 'fixed')
          and tdate = '{ptdate}'
        '''
        execute(query)

    def calc_stat_fwd_spread_stat(self, pstart_date, pvalue_date, pobservation_period):

        query = f'''
        delete from stat_fwd_spread_stat
        where tdate = '{pvalue_date}'
          and observation_period = '{pobservation_period}'
        '''
        execute(query)

        query = f'''
        INSERT INTO SPT.stat_fwd_spread_stat
    
        with static_data as
        
        (
        select count(*) as cnt, curve_id_long, tenor_long_start, tenor_long_end, curve_id_short, tenor_short_start, tenor_short_end, min(mid) as minimum, max(mid) as maximum, avg(mid) as average, stddev(mid) as stddeviation
        from stat_fwd_spread
        where tdate >= '{pstart_date}' and tdate <= '{pvalue_date}'
        
        group by curve_id_long, tenor_long_start, tenor_long_end, curve_id_short, tenor_short_start, tenor_short_end
        )
        
        select tdate, '{pobservation_period}', cnt, spot.curve_id_long, spot.tenor_long_start, spot.tenor_long_end, spot.curve_id_short, spot.tenor_short_start, spot.tenor_short_end, spot.mid, stat.average, stat.maximum, stat.minimum, stat.stddeviation
        from stat_fwd_spread spot 
        left outer join static_data stat on spot.curve_id_long = stat.curve_id_long and
                                            spot.tenor_long_start = stat.tenor_long_start and
                                            spot.tenor_long_end = stat.tenor_long_end and
                                            spot.curve_id_short = stat.curve_id_short and
                                            spot.tenor_short_start = stat.tenor_short_start and  
                                            spot.tenor_short_end = stat.tenor_short_end  
        
        where spot.tdate = '{pvalue_date}'
        '''
        execute(query)

    def get_kp_bond_info(self, ptdate, pccy, pnotional) -> pd.DataFrame:

        query = f'''
            select 
              i.*, 
              utl_raw.cast_to_raw(case when INSTR(I.COLLAT_TYPE,'SUB') > 0 then sector.ISSUER || '(후)' ELSE sector.ISSUER END) as issuer_issuer, 
              sector.RTG_SP as ISSUER_RTG_SP, 
              sector.RTG_MOODY AS ISSUER_RTG_MOODY, 
              sector.RTG_FITCH AS ISSUER_RTG_FITCH, 
              sector.RTG_KOREA AS ISSUER_RTG_KOREA,
              sector.sector as ISSUER_SECTOR,
              yield.yield as yield
            from mmkt_bl_bond_info i
            left outer join MMKT_BL_BOND_ISSUER sector on 
                i.ISSUER_EQUITY_TICKER =sector.ISSUER_EQUITY_TICKER AND 
                CASE WHEN INSTR(I.COLLAT_TYPE,'SUB') > 0 THEN 'SUB' 
                     ELSE 'SR UNSECURED' END = 
                CASE WHEN INSTR(sector.COLLAT_TYPE,'SUB') >0 THEN 'SUB' 
                     ELSE 'SR UNSECURED' END 
            left outer join mmkt_bl_bond_yield yield on
                yield.bond_code = i.bond_code and yield.tdate = '{ptdate}'
            where 1=1
              --AND yield.yield is not null
              AND I.IS_ADD_REPORT = 'Y' 
              AND YIELD.YIELD IS NOT NULL
              AND CPN_TYPE = 'FIXED' OR
              (
              i.ccy = '{pccy}'
              AND MTY_TYPE = 'AT MATURITY'
              and CPN_TYPE = 'FIXED'
              AND NVL(SERIES,'NONE') <> '144A'
              AND AMT_STANDING >= {pnotional} 
              AND MTY_DATE >= '{ptdate}'  
              AND COUNTRY = 'SK'
              and yield.yield is not null
              )
            ORDER BY sector.issuer, MTY_DATE
        '''
        get_kp_bond_info = read_sql(query, server.conn)
        get_kp_bond_info['ISSUER_ISSUER'] = get_kp_bond_info['ISSUER_ISSUER'].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
        return get_kp_bond_info

    def get_kp_issuer(self, ptdate, pccy, pnotional) -> pd.DataFrame:

        get_kp_bond_info = self.get_kp_bond_info(ptdate, pccy, pnotional)

        dict = {}
        for i, row in get_kp_bond_info.iterrows():
            dict[row["BOND_CODE"]] = row['ISSUER_ISSUER']
        return dict

    def get_df_dirty_clean_price(self, t_date):

        query = f'''
        select 0 as source, x.tdate, x.code as bondcode, 
        case
            when y.asset_type in (4,5) then x.dirtyprice/y.unit
            when y.asset_type in (2,3,9) then x.dirtyprice/y.unit - fic_close_misc.bond_acc(x.code, x.tdate)        
            else x.endprice/y.unit
        end as cleanprice,
        case
            when y.bond_ccy<>'KRW' then x.endprice/y.unit + nvl(fic_close_misc.bond_acc(x.code, x.tdate), 0)
            else x.dirtyprice/y.unit
        end as dirtyprice
        from if_bond_data x         
        inner join 
        (
            select bond_code, asset_type, bond_ccy,
            case 
                when bond_ccy<>'KRW' then 100 
                when asset_type=4 then 100 
                when asset_type = 5 then 1 else 10000 
            end as unit 
            from fic_bond_info 
        ) y on y.bond_code=x.code
        where x.datasource='KAP' 
          and x.tdate = '{t_date}'
        union
        
        select distinct 1 as source, tdate, g_code as bondcode,  
            case
                when y.asset_type=10 then marketprice/(position1*y.list_amt)/b.basic --미국채선물의 경우 list_amt가 face value임(2년물?
                else marketprice/(position1*1000)            
            end     as cleanprice, 
            case
                when y.asset_type=10 then marketprice/(position1*y.list_amt)/b.basic --미국채선물의 경우 list_amt?
                else (marketprice+accruedincome+accruedincome2+psint)/(position1*1000)
            end     as dirtyprice 
        from mac60t00 x 
        inner join fic_bond_info y     
        on y.bond_code=x.g_code --and y.bond_sector='B200'
        inner join mmkt_ccy_basic b
        on b.tdate=x.tdate and b.ccy='KRW' and b.ccy2=y.bond_ccy
        where position1<>'0'
          and x.tdate = '{t_date}'
           
        union
        
        select 3 as source, x.eval_date as tdate, x.asset_code as bond_code, 
        x.basic_price/10000-fic_close_misc.bond_acc(x.asset_code, x.eval_date) as cleanprice, 
        x.basic_price/10000 as dirtyprice
        from otc_posting_prc x 
        inner join fic_bond_info y 
        on y.bond_code=x.asset_code and y.asset_type in (7,8)
        where x.eval_date = '{t_date}'
        
        -- 아래는 2019.04.30에 추가
        
        union
        
        select distinct 3 as source, tdate, g_code as bondcode,  
            marketprice/(position1*10000) as cleanprice, 
            (marketprice+accruedincome+accruedincome2+psint)/(position1*10000) as dirtyprice 
        from mac60t00 x 
        inner join fic_bond_info y     
        on y.bond_code=x.g_code --and y.bond_sector='B200'
        inner join mmkt_ccy_basic b
        on b.tdate=x.tdate and b.ccy='KRW' and b.ccy2=y.bond_ccy
        where position1<>'0'
          and b.tdate = '{t_date}'
        '''

        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        return df

    def get_libor_sofr_spread(self, Pvalue_date):

        query = f'''
        select CURVE_ID, TENOR_NAME, MID
        from mmkt_rate
        where tdate = '{Pvalue_date}'
          and curve_id = 'USDSFR3L'
        '''

        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        return df

    def get_temp_sofrswap(self):

        query = f'''
        SELECT T.ASSET_CODE, T.MTY_DATE, Schd.NOTIONAL, ASSET_NAME, Schd.DAY_CNT_BASIS, START_DATE, END_DATE, Schd.FIXING_RATE, TRADE_TYPE, RATE_ID, PAY_DATE, ADD_MARGIN
        FROM FIC_SWAP_TRADE T
        LEFT OUTER JOIN FIC_SWAP_SCHEDULE Schd on T.ASSET_CODE = Schd.asset_code
        where TRADE_type IN (2, 4) 
          and regexp_like(rate_id,'LIBOR')
        '''

        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        return df

    def update_swap_addmargin(self, passet_code, ppaydate, prate_id, padd_margin):

        query = f'''
        update fic_swap_schedule
        set add_margin = {padd_margin}
        where asset_code = '{passet_code}' 
          and pay_date = '{ppaydate}'
          and rate_id = '{prate_id}'
        '''
        execute(query)

    def adjust_sofrswap_risk(self, ptdate):

        query = f'''
        update fic_curve_risk
        set risk_value = 0
        
        where asset_code in (
            select asset_code
            from fic_swap_trade
            where trade_type IN (2, 4)
        )
          and tdate = '{ptdate}'
          and rate_id = 'USDS3L3M'
        '''
        execute(query)

    def check_curve_risk_cnt(self, ptdate):

        query = f'''
        SELECT *
        FROM FIC_CURVE_RISK
        WHERE TDATE = '{ptdate}'
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        return df

    def get_ois_rate(self, curve_id, close_date):

        query = f'''
        SELECT tdate, mid, rate_id
        FROM MMKT_RATE
        WHERE curve_id = '{curve_id}'
          AND TDATE <= '{close_date}'
          AND TDATE >= '20200630'
        order by tdate
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        return df

    def update_swap_rfr_schedule(self, passet_code, pperiod_seq, pccy, prate_id, pstart_date, pend_date, pfixing_rate, ppay_amt):

        query = f'''
        UPDATE FIC_SWAP_SCHEDULE
        SET FIXING_RATE = '{pfixing_rate}', PAY_AMT = '{ppay_amt}'
        WHERE asset_code = '{passet_code}' 
        AND period_seq = '{pperiod_seq}' 
        AND ccy = '{pccy}' 
        AND rate_id = '{prate_id}' 
        AND start_date = '{pstart_date}' 
        AND end_date = '{pend_date}'
        '''
        execute(query)

    def rp_ccy_trade_load(self, pvaluedate):

        self.delete_rp_ccy_trade(pvaluedate)
        self.upload_rp_ccy_trade(pvaluedate)

    def delete_rp_ccy_trade(self, pvaluedate):

        # 1. fic_funding_book 초기화
        query = f'''
            DELETE FROM FIC_CCY_TRADE WHERE TDATE = '{pvaluedate}' AND TRADE_SOURCE = 8
        '''
        execute(query)
    def upload_rp_ccy_trade(self, pvaluedate):

        query = f'''
        INSERT INTO FIC_CCY_TRADE
            SELECT 
            row_number() OVER(partition by STND_DATE ORDER BY STND_DATE) AS DEAL_SEQ,
            STND_DATE AS TDATE,
            'KRW' AS CCY,
            (CASE CRSD_CRCD WHEN 'CNY' THEN 'CNH' ELSE CRSD_CRCD END) AS CCY2,
            -1 AS SELL_BUY,
            STND_DATE AS VALDATE,
            -1*CRSD_AMT AS NOTIONAL,
            CRSD_TR_EXRT AS REF_RATE,
            -1*CRSD_UNCH_AMT AS CCY_AMT,
            'TBFNXM003A00' AS CPARTY_CODE,
            CRSD_CRCD || '_CUST_RP' AS CPARTY_NAME,
            'RP999' AS FUND_CODE,
            FX_TR_NO AS ASSET_CODE,
            's' AS TRADE_TYPE,
            8 as TRADE_SOURCE
        FROM 
            TBFNXM003A00
        WHERE
            STND_DATE = '{pvaluedate}'
            AND FNCD = '352RPP'
            AND DBSD_ACIT_CODE =  5240010 
            AND CRSD_ACIT_CODE <> 2407110
            AND CRSD_AMT <> 0 
        '''
        execute(query)
    def upload_eur_mmkt_data(self, pvaluedate):
        query = f'''
        delete 
        from fic_curve_vrate_new
        where tdate = '{pvaluedate}'
          and curveid in ('EURASTR', 'EURUSDSTRSFR', 'FRATSY')
        '''
        execute(query)

        query = f'''
          INSERT INTO FIC_CURVE_VRATE_NEW
          select TDATE,CCY,CCY2,RATE_TYPE,CURVE_ID,RATE_ID,TENOR_NAME,MID
          from MMKT_RATE
          where tdate = '{pvaluedate}'
            and curve_id = 'EURASTR'
            ORDER BY FIC_NUMERIC_PACK.TENORTODAYS(TENOR_NAME)
        '''
        execute(query)

        query = f'''
          INSERT INTO FIC_CURVE_VRATE_NEW
          select TDATE,CCY,CCY2,RATE_TYPE,CURVE_ID,RATE_ID,TENOR_NAME,MID
          from MMKT_RATE
          where tdate = '{pvaluedate}'
            and curve_id = 'EURUSDSTRSFR'
            ORDER BY FIC_NUMERIC_PACK.TENORTODAYS(TENOR_NAME)
        '''
        execute(query)

        query = f'''
          INSERT INTO FIC_CURVE_VRATE_NEW
          select TDATE,CCY,CCY2,RATE_TYPE,CURVE_ID,RATE_ID,TENOR_NAME,MID
          from MMKT_RATE
          where tdate = '{pvaluedate}'
            and curve_id = 'FRATSY'
            ORDER BY FIC_NUMERIC_PACK.TENORTODAYS(TENOR_NAME)
        '''
        execute(query)