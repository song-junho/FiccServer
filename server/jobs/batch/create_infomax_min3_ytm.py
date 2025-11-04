from server.db.query_pkg.fic_eqty_data import FicEqtyData
from server.jobs.batch.task import Task
from server.lib.sub_module import create_infomax_min3_ytm, get_bond_ytm_m3

class CreateInfomaxMIN3(Task):
    """
    민평3사 금리 저장
    """

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def run(self, **kwargs):

        super().run()
        try:
            create_infomax_min3_ytm(self.close_date)

        except Exception as e:

            self.fail(e)

        self.success()
