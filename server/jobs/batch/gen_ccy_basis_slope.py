from server.lib.market_data import *
from server.jobs.batch.task import Task

class GenCcyBasisSlope(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def run(self, **kwargs):

        super().run()
        try:
            # IRS PV01(Duration) 생성
            TEST_DG().del_basisslope(self.close_date, "KRW", "USD")
            TEST_DG().gen_basisslope(self.close_date, "KRW", "USD")

        except Exception as e:
            self.fail(e)
        self.success()
