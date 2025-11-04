import pandas as pd
from server.jobs.batch.task import Task
from server.lib.sub_module import easily_used

class CheckData(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def check_all(self):
        result = {}
        result['bond_info'] = self.check_bond_info()
        result['std_bond'] = self.check_stdbond()
        result['ccy_basic'] = self.check_ccy_basic()
        # result['bond_sector'] = self.check_bond_sector

        if len(result.values()) - sum(result.values()) == 0:
            res = True
        else:
            res = False

        return res

    def check_bond_info(self):
        res = easily_used.request_query(f"""
        select 
          bond_code 
        from 
          fic_bond_trade 
        where fund_code in (select fund_code from fic_fund_code where dep_type = 352) 
          and tdate = '{self.close_date}'
          and bond_code not in (select bond_code from fic_bond_info)
        """)

        if sum(res.count()) == 0:
            res = True
        else:
            res = False

        return res

    def check_stdbond(self):
        res = easily_used.request_query(f"""
        select 
          count(*) as cnt
        from 
          ras.kbp_stdbond
        where tdate = '{self.close_date}'
        """)

        if sum(res['cnt'].values) == 0:
            res = False
        else:
            res = True

        return res

    def check_ccy_basic(self):
        res = easily_used.request_query(f"""
        select 
          count(*) as cnt
        from 
          ras.kbp_imr 
        where tdate = '{self.close_date}'
        """)

        if sum(res['cnt'].values) == 0:
            res = False
        else:
            res = True

        return res

    def check_bond_sector(self):
        bond_info = easily_used.request_query(f"""
        select 
          bond_code, bond_sector, asset_type
        from 
          fic_bond_info 
        where mty_date >= '{self.close_date}'
        """)

        bond_trade = easily_used.request_query(f"""
        select 
          bond_code
        from 
          fic_bond_trade
        where tdate = '{self.close_date}'
          and fund_code in (select fund_code from fic_fund_code where dep_type = 352) 
        """)

        res = pd.merge(bond_trade, bond_info, how='left', left_on='bond_code', right_on='bond_code')
        res = res[res.asset_type < 4][['bond_code', 'bond_sector']]
        res = res[res.isnull().bond_sector == True]

        if sum(res.count()) == 0:
            res = True
        else:
            res = False

        return res

    def run(self, **kwargs):
        super().run()
        try:
            self.check_all()

        except Exception as e:
            self.fail(e)
        self.success()