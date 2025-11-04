import re
import numpy as np
import pandas as pd
from .tsy import *
from .tsy_future import *
from .macro_economics import *

MKT_CURVE_ID_CONFIG = {
        'KRWUSD': {
            'FX': 'KRWXUSD'
            , 'CROSS': 'KRWUSD3FSFR'
            , 'IRS': {
                'CCY0': 'KRWQ3L'
                , 'CCY1': 'USDASFR'
            }
            , 'TSY': {
                'CCY0': 'KRWTSYJ'
                , 'CCY1': 'USDTSY'
            }
        }
        , 'EURUSD': {
            'FX': 'USDXEUR'
            , 'CROSS': 'EURUSDSTRSFR'
            , 'IRS': {
                'CCY0': 'EURASTR'
                , 'CCY1': 'USDASFR'
            }
            , 'TSY': {
                'CCY0': 'DEUTSY'
                , 'CCY1': 'USDTSY'
            }
        }
        , 'JPYUSD': {
            'FX': 'JPYXUSD'
            , 'CROSS': 'JPYUSDTNASFR'
            , 'IRS': {
                'CCY0': 'JPYATNA'
                , 'CCY1': 'USDASFR'
            }
            , 'TSY': {
                'CCY0': 'JPYTSY'
                , 'CCY1': 'USDTSY'
            }
        }
        , 'GBPUSD': {
            'FX': 'USDXGBP'
            , 'CROSS': 'GBPUSDSNASFR'
            , 'IRS': {
                'CCY0': 'GBPASNA'
                , 'CCY1': 'USDASFR'
            }
            , 'TSY': {
                'CCY0': 'GBPTSY'
                , 'CCY1': 'USDTSY'
            }
        }
        , 'AUDUSD': {
            'FX': 'USDXAUD'
            , 'CROSS': 'AUDUSD3LSFR'
            , 'IRS': {
                'CCY0': 'AUDS3L'
                , 'CCY1': 'USDASFR'
            }
            , 'TSY': {
                'CCY0': 'AUDTSY'
                , 'CCY1': 'USDTSY'
            }
        }
        , 'SGDUSD': {
            'FX': 'USDXSGD'
            , 'CROSS': 'SGDUSDSRASFR'
            , 'IRS': {
                'CCY0': 'SGDSSRA'
                , 'CCY1': 'USDASFR'
            }
            , 'TSY': {
                'CCY0': 'SGDTSY'
                , 'CCY1': 'USDTSY'
            }
        }
        , 'CNHUSD': {  # 중국 통화는 CNH IRS 대신 CNY IRS 사용!!
            'FX': 'CNHXUSD'
            , 'CROSS': 'CNHUSD3FSFR'
            , 'IRS': {
                'CCY0': 'CNYQ1WR'
                , 'CCY1': 'USDASFR'
            }
            , 'TSY': {
                'CCY0': 'CNYTSY'
                , 'CCY1': 'USDTSY'
            }
        }
    }

MKT_RFR_CONFIG = {

    'KRW': {
        'CURVE_ID': 'KRWLIBOR'
        , 'TENOR': '3M'
    }
    , 'USD': {
        'CURVE_ID': 'USDSOFR'
        , 'TENOR': 'ON'
    }
    , 'JPY': {
        'CURVE_ID': 'JPYTONA'
        , 'TENOR': 'ON'
    }
    , 'EUR': {
        'CURVE_ID': 'EURESTR'
        , 'TENOR': 'ON'
    }
    , 'GBP': {
        'CURVE_ID': 'GBPSONIA'
        , 'TENOR': 'ON'
    }
    , 'AUD': {
        'CURVE_ID': 'AUDBBS'
        , 'TENOR': '3M'
    }
    , 'SGD': {
        'CURVE_ID': 'SGDSORA'
        , 'TENOR': 'ON'
    }
}


def parse_tenor(tenor_str):
    match = re.fullmatch(r'(\d+(?:\.\d+)?)([WMY])', tenor_str.strip().upper())

    if not match:
        return np.nan  # 매칭 안 될 경우 NaN

    value, unit = match.groups()
    value = float(value)

    if unit == 'Y':
        return value * 12
    elif unit == 'M':
        return value
    else:
        return value*0.25

def interpolate_by_group(df,x1, y1, x2=None, y2=None, by=[]):

    """
    df의 (x1, y1) 값들을 이용하여 x2에 대응되는 y2 값을 선형보간
    :param df:
    :param x1:
    :param y1:
    :param x2:
    :param y2:
    :return:
    """

    df = df.sort_values(by + [x1])

    if x2 is None:
        x2 = x1
    if y2 is None:
        y2 = y1

    def interp_group(group):
        x1_all = group[x1].to_numpy()
        y1_all = group[y1].to_numpy()
        mask = ~np.isnan(y1_all)
        x2_all = group[x2].to_numpy()

        if mask.sum() < 2:
            return group

        # 선형 보간
        y2_interp = np.interp(x2_all, x1_all[mask], y1_all[mask])
        group[y2] = y2_interp
        return group
    if len(by) == 0:
        return interp_group(df)
    else:
        return df.groupby(by, group_keys=False).apply(interp_group)

def chg_format(val):

    if val == 0:
        val = '[ - ]'
    elif val > 0:
        val = '+' + str(abs(val))
    elif val < 0:
        val = '-' + str(abs(val))
    else:
        raise

    return val
