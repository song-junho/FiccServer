from server.lib.sub_module import easily_used
from server.db.query_pkg.fic_numeric_pack import FicNumericPack
from functools import reduce
from server.lib.excel_report import *

import xlwings as xw

class MktReportTsy:

    def __init__(self, close_date, file_path, krwtsy='KRWTSYJ', sheet_name='TSY'):

        date_cls = easily_used.get_date_cls("KRW")

        self.close_date = close_date
        self.file_path = file_path
        self.sheet_name = sheet_name

        self.change_date_info = {
            'close_date': close_date
            , '1D': date_cls.day_add(pd.to_datetime(close_date), -1, 1).strftime('%Y%m%d')
            , '1W': date_cls.week_add(pd.to_datetime(close_date), -1, 1).strftime('%Y%m%d')
            , '1M': date_cls.month_add(pd.to_datetime(close_date), -1, 1).strftime('%Y%m%d')
            , '3M': date_cls.month_add(pd.to_datetime(close_date), -3, 1).strftime('%Y%m%d')
        }

        self.tsy_config = {

            'KRW': {
                'CURVE_ID': krwtsy
                , 'TENOR': [
                    '3M', '6M', '9M', '1Y', '18M', '2Y', '3Y', '4Y', '5Y', '6Y', '7Y', '8Y', '9Y', '10Y', '12Y', '15Y',
                    '20Y', '25Y', '30Y'
                ]
            }
            , 'USD': {
                'CURVE_ID': 'USDTSY'
                , 'TENOR': [
                    '1M', '2M', '3M', '6M', '9M', '1Y', '18M', '2Y', '3Y', '4Y', '5Y', '6Y', '7Y', '8Y', '9Y', '10Y',
                    '15Y', '20Y', '30Y'
                ]
            }
            , 'JPY': {
                'CURVE_ID': 'JPYTSY'
                , 'TENOR': [
                    '3M', '6M', '9M', '1Y', '18M', '2Y', '3Y', '4Y', '5Y', '6Y', '7Y', '8Y', '9Y', '10Y',
                    '15Y', '20Y', '30Y'
                ]

            }
            , 'EUR': {
                'CURVE_ID': 'DEUTSY'
                , 'TENOR': [
                    '1M', '2M', '3M', '6M', '9M', '1Y', '18M', '2Y', '3Y', '4Y', '5Y', '6Y', '7Y', '8Y', '9Y', '10Y',
                    '15Y', '20Y', '30Y'
                ]
            }
            , 'GBP': {
                'CURVE_ID': 'GBPTSY'
                , 'TENOR': [
                    '1M', '2M', '3M', '6M', '9M', '1Y', '18M', '2Y', '3Y', '4Y', '5Y', '6Y', '7Y', '8Y', '9Y', '10Y',
                    '15Y', '20Y', '30Y'
                ]
            }
            , 'AUD': {
                'CURVE_ID': 'AUDTSY'
                , 'TENOR': [
                    '3M', '6M', '9M', '1Y', '18M', '2Y', '3Y', '4Y', '5Y', '6Y', '7Y', '8Y', '9Y', '10Y',
                    '15Y', '20Y', '30Y'
                ]
            }
        }

        # 마켓레포트 IRS 시트 엑셀 좌표
        self.excel_cell_map = {
            'KRW': {
                'rate_map': 'B6'
                , 'rate_nm': 'KRW\n\nCD3M\n'
                , 'table_map': 'D6'
            }
            , 'USD': {
                'rate_map': 'B26'
                , 'rate_nm': 'USD\n\nSOFR\n'
                , 'table_map': 'D26'
            }
            , 'JPY': {
                'rate_map': 'B46'
                , 'rate_nm': 'JPY\n\nTONA\n'
                , 'table_map': 'D46'
            }
            , 'EUR': {
                'rate_map': 'P6'
                , 'rate_nm': 'EUR\n\nESTR\n'
                , 'table_map': 'R6'
            }
            , 'GBP': {
                'rate_map': 'P26'
                , 'rate_nm': 'GBP\n\nSONIA\n'
                , 'table_map': 'R26'
            }
            , 'AUD': {
                'rate_map': 'P46'
                , 'rate_nm': 'AUD\n\nBBSW3M\n'
                , 'table_map': 'R46'
            }
        }

    def get_mmkt_rate_time_series(self, t_date, curve_id, tenor_name):
        """
        MKT_RATE 시계열 리스트 반환
        :param t_date:
        :param curve_id:
        :param tenor_name:
        :return:
        """
        query = f'''
        select * from mmkt_rate
        where 1=1
        and tdate >='{t_date}'
        and curve_id = '{curve_id}'
        and tenor_name = '{tenor_name}'
        '''
        df = easily_used.request_query(query)
        val = df['mid'].values

        return val

    def get_df_rate_changes(self, ccy):

        """
        'RATE & CHANGES' 테이블 반환
        :param ccy:
        :return:
        """

        curve_id = self.tsy_config[ccy]['CURVE_ID']
        list_tenor = self.tsy_config[ccy]['TENOR']

        df = pd.DataFrame()

        for key, t_date in self.change_date_info.items():

            q_ = []
            for tenor_name in list_tenor:
                mkt_rate = easily_used.get_mmkt_rate(t_date, curve_id, tenor_name)
                tenor_len = easily_used.tenor_to_month(tenor_name)
                q_.append([t_date, tenor_len, mkt_rate])

            df = pd.concat([df, pd.DataFrame(q_, columns=['tdate', 'tenor_len', 'rate'])])

        df = pd.pivot_table(df, index='tenor_len', columns='tdate', values='rate')

        df_res = df.T.sort_index(ascending=False).T

        for col_nm in ['1D', '1W', '1M', '3M']:
            df_res[col_nm] = df_res[self.close_date] - df[self.change_date_info[col_nm]]
            df_res[col_nm] = df_res[col_nm].apply(lambda x: round(x * 10000, 1))

        df_res = df_res[[self.close_date, '1D', '1W', '1M', '3M']].rename(columns={self.close_date: 'RATE'})
        df_res['RATE'] = df_res['RATE'].apply(lambda x: round(x * 100, 3))

        return df_res

    def get_df_rate_stat(self, ccy, df_timeseries):

        """
        STATISTIC(3M) 테이블 반환
        :param ccy:
        :param t_date:
        :return:
        """

        list_tenor = self.tsy_config[ccy]['TENOR']

        q_ = list()
        for tenor_name in list_tenor:
            tenor_len = easily_used.tenor_to_month(tenor_name)

            list_mkt_rate = df_timeseries.loc[df_timeseries['len'] == tenor_len, 'val'].values

            avg_rate = round(np.mean(list_mkt_rate) * 100, 3)
            min_rate = round(np.min(list_mkt_rate) * 100, 3)
            max_rate = round(np.max(list_mkt_rate) * 100, 3)

            q_.append([tenor_len, avg_rate, min_rate, max_rate])

        df = pd.DataFrame(q_, columns=['tenor_len', 'AVG', 'MIN', 'MAX'])

        df = df.set_index('tenor_len')

        return df

    def get_df_fwd_rate(self, ccy, t_date):
        """
        FORWARDS 테이블 반환

        :param ccy:
        :param t_date:
        :return:
        """

        date_cls = easily_used.get_date_cls(ccy)

        curve_id = self.tsy_config[ccy]['CURVE_ID']
        list_tenor = self.tsy_config[ccy]['TENOR']

        fst_curve_id = self.tsy_config[ccy]['CURVE_ID']
        fst_tenor = list_tenor[0]

        # 초기 tenor와 결합
        list_tenor_ = [fst_tenor] + list_tenor
        list_curve_id = [fst_curve_id] + [curve_id] * len(list_tenor)

        zip_data = list(zip(list_tenor_, list_curve_id))

        q_ = list()
        for i in range(0, len(zip_data)):

            if i == 0:
                continue

            tenor_nm_0 = zip_data[i - 1][0]
            curve_id_0 = zip_data[i - 1][1]

            tenor_nm_1 = zip_data[i - 0][0]
            curve_id_1 = zip_data[i - 0][1]

            tenor_len = easily_used.tenor_to_month(tenor_nm_1)

            date_start = date_cls.tenor_add(pd.to_datetime(t_date), tenor_nm_0)
            date_end = date_cls.tenor_add(pd.to_datetime(t_date), tenor_nm_1)

            r0 = easily_used.get_mmkt_rate(t_date, curve_id_0, tenor_nm_0)
            r1 = easily_used.get_mmkt_rate(t_date, curve_id_1, tenor_nm_1)

            cvg0 = FicNumericPack().getcvg(t_date, date_start)
            cvg1 = FicNumericPack().getcvg(t_date, date_end)

            dcf0 = np.exp(-r0 * cvg0)
            dcf1 = np.exp(-r1 * cvg1)

            dcf_t = dcf1 / dcf0

            if dcf_t > 0 and cvg1 != cvg0:
                fwd_rate = -np.log(dcf_t) / (cvg1 - cvg0)
            else:
                fwd_rate = 9999999
            fwd_rate = round(fwd_rate * 100, 3)

            q_.append([tenor_len, fwd_rate])

        df = pd.DataFrame(q_, columns=['tenor_len', 'FWD'])

        # TSY의 경우 첫번째 TENOR FWD 값은 첫번째 TENOR 값으로 지정.
        rate = easily_used.get_mmkt_rate(t_date, zip_data[0][1], zip_data[0][0]) * 100
        df.loc[0, 'FWD'] = rate

        df = df.set_index('tenor_len')

        return df

    def get_merged_all(self, ccy):

        """
        특정 통화에 대한 테이블 병합

        :param ccy:
        :return:
        """

        fst_curve_id = MKT_RFR_CONFIG[ccy]['CURVE_ID']
        fst_tenor = MKT_RFR_CONFIG[ccy]['TENOR']

        # 현시점 변동금리(as 기준금리)
        std_rate = easily_used.get_mmkt_rate(self.close_date, fst_curve_id, fst_tenor) * 100

        df_0 = self.get_df_rate_changes(ccy)
        df_1 = self.get_df_rate_stat(ccy, self.close_date)
        df_2 = self.get_df_fwd_rate(ccy, self.close_date)
        df_3 = self.get_df_fwd_rate(ccy, self.change_date_info['1D'])

        df_2['CHG'] = (df_2 - df_3)['FWD'] * 100

        dfs = [df_0, df_1, df_2]

        df_merged = reduce(lambda left, right: pd.merge(left, right, left_index=True, right_index=True), dfs)
        df_merged['DIFF'] = (df_merged['FWD'] - std_rate) * 100

        return df_merged

    def get_df_timeseries(self, ccy, t_date):

        date_cls = easily_used.get_date_cls("KRW")

        ex_date = date_cls.month_add(pd.to_datetime(t_date), -3, 1).strftime('%Y%m%d')

        list_tenor = self.tsy_config[ccy]['TENOR']
        curve_id = self.tsy_config[ccy]['CURVE_ID']

        query = f'''
        select tdate, tenor_name, mid from mmkt_rate
        where 1=1
        and tdate >='{ex_date}'
        and curve_id = '{curve_id}'
        and tenor_name in {tuple(list_tenor)}
        '''
        df = easily_used.request_query(query)
        df['len'] = df['tenor_name'].apply(lambda x: easily_used.tenor_to_month(x))
        df = df.sort_values(['tdate', 'len']).reset_index(drop=True)

        df = df[df['tdate'] != '20250506']  # 2025.05.06이 휴일 임에도 스왑 데이터가 존재하여 문제 발생

        list_len = [easily_used.tenor_to_month(x) for x in self.tsy_config[ccy]['TENOR']]

        q_ = list()
        for tdate in df['tdate'].unique():

            x_list = df.loc[df['tdate'] == tdate, 'len'].values
            y_list = df.loc[df['tdate'] == tdate, 'mid'].values

            list_rate = list()
            for my_len in list_len:
                val = easily_used.interp_extrap(x_list, y_list, my_len)
                list_rate.append(val)

            q_.append(pd.DataFrame([[tdate] * len(list_len)
                                       , list_len
                                       , list_rate
                                    ]).T)

        df_stats = pd.concat(q_)
        df_stats.columns = ['tdate', 'len', 'val']

        return df_stats

    def run(self):

        wb = xw.Book(self.file_path)
        ws = wb.sheets[self.sheet_name]

        ws.range('AA2').value = pd.to_datetime(self.close_date).strftime('%Y-%m-%d')

        for ccy in self.tsy_config.keys():

            df_timeseries = self.get_df_timeseries(ccy, self.close_date)

            df_0 = self.get_df_rate_changes(ccy)
            df_1 = self.get_df_rate_stat(ccy, df_timeseries)
            df_2 = self.get_df_fwd_rate(ccy, self.close_date)
            df_3 = self.get_df_fwd_rate(ccy, self.change_date_info['1D'])

            df_2['CHG'] = (df_2 - df_3)['FWD'] * 100

            dfs = [df_0, df_1, df_2]

            df_metrix = reduce(lambda left, right: pd.merge(left, right, left_index=True, right_index=True), dfs)

            ws.range(self.excel_cell_map[ccy]['table_map']).value = df_metrix.values
