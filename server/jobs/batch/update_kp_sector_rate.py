from server.jobs.batch.task import Task
from server.lib.sub_module import easily_used, kp_curve
from server.db.ficc_sql import execute

class UpdateKpSectorRate(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def insert_data(self, sector, tenor, rate):
        query = f'''
        INSERT INTO MMKT_RATE_SELF
         VALUES('{self.close_date}', 'USD', 'USD', 'BOND', '{sector}', '{sector + tenor}', '{tenor}', 
                 'N', {rate}, {rate}, {rate})
        '''
        execute(query)

    def delete_mmkt_rate_self(self):

        query = f'''
        DELETE FROM MMKT_RATE_SELF    
        WHERE 1=1
        AND TDATE = '{self.close_date}' 
        AND CCY = 'USD'
        '''
        execute(query)

    def write_mmkt_rate_self(self):
        curve = kp_curve.KpCurve(self.close_date)
        sectors = curve.get_sector_list()
        sectors.remove('ETC')
        tenors = easily_used.request_query("select tenor from fic_delta_union_tenor where instrument = 'KP'")

        for sector in sectors:
            for tenor in tenors['tenor']:
                rate = curve.get_sector_ytm(sector, easily_used.tenor_to_day(tenor))
                self.insert_data(sector, tenor, rate)

    def run(self, **kwargs):

        super().run()
        try:
            self.delete_mmkt_rate_self()
            self.write_mmkt_rate_self()

        except Exception as e:
            self.fail(e)
        self.success()
