from server.lib.sub_module import easily_used, kp_curve
import pandas as pd
import server
from server.lib import easily_used
import numpy as np
from server.db.query_pkg.fic_numeric_pack import FicNumericPack
from server.db.ficc_sql import execute
from server.lib.sub_module import MDateHandler
from server.lib.sub_module.types import BondCpnDataFrame

def get_bb_list(cutoff_type):
    '''
    Parameters
    -------------
    cutoff_type: 'ALL', 'WITHOUT_CUTOFF', 'CUTOFF'
      'NONE': list without cutoff data
      'CUTOFF': list only with cutoff data
      'ALL': list all data
    return
    -------------
    pd.DataFrame: columns = ticker
    '''

    df_data = easily_used.bb_loader_list()
    if cutoff_type == 'ALL':
        df = df_data
    elif cutoff_type == 'WITHOUT_CUTOFF':
        df = df_data[df_data.cutoff == 0]
    elif cutoff_type == 'CUTOFF':
        df = df_data[df_data.cutoff != 0]

    return df

def get_equity_list():
    df_data = easily_used.bb_equity_list()
    return df_data

def get_fx_opt_list():
    df_data = easily_used.bb_fx_opt_list()
    return df_data

def get_tsy_fut_list():
    df_data = easily_used.bb_tsy_fut_list()
    return df_data

def get_cds_list():
    df_data = easily_used.cds_list()
    return df_data

def get_bond_list(tdate, cpn_type='FIXED', fill_empty=False):
    dict_typ_source = {'FIXED': 'CBBT', 'FLOATING': 'BVAL', 'VARIABLE': 'CBBT'}
    if fill_empty == False:
        df_data = easily_used.bb_bond_list(tdate, cpn_type, dict_typ_source[cpn_type])
    else:
        df_data = easily_used.bb_bond_list_is_empty(tdate, cpn_type, dict_typ_source[cpn_type])
    return df_data

def make_krw_bond_vrate(tdate):
    '''
    :param tdate: 8 digit date str
    ----------------
    this function make krw bond sector rate and update fic_curve_vrate_new table
    '''
    df_mkt = easily_used.bond_curve_list(tdate)
    df_tenor = easily_used.vrate_tenor()

    df_mkt.index = [easily_used.tenor_to_day(tenor) for tenor in df_mkt.tenor_name]
    df_tenor.index = [easily_used.tenor_to_day(tenor) for tenor in df_tenor.tenor]

    set_sectors = set(df_mkt.curve_id)
    for sector in set_sectors:
        series_sector = df_mkt[df_mkt.curve_id == sector]
        df_tenor[sector] = series_sector.mid

    df_tenor = df_tenor.interpolate(method='index', limit_direction='both')

    df_mkt.index = df_mkt.tenor_name
    df_tenor.index = df_tenor.tenor

    for sector in set_sectors:
        temp_df = pd.DataFrame(data=[], index=df_tenor.index,
                               columns=['TDATE', 'CCY', 'CCY2', 'RATETYPE', 'CURVEID', 'RATEID', 'TENORNM', 'RATE'])
        temp_df.loc[:, 'TDATE':'CURVEID'] = df_mkt[df_mkt.curve_id == sector].loc[:, 'tdate':'curve_id'].iloc[0,
                                            :].values
        temp_df.loc[:, 'RATETYPE'] = 'BOND_SECTOR'
        temp_df.loc[:, 'TENORNM'] = temp_df.index
        temp_df.loc[:, 'RATEID'] = temp_df.loc[:, 'CURVEID'] + temp_df.loc[:, 'TENORNM']
        temp_df.loc[:, 'RATE'] = df_tenor.loc[:, sector]

        easily_used.del_fic_curve_vrate_new(tdate, sector)
        easily_used.insert_many('FIC_CURVE_VRATE_NEW', temp_df)
    return df_tenor


