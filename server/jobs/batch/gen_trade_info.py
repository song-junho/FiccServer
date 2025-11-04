from server.db.query_pkg.test_ob import TEST_OB
from server.db.query_pkg.test_mh import TEST_MH

from server.db.query_pkg.fic_close_main import FicCloseMain
from datetime import datetime
from server.jobs.batch.task import Task

class GenTradeInfo(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)
    def update_kcar_bond_info(self):
        TEST_OB().update_kcar_bond_info()

    def rcps_pl_convert(self):
        '''
        IF_BOND_DATA 업데이트
         - KR703949K031 코드 data 업데이트
        '''

        TEST_OB().rcps_pl_convert()

    def load_ccy_trade(self):

        FicCloseMain().ccy_trade_load()
        TEST_MH().rp_ccy_trade_load(self.close_date)

    def make_fic_curve_vrate(self):
        TEST_MH().upload_eur_mmkt_data(self.close_date)

    def del_bond_info(self):
        TEST_OB().del_fic_bond_info(11)

    def gen_finantial_rp_info(self):
        TEST_OB().gen_finantial_rp_info()

    def del_finantial_rp_trade(self):
        TEST_OB().del_finantial_rp_trade()

    def gen_finantial_rp_trade(self):
        TEST_OB().gen_finantial_rp_trade()

    def del_foreign_bond_inner_trade(self):
        TEST_OB().del_foreign_bond_inner_trade()

    def gen_foreign_bond_inner_trade(self):
        TEST_OB().gen_foreign_bond_inner_trade()

    def update_rcps_trade(self):
        TEST_OB().del_manual_trade()
        TEST_OB().gen_rcps_trade()

    def run(self, **kwargs):
        super().run()
        try:

            self.update_kcar_bond_info()
            self.rcps_pl_convert()
            self.load_ccy_trade()

            self.del_bond_info()
            self.gen_finantial_rp_info()

            self.del_finantial_rp_trade()
            self.gen_finantial_rp_trade()

            self.del_foreign_bond_inner_trade()
            self.gen_foreign_bond_inner_trade()

            self.update_rcps_trade()
            self.make_fic_curve_vrate()

        except Exception as e:
            self.fail(e)

        self.success()
