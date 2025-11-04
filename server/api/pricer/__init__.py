from fastapi import APIRouter
from server.lib.pricer import swap
from . import model, mfunction, dtype, CONFIG
import server
import numpy as np
from server.lib.pricer import conventions
from server.lib import easily_used
import pandas as pd
from server.lib.pricer import conventions, utils
from fastapi import HTTPException

router = APIRouter(
    prefix="/pricer"
)

@router.post("/schedule")
def schedule(input: model.SwapLegInfo):

    pay_freq = utils.freq_filter(input.pay_freq)
    dcb = utils.dbc_filter(input.dcb)
    rollconv = utils.roll_conv_filter(input.businessDay)

    schedule = swap.swap_schedule(
        input.notional, input.eff_date, input.mty_date, input.rate_id,
        init_pay=input.init_notional, final_pay=input.final_notional, fixing_rate=input.fixed_rate,
        direction=input.direction, ccy=input.ccy, freq=pay_freq, dcb=dcb, rollconv=rollconv, add_margin=input.add_margin,
        paylag=input.pay_leg
    )
    df = dtype.SwapSchedule(pd.DataFrame(schedule, columns = dtype.SwapSchedule().columns))
    return [df.columns.to_list()] + df.values.tolist()

@router.post("/curve_instrument")
def get_instrument(input: model.CurveInfo):
    curve_id = mfunction.name_to_curve_id(input.curve_id)
    df = server.api.get_curve(curve_id, input.tdate).df_instruments
    for col in df.select_dtypes("datetime").columns:
        df[col] = df[col].dt.strftime("%Y-%m-%d").where(df[col].notna(),None)

    df = df.astype(object).where(~df.isna(),None)
    df = df[['rate_type', 'curve_id', 'tenor_nm', 'rate']]
    df.columns = dtype.SwapInstrument().columns
    return [df.columns.to_list()] + df.values.tolist()

@router.post("/swap_dcf")
def swap_dcf(payload: model.Swapdcf):
    payload.curve_id = mfunction.name_to_curve_id(payload.curve_id)
    check = mfunction.check_columns(dtype.SwapInstrument._fixed_columns, payload.data_market.keys())
    if not check[0]:
        raise HTTPException(status_code=400, detail=f"market_rng input header dose not contain {check[1]} in {dtype.SwapInstrument._fixed_columns}")
        return check[1]
    curve = mfunction.set_market_instrument(payload.tdate, payload.curve_id, payload.data_market)
    return curve.get_dcf(payload.mty_date)

@router.post("/swap_fwd_rate")
def swap_fwd_rate(payload: model.FwdRate):
    payload.curve_id = mfunction.name_to_curve_id(payload.curve_id)
    check = mfunction.check_columns(dtype.SwapInstrument._fixed_columns, payload.data_market.keys())
    if not check[0]:
        raise HTTPException(status_code=400, detail=f"market_rng input header dose not contain {check[1]} in {dtype.SwapInstrument._fixed_columns}")
        return check[1]
    curve = mfunction.set_market_instrument(payload.tdate, payload.curve_id, payload.data_market)
    dcb = utils.dbc_filter(payload.dcb)

    if payload.curve_id == "KRW_SWAP_CD3M":
        rate = curve.get_flt_rate(payload.start_date, payload.end_date, dcb)
    elif payload.curve_id in ["USD_SWAP_SOFR", "KRW_SWAP_KOFR"]:
        rate = mfunction.get_sofr_flt(curve, payload.start_date, payload.end_date, dcb, payload.tdate, CONFIG.SWAP_TO_CCY[payload.curve_id])
    else:
        rate = curve.get_flt_rate(payload.start_date, payload.end_date, dcb)
    return rate

