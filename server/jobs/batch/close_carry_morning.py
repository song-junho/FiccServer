from server.jobs.batch.task import Task
from server.lib import calc_risk


class CloseCarryMorning(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)
        self.cls_calc_risk = calc_risk.CalcRisk(self.close_date)

    def run(self, **kwargs):

        super().run()
        try:
            # THETA -----------------------------------
            cls_calc_risk = calc_risk.CalcRisk(self.close_date)

            # 채권
            cls_calc_risk.set_data("CARRY,ROLLING", "BOND", "KRW")
            cls_calc_risk.set_data("CARRY,ROLLING", "BOND", "USD")
            print("BOND-THETA-CLEAR")

            # CP/STB
            cls_calc_risk.set_data("CARRY,ROLLING", "CPSTB", "KRW")
            cls_calc_risk.set_data("CARRY,ROLLING", "CPSTB", "USD")
            print("CPSTB-THETA-CLEAR")

            # 예금
            #cls_calc_risk.set_data("THETA", "DP", "KRW")
            #cls_calc_risk.set_data("THETA", "DP", "USD")
            print("DP-THETA-CLEAR")

            # 기관 및 대고객 RP
            #cls_calc_risk.set_data("THETA", "REPO", "KRW")
            #cls_calc_risk.set_data("THETA", "REPO", "USD")
            print("RP-THETA-CLEAR")

            # FundingBook(가상채권)
            cls_calc_risk.set_data("CARRY,ROLLING", "VBOND", "KRW")
            cls_calc_risk.set_data("CARRY,ROLLING", "VBOND", "USD")
            print("FUNDING_BOOK-THETA-CLEAR")

            # CP_FUNDING(본지점 CP 발행)
            cls_calc_risk.set_data("CARRY,ROLLING", "CP_FUNDING", "KRW")
            #대차비용
            cls_calc_risk.set_data("CARRY,ROLLING", "FEE", "KRW")
            print("CP_FUNDING-THETA-CLEAR")

            # FX-SWAP
            cls_calc_risk.set_data("CARRY,ROLLING", "FX", "KRW", "USD")
            print("FX-THETA-CLEAR")

            # FX-Future
            #cls_calc_risk.set_data("THETA", "FX_FUTURE", "KRW", "USD")
            print("FX_FUTURE-THETA-CLEAR")

        except Exception as e:
            self.fail(e)
        self.success()
