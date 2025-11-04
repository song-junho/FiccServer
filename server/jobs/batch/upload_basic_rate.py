from server.jobs.batch.task import Task
from server.lib import bb_loader
class UploadBasicRate(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def update_basic_rate(self):
        loader = bb_loader.BBLoader()
        loader.market_basic_rate(self.close_date)

    def run(self, **kwargs):
        super().run()

        try:
            self.update_basic_rate()

        except Exception as e:
            self.fail(e)

        self.success()