@router.post("/swap_par_rate")
def swap_par_rate(payload: model.ParRate):
    check = mfunction.check_columns(dtype.SwapInstrument._fixed_columns, payload.data_market.keys())
    if not check[0]:
        raise HTTPException(status_code=400, detail=f"market_rng input header dose not contain {check[1]} in {dtype.SwapInstrument._fixed_columns}")
        return check[1]

    if payload.data_market == None:
        curve = server.api.get_curve(payload.curve_id, payload.tdate)
    else:
        curve = mfunction.set_market_instrument(payload.tdate, payload.curve_id, payload.data_market)
    return curve.get_par_swap(payload.trade_date, payload.mty_date, payload.freq)

@router.post("/swap_par_rate_by_tenor")
def swap_par_rate_by_tenor(payload: model.ParRateByTenor):
    payload.curve_id = mfunction.name_to_curve_id(payload.curve_id)
    check = mfunction.check_columns(dtype.SwapInstrument._fixed_columns, payload.data_market.keys())
    if not check[0]:
        raise HTTPException(status_code=400, detail=f"market_rng input header dose not contain {check[1]} in {dtype.SwapInstrument._fixed_columns}")
        return check[1]

    if payload.data_market == None:
        curve = server.api.get_curve(payload.curve_id, payload.tdate)
    else:
        curve = mfunction.set_market_instrument(payload.tdate, payload.curve_id, payload.data_market)
    return curve.get_par_swap_by_tenor(payload.trade_date, payload.tenor, payload.freq)

@router.post("/swap_pv")
def swap_pv(payload: model.SwapPV):
    payload.curve_id = mfunction.name_to_curve_id(payload.curve_id)
    check = mfunction.check_columns(dtype.SwapInstrument._fixed_columns, payload.data_market.keys())
    payload.data_fwd_market = payload.data_market if payload.data_fwd_market in ["None", None, ''] else payload.data_fwd_market
    payload.fwd_curve_id = payload.curve_id if payload.fwd_curve_id in ["None", None, ''] else payload.fwd_curve_id

    if not check[0]:
        raise HTTPException(status_code=400, detail=f"market_rng input header dose not contain {check[1]} in {dtype.SwapInstrument._fixed_columns}")
        return check[1]

    if payload.data_market == None:
        curve = server.api.get_curve(payload.curve_id, payload.tdate)
    else:
        curve = mfunction.set_market_instrument(payload.tdate, payload.curve_id, payload.data_market)

    pv_sum = 0
    for rec_instrument in [payload.data_schedule1, payload.data_schedule2]:
        if payload.curve_id in ["KRW_SWAP_CD3M", "KRW_SWAP_KOFR"]:  # convention을 가져오기..
            dcb = 1
        else:
            dcb = 3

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
        pay_type = np.array(rec_instrument['TYPE'])

        for i in range(len(rate_type)):
            if (fixing_date[i] > str(easily_used.fdate10(payload.tdate)) and rate_type[i] != 'FIXED') or (payload.curve_id != "KRW_SWAP_CD3M" and rate_type[i] != 'FIXED'):
                flt_payload = model.FwdRate(data_market=payload.data_fwd_market, curve_id=payload.fwd_curve_id , tdate=payload.tdate, start_date = easily_used.fdate8(start_date[i]), end_date=easily_used.fdate8(end_date[i]), dcb=dcb)
                fixing_rate[i] = swap_fwd_rate(flt_payload) #curve.get_flt_rate(start_date[i], end_date[i], dcb)
        pv = cvg.astype(float) \
             * dirction.astype(float) \
             * notional.astype(float) \
             * (fixing_rate.astype(float) + spread.astype(float)) \
             * np.array(list(map(curve.get_dcf, pay_date)))
        pv_sum += sum(pv)
    return pv_sum

