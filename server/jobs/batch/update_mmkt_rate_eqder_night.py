import server
from server.jobs.batch.task import Task
from server.lib.sub_module import easily_used, BmCurve
from server.lib import market_data, pricing
import pandas as pd
from functools import reduce
from server.db.ficc_sql import execute

class UpdateMmktRateEqderNight(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def delete_mmkt_rate_eqder_regexp(self, ptdate, curve_id_regexp):

        query = f'''
        DELETE MMKT_RATE_EQDER
         WHERE TDATE = '{ptdate}'
        AND REGEXP_LIKE(CURVE_ID, '{curve_id_regexp}')
        '''
        execute(query)

    def handle_mmkt_rate_eqder_updating(self, ptdate):

        query = f'''
        INSERT INTO MMKT_RATE_EQDER
            SELECT *
            FROM MMKT_RATE
            WHERE TDATE = '{ptdate}'
                AND CURVE_ID IN ('KRWLIBOR', 'HKDLIBOR', 'KRWQ3L', 'JPYATNA', 'HKDQ3L') --AND CURVE_ID IN ('KRWLIBOR', 'HKDLIBOR', 'KRWQ3L', 'JPYATNA', 'HKDQ3L')
                AND RATE_ID IN (SELECT RATE_ID FROM MMKT_CURVE_MEMBER WHERE USE_FLAG = 'Y')
        '''
        execute(query)

    def run(self, **kwargs):

        super().run()
        try:

            curve_id_regexp = "(KRWLIBOR|HKDLIBOR|KRWQ3L|JPYATNA|HKDQ3L)"
            self.delete_mmkt_rate_eqder_regexp(self.close_date, curve_id_regexp)
            self.handle_mmkt_rate_eqder_updating(self.close_date)

        except Exception as e:

            self.fail(e)

        self.success()
