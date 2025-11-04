from fastapi import APIRouter
from server.lib.pricer import swap
from . import model
import pickle
import server
import numpy as np
import copy
from datetime import timedelta
from server.lib.batch_scheduler import get_prev_date
import pandas as pd
from server.db.query_pkg.fic_numeric_pack import FicNumericPack
from server.lib import market_data, easily_used
from server.lib.pricer import utils
from server.api.pricer import CONFIG

def get_sofr_flt(curve, start_date, end_date, dcb, obs_date, ccy='USD'):
    if start_date <= obs_date:
        rate_0 = market_data.get_sofr_compound(start_date, obs_date)
        rate_1 = curve.get_flt_rate(obs_date, end_date, dcb=dcb)

        cvg_0 = FicNumericPack().getcvg(start_date, obs_date, dcb=dcb)
        cvg_1 = FicNumericPack().getcvg(obs_date, end_date, dcb=dcb)

        fixing_rate = ((1 + rate_0 * cvg_0) * (1 + rate_1 * cvg_1) - 1) / FicNumericPack().getcvg(start_date, end_date, dcb=dcb)
    else:
        fixing_rate = curve.get_flt_rate(start_date, end_date, dcb=dcb)
    return fixing_rate

def set_market_instrument(tdate, curve_id, rec_instrument):
    swap_curve_id = tdate + ',' + curve_id + ',' + str(rec_instrument)
    cahce = server.redis_client.get(swap_curve_id)

    if cahce is None:
        if tdate > get_prev_date():
            days = (pd.to_datetime(tdate) - pd.to_datetime(get_prev_date())).days
            curve = copy.deepcopy(server.api.get_curve(curve_id, get_prev_date(), day_add=days))
        else:
            curve = copy.deepcopy(server.api.get_curve(curve_id, tdate))
        df_instrument = curve.df_instruments

        # ls_tenor에 없는 테너행들은 삭제
        df_instrument = df_instrument.drop(df_instrument[~df_instrument['tenor_nm'].isin(rec_instrument['TENOR'])].index)

        for i, row in df_instrument.iterrows():
            loc = rec_instrument['TENOR'].index(df_instrument.loc[i, 'tenor_nm'])
            df_instrument.loc[i, 'rate'] = float(rec_instrument['RATE'][loc])

        curve.df_instruments = df_instrument
        curve.set_cfwd()
        server.redis_client.set(swap_curve_id, pickle.dumps(curve), timedelta(seconds=1200))
    else:
        curve = pickle.loads(cahce)

    return curve

def check_columns(fixed_list, target_list):
    if not target_list:
        return [False, fixed_list]
    missing = [item for item in fixed_list if item not in target_list]
    if missing:
        return [False, missing]
    else:
        return [True, []]

def get_ccy_data(tdate, base_ccy, quote_ccy):
    qeury = \
    f'''
        select mid 
          from mmkt_rate 
        where 
          tdate= '{tdate}' and 
          rate_type= 'CCY' and
          ccy2 = '{base_ccy}' and
          ccy = '{quote_ccy}'  
    '''
    df = easily_used.request_query(qeury)
    if len(df) != 0:
        return df['mid'].values[0]
    else:
        return 0

def init_irs_pv(curve, schedule1, schedule2, fwdrate_dbc):

    pv_sum = 0
    for rec_instrument in [schedule1, schedule2]:
        if rec_instrument == 'None':
            continue
        rate_type = rec_instrument['INDEX']
        dirction = np.array(rec_instrument['IN/OUT'])
        fixing_rate = np.array(rec_instrument['FIXING RATE']).astype(float)
        fixing_date = rec_instrument['FIXING DATE']
        start_date = rec_instrument['START DATE']
        end_date = rec_instrument['END DATE']
        pay_date = rec_instrument['PAY DATE']
        cvg = np.array(rec_instrument['CVG'])
        notional = np.array(rec_instrument['NOTIONAL'])
        spread = np.array(rec_instrument['SPREAD']).astype(float)

        for i in range(len(rate_type)):
            flt = curve.get_flt_rate(easily_used.fdate8(start_date[i]), easily_used.fdate8(end_date[i]), dcb=fwdrate_dbc)
            fixing_rate[i] = flt
        pv = cvg.astype(float) \
             * dirction.astype(float) \
             * notional.astype(float) \
             * (fixing_rate.astype(float) + spread.astype(float)) \
             * np.array(list(map(curve.get_dcf, pay_date)))
        pv_sum += sum(pv)
    return pv

def get_mty_date(eff_date, tenor, roll_conv, on_shr_ccy, off_shr_ccy):

    date_cls = easily_used.get_date_cls(on_shr_ccy, off_shr_ccy)

    month = easily_used.tenor_to_month(tenor)
    roll_conv = utils.roll_conv_filter(roll_conv)
    mty_date = date_cls.month_add(pd.to_datetime(eff_date), month, roll_conv)
    return mty_date.strftime('%Y-%m-%d')

def curve_id_to_name(curve_id):
    curve_name = CONFIG.CURVE_NAME_MAPPING.get(curve_id)
    curve_name = 'None' if curve_name is None else curve_name
    return curve_name

def name_to_curve_id(curve_name):
    dict_name_map = {CONFIG.CURVE_NAME_MAPPING[k]: k for k in CONFIG.CURVE_NAME_MAPPING.keys()}
    curve_id = dict_name_map.get(curve_name)
    curve_id = 'None' if curve_id is None else curve_id
    return curve_id