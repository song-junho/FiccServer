from server.lib import market_data

from server.jobs.batch.task import Task
from server.db.ficc_sql import execute

class CalcPv01(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def get_data(self, build_curve_id):

        df_res = market_data.irs_pv01_cal(self.close_date, build_curve_id)

        return df_res

    def delete_data(self, tdate):
        query = f'''
        delete from MMKT_RATE_PV01
        where tdate = '{tdate}'
        '''
        execute(query)

    def insert_data(self, table_nm, insert_data):
        query = f'''
        insert into {table_nm} values {insert_data}
        '''
        execute(query)

    def set_data(self, build_curve_id):

        df_update = self.get_data(build_curve_id)
        for insert_data in df_update.values:
            self.insert_data("MMKT_RATE_PV01", tuple(insert_data))

    def run(self, **kwargs):

        super().run()
        try:
            # IRS PV01(Duration) 생성
            self.delete_data(self.close_date)
            self.set_data("KRW_SWAP_CD3M")
            self.set_data("USD_SWAP_SOFR")
            self.set_data("EUR_SWAP_ESTR")

        except Exception as e:

            self.fail(e)

        self.success()
