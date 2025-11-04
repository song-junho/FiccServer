from server.jobs.batch.task import Task
from server.lib import calc_risk
from server.db.query_pkg.test_ob import TEST_OB


class CloseCurveRisk(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)
        self.cls_calc_risk = calc_risk.CalcRisk(self.close_date)

    def run(self, **kwargs):

        super().run()
        try:
            # DELTA ----------------------------------- (소요 시간 약 5~6분)
            cls_calc_risk = calc_risk.CalcRisk(self.close_date)

            # BOND
            cls_calc_risk.set_data("DELTA", "BOND", "KRW")
            cls_calc_risk.set_data("DELTA", "BOND", "USD")
            print("BOND-DELTA-CLEAR")

            # CPSTB
            cls_calc_risk.set_data("DELTA", "CPSTB", "KRW")
            print("CPSTB-DELTA-CLEAR")

            # RP
            cls_calc_risk.set_data("DELTA", "REPO", "USD")
            print("REPO-DELTA-CLEAR")

            #longterm_rp
            cls_calc_risk.set_data("DELTA", "LONGTERM_RP", "USD")
            print("LONGTERM_RP-DELTA-CLEAR")

            # VBOND
            cls_calc_risk.set_data("DELTA", "VBOND", "KRW")
            cls_calc_risk.set_data("DELTA", "VBOND", "USD")
            print("VBOND-DELTA-CLEAR")

            # CP_FUNDING
            cls_calc_risk.set_data("DELTA", "CP_FUNDING", "KRW")
            print("CP_FUNDING-DELTA-CLEAR")

            # FX
            cls_calc_risk.set_data("DELTA", "FX", "KRW", "USD")
            print("FX-DELTA-CLEAR")

            # # 국채선물
            cls_calc_risk.set_data("DELTA", "KRWFUT", "KRW")
            cls_calc_risk.set_data("DELTA", "USDFUT", "USD")
            print("TSY_FUTURE-DELTA-CLEAR")

            # # convex_adjust
            TEST_OB().convexity_adjust(self.close_date)
            TEST_OB().delete_flt_repo_delta(self.close_date)

        except Exception as e:
            self.fail(e)
        self.success()
