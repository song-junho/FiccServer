import pandas as pd
from server.db.query_pkg.fic_numeric_pack import FicNumericPack
import server
from server.db.ficc_sql import read_sql, execute

__all__ = ["FicCloseMisc"]


class FicCloseMisc:

    def bond_acc(self, bondcode, valdate) -> int:

        query = f'''
        select payend, bond_ccy from fic_bond_info where bond_code = '{bondcode}'
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df_bond_info = df.copy()

        unitint = 0
        if len(df_bond_info) > 0:

            ccy = df_bond_info["bond_ccy"].values[0]
            payend = df_bond_info["payend"].values[0]

            query = \
            f'''
                select mult_margin*fixing_rate+add_margin,
                       to_date(start_date, 'YYYY-MM-DD'), 
                       to_date(end_date, 'YYYY-MM-DD'), 
                       day_cnt_basis
                from fic_bond_cpn 
                where 1=1
                and bond_code='{bondcode}' 
                and start_date<='{valdate}' 
                and pay_date>'{valdate}'
                '''
            df = read_sql(query, server.conn)
            df.columns = ["calrate", "calstartdate", "calenddate", "dcb"]

            if len(df) > 0:

                calrate = df["calrate"].values[0]
                calstartdate = df["calstartdate"].values[0]
                calenddate = df["calenddate"].values[0]
                dcb = df["dcb"].values[0]

                if ccy == "KRW":
                    unitint = FicNumericPack().getcvg(calstartdate, calenddate, dcb) * calrate * (
                                pd.to_datetime(valdate) - calstartdate) / (calenddate - calstartdate)
                else:
                    unitint = FicNumericPack().getcvg(calstartdate, pd.to_datetime(valdate).strftime("%Y-%m-%d"), dcb)*calrate

            # 후급일경우 추가 / 해당 함수 전체적으로 선급일경우 후급일 경우로 구분하여 가독성 늘리기.! 지금은 급하니 먼저 후급일경우만 추가
            if payend == 0 and bondcode != "KR6CYM231915":

                query=\
                f'''
                select mult_margin*fixing_rate+add_margin as calrate, 
                       numeric_pack.fdate10(start_date) as calstartdate, 
                       numeric_pack.fdate10(end_date) as calenddate, 
                       day_cnt_basis as dcb
                from fic_bond_cpn
                '''
                df = read_sql(query, server.conn)
                df.columns = ["calrate", "calstartdate", "calenddate", "dcb"]

                calrate = df["calrate"].values[0]
                calstartdate = df["calstartdate"].values[0]
                calenddate = df["calenddate"].values[0]
                dcb = df["dcb"].values[0]

                if ccy == "KRW":
                    unitint = FicNumericPack().getcvg(calstartdate, calenddate, dcb) * calrate * (
                                calenddate - pd.to_datetime(valdate)) / (calenddate - calstartdate)
                else:
                    unitint = FicNumericPack().getcvg(calenddate, pd.to_datetime(valdate), dcb)*calrate
        else:
            unitint = 0

        return unitint

    @staticmethod
    def ccy_kap_eval(ptdate, passetcode):

        query = f'''select count(*) as cnt from otc_pl where tdate='{ptdate}' and asset_code='{passetcode}' '''
        cnt = read_sql(query, server.conn)["CNT"].values[0]
        if cnt > 0:
            query = f'''select distinct nvl(value_amt,0) as valamt 
                        from otc_pl 
                        where 1=1
                        and tdate='{ptdate}' 
                        and asset_code='{passetcode}' '''

            valamt = read_sql(query, server.conn)["VALAMT"].values[0]
            return valamt
        else:
            return 0
