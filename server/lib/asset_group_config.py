STANDARD_COL = ['bond_code', 'bond_name', 'issuer_name', 'bond_sector', 'issue_date', 'mty_date', 'asset_holder', 'credit_grade', 'cpn_rate', 'notional'
                ,'dv01', 'duration', 'ytm_m3', 'ytm', 'ytm_chg_1d'
                , 'credit_sprd', 'credit_sprd_chg_1d', 'credit_sprd_tr_6m', 'credit_sprd_tr_1y'
                , 'swap_sprd', 'swap_sprd_tr_6m', 'swap_sprd_tr_1y'
                ,'swap_sprd_chg_1d', 'swap_sprd_chg_1w', 'swap_sprd_chg_1m', 'swap_sprd_chg_3m']

TSY_COL = ['bond_code', 'bond_name', 'issuer_name', 'bond_sector', 'issue_date', 'mty_date', 'asset_holder', 'slb_date_l', 'slb_date_b', 'credit_grade', 'cpn_rate', 'notional'
                ,'dv01', 'duration', 'ytm_m3', 'ytm', 'ytm_chg_1d'
                , 'credit_sprd', 'credit_sprd_chg_1d', 'credit_sprd_tr_6m', 'credit_sprd_tr_1y'
                , 'swap_sprd', 'swap_sprd_tr_6m', 'swap_sprd_tr_1y'
                ,'swap_sprd_chg_1d', 'swap_sprd_chg_1w', 'swap_sprd_chg_1m', 'swap_sprd_chg_3m']


FRN_COL = ['bond_code', 'bond_name', 'issuer_name', 'asset_holder', 'bond_sector', 'issue_date', 'mty_date', 'credit_grade', 'base_rate_nm', 'add_margin', 'cpn_rate', 'notional'
                ,'dv01', 'duration', 'ytm_m3', 'ytm', 'ytm_chg_1d'
                , 'credit_sprd', 'credit_sprd_chg_1d', 'credit_sprd_tr_6m', 'credit_sprd_tr_1y'
                , 'swap_sprd', 'swap_sprd_tr_6m', 'swap_sprd_tr_1y'
                ,'swap_sprd_chg_1d', 'swap_sprd_chg_1w', 'swap_sprd_chg_1m', 'swap_sprd_chg_3m']

ABS_COL = ['issue_type', 'u_asset_type', 'asset_holder', 'issue_date', 'mty_date', 'term_opt_type', 'bond_code', 'bond_name', 'issuer_name', 'credit_grade', 'base_rate_nm', 'add_margin', 'cpn_rate', 'notional',
           'dv01', 'duration', 'ytm_m3', 'ytm', 'ytm_chg_1d',
           'credit_sprd', 'credit_sprd_chg_1d', 'credit_sprd_tr_6m', 'credit_sprd_tr_1y'
            , 'swap_sprd', 'swap_sprd_tr_6m', 'swap_sprd_tr_1y'
            ,'swap_sprd_chg_1d', 'swap_sprd_chg_1w', 'swap_sprd_chg_1m', 'swap_sprd_chg_3m']

CPSTB_COL = ['issue_type', 'u_asset_type', 'asset_holder', 'issue_date', 'mty_date', 'term_opt_type', 'bond_code', 'bond_name', 'issuer_name', 'credit_grade', 'base_rate_nm', 'add_margin', 'cpn_rate', 'notional',
           'dv01', 'duration', 'cp_ytm', 'ytm', 'ytm_chg_1d',
           'credit_sprd', 'credit_sprd_chg_1d', 'credit_sprd_tr_6m', 'credit_sprd_tr_1y'
            , 'swap_sprd', 'swap_sprd_tr_6m', 'swap_sprd_tr_1y'
            ,'swap_sprd_chg_1d', 'swap_sprd_chg_1w', 'swap_sprd_chg_1m', 'swap_sprd_chg_3m']

EQTY_OPT_COL = ['bond_code', 'bond_name', 'issue_date', 'mty_date', 'credit_grade', 'seniority', 'issue_type', 'cpn_rate', 'notional', 'dv01', 'conv_price', 'conv_start_date', 'conv_end_date', 'next_call_date', 'next_put_date', 'kap_price', 'kap_price_chg', 'eqty_price', 'eqty_price_chg']

UN_STANDARD_COL = ['bond_code', 'bond_name', 'issuer_name', 'bond_sector', 'issue_date', 'mty_date', 'last_fixing_date', 'asset_holder', 'seniority', 'issue_type', 'credit_grade', 'cpn_rate', 'notional'
                ,'dv01', 'duration', 'ytm_m3', 'subordinate_bm_spread', 'ytm', 'ytm_chg_1d'
                , 'credit_sprd', 'credit_sprd_chg_1d', 'credit_sprd_tr_6m', 'credit_sprd_tr_1y'
                , 'swap_sprd', 'swap_sprd_tr_6m', 'swap_sprd_tr_1y'
                ,'swap_sprd_chg_1d', 'swap_sprd_chg_1w', 'swap_sprd_chg_1m', 'swap_sprd_chg_3m']

