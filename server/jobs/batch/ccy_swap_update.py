from server.db.query_pkg.fic_close_write import FicCloseWrite
from server.jobs.batch.task import Task

class CcySwapUpdate(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def run(self, **kwargs):

        super().run()
        try:
            FicCloseWrite.ccy_swap_update(self.close_date, self.close_date)

        except Exception as e:

            self.fail(e)

        self.success()
