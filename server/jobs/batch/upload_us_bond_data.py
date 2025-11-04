from server.jobs.batch.task import Task
from server.lib import bb_loader,easily_used
import pandas as pd

class UploadUsBondData(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def update_prev_empty_bl_bond_yield(self):
        date_cls = easily_used.get_date_cls('KRW')
        tdate = date_cls.day_add(pd.to_datetime(self.close_date), -1, 1).strftime('%Y%m%d')

        cpn_cpn = 'ALL'
        loader = bb_loader.BBLoader()
        loader.bond(tdate, cpn_cpn, True)

        loader.set_bond_yield(tdate, 'FIXED')
        loader.set_bond_yield(tdate, 'FLOATING')

    def fill_empty_bl_bond_yield(self):
        date_cls = easily_used.get_date_cls('KRW')
        tdate = date_cls.day_add(pd.to_datetime(self.close_date), -1, 1).strftime('%Y%m%d')
        query = f'''
          insert into mmkt_bl_bond_yield 
          select '{self.close_date}', y.BOND_CODE,y.SOURCE,y.FIELD,y.VALUE,y.BM_RATE,y.YIELD
          from mmkt_bl_bond_yield y
          left outer join mmkt_bl_bond_yield t on t.bond_code = y.bond_code and t.tdate = '{self.close_date}'
          where y.tdate = '{tdate}'
            and t.yield is null
        '''
        easily_used.execute(query)
        return 0
    def update_mmkt_bl_bond_yield(self):
        cpn_cpn = 'ALL'
        loader = bb_loader.BBLoader()
        loader.bond(self.close_date, cpn_cpn)

        # 전 영업일 채워두기
        self.fill_empty_bl_bond_yield()

        loader.set_bond_yield(self.close_date, 'FIXED')
        loader.set_bond_yield(self.close_date, 'FLOATING')

    def run(self, **kwargs):
        super().run()

        try:
            #외화채권
            self.update_prev_empty_bl_bond_yield()
            self.update_mmkt_bl_bond_yield()

        except Exception as e:
            self.fail(e)

        self.success()
