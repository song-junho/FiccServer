from server.db.query_pkg.test_ob import TEST_OB
from server.db.query_pkg.test_dg import TEST_DG
from server.jobs.batch.task import Task
from server.lib import easily_used

class CalcEtc(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def run(self, **kwargs):

        super().run()
        try:
            easily_used.insert_fic_slb_info_30049(self.close_date, '352')
            easily_used.update_rp_cust_name(self.close_date)
            # 통안채 SECTOR INFO UPDATE
            TEST_DG().update_msb_sectorinfo(self.close_date)

            # 선물환한도 TABLE UPDATE (FIC_FX_POSITION)
            TEST_DG().gen_fx_fwd_position(self.close_date, "ALL")
            TEST_DG().gen_fx_fwd_position(self.close_date, "FICCDER")

        except Exception as e:

            self.fail(e)

        self.success()
