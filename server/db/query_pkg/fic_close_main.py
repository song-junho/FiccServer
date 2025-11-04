import pandas as pd
from tqdm import tqdm
import string
import random
import server
from server.db.query_pkg.fic_mkt_data import FicMktData
from server.db.query_pkg.fic_numeric_pack import FicNumericPack
from server.db.query_pkg.fic_close_misc import FicCloseMisc
from server.db.fic_book import FicCashFlow, FicCcyTrade
from server.db.query_pkg.test_mh import TEST_MH
import numpy as np
from server.db.ficc_sql import read_sql, execute
import pickle
from datetime import timedelta

__all__ = ["FicCloseMain"]


class FicCloseMain:

    def __init__(self, close_date=None):

        self.close_date = server.close_date if close_date is None else close_date

    def get_exchg_rate(self, close_date, ccy1, ccy2):
        '''
        환율값 반환
        :param close_date: 기준일
        :param ccy1: 기준 통화
        :param ccy2: 상대 통화
        :return: 환율
        '''
        query = f'''select basic from mmkt_ccy_basic where tdate= '{close_date}' and ccy='{ccy1}' and ccy2='{ccy2}' '''
        exchg_rate = read_sql(query, server.conn)["BASIC"].values[0]

        return exchg_rate

    def get_ccy_dateseq(self, close_date, base_ccy, trade_type='bond'):
        '''
        환율 테이블 반환
        :param close_date: 기준일
        :param base_ccy: 기준통화
        :return:
        '''

        if trade_type == "bond":
            query = f'''select distinct ccy from FIC_BOND_TRADE'''
            df = read_sql(query, server.conn)
            list_bond_ccy = tuple(df[~df["CCY"].isna()]["CCY"])
        elif trade_type == 'ccy':
            query = f'''
            select distinct ccy2 from FIC_CCY_TRADE where tdate <= '{close_date}'
            '''
            df = read_sql(query, server.conn)
            list_bond_ccy = tuple(df[~df["CCY2"].isna()]["CCY2"])
            list_bond_ccy = list(list_bond_ccy)
            if 'CNY' in list_bond_ccy:
                list_bond_ccy.remove('CNY')
        else:
            raise

        df_ccy_dateseq = pd.DataFrame(columns=["valdate", "lastdate", "basic", "ccy"])
        for ccy in list_bond_ccy:
            pvaldate, plastdate, pbasic = FicMktData().ccy_dateseq(close_date, close_date, base_ccy, ccy)
            df = pd.DataFrame(data=[[pvaldate, plastdate, pbasic, ccy]],
                              columns=["valdate", "lastdate", "basic", "ccy"])
            df_ccy_dateseq = pd.concat([df_ccy_dateseq, df])

        return df_ccy_dateseq

    def ccy_bond_close(self, p_close_date, p_base_ccy, p_dep_type, p_fund_code, p_asset_code):
        self.close_date = p_close_date
        def back_up():
            self.delete_cash_flow(p_close_date, p_dep_type, 1, p_fund_code, p_asset_code)

            query = \
                f'''
                delete from FIC_BOND_BOOK
                where 1=1
                    and tdate='{p_close_date}' 
                    and fund_code in 
                    (
                        select fund_code 
                        from fic_fund_code 
                        where 
                            (
                                case {p_dep_type}
                                when 0 then dep_type
                                else {p_dep_type} end
                            ) = dep_type
                    ) and
                    fund_code = 
                    (
                        case '{p_fund_code}' 
                        when 'ALL' then fund_code
                        else '{p_fund_code}' end
                    ) and
                    bond_code = 
                    (
                        case '{p_asset_code}'
                        when 'ALL' then bond_code
                        else '{p_asset_code}' end
                    )
                '''
            execute(query)

        def get_cpn_data():
            '''
            쿠폰 이율 및 금액 반환
            :return:
            '''

            nonlocal cpnrate
            nonlocal cpnamount
            nonlocal cpnamount_adj

            nonlocal ccy
            nonlocal cpnrate_adj
            nonlocal cpnnotional
            if cpnpaytype != 4:
                cache = server.redis_client.get('GET_CPN_DATA')
                if cache is None:
                    query = f'''
                    select day_cnt_basis as dcb, 
                           mult_margin*fixing_rate+add_margin as cpnrate_adj, 
                           to_date(start_date, 'YYYY-MM-DD') as cpnstartdate, 
                           to_date(end_date, 'YYYY-MM-DD') as cpnenddate,
                           bond_code
                           from fic_bond_cpn
                    where pay_date='{p_close_date}'
                    '''
                    df = pd.read_sql(query, server.conn)
                    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
                    server.redis_client.set('GET_CPN_DATA', pickle.dumps(df), timedelta(seconds=1000))
                else:
                    df = pickle.loads(cache)

                df = df[df['bond_code'] == bondcode]

                if len(df) > 0:
                    cpnstartdate = df["cpnstartdate"].values[0]
                    cpnenddate = df["cpnenddate"].values[0]
                    dcb = df["dcb"].values[0]
                    cpnrate_adj = df["cpnrate_adj"].values[0]

                    cpnrate_adj = FicNumericPack().getcvg(cpnstartdate, cpnenddate, dcb) * cpnrate_adj

                    query = f'''
                    select nvl(sum(notional),0) as cpnnotional 
                    from fic_bond_trade 
                    where valdate<'{p_close_date}'
                    and bond_code='{bondcode}'
                    and (case fund_code when 'OX999' then 'OZ999' else fund_code end)='{fundcode}' 
                    '''
                    cpnnotional = pd.read_sql(query, server.conn)["CPNNOTIONAL"].values[0]
                    cpnamount_adj = FicNumericPack().ccy_amt_cal(ccy, booknotional - cpnnotional, cpnrate_adj)

                # 비즈온 쿠폰 데이터 추출
                if bondtype == 1 and booknotional != 0:
                    if ccy == "KRW":
                        cache = server.redis_client.get('tbfnbt050l00')
                        if cache is None:
                            query = \
                                f'''
                            select iscd, fncd, sum(stlm_amt)/sum(fcvl_amt), sum(pay_rec*stlm_amt)
                            from
                            ( 
                                select (case prod_tr_code when '14' then -1 when '12' then 1 end) as pay_rec, 
                                        stlm_amt, 
                                        fcvl_amt,
                                        iscd,
                                        (case fncd when 'OX999' then 'OZ999' else fncd end) as fncd
                                from  tbfnbt050l00 
                                where 1=1
                                and stlm_date='{valdate}'
                                and prod_tr_code IN ('12','14') 
                            )
                            group by iscd, fncd
                            '''

                            df = read_sql(query, server.conn)
                            df.columns = ["bond_short_code", "fund_code", "cpnrate", "cpnamount"]

                            server.redis_client.set('tbfnbt050l00', pickle.dumps(df), timedelta(seconds=1000))
                        else:
                            df = pickle.loads(cache)

                        df = df[(df['bond_short_code'] == shortcode) & (df['fund_code'] == fundcode)]

                        if len(df) > 0:
                            cpnrate = df["cpnrate"].values[0]
                            cpnamount = df["cpnamount"].values[0]
                    else:
                        cache = server.redis_client.get('tbfnxt005l00')
                        if cache is None:
                            query = \
                                f'''
                            select sum(frcr_int_smtn_amt)/sum(frcr_fcvl_amt), 
                                   sum(frcr_int_smtn_amt),
                                   iscd,
                                   fncd
                            from tbfnxt005l00 
                            where 1=1
                                and deal_date='{valdate}'
                                and fx_bswr_cls_code in ('T','R') 
                                and fncd like '35%'  
                                and cncl_yn = 'N' 
                            group by iscd, fncd
                            order by deal_date desc
                            '''

                            df = read_sql(query, server.conn)
                            df.columns = ["cpnrate", "cpnamount", "bond_code", 'fund_code']
                            server.redis_client.set('tbfnxt005l00', pickle.dumps(df), timedelta(seconds=1000))
                        else:
                            df = pickle.loads(cache)

                        df = df[(df['bond_code'] == bondcode) & (df['fund_code'].apply(lambda x: x[3:5]) == fundcode[:2])]

                        if len(df) > 0:
                            cpnrate = df["cpnrate"].values[0]
                            cpnamount = df["cpnamount"].values[0]
                else:
                    cpnrate = cpnrate_adj
                    cpnamount = FicNumericPack().ccy_amt_cal(ccy, cpnnotional, cpnrate)

            return cpnrate, cpnamount, cpnamount_adj

        def get_trdplint(trdplint, list_cpnpaydate, trade_notional):

            for cpnpaydate in list_cpnpaydate:
                cache = server.redis_client.get('FIC_BOND_CPN_PAY')
                if cache is None:
                    query = \
                        f'''
                        select day_cnt_basis, 
                               mult_margin*fixing_rate+add_margin, 
                               start_date, 
                               end_date,
                               bond_code
                        from FIC_BOND_CPN
                        where 1=1
                        and pay_date = '{cpnpaydate}'
                    '''

                    df = read_sql(query, server.conn)
                    df.columns = ["dcb", "cpnrate_adj", "cpnstartdate", "cpnenddate", "bond_code"]
                    server.redis_client.set('FIC_BOND_CPN_PAY', pickle.dumps(df), timedelta(seconds=1000))
                else:
                    df = pickle.loads(cache)

                df = df[df['bond_code'] == bondcode]

                dcb = df["dcb"].values[0]
                cpnrate_adj = df["cpnrate_adj"].values[0]
                cpnstartdate = pd.to_datetime(df["cpnstartdate"].values[0])
                cpnenddate = pd.to_datetime(df["cpnenddate"].values[0])

                cpnrate_adj = FicNumericPack().getcvg(cpnstartdate, cpnenddate, dcb) * cpnrate_adj
                cpnamount_adj = FicNumericPack().ccy_amt_cal(ccy, -1 * trade_notional, cpnrate_adj)
                trdplint = trdplint + cpnamount_adj

            return trdplint

        def update_cpn_data():

            # 쿠폰 CASH_FLOW 생성
            q_fic_cash_flow.append(pd.DataFrame([0, valdate, ccy, float(cpnamount), bondcode, bondname, fundcode, 'bond_cpn', 1]).T)

            # 쿠폰 CCY_TRADE 생성
            if ccy != "KRW":
                q_fic_ccy_trade.append(
                    pd.DataFrame(
                        [0, valdate, 'KRW', ccy, 1 if cpnamount >= 0 else -1, valdate, float(cpnamount), basic,
                                     float(FicNumericPack().ccy_amt_cal('KRW', cpnamount, basic)), bondcode, bondname,
                                     fundcode, '@', 's', 2]).T)

        def update_trade_data():

            df_fic_bond_trade_tmp_ = df_fic_bond_trade_valdate.copy()  # 복사
            df_fic_bond_trade_tmp_["fund_code"] = df_fic_bond_trade_tmp_["fund_code"].replace('OX999', 'OZ999')

            df_fic_bond_trade_tmp_ = df_fic_bond_trade_tmp_[(df_fic_bond_trade_tmp_["bond_code"] == bondcode) & (
                            df_fic_bond_trade_tmp_["fund_code"] == fundcode)].reset_index(
                drop=True).copy()

            for full_amt in df_fic_bond_trade_tmp_["full_amt"]:
                q_fic_cash_flow.append(
                    pd.DataFrame([0, valdate, ccy, float(-1 * full_amt), bondcode, bondname, fundcode, 'bond_trade', 1]).T)

        def update_pl_data():

            nonlocal trdplclean
            nonlocal trdplint
            nonlocal booknotional
            nonlocal bookclean
            nonlocal bookint

            # 익일 BOND_TRADE 추출
            df_bond_trade_cl_dt = df_fic_bond_trade_tdate.copy()  # 복사
            df_bond_trade_cl_dt["fund_code"] = df_bond_trade_cl_dt["fund_code"].replace('OX999', 'OZ999')
            df_bond_trade_cl_dt = df_fic_bond_trade_tdate[
                (df_fic_bond_trade_tdate["bond_code"] == bondcode) & (df_fic_bond_trade_tdate["fund_code"] == fundcode)].reset_index(
                drop=True).copy()

            df_bond_trade_cl_dt = df_bond_trade_cl_dt[["notional", "clean_amt", "int_amt", "full_amt", "valdate"]]
            df_bond_trade_cl_dt.columns = ["trade_notional", "trade_clean", "trade_int", "trade_dirty",
                                           "trade_valuedate"]

            for i, rows in df_bond_trade_cl_dt.iterrows():
                trade_notional = rows["trade_notional"]
                trade_clean = rows["trade_clean"]
                trade_int = rows["trade_int"]
                trade_dirty = rows["trade_dirty"]
                trade_valuedate = rows["trade_valuedate"]

                #반복적인 호출
                query = \
                    f'''
                            select y.pay_date
                            from FIC_BOND_TRADE x inner join FIC_BOND_CPN y 
                                on x.bond_code=y.bond_code and 
                                   x.tdate<y.pay_date and
                                   x.valdate>=y.pay_date 
                            where 1=1
                              and x.tdate = '{valdate}'
                              and (case x.fund_code when 'OX999' then 'OZ999' else x.fund_code end)='{fundcode}' 
                              and x.bond_code='{bondcode}'
                              and x.clean_amt = {trade_clean}
                              and x.int_amt= {trade_int}
                              and x.full_amt = {trade_dirty}
                            '''
                df = read_sql(query, server.conn)
                list_cpnpaydate = list(df["PAY_DATE"])

                # 경과이자(trdplint) 생성
                trdplint = get_trdplint(trdplint, list_cpnpaydate, trade_notional)

                trdplcleanchg = FicNumericPack().trd_pl_cal(ccy, booknotional, bookclean, trade_notional,
                                                            trade_clean)
                trdplclean = trdplclean + trdplcleanchg
                trdplintchg = FicNumericPack().trd_pl_cal(ccy, booknotional, bookint, trade_notional,
                                                          trade_int)
                trdplint = trdplint + trdplintchg

                bookclean = FicNumericPack().book_amt_cal(ccy, booknotional, bookclean, trade_notional,
                                                          trade_clean)
                bookint = FicNumericPack().book_amt_cal(ccy, booknotional, bookint, trade_notional,
                                                        trade_int)
                booknotional = booknotional + trade_notional

                # 3-1. 장내선물정산 실현손익 CASH_FLOW 업데이트
                if bondtype in [4, 5] and trdplcleanchg != 0:
                    q_fic_cash_flow.append(
                        pd.DataFrame(
                            [0, valdate, 'KRW', float(trdplcleanchg), bondcode, '장내선물정산', fundcode, 'fut_clear', 1]).T)

                # 3-2. 실현손익 CCY_TRADE 업데이트
                if (trdplcleanchg + trdplintchg) != 0 and ccy != "KRW":
                    q_fic_ccy_trade.append(
                        pd.DataFrame(
                            [0, valdate, 'KRW', ccy, float(1 if (trdplcleanchg + trdplintchg) >= 0 else -1),
                             trade_valuedate, float(trdplcleanchg + trdplintchg), basic,
                             float(FicNumericPack().ccy_amt_cal('KRW', trdplcleanchg + trdplintchg,
                                                                basic)),
                             bondcode, bondname, fundcode, '@', 's', 1]).T)
            return 0

        back_up()
        # 환율 DataFrame 생성
        df_ccy_dateseq = self.get_ccy_dateseq(self.close_date, "KRW", trade_type='bond')

        # 전체 거래정보
        query = \
            f'''
            select distinct 
                x.bond_code, 
                y.asset_type, 
                utl_raw.cast_to_raw(y.bond_name), 
                (case x.fund_code when 'OX999' then 'OZ999' else x.fund_code end), 
                 nvl(y.bond_short_code,y.bond_code), 
                 y.eval_source, 
                 y.cpn_payment_type,
                 x.ccy as bondccy
             from FIC_BOND_TRADE x             
             left outer join fic_bond_info y 
                on x.bond_code=y.bond_code 
            where 
                x.ccy in {tuple(df_ccy_dateseq["ccy"])} and 
                x.tdate<='{p_close_date}' and 
                x.fund_code in (select fund_code from fic_fund_code where dep_type = {p_dep_type}) 

            order by x.bond_code
            '''
        df_fic_bond_trade = read_sql(query, server.conn)
        df_fic_bond_trade.columns = ["bondcode", "bondtype", "bondname", "fundcode", "shortcode", "evalsrc",
                                     "cpnpaytype", "ccy"]
        df_fic_bond_trade.loc[~df_fic_bond_trade["bondname"].isna(), "bondname"] = df_fic_bond_trade.loc[
            ~df_fic_bond_trade["bondname"].isna(), "bondname"].apply(lambda x: x.decode('euc-kr'))

        # 거래정보 속도용 테이블(결제일)
        query = f'''
        SELECT *
        FROM FIC_BOND_TRADE
        where valdate = '{p_close_date}'
        and fund_code in (select fund_code from fic_fund_code where dep_type = {p_dep_type}) 
        '''
        df = pd.read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df_fic_bond_trade_valdate = df.copy()

        # 거래정보 속도용 테이블(거래일)
        query = f'''
        SELECT *
        FROM FIC_BOND_TRADE
        where tdate = '{p_close_date}'
        and fund_code in (select fund_code from fic_fund_code where dep_type = {p_dep_type}) 
        '''
        df = pd.read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df_fic_bond_trade_tdate = df.copy()

        # 전전일자 bond_book 데이터 호출
        query = \
            f'''
            select *
            from FIC_BOND_BOOK
            where 1=1
            and tdate= '{df_ccy_dateseq["lastdate"].values[0]}'
            '''
        df_bond_book = read_sql(query, server.conn)

        # close_date 기준 쿠폰 정보
        query = \
            f'''
            select *
            from FIC_BOND_CPN
            where 1=1
            and pay_date= '{p_close_date}'
            '''
        df_bond_cpn = read_sql(query, server.conn)

        # 익일 ccy_trade 데이터 제거
        arr_tmp = np.array(df_fic_bond_trade[["bondcode", "fundcode"]])
        date_col = np.array([p_close_date] * len(arr_tmp)).reshape(-1, 1)
        arr_tmp = np.append(arr_tmp, date_col, axis=1)
        arr_tmp = tuple(tuple(row) for row in arr_tmp)

        query = \
            f'''
        delete from FIC_CCY_TRADE
        where 1=1
        and (cparty_code, fund_code, tdate) in {arr_tmp}
        and (trade_source=1 or trade_source=2) 
        '''
        execute(query)

        df_dirty_clean_price = TEST_MH().get_df_dirty_clean_price(p_close_date)

        q_fic_bond_book = []
        q_fic_cash_flow = []
        q_fic_ccy_trade = []

        for i, rows in tqdm(df_fic_bond_trade.iterrows(), total=len(df_fic_bond_trade)):

            booknotional = 0
            bookclean = 0
            bookint = 0
            evalclean = 0
            evalint = 0
            evaldirty = 0
            trdplclean = 0
            trdplint = 0
            trdplcleanchg = 0
            trdplintchg = 0
            cpnrate = 0
            cpnnotional = 0
            cpnamount = 0
            cpnrate_adj = 0
            cpnamount_adj = 0

            bondcode = rows["bondcode"]
            bondtype = rows["bondtype"]
            bondname = rows["bondname"]
            fundcode = rows["fundcode"]
            shortcode = rows["shortcode"]
            evalsrc = rows["evalsrc"]
            cpnpaytype = rows["cpnpaytype"]
            ccy = rows["ccy"]

            valdate = df_ccy_dateseq.loc[df_ccy_dateseq["ccy"] == ccy, "valdate"].values[0]
            lastdate = df_ccy_dateseq.loc[df_ccy_dateseq["ccy"] == ccy, "lastdate"].values[0]
            basic = df_ccy_dateseq.loc[df_ccy_dateseq["ccy"] == ccy, "basic"].values[0]

            # 기보유 채권별 장부값 설정
            df = df_bond_book.loc[(df_bond_book["BOND_CODE"] == bondcode) & (df_bond_book["FUND_CODE"] == fundcode)]
            if len(df) > 0:
                booknotional = df["NOTIONAL"].values[0]
                bookclean = df["BOOK_CLEAN"].values[0]
                bookint = df["BOOK_INT"].values[0]
                trdplclean = df["TRD_PL_CLEAN"].values[0]
                trdplint = df["TRD_PL_INT"].values[0]

            # 쿠폰이 있는 채권인 경우, 쿠폰 정보 추출
            # if bondcode in list(df_bond_cpn["BOND_CODE"]):
            cpnrate, cpnamount, cpnamount_adj = get_cpn_data()

            # 총 실현 쿠폰 수익 산출
            trdplintchg = cpnamount + cpnamount_adj
            trdplint = trdplint + trdplintchg

            # 1. 쿠폰에 대한 CASH_FLOW & CCY_TRADE 업데이트
            if (cpnamount != 0) | (cpnamount_adj != 0):
                if cpnamount != 0:
                    update_cpn_data()

            # 2. 거래에 대한 CASH_FLOW 업데이트 (CASH_FLOW에는 결제일(valdate)기준으로 INSERT)
            if bondtype not in [4, 5, 10]:
                update_trade_data()

            # 3. 실현손익에 대한 CASH_FLOW & CCY_TRADE 업데이트
            update_pl_data()

            if booknotional != 0:

                df = df_dirty_clean_price[(df_dirty_clean_price["bondcode"] == bondcode) & (df_dirty_clean_price["source"] == evalsrc)]

                if len(df) > 0:

                    evalclean = df["cleanprice"].mean()
                    evaldirty = df["dirtyprice"].mean()

                    evalclean = FicNumericPack().ccy_amt_cal(ccy, booknotional, evalclean)
                    evaldirty = FicNumericPack().ccy_amt_cal(ccy, booknotional, evaldirty)
                    evalint = evaldirty - evalclean

                    if bondtype in [4, 5]:
                        trdplcleanchg = FicNumericPack().trd_pl_cal(ccy, booknotional, bookclean, -booknotional,
                                                                    -evalclean)
                        trdplclean = trdplclean + trdplcleanchg
                        bookclean = evalclean

                        if trdplcleanchg != 0:
                            q_fic_cash_flow.append(
                                pd.DataFrame(
                                    [0, valdate, ccy, trdplcleanchg, bondcode, '장내선물정산', fundcode,
                                                 'fut_clear', 1]).T)

                else:
                    evalclean = bookclean
                    evalint = FicCloseMisc().bond_acc(bondcode, valdate)
                    evalint = FicNumericPack().ccy_amt_cal(ccy, booknotional, evalint)
                    evaldirty = evalclean + evalint

            # 4. BOND_BOOK 업데이트
            q_fic_bond_book.append(pd.DataFrame([valdate, ccy, bondcode, booknotional, bookclean, bookint, bookclean + bookint, evalclean, evalint,
                                    evaldirty, evalclean - bookclean, evalint - bookint, evaldirty - bookclean - bookint,
                                    trdplclean, float(0 if np.isnan(trdplint) else trdplint), float(0 if np.isnan(trdplclean + trdplint) else trdplclean + trdplint), fundcode]).T)

        if len(q_fic_bond_book) == 0:
            pass
        else:
            df = pd.concat(q_fic_bond_book)
            df.columns = server.lib.easily_used.get_table_columns("FIC_BOND_BOOK")
            server.lib.easily_used.insert_many("FIC_BOND_BOOK", df)

        if len(q_fic_cash_flow) == 0:
            pass
        else:
            df = pd.concat(q_fic_cash_flow)
            df.columns = server.lib.easily_used.get_table_columns("FIC_CASH_FLOW")
            server.lib.easily_used.insert_many("FIC_CASH_FLOW", df)

        if len(q_fic_ccy_trade) == 0:
            pass
        else:
            df = pd.concat(q_fic_ccy_trade)
            df.columns = server.lib.easily_used.get_table_columns("FIC_CCY_TRADE")
            server.lib.easily_used.insert_many("FIC_CCY_TRADE", df)

        # cpary_name 업데이트(한글 업데이트 이슈)
        query = \
            f'''
            update FIC_CASH_FLOW a
            set a.cparty_name = (
                select b.bond_name 
                from fic_bond_info b
                where 1=1
                and b.bond_code = a.cparty_code
                )
            where 1=1
            and a.tdate = '{p_close_date}'
            '''
        execute(query)

    def ccy_swap_close(self, p_close_date, p_base_ccy, p_dep_type, p_fund_code, p_asset_code):

        def back_up():

            self.delete_cash_flow(p_close_date, p_dep_type, 2, p_fund_code, p_asset_code)

            query = \
                f'''
                delete from FIC_SWAP_BOOK
                where 1=1
                    and tdate='{p_close_date}' 
                    and fund_code in 
                    (
                        select fund_code 
                        from fic_fund_code 
                        where 
                            (
                                case {p_dep_type}
                                when 0 then dep_type
                                else {p_dep_type} end
                            ) = dep_type
                    ) and
                    fund_code = 
                    (
                        case '{p_fund_code}' 
                        when 'ALL' then fund_code
                        else '{p_fund_code}' end
                    ) and
                    asset_code = 
                    (
                        case '{p_asset_code}'
                        when 'ALL' then asset_code
                        else '{p_asset_code}' end
                    )
                '''
            execute(query)

        back_up()

        # 1. 환율 데이터 생성
        pvaldate, plastdate, pbasic = FicMktData().ccy_dateseq(self.close_date, self.close_date, p_base_ccy, p_base_ccy)

        # 2. swap_trade_set 데이터 생성
        query = \
            f'''
        select x.asset_code, utl_raw.cast_to_raw(x.asset_name), x.fund_code, x.ccy, case x.trade_form when 0 then 0 when 2 then 0 when 3 then 0 else -1*nvl(x.upfront_amt*y.basic,0) end, 
        -1*nvl(x.amort_amt*z.basic,0), x.trade_form
        from FIC_SWAP_TRADE x 
        left outer join mmkt_ccy_basic y on y.tdate='{pvaldate}' and y.ccy=x.ccy and y.ccy2=x.upfront_ccy
        left outer join mmkt_ccy_basic z on z.tdate='{pvaldate}' and z.ccy='{p_base_ccy}' and z.ccy2=x.amort_ccy
        where 
            x.trade_date<='{pvaldate}' and  
            -- x.mty_date >= '{pvaldate}' and      -- 만기 조건 제거
            x.fund_code in (select fund_code from fic_fund_code where dep_type = 352)
        '''
        df_swap_trade = read_sql(query, server.conn)
        df_swap_trade.columns = ["assetcode", "assetname", "fundcode", "bookccy", "bookamt", "amortamt", "tradeform"]
        df_swap_trade.loc[~df_swap_trade["assetname"].isna(), "assetname"] = df_swap_trade.loc[~df_swap_trade["assetname"].isna(), "assetname"].apply(lambda x: x.decode('euc-kr'))

        # 3. swap_book 데이터 생성 (전전일자)
        query = \
            f'''
        select * from FIC_SWAP_BOOK
        where 1=1
        and tdate='{plastdate}'
        and fund_code in (select fund_code from fic_fund_code where dep_type = 352)
        '''
        df_swap_book = read_sql(query, server.conn)

        # 4. swap_schedule 데이터 생성
        q_ = []
        query = f'''
        select asset_code, ccy, pay_rec, pay_amt, cash_flow_type 
        from fic_swap_schedule 
        where 1=1
        and pay_date= '{pvaldate}'
        and cash_flow_type not like 'opt%' 
        '''
        df = read_sql(query, server.conn)
        q_.append(df)

        query = f'''
        select asset_code, ccy, pay_rec, pay_amt, 'interim' as cash_flow_type 
         from fic_single_ra_schedule 
         where 1=1
         and pay_date = '{pvaldate}'
        '''
        df = read_sql(query, server.conn)
        q_.append(df)

        query = f'''
        select asset_code, ccy, pay_rec, pay_amt, 'interim' as cash_flow_type 
        from fic_dual_ra_schedule 
        where 1=1
        and pay_date= '{pvaldate}'
        '''
        df = read_sql(query, server.conn)
        q_.append(df)

        df_swap_schedule = pd.concat(q_)

        # 익일 ccy_trade 데이터 제거
        arr_tmp = np.array(df_swap_trade[["assetcode", "fundcode"]])
        date_col = np.array([pvaldate] * len(arr_tmp)).reshape(-1, 1)
        arr_tmp = np.append(arr_tmp, date_col, axis=1)
        arr_tmp = tuple(tuple(row) for row in arr_tmp)

        query = \
        f'''
        delete from FIC_CCY_TRADE
        where 1=1
        and (cparty_code, fund_code, tdate) in {arr_tmp}
        and (trade_source=1 or trade_source=2 or trade_source=6)
        '''
        execute(query)

        ## 1 check upfront
        query = \
            f'''select *
        from FIC_SWAP_TRADE
        where upfront_pay_date={pvaldate}'''  # to the top
        df_upfront_pay = read_sql(query, server.conn)

        ## 5. 콜 및 unwind 안된 딜 schedule 처리
        query = \
            f'''
        select *
        from fic_swap_trade 
        where trade_end_date <= '{pvaldate}'
        '''
        df_exist_deal = read_sql(query, server.conn)

        # 4. unwind deal 처리 pay date & trade date
        query = \
            f'''
            select *
            from fic_swap_unwnd
            where pay_date = '{pvaldate}'
            '''
        df_unwind_pay = read_sql(query, server.conn)

        query = \
            f'''
            select *
            from fic_swap_unwnd
            where tdate = '{pvaldate}'
            '''
        df_unwind_trade = read_sql(query, server.conn)

        ## 6. 만기 book_amt 처리
        query = \
            f'''
        select *
        from fic_swap_trade 
        where 1=1
        and mty_date='{pvaldate}'
        and nvl(trade_end_date,'99999999')>'{pvaldate}' 
        '''
        df_mtrt_deal = read_sql(query, server.conn)

        q_ = []
        for i, rows in tqdm(df_swap_trade.iterrows(), total=len(df_swap_trade)):

            assetcode = rows["assetcode"]
            assetname = rows["assetname"]
            fundcode = rows["fundcode"]
            bookccy = rows["bookccy"]
            bookamt = rows["bookamt"]
            amortamt = rows["amortamt"]
            tradeform = rows["tradeform"]

            # 기보유 스왑 데이터 trdpl, bookamt, amortamt
            df = df_swap_book.loc[(df_swap_book["ASSET_CODE"] == assetcode)
                                 & (df_swap_book["FUND_CODE"] == fundcode)
                                 & (df_swap_book["TDATE"] == plastdate)]

            if len(df) > 0:
                trdpl = df["TRD_PL"].values[0]
                bookamt = df["BOOK_AMT"].values[0]
                amortamt = df["PL_ADJUST_BY_AMORT"].values[0]
            else:
                trdpl = 0
                bookamt = rows["bookamt"]
                amortamt = rows["amortamt"]

            # 1. upfront_pay_date 해당 CASH_FLOW 업데이트
            cnt = len(df_upfront_pay[df_upfront_pay['ASSET_CODE'] == assetcode])

            if cnt > 0:
                query = \
                    f'''
                select nvl(upfront_ccy,'KRW') as upfrontccy, nvl(upfront_amt,0) as upfrontamt 
                from FIC_SWAP_TRADE 
                where asset_code='{assetcode}' and upfront_pay_date='{pvaldate}'
                '''
                df = read_sql(query, server.conn)
                upfrontccy = df["UPFRONTCCY"].values[0]
                upfrontamt = df["UPFRONTAMT"].values[0]

                FicCashFlow().insert(0, pvaldate, upfrontccy, upfrontamt, assetcode, assetname, fundcode, 'upfront', 2)

            # 2.tradeform (0,2,3) 인 경우(=스왑거래인 경우)
            cnt = len(df_upfront_pay[(df_upfront_pay['ASSET_CODE'] == assetcode) & (df_upfront_pay['UPFRONT_AMT'] != 0) & (df_upfront_pay['TRADE_FORM'] == 0)])

            if cnt > 0:
                query = \
                    f'''
                select x.upfront_ccy as upfrontccy, 
                       x.upfront_amt as upfrontamt, 
                       y.basic as exchgrate, 
                       x.upfront_pay_date as paydate
                from FIC_SWAP_TRADE x 
                left outer join mmkt_ccy_basic y 
                    on x.trade_date=y.tdate and y.ccy='{bookccy}' and y.ccy2=x.upfront_ccy
                where x.asset_code='{assetcode}' and x.trade_date='{pvaldate}' and {tradeform} in (0,2,3)
                '''
                df = read_sql(query, server.conn)
                upfrontccy = df["UPFRONTCCY"].values[0]
                upfrontamt = df["UPFRONTAMT"].values[0]
                exchgrate = df["EXCHGRATE"].values[0]
                paydate = df["PAYDATE"].values[0]

                trdpl = FicNumericPack().ccy_amt_cal(bookccy, upfrontamt, exchgrate)

                # 이종통화시, ccy_trade 업데이트
                if p_base_ccy != upfrontccy:

                    exchgrate = self.get_exchg_rate(pvaldate, p_base_ccy, upfrontccy)
                    FicCcyTrade().insert(0, pvaldate, p_base_ccy, upfrontccy, 1 if upfrontamt >= 0 else -1, paydate, upfrontamt, exchgrate,
                                         FicNumericPack().ccy_amt_cal(p_base_ccy, upfrontamt, exchgrate), assetcode,
                                         assetname,
                                         fundcode, '@', 's', 2)