def make_kp_bond_vrate(tdate):
    '''
    :param tdate: 8 digit date str
    ----------------
    this function make krw bond sector rate and update fic_curve_vrate_new table
    '''
    curve = kp_curve.KpCurve(tdate)

    df_tenor = easily_used.vrate_tenor(ccy='USD')
    df_tenor.index = df_tenor.tenor
    dict_sector = {'KPKEXIM': "EIBKOR", 'KPKDB': "KDB"}

    for sector, sector_nm in dict_sector.items():
        temp_df = pd.DataFrame(data=[], index=df_tenor.index,
                               columns=['TDATE', 'CCY', 'CCY2', 'RATETYPE', 'CURVEID', 'RATEID', 'TENORNM', 'RATE'])
        temp_df.loc[:, 'TDATE':'RATETYPE'] = [tdate, 'USD', 'USD', 'BOND_KP']
        temp_df.loc[:, 'CURVEID'] = sector
        temp_df.loc[:, 'TENORNM'] = temp_df.index
        temp_df.loc[:, 'RATEID'] = temp_df.loc[:, 'CURVEID'] + temp_df.loc[:, 'TENORNM']
        temp_df.loc[:, 'RATE'] = [curve.get_issuer_ytm_linear(sector_nm, easily_used.tenor_to_day(tenor)) for tenor in
                                  temp_df.index]

        easily_used.del_fic_curve_vrate_new(tdate, sector)
        easily_used.insert_many('FIC_CURVE_VRATE_NEW', temp_df)
    return df_tenor


def upload_data(df, tp=None):
    '''
    :param df: return from get_data with BloombergClient method
    :param tp:
    -----------
    '''

    list_columns = ['tdate', 'time_cutoff_tz', 'name', 'source', 'field', 'update_time', 'pipe_line', 'value']
    list_update_columns = ['tdate', 'cutoff_time', 'ticker', 'source', 'field', 'update_time', 'pipe_line', 'value']
    df = df.reindex(columns=list_columns)
    df.columns = list_update_columns
    server.lib.easily_used.insert_many("FIC_BLOOMBERG_DATA", df)

    return 0

def update_fx_opt_data(tdate, df):
    """
    Update FX Option Data
    :param tdate:
    :param df:
    :return:
    """

    df_temp = df[['tdate', 'name', 'value']].reset_index(drop=True).copy()
    df_temp['fx_id'] = df_temp['name'].str[:6]
    df_temp['temp'] = df_temp['name'].str.slice(6)

    df_temp.loc[df_temp['temp'] == 'V3M', 'opt_type'] = 'ATM'
    df_temp.loc[df_temp['temp'] == '25R3M', 'opt_type'] = 'RR'
    df_temp.loc[df_temp['temp'] == '25B3M', 'opt_type'] = 'BF'

    df_temp = df_temp.rename(columns={'value':'val'})
    df_temp = df_temp[['tdate', 'fx_id', 'opt_type', 'val']]

    query = f'''
    delete from FIC_FX_OPT_DATA where tdate>= '{tdate}' and  tdate<='{tdate}'
    '''
    execute(query)

    server.lib.easily_used.insert_many("FIC_FX_OPT_DATA", df_temp)


def update_cds_data(tdate, df):
    """
    Update FX Option Data
    :param tdate:
    :param df:
    :return:
    """

    df_temp = df[['tdate', 'cds_id', 'value']].reset_index(drop=True).copy()

    query = f'''
    delete from FIC_CDS_DATA where tdate>= '{tdate}' and  tdate<='{tdate}'
    '''
    execute(query)

    server.lib.easily_used.insert_many("FIC_CDS_DATA", df_temp)


def update_tsy_fut_info(df_tsy_fut):
    """
    Update TSY FUture DATA
    :param tdate:
    :param df:
    :return:
    """

    df = df_tsy_fut.copy()
    df = df.rename(columns={'fut_cur_gen_ticker': 'uly_ticker'})
    df = df[['trf_id', 'contract_type', 'ticker', "uly_ticker"]]

    query = f'''
    delete from FIC_TSY_FUTURE_INFO
    '''
    execute(query)

    server.lib.easily_used.insert_many("FIC_TSY_FUTURE_INFO", df)


