import server
from server.lib import market_data
from server.jobs.batch.task import Task
from server.db.query_pkg.test_sw import TEST_SW
import pandas as pd
from server.db.query_pkg.fic_close_write import FicCloseWrite
from server.db.ficc_sql import read_sql
from server.lib.sub_module import easily_used
from server.db.ficc_sql import execute
class CalcMktRateExp(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

        # mmkt_rate 초기화
        self.df_mmkt_rate = pd.DataFrame()
        self.df_mmkt_rate_exp = pd.DataFrame()

    def set_market_rate(self):

        query = f'''
                    select max(tdate) as latest_date from MMKT_RATE_EXP
                    '''

        latest_date = int(read_sql(query, server.conn).values[0][0])

        query = f'''
                    select * from MMKT_RATE_EXP
                    where 1=1
                    and tdate >= '{latest_date}'
                    and rate_type = 'BOND'
                    '''

        self.df_mmkt_rate_exp = read_sql(query, server.conn)
        self.df_mmkt_rate_exp.columns = list(map(lambda x: x.lower(), self.df_mmkt_rate_exp.columns))  # 칼럼명 소문자 변환

    def update_mmkt_rate_exp(self, build_curve_id, rate_type):

        # 1. 생성
        if rate_type == "IRS":
            df_update_data = market_data.irs_3m_cal(self.close_date, build_curve_id)
        elif rate_type == "BOND":
            df_update_data = market_data.bond_3m_cal(self.close_date, build_curve_id)
        else:
            raise '지정 되지 않은 rate_type: {}'.format(rate_type)

        # 2. 삽입
        for insert_data in df_update_data.values:
            FicCloseWrite.write_mmkt_rate_exp(tuple(insert_data))

    def genarate_dateline(self,tdate):
        date_cls = easily_used.get_date_cls("KRW")
        time_line = []
        date_cls = easily_used.get_date_cls("KRW")
        eff_date = date_cls.day_add(pd.to_datetime(tdate), 1).strftime('%Y%m%d')
        eff_date = pd.to_datetime(eff_date)

        for month in range(3, 30 * 12 + 1, 3):
            year = month / 12
            if year <= 5:
                time_line.append(date_cls.month_add(eff_date, month, 0).strftime('%Y%m%d'))
            elif year <= 10 and month % 6 == 0:
                time_line.append(date_cls.month_add(eff_date, month, 0).strftime('%Y%m%d'))
            elif year > 10 and month % 12 == 0:
                time_line.append(date_cls.month_add(eff_date, month, 0).strftime('%Y%m%d'))
        return time_line

    def gen_spread_bm(self, tdate):
        curve = server.api.curves.get_curve('KRW_SWAP_CD3M', tdate)

        for i in self.genarate_dateline(tdate):
            rate = curve.get_par_swap(tdate, i, 3)
            mty_len = (pd.to_datetime(i) - pd.to_datetime(tdate)).days
            idate = tuple([tdate, 'KRWQ3L', mty_len, '', '', rate])
            execute(f'insert into fic_spread_benchmarks values {idate}')

    def run(self, **kwargs):

        super().run()
        try:

            # 0. curve_id list 생성
            self.set_market_rate()
            list_curve_id = sorted(self.df_mmkt_rate_exp["curve_id"].unique())

            # 1. 삭제
            TEST_SW().mmkt_exp_pv01_delete(self.close_date, self.close_date)

            # 2. IRS 데이터 생성
            self.update_mmkt_rate_exp("KRW_SWAP_CD3M", "IRS")
            self.update_mmkt_rate_exp("USD_SWAP_SOFR", "IRS")

            # 3. BOND 데이터 생성
            for curve_id in list_curve_id:
                self.update_mmkt_rate_exp(curve_id, "BOND")

            #fic_spread_benchmarks
            self.gen_spread_bm(self.close_date)
        except Exception as e:

            self.fail(e)

        self.success()

