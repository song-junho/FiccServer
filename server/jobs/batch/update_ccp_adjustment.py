from server.db.query_pkg.test_mh import TEST_MH
from server.jobs.batch.task import Task
import server

class UpdateCcpAdjustment(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def run(self, **kwargs):

        super().run()
        try:

            TEST_MH().update_ccp_adjust_payment(self.close_date)

            #in_args = [self.close_date, self.close_date, "KRW"]
            #server.conn.cursor().callproc('test_mh.FUNDING_CLOSE_TEMP', in_args)
        except Exception as e:

            self.fail(e)

        self.success()