@router.post("/par_rate")
def par_rate(payload: model.SwapPV):
    check = mfunction.check_columns(dtype.SwapInstrument._fixed_columns, payload.data_market.keys())
    if not check[0]:
        raise HTTPException(status_code=400, detail=f"market_rng input header dose not contain {check[1]} in {dtype.SwapInstrument._fixed_columns}")
        return check[1]

    pv1_payload = model.SwapPV(**payload.dict())
    pv1_payload.data_schedule1['FIXING RATE'] = np.ones(len(pv1_payload.data_schedule1['FIXING RATE']))
    pv1_payload.data_schedule2 = 'None'
    pv1 = swap_pv(pv1_payload)

    pv2_payload = model.SwapPV(**payload.dict())
    pv2_payload.data_schedule1 = 'None'
    pv2 = swap_pv(pv2_payload)

    return abs(pv2/pv1)
@router.post("/delta")
def swap_delta(payload: model.SwapDelta):
    payload.curve_id = mfunction.name_to_curve_id(payload.curve_id)
    check = mfunction.check_columns(dtype.SwapInstrument._fixed_columns, payload.data_market.keys())
    if not check[0]:
        raise HTTPException(status_code=400, detail=f"market_rng input header dose not contain {check[1]} in {dtype.SwapInstrument._fixed_columns}")
        return check[1]

    pv1_payload = model.SwapPV(**payload.dict())
    pv1 = swap_pv(pv1_payload)

    for i in range(len(payload.data_market['TENOR'])):
        if payload.data_market['TENOR'][i] == payload.tenor or "ALL" == payload.tenor:
            payload.data_market['RATE'][i] = float(payload.data_market['RATE'][i]) + payload.shift

    pv2_payload = model.SwapPV(**payload.dict())
    pv2 = swap_pv(pv2_payload)

    return pv2 - pv1

@router.post("/eff_date")
def effective_date(payload: model.EffDate):
    return easily_used.get_effective_date(payload.trade_date, payload.reset_leg, payload.build_curve_id).strftime('%Y-%m-%d')

@router.post("/mty_date")
def mty_date(payload: model.MtyDate):
    df_0 = easily_used.get_build_curve_id(payload.build_curve_id)
    on_shr_ccy, off_shr_ccy = df_0.iloc[0]['ccy'], df_0.iloc[0]['ccy2']
    return mfunction.get_mty_date(payload.eff_date, payload.tenor, payload.roll_conv, on_shr_ccy, off_shr_ccy)

@router.post("/swap_info")
def display_swap_info(payload: model.SwapInfo):
    payload.curve_id = mfunction.name_to_curve_id(payload.curve_id)
    dic = CONFIG.swap_info[payload.curve_id][payload.type]
    dic['Notional'] = payload.notional
    if (payload.pay_rec == 'Rec') * (dic['Type'] == 'FIXED'):
        dic['Direction'] = 'Rec'
    else:
        dic['Direction'] = 'Pay'

    eff_payload = model.EffDate(trade_date=payload.trade_date, reset_leg=dic['reset leg'], build_curve_id=payload.curve_id)
    dic['Effective'] = effective_date(eff_payload)

    mty_payload = model.MtyDate(eff_date=dic['Effective'], tenor=payload.tenor, build_curve_id=payload.curve_id, roll_conv=dic['Bus Day Conv'])
    dic['Maturity'] = mty_date(mty_payload)

    dic['Coupon'] = payload.coupon
    dic['Spread'] = 0

    dic['Index'] = dic['Index'] if dic['Type'] == 'FLOAT' else None
    order = {
        'FIXED': ['Type', 'Direction', 'Notional', 'Currency', 'Effective', 'Maturity', 'Coupon', 'Pay Freq', 'Pay Delay', 'Day Count', 'Bus Day Conv'],
        'FLOAT': ['Type', 'Direction', 'Notional', 'Currency', 'Effective', 'Maturity', 'Index', 'Spread', 'Pay Freq', 'Pay Delay', 'Day Count', 'Bus Day Conv']
    }
    return [[x,dic[x]] for x in order[dic['Type']]]

