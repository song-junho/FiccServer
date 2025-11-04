import pandas as pd
import server
from server.db.ficc_sql import read_sql
import pickle
import inspect
from datetime import timedelta

__all__ = ["CurveBuilding"]


class CurveBuilding:

    def get_ccs_conv(self, pcurve_id) -> pd.DataFrame:
        func_nm = inspect.currentframe().f_code.co_name
        output_id = func_nm + "," + str(pcurve_id)

        if server.redis_client.get(output_id) is None:
            query = f'''
                select
                    x.ccy, x.ccy2, x.rate_type as ratetype,
                    x.curve_id as curveid,
                    x.basis_axis as basisaxis,
                    x.rate_id1 as rateid1,
                    nvl(y.tenor_name, 'N/A') as tenornm1,
                    nvl(y.day_cnt_basis, x.day_cnt_basis1) as dcb1,
                    nvl(y.roll_conv, x.roll_conv1) as rollconv1,
                    nvl(y.reset_lag, x.reset_lag1) as resetlag1,
                    x.freq1, x.alpha1,
                    x.rate_id2 as rateid2,
                    nvl(z.tenor_name, 'N/A') as tenornm2,
                    nvl(z.day_cnt_basis, x.day_cnt_basis2) as dcb2,
                    nvl(z.roll_conv, x.roll_conv2) as rollconv2,
                    nvl(z.reset_lag, x.reset_lag2) as resetlag2,
                    x.freq2, x.alpha2,
                    x.prpal_exchg as prpalexchg
                    from 
                        mmkt_basis_axis x left outer join mmkt_curve_member y on x.rate_id1=y.rate_id
                        left outer join mmkt_curve_member z on x.rate_id2=z.rate_id
                        --WHERE (x.rate_type LIKE 'CCSS%' or x.rate_type = 'CCBS')
                        WHERE x.curve_id = (CASE '{pcurve_id}' WHEN 'ALL' THEN x.curve_id
                                            ELSE '{pcurve_id}' END)
                         AND (X.RATE_ID1 <> 'FIXED' AND  X.RATE_ID2 <> 'FIXED')
                '''
            df = read_sql(query, server.conn)
            server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=1000))
        else:
            df = pickle.loads(server.redis_client.get(output_id))
        return df

    def get_crs_conv(self, pcurve_id) -> pd.DataFrame:
        func_nm = inspect.currentframe().f_code.co_name
        output_id = func_nm + "," + str(pcurve_id)

        if server.redis_client.get(output_id) is None:
            query = f'''
                select
                    x.ccy, x.ccy2, x.rate_type as ratetype,
                    x.curve_id as curveid,
                    x.basis_axis as basisaxis,
                    x.rate_id1 as rateid1,
                    nvl(y.tenor_name, 'N/A') as tenornm1,
                    nvl(y.day_cnt_basis, x.day_cnt_basis1) as dcb1,
                    nvl(y.roll_conv, x.roll_conv1) as rollconv1,
                    nvl(y.reset_lag, x.reset_lag1) as resetlag1,
                    x.freq1, x.alpha1,
                    x.rate_id2 as rateid2,
                    nvl(z.tenor_name, 'N/A') as tenornm2,
                    nvl(z.day_cnt_basis, x.day_cnt_basis2) as dcb2,
                    nvl(z.roll_conv, x.roll_conv2) as rollconv2,
                    nvl(z.reset_lag, x.reset_lag2) as resetlag2,
                    x.freq2, x.alpha2,
                    x.prpal_exchg as prpalexchg
                    from 
                        mmkt_basis_axis x left outer join mmkt_curve_member y on x.rate_id1=y.rate_id
                        left outer join mmkt_curve_member z on x.rate_id2=z.rate_id
                        --WHERE (x.rate_type LIKE 'CCSS%' or x.rate_type = 'CCBS')
                        WHERE x.curve_id = (CASE '{pcurve_id}' WHEN 'ALL' THEN x.curve_id
                                            ELSE '{pcurve_id}' END)
                        -- AND (X.RATE_ID1 = 'FIXED' OR X.RATE_ID2 = 'FIXED')
                '''
            df = read_sql(query, server.conn)
            server.redis_client.set(output_id, pickle.dumps(df), timedelta(seconds=1000))
        else:
            df = pickle.loads(server.redis_client.get(output_id))
        return df