def update_tsy_fut_data(tdate, df, df_tsy_fut):
    """
    Update TSY FUture DATA
    :param tdate:
    :param df:
    :return:
    """

    df_merge = pd.merge(left=df, right=df_tsy_fut, on='ticker', how='left')
    df_merge = df_merge.rename(columns={'px_last':'price', 'px_volume':'volume'})
    df_merge = df_merge.drop(columns=['fut_cur_gen_ticker', 'ticker'])
    df_merge['tdate'] = tdate

    query = f'''
    delete from FIC_TSY_FUTURE_MKT_DATA where tdate>= '{tdate}' and  tdate<='{tdate}'
    '''
    execute(query)

    server.lib.easily_used.insert_many("FIC_TSY_FUTURE_MKT_DATA", df_merge)

def update_tsy_fut_ctd_data(tdate, df_0, df_1, df_tsy_fut):
    """
    Update TSY FUture DATA
    :param tdate:
    :param df:
    :return:
    """

    df_0['fut_cur_gen_ticker'] = df_0['fut_cur_gen_ticker'].apply(lambda x: x.split(' Comdty')[0])

    df_merge = pd.merge(left=df_0, right=df_1, on='fut_ctd_cusip', how='left')
    df_merge = pd.merge(left=df_merge, right=df_tsy_fut, on='fut_cur_gen_ticker', how='left')
    df_merge = df_merge.rename(columns={'fut_cur_gen_ticker': 'uly_ticker'
                                        , 'fut_notice_first': 'fnd'
                                        , 'fut_dlv_dt_last': 'ldd'
                                        , 'fut_ctd': 'ctd_ticker'
                                        , 'fut_cnvs_factor': 'ctd_cf'
                                        , 'yld_ytm_mid': 'ctd_ytm'
                                        , 'px_last': 'ctd_price'
                                        , 'px_dirty_mid': 'ctd_price_dirty'
                                        , 'cpn': 'ctd_cpn'
                                        , 'maturity': 'ctd_mty_date'
                                        , 'fut_ctd_net_basis': 'ctd_net_basis'
                                        })

    df_merge['fnd'] = df_merge['fnd'].apply(lambda x: x.strftime('%Y%m%d'))
    df_merge['ldd'] = df_merge['ldd'].apply(lambda x: x.strftime('%Y%m%d'))
    df_merge['ctd_mty_date'] = df_merge['ctd_mty_date'].apply(lambda x: x.strftime('%Y%m%d'))

    # USD 32digit
    usd_index = df_merge[df_merge['trf_id'].str.contains('USD')].index
    df_merge.loc[usd_index, "ctd_net_basis"] = df_merge.loc[usd_index, "ctd_net_basis"] / 32

    df_merge = df_merge.drop(columns=['fut_ctd_cusip', 'ticker'])
    df_merge['tdate'] = tdate

    query = f'''
    delete from FIC_TSY_FUTURE_CTD_DATA where tdate>= '{tdate}' and  tdate<='{tdate}'
    '''
    execute(query)

    server.lib.easily_used.insert_many("FIC_TSY_FUTURE_CTD_DATA", df_merge)

