from server.jobs.batch.task import Task
from server.db.ficc_sql import execute
from server.lib import easily_used
import pandas as pd
class CalcPlCost(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)
    def delete_fee_data(self, tdate):
        query = f'''
            DELETE FROM FIC_PL_COST WHERE TDATE = '{tdate}' AND COST_TYPE = 'SLB_FEE'
        '''
        execute(query)

    def insert_slb_fee_data(self, tdate):
        date_cls = easily_used.get_date_cls('KRW')
        start_date = date_cls.day_add(pd.to_datetime(tdate), -1, 1).strftime('%Y%m%d')
        cal_days = (pd.to_datetime(tdate) - pd.to_datetime(start_date)).days
        query = f'''
            INSERT INTO FIC_PL_COST
            
            SELECT '{tdate}' AS TDATE, 'KRW' AS CCY, FNCD, 'SLB_FEE' AS COST_TYPE, ISCD, 
            {-cal_days} * round(DBCR_AMT*(DBCR_FERT+RELA_FERT)/100 / 365,0) as day_fee_amt
            FROM TBFNBM010L00 A
            WHERE STND_DATE = '{start_date}' AND FNCD IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)
            AND RDMP_DATE IS NULL
            AND PROD_PSTN_CLS_CODE = '2'
        '''
        execute(query)

        query = f'''
            INSERT INTO FIC_PL_COST
            
            SELECT '{tdate}' AS TDATE, 'KRW' AS CCY, FNCD, 'SLB_FEE' AS COST_TYPE, ISCD, 
            {-cal_days} * round(DBCR_AMT*(DBCR_FERT+RELA_FERT)/100 / 365,0) as day_fee_amt
            FROM TBFNSM020L00 A
            WHERE STND_DATE = '{start_date}' AND FNCD IN (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)
            AND RDMP_DATE IS NULL
            AND PROD_PSTN_CLS_CODE = '2'
        '''
        execute(query)
    def insert_trade_fee_data(self, tdate):
        query = f'''
            INSERT INTO FIC_PL_COST
            select '{tdate}',CRCD, NVL(FUND_CODE_C,'OZ999') AS FNCD,
            CASE WHEN INDV_ISCD LIKE 'IO%' THEN 'IRS_TRADE_FEE'
                 WHEN INDV_ISCD LIKE 'F%' THEN 'FX_TRADE_FEE'
                 ELSE 'ETC' END AS COST_TYPE,
                 INDV_ISCD,
                 -RELA_FEE
            from TBSIMO223L00 T
            LEFT OUTER JOIN OTC_PL O ON T.INDV_ISCD = O.ASSET_CODE AND O.TDATE = '{tdate}'
            WHERE TRUNC(MNPL_YMDH) = TO_DATE('{tdate}','YYYYMMDD')
        '''
        execute(query)
    def run(self, **kwargs):

        super().run()
        try:
            self.delete_fee_data(self.close_date)
            self.insert_slb_fee_data(self.close_date)
            self.insert_trade_fee_data(self.close_date)
        except Exception as e:

            self.fail(e)

        self.success()