# 3번은 임시 취소

            # 3. amortamt_ 생성
            # query=\
            #     f'''
            # select count(*) as cnt, sum(target_amort_amt_per_day) as dayamort
            # from fic_pl_amort_schedule
            # x inner join FIC_SWAP_TRADE y on x.asset_code=y.asset_code
            # where 1=1
            # and x.asset_code='{assetcode}'
            # and x.start_date<'{pvaldate}'
            # and x.end_date>='{pvaldate}'
            # and nvl(y.trade_end_date,'99999999') > '{pvaldate}'
            # ''' #to the top
            # df = read_sql(query, server.conn)
            # cnt = df["CNT"].values[0]
            # dayamort = df["DAYAMORT"].values[0]

            cnt = 0
            dayamort = 0

            if cnt > 0:
                amortamt = amortamt + (pd.to_datetime(pvaldate) - pd.to_datetime(plastdate)) * dayamort

            # 4. unwund 케이스(중도 계약 해지)
            # 4-1. CASH_FLOW 업데이트
            cnt = len(df_unwind_pay[df_unwind_pay['ASSET_CODE'] == assetcode])
            if cnt > 0:

                # CASH_FLOW 업데이트
                query = \
                 f'''
                select pay_ccy, pay_amt 
                from fic_swap_unwnd 
                where asset_code='{assetcode}' and pay_date='{pvaldate}'
                '''
                df = read_sql(query, server.conn)
                pay_ccy = df["PAY_CCY"].values[0]
                pay_amt = df["PAY_AMT"].values[0]

                FicCashFlow().insert(0, pvaldate, pay_ccy, pay_amt, assetcode, assetname, fundcode, 'unwind', 2)

            # 4-2. CCY_TRADE 업데이트
            cnt = len(df_unwind_trade[df_unwind_trade['ASSET_CODE'] == assetcode])
            if cnt > 0:
                query = \
                 f'''
                select x.pay_ccy as unwndccy, 
                       x.pay_amt as unwndamt, 
                       y.basic as exchgrate, 
                       x.pay_date  as paydate
                from fic_swap_unwnd x 
                left outer join mmkt_ccy_basic y on y.tdate=x.tdate and y.ccy='{bookccy}' and y.ccy2=x.pay_ccy 
                where x.asset_code='{assetcode}' and x.tdate='{pvaldate}'
                '''
                df = read_sql(query, server.conn)
                unwndccy = df["UNWNDCCY"].values[0]
                unwndamt = df["UNWNDAMT"].values[0]
                exchgrate = df["EXCHGRATE"].values[0]
                paydate = df["PAYDATE"].values[0]

                trdpl = trdpl + FicNumericPack().ccy_amt_cal(bookccy, unwndamt, exchgrate)

                if p_base_ccy != unwndccy:

                    exchgrate = self.get_exchg_rate(pvaldate, p_base_ccy, unwndccy)
                    FicCcyTrade().insert(0, pvaldate, p_base_ccy, unwndccy, 1 if unwndamt >= 0 else -1, paydate,
                                         unwndamt, exchgrate,
                                         FicNumericPack().ccy_amt_cal(p_base_ccy, unwndamt, exchgrate), assetcode,
                                         assetname,
                                         fundcode, '@', 's', 2)

            # 5. 콜 및 unwind 안된 딜 schedule 처리
            cnt = len(df_exist_deal[df_exist_deal['ASSET_CODE'] == assetcode])
            if cnt == 0:

                df = df_swap_schedule[df_swap_schedule["ASSET_CODE"] == assetcode]
                for n, trdrec in df.iterrows():

                    # CASH_FLOW 생성
                    if tradeform != 3:
                        exchgrate = self.get_exchg_rate(pvaldate, bookccy, trdrec.CCY)
                        FicCashFlow().insert(0, pvaldate, trdrec.CCY, trdrec.PAY_REC*trdrec.PAY_AMT, assetcode, assetname,
                                             fundcode, 'swap_'+trdrec.CASH_FLOW_TYPE, 2)

                        trdpl = trdpl+trdrec.PAY_REC*FicNumericPack().ccy_amt_cal(bookccy, trdrec.PAY_AMT, exchgrate)

                    # CCY_TRADE 생성
                    if p_base_ccy != trdrec.CCY:
                        exchgrate = self.get_exchg_rate(pvaldate, p_base_ccy, trdrec.CCY)
                        FicCcyTrade().insert(0, pvaldate, p_base_ccy, trdrec.CCY, trdrec.PAY_REC, pvaldate,
                                             trdrec.PAY_REC*trdrec.PAY_AMT, exchgrate,
                                             trdrec.PAY_REC*FicNumericPack().ccy_amt_cal(p_base_ccy,trdrec.PAY_AMT,exchgrate),
                                             assetcode, assetname, fundcode, '@', 's', 6 if tradeform == 3 else 2)

                # 6. 만기 book_amt 처리
                cnt = len(df_mtrt_deal[(df_mtrt_deal['ASSET_CODE'] == assetcode) & (df_mtrt_deal['TRADE_FORM'] == 1)])
                if cnt > 0:
                    trdpl = trdpl+FicNumericPack().trd_pl_cal(bookccy, 1, bookamt, -1, 0)
                    bookamt = FicNumericPack().book_amt_cal(bookccy, 1, bookamt, -1, 0)

                    if p_base_ccy != bookccy:
                        exchgrate = self.get_exchg_rate(pvaldate, p_base_ccy, bookccy)
                        FicCcyTrade().insert(0, pvaldate, p_base_ccy, bookccy, 1 if bookamt >= 0 else -1, pvaldate,
                                             -1*bookamt, exchgrate, FicNumericPack().ccy_amt_cal(p_base_ccy, -1*bookamt, exchgrate),
                                             assetcode, assetname, fundcode, '@', 's', 2)

            # 6. INSERT BOOK

            # nan값 대체
            bookamt = 0 if np.isnan(bookamt) else bookamt
            trdpl = 0 if np.isnan(trdpl) else trdpl
            amortamt = 0 if np.isnan(amortamt) else amortamt

            # insert data 수집
            q_.append(pd.DataFrame(
                [pvaldate, assetcode, assetname, fundcode, p_base_ccy, bookccy, float(bookamt), 0.0, float(trdpl), 0.0, bookccy, float(amortamt)]).T)

        df = pd.concat(q_)
        df.columns = df_swap_book.columns
        server.lib.easily_used.insert_many("FIC_SWAP_BOOK", df)

        # cpary_name 업데이트(한글 업데이트 이슈)
        query = \
            f'''
                update FIC_SWAP_BOOK a
                set a.asset_name = (
                    select b.asset_name 
                    from FIC_SWAP_TRADE b
                    where 1=1
                    and b.asset_code = a.asset_code
                    )
                where 1=1
                and a.tdate = '{pvaldate}'
                '''
        execute(query)

    def ccy_spot_close(self, p_close_date, p_base_ccy, p_dep_type, p_fund_code):
        self.close_date = p_close_date
        def back_up():

            self.delete_cash_flow(p_close_date, p_dep_type, 3, p_fund_code, 'ALL')

            query = \
                f'''
                delete from FIC_CCY_BOOK
                where 1=1
                    and tdate='{p_close_date}' 
                    and fund_code in 
                    (
                        select fund_code 
                        from fic_fund_code 
                        where 
                            (
                                case {p_dep_type}
                                when 0 then dep_type
                                else {p_dep_type} end
                            ) = dep_type
                    ) and
                    fund_code = 
                    (
                        case '{p_fund_code}' 
                        when 'ALL' then fund_code
                        else '{p_fund_code}' end
                    )
                '''
            execute(query)

        def get_ex_position():
            '''
            CCY 포지션 값 반환
            :return:
            '''
            fwd_position = 0
            spot_position = 0
            book_amt = 0
            spot_trd_pl = 0
            fwd_trd_pl = 0

            # CCY_BOOK 기존 포지션 값 설정
            cache = server.redis_client.get('get_ex_position_book')
            if cache is None:
                query = \
                    f'''
                    select ccy, fund_code, spot_position, book_amt, spot_trd_pl, fwd_trd_pl
                    from FIC_CCY_BOOK
                    where tdate='{lastdate}'
                    '''
                df = read_sql(query, server.conn)
                server.redis_client.set('get_ex_position_book', pickle.dumps(df), timedelta(seconds=300))
            else:
                df = pickle.loads(cache)

            df = df[(df['CCY'] == ccy2) & (df['FUND_CODE'] == fund_code)]

            if len(df) > 0:
                spot_position = df["SPOT_POSITION"].values[0]
                book_amt = df["BOOK_AMT"].values[0]
                spot_trd_pl = df["SPOT_TRD_PL"].values[0]
                fwd_trd_pl = df["FWD_TRD_PL"].values[0]

            # CCY 선물(fwd) 포지션 설정, fwd_position_
            cache = server.redis_client.get('get_ex_position_trade')
            if cache is None:
                query = \
                    f'''
                        select ccy2, fund_code, nvl(sum(notional),0) as fwd_position
                        from FIC_CCY_TRADE
                        where 1=1
                        and trade_type='f'
                        and tdate<='{valuedate}' and valdate>'{valuedate}'
                        group by ccy2, fund_code
                    '''
                df = read_sql(query, server.conn)
                server.redis_client.set('get_ex_position_trade', pickle.dumps(df), timedelta(seconds=300))
            else:
                df = pickle.loads(cache)

            df = df[(df['CCY2'] == ccy2) & (df['FUND_CODE'] == fund_code)]
            if len(df) >0:
                fwd_position = df["FWD_POSITION"].values[0]
            else:
                print('check')

            res = {
                "fwd_position": fwd_position,
                "spot_position": spot_position,
                "book_amt": book_amt,
                "spot_trd_pl": spot_trd_pl,
                "fwd_trd_pl": fwd_trd_pl,
            }

            return res

        def get_position(ex_position):

            # 기 포지션
            spot_trd_pl = ex_position["spot_trd_pl"]
            spot_position = ex_position["spot_position"]
            book_amt = ex_position["book_amt"]

            cache = server.redis_client.get('get_position_trade')
            if cache is None:
                query = \
                f'''
                select * from FIC_CCY_TRADE
                 where 1=1
                 and (
                      (trade_type='s' and tdate={valuedate}) or
                      (trade_type='f' and valdate={valuedate})
                      )
                order by notional desc, ccy_amt desc
                '''
                df = read_sql(query, server.conn)
                server.redis_client.set('get_position_trade', pickle.dumps(df), timedelta(seconds=300))
            else:
                df = pickle.loads(cache)

            df = df[(df['CCY2'] == ccy2) & (df['FUND_CODE'] == fund_code)]

            for n, ccy_trade in df.iterrows():

                if ccy_trade["TRADE_SOURCE"] == 4:
                    spot_trd_pl = spot_trd_pl + ccy_trade["NOTIONAL"] * basic_rate
                spot_trd_pl = spot_trd_pl + FicNumericPack().trd_pl_cal(p_base_ccy, spot_position, book_amt,
                                                                        ccy_trade["NOTIONAL"], ccy_trade["CCY_AMT"])
                book_amt = FicNumericPack().book_amt_cal(p_base_ccy, spot_position, book_amt, ccy_trade["NOTIONAL"],
                                                         ccy_trade["CCY_AMT"])
                spot_position = spot_position + ccy_trade["NOTIONAL"]

            book_rate = 0 if spot_position == 0 else round(book_amt / spot_position, 10)

            return spot_position, book_amt, spot_trd_pl, book_rate

        back_up()

        # 환율 DataFrame 생성
        df_ccy_dateseq = self.get_ccy_dateseq(self.close_date, p_base_ccy, trade_type='ccy')
        df_ccy_dateseq = df_ccy_dateseq[df_ccy_dateseq["ccy"] != "KRW"]

        # 환 거래 DataFrame 생성
        query=\
        f'''
        select * from FIC_CCY_TRADE
        where 
            fund_code in 
            (
                select fund_code 
                from fic_fund_code 
                where 
                    (
                        case {p_dep_type}
                        when 0 then dep_type
                        else {p_dep_type} end
                    ) = dep_type
            ) and
            fund_code = 
            (
                case '{p_fund_code}' 
                when 'ALL' then fund_code
                else '{p_fund_code}' end
            )

        '''
        df_ccy_trade = read_sql(query, server.conn)

        # 1. CASH_FLOW 업데이트
        df = df_ccy_trade[(df_ccy_trade["VALDATE"] == p_close_date) &
                          (df_ccy_trade["CCY2"] != "KRW") &
                          (df_ccy_trade["TRADE_SOURCE"].isin([0, 5]))]
        for i, rows in df.iterrows():

            # 외환 CASH_FLOW 추가
            FicCashFlow().insert(0, rows["VALDATE"], rows["CCY2"], rows["NOTIONAL"], rows["ASSET_CODE"], rows["CPARTY_NAME"],
                                 rows["FUND_CODE"], 'spot', 3)
            # 외환(원화) CASH_FLOW 추가
            FicCashFlow().insert(1, rows["VALDATE"], rows["CCY"], -rows["CCY_AMT"], rows["ASSET_CODE"], rows["CPARTY_NAME"],
                                 rows["FUND_CODE"], 'spot', 3)

        # 2. 포지션 업데이트
        q_ = []
        list_fund_code = list(df_ccy_trade["FUND_CODE"].unique())
        for fund_code in list_fund_code:
            for i, ccy_dateseq in df_ccy_dateseq.iterrows():

                ccy2 = ccy_dateseq["ccy"]
                lastdate = ccy_dateseq["lastdate"]
                valuedate = ccy_dateseq["valdate"]
                basic_rate = ccy_dateseq["basic"]

                # 기 포지션 값 설정
                ex_position = get_ex_position()
                # 거래후 포지션 값 재설정
                spot_position, book_amt, spot_trd_pl, book_rate = get_position(ex_position)
                fwd_position = ex_position["fwd_position"]
                fwd_trd_pl = ex_position["fwd_trd_pl"]

                # insert data 수집
                q_.append(pd.DataFrame(
                    [valuedate, p_base_ccy, ccy2, float(spot_position), float(fwd_position), float(basic_rate), float(book_rate),
                     float(book_amt), float(spot_position * (basic_rate - book_rate)), float(spot_trd_pl), 0.0, float(fwd_trd_pl), fund_code]).T)

        query = ''' select * from fic_ccy_book where rownum = 1 '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df_ccy_book = df.copy()

        df = pd.concat(q_)
        df.columns = df_ccy_book.columns
        server.lib.easily_used.insert_many("FIC_CCY_BOOK", df)

    def delete_cash_flow(self, p_close_date, p_dep_type, p_book_type, p_fund_code, p_asset_code):

        query = \
            f'''
        delete from FIC_CASH_FLOW
        where         
            tdate='{p_close_date}' and     
            fund_code in 
            (
                select fund_code 
                from fic_fund_code 
                where 
                    dep_type = 
                    (
                        case {p_dep_type}
                        when 0 then dep_type
                        else {p_dep_type} end
                    ) 
            ) and
            book_type = {p_book_type} and
            fund_code = 
            (
                case '{p_fund_code}'
                when 'ALL' then fund_code
                else '{p_fund_code}' end
            ) and
            nvl(cparty_code, -1) = 
            (
                case '{p_asset_code}'
                when 'ALL' then nvl(cparty_code, -1)
                else '{p_asset_code}' end
            )
        '''
        execute(query)

    def ccy_trade_load(self):

        conn = server.conn
        start_date = self.close_date
        end_date = self.close_date

        def apply_func_0(df):

            trade_date_ = df["deal_date".upper()]
            ccy_ = df["frcr_cnft_crcd".upper()] if df["fx_deal_cls_code".upper()] == "1" else df["frcr_tr_crcd".upper()]
            ccy2_ = df["frcr_tr_crcd".upper()] if df["fx_deal_cls_code".upper()] == "1" else df[
                "frcr_cnft_crcd".upper()]

            sell_buy_ = 1 if df["fx_deal_cls_code".upper()] == "1" else -1
            rate_ = df["tr_exrt".upper()]
            valdate_ = df["stlm_date".upper()]

            notional_ = df["frcr_tr_amt".upper()] if df["fx_deal_cls_code".upper()] == "1" else df[
                "frcr_cnft_amt".upper()]
            ccy_amt_ = df["frcr_cnft_amt".upper()] if df["fx_deal_cls_code".upper()] == "1" else df[
                "frcr_tr_amt".upper()]
            cparty_code_ = df["risk_tr_cnrp_code".upper()]  # 거래상대 코드 추가 , sjh, 20230427
            cparty_name_ = df["tr_cnrp_name".upper()]

            fundcode_ = "199" if df["fncd".upper()].startswith("199") else df["mgri_fncd".upper()]
            trade_type_ = "f" if (
                    df["fx_tr_stlm_cls_code".upper()] == "4" or df["fx_tr_stlm_cls_code".upper()] == "5") else "s"
            trade_source_ = 7 if df["fx_tr_stlm_cls_code".upper()] == "5" else 0

            ccy_ = "CNH" if ccy_ == "CNY" else ccy_
            ccy2_ = "CNH" if ccy2_ == "CNY" else ccy2_

            return trade_date_, ccy_, ccy2_, sell_buy_, rate_, valdate_, notional_, ccy_amt_, cparty_code_, cparty_name_, fundcode_, trade_type_, trade_source_

        def apply_func_1(df):

            trade_date_ = df["deal_date".upper()]
            ccy_ = "KRW" if df["fx_deal_cls_code".upper()] == "1" else df["crcd".upper()]
            ccy2_ = df["crcd".upper()] if df["fx_deal_cls_code".upper()] == "1" else "KRW"

            sell_buy_ = 1 if df["fx_deal_cls_code".upper()] == "1" else -1
            rate_ = df["tr_exrt".upper()]
            valdate_ = df["stlm_date".upper()]

            notional_ = df["frcr_tr_amt".upper()] if df["fx_deal_cls_code".upper()] == "1" else df[
                "tr_wncr_unch_amt".upper()]
            ccy_amt_ = df["tr_wncr_unch_amt".upper()] if df["fx_deal_cls_code".upper()] == "1" else df[
                "frcr_tr_amt".upper()]
            cparty_code_ = df["seln_mgri_fncd".upper()]  # 거래상대 코드 추가 , sjh, 20230427
            cparty_name_ = df["seln_mgri_fncd".upper()]

            fundcode_ = "199" if df["mgri_fncd".upper()].startswith("199") else df["mgri_fncd".upper()]
            trade_type_ = "f" if (
                    df["fx_tr_stlm_cls_code".upper()] == "4" or df["fx_tr_stlm_cls_code".upper()] == "5") else "s"

            ccy_ = "CNH" if ccy_ == "CNY" else ccy_
            ccy2_ = "CNH" if ccy2_ == "CNY" else ccy2_

            return trade_date_, ccy_, ccy2_, sell_buy_, rate_, valdate_, notional_, ccy_amt_, cparty_code_, cparty_name_, fundcode_, trade_type_

        def apply_func_2(df):

            # 반대거래 생성

            trade_date_ = df["deal_date".upper()]
            ccy_ = "KRW" if df["fx_deal_cls_code".upper()] == "1" else df["crcd".upper()]
            ccy2_ = df["crcd".upper()] if df["fx_deal_cls_code".upper()] == "1" else "KRW"

            sell_buy_ = -1 if df["fx_deal_cls_code".upper()] == "1" else 1
            rate_ = df["tr_exrt".upper()]
            valdate_ = df["stlm_date".upper()]

            notional_ = df["frcr_tr_amt".upper()] if df["fx_deal_cls_code".upper()] == "1" else df[
                "tr_wncr_unch_amt".upper()]
            ccy_amt_ = df["tr_wncr_unch_amt".upper()] if df["fx_deal_cls_code".upper()] == "1" else df[
                "frcr_tr_amt".upper()]
            cparty_code_ = "199" if df["seln_mgri_fncd".upper()].startswith("199") else df["seln_mgri_fncd".upper()]
            cparty_name_ = "199" if df["seln_mgri_fncd".upper()].startswith("199") else df["seln_mgri_fncd".upper()]

            fundcode_ = "199" if df["mgri_fncd".upper()].startswith("199") else df["mgri_fncd".upper()]
            trade_type_ = "f" if (
                    df["fx_deal_cls_code".upper()] == "4" or df["fx_deal_cls_code".upper()] == "5") else "s"

            ccy_ = "CNH" if ccy_ == "CNY" else ccy_
            ccy2_ = "CNH" if ccy_ == "CNY" else ccy2_

            return trade_date_, ccy_, ccy2_, sell_buy_, rate_, valdate_, notional_, ccy_amt_, cparty_code_, cparty_name_, fundcode_, trade_type_

        def currency_futures_settle_load(start_date, end_date):

            query = \
                f'''
            select fund_code
            from fic_fund_code
            where 1=1
            and dep_type=352
            '''
            df = read_sql(query, conn)
            dep_fund_code = tuple(df["fund_code".upper()])

            query = \
                f'''
            select bond_code, utl_raw.cast_to_raw(bond_name) as bond_name, bond_short_code
            from fic_bond_info
            where 1=1
            and asset_type=5
            '''
            name_code_match = read_sql(query, conn)
            name_code_match["BOND_NAME"] = name_code_match["BOND_NAME"].apply(lambda x: x.decode('euc-kr'))

            query = \
                f'''
            select distinct count(*)
            from TBFNEP001L00
            where 1=1
            and fncd in {dep_fund_code}
            and iscd in {tuple(name_code_match["bond_short_code".upper()])}
            and last_tr_date between '{start_date}' and '{end_date}'
            '''
            df = read_sql(query, conn)
            cnt = df.loc[0].values[0]

            if cnt > 0:

                query = \
                    f'''
                select *
                from TBFNEP001L00
                where 1=1
                and fncd in {dep_fund_code}
                and iscd in {tuple(name_code_match["bond_short_code".upper()])}
                and last_tr_date between '{start_date}' and '{end_date}'
                '''
                df_insert = read_sql(query, conn)

                df_insert["deal_seq"] = df_insert.index
                df_insert["tdate"] = df_insert["last_tr_date".upper()]
                df_insert["ccy"] = "KRW"
                df_insert["ccy2"] = df_insert["iscd".upper()].str.slice(1, 4).apply(lambda x: 'USD' if x == '175'
                else ('JPY' if x == '176'
                      else ('EUR' if x == '177'
                            else ('CNY' if x == '178' else None))))

                df_insert["sell_buy"] = df_insert["acdl_cls_code".upper()].apply(lambda x: 1 if x == '1' else -1)
                df_insert["valdate"] = df_insert["last_stlm_date".upper()]

                df_insert["notional"] = df_insert["acdl_stlm_qty".upper()] * df_insert["sell_buy"] #달러선물 만기일날 .. 오류 확인.
                df_insert["ref_rate"] = df_insert["acdl_prc".upper()]

                df_insert["ccy_amt"] = df_insert.apply(
                    lambda df: df["acdl_stlm_amt".upper()] if df["acdl_cls_code".upper()] == '1' else (-1) * df[
                        "acdl_stlm_amt".upper()], axis=1)
                df_insert["cparty_code"] = \
                    pd.merge(left=df_insert, right=name_code_match, left_on="ISCD", right_on="BOND_SHORT_CODE",
                             how="left")[
                        ["BOND_CODE"]]
                df_insert["cparty_name"] = \
                    pd.merge(left=df_insert, right=name_code_match, left_on="ISCD", right_on="BOND_SHORT_CODE",
                             how="left")[
                        ["BOND_NAME"]]
                df_insert["fund_code"] = df_insert["fncd".upper()]
                df_insert["asset_code"] = \
                    pd.merge(left=df_insert, right=name_code_match, left_on="ISCD", right_on="BOND_SHORT_CODE",
                             how="left")[
                        ["BOND_CODE"]]
                df_insert["trade_type"] = "s"
                df_insert["trade_source"] = 0

                for i, rows in df_insert[df_insert.columns[13:]].iterrows():
                    insert_data = tuple(rows)

                    # fic_ccy_trade insert
                    query = \
                        f'''
                    insert into fic_ccy_trade values {insert_data}
                    '''
                    execute(query)

        # 1. Delete 테이블
        # delete fic_ccy_trade
        query = \
            f'''
        delete 
        from fic_ccy_trade
        where 1=1
        and tdate = '{self.close_date}' 
        and (trade_source=0 or trade_source=7)
        '''
        execute(query)

        # delete fic_ccy_trade_id
        query = \
            f'''
        delete
        from fic_ccy_trade_id
        where 1=1
        and tdate = '{self.close_date}'
        '''
        execute(query)

        # 통화선물 만기 실물인수도 결제 반영 추가
        currency_futures_settle_load(start_date, end_date)

        # 1. 외부 거래 숫자 확인
        query = \
            f'''
        select distinct count(*)
        from tbfnxt001l00
        where 1=1
        and (fncd like '35%' or fncd like '199%')
        and deal_date between '{start_date}' and '{end_date}'
        '''
        df = read_sql(query, conn)
        cnt = df.loc[0].values[0]

        if cnt > 0:
            query = \
                f'''
            select distinct a.deal_date, a.fx_deal_no  
            from tbfnxt001l00 a                     
            left outer join TBFNIB001M00 c 
            on 1=1
            and c.risk_tr_cnrp_code=a.rcno 
            and c.tr_cnrp_name not like '%오류%'
            and c.tr_cnrp_name not like '%사용안함%' 
            where 1=1
            and (a.fncd like '351%' or a.fncd like '352%' or a.fncd like '199%') 
            and a.deal_date between '{start_date}' and '{end_date}'
            '''
            df_0 = read_sql(query, conn)

            for n, rows in tqdm(df_0.iterrows(), total=len(df_0)):

                trdate = rows["deal_date".upper()]
                fxdealcode = rows["fx_deal_no".upper()]

                query = \
                    f'''
                select a.* , c.risk_tr_cnrp_code, c.tr_cnrp_name
                from tbfnxt001l00 a
                left outer join TBFNIB001M00 /*거래상대방테이블*/c 
                    on 1=1
                    and c.risk_tr_cnrp_code=a.rcno 
                    and c.tr_cnrp_name not like '%오류%' 
                    and c.tr_cnrp_name not like '%사용안함%' 
                where 1=1
                and a.deal_date = '{trdate}'
                and a.fx_deal_no = '{fxdealcode}'
                '''
                df_1 = read_sql(query, conn)
                trade_date_, ccy_, ccy2_, sell_buy_, rate_, valdate_, notional_, ccy_amt_, cparty_code_, cparty_name_, fundcode_, trade_type_, trade_source_ = \
                    df_1.apply(apply_func_0, axis=1)[0]

                query = \
                    f'''
                select max(deal_seq)+1
                from fic_ccy_trade 
                where 1=1
                    and fund_code='{fundcode_}' 
                    and trade_source=0 
                    and ccy = '{ccy_}'
                    and ccy2 = '{ccy2_}'
                    and tdate <= '{trdate}'
                '''

                deal_seq_ = read_sql(query, conn).loc[0].values[0]

                # 자산코드 생성
                string_pool = string.ascii_uppercase
                assetcode_ = ""
                for i in range(0, 10):
                    string_pool += str(i)

                for i in range(16):
                    assetcode_ += random.choice(string_pool)

                insert_data = (
                    deal_seq_, trdate, ccy_, ccy2_, sell_buy_, valdate_, sell_buy_ * notional_, rate_,
                    sell_buy_ * ccy_amt_,
                    cparty_code_, cparty_name_, fundcode_, assetcode_, trade_type_, trade_source_)
                # null 값 빈값으로 변환
                insert_data = list(insert_data)
                for i, data in enumerate(insert_data):
                    insert_data[i] = '' if data is None else data
                insert_data = tuple(insert_data)

                # fic_ccy_trade insert
                query = \
                    f'''
                insert into fic_ccy_trade values {insert_data}
                '''
                execute(query)

                # fic_ccy_trade_id insert
                insert_data = (trdate, assetcode_, fxdealcode, fundcode_)
                query = \
                    f'''
                insert into fic_ccy_trade_id values {insert_data}
                '''
                execute(query)

                # cpary_name 업데이트(한글 업데이트 이슈)
                query = \
                    f'''
                update FIC_CCY_TRADE a
                set a.cparty_name = (
                    select b.TR_CNRP_NAME 
                    from TBFNIB001M00 b
                    where 1=1
                    and b.RISK_TR_CNRP_CODE = a.cparty_code
                )
                where 1=1
                and a.tdate = '{self.close_date}'
                '''
                execute(query)

        # 2. 내부간거래 숫자 확인

        query = \
            f'''
        select distinct count(*) 
        from tbfnxt002l00 
        where 1=1
        and deal_date between '{start_date}' and '{end_date}'
        '''
        df = read_sql(query, conn)
        cnt = df.loc[0].values[0]

        if cnt > 0:

            query = \
                f'''
            select distinct a.deal_date, a.fx_deal_no  
            from tbfnxt002l00 a                     
            where 1=1
            and a.deal_date between '{start_date}' and '{end_date}'
            '''
            df_0 = read_sql(query, conn)

            for n, rows in tqdm(df_0.iterrows(), total=len(df_0)):

                trdate = rows["deal_date".upper()]
                fxdealcode = rows["fx_deal_no".upper()]

                query = \
                    f'''
                select a.* 
                from tbfnxt002l00 a
                where 1=1
                and a.deal_date = '{trdate}'
                and a.fx_deal_no = '{fxdealcode}'
                '''
                df_1 = read_sql(query, conn)
                trade_date_, ccy_, ccy2_, sell_buy_, rate_, valdate_, notional_, ccy_amt_, cparty_code_, cparty_name_, fundcode_, trade_type_ = \
                    df_1.apply(apply_func_1, axis=1)[0]

                query = \
                    f'''
                select max(deal_seq)+1
                from fic_ccy_trade 
                where 1=1
                    and fund_code='{fundcode_}' 
                    and trade_source=0 
                    and ccy = '{ccy_}'
                    and ccy2 = '{ccy2_}'
                    and tdate <= '{trdate}'
                '''

                deal_seq_ = read_sql(query, conn).loc[0].values[0]

                # 자산코드 생성
                string_pool = string.ascii_uppercase
                assetcode_ = ""
                for i in range(0, 10):
                    string_pool += str(i)

                for i in range(16):
                    assetcode_ += random.choice(string_pool)

                insert_data = (
                    deal_seq_, trdate, ccy_, ccy2_, sell_buy_, valdate_, sell_buy_ * notional_, rate_,
                    sell_buy_ * ccy_amt_,
                    cparty_code_, cparty_name_, fundcode_, assetcode_, trade_type_, 0)
                # null 값 빈값으로 변환
                insert_data = list(insert_data)
                for i, data in enumerate(insert_data):
                    insert_data[i] = '' if data is None else data
                insert_data = tuple(insert_data)

                # fic_ccy_trade insert
                query = \
                    f'''
                insert into fic_ccy_trade values {insert_data}
                '''
                execute(query)

                # fic_ccy_trade_id insert
                insert_data = (trdate, assetcode_, fxdealcode, fundcode_)
                query = \
                    f'''
                insert into fic_ccy_trade_id values {insert_data}
                '''
                execute(query)

                # 반대거래 생성
                query = \
                    f'''
                select a.* 
                from tbfnxt002l00 a
                where 1=1
                and a.deal_date = '{trdate}'
                and a.fx_deal_no = '{fxdealcode}'
                '''
                df_1 = read_sql(query, conn)
                trade_date_, ccy_, ccy2_, sell_buy_, rate_, valdate_, notional_, ccy_amt_, fundcode_, fundcode_, cparty_name_, trade_type_ = \
                    df_1.apply(apply_func_2, axis=1)[0]

                query = \
                    f'''
                select max(deal_seq)+1
                from fic_ccy_trade 
                where 1=1
                    and fund_code='{fundcode_}' 
                    and trade_source=0 
                    and ccy = '{ccy_}'
                    and ccy2 = '{ccy2_}'
                    and tdate <= '{trdate}'
                '''

                deal_seq_ = read_sql(query, conn).loc[0].values[0]

                # 자산코드 생성
                string_pool = string.ascii_uppercase
                assetcode_ = ""
                for i in range(0, 10):
                    string_pool += str(i)

                for i in range(16):
                    assetcode_ += random.choice(string_pool)

                insert_data = (
                    deal_seq_, trdate, ccy_, ccy2_, sell_buy_, valdate_, sell_buy_ * notional_, rate_,
                    sell_buy_ * ccy_amt_,
                    cparty_code_, cparty_name_, fundcode_, assetcode_, trade_type_, 0)
                # null 값 빈값으로 변환
                insert_data = list(insert_data)
                for i, data in enumerate(insert_data):
                    insert_data[i] = '' if data is None else data
                insert_data = tuple(insert_data)

                # fic_ccy_trade insert
                query = \
                    f'''
                insert into fic_ccy_trade values {insert_data}
                '''
                execute(query)

                # fic_ccy_trade_id insert
                insert_data = (trdate, assetcode_, fxdealcode, fundcode_)
                query = \
                    f'''
                insert into fic_ccy_trade_id values {insert_data}
                '''
                execute(query)

                # cpary_name 업데이트(한글 업데이트 이슈)
                query = \
                    f'''
                update FIC_CCY_TRADE a
                set a.cparty_name = (
                    select b.bond_name 
                    from fic_bond_info b
                    where 1=1
                    and b.bond_code = a.cparty_code
                )
                where 1=1
                and cparty_code in (select bond_code from fic_bond_info where mty_date > '{self.close_date}')
                and a.tdate = '{self.close_date}'
                '''
                execute(query)