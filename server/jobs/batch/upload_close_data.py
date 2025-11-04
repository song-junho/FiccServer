import server
from server.jobs.batch.task import Task
from server.lib import bb_loader
from server.lib import data_manage
from server.lib import easily_used

class UploadCloseData(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def load_data(self):
        '''
        mmkt_rate_raw
        mmkt_equity
        '''
        loader = bb_loader.BBLoader()
        loader.market_rate_all(self.close_date)

    def update_vrate_table(self):
        '''
        mmkt_rate
        fic_curve_vrate_new
        '''
        data_manage.make_krw_bond_vrate(self.close_date)

    def rate_manage(self):
        in_args = [self.close_date, self.close_date]
        server.conn.cursor().callproc('fic_mkt_data_manage.rate_manage', in_args)

    def update_ccp_rate(self):
        easily_used.delete_ccp_krwirs_mmkt_rate(self.close_date)
        easily_used.insert_ccp_krwirs_mmkt_rate(self.close_date)

    def run(self, **kwargs):
        super().run()

        try:

            self.load_data_from_bb()
            self.rate_manage()
            self.update_ccp_rate()
            self.update_vrate_table()

        except Exception as e:
            self.fail(e)

        self.success()
