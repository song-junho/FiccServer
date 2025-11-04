from server.lib.market_data import *
from server.jobs.batch.task import Task
from server.db.ficc_sql import read_sql, execute


class CalcBizOneCashFlow(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

        self.list_progress_type = [
            "KRW_OTC"
            , "FOREIGN_OTC"
            , "FX"
            , "FOREIGN_SWAP"
            , "FOREIGN_BOND"
            , "KRW_BOND"
            , "FOREIGN_DEPOSIT"
            , "FOREIGN_CASH_DEPOSIT"
            , "FOREIGN_NON_FINANCIAL_RP"
            , "KRW_DEPOSIT"
            , "FOREIGN_FINANCIAL_RP"
            , "STOCK"
            , "FUT"
        ]

    def del_cash_flow(self):

        query = f'''
         DELETE FROM TEST_CASH_FLOW
         WHERE VALDATE = '{self.close_date}'
        '''
        execute(query)

    def close_cash_flow(self):

        for progress_type in self.list_progress_type:
            TB_ASSEMBLE().get_cash_flow(self.close_date, self.close_date, progress_type)

    def run(self, **kwargs):

        super().run()
        try:

            self.del_cash_flow()
            self.close_cash_flow()

        except Exception as e:

            self.fail(e)

        self.success()
