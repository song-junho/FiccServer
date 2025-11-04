import server
from server.jobs.batch.task import Task
from server.lib.sub_module import easily_used, BmCurve
from server.lib import market_data, pricing
import pandas as pd
from functools import reduce
from server.db.ficc_sql import execute

class SendEqderDcf(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def s_func(self):
        pass

    def run(self, **kwargs):

        super().run()
        try:

            # 1. ccy_dcf_rm_delete
            self.s_func()
            # 2. getdateseq

            # 3. loop

        except Exception as e:

            self.fail(e)

        self.success()
