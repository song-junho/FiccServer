

DB_CONN_IP = {
    'DEV': {
        'HOST': '128.17.11.29', 'POST': 1521, 'NAME': 'RMS02'
    },
    'OP': {
        'HOST': '128.1.10.67', 'POST': 1529, 'NAME': 'RMS01'
    }
}


MAPPING_TABLE = {
    'FIC_EQTY_INFO': ['FIC_EQTY_INFO_5' ,'A' ,'<' ,''],
    'FIC_EQTY_TRADE': ['FIC_EQTY_TRADE_5' ,'A' ,'<' ,''],
    'STAT_FWD_SPREAD': ['STAT_FWD_SPREAD_5', 'W', '<', ''],
    'FIC_EQTY_BOOK': ['FIC_EQTY_BOOK_5' ,'W' ,'<' ,'TDATE'],
    'FIC_EQTY_VALUE': ['FIC_EQTY_VALUE_5' ,'W' ,'<' ,'TDATE'],
    'FIC_CASH_FLOW': ['FIC_CASH_FLOW_5' ,'W' ,'<' ,'TDATE'],
    'FIC_BOND_BOOK': ['FIC_BOND_BOOK_5' ,'W' ,'<' ,'TDATE'],
    'FIC_SWAP_BOOK': ['FIC_SWAP_BOOK_5' ,'W' ,'<' ,'TDATE'],
    'FIC_CCY_BOOK': ['FIC_CCY_BOOK_5' ,'W' ,'<' ,'TDATE'],
    'FIC_CCY_TRADE': ['FIC_CCY_TRADE_5' ,'A' ,'<' ,''],
    'FIC_CCY_TRADE_ID': ['FIC_CCY_TRADE_ID_5' ,'W' ,'<' ,'TDATE'],
    'FIC_BOND_CPN': ['FIC_BOND_CPN_5' ,'A' ,'<' ,''],
    'FIC_SWAP_VALUE': ['FIC_SWAP_VALUE_5' ,'W' ,'<=' ,'TDATE'],
    'STAT_RATE_DATA': ['STAT_RATE_DATA_5' ,'W' ,'<' ,'TDATE'],
    'STAT_RATE_TR_DATA': ['STAT_RATE_TR_DATA_5' ,'W' ,'<' ,'TDATE'],
    'STAT_RATE_DATA_STATISTICS': ['STAT_RATE_DATA_STATISTICS_5' ,'W' ,'<' ,'TDATE'],
    'STAT_RATE_TR_DATA_STATISTICS': ['STAT_RATE_TR_DATA_STATISTICS_5' ,'W' ,'<' ,'TDATE'],
    'TEST_CASH_FLOW': ['TEST_CASH_FLOW_5' ,'W' ,'<' ,'DEALDATE'],
    'FIC_FX_POSITION': ['FIC_FX_POSITION_5' ,'W' ,'<' ,'TDATE'],
    'TEST_RATE_SPREAD': ['TEST_RATE_SPREAD_5' ,'W' ,'<' ,'TDATE'],
    'FIC_CASH_FLOW_FUNDING': ['FIC_CASH_FLOW_FUNDING_5' ,'W' ,'<' ,'TDATE'],
    'FIC_PL_ADJUST': ['FIC_PL_ADJUST_5' ,'W' ,'<' ,'TDATE'],
    'STAT_FWD_SPREAD_STAT': ['STAT_FWD_SPREAD_STAT_5' ,'W' ,'<' ,'TDATE'],
    # 'IF_BOND_DATA': ['IF_BOND_DATA_5' ,'W' ,'<=' ,'TDATE'],
    'FIC_BOND_INFO': ['FIC_BOND_INFO_5' ,'A' ,'<=' ,''],
    'FIC_BOND_TRADE': ['FIC_BOND_TRADE_5' ,'A' ,'<=' ,''],
    'FIC_FUNDING_SPOT': ['FIC_FUNDING_SPOT_5' ,'W' ,'<' ,'TDATE'],
    'FIC_FUNDING_HOUSE': ['FIC_FUNDING_HOUSE_5' ,'W' ,'<' ,'TDATE'],
    'FIC_SWAP_SCHEDULE': ['FIC_SWAP_SCHEDULE_5' ,'A' ,'<=' ,''],
    'FIC_FUNDING_BOOK': ['FIC_FUNDING_BOOK_5' ,'W' ,'<' ,'TDATE'],
    'FIC_CURVE_RISK': ['FIC_CURVE_RISK_5' ,'W' ,'<=' ,'TDATE'],
    'MMKT_RATE_EXP': ['MMKT_RATE_EXP_5' ,'W' ,'<' ,'TDATE'],
    'MMKT_RATE_PV01': ['MMKT_RATE_PV01_5' ,'W' ,'<' ,'TDATE'],
    'MMKT_RATE_SELF': ['MMKT_RATE_SELF_5' ,'W' ,'<' ,'TDATE'],
    'FIC_SERVER_LOG': ['FIC_SERVER_LOG_5' ,'A' ,'<' ,''],
    'FIC_BUTTERFLY_STAT': ['FIC_BUTTERFLY_STAT_5' ,'W' ,'<' ,'TDATE'],
    'FIC_RAW_STAT': ['FIC_RAW_STAT_5' ,'W' ,'<' ,'TDATE'],
    'FIC_SPREAD_STAT': ['FIC_SPREAD_STAT_5' ,'W' ,'<' ,'TDATE'],
    'FIC_CCY_VALUE': ['FIC_CCY_VALUE_5' ,'W' ,'<' ,'TDATE'],
    'FIC_THETA': ['FIC_THETA_5' ,'W' ,'<=' ,'TDATE'],
    'FIC_BOND_ANALYTICS': ['FIC_BOND_ANALYTICS_5' ,'W' ,'<' ,'TDATE'],

}

