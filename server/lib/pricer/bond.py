
import pandas as pd
import server.lib.sub_module as sm
from server.lib.pricer.generate_coupon_schedule import generate_coupon_schedule
from server.lib.pricer.FICC_data_format import coupon_convention

def bond_price_from_YTM(bond_schd: object, ytm: object, settle_date: object, Bond_and_DCF_same_convention: bool,
                        DCF_convention: object = coupon_convention)-> dict:
    #DCF_convention is used only when Bond_and_DCF_same_convention is false
    #DCF_convention : generate_coupon_schedule과 below inputs

    pricing_result = pd.DataFrame(columns=['cashflow_type', 'payment_date', 'cash_amt', 'DCF', 'PV'])
    schd_remn = bond_schd[bond_schd.pay_date > settle_date]
    schd_remn = schd_remn.reset_index(drop=True)

    for index, row in schd_remn.iterrows():
        pricing_result.loc[index, 'payment_date'] = row['pay_date']
        pricing_result.loc[index, 'cashflow_type'] = 'coupon'
        pricing_result.loc[index, 'cash_amt'] = row['fixing_rate']*sm.getcvg(row['start_date'], row['end_date'], row['day_cnt_basis'])

    last_index = pricing_result.index.size
    pricing_result.loc[last_index, 'payment_date'] = pricing_result.loc[last_index-1, 'payment_date']
    pricing_result.loc[last_index, 'cashflow_type'] = 'principal'
    pricing_result.loc[last_index, 'cash_amt'] = 1

    if Bond_and_DCF_same_convention:
        for index, row in pricing_result.iterrows():
            if index == 0:
                row['DCF'] = 1 \
                    /(1 + ytm * sm.getcvg(settle_date, row['payment_date'], schd_remn.loc[0, 'day_cnt_basis']))
            elif index < pricing_result.index[-1]:
                row['DCF'] = pricing_result.loc[index-1, 'DCF'] / (1 + ytm * schd_remn.loc[index, 'cpncvg'])
            else:
                row['DCF'] = pricing_result.loc[index-1, 'DCF']

    else:
        for index in pricing_result.index:
            DCF_schedule = generate_coupon_schedule(
                DCF_convention,
                settle_date,
                pricing_result.loc[index,"payment_date"],
                coupon_rate=0
                )
            pricing_result.loc[index, 'DCF'] = bond_price_from_YTM(DCF_schedule, ytm, settle_date, True)['dirty_price']

    for index, row in pricing_result.iterrows():
        row['PV'] = row['cash_amt']*row['DCF']

    return {
        'dirty_price': pricing_result['PV'].sum(),
        'detail': pricing_result
    }

def bond_YTM_from_price(bond_schd: object, dirty_price: float, ytm_seed: float, settle_date: object, Bond_and_DCF_same_convention: bool,
                        DCF_convention: object = coupon_convention)-> dict:
    tol = 0.0001 * 0.0001
    diff_for_sensitivity = 0.0001

    error = tol + 1
    y1 = ytm_seed

    dict_price = bond_price_from_YTM(
        bond_schd, y1, settle_date, Bond_and_DCF_same_convention, DCF_convention)
    price1 = dict_price['dirty_price']
    num_pricing = 1

    error = price1 - dirty_price

    while abs(error) > tol:
        y0 = y1
        price0 = price1
        if num_pricing == 1: # yield sensitivity calculation for the initial case
            y1 = y0 + diff_for_sensitivity
            price0 = bond_price_from_YTM(
                bond_schd, y1, settle_date, Bond_and_DCF_same_convention, DCF_convention)['dirty_price']
            num_pricing = num_pricing + 1

            sensitivity = (price1-price0)/(y1-y0)

        y1 = y0 - error/sensitivity
        dict_price = bond_price_from_YTM(
            bond_schd, y1, settle_date, Bond_and_DCF_same_convention, DCF_convention)
        price1 = dict_price['dirty_price']
        num_pricing = num_pricing + 1
        sensitivity  = (price1-price0)/(y1-y0)
        error = price1 - dirty_price

    return {
        'ytm': y0,
        'detail': dict_price['detail'],
        'num_pricing': num_pricing
    }