@router.post("/fx_schedule")
def schedule(payload: model.FXInfo):
    if payload.sell_buy.upper() == 'BUY':
        quote_sell_buy = 'Sell'
    else:
        quote_sell_buy = 'Buy'
    base = ["Base", payload.sell_buy, payload.base_notional, payload.base_ccy, easily_used.fdate10(payload.settle_date), mfunction.curve_id_to_name(CONFIG.fx_dcf_curve[payload.base_ccy])]
    quote =["Quote", quote_sell_buy, payload.base_notional*payload.fx_forward, payload.quote_ccy, easily_used.fdate10(payload.settle_date), mfunction.curve_id_to_name(CONFIG.fx_dcf_curve[payload.quote_ccy])]

    df = dtype.FXSchedule(pd.DataFrame([], columns = dtype.FXSchedule().columns))
    return [df.columns.to_list()] + [base, quote]

@router.post("/ccy_data")
def ccy_data(payload: model.CCYData):
    ccy = mfunction.get_ccy_data(payload.tdate, payload.base_ccy, payload.quote_ccy)
    return [['FX Rate'], [str(ccy)]]

@router.post("/curve_instrument_detail")
def get_instrument_cfwd(input: model.CurveInfo):
    input.curve_id = mfunction.name_to_curve_id(input.curve_id)
    curve = server.api.get_curve(input.curve_id, input.tdate)
    df = curve.df_instruments
    df['cfwd'] = curve.df_cfwd['cfwd']
    df['dcf'] = df['end_date'].map(curve.get_dcf)
    for col in df.select_dtypes("datetime").columns:
        df[col] = df[col].dt.strftime("%Y-%m-%d").where(df[col].notna(),None)

    df = df.astype(object).where(~df.isna(),None)
    df = df[['rate_type', 'curve_id', 'tenor_nm', 'start_date', 'end_date', 'end_date_cvg', 'rate', 'cfwd', 'dcf']]
    df.columns = dtype.SwapInstrumentCFwd().columns
    return [df.columns.to_list()] + df.values.tolist()

@router.post("/fx_pv")
def fx_pv(payload: model.FXPV):
    check1 = mfunction.check_columns(dtype.FXSchedule._fixed_columns, payload.data_schedule.keys())
    check2 = mfunction.check_columns(dtype.SwapInstrument._fixed_columns, payload.data_market_base.keys())
    check3 = mfunction.check_columns(dtype.SwapInstrument._fixed_columns, payload.data_market_quote.keys())
    res = [check1, check2, check3]
    for check in res:
        if check[0] == False:
            return check[1]

    t_2_date = easily_used.get_effective_date_cross_ccy(payload.valuation_date, 2, payload.data_schedule['CCY'][0], payload.data_schedule['CCY'][1]).strftime('%Y%m%d')
    pv_sum = 0
    for leg in [0, 1]:
        curve = payload.data_market_base if payload.data_schedule['TYPE'][leg].upper() == "BASE" else payload.data_market_quote
        payload_swapdcf = model.Swapdcf(data_market=curve,curve_id=payload.data_schedule['DISCOUNT CURVE'][leg],tdate=payload.valuation_date,mty_date=payload.data_schedule['SETTLE DATE'][leg])
        pv = float(payload.data_schedule['NOTIONAL'][leg]) * swap_dcf(payload_swapdcf)

        if payload.data_schedule['TYPE'][leg].upper() == "BASE":
            dcf_from_t_2 = \
                payload.fx_rate_t_2 \
                / swap_dcf(model.Swapdcf(data_market=payload.data_market_base, curve_id=payload.data_schedule['DISCOUNT CURVE'][leg],tdate=payload.valuation_date, mty_date=t_2_date)) \
                * swap_dcf(model.Swapdcf(data_market=payload.data_market_quote, curve_id=payload.data_schedule['DISCOUNT CURVE'][0 if leg == 1 else 1],tdate=payload.valuation_date, mty_date=t_2_date))
        else:
            dcf_from_t_2 = 1
        pv_sum += pv * dcf_from_t_2 * utils.sellbuy_filter(payload.data_schedule['BUY/SELL'][leg])
    return pv_sum

