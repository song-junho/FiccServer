from server.db.query_pkg.fic_close_main import FicCloseMain
from server.jobs.batch.task import Task


class CalcCloseSwap(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def ccy_swap_close(self):
        FicCloseMain().ccy_swap_close(self.close_date, "KRW", 0, "ALL", "ALL")

    def run(self, **kwargs):

        super().run()
        try:
            self.ccy_swap_close()

        except Exception as e:
            self.fail(e)
        self.success()