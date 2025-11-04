from server.lib.sub_module import easily_used, m_multiprocess
from server.lib.excel_report import *
import xlwings as xw

def sql_typer(col_name, vals):
    if np.isscalar(vals):
        return f"and {col_name} = '{vals}'"

    if len(vals) == 1:
        return f"and {col_name} = '{vals[0]}'"

    return f'and {col_name} in {tuple(vals)}'


def read_mmkt(ccy, curve_id, tenor_name, start_date, end_date=None):
    if np.isscalar(curve_id):
        curve_id = [curve_id]
    conn = easily_used.create_connection()
    q_ = list()
    for i in range(len(curve_id)):
        if end_date is None:
            query = f'''
            select tdate, curve_id, tenor_name, mid from mmkt_rate
            where 1=1
            and tdate ='{start_date}'
            {sql_typer('curve_id', curve_id[i])}
            {sql_typer('tenor_name', tenor_name)}
            '''
        else:
            query = f'''
            select tdate, curve_id, tenor_name, mid as value from mmkt_rate
            where 1=1
            and tdate >'{start_date}' and tdate <='{end_date}'
            {sql_typer('curve_id', curve_id[i])}
            {sql_typer('tenor_name', tenor_name)}
        '''
        q_.append(pd.read_sql(query, conn))
    conn.close()

    df = pd.concat(q_)
    df.columns = [x.lower() for x in df.columns]

    df = df[df['tdate'] != '20250506']  # 2025.05.06이 휴일 임에도 스왑 데이터가 존재하여 문제 발생

    df = pd.pivot_table(df, index=['tdate', 'tenor_name'], columns='curve_id', values='value')
    df['ccy'] = ccy
    df = df.rename(columns={curve_id[0]: 'TSY', curve_id[1]: 'SWAP'})
    df.columns.name = None
    df = df.reset_index()

    return df