def update_mmkt_rate_raw(tdate, typ='ALL'):
    '''
    :param tdate: 8 digit str
    :param typ: ['ALL', 'CUTOFF', 'WITHOUT_CUTOFF']
    get data from fic_bloomberg_data

    '''
    df_raw = easily_used.get_bloomberg_data(tdate, typ)
    df_mapping = get_bb_list(typ)
    df_mapping[['ticker', 'source', 'index']] = df_mapping['bbticker'].apply(lambda x: pd.Series(x.split(' ', 2)))

    df_merge = pd.merge(df_raw, df_mapping, on='ticker', how='right', suffixes=('','_r'))
    df_merge = df_merge.dropna(subset=['value'])
    df_merge['adj_value'] = df_merge['value'] * df_merge['unit']

    table_filter_columns = ['tdate', 'ccy', 'ccy2', 'ratetype', 'curveid', 'rateid', 'tenornm', 'reltenornm',
                            'adj_value', 'adj_value', 'adj_value', 'source']
    mmkt_rate_raw_column = ['tdate', 'ccy', 'ccy2', 'rate_type', 'curve_id', 'rate_id', 'tenor_name', 'rel_tenor_name',
                            'mid', 'bid', 'ask', 'contrib']

    df_merge = df_merge.reindex(columns=table_filter_columns)

    df_merge.columns = mmkt_rate_raw_column

    df_merge = make_unique_dataframe(df_merge, 'rate_id')
    #delete and insert data
    easily_used.del_rate_raw(tdate, df_merge.rate_id)
    easily_used.insert_many('mmkt_rate_raw', df_merge)

    return 0

def update_mmkt_ccy_basic(tdate, typ='ALL'):
    '''
    :param tdate: 8 digit str
    :param typ: ['ALL', 'CUTOFF', 'WITHOUT_CUTOFF']
    get data from fic_bloomberg_data

    '''
    df_raw = easily_used.get_bloomberg_data(tdate, typ)
    df_mapping = easily_used.bb_loader_basic_list()
    df_mapping[['ticker', 'source', 'index']] = df_mapping['bbticker'].apply(lambda x: pd.Series(x.split(' ', 2)))

    df_merge = pd.merge(df_raw, df_mapping, on='ticker', how='right', suffixes=('','_r'))
    df_merge = df_merge.dropna(subset=['value'])
    df_merge['adj_value'] = df_merge['value'] * df_merge['unit']

    table_filter_columns = ['tdate', 'ccy', 'ccy2', 'adj_value', 'source']
    mmkt_rate_raw_column =  ['tdate', 'ccy', 'ccy2', 'basic', 'contrib']

    df_merge = df_merge.reindex(columns=table_filter_columns)

    df_merge.columns = mmkt_rate_raw_column

    #delete and insert data
    easily_used.del_mmkt_ccy_basic(tdate)
    easily_used.insert_many('mmkt_ccy_basic', df_merge)

    return 0

def update_mmkt_bl_bond_yield(tdate, typ):
    '''
    :param tdate: 8 digit str
    :param typ: ['ALL', 'CUTOFF', 'WITHOUT_CUTOFF']
    get data from fic_bloomberg_data

    '''
    df_raw = easily_used.get_bloomberg_data(tdate)
    df_mapping = get_bond_list(tdate, typ)
    df_mapping[['ticker', 'source', 'index']] = df_mapping['bbticker'].str.replace('@', ' ').apply(lambda x: pd.Series(x.split(' ', 2)))

    df_merge = pd.merge(df_raw, df_mapping, on='ticker', how='right', suffixes=('','_r'))
    df_merge = df_merge.dropna(subset=['value', 'rn'])
    table_filter_columns = ['tdate', 'ticker', 'source', 'field', 'value', 'bm_rate', 'yield']
    mmkt_rate_raw_column = ['tdate', 'bond_code', 'source', 'field', 'value', 'bm_rate', 'yield']

    df_merge = df_merge.reindex(columns=table_filter_columns)

    df_merge.columns = mmkt_rate_raw_column

    #delete and insert data
    easily_used.del_mmkt_bl_bond_yield(tdate, typ)
    easily_used.insert_many('mmkt_bl_bond_yield', df_merge)

    return 0

