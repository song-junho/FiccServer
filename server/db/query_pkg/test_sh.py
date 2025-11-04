import pandas as pd
import server
from server.db.ficc_sql import read_sql, execute

__all__ = ["TEST_SH"]


class TEST_SH:

    def __init__(self, close_date=None):

        self.close_date = server.close_date if close_date is None else close_date

    def update_bond_sector(self):
        '''
        fic_bond_info 업데이트
        '''

        query = \
            f'''
            update FIC_BOND_INFO a
            set (a.BOND_SECTOR, a.bond_sector_name, a.credit_grade) = (
                select b.BOND_SECTOR, b.bond_sector_name, b.credit_grade 
                from MMKT_ALTERNATIVE_SECTOR_CURVE b
                where 1=1
                and a.bond_code = b.bond_code
                )
            where 1=1
            and a.bond_code in (select bond_code from MMKT_ALTERNATIVE_SECTOR_CURVE)
            '''
        execute(query)
