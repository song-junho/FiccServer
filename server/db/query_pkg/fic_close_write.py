import pandas as pd
from server.db.query_pkg.fic_numeric_pack import *
import server
from server.db.ficc_sql import read_sql, execute

__all__ = ["FicCloseWrite"]

class FicCloseWrite:

    def tb_rate_fix(self, start_date, end_date, ccy='.', rate_id='.'):

        def apply_fixing_rate(df):

            query = \
                f'''
            select mid 
            from mmkt_rate 
            where 
                tdate= '{df["FIXING_DATE"]}' and 
                rate_id= '{df["RATE_ID"]}'
            '''
            df_res = read_sql(query, server.conn)

            if len(df) > 0:
                fixing_rate = df_res["MID"].values[0]
            else:
                fixing_rate = df["FIXING_RATE"].values[0]

            return fixing_rate

        def apply_pay_amt(df):

            query = \
                f'''
                select mid 
                from mmkt_rate 
                where 
                    tdate= '{df["FIXING_DATE"]}' and 
                    rate_id= '{df["RATE_ID"]}'
                '''
            df_res = read_sql(query, server.conn)

            if len(df) > 0:
                fixing_rate = df_res["MID"].values[0]
            else:
                fixing_rate = df["FIXING_RATE"]

            pay_amt =\
            FicNumericPack().ccy_amt_cal(df["CCY"], df["NOTIONAL"], FicNumericPack().dblmin(
                FicNumericPack().dblmax(
                    df["MULT_MARGIN"] * fixing_rate + df["ADD_MARGIN"], df["LOCAL_FLOOR"]
                ), df["LOCAL_CAP"]
            ) * FicNumericPack().getcvg(
                pd.to_datetime(df["START_DATE"]),
                pd.to_datetime(df["END_DATE"]),
                df["DAY_CNT_BASIS"]
            )
                                             )

            return pay_amt

        def apply_update_fic_swap_schedule(df):

            query=\
            f'''
            update FIC_SWAP_SCHEDULE x
            set 
            x.fixing_rate = '{df["FIXING_RATE"]}',
            x.pay_amt = '{df["PAY_AMT"]}'
            where
            (asset_code, fixing_date, rate_id) in
            (
                select x.asset_code, x.fixing_date, x.rate_id
                from FIC_SWAP_SCHEDULE x
                left outer join mmkt_rate y on x.rate_id=y.rate_id and y.tdate=x.fixing_date
                where
                    x.rate_id <> 'FIXED' and
                    x.fixing_date <= {end_date} and
                    x.fixing_date >= {start_date} and
                    REGEXP_LIKE(x.ccy, '{ccy}') and
                    REGEXP_LIKE(x.rate_id, '{rate_id}') and
                    x.asset_code = '{df["ASSET_CODE"]}' and
                    x.fixing_date = '{df["FIXING_DATE"]}' and
                    x.pay_rec = '{df["PAY_REC"]}' and
                    x.period_seq = '{df["PERIOD_SEQ"]}'
                    )
            '''
            execute(query)

        query = \
        f'''
        select *
        from FIC_SWAP_SCHEDULE x
        where 1=1
        and
        (asset_code, fixing_date, rate_id) in
        (
            select x.asset_code, x.fixing_date, x.rate_id
            from FIC_SWAP_SCHEDULE x
            left outer join mmkt_rate y on x.rate_id=y.rate_id and y.tdate=x.fixing_date
            where
                x.rate_id <> 'FIXED' and
                x.fixing_date <= '{end_date}' and
                x.fixing_date >= '{start_date}' and
                x.fixing_rate <> nvl(y.mid,0) and
                REGEXP_LIKE(x.ccy, '{ccy}') and
                REGEXP_LIKE(x.rate_id, '{rate_id}')
        )
        '''
        df = read_sql(query, server.conn)

        df_update = df.copy()
        if len(df_update) == 0:
            return 0
        else:
            df_update["FIXING_RATE"] = df.apply(apply_fixing_rate, axis=1)
            df_update["PAY_AMT"] = df.apply(apply_pay_amt, axis=1)
            df_update.apply(apply_update_fic_swap_schedule, axis=1)

    def payment_cal(self, p_value_date):

        def apply_pay_amt(df):

            pay_amt =\
            FicNumericPack().ccy_amt_cal(df["CCY"], df["NOTIONAL"], FicNumericPack().dblmin(
                FicNumericPack().dblmax(
                    df["MULT_MARGIN"] * df["FIXING_RATE"] + df["ADD_MARGIN"], df["LOCAL_FLOOR"]
                ), df["LOCAL_CAP"]
            ) * FicNumericPack().getcvg(
                pd.to_datetime(df["START_DATE"]),
                pd.to_datetime(df["END_DATE"]),
                df["DAY_CNT_BASIS"]
            )
                                             )

            return pay_amt


        def apply_update_fic_swap_schedule(df):

            query=\
            f'''
            update FIC_SWAP_SCHEDULE x
            set 
            x.pay_amt = '{df["PAY_AMT"]}'
            where
            (
                (
                fixing_date<='{p_value_date}' and 
                pay_amt=0 and 
                rate_id<>'FIXED'
                ) or
                (
                pay_amt=0 and 
                rate_id='FIXED'
                )
            ) and
            asset_code = '{df["ASSET_CODE"]}' and
            fixing_date = '{df["FIXING_DATE"]}' and
            pay_rec = '{df["PAY_REC"]}' and
            period_seq = '{df["PERIOD_SEQ"]}'
            '''
            execute(query)



        query = \
        f'''
        select *
        from FIC_SWAP_SCHEDULE
        where
        (
            (
            fixing_date<='{p_value_date}' and 
            pay_amt=0 and 
            rate_id<>'FIXED'
            ) or
            (
            pay_amt=0 and 
            rate_id='FIXED'
            )
        )
        '''
        df = read_sql(query, server.conn)

        df_update = df.copy()

        df_update["PAY_AMT"] = df.apply(apply_pay_amt, axis=1)
        df_update.apply(apply_update_fic_swap_schedule,  axis=1)

    @staticmethod
    def ccy_risk_delete(close_date, p_dep_type, p_fund_code, p_asset_code, p_trade_type, p_value_flag, p_risk_flag):

        if p_value_flag == 1:
            query = f'''delete from FIC_SWAP_VALUE
                        where
                            tdate = '{close_date}' and
                            fund_code in (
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
                            asset_code in
                            (
                                select asset_code
                                from FIC_SWAP_TRADE
                                where
                                    trade_type = (
                                        case {p_trade_type} 
                                        when -1 then trade_type 
                                        else {p_trade_type} end
                                        )
                            ) and
                            fund_code = (
                                case '{p_fund_code}' 
                                when 'ALL' then fund_code 
                                else '{p_fund_code}' end
                            ) and 
                            asset_code = (
                                case '{p_asset_code}' 
                                when 'ALL' then asset_code 
                                else '{p_asset_code}' end
                            )
                    '''
            execute(query)

    def ccy_bondcpn_load(self, insert_data):

        query=\
        f'''
         select count(*) as cnt from fic_bond_info where bond_code='{insert_data["bond_code"]}'
        '''
        df = read_sql(query, server.conn)
        cnt = df["CNT"].values[0]

        if cnt > 0:
            query=\
            f'''
            select bond_name
            from fic_bond_info 
            where 1=1
            and bond_code = '{insert_data["bond_code"]}'
            '''
            df = read_sql(query, server.conn)
            insert_data["bond_name"] = df["BOND_NAME"].values[0]

        else:
            insert_data["bond_name"] = 'UNKNOWN'

        query = \
        f'''
        insert into FIC_BOND_CPN
        values('{insert_data["bond_code"]}', '{insert_data["bond_name"]}', {insert_data["seq"]}, '{insert_data["rate_id"]}', '{insert_data["fix_date"]}', '{insert_data["start_date"]}', '{insert_data["end_date"]}', '{insert_data["pay_date"]}', {insert_data["dcb"]}, {insert_data["mult"]}, {insert_data["add"]}, {insert_data["rate"]})
        '''
        execute(query)

        # cpary_name 업데이트(한글 업데이트 이슈)
        query = \
        f'''
        update FIC_BOND_CPN a
        set a.bond_name = (
            select b.bond_name 
            from fic_bond_info b
            where 1=1
            and b.bond_code = a.bond_code
            and b.bond_code = '{insert_data["bond_code"]}'
            )
        where 1=1
        and a.bond_code = '{insert_data["bond_code"]}'
        '''
        execute(query)

    def update_coupon_rate(self, bond_code, first_rate, period_seq):

        query=\
        f'''
        UPDATE FIC_BOND_CPN
        SET FIXING_RATE = {first_rate}
        WHERE 1=1
        AND BOND_CODE = '{bond_code}'
        AND PERIOD_SEQ = {period_seq}
        '''

        execute(query)

    @ staticmethod
    def ccy_swap_eval(pvaldate, pfundcode, passetcode, pccy, pccy2, payrec, plegnm, pmodelnm, pnotionalpv, plegpv, paccint, pwrite):

        if pwrite == 1:
            query=\
            f'''
            insert into FIC_SWAP_VALUE
            VALUES ({pvaldate}, '{pfundcode}', '{passetcode}', '{pccy}', '{pccy2}', '{plegnm}', {payrec}, '{pmodelnm}', {pnotionalpv}, {plegpv}, {paccint})
            '''
            execute(query)

    @ staticmethod
    def ccy_swap_update(pstartdate, penddate):

        # 1. swap 평가 업데이트
        query = f'''
            select x.tdate as edate, x.asset_code as assetcode, nvl(sum(z.basic*(x.ntl_pv+x.leg_pv+x.acc_int)),0) as swapvalue
            from fic_swap_value x 
            left outer join fic_swap_book y on x.tdate=y.tdate and x.asset_code=y.asset_code
            left outer join mmkt_ccy_basic z on x.tdate=z.tdate and y.ccy=z.ccy and x.ccy=z.ccy2
            where x.tdate>='{pstartdate}' and x.tdate<='{penddate}' 
            group by x.tdate, x.asset_code order by x.tdate asc
            '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        for _, rows in df.iterrows():

            query = f'''
            update fic_swap_book 
            set eval_amt={rows["swapvalue"]}
            where tdate='{rows["edate"]}' and asset_code='{rows["assetcode"]}'
            '''
            execute(query)

        # 2. swap 리스크 업데이트
        query = f'''
            select x.tdate as edate, x.asset_code as assetcode, nvl(sum(z.basic*x.risk_val), 0) as riskval from fic_swap_risk x        
            left outer join fic_swap_book y on x.tdate=y.tdate and x.asset_code=y.asset_code
            left outer join mmkt_ccy_basic z on x.tdate=z.tdate and y.ccy=z.ccy and x.ccy=z.ccy2        
            where x.tdate>='{pstartdate}' and x.tdate<='{penddate}' and x.risk_nm='DELTA' and x.bucket_nm='PARALLEL' and x.shift_level=0 and x.leg_nm not like 'CALL_EX%'        
            group by x.tdate, x.asset_code order by x.tdate asc  
            '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        for _, rows in df.iterrows():
            query = f'''
                    update fic_swap_book 
                    set pvbp={rows["riskval"]}
                    where tdate='{rows["edate"]}' and asset_code='{rows["assetcode"]}'
                    '''
            execute(query)

    @staticmethod
    def write_mmkt_rate_exp(insert_data):

        query = f'''
        insert into
        MMKT_RATE_EXP
        values {insert_data}
        '''
        execute(query)

    @staticmethod
    def swap_schedule_load(passetcode, pfundcode, ppayrec, pperiodseq, pccy, pnotional, prateid, pfixingdate, pstartdate, penddate, ppaydate, pdaycnt, prate, paddmargin):

        query = f'''
            insert into fic_swap_schedule values (
            '{passetcode}', '{pfundcode}', {ppayrec}, {pperiodseq}, 'KRW', {pnotional}, 
            '{prateid}', '{pfixingdate}', '{pstartdate}', '{penddate}', '{ppaydate}', {pdaycnt}, 
             1, 1, {paddmargin}, {prate}, -1000, 1000, 0, 
             'interim', null, null, null, null, null, null, null, null)
            '''
        execute(query)