def update_mmkt_equity(tdate):
    '''
    :param tdate: 8 digit str
    :param typ: ['ALL', 'CUTOFF', 'WITHOUT_CUTOFF']
    get data from fic_bloomberg_data

    '''
    df_raw = easily_used.get_bloomberg_data(tdate)
    df_mapping = easily_used.bb_equity_list()
    df_mapping[['ticker', 'source', 'index']] = df_mapping['bbticker'].str.replace('@', ' ').apply(lambda x: pd.Series(x.split(' ', 2)))

    df_merge = pd.merge(df_raw, df_mapping, on='ticker', how='left', suffixes=('','_r'))
    df_group_raw = df_merge.pivot_table(index=['ticker', 'source_r', 'index', 'id_isin', 'name'], columns='field', values='value', aggfunc='first').reset_index()
    df_group_raw.columns = list(map(lambda x: x.lower(), df_group_raw.columns))

    table_filter_columns = easily_used.get_table_columns('MMKT_EQUITY')
    mmkt_rate_raw_column = easily_used.get_table_columns('MMKT_EQUITY')

    df_target = df_group_raw.reindex(columns=table_filter_columns)
    df_target['trade_date'] = tdate
    df_target['exch_code'] = df_group_raw['source_r']
    df_target['security_typ'] = df_group_raw['index']
    df_target.columns = mmkt_rate_raw_column

    #delete and insert data
    easily_used.del_mmkt_equity(tdate)
    easily_used.insert_many('mmkt_equity', df_target)

    return 0


def gen_std_bond(tdate, is_next_date):
    issue_year_list = [3, 5, 10, 20, 30, 50]

    if is_next_date == False:
        target_date = tdate
    else:
        target_date = easily_used.curve_change_date(tdate, True)

    union_tenor = easily_used.vrate_tenor(instrument='BOND')
    krwtsy_list = easily_used.get_krwtsy_list(target_date)
    krwtsy_list['issue_date'] = [pd.to_datetime(x) for x in krwtsy_list['issue_date']]
    krwtsy_list['mty_date'] = [pd.to_datetime(x) for x in krwtsy_list['mty_date']]
    krwtsy_list['issue_year'] = [y.year - x.year for x, y in zip(krwtsy_list['issue_date'], krwtsy_list['mty_date'])]

    date_cls = easily_used.get_date_cls('KRW')

    start_date = pd.to_datetime(target_date)
    end_date = pd.to_datetime(start_date)
    for i, tenor in union_tenor.iterrows():
        start_date = end_date
        end_date = date_cls.tenor_add(pd.to_datetime(target_date), tenor.tenor, 0)

        for j, bond in krwtsy_list.iterrows():
            if bond.mty_date > start_date and bond.mty_date <= end_date:
                tenor_month = easily_used.tenor_to_month(tenor.tenor)

                if tenor_month <= 36:
                    if bond.issue_year == 3 or bond.issue_year == 5:
                        union_tenor.loc[i, 'bond_code'] = bond.bond_code
                        union_tenor.loc[i, 'bond_name'] = bond.bond_name
                        union_tenor.loc[i, 'mty_date'] = bond.mty_date
                elif tenor_month <= 60:
                    if bond.issue_year == 5:
                        union_tenor.loc[i, 'bond_code'] = bond.bond_code
                        union_tenor.loc[i, 'bond_name'] = bond.bond_name
                        union_tenor.loc[i, 'mty_date'] = bond.mty_date

                elif tenor_month <= 120:
                    if bond.issue_year == 10:
                        union_tenor.loc[i, 'bond_code'] = bond.bond_code
                        union_tenor.loc[i, 'bond_name'] = bond.bond_name
                        union_tenor.loc[i, 'mty_date'] = bond.mty_date

                elif tenor_month <= 240:
                    if bond.issue_year == 20:
                        union_tenor.loc[i, 'bond_code'] = bond.bond_code
                        union_tenor.loc[i, 'bond_name'] = bond.bond_name
                        union_tenor.loc[i, 'mty_date'] = bond.mty_date

                elif tenor_month <= 360:
                    if bond.issue_year == 30:
                        union_tenor.loc[i, 'bond_code'] = bond.bond_code
                        union_tenor.loc[i, 'bond_name'] = bond.bond_name
                        union_tenor.loc[i, 'mty_date'] = bond.mty_date

                elif tenor_month <= 600:
                    if bond.issue_year == 50:
                        union_tenor.loc[i, 'bond_code'] = bond.bond_code
                        union_tenor.loc[i, 'bond_name'] = bond.bond_name
                        union_tenor.loc[i, 'mty_date'] = bond.mty_date

    union_tenor['tdate'] = tdate
    union_tenor['curve_id'] = 'KRWTSY'
    union_tenor['curve'] = 'Y'
    union_tenor = union_tenor.reindex(
        columns=['tdate', 'curve_id', 'bond_code', 'bond_name', 'mty_date', 'tenor', 'curve'])
    union_tenor = union_tenor.dropna(subset=['bond_code'])
    return union_tenor

