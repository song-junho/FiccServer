from server.db.query_pkg.fic_close_main import FicCloseMain
import server
from server.jobs.batch.task import Task


class CalcCloseSpot(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def ccy_spot_close(self):

        FicCloseMain().ccy_spot_close(server.close_date, "KRW", 0, "ALL")

    def run(self, **kwargs):

        super().run()
        try:

            self.ccy_spot_close()

        except Exception as e:

            self.fail(e)

        self.success()
