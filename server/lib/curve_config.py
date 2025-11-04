build_curve_id_config = {
    'CNHUSD_CCS_LIBOR_SOFR': {
        "CNH": "CNY_SWAP_LIBOR"
        , "USD": "USD_SWAP_SOFR"
        , "CNHUSD": "KRWUSD_CCS_3F_SOFR"
    },
    'GBPUSD_CCS_SONIA_SOFR': {
        "GBP": "GBP_SWAP_SONIA"
        , "USD": "USD_SWAP_SOFR"
        , "GBPUSD": "KRWUSD_CCS_3F_SOFR"
    },
    'HKDUSD_CCS_HONIA_SOFR': {
        "HKD": "HKD_SWAP_HONIA"
        , "USD": "USD_SWAP_SOFR"
        , "HKDUSD": "KRWUSD_CCS_3F_SOFR"
    },
    'EURUSD_CCS_ESTR_SOFR': {
        "EUR": "EUR_SWAP_ESTR"
        , "USD": "USD_SWAP_SOFR"
        , "EURUSD": "KRWUSD_CCS_3F_SOFR"
    },
    'DEUUSD_CCS_ESTR_SOFR': {
        "DEU": "DEU_SWAP_ESTR"
        , "USD": "USD_SWAP_SOFR"
        , "DEUUSD": "KRWUSD_CCS_3F_SOFR"
    },
    'FRAUSD_CCS_ESTR_SOFR': {
        "FRA": "FRA_SWAP_ESTR"
        , "USD": "USD_SWAP_SOFR"
        , "FRAUSD": "KRWUSD_CCS_3F_SOFR"
    },
    'ITAUSD_CCS_ESTR_SOFR': {
        "ITA": "ITA_SWAP_ESTR"
        , "USD": "USD_SWAP_SOFR"
        , "ITAUSD": "KRWUSD_CCS_3F_SOFR"
    },
    'AUDUSD_CCS_3L_SOFR': {
        "AUD": "AUD_SWAP_3L"
        , "USD": "USD_SWAP_SOFR"
        , "AUDUSD": "KRWUSD_CCS_3F_SOFR"
    },
    'SGDUSD_CCS_SORA_SOFR': {
        "SGD": "SGD_SWAP_SORA"
        , "USD": "USD_SWAP_SOFR"
        , "SGDUSD": "KRWUSD_CCS_3F_SOFR"
    },
    'JPYUSD_CCS_TONA_SOFR' :{
            "JPY": "JPY_SWAP_TONA"
            , "USD": "USD_SWAP_SOFR"
            , "JPYUSD": "KRWUSD_CCS_3F_SOFR"
    },
    'KRWUSD_CCS_3L_SOFR': {
            "KRW": "KRW_SWAP_CD3M"
            , "USD": "USD_SWAP_SOFR"
            , "KRWUSD": "KRWUSD_CCS_3F_SOFR"
    },
    'KRWUSD_CCS_3F_SOFR': {
        "KRW": "KRW_SWAP_CD3M"
        , "USD": "USD_SWAP_SOFR"
        , "KRWUSD": "KRWUSD_CCS_3F_SOFR"
    }
}

build_ccs_curve_target = {
    'JPYUSD_CCS_TONA_SOFR': {'JPY': None, 'USD': 'KRWUSD_CCS_3F_SOFR'},
    'EURUSD_CCS_ESTR_SOFR': {'EUR': None, 'USD': 'KRWUSD_CCS_3F_SOFR'},
    'DEUUSD_CCS_ESTR_SOFR': {'DEU': None, 'USD': 'KRWUSD_CCS_3F_SOFR'},
    'FRAUSD_CCS_ESTR_SOFR': {'FRA': None, 'USD': 'KRWUSD_CCS_3F_SOFR'},
    'ITAUSD_CCS_ESTR_SOFR': {'ITA': None, 'USD': 'KRWUSD_CCS_3F_SOFR'},
    'HKDUSD_CCS_HONIA_SOFR': {'HKD': None, 'USD': 'KRWUSD_CCS_3F_SOFR'},
    'GBPUSD_CCS_SONIA_SOFR': {'GBP': None, 'USD': 'KRWUSD_CCS_3F_SOFR'},
    'CNHUSD_CCS_LIBOR_SOFR': {'CNH': None, 'USD': 'KRWUSD_CCS_3F_SOFR'},
    'AUDUSD_CCS_3L_SOFR': {'AUD': None, 'USD': 'KRWUSD_CCS_3F_SOFR'},
    'SGDUSD_CCS_SORA_SOFR': {'SGD': None, 'USD': 'KRWUSD_CCS_3F_SOFR'},
    'KRWUSD_CCS_3L_SOFR': {'KRW': 'KRW_SWAP_CD3M', 'USD': None},
    'KRWUSD_CCS_3F_SOFR': {'KRW': 'KRW_SWAP_CD3M', 'USD': None}
}

ccy_dcf_curve = {
    'USD' : 'KRWUSD_CCS_3L_SOFR',
    'EUR' : 'EURUSD_CCS_ESTR_SOFR',
    'DEU' : 'DEUUSD_CCS_ESTR_SOFR',
    'FRA' : 'FRAUSD_CCS_ESTR_SOFR',
    'ITA' : 'ITAUSD_CCS_ESTR_SOFR',
    'JPY' : 'JPYUSD_CCS_TONA_SOFR',
    'GBP' : 'GBPUSD_CCS_SONIA_SOFR',
    'CNH' : 'CNHUSD_CCS_LIBOR_SOFR',
    'HKD' : 'HKDUSD_CCS_HONIA_SOFR',
    'AUD' : 'AUDUSD_CCS_3L_SOFR',
    'SGD' : 'SGDUSD_CCS_SORA_SOFR'
}