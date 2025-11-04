import pandas as pd
import server
from server.db.query_pkg.fic_mkt_data import FicMktData
from server.db.ficc_sql import read_sql, execute, executemany

__all__ = ["FicEqtyData"]

class FicEqtyData:

    def ccy_eqty_trade_load(self, close_date, settle_date, pbase_ccy):

        def insert_futuer_data():

            query = f'''
                            select distinct count(*) as cnt
                            from TBSIMD100M00/*장내선물 종목정보*/ A 
                            LEFT OUTER JOIN BSYS.TBSIMM100M00@GDW/*종목기본정보*/ B 
                                         ON B.ISCD=A.ISCD                
                            LEFT OUTER JOIN FIC_EQTY_INFO C 
                                         ON C.ASSET_CODE=B.STND_ISCD 
                            WHERE A.MTRT_DATE > '{close_date}' 
                              and (A.iscd like 'K101%' OR (A.iscd like 'K1%' AND A.UNAS_CLS_CODE LIKE 'S%'))
                              AND C.ASSET_CODE IS NULL
                            '''
            cnt = read_sql(query, server.conn)["CNT"].values[0]

            if cnt > 0:
                query = f'''
                insert into fic_eqty_info 
                    select B.STND_ISCD, B.KOR_ISNM, 'KRW', 1, A.LSTN_DATE, A.MTRT_DATE, A.FTOP_TR_UNIT, NULL, A.UNAS_ISCD, '장내선물', '', 1
                    from TBSIMD100M00 /*장내선물 종목정보*/ A
                    LEFT OUTER JOIN BSYS.TBSIMM100M00@GDW/*종목기본정보*/ B ON B.ISCD=A.ISCD                
                    where a.iscd in ( 
                        select distinct A.iscd as assetcode 
                        from TBSIMD100M00 /*장내선물 종목정보*/ A 
                        LEFT OUTER JOIN BSYS.TBSIMM100M00@GDW /*종목기본정보*/ B 
                                     ON B.ISCD=A.ISCD                
                        LEFT OUTER JOIN FIC_EQTY_INFO C 
                                     ON C.ASSET_CODE=B.STND_ISCD 
                        WHERE A.MTRT_DATE>'{close_date}' 
                          and (A.iscd like 'K101%' OR (A.iscd like 'K1%' AND A.UNAS_CLS_CODE LIKE 'S%'))
                          AND C.ASSET_CODE IS NULL
                   )
                '''
                execute(query)

        def insert_future_trade():

            query = f'''
                    delete from FIC_EQTY_TRADE
                    where tdate = '{close_date}' 
                      and data_source=1 
                    '''
            execute(query)

            query = f'''
                select B.ASSET_CODE, B.ASSET_NAME, A.C_FUND_CODE, A.SEQ, B.CCY, (CASE A.TRDE_TP WHEN '1' THEN -1 WHEN '2' THEN 1 END), A.DEAL_QTY*(CASE A.TRDE_TP WHEN '1' THEN -1 WHEN '2' THEN 1 END), A.DEAL_UV, A.gds_tp
                from MAC60T12 /*장내선물 거래정보*/ A 
                left outer join FIC_EQTY_INFO B 
                             on B.asset_code=a.std_stk_code
                where 1=1
                  and deal_dt = '{close_date}'
                  and A.C_FUND_CODE IN (SELECT FUND_CODE FROM fic_fund_code where dep_type = 352) 
                  and (std_stk_code NOT like 'KR416%' and std_stk_code NOT like 'KR417%')
                  and (gds_tp IN ('01','02') or deal_tp = '01')
                  and deal_tp not in ('99','60')
                '''
            df = read_sql(query, server.conn)
            df.columns = ["assetcode", "assetname", "fundcode", "seq", "ccy", "sellbuy", "position", "price", "tr_type"]

            for j, rows in df.iterrows():

                query = f'''select distinct count(*) as cnt from FIC_EQTY_TRADE where fund_code='{rows["fundcode"]}' '''
                cnt = read_sql(query, server.conn)["CNT"].values[0]

                rows["ccy"] = '' if rows["ccy"] is None else rows["ccy"]

                if rows["tr_type"] == "01":
                    query = f'''insert into FIC_EQTY_TRADE values({cnt + 1}, '{close_date}', '{rows["fundcode"]}', '{rows["assetcode"]}', '{rows["assetname"]}', '{rows["ccy"]}', '{rows["sellbuy"]}', {settle_date}, {rows["position"]}, {rows["price"]}, '장내선물', nulL, 1)'''
                    execute(query)
                elif rows["tr_type"] == "02":
                    query = f'''insert into FIC_EQTY_TRADE values({cnt + 1}, '{close_date}', '{rows["fundcode"]}', '{rows["assetcode"]}', '{rows["assetname"]}', '{rows["ccy"]}', '{rows["sellbuy"]}', {settle_date}, {rows["position"]}, {rows["price"]}, '장내주식', nulL, 1)'''
                    execute(query)

                # 한글 업데이트
                query = \
                    f'''
                    update FIC_EQTY_TRADE a
                    set a.asset_name = (
                        select b.asset_name 
                        from fic_eqty_info b
                        where 1=1
                        and b.asset_code = a.asset_code
                        )
                    where 1=1
                    and a.asset_code = '{rows["assetcode"]}'
                '''
            execute(query)

        def insert_fwd_data():

            query = f'''
                    delete from FIC_EQTY_TRADE
                    where tdate='{close_date}' 
                      and data_source=1 
                      and asset_code not IN (SELECT ASSET_CODE FROM FIC_EQTY_INFO)
                    '''
            execute(query)

            query = f'''
            insert into FIC_EQTY_INFO
            select A.INDV_ISCD, B.KOR_ISNM, A.STLM_CRCD, 4, A.PBLC_DATE, A.MTRT_DATE, A.MLTL, A.EXER_PRC1, A.UNAS_ISCD1, '', '', 1
            from TBSIMO201M00 /*장외파생 종목정보*/ A 
            LEFT OUTER JOIN TBSIMM100M00/*종목기본정보*/ B ON B.ISCD=A.INDV_ISCD
            where a.indv_iscd in (
                select distinct A.indv_iscd as assetcode
                from TBSIMO201M00 /*장외파생 종목정보*/ A 
                left outer join FIC_FUND_CODE F on F.FUND_CODE=A.PROD_FNCD and f.dep_type = 352
                LEFT OUTER JOIN TBSIMM100M00/*종목기본정보*/ B ON B.ISCD=A.INDV_ISCD 
                LEFT OUTER JOIN FIC_EQTY_INFO C ON C.ASSET_CODE=A.INDV_ISCD
                   WHERE 
                   A.PBLC_DATE = '{close_date}' and 
                   A.PROD_KIND_CODE='02' AND 
                   F.FUND_CODE IS NOT NULL
            )
            '''
            execute(query)

        insert_futuer_data()
        insert_future_trade()
        insert_fwd_data()

    def ccy_eqty_close(self, close_date, pbase_ccy):

        query = f'''
                delete from FIC_EQTY_BOOK
                where tdate = '{close_date}' 
                '''
        execute(query)

        valuedate, lastdate, basicrate = FicMktData.ccy_dateseq(close_date, close_date, pbase_ccy, pbase_ccy)

        query = f'''
                select distinct x.asset_code, x.asset_name, t.fund_code, x.ccy, x.asset_type
                from FIC_EQTY_INFO x
                left outer join fic_eqty_trade t on t.asset_code=x.asset_code
                where t.tdate<='{valuedate}' and t.asset_code is not null
                '''
        df_eqty_info = read_sql(query, server.conn)
        df_eqty_info.columns = ["assetcode", "assetname", "fundcode", "bookccy", "assettype"]

        for i, rows in df_eqty_info.iterrows():

            trdpl, bookamt, evalamt, position  = 0, 0, 0, 0

            query = f'''    
                    select trd_pl, book_amt,position 
                    from FIC_EQTY_BOOK
                    where asset_code='{rows["assetcode"]}' and fund_code='{rows["fundcode"]}' and tdate='{lastdate}'
                    '''
            book_data = read_sql(query, server.conn)

            if len(book_data) > 0:
                #키움 전환권 행사때문에 임시 처리
                if rows["assetcode"] == 'KR7039490008':
                    last_data = book_data[book_data['POSITION'] <= 0]
                else:
                    last_data = book_data
                try:
                    trdpl, bookamt, position = last_data["TRD_PL"].values[0], last_data["BOOK_AMT"].values[0], last_data["POSITION"].values[0]
                except:
                    print('a')
            if rows["assettype"] in (2, 3):
                query = f'''
                        select count(*) as cnt from TBFNOM021L00 a
                         left outer join TBFNOM021L00 b on a.iscd=b.iscd and b.stnd_date='{lastdate}'
                         where a.iscd='{rows["assetcode"]}' and a.fncd='{rows["fundcode"]}' and a.stnd_date='{valuedate}' and (a.rmnd_qty<>0 or b.rmnd_qty<>0)
                        '''
                cnt = read_sql(query, server.conn)["CNT"].values[0]

                if cnt > 0:
                    query = f'''
                            select a.acqs_acml_tr_prls_amt as trdpl, 
                                   (case when a.pstn_cls_code=1 then -1 else 1 end)*a.acqs_acbk_amt as bookamt,
                                   a.rmnd_qty*c.strike*c.conversion_ratio*d.sell_buy as position
                            from TBFNOM021L00 a
                            left outer join TBFNOM021L00 b on a.iscd=b.iscd and b.stnd_date='{lastdate}'                 
                            left outer join fic_eqty_info c on c.asset_code=a.iscd
                            left outer join fic_eqty_trade d on d.asset_code=a.iscd and d.tdate=c.issue_date
                            where a.iscd='{rows["assetcode"]}' and a.fncd='{rows["fundcode"]}' and a.stnd_date='{valuedate}' and (a.rmnd_qty<>0 or b.rmnd_qty<>0)
                            '''
                    df = read_sql(query, server.conn)
                    trdpl, bookamt, position = df["TRDPL"].values[0], df["BOOKAMT"].values[0], df["POSITION"].values[0]

            else:
                query = f''' 
                        select count(*) as cnt from mac60t00 x 
                        where 
                        x.g_code='{rows["assetcode"]}' AND 
                        X.SYSCOND11='{rows["fundcode"]}' and 
                        x.tdate='{valuedate}' 
                        '''
                cnt = read_sql(query, server.conn)["CNT"].values[0]
                if cnt > 0:
                    query = f'''
                            select (x.marketprice) as evalamt, (x.currentbs) as bookamt, x.daytradingpl as trdplchg, x.position1 as position, x.SYSCOND02 as book_type
                            from mac60t00 x 
                            where x.g_code='{rows["assetcode"]}' AND X.SYSCOND11='{rows["fundcode"]}' and x.tdate='{valuedate}'          
                            '''
                    df = read_sql(query, server.conn)

                    # 키움증권 미 상환 주식 처리
                    if len(df[df['BOOK_TYPE'] == '3']) > 0 and (rows["assetcode"] in ['KR7039490008']):
                        df_2 = df[df['BOOK_TYPE'] == '3']
                        evalamt, bookamt, trdplchg, position = df_2["EVALAMT"].values[0], df_2["BOOKAMT"].values[0], df_2["TRDPLCHG"].values[0], df_2["POSITION"].values[0]
                        query = f''' insert into FIC_EQTY_BOOK
                                     values({valuedate}, '{rows["assetcode"]}', '{rows["assetname"]}', '{rows["fundcode"]}', 
                                     '{rows["bookccy"]}','{rows["bookccy"]}', {position}, {bookamt},{evalamt}, {book_data[book_data['POSITION'] >= 0]["TRD_PL"].values[0] + trdplchg}) 
                                '''
                        execute(query)

                    df = df[df['BOOK_TYPE'] == '1']

                    evalamt, bookamt, trdplchg, position = df["EVALAMT"].values[0], df["BOOKAMT"].values[0], df["TRDPLCHG"].values[0], df["POSITION"].values[0]
                    trdpl = trdpl + trdplchg

            query = f''' insert into FIC_EQTY_BOOK
                         values({valuedate}, '{rows["assetcode"]}', '{rows["assetname"]}', '{rows["fundcode"]}', 
                         '{rows["bookccy"]}','{rows["bookccy"]}', {position}, {bookamt},{evalamt}, {trdpl}) 
                    '''
            execute(query)

            # 한글 업데이트
            query = \
                f'''
                update FIC_EQTY_BOOK a
                set a.asset_name = (
                    select b.asset_name 
                    from fic_eqty_info b
                    where 1=1
                    and b.asset_code = a.asset_code
                    )
                where 1=1
                and a.asset_code = '{rows["assetcode"]}'
            '''
            execute(query)

        self.eqty_cash_flow(valuedate)

    @staticmethod
    def ccy_eqty_update(close_date):

        query = f''' delete FIC_EQTY_VALUE where tdate = '{close_date}' '''
        execute(query)

        query = f''' 
                 select x.eval_date as edate, y.asset_code as assetcode, nvl(sum(z.basic*(x.theoretic_value*yy.sell_buy)),0) as eqtyvalue,
                nvl(sum(z.basic*(x.delta*yy.sell_buy)),0) as eqtydelta,nvl(sum(z.basic*(x.gamma*yy.sell_buy)),0) as eqtygamma,
                nvl(sum(z.basic*(x.vega*yy.sell_buy)),0) as eqtyvega,nvl(sum(z.basic*(x.theta*yy.sell_buy)),0) as eqtytheta,
                yy.fund_code as fund_code, y.ccy as ccy, yy.sell_buy as sell_buy ,y.ul_code as ul_code
                from if_vanilla_greeks x 
                left outer join FIC_EQTY_INFO y on x.asset_code=y.cparty_name
                left outer join FIC_EQTY_TRADE yy on yy.tdate=y.issue_date and yy.asset_code=y.asset_code        
                left outer join mmkt_ccy_basic z on x.eval_date=z.tdate and y.ccy=z.ccy and y.ccy=z.ccy2
                where x.eval_date = '{close_date}' and y.asset_type in (2,3)
                group by x.eval_date, y.asset_code,yy.fund_code,y.ccy,yy.sell_buy,y.ul_code 
                order by x.eval_date asc 
                '''
        df = read_sql(query, server.conn)

        for i, rows in df.iterrows():

            query = f''' insert into FIC_EQTY_VALUE
                         values('{rows["EDATE"]}', '{rows["FUND_CODE"]}', '{rows["ASSETCODE"]}', '{rows["CCY"]}', 
                                '{rows["CCY"]}' ,'EQTY', {rows["SELL_BUY"]},'', {rows["EQTYVALUE"]})
                     '''
            execute(query)

            query = f''' update FIC_EQTY_BOOK
                         set eval_amt = {rows["EQTYVALUE"]} 
                         where tdate={rows["EDATE"]} and asset_code='{rows["ASSETCODE"]}'
                     '''
            execute(query)

        query = f''' 
                 select x.tdate as edate, x.asset_code as assetcode, nvl(sum(yy.position1*i.conversion_ratio),0) as eqtydelta,
                x.fund_code as fund_code, i.ccy as ccy, sign(sum(yy.position1)) as sell_buy, i.ul_code as ul_code
                from FIC_EQTY_BOOK x
                left outer join fic_eqty_info i on i.asset_code=x.asset_code
                left outer join mac60t00 yy on yy.tdate=x.tdate and yy.SYSCOND11=x.fund_code and yy.g_code=x.asset_code        
                where x.tdate='{close_date}' and i.asset_type in (1) and x.eval_amt<>0
                group by x.tdate, x.asset_code,x.fund_code,i.ccy, yy.position1, i.ul_code 
                order by x.tdate asc
                '''
        df = read_sql(query, server.conn)

    def eqty_cash_flow(self, close_date):

        query = f''' delete from FIC_CASH_FLOW where tdate = '{close_date}' and book_type = 4 '''
        execute(query)

        query = f'''
                select x.asset_code, x.asset_name, t.fund_code, x.ccy, x.asset_type, (-1) * t.position * t.price as notional, t.valdate
                from fic_eqty_info x
                left outer join fic_eqty_trade t on t.asset_code=x.asset_code
                where t.tdate <= '{close_date}' and t.asset_code is not null
                and x.asset_type =4
                and t.valdate = '{close_date}'
                '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df_eqty_info = df.copy()
        df_eqty_info.insert(0, 'deal_seq', 0)  # deal_seq 0으로 추가
        df_eqty_info.insert(1, 'tdate', close_date)
        df_eqty_info["trade_source"] = '장내주식'
        df_eqty_info["book_type"] = 4

        df_eqty_info = df_eqty_info[["deal_seq", "tdate", "ccy", "notional", "asset_code", "asset_name", "fund_code", "trade_source", "book_type"]]

        # insert
        executemany(
            "INSERT INTO fic_cash_flow (DEAL_SEQ, TDATE, CCY, NOTIONAL, CPARTY_CODE, CPARTY_NAME, FUND_CODE, TRADE_SOURCE, BOOK_TYPE) VALUES (:1, :2, :3, :4, :5, :6, :7, :8, :9)",
            df_eqty_info.values.tolist())

        # cpary_name 업데이트(한글 업데이트 이슈)
        if len(df_eqty_info["asset_code"].unique()) > 1:
            query = \
                f'''
                update fic_cash_flow a
                set a.CPARTY_NAME = (
                    select b.asset_name 
                    from fic_eqty_info b
                    where 1=1
                    and b.asset_code = a.CPARTY_CODE
                    )
                where 1=1
                and a.CPARTY_CODE in {tuple(df_eqty_info["asset_code"].unique())}
                '''
            execute(query)
        elif len(df_eqty_info["asset_code"]) == 1:
            query = \
                f'''
                update fic_cash_flow a
                set a.CPARTY_NAME = (
                    select b.asset_name 
                    from fic_eqty_info b
                    where 1=1
                    and b.asset_code = a.CPARTY_CODE
                    )
                where 1=1
                and a.CPARTY_CODE = '{df_eqty_info["asset_code"].values[0]}'
                '''
            execute(query)
        else:
            pass