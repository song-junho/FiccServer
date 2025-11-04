from server.jobs.batch.task import Task
from server.lib import calc_risk
from server.db.query_pkg.test_ob import TEST_OB
from server.lib import easily_used

class CloseCurveRiskBond(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)
        self.cls_calc_risk = calc_risk.CalcRisk(self.close_date)
        self.risk_target = [
            {'asset_type': "BOND", 'ccy': "KRW"},
            {'asset_type': "BOND", 'ccy': "USD"},
            {'asset_type': "CPSTB", 'ccy': "KRW"}
        ]
        self.risk_type = 'DELTA'

    def run(self, **kwargs):

        super().run()
        try:
            cls_calc_risk = calc_risk.CalcRisk(self.close_date)

            for dict in self.risk_target:
                cls_calc_risk.set_data(self.risk_type, dict['asset_type'], dict['ccy'])
                print(dict['ccy'] + '-' + dict['asset_type'] + '-DELTA-CLEAR')

            # # convex_adjust
            TEST_OB().convexity_adjust(self.close_date)
            easily_used.exotic_curve_risk_temp(self.close_date)
        except Exception as e:
            self.fail(e)
        self.success()
