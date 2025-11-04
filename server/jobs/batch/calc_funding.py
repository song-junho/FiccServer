from server.db.query_pkg.test_mh import TEST_MH
from server.db.query_pkg.test_wt import TEST_WT
from server.db.query_pkg.test_ob import TEST_OB
from server.lib.sub_module import m_book
from server.jobs.batch.task import Task
from server.lib.sub_module import easily_used
from server.db.query_pkg.fic_mkt_data import FicMktData
from server.db.query_pkg.fic_numeric_pack import FicNumericPack
from server.db.ficc_sql import execute
from datetime import datetime
import server
import numpy as np

class CalcFunding(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def update_dlb_vbond(self, PVALUEDATE):

        query = f"""    
          SELECT sum(case P.ASSET_CODE when 'IO141216042H' then VALUE_AMT / BASIC else -VALUE_AMT / BASIC end) + 10000000 as value
          FROM OTC_PL P
          LEFT OUTER JOIN MMKT_CCY_BASIC B ON B.TDATE = P.TDATE
          WHERE P.ASSET_CODE in ('IO141216042H','IO141216042D')
            AND P.TDATE = '{PVALUEDATE}'
            AND CCY = 'KRW'
            AND CCY2 = 'USD'
           """
        df = server.lib.easily_used.request_query(query)
        dlb_value = df['value'][0]

        query = f'''
        UPDATE fic_funding_book
        SET EVAL_PL = {dlb_value}
        WHERE TDATE = '{PVALUEDATE}'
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
            ON CASH.ISCD = BOOK.ASSET_CODE AND BOOK.TDATE = '{PTDATE}'
        where 1=1 
          AND CASH.stlm_date = '{PTDATE}'
          AND CASH.tr_date <= '{PTDATE}'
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
            ON CASH.ISCD = BOOK.ASSET_CODE AND BOOK.TDATE = '{PTDATE}'
        where 1=1
          AND CASH.stlm_date = '{PTDATE}'
          AND CASH.tr_date <= '{PTDATE}'
          AND CASH.frcr_acqs_tr_prls_amt <> 0
          AND INFO.PROD_KIND_CODE = '00'
          AND FNCD IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)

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
        valuedate, lastdate, basicrate = FicMktData.ccy_dateseq(self.close_date, self.close_date, p_base_ccy,
                                                                p_base_ccy)

        query = f"""
                SELECT *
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
                          NVL(schd_NEXT.PRMM_PNG_DATE,'20240923') AS PAY_DATE,
                          NVL(schd_NEXT.PRMM_DCRT,4.6)/100 AS FIXING_RATE, --IO173323A06T 35304 프리미엄 원장 이슈로 수기 처리.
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
                         and  a.trade_form=3)
        """
        df_today_vbond_data = easily_used.request_query(query)

        query = f"""
                SELECT *
                FROM mmkt_ccy_dcf_rm

                WHERE TDATE = '{valuedate}'
        """
        df_dcf = easily_used.request_query(query)

        query = f"""
                SELECT *
                FROM OTC_PL
                WHERE TDATE = '{valuedate}'
        """
        df_otc_pl = easily_used.request_query(query)

        query = f"""
                SELECT *
                FROM MMKT_CCY_BASIC
                WHERE TDATE = '{valuedate}'
                  and ccy = 'KRW'
        """
        df_basic = easily_used.request_query(query)

        query = f"""
        select otc_a.asset_code, nvl((OTC_A.BOOK_QTY - OTC_B.BOOK_QTY)*(OTC_B.BOOK_AMT / BASIC_B.BASIC - OTC_B.BOOK_QTY * FRST_PRC) / DECODE(OTC_B.BOOK_QTY,0,1,OTC_B.BOOK_QTY), 0) as calamt
            from otc_pl OTC_A
            LEFT OUTER JOIN otc_pl OTC_B ON OTC_B.ASSET_CODE = OTC_A.ASSET_CODE AND OTC_B.TDATE = '{lastdate}'
            LEFT OUTER JOIN tbsimo201m00 TB ON OTC_A.ASSET_CODE = TB.INDV_ISCD
            LEFT OUTER JOIN MMKT_CCY_BASIC BASIC_B ON BASIC_B.TDATE = '{lastdate}' AND BASIC_B.CCY = 'KRW' AND BASIC_B.CCY2 = TB.unas_crcd

            where OTC_A.tdate = '{valuedate}'
        --    and OTC_A.asset_code = pASSET_CODE
        """
        df_trd_pl_adjust = easily_used.request_query(query)

        query = f"""    
        select *
        from fic_funding_book
        where tdate = '{lastdate}'
        """
        last_funding_book = easily_used.request_query(query)

        d = df_today_vbond_data.merge(df_dcf, left_on=['ccy', 'ccy'], right_on=['ccy', 'ccy2'])
        d = d[d['grid_date'] <= d['pay_date']]
        new_d = d[['asset_code', 'pay_date', 'period_seq']]
        df_curve_data = new_d.groupby(['asset_code', 'pay_date'], as_index=False)['period_seq'].max()

        df_join = df_today_vbond_data.merge(df_curve_data, left_on=['asset_code'], right_on=['asset_code'],
                                            how='left')
        df_join = df_join.merge(df_dcf, left_on=['ccy', 'ccy', 'period_seq'],
                                right_on=['ccy', 'ccy2', 'period_seq'],
                                how='left')
        df_join = df_join[df_join['grid_date'] <= df_join['pay_date_x']]
        df_join = df_join.merge(df_otc_pl, left_on=['asset_code'], right_on=['asset_code'], how='left')
        df_join = df_join.merge(df_basic, left_on=['ccy'], right_on=['ccy2'], how='left')
        df_join = df_join.merge(df_trd_pl_adjust, left_on=['asset_code'], right_on=['asset_code'], how='left')
        df_join = df_join.merge(last_funding_book, left_on=['asset_code'], right_on=['asset_code'], how='left',
                                suffixes=('', '_last'))
        df_join.fillna(0, inplace=True)

        df_join['trade_pl_chg'] = list(
            map(lambda ccy, daily_trade_pl, daily_uwnd_pl, exchange_rate, adjust_amt: FicNumericPack().ccy_amt_cal(
                ccy,
                daily_trade_pl + daily_uwnd_pl + adjust_amt,
                1 / exchange_rate),
                df_join['ccy_x'], df_join['daily_trade_pl'], df_join['daily_uwnd_pl'], df_join['basic'],
                df_join['calamt']))
        df_join['trade_pl_base_chg'] = list(
            map(lambda ccy, trade_pl_chg, exchange_rate: FicNumericPack().ccy_amt_cal(ccy, trade_pl_chg,
                                                                                      exchange_rate),
                df_join['ccy_x'], df_join['trade_pl_chg'], df_join['basic']))
        df_join['evalpl'] = list(
            map(lambda ccy, exchange_rate, value_amt: FicNumericPack().ccy_amt_cal(ccy, value_amt,
                                                                                   1 / exchange_rate),
                df_join['ccy_x'], df_join['basic'], df_join['value_amt'])) - df_join['funding_amt']

        df_join['trd_pl_new'] = df_join['trd_pl'] + df_join['trade_pl_chg']
        df_join['trd_pl_base_new'] = df_join['trd_pl_base'] + df_join['trade_pl_base_chg']
        df_fic_funding_book = df_join[
            ['tdate_x', 'asset_code', 'asset_name_x', 'fund_code_x', 'ccy_x', 'funding_amt', 'funding_amt_sp',
             'fixing_date', 'start_date', 'end_date', 'pay_date_x', 'fixing_rate', 'add_margin', 'evalpl',
             'trd_pl_new',
             'trd_pl_base_new', 'funding_source']]
        df_fic_funding_book.columns = ['TDATE', 'ASSET_CODE', 'ASSET_NAME', 'FUND_CODE', 'CCY', 'FUNDING_AMT',
                                       'FUNDING_AMT_SALES', 'FIXING_DATE', 'START_DATE', 'END_DATE', 'PAY_DATE',
                                       'FIXING_RATE', 'ADD_MARGIN', 'EVAL_PL', 'TRD_PL', 'TRD_PL_BASE',
                                       'FUNDING_SOURCE']

        easily_used.insert_many("fic_funding_book", df_fic_funding_book)

        #######과거 데이터 현재로 추가
        query = f"""    
            select book.tdate,
                   book.asset_code, 
                   book.asset_name, 
                   book.fund_code, 
                   ccy,
                   funding_amt,
                   funding_amt_sales,
                   book.trd_pl, 
                   book.trd_pl_base,
                   book.funding_source,
                   basic.basic,
                   nvl(DAILY_TRADE_PL,0) as DAILY_TRADE_PL

            from   fic_funding_book BOOK
            LEFT OUTER JOIN OTC_PL OTC ON OTC.ASSET_CODE = BOOK.ASSET_CODE AND OTC.TDATE = '{valuedate}'
            LEFT OUTER JOIN MMKT_CCY_BASIC BASIC ON BASIC.TDATE = BOOK.TDATE AND BASIC.CCY = 'KRW' AND BASIC.CCY2 = BOOK.CCY
            where  book.tdate='{lastdate}'   
        """
        last_funding_book_2 = easily_used.request_query(query)

        last_funding_book_2 = last_funding_book_2.merge(df_join, left_on=['asset_code'], right_on=['asset_code'],
                                                        how='left', suffixes=('', '_3'))
        last_funding_book_2['trd_pl_new'] = list(
            map(lambda ccy, exchange_rate, dilay_pl: FicNumericPack().ccy_amt_cal(ccy, dilay_pl, 1 / exchange_rate),
                last_funding_book_2['ccy'], last_funding_book_2['basic'], last_funding_book_2['daily_trade_pl'])) + \
                                            last_funding_book_2['trd_pl']
        last_funding_book_2['trd_pl_base_new'] = list(
            map(lambda ccy, exchange_rate, dilay_pl: FicNumericPack().ccy_amt_cal(ccy, dilay_pl, 1),
                last_funding_book_2['ccy'], last_funding_book_2['basic'], last_funding_book_2['daily_trade_pl'])) + \
                                                 last_funding_book_2['trd_pl_base']

        last_funding_book_2 = last_funding_book_2[last_funding_book_2['ccy_x'].isna()]
        last_funding_book_2 = last_funding_book_2.reindex(
            columns=['tdate', 'asset_code', 'asset_name', 'fund_code', 'ccy', 'funding_amt', 'funding_amt_sales',
                     'fixing_date', 'start_date', 'end_date', 'pay_date', 'fixing_rate', 'add_margin', 'evalpl',
                     'trd_pl_new', 'trd_pl_base_new', 'funding_source'])
        last_funding_book_2[['fixing_rate', 'add_margin', 'evalpl']] = 0
        last_funding_book_2['tdate'] = valuedate
        last_funding_book_2[['fixing_date', 'start_date', 'end_date', 'pay_date']] = ''
        last_funding_book_2.columns = ['TDATE', 'ASSET_CODE', 'ASSET_NAME', 'FUND_CODE', 'CCY', 'FUNDING_AMT',
                                       'FUNDING_AMT_SALES', 'FIXING_DATE', 'START_DATE', 'END_DATE', 'PAY_DATE',
                                       'FIXING_RATE', 'ADD_MARGIN', 'EVAL_PL', 'TRD_PL', 'TRD_PL_BASE',
                                       'FUNDING_SOURCE']

        easily_used.insert_many("fic_funding_book", last_funding_book_2)

        # 한글 업데이트 이슈
        query = \
            f'''
        update fic_funding_book a
        set a.asset_name = (
            select b.ABBR
            from mha01m00 b
            where 1=1
            and b.STK_CODE = a.asset_code
            )
        where 1=1
        and a.tdate = '{valuedate}'
        '''
        execute(query)

        # DLB42호 업데이트
        self.update_dlb_vbond(valuedate)

        # fic_funding_cash_flow 생성
        self.generate_funding_cash_flow(valuedate)

        #fic_funding_book_copy 생성
        self.close_copy_table(valuedate)

    def close_copy_table(self, tdate):
        # 해당 함수는 가상채권 자체평가를 하기위한 목적. 평가에는 사용하지않고 비교용으로 사용.

        #copy 테이블 삭제
        query = f'''
        delete from fic_funding_book_COPY
        where  tdate = '{tdate}' 
        '''
        execute(query)

        #기존 테이블을 copy로 복제
        query = f"""    
            insert into fic_funding_book_COPY 
            select *
            from   fic_funding_book
            where  tdate='{tdate}'   
        """
        execute(query)

        #copy테이블 평가 자체로직으로 계산
        query = f"""    
            select *
            from   fic_funding_book 
            where  tdate='{tdate}'   
        """
        last_funding_book_2 = easily_used.request_query(query)
        df = last_funding_book_2[
            (last_funding_book_2['funding_amt'] != 0) & (last_funding_book_2['funding_source'] != 2)]
        for i, row in df.iterrows():
            if row['fixing_rate'] == 0:
                row['fixing_rate'] = server.api.get_curve("KRW_SWAP_CD3M", tdate).get_flt_rate(row['start_date'],row['end_date'],1)
            rate = row['fixing_rate'] + row['add_margin']
            if row['ccy'] == "KRW":
                cvg = (datetime.strptime(row['end_date'], "%Y%m%d").date() - datetime.strptime(row['start_date'],
                                                                                               "%Y%m%d").date()).days
                t = (datetime.strptime(row['pay_date'], "%Y%m%d").date() - datetime.strptime(tdate,
                                                                                             "%Y%m%d").date()).days
                r = row['add_margin'] + server.api.get_curve("KRW_SWAP_CD3M", tdate).get_zrate(row['pay_date'])
                eval_amt = row['funding_amt'] * (1 + rate * cvg / 365) * np.exp(-t / 365 * r)
            else:
                days = (datetime.strptime(tdate, "%Y%m%d").date() - datetime.strptime(row['start_date'],
                                                                                          "%Y%m%d").date()).days
                eval_amt = row['funding_amt'] * (1 + rate * days / 360)

            query = f'''
            UPDATE FIC_FUNDING_BOOK_COPY
            SET EVAL_PL = {eval_amt - row['funding_amt']}
            WHERE TDATE = '{tdate}'
            AND ASSET_CODE = '{row['asset_code']}'
            '''
            try:
                execute(query)
            except:
                print(query)


    def close_funding_cost(self, base_ccy="KRW"):

        book_start = m_book.get_book_start(self.close_date)

        # 본지점 자금 평가(로직 이슈.. 정합성 안맞음)
        if server.IS_TEST:
            TEST_MH().funding_book_close(base_ccy)
            TEST_WT().funding_house_close(pbookdate=book_start, pstartdate=self.close_date, penddate=self.close_date, palpha=0)
        else:

            in_args = [self.close_date, self.close_date, "KRW"]
            server.conn.cursor().callproc('test_mh.FUNDING_BOOK_CLOSE', in_args)

            #funding새로운 함수
            #self.funding_book_close(base_ccy)

            # 본지점 자금 평가 , PL/SQL 문 호출 방식 (원본 테이블 수정 주의!)
            in_args = [book_start.strftime("%Y%m%d"), self.close_date, self.close_date, 0]
            server.conn.cursor().callproc('test_wt.FundingHousecClose', in_args)

        # 가상채권 spot
        TEST_OB().funding_spot_close(self.close_date, self.close_date, base_ccy)

        # booking 완료 전송
        #easily_used.complete_booking(self.close_date)

    def run(self, **kwargs):

        super().run()
        try:

            self.close_funding_cost()
            self.close_copy_table(self.close_date)
        except Exception as e:

            self.fail(e)

        self.success()