def upload_fic_std_bond(tdate):
    std_curve = gen_std_bond(tdate, False)
    next_curve = gen_std_bond(tdate, True)

    df_upload = pd.merge(std_curve, next_curve, on=['tdate','curve_id','bond_code','bond_name','mty_date'], how='outer', suffixes=('','_next'))
    df_upload = df_upload.fillna({'tenor': df_upload['tenor_next']})
    df_upload = df_upload.fillna('N')
    df_upload = df_upload.reindex(columns=['tdate','curve_id','bond_code','bond_name','mty_date','tenor','curve','curve_next'])
    df_upload.columns = easily_used.get_table_columns('FIC_STD_BOND')
    df_upload['mty_date'] = [x.strftime("%Y%m%d") for x in df_upload['mty_date']]

    easily_used.del_fic_std_bond(tdate)
    easily_used.insert_many('FIC_STD_BOND', df_upload)

    query = \
        f'''
        update FIC_STD_BOND a
        set a.bond_name = (
            select b.bond_name 
            from fic_bond_info b
            where 1=1
            and b.bond_code = a.bond_code
            )
        where 1=1
        and a.tdate = '{tdate}'
        '''
    execute(query)
    return 0

#test
def hypo_bond_schedule(issue_date, mty_date):
    ccy = 'KRW'
    date_cls = easily_used.get_date_cls('KRW')

    df_cpn_date = MDateHandler().get_bond_cpn_date_2(
        date_cls,
        pd.to_datetime(issue_date),
        pd.to_datetime(mty_date),
        2,
        0,
        6
    )

    df_cpn_date.rename(
        columns={
            'cpnfixdate': 'fixing_date',
            'cpnstartdate': 'start_date',
            'cpnenddate': 'end_date',
            'cpndate': 'pay_date'
        }, inplace=True)

    df_cpn_date.loc[:, 'bond_code'] = 'none'
    df_cpn_date.loc[:, 'rate_id'] = 'fixed'
    df_cpn_date.loc[:, 'day_cnt_basis'] = 5
    df_cpn_date.loc[:, 'mult_margin'] = 1
    df_cpn_date.loc[:, 'add_margin'] = 0
    df_cpn_date.loc[:, 'fixing_rate'] = 0
    arr = np.array([FicNumericPack().getinterval(pd.to_datetime(issue_date), x) for x in df_cpn_date['pay_date']])
    df_cpn_date.loc[:, 'pay_len'] = arr
    df_cpn_date.loc[:, 'cpn_freq'] = 2

    return BondCpnDataFrame(df_cpn_date)


def get_ytm_by_curve_and_sche(settle_date, bond_cpn, dcf_curve, freq) -> float:
    '''
    :param settle_date: datetime
    bond_cpn: BondCpnDataFrame
    '''
    pv = 0
    for i, row in bond_cpn.iterrows():
        if row.pay_date > pd.to_datetime(settle_date):
            pv += (row.fixing_rate + row.add_margin) * row.cpncvg * dcf_curve.get_dcf(row.pay_date)
    pv += dcf_curve.get_dcf(row.pay_date)
    return pv


