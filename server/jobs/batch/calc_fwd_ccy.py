import time

from server.db.query_pkg.fic_close_read import FicCloseRead
from server.db.ficc_sql import read_sql, execute
from server.lib.curve_config import ccy_dcf_curve
import server
from server.jobs.batch.task import Task


class CalcFwdCcy(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def ccy_fwd_eval(self, t_date):

        # 1. delete
        query = f'''
        delete from fic_ccy_value where tdate = '{t_date}'
        '''
        execute(query)

        # 2. ccy 상품 종류 초기화
        query = f'''
        select distinct ccy, ccy2, fund_code as fundcode from fic_ccy_trade
        '''
        df_ccy_info = read_sql(query, server.conn)
        df_ccy_info.columns = list(map(lambda x: x.lower(), df_ccy_info.columns))  # 칼럼명 소문자 변환
        df_ccy_info = df_ccy_info.sort_values(["ccy", "ccy2", "fundcode"])

        # 3. ccy_book 평가
        for _, rows in df_ccy_info.iterrows():

            df_ccy_fwd_deal = FicCloseRead.ccy_fwd_deal(t_date, rows["ccy"], rows["ccy2"], rows["fundcode"])
            evalsum = 0
            for _, rows_1 in df_ccy_fwd_deal.iterrows():
                if ccy_dcf_curve.get(rows['ccy2']) != None:
                    dcf_ccy1 = server.api.get_curve("KRW_SWAP_CD3M", t_date).get_dcf(rows_1["enddate"])
                    dcf_ccy2 = server.api.get_curve(ccy_dcf_curve[rows['ccy2']], t_date).get_dcf(rows_1["enddate"])  # FX SWAP 커브 SPREAD로 통일.

                    notional = rows_1["sellbuy"] * abs(rows_1["ccy2amt"])

                    ccy_amt = -rows_1["sellbuy"] * abs(rows_1["ccy1amt"])
                    ccy_amt_pv = ccy_amt * dcf_ccy1
                    ccy2_amt_pv = notional * dcf_ccy2

                    evalsum += rows_1["sellbuy"] * (rows_1["basic"] * abs(rows_1["ccy2amt"]) * dcf_ccy2 - abs(rows_1["ccy1amt"])*dcf_ccy1)

                    query = f'''
                    insert into fic_ccy_value
                    values('{t_date}', '{rows["fundcode"]}', '{rows["ccy"]}', '{rows["ccy2"]}', 
                            {rows_1["sellbuy"]}, '{rows_1["enddate"].strftime("%Y%m%d")}', {notional}, {rows_1["refrate"]}, 
                            {ccy_amt}, {ccy_amt_pv}, {ccy2_amt_pv}, '{rows_1["asset_code"]}'
                            )
                    '''
                else:
                    print(f"{rows['ccy2']} 에 해당하는 할인 커브가 정의되지 않았습니다.")

                execute(query)

            # 5. insert - 상품별 평가금
            if len(df_ccy_fwd_deal) > 0 and evalsum != 0:
                query = f'''
                update fic_ccy_book set fwd_eval_pl={evalsum}
                where tdate='{t_date}'
                and base_ccy='{rows["ccy"]}' and ccy='{rows["ccy2"]}' and fund_code='{rows["fundcode"]}'
                '''
                execute(query)

    def run(self, **kwargs):

        super().run()
        try:
            # # 1. set_curve , 불필요 20240322 sjh
            # server.api.batch.set_curves(self.close_date)

            # 2. ccy_evaluate
            self.ccy_fwd_eval(self.close_date)

        except Exception as e:

            self.fail(e)

        self.success()
