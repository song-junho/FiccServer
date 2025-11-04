from server.jobs.batch.task import Task
from server.lib import calc_risk

class CloseCurveRiskNight(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)
        self.cls_calc_risk = calc_risk.CalcRisk(self.close_date)

    def run(self, **kwargs):

        super().run()
        try:
            cls_calc_risk = calc_risk.CalcRisk(self.close_date)

            # DELTA ----------------------------------- (소요 시간 약 5~6분)

            # # IRS
            cls_calc_risk.set_data("DELTA", "IRS", "KRW")
            cls_calc_risk.set_data("DELTA", "IRS", "USD")

            # eur swap 추가하면 아래 돌리기
            if False:
                cls_calc_risk.set_data("DELTA", "IRS", "EUR")
            print("IRS-DELTA-CLEAR")
            #
            # # CCS
            cls_calc_risk.set_data("DELTA", "CCS", "KRW", "USD")
            print("CCS-DELTA-CLEAR")

            # IRS
            cls_calc_risk.set_data("THETA", "IRS", "KRW")
            cls_calc_risk.set_data("THETA", "IRS", "USD")
            print("IRS-THETA-CLEAR")

            # CCS
            cls_calc_risk.set_data("THETA", "CCS", "KRW", "USD")
            print("CCS-THETA-CLEAR")

        except Exception as e:

            self.fail(e)

        self.success()
