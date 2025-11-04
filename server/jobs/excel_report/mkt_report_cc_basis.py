from server.lib.sub_module import easily_used, m_multiprocess
from server.lib.basis import Basis, insert_mkt_cc_basis
from scipy.stats import percentileofscore
from functools import reduce
from server.lib.excel_report import *
import xlwings as xw

class MktReportCcBasis:

    def __init__(self, close_date, file_path):

        date_cls = easily_used.get_date_cls("KRW")

        self.close_date = close_date
        self.file_path = file_path

        self.change_date_info = {
            '1D': date_cls.day_add(pd.to_datetime(close_date), -1, 1).strftime('%Y%m%d')
            , '1W': date_cls.week_add(pd.to_datetime(close_date), -1, 1).strftime('%Y%m%d')
            , '1M': date_cls.month_add(pd.to_datetime(close_date), -1, 1).strftime('%Y%m%d')
            , '3M': date_cls.month_add(pd.to_datetime(close_date), -3, 1).strftime('%Y%m%d')
        }

        self.tenor_config = {
            'FX': ['1W', '1M', '2M', '3M', '6M', '9M', '12M']
            ,'CROSS': ['1Y', '18M', '2Y', '3Y', '4Y', '5Y', '7Y', '10Y']
        }

        self.excel_cell_map = {
            'KRW': {
                'rate_map': 'B6'
                , 'rate_nm': 'KRW(Q)\n'
                , 'table_map': 'E6'
            }
            , 'EUR': {
                'rate_map': 'B22'
                , 'rate_nm': 'EUR(B)\n'
                , 'table_map': 'E22'
            }
            , 'JPY': {
                'rate_map': 'B38'
                , 'rate_nm': 'JPY(Q)\n'
                , 'table_map': 'E38'
            }
            , 'CNH': {
                'rate_map': 'B54'
                , 'rate_nm': 'CNH(Q)\n'
                , 'table_map': 'E54'
            }
            , 'GBP': {
                'rate_map': 'B62'
                , 'rate_nm': 'GBP(Q)\n'
                , 'table_map': 'E62'
            }

            , 'AUD': {
                'rate_map': 'B78'
                , 'rate_nm': 'AUD(Q)\n'
                , 'table_map': 'E78'
            }

            , 'SGD': {
                'rate_map': 'B94'
                , 'rate_nm': 'SGD(Q)\n'
                , 'table_map': 'E94'
            }
        }

    @staticmethod
    def __get_max_date(ccy_0, ccy_1):

        query = f'''
            select max(tdate) from MKT_CC_BASIS
            where 1=1
            and ccy = '{ccy_0}'
            and ccy2 = '{ccy_1}'
            '''
        conn = easily_used.create_connection()
        val = pd.read_sql(query, conn).values[0][0]
        conn.close()

        return val

    @staticmethod
    def __trans_curve_id(curve_id, tenor_nm):
        """
        KRW 인 경우 3M 이하 Tenor는 'KRWLIBOR'로 변환한다.
        :param curve_id:
        :param tenor_nm:
        :return:
        """

        curve_id = 'KRWLIBOR' if (curve_id == 'KRWQ3L') & (tenor_nm in ['1W', '1M', '2M', '3M']) else curve_id
        curve_id = 'AUDBBS' if (curve_id == 'AUDS3L') & (tenor_nm in ['1W', '1M', '2M', '3M']) else curve_id
        # curve_id = 'SGDDEPO' if (curve_id == 'SGDSSRA') & (tenor_nm in ['1W']) else curve_id

        return curve_id

    @staticmethod
    def __ccy1_day_add(t_date, ccy_1):
        """
        교환일자가 CCY1 기준 휴일인 경우 T+1
        """

        date_cls = easily_used.get_date_cls(ccy_1)
        if date_cls.is_good_day(t_date):
            return t_date
        else:
            res = date_cls.day_add(pd.to_datetime(t_date), 1, 2)  # 결제일
            return res

    def __get_days(self, t_date, ccy_0, ccy_1, tenor_nm):
        """
        Tenor에 해당되는 만기일자까지 일수 반환
        :param t_date:
        :param ccy_0:
        :param ccy_1:
        :param tenor_nm:
        :return:
        """
        date_cls = easily_used.get_date_cls(ccy_0)
        eff_date = date_cls.day_add(pd.to_datetime(t_date), 2, 2)  # 결제일
        eff_date = self.__ccy1_day_add(eff_date, ccy_1)

        # EOM 판별
        is_eom = date_cls.is_eom(pd.to_datetime(eff_date), flag=1)

        mty_date = date_cls.tenor_add(eff_date, tenor_nm, 2)
        mty_date = self.__ccy1_day_add(mty_date, ccy_1)

        # EOM 인 경우, 말일로 변경
        if is_eom:
            mty_date = date_cls.end_of_month(pd.to_datetime(mty_date), flag=1).strftime('%Y%m%d')

        val = (pd.to_datetime(mty_date) - eff_date).days  # 만기일 - 결제일

        return val

    @staticmethod
    def __get_basis_stat(t_date, ccy_0, ccy_1, tenor_name, stat_len, stat_type, date_cls):

        stat_len = -12 * stat_len
        start_date = date_cls.month_add(pd.to_datetime(t_date), stat_len, 1).strftime('%Y%m%d')

        query = f'''
        select * from MKT_CC_BASIS
        where 1=1
        and tdate <= '{t_date}'
        and tdate >= '{start_date}'
        and ccy = '{ccy_0}'
        and ccy2 = '{ccy_1}'
        and tenor_name = '{tenor_name}'
        order by tdate
        '''

        conn = easily_used.create_connection()
        df_mmkt_ccbasis = pd.read_sql(query, conn)
        conn.close()

        arr_basis = df_mmkt_ccbasis['BASIS'].values

        if stat_type == 'min':
            val = np.percentile(arr_basis, 5)
        elif stat_type == 'max':
            val = np.percentile(arr_basis, 95)
        elif stat_type == 'avg':
            val = arr_basis.mean()
        elif stat_type == 'std':
            val = arr_basis.std()
        elif stat_type == 'rank':
            basis = arr_basis[-1]
            val = round(100 - percentileofscore(arr_basis, basis), 0)
        else:
            raise

        return val

    @staticmethod
    def __read_basis(t_date, ccy_0, ccy_1, tenor_name):

        query = f'''
                select * from MKT_CC_BASIS
                where 1=1
                and tdate = '{t_date}'
                and ccy = '{ccy_0}'
                and ccy2 = '{ccy_1}'
                and tenor_name = '{tenor_name}'
                order by tdate
            '''

        conn = easily_used.create_connection()
        df = pd.read_sql(query, conn)
        conn.close()

        val = df['BASIS'].values[0]

        return val


    @staticmethod
    def __get_exchg_rate(t_date, ccy_0, ccy_1):
        '''
        환율값 반환
        :param close_date: 기준일
        :param ccy1: 기준 통화
        :param ccy2: 상대 통화
        :return: 환율
        '''

        if ccy_0 in ['EUR', 'GBP']:

            tmp = ccy_0
            ccy_0 = ccy_1
            ccy_1 = tmp

        query = f'''select mid from mmkt_rate where tdate= '{t_date}' and curve_id = '{ccy_0+ccy_1}' '''

        conn = easily_used.create_connection()
        df = pd.read_sql(query, conn)
        conn.close()

        val = df.values[0][0]

        return val

    def get_tenor_table(self, t_date, ccy_0, ccy_1):

        """
        Tenor Table 생성

        :param t_date:
        :param ccy_0:
        :param ccy_1:
        :return:
        """

        def get_list_mty_days(date_):

            q_ = np.array([])
            for _, list_tenor in self.tenor_config.items():

                for tenor_nm in list_tenor:
                    days = self.__get_days(date_, ccy_0, ccy_1, tenor_nm)
                    q_ = np.append(q_, days)

            return q_

        t_date = pd.to_datetime(t_date)

        date_cls = easily_used.get_date_cls(ccy_0, ccy_1)
        t_date_ex = date_cls.day_add(t_date, -1, 1)

        list_mty_days_0 = get_list_mty_days(t_date)
        list_mty_days_1 = get_list_mty_days(t_date_ex)

        df_0 = pd.DataFrame(index=self.tenor_config['FX']+self.tenor_config['CROSS'], columns=['tenor_days'], data=list_mty_days_0)
        df_1 = pd.DataFrame(index=self.tenor_config['FX']+self.tenor_config['CROSS'], columns=['tenor_days'], data=list_mty_days_1)

        df_0['days_chg'] = df_0['tenor_days'] - df_1['tenor_days']

        return df_0

    def get_cross_table(self, t_date, ccy_0, ccy_1):

        def get_list_rate(date_):

            q_ = list()
            for rate_type, list_tenor in self.tenor_config.items():

                for tenor_nm in list_tenor:

                    curve_id = MKT_CURVE_ID_CONFIG[ccy_0 + ccy_1][rate_type]
                    rate = easily_used.get_mmkt_rate(date_.strftime('%Y%m%d'), curve_id, tenor_nm)

                    q_.append([rate])

            return q_

        t_date = pd.to_datetime(t_date)

        date_cls = easily_used.get_date_cls('KRW')
        t_date_ex = date_cls.day_add(t_date, -1, 1)

        arr_rate_0 = get_list_rate(t_date)
        arr_rate_1 = get_list_rate(t_date_ex)

        df_0 = pd.DataFrame(index=self.tenor_config['FX'] + self.tenor_config['CROSS'], columns=['rate'],
                            data=arr_rate_0)
        df_1 = pd.DataFrame(index=self.tenor_config['FX'] + self.tenor_config['CROSS'], columns=['rate'],
                            data=arr_rate_1)

        df_0['rate_chg'] = df_0['rate'] - df_1['rate']

        return df_0

        # Diff 에 대한 부분은 가장 마지막에 연산한다. IRS_0 + Basis - IRS_1 이런식으로 진행

    def get_basis_table(self, t_date, ccy_0, ccy_1):

        def get_list_rate(date_):

            q_ = list()
            for rate_type, list_tenor in self.tenor_config.items():

                for tenor_nm in list_tenor:

                    basis = cls_basis.get_ccbs(tenor_nm)

                    tenor_nm = '1Y' if tenor_nm == '12M' else tenor_nm

                    curve_id = self.__trans_curve_id(
                        curve_id=MKT_CURVE_ID_CONFIG[ccy_0 + ccy_1]["IRS"]['CCY0']
                        , tenor_nm=tenor_nm)
                    rate_0 = easily_used.get_mmkt_rate(date_.strftime('%Y%m%d'), curve_id, tenor_nm)

                    curve_id = self.__trans_curve_id(
                        curve_id=MKT_CURVE_ID_CONFIG[ccy_0 + ccy_1]["IRS"]['CCY1']
                        , tenor_nm=tenor_nm)
                    rate_1 = easily_used.get_mmkt_rate(date_.strftime('%Y%m%d'), curve_id, tenor_nm)

                    q_.append([rate_0, rate_1, basis])

            return np.array(q_)

        cls_basis = Basis(t_date, ccy_0, ccy_1)

        t_date = pd.to_datetime(t_date)

        arr_rate = get_list_rate(t_date)

        df_0 = pd.DataFrame(index=self.tenor_config['FX'] + self.tenor_config['CROSS'], columns=['irs_0', 'irs_1', 'basis'],
                            data=arr_rate)

        df_0['irs_diff'] = df_0['irs_0'] - df_0['irs_1']

        df_0['cross_diff'] = df_0['irs_diff'] + df_0['basis']

        df_0 = df_0[['cross_diff', 'irs_0', 'irs_1', 'irs_diff', 'basis']]

        return df_0

    def get_basis_table_tsy(self, t_date, ccy_0, ccy_1):

        def get_list_rate(date_):

            q_ = list()
            for rate_type, list_tenor in self.tenor_config.items():

                for tenor_nm in list_tenor:

                    tenor_nm2 = '1Y' if tenor_nm == '12M' else tenor_nm

                    curve_id = MKT_CURVE_ID_CONFIG[ccy_0 + ccy_1]["TSY"]['CCY0']
                    rate_0 = easily_used.get_mmkt_rate(date_.strftime('%Y%m%d'), curve_id, tenor_nm2)

                    curve_id = MKT_CURVE_ID_CONFIG[ccy_0 + ccy_1]["TSY"]['CCY1']
                    rate_1 = easily_used.get_mmkt_rate(date_.strftime('%Y%m%d'), curve_id, tenor_nm2)

                    q_.append([tenor_nm, rate_0, rate_1])

            return np.array(q_)

        t_date = pd.to_datetime(t_date)
        arr_rate = get_list_rate(t_date)

        df_0 = pd.DataFrame(columns=['tenor', 'tsy_0', 'tsy_1'], data=arr_rate)
        df_0['tsy_0'] = df_0['tsy_0'].astype(float)
        df_0['tsy_1'] = df_0['tsy_1'].astype(float)
        df_0['month'] = df_0['tenor'].apply(parse_tenor)
        df_0 = interpolate_by_group(df_0, 'month', 'tsy_0')
        df_0 = interpolate_by_group(df_0, 'month', 'tsy_1')

        df_0['tsy_diff'] = df_0['tsy_0'] - df_0['tsy_1']
        df_0 = df_0.set_index('tenor')
        df_0 = df_0[['tsy_0', 'tsy_1', 'tsy_diff']]

        return df_0

    def get_basis_chg_table(self, ccy_0, ccy_1):

        list_tenor = self.tenor_config['FX'] + self.tenor_config['CROSS']

        list_basis_0 = m_multiprocess.run_parallel(
            params=list(zip([self.close_date] * len(list_tenor)
                                               , [ccy_0] * len(list_tenor)
                                               , [ccy_1] * len(list_tenor)
                                               , list_tenor
                           )
                       )
            , workers=len(list_tenor)
            , func=self.__read_basis
            , process_type='THREAD'
        )

        q_ = list()
        for _, t_date in self.change_date_info.items():

            list_basis_1 = m_multiprocess.run_parallel(
                params=list(zip([t_date] * len(list_tenor)
                                                 , [ccy_0] * len(list_tenor)
                                                 , [ccy_1] * len(list_tenor)
                                                 , list_tenor
                                 )
                             )
                , workers=len(list_tenor)
                , func=self.__read_basis
                , process_type='THREAD'
            )

            list_chg = np.array(list_basis_0) - np.array(list_basis_1)
            q_.append(list_chg)

        df = pd.DataFrame(data=q_).T
        df.index = list_tenor
        df.columns = ['1D', '1W', '1M', '3M']

        return df

    def get_basis_stat_table(self, t_date, ccy_0, ccy_1, stat_len):

        date_cls = easily_used.get_date_cls(ccy_0, ccy_1)
        list_tenor = self.tenor_config['FX'] + self.tenor_config['CROSS']

        q_ = list()
        for stat_type in ['avg', 'min', 'max', 'std', 'rank']:
            list_params = list(zip([t_date] * len(list_tenor)
                                   , [ccy_0] * len(list_tenor)
                                   , [ccy_1] * len(list_tenor)
                                   , list_tenor
                                   , [stat_len] * len(list_tenor)
                                   , [stat_type] * len(list_tenor)
                                   , [date_cls] * len(list_tenor)
                                   )
                               )

            list_res = m_multiprocess.run_parallel(
                params=list_params
                , workers=len(list_tenor)
                , func=self.__get_basis_stat
                , process_type='THREAD'
            )

            q_.append(list_res)

        df = pd.DataFrame(q_).T
        df.index = list_tenor
        df.columns = [f'{str(stat_len)}y_avg'
                        , f'{str(stat_len)}y_min'
                        , f'{str(stat_len)}y_max'
                        , f'{str(stat_len)}y_std'
                        , f'{str(stat_len)}y_rank']

        return df

    @ staticmethod
    def formatting(q_df, ccy_0):

        multiplyer = {
            'FX': {
                'KRW': 1
                , 'EUR': 10000
                , 'JPY': 100
                , 'GBP': 10000
                , 'AUD': 10000
                , 'SGD': 10000
                , 'CNH': 10000
            }
            ,'CCBS': {
                'KRW': 100
                , 'EUR': 10000
                , 'JPY': 10000
                , 'GBP': 10000
                , 'AUD': 10000
                , 'SGD': 10000
                , 'CNH': 10000
            }
        }

        df = reduce(lambda left, right: pd.merge(left=left, right=right, left_index=True, right_index=True, how="left"),
                    q_df)

        df['irs_0'] = df['irs_0'].apply(lambda x: round(x * 100, 3))
        df['irs_1'] = df['irs_1'].apply(lambda x: round(x * 100, 3))
        df['irs_diff'] = df['irs_diff'].apply(lambda x: round(x * 100, 3))

        df['basis'] = df['basis'].apply(lambda x: round(x * 10000, 1))
        df['cross_diff'] = df['cross_diff'].apply(lambda x: round(x * 100, 3))
        df['rate'] = df['rate'].apply(lambda x: str(x))

        # FX
        df['tsy_0'] = df['tsy_0'].apply(lambda x: round(x * 100, 3))
        df['tsy_1'] = df['tsy_1'].apply(lambda x: round(x * 100, 3))
        df['tsy_diff'] = df['tsy_diff'].apply(lambda x: round(x * 100, 3))
        df['tsy_basis'] = df['tsy_basis'].apply(lambda x: round(x * 10000, 1))

        df.loc[['1W', '1M', '2M', '3M', '6M', '9M', '12M'], 'rate'] = \
            df.loc[['1W', '1M', '2M', '3M', '6M', '9M', '12M'], 'rate'].apply(lambda x: f"{float(x) * multiplyer['FX'][ccy_0]:.2f}")

        df.loc[['1W', '1M', '2M', '3M', '6M', '9M', '12M'], 'rate_chg'] = \
            df.loc[['1W', '1M', '2M', '3M', '6M', '9M', '12M'], 'rate_chg'].apply(lambda x: f"{float(x) * multiplyer['FX'][ccy_0]:.2f}")

        # CCBS(CCS)
        df.loc[['1Y', '18M', '2Y', '3Y', '4Y', '5Y', '7Y', '10Y'], 'rate'] = \
            df.loc[['1Y', '18M', '2Y', '3Y', '4Y',  '5Y', '7Y', '10Y'], 'rate'].apply(lambda x: f"{float(x) * multiplyer['CCBS'][ccy_0]:.3f}")

        df.loc[['1Y', '18M', '2Y', '3Y', '4Y',  '5Y', '7Y', '10Y'], 'rate_chg'] = \
            df.loc[['1Y', '18M', '2Y', '3Y', '4Y',  '5Y', '7Y', '10Y'], 'rate_chg'].apply(lambda x: f"{float(x) * 10000:.1f}")

        for col_nm in ['1D', '1W', '1M', '3M'
            , '1y_avg', '1y_min', '1y_max', '1y_std'
            , '3y_avg', '3y_min', '3y_max', '3y_std']:
            df[col_nm] = df[col_nm].apply(lambda x: round(x * 10000, 1))

        return df

    def run(self):

        wb = xw.Book(self.file_path)
        ws = wb.sheets['CC BASIS']
        ws.range('AD2').value = pd.to_datetime(self.close_date).strftime('%Y-%m-%d')

        for ccy_0, ccy_1 in [['KRW', 'USD'], ['EUR', 'USD'], ['JPY', 'USD'], ['CNH', 'USD'], ['GBP', 'USD'], ['AUD', 'USD'], ['SGD', 'USD']]:
        # for ccy_0, ccy_1 in [['CNH', 'USD']]:

            # 신규 일자 업데이트
            max_date = '20221004' if self.__get_max_date(ccy_0, ccy_1) is None else self.__get_max_date(ccy_0, ccy_1)

            if max_date < self.close_date:
                date_cls = easily_used.get_date_cls("KRW")
                start_date = date_cls.day_add(pd.to_datetime(max_date), 1, 1).strftime('%Y%m%d')
                insert_mkt_cc_basis(ccy_0, ccy_1, start_date, self.close_date)

            q_df = list()

            q_df.append(self.get_tenor_table(self.close_date, ccy_0, ccy_1))
            q_df.append(self.get_cross_table(self.close_date, ccy_0, ccy_1))
            q_df.append(self.get_basis_table(self.close_date, ccy_0, ccy_1))
            q_df.append(self.get_basis_chg_table(ccy_0, ccy_1))
            q_df.append(self.get_basis_stat_table(self.close_date, ccy_0, ccy_1, 1))
            q_df.append(self.get_basis_stat_table(self.close_date, ccy_0, ccy_1, 3))
            q_df.append(self.get_basis_table_tsy(self.close_date, ccy_0, ccy_1))
            q_df[6]['tsy_basis'] = q_df[2]['cross_diff'] - q_df[6]['tsy_diff']

            df = self.formatting(q_df, ccy_0)
            if ccy_0 == 'CNH':
                df = df.loc[:'12M']

            # 환율 표시
            exchange_rate = self.__get_exchg_rate(self.close_date, ccy_0, ccy_1)
            exchange_rate_ex = self.__get_exchg_rate(self.change_date_info['1D'], ccy_0, ccy_1)

            exchange_chg = exchange_rate - exchange_rate_ex

            if ccy_0 == 'KRW':
                exchange_rate = f"{float(exchange_rate):.1f}"
                chg_str = chg_format(round(exchange_chg, 1))

            elif ccy_0 in ['EUR', 'JPY', 'GBP', 'AUD', 'SGD', 'CNH']:
                exchange_rate = f"{float(exchange_rate):.3f}"
                chg_str = chg_format(round(exchange_chg, 3))

            ws.range(self.excel_cell_map[ccy_0]['rate_map']).value = self.excel_cell_map[ccy_0]['rate_nm'] + exchange_rate + f"\n\nchg\n{chg_str}"

            # 테이블 표시
            ws.range(self.excel_cell_map[ccy_0]['table_map']).value = df.values


