from server.jobs.batch.task import Task
from server.lib.sub_module import easily_used
import pandas as pd
from server.db.query_pkg.fic_numeric_pack import FicNumericPack
from server.db.ficc_sql import execute, read_sql

class CloseCpFunding(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def close_cp_funding_cost(self):

        df_cp_funding = easily_used.get_cp_funding(self.close_date)

        q_ = []
        date_cls = easily_used.get_date_cls("KRW")

        start_date = date_cls.day_add(pd.to_datetime(self.close_date), -1, flag=1).strftime("%Y%m%d")
        end_date = self.close_date

        query = \
            f'''
            delete from fic_cp_funding_cost
            where tdate = '{end_date}'
            '''
        execute(query)

        for _, rows in df_cp_funding.iterrows():

            funding_cost = (-1) * rows["notional"] * rows["issue_rate"] * FicNumericPack().getcvg(start_date, end_date, dcb=1)
            q_.append(pd.DataFrame([[rows["bond_code"], funding_cost]]))

            query = \
                f'''
                    insert into fic_cp_funding_cost
                    values('{end_date}', '{rows["fund_code"]}', '{rows["bond_code"]}', {rows["notional"]}, 
                    '{start_date}', '{end_date}', {rows["issue_rate"]}, {funding_cost})
                    '''
            execute(query)

    def run(self, **kwargs):

        super().run()
        try:

            self.close_cp_funding_cost()

        except Exception as e:

            self.fail(e)

        self.success()
