import pandas as pd
import server
from server.db.ficc_sql import read_sql

__all__ = ["FicBookMisc"]


class FicBookMisc:

    def __init__(self, close_date=None):

        self.close_date = server.close_date if close_date is None else close_date

    def get_new_bond_conv(self, tdate) -> pd.DataFrame:

        # fic_bond_cpn_sjh 및 날짜 지정 쿼리 수정 필요(05.08)
        query=\
        f'''
        select distinct
            x.bond_code, x.ccy, 
            fic_numeric_pack.fdate10(a.issue_date) as issuedate,
            fic_numeric_pack.fdate10(a.mty_date) as mtydate, 
            a.cpn_type as cpntype, 
            a.rate_id as cpnrateid, 
            nvl(f.tenor_name,'N') as cpnratetenor,
            a.cpn_rate as cpnrate,  
            a.cpn_freq as cpnfreq, 
            (case a.cpn_type when 2 then 1 else a.cpn_freq end) as yldfreq,
            nvl(a.mult_margin,1) as multmargin,
            nvl(a.add_margin,0) as addmargin,
            nvl(a.day_cnt_basis,5) as dcb,
            nvl(a.reset_lag, 0) as resetlag,
            (case x.ccy when 'KRW' then 7 else 5 end) as accbasis,
            nvl(a.fromend, 1) as fromend,
            nvl(a.longperiod, 1) as longperiod,
            nvl(a.eom, 1) as eom
        from fic_bond_trade x                     
        left outer join fic_bond_info a on x.bond_code=a.bond_code
        left outer join mmkt_curve_member f on f.rate_id=a.rate_id 
        where 1=1
        and a.asset_type not in (4,5)
        and x.tdate = '{tdate}'
        and x.fund_code in (select fund_code from fic_fund_code where dep_type = 352)
        and x.bond_code not in (select distinct bond_code from FIC_BOND_CPN where pay_date>='19000101')
        order by mtydate
        '''

        df = read_sql(query, server.conn)

        return df

