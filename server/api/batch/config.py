task_name_config = {
    'TRADE_INFO': {'API': 'gen_trade_info', 'CLASS_NAME': 'GenTradeInfo','DESCRIPTION': '거래정보를 생성합니다 / FIC_BOND_TRADE'},
    'CPN_SCHEDULE': {'API': 'gen_cpn_and_fixing_cpn', 'CLASS_NAME': 'GenCpnAndFixingCpn', 'DESCRIPTION': '채권 현금흐름을 생성합니다. / FIC_BOND_CPN'},
    'BOND_BOOK': {'API': 'calc_close_bond', 'CLASS_NAME': 'CalcCloseBond', 'DESCRIPTION': '채권 BOOK 계산을 진행합니다. / FIC_BOND_BOOK'},

    'SWAP_VALUE_ETC': {'API': 'calc_swap_etc', 'CLASS_NAME': 'CalcSwapEtc', 'DESCRIPTION': '기타 스왑거래 VALUE를 불러옵니다. / FIC_SWAP_VALUE'},
    'CCP_ADJUSTMENT': {'API': 'update_ccp_adjustment', 'CLASS_NAME': 'UpdateCcpAdjustment', 'DESCRIPTION': 'CCP 조정이자 손익을 계산합니다. / FIC_PL_ADJUST'},
    'SWAP_VALUE': {'API': 'ccypart1close_renewal', 'CLASS_NAME': 'Ccypart1closeRenewal','DESCRIPTION': 'SWAP 스케쥴생성과 VALUE를 생성합니다. / FIC_SWAP_VALUE'},
    'SWAP_BOOK': {'API': 'calc_close_swap', 'CLASS_NAME': 'CalcCloseSwap', 'DESCRIPTION': '스왑 BOOK 계산을 진행합니다. / FIC_SWAP_BOOK'},
    'SWAP_BOOK_UPDATE': {'API': 'ccy_swap_update', 'CLASS_NAME': 'CcySwapUpdate', 'DESCRIPTION': '스왑 BOOK 평가를 업데이트합니다. / FIC_SWAP_BOOK'},
    'SWAP_RISK': {'API': 'close_curve_risk_night', 'CLASS_NAME': 'CloseCurveRiskNight', 'DESCRIPTION': 'SWAP 테너별 커브리스크를 가공합니다. / FIC_CURVE_RISK'},

    'CCY_BOOK': {'API': 'calc_close_spot', 'CLASS_NAME': 'CalcCloseSpot', 'DESCRIPTION': 'SPOT BOOK 계산을 진행합니다. / FIC_SWAP_BOOK'},
    'CCY_VALUE': {'API': 'calc_fwd_ccy', 'CLASS_NAME': 'CalcFwdCcy', 'DESCRIPTION': '선물환 평가 및 포지션을 계산합니다 / FIC_SWAP_VALUE'},

    'EQUITY_BOOK': {'API': 'close_eqty', 'CLASS_NAME': 'CloseEqty', 'DESCRIPTION': '주식 BOOK 계산을 진행합니다. / FIC_EQUITY_BOOK'},
    'CP_FUNDING':  {'API': 'close_cp_funding', 'CLASS_NAME': 'CloseCpFunding', 'DESCRIPTION': 'CP 조달을 계산합니다. / FIC_CP_FUNDING_BOOK'},
    'VBOND': {'API': 'calc_funding', 'CLASS_NAME': 'CalcFunding', 'DESCRIPTION': '가상채권 BOOK 계산을 진행합니다. / FIC_FUNDING_BOOK'},
    'COST_PL':  {'API': 'calc_pl_cost', 'CLASS_NAME': 'CalcPlCost', 'DESCRIPTION': '대차비용 등 기타손익을 계산. / FIC_PL_COST'},
    'ETC': {'API': 'calc_etc', 'CLASS_NAME': 'CalcEtc', 'DESCRIPTION': '기타 작업을 진행합니다.'},
    'BIZ_CASH_FLOW': {'API': 'calc_biz_one_cash_flow', 'CLASS_NAME': 'CalcBizOneCashFlow', 'DESCRIPTION': '비즈원 기반으로 CASH FLOW를 불러옵니다 / TEST_CASH_FLOW'},

    'ELS_CALL_SCHEDULE':  {'API': 'calc_els_call_schedule', 'CLASS_NAME': 'CalcElsCallSchedule', 'DESCRIPTION': 'ELS 조기상환 스케쥴 계산 / DASH_VBOND_LIST'},
    'RATE_EXP': {'API': 'calc_mkt_rate_exp', 'CLASS_NAME': 'CalcMktRateExp', 'DESCRIPTION': '테너를 확장한여 가상금리를 가공합니다. / MMKT_RATE_EXP'},
    'PV01': {'API': 'calc_pv01', 'CLASS_NAME': 'CalcPv01', 'DESCRIPTION': '각 TENOR 마다 PV01값을 계산합니다. / MMKT_RATE_PV01'},
    'CCY_BASIS_SLOPE': {'API': 'get_ccy_basis_slope', 'CLASS_NAME': 'GenCcyBasisSlope', 'DESCRIPTION': 'CCY BASIS RATE을 조합하여 가공합니다.'},
    'STAT_DATA': {'API': 'calc_stat_data', 'CLASS_NAME': 'CalcStatData', 'DESCRIPTION': '통계치 데이터를 가공합니다.'},

    'CURVE_BOND_RISK':  {'API': 'close_curve_risk_bond', 'CLASS_NAME': 'CloseCurveRiskBond', 'DESCRIPTION': '채권의 테너별 커브리스크를 가공합니다. / FIC_CURVE_RISK'},
    'CURVE_ETC_RISK':  {'API': 'close_curve_risk_etc', 'CLASS_NAME': 'CloseCurveRiskEtc', 'DESCRIPTION': 'fx,rp 등 기타 테너별 커브리스크를 가공합니다. / FIC_CURVE_RISK'},
    'BOND_ANALYTICS':  {'API': 'close_analytics', 'CLASS_NAME': 'CloseAnalytics', 'DESCRIPTION': 'BOND Analytics YTM, TR 등 계산. / FIC_BOND_ANALYTICS'},
    'THETA':  {'API': 'close_carry_morning', 'CLASS_NAME': 'CloseCarryMorning', 'DESCRIPTION': 'THETA 계산. / FIC_THETA'}
}