@router.post("/forward_fx")
def forward_fw_pv(payload: model.FXPV):
    check1 = mfunction.check_columns(dtype.FXSchedule._fixed_columns, payload.data_schedule.keys())
    check2 = mfunction.check_columns(dtype.SwapInstrument._fixed_columns, payload.data_market_base.keys())
    check3 = mfunction.check_columns(dtype.SwapInstrument._fixed_columns, payload.data_market_quote.keys())
    res = [check1, check2, check3]
    for check in res:
        if check[0] == False:
            return check[1]

    t_2_date = easily_used.get_effective_date_cross_ccy(payload.valuation_date, 2, payload.data_schedule['CCY'][0],payload.data_schedule['CCY'][1]).strftime('%Y%m%d')

    base_index = 0 if payload.data_schedule['TYPE'][0].upper() == "BASE" else 1
    quote_index = 0 if payload.data_schedule['TYPE'][0].upper() == "QUOTE" else 1

    forward_rate = payload.fx_rate_t_2 \
    * swap_dcf(model.Swapdcf(data_market=payload.data_market_base, curve_id=payload.data_schedule['DISCOUNT CURVE'][base_index],tdate=payload.valuation_date, mty_date=payload.data_schedule['SETTLE DATE'][base_index])) \
    / swap_dcf(model.Swapdcf(data_market=payload.data_market_base,curve_id=payload.data_schedule['DISCOUNT CURVE'][base_index], tdate=payload.valuation_date,mty_date=t_2_date)) \
    / swap_dcf(model.Swapdcf(data_market=payload.data_market_quote, curve_id=payload.data_schedule['DISCOUNT CURVE'][quote_index],tdate=payload.valuation_date, mty_date=payload.data_schedule['SETTLE DATE'][quote_index])) \
    * swap_dcf(model.Swapdcf(data_market=payload.data_market_quote,curve_id=payload.data_schedule['DISCOUNT CURVE'][quote_index],tdate=payload.valuation_date,mty_date=t_2_date))
    return forward_rate

@router.post("/ccs_info")
def display_ccs_info(payload: model.CcsInfo):
    ccy = payload.ccy_leg1 if payload.leg_num == '1' else payload.ccy_leg2
    notional = payload.notional if payload.leg_num == '2' else float(payload.notional) * float(payload.exchg_rate)

    dic = CONFIG.ccs_info[ccy]
    dic['Notional'] = notional
    if (payload.pay_rec == 'Rec') * (payload.leg_num == '2'):
        dic['Direction'] = 'Rec'
    else:
        dic['Direction'] = 'Pay'

    dic['Effective'] = easily_used.get_effective_date_cross_ccy(payload.trade_date, dic['reset leg'],payload.ccy_leg1, payload.ccy_leg2).strftime('%Y-%m-%d')
    dic['Maturity'] = mfunction.get_mty_date(dic['Effective'], payload.tenor, dic['Bus Day Conv'], payload.ccy_leg1, payload.ccy_leg2)
    dic['Coupon'] = payload.coupon
    dic['Spread'] = 0
    dic['Type'] = payload.rate_type
    dic['Index'] = 'FIXED' if payload.rate_type == 'FIXED' else dic['Index']
    order = {
        'FIXED': ['Direction', 'Notional', 'Currency', 'Effective', 'Maturity', 'Index', 'Coupon', 'Pay Freq', 'Pay Delay', 'Day Count', 'Bus Day Conv'],
        'FLOAT': ['Direction', 'Notional', 'Currency', 'Effective', 'Maturity', 'Index', 'Spread', 'Pay Freq', 'Pay Delay', 'Day Count', 'Bus Day Conv']
    }
    return [[x,dic[x]] for x in order[dic['Type']]]

