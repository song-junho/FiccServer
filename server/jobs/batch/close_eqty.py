from server.db.query_pkg.fic_eqty_data import FicEqtyData
from server.jobs.batch.task import Task

class CloseEqty(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def close_eqty(self):

        FicEqtyData().ccy_eqty_trade_load(self.close_date, self.close_date, "KRW")
        FicEqtyData().ccy_eqty_close(self.close_date, "KRW")
        FicEqtyData().ccy_eqty_update(self.close_date)

    def run(self, **kwargs):

        super().run()
        try:

            self.close_eqty()

        except Exception as e:

            self.fail(e)

        self.success()
