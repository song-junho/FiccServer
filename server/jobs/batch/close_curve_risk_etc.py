from server.jobs.batch.task import Task
from server.lib import calc_risk
from server.db.query_pkg.test_ob import TEST_OB


class CloseCurveRiskEtc(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)
        self.cls_calc_risk = calc_risk.CalcRisk(self.close_date)
        self.risk_target = [
            {'asset_type': "REPO", 'ccy': "USD"},
            {'asset_type': "LONGTERM_RP", 'ccy': "USD"},
            {'asset_type': "VBOND", 'ccy': "KRW"},
            {'asset_type': "VBOND", 'ccy': "USD"},
            {'asset_type': "CP_FUNDING", 'ccy': "KRW"},
            {'asset_type': "KRWFUT", 'ccy': "KRW"},
            {'asset_type': "USDFUT", 'ccy': "USD"},
        ]
        self.risk_type = 'DELTA'

    def run(self, **kwargs):

        super().run()
        try:
            cls_calc_risk = calc_risk.CalcRisk(self.close_date)

            for dict in self.risk_target:
                cls_calc_risk.set_data(self.risk_type, dict['asset_type'], dict['ccy'])
                print(dict['ccy'] + '-' + dict['asset_type'] + '-DELTA-CLEAR')

            #FX SWAP DELTA
            cls_calc_risk.set_data("DELTA", "FX", "KRW", "USD")
            print("FX-DELTA-CLEAR")

            TEST_OB().delete_flt_repo_delta(self.close_date)

        except Exception as e:
            self.fail(e)
        self.success()