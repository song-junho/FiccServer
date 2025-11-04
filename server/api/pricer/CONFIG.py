swap_info = {
    #1.원화스왑
    'KRW_SWAP_CD3M': 
        {'FIXED':
            {'Type': 'FIXED',
             'Currency': 'KRW',
             'Pay Freq': '3M',
             'Pay Delay': 0,
             'reset leg': 1,
             'Day Count': 'ACT/365',
             'Bus Day Conv': 'MOD.F'
             },
         'FLOAT':
             {'Type': 'FLOAT',
              'Currency': 'KRW',
              'Pay Freq': '3M',
              'Pay Delay': 0,
              'reset leg': 1,
              'Index': 'KRWCD3M',
              'Day Count': 'ACT/365',
              'Bus Day Conv': 'MOD.F'
              },
        },
    'KRW_SWAP_KOFR':
        {'FIXED':
             {'Type': 'FIXED',
              'Currency': 'KRW',
              'Pay Freq': '3M',
              'Pay Delay': 2,
              'reset leg': 1,
              'Day Count': 'ACT/365',
              'Bus Day Conv': 'MOD.F'
              },
         'FLOAT':
             {'Type': 'FLOAT',
              'Currency': 'KRW',
              'Pay Freq': '3M',
              'Pay Delay': 2,
              'reset leg': 1,
              'Index': 'KRWKOFRON',
              'Day Count': 'ACT/365',
              'Bus Day Conv': 'MOD.F'
              },
         },
    # 2.SOFR스왑
    'USD_SWAP_SOFR':
        {'FIXED':
             {'Type': 'FIXED',
              'Currency': 'USD',
              'Pay Freq': '1Y',
              'Pay Delay': 2,
              'reset leg': 2,
              'Day Count': 'ACT/360',
              'Bus Day Conv': 'MOD.F'
              },
         'FLOAT':
             {'Type': 'FLOAT',
              'Currency': 'USD',
              'Pay Freq': '1Y',
              'Pay Delay': 2,
              'reset leg': 2,
              'Index': 'USDSOFRON',
              'Day Count': 'ACT/360',
              'Bus Day Conv': 'MOD.F'
              },
         },
    # 3.SONIA스왑
    'GBP_SWAP_SONIA':
        {'FIXED':
             {'Type': 'FIXED',
              'Currency': 'GBP',
              'Pay Freq': '1Y',
              'Pay Delay': 2,
              'reset leg': 2,
              'Day Count': 'ACT/360',
              'Bus Day Conv': 'MOD.F'
              },
         'FLOAT':
             {'Type': 'FLOAT',
              'Currency': 'GBP',
              'Pay Freq': '1Y',
              'Pay Delay': 2,
              'reset leg': 2,
              'Index': 'GBPSONIAON',
              'Day Count': 'ACT/360',
              'Bus Day Conv': 'MOD.F'
              },
         }
}

ccs_info = {
    'KRW':
         {'Type': 'FLOAT',
          'Currency': 'KRW',
          'Pay Freq': '3M',
          'Pay Delay': 2,
          'reset leg': 2,
          'Index': 'KRWCD3M',
          'Day Count': 'ACT/365',
          'Bus Day Conv': 'MOD.F'
          },
     'USD':
         {'Type': 'FLOAT',
          'Currency': 'USD',
          'Pay Freq': '3M',
          'Pay Delay': 2,
          'reset leg': 2,
          'Index': 'USDSOFRON',
          'Day Count': 'ACT/360',
          'Bus Day Conv': 'MOD.F'
          },
    'EUR':
        {'Type': 'FLOAT',
         'Currency': 'EUR',
         'Pay Freq': '3M',
         'Pay Delay': 2,
         'reset leg': 2,
         'Index': 'EURESTRON',
         'Day Count': 'ACT/360',
         'Bus Day Conv': 'MOD.F'
         },
}

fx_dcf_curve = {
    'KRW': 'KRW_SWAP_CD3M',
    'USD': 'KRWUSD_CCS_3F_SOFR',
    'EUR': 'EURUSD_CCS_ESTR_SOFR',
    'JPY': 'JPYUSD_CCS_TONA_SOFR',
    'HKD': 'HKDUSD_CCS_HONIA_SOFR',
    'GBP': 'GBPUSD_CCS_SONIA_SOFR',
    'CNH': 'CNHUSD_CCS_LIBOR_SOFR'
}

ccy_fwd_curve = {
    'KRW': 'KRW_SWAP_CD3M',
    'USD': 'USD_SWAP_SOFR',
    'EUR': 'EUR_SWAP_ESTR',
    'JPY': 'JPY_SWAP_TONA',
    'HKD': 'HKD_SWAP_HONIA',
    'GBP': 'GBP_SWAP_SONIA',
    'CNH': 'CNY_SWAP_LIBOR'
}

index_fwd_curve = {
    'KRWCD3M': 'KRW_SWAP_CD3M',
    'KRWKOFRON': 'KRW_SWAP_KOFR',
    'USDSOFRON': 'USD_SWAP_SOFR',
    'EURESTRON': 'EUR_SWAP_ESTR',
    'JPYTONA': 'JPY_SWAP_TONA',
    'HKDHONIAON': 'HKD_SWAP_HONIA',
    'GBPSONIAON': 'GBP_SWAP_SONIA',
    'CNHHIBOR3M': 'CNHHIBOR3M',
    'FIXED': 'None'
}

SWAP_TO_CCY = {
    'KRW_SWAP_CD3M': 'KRW',
    'KRW_SWAP_KOFR': 'KRW',
    'USD_SWAP_SOFR': 'USD',
    'EUR_SWAP_ESTR': 'EUR',
    'GBP_SWAP_SONIA': 'GBP'
}

CURVE_NAME_MAPPING = {
    'KRW_SWAP_CD3M': 'IRS(FIX vs CD3M)',
    'KRW_SWAP_KOFR': 'IRS(FIX vs KOFR)',
    'USD_SWAP_SOFR': 'IRS(FIX vs SOFR)',
    'EUR_SWAP_ESTR': 'IRS(FIX vs ESTR)',
    'GBP_SWAP_SONIA': 'IRS(FIX vs SONIA)',
    'JPY_SWAP_TONA': 'IRS(FIX vs TONA)',
    'HKD_SWAP_HONIA': 'IRS(FIX vs HONIA)',

    'KRWUSD_CCS_3F_SOFR': 'CCS(FIX(KRW) VS SOFR)',
    'KRWUSD_CCS_3L_SOFR': 'CCS(CD3M VS SOFR)',
    'EURUSD_CCS_ESTR_SOFR': 'CCS(ESTR VS SOFR)',
    'JPYUSD_CCS_TONA_SOFR': 'CCS(TONA VS SOFR)',
    'HKDUSD_CCS_HONIA_SOFR': 'CCS(HONIA VS SOFR)',
    'GBPUSD_CCS_SONIA_SOFR': 'CCS(SONIA VS SOFR)'
}