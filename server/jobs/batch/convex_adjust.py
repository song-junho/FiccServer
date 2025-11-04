from server.db.query_pkg.test_mh import TEST_MH
from server.db.query_pkg.test_ob import TEST_OB
from server.lib.market_data import *

from datetime import datetime
import server
from server.jobs.batch.task import Task


class ConvexAdjust(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def run(self, **kwargs):

        super().run()
        try:

            TEST_OB().convexity_adjust(self.close_date)
            # TEST_MH().delete_sofr_repo(self.close_date)

        except Exception as e:
            self.fail(e)
        self.success()
