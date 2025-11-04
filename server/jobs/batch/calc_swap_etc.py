from server.db.query_pkg.fic_close_main import FicCloseMain
from server.db.query_pkg.test_mh import TEST_MH
from server.db.query_pkg.fic_close_misc import FicCloseMisc
from server.db.query_pkg.fic_close_write import FicCloseWrite
from server.db.query_pkg.fic_close_read import FicCloseRead
from tqdm import tqdm

from datetime import datetime
import server
from server.jobs.batch.task import Task


class CalcSwapEtc(Task):
    """
    FIC_SWAP_RISK 테이블 (* FICC 본부 미사용)
    """

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def kbp_swap_value(self, tradetype):

        FicCloseWrite.ccy_risk_delete(self.close_date, 0, "ALL", "ALL", tradetype, 1, 1)

        df_ccy_swap = FicCloseRead.ccy_swap(self.close_date, 0, "ALL", "ALL", tradetype)

        for i, rows in tqdm(df_ccy_swap.iterrows(), total=len(df_ccy_swap)):

            legpv = FicCloseMisc.ccy_kap_eval(self.close_date, rows["ASSETCODE"])
            FicCloseWrite.ccy_swap_eval(self.close_date, rows["FUNDCODE"], rows["ASSETCODE"], "KRW", "KRW",
                                        rows["PAYREC"], "MIXED",  "KAP", 0, legpv, 0, 1)

    def run(self, **kwargs):

        super().run()
        try:

            self.kbp_swap_value(7)
            self.kbp_swap_value(16)

        except Exception as e:

            self.fail(e)

        self.success()