class MktReportSs:

    def __init__(self, close_date, file_path):

        date_cls = easily_used.get_date_cls("KRW")

        self.close_date = close_date
        self.start_date = f'{int(self.close_date) - 50000}'

        self.file_path = file_path

        self.change_date_info = {
            'close_date': close_date
            , '1D': date_cls.day_add(pd.to_datetime(close_date), -1, 1).strftime('%Y%m%d')
            , '1W': date_cls.week_add(pd.to_datetime(close_date), -1, 1).strftime('%Y%m%d')
            , '1M': date_cls.month_add(pd.to_datetime(close_date), -1, 1).strftime('%Y%m%d')
            , '3M': date_cls.month_add(pd.to_datetime(close_date), -3, 1).strftime('%Y%m%d')
        }

        self.ss_config = {

            'KRW':{
                'CURVE_ID': [['KRWTSYJ', 'KRWLIBOR'],['KRWTSYJ', 'KRWQ3L']]
                ,'TENOR': [
                    ['3M'],
                    ['6M', '9M', '1Y', '18M', '2Y','30M', '3Y', '4Y', '5Y', '6Y', '7Y', '8Y', '9Y', '10Y', '12Y', '15Y', '20Y', '30Y']
                ]
            }
            ,'USD':{
                'CURVE_ID': [['USDTSY', 'USDASFR']]
                ,'TENOR': [
                    ['1M', '2M', '3M', '6M', '9M', '1Y', '18M', '2Y', '3Y', '4Y', '5Y', '6Y', '7Y', '8Y', '9Y', '10Y', '12Y', '15Y', '20Y', '30Y']
                ]
            }
            ,'EUR1':{
                'CURVE_ID': [['DEUTSY', 'EURASTR']]
                ,'TENOR': [
                    ['1M', '2M', '3M', '6M', '9M', '1Y', '18M', '2Y', '3Y', '4Y', '5Y', '6Y', '7Y', '8Y', '9Y', '10Y', '12Y', '15Y', '20Y', '30Y']
                ]
            }
            , 'EUR2': {
                'CURVE_ID': [['FRATSY', 'EURASTR']]
                , 'TENOR': [
                    ['1M', '2M', '3M', '6M', '9M', '1Y', '18M', '2Y', '3Y', '4Y', '5Y', '6Y', '7Y', '8Y', '9Y', '10Y',
                     '12Y', '15Y', '20Y', '30Y']
                ]
            }
            , 'EUR3': {
                'CURVE_ID': [['ITATSY', 'EURASTR']]
                , 'TENOR': [
                    ['1M', '2M', '3M', '6M', '9M', '1Y', '18M', '2Y', '3Y', '4Y', '5Y', '6Y', '7Y', '8Y', '9Y', '10Y',
                     '12Y', '15Y', '20Y', '30Y']
                ]
            }
            , 'JPY': {
                'CURVE_ID': [['JPYTSY', 'JPYATNA']]
                , 'TENOR': [
                    ['1M', '2M', '3M', '6M', '9M', '1Y', '18M', '2Y', '3Y', '4Y', '5Y', '6Y', '7Y', '8Y', '9Y', '10Y',
                     '12Y', '15Y', '20Y', '30Y']
                ]
            }
            , 'AUD': {
                'CURVE_ID': [['AUDTSY', 'AUDBBS'], ['AUDTSY', 'AUDS3L']]
                , 'TENOR': [
                    ['3M'],
                    ['6M', '9M', '1Y', '18M', '2Y', '3Y', '4Y', '5Y', '6Y', '7Y', '8Y', '9Y', '10Y', '12Y',
                     '15Y', '20Y', '30Y']
                ]
            }
            , 'GBP': {
                'CURVE_ID': [['GBPTSY', 'GBPASNA']]
                , 'TENOR': [
                    ['1M', '2M', '3M', '6M', '9M', '1Y', '18M', '2Y', '3Y', '4Y', '5Y', '6Y', '7Y', '8Y', '9Y', '10Y',
                     '12Y', '15Y', '20Y', '30Y']
                ]
            }
            , 'SGD': {
                'CURVE_ID': [['SGDTSY', 'SGDSSRA']]
                , 'TENOR': [
                    ['1M', '2M', '3M', '6M', '9M', '1Y', '18M', '2Y', '3Y', '4Y', '5Y', '6Y', '7Y', '8Y', '9Y', '10Y',
                     '12Y', '15Y', '20Y', '30Y']
                ]
            }
        }

        # 마켓레포트 SS 시트 엑셀 좌표
        self.excel_cell_map = {
            'KRW': {
                'rate_map': 'B6'
                , 'rate_nm': 'KRW\n\nCD3M'
                , 'table_map': 'D6'
            }
            , 'USD': {
                'rate_map': 'B26'
                , 'rate_nm': 'USD\n\nSOFR'
                , 'table_map': 'D26'
            }
            , 'EUR1': {
                'rate_map': 'B73'
                , 'rate_nm': 'EUR\n(DEU)\n\nESTR'
                , 'table_map': 'D73'
            }
            , 'EUR2': {
                'rate_map': 'B94'
                , 'rate_nm': 'EUR\n(FRA)\n\nESTR'
                , 'table_map': 'D94'
            }
            , 'EUR3': {
                'rate_map': 'B115'
                , 'rate_nm': 'EUR\n(ITA)\n\nESTR'
                , 'table_map': 'D115'
            }
            , 'JPY': {
                'rate_map': 'B47'
                , 'rate_nm': 'JPY\n\nTONA'
                , 'table_map': 'D47'
            }
            , 'GBP': {
                'rate_map': 'B140'
                , 'rate_nm': 'GBP\n\nSONIA'
                , 'table_map': 'D140'
            }
            , 'AUD': {
                'rate_map': 'B161'
                , 'rate_nm': 'AUD\n\nBBSW3M'
                , 'table_map': 'D161'
            }
            , 'SGD': {
                'rate_map': 'B179'
                , 'rate_nm': 'SGD\n\nSORA'
                , 'table_map': 'D179'
            }

        }

    def set_raw_data(self):

        list_params = list()
        for ccy in self.ss_config:
            for i in range(len(self.ss_config[ccy]['CURVE_ID'])):
                list_params.append([ccy, self.ss_config[ccy]['CURVE_ID'][i]
                                       , self.ss_config[ccy]['TENOR'][i]
                                       , self.start_date
                                       , self.close_date
                                    ]
                                   )
        list_res = m_multiprocess.run_parallel(
            params=list_params
            , workers=len(list_params)
            , func=read_mmkt
            , process_type='THREAD'
        )
        df = pd.concat(list_res)

        df['month'] = df['tenor_name'].apply(parse_tenor)
        df = df.sort_values(['tdate', 'ccy', 'month']).reset_index(drop=True)

        return df

    def calc_tr(self, df, lag):
        df = df[['tdate', 'ccy', 'month', 'SPREAD']]
        df['month_lag'] = np.maximum(df['month'] - lag, 0)
        df = interpolate_by_group(df, 'month', 'SPREAD', 'month_lag', 'SPREAD_lag', by=['ccy', 'tdate'])
        df['TR'] = df['SPREAD']
        for i, row in df.iterrows():
            if row['ccy'] in ('EUR1', 'EUR2', 'EUR3'):
                ccy = 'EUR'
            else:
                ccy = row['ccy']
            query = f'''

            select pv01 
            from SPT.mmkt_rate_pv01
            where 1=1
            and tdate = '{row['tdate']}'
            and ccy = '{ccy}'
            and tenor in '{int(row['month_lag'])}'
            '''
            pv01 = easily_used.request_query(query)['pv01']
            if len(pv01) > 0:
                df.loc[i, 'TR'] = row['SPREAD'] + (row['SPREAD'] - row['SPREAD_lag']) * pv01[0] * 12 / lag
        return df['TR']

    def calc_stat(self, df, start_date, end_date, date, suffix):
        df = df[(df['tdate'] > start_date) & (df['tdate'] <= end_date)][['tdate', 'ccy', 'tenor_name', 'SPREAD']].copy()
        group = df.groupby(['ccy', 'tenor_name'])['SPREAD']
        agg_stats = group.agg(
            AVG='mean',
            P01=lambda x: x.quantile(0.05),
            P99=lambda x: x.quantile(0.95),
            STD='std',
            N='count').reset_index()
        agg_stats = agg_stats.rename(columns={'AVG': 'AVG' + suffix, 'P01': 'P01' + suffix,
                                              'P99': 'P99' + suffix, 'STD': 'STD' + suffix})

        df[f'RANK{suffix}'] = group.rank(ascending=False, pct=True) * 100
        df = df[df['tdate'] == date]
        df = agg_stats.merge(df[['ccy', 'tenor_name', f'RANK{suffix}']], on=['ccy', 'tenor_name'], how='left')
        df.drop(columns=['N'], inplace=True)

        return df

    def get_mmkt_rate(self, t_date, curve_id, tenor_name):
        """
        MKT_RATE 반환
        :param t_date:
        :param curve_id:
        :param tenor_name:
        :return:
        """

        query = f'''
        select * from mmkt_rate
        where 1=1
        and tdate ='{t_date}'
        and curve_id = '{curve_id}'
        and tenor_name = '{tenor_name}'
        '''
        df = easily_used.request_query(query)
        val = df['mid'].values[0]

        return val

    def run(self):

        sheet_name = 'SS'

        wb = xw.Book(self.file_path)
        ws = wb.sheets[sheet_name]

        ws.range('AA2').value = pd.to_datetime(self.close_date).strftime('%Y-%m-%d')

        df = self.set_raw_data()
        #이상데이터 제거
        df.loc[(df['ccy'] == 'SGD') & (df['tdate'] == '20220107') & (df['month'] == 12), 'SWAP'] = np.nan
        df.loc[(df['ccy'] == 'JPY') & (df['tdate'] == '20230807') & (df['month'] > 120), 'SWAP'] = np.nan
        df.loc[(df['ccy'] == 'AUD') & (df['month'] == 6), 'TSY'] = np.nan
        df.loc[(df['ccy'] == 'GBP') & (df['month'] == 1), 'TSY'] = np.nan
        df.loc[(df['ccy'] == 'GBP') & (df['tdate'] <= '20231231') & (df['month'] < 12), 'TSY'] = np.nan
        df.loc[(df['ccy'] == 'KRW') & (df['tdate'] >= '20231110') &
               (df['tdate'] <= '20231218') & (df['month'] >= 240), 'SWAP'] = np.nan

        df = interpolate_by_group(df, 'month', 'TSY', by=['ccy', 'tdate'])
        df = interpolate_by_group(df, 'month', 'SWAP', by=['ccy', 'tdate'])
        df = df[['tdate', 'ccy', 'month', 'tenor_name', 'TSY', 'SWAP']]
        df['SPREAD'] = (df['TSY'] - df['SWAP']) * 10000
        df = df[~df['SPREAD'].isna()]

        val = 'SPREAD'
        df_today = df[df['tdate'] == self.change_date_info['close_date']].set_index(['ccy', 'month'])
        for key in self.change_date_info:
            if key != 'close_date':
                df_today[f'chg_{key}'] = df_today[val] - \
                                         df[df['tdate'] == self.change_date_info[key]].set_index(['ccy', 'month'])[val]
        df_today = df_today.reset_index()

        df_today['TR_6M'] = self.calc_tr(df_today, 6)
        df_today['TR_1Y'] = self.calc_tr(df_today, 12)

        df_today = df_today.merge(self.calc_stat(df, f'{int(self.close_date) - 10000}', self.close_date, self.close_date, '_1Y'),
                                  on=['ccy', 'tenor_name'])
        df_today = df_today.merge(self.calc_stat(df, f'{int(self.close_date) - 30000}', self.close_date, self.close_date, '_3Y'),
                                  on=['ccy', 'tenor_name'])
        df_today = df_today.merge(self.calc_stat(df, f'{int(self.close_date) - 50000}', self.close_date, self.close_date, '_5Y'),
                                  on=['ccy', 'tenor_name'])

        df_today.iloc[:, 4:6] = df_today.iloc[:, 4:6] * 100
        df_today = df_today.drop(columns=['month', 'tdate'])

        for ccy in self.excel_cell_map:

            fst_curve_id = MKT_RFR_CONFIG["EUR" if "EUR" in ccy else ccy]['CURVE_ID']
            fst_tenor = MKT_RFR_CONFIG["EUR" if "EUR" in ccy else ccy]['TENOR']

            # 현시점 변동금리(as 기준금리)
            date_cls = easily_used.get_date_cls("KRW")
            day_1 = date_cls.day_add(pd.to_datetime(self.close_date), -1, 1).strftime('%Y%m%d')
            day_2 = date_cls.day_add(pd.to_datetime(self.close_date), -2, 1).strftime('%Y%m%d')

            std_rate = self.get_mmkt_rate(day_1, fst_curve_id, fst_tenor) * 100
            std_rate_ex = self.get_mmkt_rate(day_2, fst_curve_id, fst_tenor) * 100

            std_rate = round(std_rate, 3)
            std_rate_ex = round(std_rate_ex, 3)

            std_chg = std_rate - std_rate_ex
            std_chg = round(std_chg * 100, 1)

            chg_str = chg_format(std_chg)

            ws.range(self.excel_cell_map[ccy]['table_map']).value = df_today[df_today['ccy'] == ccy].iloc[:, 2:].values
            ws.range(self.excel_cell_map[ccy]['rate_map']).value = self.excel_cell_map[ccy]['rate_nm'] + f"\n{std_rate:.3f}" + f"\n\nchg(bp)\n{chg_str}"