ASSET_GROUP_INFO = {

    'ficc_bond': {
     'filter_type':{
         'my_bond':[True]
     }
    }

    ,'straight': {
        'filter_type': {
            'my_bond': [True]
            , 'bond_ccy': ['KRW']
            , 'asset_type': [1, 4]
            , 'rate_id': ['FIXED']
            , 'issue_type': ['010', '100']
            , 'seniority': ['1', '2']
            , 'term_opt_type': [None]
            , 'abs_type': [None]
        }, 'column_info': STANDARD_COL
    }

    , '유동화': {
        'filter_type': {
            'my_bond': [True]
            , 'bond_ccy': ['KRW']
            , 'asset_type': [1, 4]
            , 'rate_id': ['FIXED', '!FIXED']
            , 'issue_type': ['010', '100', '001']
            , 'seniority': ['1', '2']
            , 'term_opt_type': [None, '1', '2']
            , 'abs_type': ['11', '22']
        }, 'column_info': ABS_COL
    }

    , 'CP/STB': {
        'filter_type': {
            'my_bond': [True]
            , 'bond_ccy': ['KRW']
            , 'asset_type': [2]
            , 'rate_id': ['FIXED']
            , 'seniority': ['1', '2']
            , 'term_opt_type': [None]
            , 'abs_type': [None, '11', '22']
        }, 'column_info': CPSTB_COL
    }

    , 'rp': {
        'filter_type': {
            'my_bond': [True]
            , 'rate_id': ['!FIXED']
            , 'asset_type': [1]
            , 'issue_type': ['010', '100']
            , 'seniority': ['1', '2']
            , 'term_opt_type': [None]
            , 'abs_type': [None]
        }, 'column_info': STANDARD_COL
    }

    , 'kp': {
        'filter_type': {
            'my_bond': [True]
            , 'bond_ccy': ['USD']
            , 'asset_type': [1]
        }, 'column_info': STANDARD_COL
    }

    , 'usd_future': {
        'filter_type': {
            'my_bond': [True]
            , 'asset_type': [5]
        }, 'column_info': STANDARD_COL
    }

    , 'FRN': {
        'filter_type': {
            'my_bond': [True]
            , 'rate_id': ['!FIXED']
            , 'asset_type': [1]
            , 'issue_type': ['010', '100']
            , 'seniority': ['1', '2']
            , 'term_opt_type': [None]
            , 'abs_type': [None]
        }, 'column_info': FRN_COL
    }

    , '사모': {
        'filter_type': {
            'my_bond': [True]
            , 'bond_ccy': ['KRW']
            , 'rate_id': ['FIXED']
            , 'asset_type': [1]
            , 'issue_type': ['001']
            , 'seniority': ['1', '2']
            , 'term_opt_type': [None]
            , 'abs_type': [None]
        }, 'column_info': UN_STANDARD_COL
    }

    , '후순위': {
        'filter_type': {
            'my_bond': [True]
            , 'bond_ccy': ['KRW']
            , 'rate_id': ['FIXED']
            , 'asset_type': [1]
            , 'issue_type': ['010', '100']
            , 'seniority': ['3', '4']
            , 'term_opt_type': [None]
            , 'abs_type': [None]
        }, 'column_info': UN_STANDARD_COL
    }

    , 'opt': {
        'filter_type': {
            'my_bond': [True]
            , 'rate_id': ['FIXED']
            , 'asset_type': [1]
            , 'issue_type': ['010', '100']
            , 'seniority': ['1', '2']
            , 'term_opt_type': ['1', '2']
            , 'abs_type': [None]
        }, 'column_info': UN_STANDARD_COL
    }

    , 'abs_opt': {
        'filter_type': {
            'my_bond': [True]
            , 'rate_id': ['FIXED']
            , 'asset_type': [1]
            , 'issue_type': ['010', '100']
            , 'seniority': ['1', '2']
            , 'term_opt_type': ['1', '2']
            , 'abs_type': ['11', '22']
        }, 'column_info': UN_STANDARD_COL
    }

    , 'abs_private': {
        'filter_type': {
            'my_bond': [True]
            , 'rate_id': ['FIXED']
            , 'asset_type': [1]
            , 'issue_type': ['001']
            , 'seniority': ['1', '2']
            , 'term_opt_type': [None]
            , 'abs_type': ['11', '22']
        }, 'column_info': UN_STANDARD_COL
    }

    , '전환/교환사채': {
        'filter_type': {
            'my_bond': [True]
            , 'equity_opt_type': ['10', '32']
        }, 'column_info': EQTY_OPT_COL
    }

    ## 업종별
    , '국채': {
        'filter_type': {
            'my_bond': [True]
            , 'bond_sector': ['GOV']
        }, 'column_info': TSY_COL
    }

    , '공사채': {
        'filter_type': {
            'my_bond': [True]
            , 'bond_sector': ['PUB_CORP']
        }, 'column_info': STANDARD_COL
    }

    , '은행채': {
        'filter_type': {
            'my_bond': [True]
            , 'bond_sector': ['BANK']
        }, 'column_info': STANDARD_COL
    }

    , '회사채': {
        'filter_type': {
            'my_bond': [True]
            , 'bond_sector': ['CORP']
        }, 'column_info': STANDARD_COL
    }

    , '카드채': {
        'filter_type': {
            'my_bond': [True]
            , 'bond_sector': ['CARD']
        }, 'column_info': STANDARD_COL
    }

    , '캐피탈채': {
        'filter_type': {
            'my_bond': [True]
            , 'bond_sector': ['FIN']
        }, 'column_info': STANDARD_COL
    }

    , '증권채': {
        'filter_type': {
            'my_bond': [True]
            , 'bond_ccy': ['KRW']
            , 'bond_sector': ['SEC']
        }, 'column_info': STANDARD_COL
    }

}