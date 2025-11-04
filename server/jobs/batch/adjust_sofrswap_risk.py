import server
from server.jobs.batch.task import Task
from server.db.query_pkg.test_mh import TEST_MH
from server.db.ficc_sql import execute

class AdjustSofrswapRisk(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def run(self, **kwargs):

        super().run()
        try:

            TEST_MH().adjust_sofrswap_risk(self.close_date)

        except Exception as e:

            self.fail(e)

        self.success()
