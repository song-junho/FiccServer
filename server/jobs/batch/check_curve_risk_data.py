import server
from server.jobs.batch.task import Task
from server.db.query_pkg.test_mh import TEST_MH
import pandas as pd

class CheckCurveRiskData(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def display_curverisk_checkList(self, df_curve_check, df_curve_risk):

        df_curve_check_new = pd.DataFrame()

        for _, rows in df_curve_check.iterrows():
            risk_type = rows["Curve_Risk_Type"]
            curve_ccy = rows["Curve_Ccy"]

            df = df_curve_risk[
                (df_curve_risk["asset_type"] == risk_type) & (df_curve_risk["risk_ccy"] == curve_ccy)].copy()
            count = len(set(df["asset_code"]))

            df_curve_check_new = df_curve_check_new.append([[risk_type, curve_ccy, count, count]])

        df_curve_check_new.columns = df_curve_check.columns

    def run(self, **kwargs):

        super().run()
        try:
            #
            # df_curve_check = xl_control_batch.get_curve_check_list()
            # df_curve_risk = TEST_MH().check_curve_risk_cnt(self.close_date)
            #
            # # 체크 리스트 표기(불필요한 기능 같긴한데.. 20240325)
            # self.display_curverisk_checkList(df_curve_check, df_curve_risk)
            pass

        except Exception as e:

            self.fail(e)

        self.success()
