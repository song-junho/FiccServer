from server.lib.pricer import conventions

def freq_filter(input):
    if input in ['3', 'QURT', '3M', 'QUATERLY', '90D', '3MONTH']:
        output = conventions.PayPeriod.QUART.value
    elif input in ['6', 'SEMI', '6M']:
        output = conventions.PayPeriod.SEMIANNUAL.value
    elif input in ['1', 'MONTH', '1M']:
        output = conventions.PayPeriod.MONTH.value
    elif input in ['12', 'ANNUAL', '12M', '1Y']:
        output = conventions.PayPeriod.ANNUAL.value
    return output

def dbc_filter(input):
    if input in ['ACT/365', 'ACT_365', '1', 1]:
        return conventions.DayCount.ACT_365.value
    elif input in ['ACT/ACT', 'ACT_ACT', '2', 2]:
        return conventions.DayCount.ACT_ACT.value
    elif input in ['ACT/360', 'ACT_360', '3', 3]:
        return conventions.DayCount.ACT_360.value
    elif input in ['30/360', '30_360', 'THIRTY_360', '4', 4]:
        return conventions.DayCount.THIRTY_360.value
    else:
        return conventions.DayCount.THIRTY_360_EB.value

def roll_conv_filter(input):
    if str(input).upper() in ['None', 'NONE', None]:
        return conventions.BusinessDay.NONE.value
    elif str(input).upper() in ['FOLLOWING', 'F', '1']:
        return conventions.BusinessDay.FOLLOWING.value
    elif str(input).upper() in ['PRECEDING', 'P', '3', 'PREC']:
        return conventions.BusinessDay.PRECEDING.value
    elif 'M' in str(input).upper():
        if 'F' in str(input).upper():
            return conventions.BusinessDay.MODFOLLOW.value
        else:
            return conventions.BusinessDay.MODPRECED.value
    else:
        return conventions.BusinessDay.NONE.value

def sellbuy_filter(input):
    if input.upper() in ['SELL', 'S', '-1', -1]:
        return -1
    elif input.upper() in ['BUY', 'B', '1', 1]:
        return 1
    else:
        return 0