@router.post("/ccs_info")
def display_ccs_info(payload: model.CcsInfo):
    ccy = payload.ccy_leg1 if payload.leg_num == '1' else payload.ccy_leg2
    notional = payload.notional if payload.leg_num == '2' else float(payload.notional) * float(payload.exchg_rate)

    dic = CONFIG.ccs_info[ccy]
    dic['Notional'] = notional
    if (payload.pay_rec == 'Rec') * (payload.leg_num == '2'):
        dic['Direction'] = 'Rec'
    else:
        dic['Direction'] = 'Pay'

    dic['Effective'] = easily_used.get_effective_date_cross_ccy(payload.trade_date, dic['reset leg'],payload.ccy_leg1, payload.ccy_leg2).strftime('%Y-%m-%d')
    dic['Maturity'] = mfunction.get_mty_date(dic['Effective'], payload.tenor, dic['Bus Day Conv'], payload.ccy_leg1, payload.ccy_leg2)
    dic['Coupon'] = payload.coupon
    dic['Spread'] = 0
    dic['Type'] = payload.rate_type
    dic['Index'] = 'FIXED' if payload.rate_type == 'FIXED' else dic['Index']
    order = {
        'FIXED': ['Direction', 'Notional', 'Currency', 'Effective', 'Maturity', 'Index', 'Coupon', 'Pay Freq', 'Pay Delay', 'Day Count', 'Bus Day Conv'],
        'FLOAT': ['Direction', 'Notional', 'Currency', 'Effective', 'Maturity', 'Index', 'Spread', 'Pay Freq', 'Pay Delay', 'Day Count', 'Bus Day Conv']
    }
    return [[x,dic[x]] for x in order[dic['Type']]]

@router.post("/dcf_curve")
def get_dcf_curve(payload: model.DcfCurveInfo):
    curve_id = CONFIG.fx_dcf_curve.get(payload.ccy)
    curve_id = curve_id if curve_id is not None else None
    curve_name = mfunction.curve_id_to_name(curve_id)
    return curve_name

@router.post("/fwd_curve")
def get_fwd_curve(payload: model.FwdCurveInfo):
    curve_id = CONFIG.index_fwd_curve.get(payload.index)
    curve_id = curve_id if curve_id is not None else None
    curve_name = mfunction.curve_id_to_name(curve_id)
    return curve_name

@router.post("/par_ccs_rate")
def par_rate(payload: model.CCSPV):
    check = mfunction.check_columns(dtype.SwapInstrument._fixed_columns, payload.data_fwd_market1.keys())
    if not check[0]:
        raise HTTPException(status_code=400, detail=f"market_rng input header dose not contain {check[1]} in {dtype.SwapInstrument._fixed_columns}")
        return check[1]

    pv1_payload = model.SwapPV(tdate=payload.tdate, data_schedule1=payload.data_schedule1, data_schedule2='None', data_market=payload.data_dcf_market1, curve_id=payload.dcf_curve_id1, data_fwd_market=payload.data_fwd_market1, fwd_curve_id=payload.fwd_curve_id1)
    pv2_payload = model.SwapPV(tdate=payload.tdate, data_schedule1=payload.data_schedule2, data_schedule2='None', data_market=payload.data_dcf_market2, curve_id=payload.dcf_curve_id2, data_fwd_market=payload.data_fwd_market2, fwd_curve_id=payload.fwd_curve_id2)

    for i in range(len(pv1_payload.data_schedule1['TYPE'])):
        if pv1_payload.data_schedule1['TYPE'][i] == 'Interest':
            pv1_payload.data_schedule1[payload.type][i] = 1/10000
    pv1 = swap_pv(pv1_payload)

    pv2_payload = model.SwapPV(**pv2_payload.dict())
    pv2 = swap_pv(pv2_payload)

    return abs(pv2/pv1)