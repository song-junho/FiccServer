from server.jobs.batch.task import Task
from server.lib.sub_module import els_schedule

class CalcElsCallSchedule(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def run(self, **kwargs):

        super().run()
        try:
            els_schedule.delete_fic_vbond_exp_call(self.close_date)
            els_schedule.get_elsProduct(self.close_date)

            els_schedule.delete_dash_vbond_list(self.close_date)
            els_schedule.get_vbond_detail_info(self.close_date)
        except Exception as e:

            self.fail(e)

        self.success()