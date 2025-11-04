import pandas as pd
import server
from server.db.ficc_sql import read_sql

__all__ = ["FicCloseRead"]


class FicCloseRead:


    @staticmethod
    def ccy_swap(p_value_date, p_dep_type, p_fund_code, p_asset_code, p_swap_type) -> pd.DataFrame:

        if p_swap_type == 6:
            query = f''' 
                    select 
                    x.asset_code as assetcode, x.fund_code as fundcode, x.ccy, x.pay_rec as payrec, x.notional, x.mty_date ,
                    z.tenor_name as swaptenor, y.mult_margin as flag, y.add_margin as kcms
                
                    from FIC_SWAP_TRADE x
                    left outer join fic_swap_schedule y on x.asset_code=y.asset_code and y.period_seq=1
                    left outer join mmkt_curve_member z on y.rate_id=z.rate_id
                    where 
                        (x.trade_status = 1 or (x.trade_status = 0 and x.trade_end_date > '{p_value_date}')) and 
                        x.mty_date > '{p_value_date}' and 
                        x.trade_date <= '{p_value_date}' and                   
                        x.fund_code in 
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
                        x.fund_code = (case '{p_fund_code}' when 'ALL' then x.fund_code else '{p_fund_code}' end) and
                        x.asset_code = (case '{p_asset_code}' when 'ALL' then x.asset_code else  '{p_asset_code}' end) and
                        x.trade_type = {p_swap_type} 
                    order by x.fund_code asc, x.trade_date asc, x.asset_code DESC
                    '''

        else:
            query = f''' 
                    select 
                    x.asset_code as assetcode, x.fund_code as fundcode, x.ccy, x.ccy2, x.pay_rec as payrec, nvl(abs(y.long_short),0) as callflag,
                    x.notional as notional, x.ref_rate as ref_rate, x.mty_date
                    
                    from FIC_SWAP_TRADE x 
                    left outer join fic_swt_info y on x.asset_code=y.asset_code
                    where                 
                        (x.trade_status = 1 or ( x.trade_status = 0 and x.trade_end_date > '{p_value_date}')) and 
                        x.mty_date > '{p_value_date}' and 
                        x.trade_date <= '{p_value_date}' and
                        x.fund_code in 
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
                        x.fund_code = (case '{p_fund_code}' when 'ALL' then x.fund_code else '{p_fund_code}' end) and
                        x.asset_code = (case '{p_asset_code}' when 'ALL' then x.asset_code else  '{p_asset_code}' end) and
                        x.trade_type = {p_swap_type} 
                    order by x.fund_code asc, x.asset_code DESC
                    '''

        df = read_sql(query, server.conn)

        return df

    @staticmethod
    def get_alternative_frn_info() -> pd.DataFrame:

        query=\
        f'''
        SELECT A.*, B.ISSUE_DATE, B.MTY_DATE, B.BOND_SECTOR, B.CPN_FREQ, B.CPN_TYPE, 
            B.CPN_PAYMENT_TYPE, B.CPN_RATE, B.MULT_MARGIN, B.ADD_MARGIN,
            B.DAY_CNT_BASIS, B.ROLL_CONV, B.ADJUSTED, B.END_ROLL_CONV, B.END_ADJUST, 
            B.RESET_LAG, B.LONGPERIOD, B.FROMEND, B.EOM, B.PAYEND, B.ODD_INT_DCB
        FROM FIC_ALTERNATIVE_FRN_INFO A
        LEFT JOIN
        FIC_BOND_INFO B ON A.BOND_CODE = B.BOND_CODE
        '''

        df = read_sql(query, server.conn)

        return df

    @staticmethod
    def get_alternative_frn_initial_pay_info() -> pd.DataFrame:

        query=\
        f'''
        SELECT A.BOND_CODE, A.PAY_DATE, B.MULT_MARGIN, B.ADD_MARGIN
        FROM (     
        SELECT BOND_CODE, MIN(PAY_DATE) AS PAY_DATE
        FROM FIC_BOND_CPN
        WHERE BOND_CODE IN (SELECT BOND_CODE FROM FIC_ALTERNATIVE_FRN_INFO 
                            WHERE BOND_CODE = (CASE 'ALL' WHEN 'ALL' THEN BOND_CODE ELSE 'ALL' END))
        GROUP BY BOND_CODE) A 
        LEFT OUTER JOIN
        (
        SELECT BOND_CODE, PAY_DATE, MULT_MARGIN, ADD_MARGIN
        FROM FIC_BOND_CPN
        WHERE BOND_CODE IN (SELECT BOND_CODE FROM FIC_ALTERNATIVE_FRN_INFO 
                            WHERE BOND_CODE = (CASE 'ALL' WHEN 'ALL' THEN BOND_CODE ELSE 'ALL' END))) B 
                            ON A.BOND_CODE = B.BOND_CODE
                                AND A.PAY_DATE = B.PAY_DATE
        '''
        df = read_sql(query, server.conn)

        return df

    @staticmethod
    def ccy_fwd_deal(ptdate, pccy, pccy2, pfundcode):

        query = f'''
        select 
            to_date(x.valdate, 'YYYY-MM-DD') as enddate, 
            x.sell_buy as sellbuy, 
            x.ccy_amt as ccy1amt, 
            x.notional as ccy2amt,
            x.ref_rate as refrate, 
            y.basic as basic, 
            to_date(x.tdate, 'YYYY-MM-DD') as tradedate, 
            x.cparty_name as cparty_name,
            X.ASSET_CODE AS ASSET_CODE
        from  
            fic_ccy_trade x 
            left outer join mmkt_ccy_basic y 
                on x.ccy=y.ccy and x.ccy2=y.ccy2 
        where 
            x.tdate<='{ptdate}' 
            and x.valdate> '{ptdate}' 
            and x.ccy='{pccy}' 
            and x.ccy2='{pccy2}' 
            and x.fund_code='{pfundcode}' 
            and x.trade_type='f' 
            and y.tdate='{ptdate}'   
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        return df

    @staticmethod
    def ccy_new_swap(pvaldate, pfundcode, passetcode, pswaptype):

        query = f'''
        select x.asset_name as assetname, x.asset_code as assetcode, x.fund_code as fundcode, x.ccy, x.ccy2, 
        x.pay_rec as payrec, nvl(abs(y.long_short),0) as callflag , z.pay_date,
        x.mty_date,x.deal_tenornm,x.notional as notional,x.trade_date,x.eff_date,x.fixed_rate, x.trade_type
        from fic_swap_trade x 
        left outer join fic_swt_info y 
            on x.asset_code=y.asset_code
        left outer join fic_swap_schedule z 
            on x.asset_code=z.asset_code
        where 1=1
        and (x.trade_status=1 or (x.trade_status=0 and x.trade_end_date>'{pvaldate}')) 
        and x.mty_date>'{pvaldate}' 
        and x.trade_date<='{pvaldate}' 
        and x.trade_type='{pswaptype}' 
        and (case '{pfundcode}' when 'ALL' then '{pfundcode}' else x.fund_code end)='{pfundcode}' 
        and z.pay_date is null 
        and (case '{passetcode}' when 'ALL' then '{passetcode}' else x.asset_code end)='{passetcode}' 
        order by x.fund_code asc, x.asset_code asc
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        return df