task_dependencies = {
    'TRADE_INFO': [],
    'CPN_SCHEDULE': ['TRADE_INFO'],
    'BOND_BOOK': ['TRADE_INFO', 'CPN_SCHEDULE'],

    'SWAP_VALUE_ETC': ['SWAP_BOOK'],
    'CCP_ADJUSTMENT': ['SWAP_VALUE_ETC'],
    'SWAP_VALUE': [],
    'SWAP_BOOK': ['CPN_SCHEDULE', 'SWAP_VALUE'],
    'SWAP_BOOK_UPDATE': ['SWAP_BOOK','SWAP_VALUE_ETC'],
    'SWAP_RISK': ['SWAP_VALUE'],

    'CCY_BOOK': ['TRADE_INFO', 'SWAP_BOOK', 'BOND_BOOK'],
    'CCY_VALUE': ['TRADE_INFO', 'CCY_BOOK'],

    'EQUITY_BOOK': [],
    'CP_FUNDING': ['VBOND'],
    'VBOND': [],
    'COST_PL': [],
    'ETC': ['CPN_SCHEDULE'],
    'BIZ_CASH_FLOW': [],

    'ELS_CALL_SCHEDULE': [],

    'RATE_EXP': [],
    'PV01': ['RATE_EXP'],
    'CCY_BASIS_SLOPE': ['RATE_EXP', 'PV01'],
    'STAT_DATA': ['RATE_EXP','CCY_BASIS_SLOPE','PV01'],

    #병렬처리는 최대한 직렬로 돌아가도록
    'CURVE_BOND_RISK': ['BOND_BOOK', 'SWAP_RISK', 'CCY_VALUE'],
    'CURVE_ETC_RISK': ['CP_FUNDING', 'VBOND', 'CURVE_BOND_RISK'],

    'BOND_ANALYTICS': ['CURVE_ETC_RISK'],
    'THETA': ['BOND_ANALYTICS']
}