def get_price_by_ytm(settle_date, bond_cpn, freq, ytm):
    date_cls = easily_used.get_date_cls('KRW')
    if len(bond_cpn) == 0:
        return 0

    tau = (bond_cpn.iloc[0].pay_date - pd.to_datetime(settle_date)) / (
            bond_cpn.iloc[0].pay_date - date_cls.month_add(bond_cpn.iloc[0].pay_date, -12 / freq, 0))

    short_term_discount = 1 / (1 + ytm * tau / freq)

    comp = -1
    cash_pv_amt = 0
    for i, row in bond_cpn.iterrows():
        comp += 1
        cash_pv_amt += (row.fixing_rate + row.add_margin) * row.cpncvg / (1 + ytm / freq) ** comp
    cash_pv_amt += 1 / (1 + ytm / freq) ** comp

    return cash_pv_amt * short_term_discount


def ytm_loop(settle_date, bond_cpn, dcf_curve, init_ytm):
    ytm = init_ytm
    freq = 2
    if len(bond_cpn) == 1:
        freq = 1

    bond_cpn.fixing_rate = ytm

    price = get_ytm_by_curve_and_sche(settle_date, bond_cpn, dcf_curve, 2)
    pv = get_price_by_ytm(settle_date, bond_cpn, freq, ytm)

    delta = get_price_by_ytm(settle_date, bond_cpn, freq, ytm + 0.0001) - pv
    ytm = ytm + 0.0001 * (price - pv) / delta

    return ytm


def get_par_bond_ytm(settle_date, bond_cpn, dcf_curve, init_ytm):
    ytm = ytm_loop(settle_date, bond_cpn, dcf_curve, init_ytm)
    while abs(init_ytm - ytm) >= 0.00001:
        init_ytm = ytm
        ytm = ytm_loop(settle_date, bond_cpn, dcf_curve, init_ytm)

    return ytm

def gen_krwtsyr_rate(value_date):
    dcf_curve = server.api.get_curve('KRWTSYR', value_date)
    date_cls = easily_used.get_date_cls('KRW')
    df_tenor = easily_used.get_union_tenor()
    temp_df = pd.DataFrame(data=[], index=range(len(df_tenor)),
                           columns=['TDATE', 'CCY', 'CCY2', 'RATE_TYPE', 'CURVE_ID', 'RATE_ID', 'TENOR_NAME',
                                    'REL_TENOR_NAME', 'MID', 'BID', 'ASK'])

    for i, row in df_tenor.iterrows():
        bond_cpn = hypo_bond_schedule(value_date,
                                      date_cls.tenor_add(pd.to_datetime(value_date), row['tenor'], 0).strftime(
                                          '%Y%m%d'))
        ytm = get_par_bond_ytm(value_date, bond_cpn, dcf_curve, 0)

        temp_df.loc[i, 'TDATE'] = value_date
        temp_df.loc[i, 'CCY'] = 'KRW'
        temp_df.loc[i, 'CCY2'] = 'KRW'
        temp_df.loc[i, 'RATE_TYPE'] = 'BOND'
        temp_df.loc[i, 'CURVE_ID'] = 'KRWTSYR'
        temp_df.loc[i, 'RATE_ID'] = temp_df.loc[i, 'CURVE_ID'] + row['tenor']
        temp_df.loc[i, 'TENOR_NAME'] = row['tenor']
        temp_df.loc[i, 'REL_TENOR_NAME'] = 'N'
        temp_df.loc[i, 'MID':] = round(ytm, 5)

    easily_used.del_mmkt_rate_self(value_date, 'KRWTSYR')
    easily_used.insert_many('mmkt_rate_self', temp_df)

    return 0

def make_unique_dataframe(df, key_col):
    #key_col에 해당하는 중복된 값 추출
    duplicated_keys = df[key_col][df.duplicated(key_col, keep=False)].unique()

    if len(duplicated_keys) == 0:
        return df

    removed_rows = []

    for key in duplicated_keys:
        rows = df[df[key_col] == key]
        keep_idx = np.random.choice(rows.index)
        drop_rows = rows.drop(index=keep_idx)
        removed_rows.append(drop_rows)

    kept_df = df.drop(pd.concat(removed_rows).index)
    removed_df = pd.concat(removed_rows)

    return kept_df #,removed_df