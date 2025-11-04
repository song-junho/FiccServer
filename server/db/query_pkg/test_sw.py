import pandas as pd
import server
from server.db.ficc_sql import read_sql, execute

__all__ = ["TEST_SW"]


class TEST_SW:

    def __init__(self, close_date=None):

        self.close_date = server.close_date if close_date is None else close_date

    def mmkt_exp_pv01_delete(self, pstartdate, penddate):

        query = f'''
        delete from MMKT_RATE_EXP where tdate>= '{pstartdate}' and  tdate<='{penddate}'
        '''
        execute(query)

        query = f'''
        delete from MMKT_RATE_PV01 where tdate>= '{pstartdate}' and  tdate<='{penddate}'
        '''
        execute(query)

