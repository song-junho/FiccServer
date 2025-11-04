import pandas as pd

pricing_result = pd.DataFrame(columns=['cashflow_type','cash_amt','DCF'])

pricing_result.loc[3,'cashflow_type'] = 'principal'
pricing_result.loc[0,'cashflow_type'] = 'coupon'
pricing_result.loc[2,'cashflow_type'] = 'coupon'
pricing_result.loc[1,'cashflow_type'] = 'coupon'

print(pricing_result)

print(pricing_result.iloc[-1])

pricing_result = pricing_result.sort_index()

print(pricing_result)


