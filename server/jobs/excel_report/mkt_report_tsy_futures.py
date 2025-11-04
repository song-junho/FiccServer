from server.db.ficc_sql import execute
from scipy.stats import percentileofscore
from server.lib.excel_report import *
import numpy as np
from tqdm import tqdm

import xlwings as xw

class KrwTsyFutTable:

    def __init__(self, close_date):

        date_cls = easily_used.get_date_cls('KRW')

        self.close_date = close_date
        self.ex_date = date_cls.day_add(pd.to_datetime(self.close_date), -1, 1).strftime('%Y%m%d')

        # 한국 국채 선물 코드
        self.krw_tsy_future_code = ['KRWTRF3Y', 'KRWTRF10Y', 'KRWTRF30Y']

        # 국채 선물 클래스
        self.dict_krw_fut = {
            '3Y': {
                'NEAR': KrwTsyFutures(self.close_date, 3, 'NEAR')
                , 'FAR': KrwTsyFutures(self.close_date, 3, 'FAR')
            }
            , '10Y': {
                'NEAR': KrwTsyFutures(self.close_date, 10, 'NEAR')
                , 'FAR': KrwTsyFutures(self.close_date, 10, 'FAR')
            }
            , '30Y': {
                'NEAR': KrwTsyFutures(self.close_date, 30, 'NEAR')
                , 'FAR': KrwTsyFutures(self.close_date, 30, 'FAR')
            }
        }

        # 평가일 마켓정보
        query = f'''
        SELECT * from FIC_TSY_FUTURE_MKT_DATA
        WHERE 1=1
        AND TDATE = '{self.close_date}'
        '''
        self.df_tsy_fut_mkt_data = pd.read_sql(query, server.conn)

        # 평가(전일) 마켓정보
        query = f'''
        SELECT * from FIC_TSY_FUTURE_MKT_DATA
        WHERE 1=1
        AND TDATE = '{self.ex_date}'
        '''
        self.df_tsy_fut_mkt_data_ex = pd.read_sql(query, server.conn)

        # 국채 선물 유관 금리(통계치)
        ex_date = date_cls.month_add(pd.to_datetime(self.close_date), -12*5, 1).strftime('%Y%m%d')
        query = f'''
        SELECT * from FIC_TSY_FUTURE_RATE
        WHERE 1=1
        AND TDATE >= '{ex_date}'
        AND CONTRACT_TYPE = 'NEAR'
        '''
        self.df_tsy_fut_rate_5y = pd.read_sql(query, server.conn)

        # 국채 선물 유관 금리(통계치)
        ex_date = date_cls.month_add(pd.to_datetime(self.close_date), -12 * 5, 1).strftime('%Y%m%d')
        query = f'''
        SELECT * from FIC_TSY_FUTURE_MKT_DATA
        WHERE 1=1
        AND TDATE >= '{ex_date}'
        '''
        self.df_tsy_fut_mkt_data_5y = pd.read_sql(query, server.conn)

        # 국채 선물 유관 금리(통계치)
        ex_date = date_cls.month_add(pd.to_datetime(self.close_date), -12 * 5, 1).strftime('%Y%m%d')
        query = f'''
        SELECT * from FIC_TSY_FUTURE_BASIS_DATA
        WHERE 1=1
        AND TDATE >= '{ex_date}'
        '''
        self.df_tsy_fut_basis_data_5y = pd.read_sql(query, server.conn)

    def update_fut_rate(self, ccy, start_date=None, end_date=None):

        if start_date is None:
            query = f'''
            SELECT MAX(TDATE) FROM FIC_TSY_FUTURE_RATE
            WHERE 1=1
            AND TDATE <= '{end_date}'
            AND TRF_ID LIKE '%{ccy}%'
            '''
            df = pd.read_sql(query, server.conn)
            start_date = df.values[0][0]

        if end_date is None:
            end_date = self.close_date

        # 기간 설정
        date_cls = easily_used.get_date_cls("KRW")
        list_date_range = list(pd.date_range(start_date, end_date))

        q_ = list()
        for t_date in list_date_range:

            if date_cls.is_good_day(t_date):
                q_.append(t_date.strftime('%Y%m%d'))

        list_date_range = q_

        query = f'''
        DELETE FIC_TSY_FUTURE_RATE
        WHERE 1=1
        AND TDATE <= '{end_date}'
        AND TDATE >= '{start_date}'
        AND TRF_ID LIKE '%{ccy}%'
        '''
        execute(query)

        q_ = list()
        for t_date in list_date_range:
            for contract_type in ["NEAR", "FAR"]:
                for tenor in [3, 10, 30]:

                    cls_tsy_fut = KrwTsyFutures(t_date, tenor, contract_type)

                    trf_id = cls_tsy_fut.future_code

                    ytm = cls_tsy_fut.fut_mkt_rate
                    basket_ytm = cls_tsy_fut.avg_fwd_rate
                    swap_rate = cls_tsy_fut.fwd_swap_rate

                    q_.append(pd.DataFrame([t_date, trf_id, contract_type, ytm, basket_ytm, swap_rate]).T)

        df = pd.concat(q_)
        df.columns = ["TDATE", "TRF_ID", "CONTRACT_TYPE", "YTM", "BASKET_YTM", "SWAP"]
        df = df.reset_index(drop=True)

        easily_used.insert_many("FIC_TSY_FUTURE_RATE", df)
        server.conn.commit()

    def update_fut_basis(self, ccy, start_date=None, end_date=None):

        if start_date is None:
            query = f'''
            SELECT MAX(TDATE) FROM FIC_TSY_FUTURE_BASIS_DATA
            WHERE 1=1
            AND TDATE <= '{end_date}'
            AND TRF_ID LIKE '%{ccy}%'
            '''
            df = pd.read_sql(query, server.conn)
            start_date = df.values[0][0]

        if end_date is None:
            end_date = self.close_date

        # 기간 설정
        date_cls = easily_used.get_date_cls("KRW")
        list_date_range = list(pd.date_range(start_date, end_date))

        q_ = list()
        for t_date in list_date_range:

            if date_cls.is_good_day(t_date):
                q_.append(t_date.strftime('%Y%m%d'))

        list_date_range = q_

        query = f'''
        DELETE FIC_TSY_FUTURE_BASIS_DATA
        WHERE 1=1
        AND TDATE <= '{end_date}'
        AND TDATE >= '{start_date}'
        AND TRF_ID LIKE '%{ccy}%'
        '''
        execute(query)

        q_ = list()
        for t_date in list_date_range:
            for tenor in [3, 10, 30]:

                cls_tsy_fut = KrwTsyFutures(t_date, tenor, "NEAR")

                trf_id = cls_tsy_fut.future_code

                pay_date = cls_tsy_fut.pay_date
                spot_prcie = cls_tsy_fut.fut_fair_price
                basis = cls_tsy_fut.basis
                basis_bp = cls_tsy_fut.basis_bp

                q_.append(pd.DataFrame([t_date, trf_id, pay_date, spot_prcie, basis, basis_bp]).T)

        df = pd.concat(q_)
        df.columns = ["TDATE", "TRF_ID", "PAY_DATE", "SPOT_PRICE", "BASIS", "BASIS_BP"]
        df = df.reset_index(drop=True)

        easily_used.insert_many("FIC_TSY_FUTURE_BASIS_DATA", df)
        server.conn.commit()

    def __get_swap_spread(self, t_date, trf_id, contract_type):

        query = f'''
        SELECT * from FIC_TSY_FUTURE_RATE
        WHERE 1=1
        AND TDATE = '{t_date}'
        AND TRF_ID = '{trf_id}'
        AND CONTRACT_TYPE = '{contract_type}'
        '''
        df = pd.read_sql(query, server.conn)

        if len(df) == 0:
            query = f'''
            SELECT * FROM FIC_TSY_FUTURE_RATE
            WHERE 1=1
            AND TDATE = (
            SELECT MAX(TDATE) FROM FIC_TSY_FUTURE_RATE
            WHERE 1=1
            AND TDATE <= '{t_date}'
            AND TRF_ID = '{trf_id}'
            )
            '''
            df = pd.read_sql(query, server.conn)

        val = (df["YTM"] - df["SWAP"]).values[0]

        return val

    def drop_low_volume(self, df):

        df_tsy_fut_mkt_data_5y = self.df_tsy_fut_mkt_data_5y

        i = 0
        for contract_type in ['NEAR', 'FAR']:
            for trf_id in self.krw_tsy_future_code:
                arr_vol = df_tsy_fut_mkt_data_5y.loc[(df_tsy_fut_mkt_data_5y['TRF_ID'] == trf_id) & (
                            df_tsy_fut_mkt_data_5y['CONTRACT_TYPE'] == contract_type), 'VOLUME'].to_list()
                median = np.median(arr_vol)

                if df.loc[i, 'VOLUME'] < median / 10:
                    df.loc[i] = ['' for i in range(len(df.loc[0]))]
                i += 1

        return df

    def get_krw_fut_delta(self, tenor, near_far, delta_type='MKT'):
        """
        한국 국채 선물 DELTA 계산
        :param tenor:
        :param near_far:
        :param delta_type:
        :return:
        """

        cls_tsy_fut_main = self.dict_krw_fut[f"{str(tenor)}Y"][near_far]

        if delta_type == 'MKT':

            cls_tsy_fut_all = KrwTsyFutures(self.close_date, tenor, near_far, ytm_add=0.0001, delta_index=999)
            delta = (cls_tsy_fut_all.fut_fair_price - cls_tsy_fut_main.fut_fair_price) * 100

        elif delta_type == 'BASKET':
            cls_tsy_fut_0 = KrwTsyFutures(self.close_date, tenor, near_far, ytm_add=0.0001, delta_index=0)
            cls_tsy_fut_1 = KrwTsyFutures(self.close_date, tenor, near_far, ytm_add=0.0001, delta_index=1)
            cls_tsy_fut_2 = KrwTsyFutures(self.close_date, tenor, near_far, ytm_add=0.0001, delta_index=2)

            delta = 0
            delta += (cls_tsy_fut_0.fut_fair_price - cls_tsy_fut_main.fut_fair_price) * 100
            delta += (cls_tsy_fut_1.fut_fair_price - cls_tsy_fut_main.fut_fair_price) * 100
            delta += (cls_tsy_fut_2.fut_fair_price - cls_tsy_fut_main.fut_fair_price) * 100

        else:
            raise

        return delta

    def get_krw_fut_carry(self, tenor, near_far):
        """
        한국 국채 선물 CARRY 계산
        :param tenor:
        :param near_far:
        :return:
        """

        cls_tsy_fut_main = self.dict_krw_fut[f"{str(tenor)}Y"][near_far]
        cls_tsy_fut_day_add = KrwTsyFutures(self.close_date, tenor, near_far, day_add=1)

        carry = (cls_tsy_fut_day_add.fut_fair_price - cls_tsy_fut_main.fut_fair_price) * 10000

        return carry

    def get_info_table(self):

        q_ = list()
        for contract_type in ['NEAR', 'FAR']:

            q_0 = list()
            for trf_id in self.krw_tsy_future_code:

                tenor = int(trf_id[6:].replace('U', '').replace('Y', ''))
                tenor_nm = str(tenor) + "Y"

                cls_tsy_fut = self.dict_krw_fut[str(tenor) + 'Y'][contract_type]

                underlying_ticker = cls_tsy_fut.uly_ticker
                pay_date = cls_tsy_fut.pay_date

                q_0.append([tenor_nm, underlying_ticker, pay_date])
            q_.append(pd.DataFrame(q_0))

        df = pd.DataFrame(data=pd.concat(q_).values, columns=['TENOR', 'TICKER', 'LTD'])

        return df

    def get_market_table(self):

        q_ = list()
        for contract_type in ['NEAR', 'FAR']:

            df_tsy_fut_mkt_data = self.df_tsy_fut_mkt_data[self.df_tsy_fut_mkt_data['CONTRACT_TYPE'] == contract_type]
            df_tsy_fut_mkt_data_ex = self.df_tsy_fut_mkt_data_ex[self.df_tsy_fut_mkt_data_ex['CONTRACT_TYPE'] == contract_type]

            q_0 = list()
            for trf_id in self.krw_tsy_future_code:

                tenor = int(trf_id[6:].replace('U', '').replace('Y', ''))
                cls_tsy_fut = self.dict_krw_fut[str(tenor) + 'Y'][contract_type]

                # 평가일
                price = cls_tsy_fut.fut_mkt_price
                volume = df_tsy_fut_mkt_data.loc[df_tsy_fut_mkt_data['TRF_ID'] == trf_id, 'VOLUME'].values[0]

                # 평가 전일
                # 임시
                price_ex = df_tsy_fut_mkt_data_ex.loc[df_tsy_fut_mkt_data_ex['TRF_ID'] == trf_id, 'PRICE'].values[0]

                price_chg = price - price_ex

                delta = self.get_krw_fut_delta(tenor, contract_type, 'MKT')

                delta_basket = self.get_krw_fut_delta(tenor, contract_type, 'BASKET')

                q_0.append([price, price_chg, volume, delta, delta_basket])
            q_.append(pd.DataFrame(q_0))

        df = pd.DataFrame(data=pd.concat(q_).values, columns=['RATE', 'CHG', 'VOLUME', 'DELTA', 'DELTA_BASKET'])

        return df

    def get_theory_table(self):

        q_ = list()
        for contract_type in ['NEAR', 'FAR']:

            q_0 = list()
            for trf_id in self.krw_tsy_future_code:

                tenor = int(trf_id[6:].replace('U', '').replace('Y', ''))

                cls_tsy_fut = self.dict_krw_fut[str(tenor) + 'Y'][contract_type]
                cls_tsy_fut_ex = KrwTsyFutures(self.ex_date, tenor, contract_type)

                fair_price = cls_tsy_fut.fut_fair_price
                fair_price_ex = cls_tsy_fut_ex.fut_fair_price

                fair_price_chg = fair_price - fair_price_ex

                basis = cls_tsy_fut.basis * 100
                basis_ex = cls_tsy_fut_ex.basis * 100

                basis_chg = basis - basis_ex

                repo_rate = cls_tsy_fut.repo_rate * 100

                # carry = self.get_krw_fut_carry(tenor, contract_type)
                carry = cls_tsy_fut.basis_bp

                q_0.append([fair_price, fair_price_chg, basis, basis_chg, repo_rate, carry])
            q_.append(pd.DataFrame(q_0))

        df = pd.DataFrame(data=pd.concat(q_).values, columns=['RATE', 'CHG', 'BASIS', 'CHG', 'REPO', 'CARRY'])

        return df

    def get_implied_table(self):

        q_ = list()
        for contract_type in ['NEAR', 'FAR']:

            q_0 = list()
            for trf_id in self.krw_tsy_future_code:

                tenor = int(trf_id[6:].replace('U', '').replace('Y', ''))

                cls_tsy_fut = self.dict_krw_fut[str(tenor) + 'Y'][contract_type]

                ytm = cls_tsy_fut.fut_mkt_rate * 100
                swap = cls_tsy_fut.fwd_swap_rate * 100

                swap_spread = cls_tsy_fut.swap_spread * 10000  # BP 환산

                q_0.append([ytm, swap, swap_spread])

            q_.append(pd.DataFrame(q_0))

        df = pd.DataFrame(data=pd.concat(q_).values, columns=['YTM', 'SWAP', 'SPREAD'])

        return df

    def get_swap_spread_chg_table(self):

        date_cls = easily_used.get_date_cls('KRW')

        q_ = list()
        for contract_type in ['NEAR', 'FAR']:

            q_0 = list()
            for trf_id in self.krw_tsy_future_code:

                tenor = int(trf_id[6:].replace('U', '').replace('Y', ''))

                cls_tsy_fut = self.dict_krw_fut[str(tenor) + 'Y'][contract_type]

                swap_spread = cls_tsy_fut.swap_spread * 10000  # BP 환산

                # 과거 T-@(1D, 1W, 1M)
                chg_0 = swap_spread - self.__get_swap_spread(
                    date_cls.day_add(pd.to_datetime(self.close_date), -1, flag=1).strftime('%Y%m%d'), trf_id, contract_type) * 10000
                chg_1 = swap_spread - self.__get_swap_spread(
                    date_cls.day_add(pd.to_datetime(self.close_date), -7, flag=1).strftime('%Y%m%d'), trf_id, contract_type) * 10000
                chg_2 = swap_spread - self.__get_swap_spread(
                    date_cls.day_add(pd.to_datetime(self.close_date), -30, flag=1).strftime('%Y%m%d'), trf_id, contract_type) * 10000

                q_0.append([chg_0, chg_1, chg_2])

            q_.append(pd.DataFrame(q_0))

        df = pd.DataFrame(data=pd.concat(q_).values, columns=['1D', '1W', '1M'])

        return df

    def get_swap_spread_stat_table(self):

        def stat_list(arr_data):

            # Outlier 제거 (z_score)
            z_scores = np.abs((arr_data - np.mean(arr_data))) / np.std(arr_data)
            arr_data = arr_data[z_scores < 3]

            avg = arr_data.mean()
            std = arr_data.std()
            q_05 = np.quantile(arr_data, q=0.05)
            q_95 = np.quantile(arr_data, q=0.95)

            rnk = round(100 - percentileofscore(arr_data, arr_data[-1]), 0)

            return [avg, q_05, q_95, std, rnk]

        df_tsy_fut_rate_5y = self.df_tsy_fut_rate_5y
        df_tsy_fut_basis_data_5y = self.df_tsy_fut_basis_data_5y

        q_0 = list()
        for trf_id in self.krw_tsy_future_code:

            df = df_tsy_fut_rate_5y[df_tsy_fut_rate_5y['TRF_ID'] == trf_id]
            df = df[df['CONTRACT_TYPE'] == "NEAR"]
            df_0 = df.sort_values("TDATE")

            df = df_tsy_fut_basis_data_5y[df_tsy_fut_basis_data_5y['TRF_ID'] == trf_id]
            df['DAYS'] = (pd.to_datetime(df['PAY_DATE']) - pd.to_datetime(df['TDATE'])).apply(lambda x:x.days)
            df = df[df['DAYS'] >= 10]  # 만기까지 10일 이상 데이터만 모수
            df_1 = df.sort_values("TDATE")

            arr_ytm = np.array(df_0["YTM"])
            arr_swap = np.array(df_0["SWAP"])

            arr_basis_bp = np.array(df_1["BASIS_BP"])
            arr_swap_spread = (arr_ytm - arr_swap) * 10000

            # 통계치 리스트 삽입(SWAP_SPREAD, BASKET_SPREAD)
            q_0.append(pd.DataFrame(stat_list(arr_swap_spread) + stat_list(arr_basis_bp)).T)

        df = pd.DataFrame(data=pd.concat(q_0).values)
        df = pd.concat([df, df]).reset_index(drop=True)  # 월월물 통계도 근월물로 처리한다.

        return df


class EtcTsyFutTable:

    def __init__(self, close_date):

        date_cls = easily_used.get_date_cls('KRW')

        self.close_date = close_date
        self.ex_date = date_cls.day_add(pd.to_datetime(self.close_date), -1, 1).strftime('%Y%m%d')

        # 국채 선물 코드
        self.tsy_future_code = {
            "USD": ['USDTRF2Y', 'USDTRF3Y', 'USDTRF5Y', 'USDTRF10Y', 'USDTRFU10Y', 'USDTRF30Y', 'USDTRFU30Y']
            , "DEU": ['DEUTRF2Y', 'DEUTRF5Y', 'DEUTRF10Y', 'DEUTRF30Y']
            , "FRA": ['FRATRF10Y']
            , "ITA": ['ITATRF10Y']
            , "GBR": ['GBRTRF10Y']
            , "JPY": ['JPYTRF10Y']
            # , "ETC": ['CHETRF10Y', 'FRATRF10Y', 'ITATRF10Y', 'GBRTRF10Y', 'JPNTRF10Y']
        }

        # 국채 선물 클래스
        self.dict_future_cls = {
            # USD
            'USDTRF2Y': {
                'NEAR': EtcTsyFutures(self.close_date, 2, 'NEAR')
                , 'FAR': EtcTsyFutures(self.close_date, 2, 'FAR')
            }
            , 'USDTRF3Y': {
                'NEAR': EtcTsyFutures(self.close_date, 3, 'NEAR')
                , 'FAR': EtcTsyFutures(self.close_date, 3, 'FAR')
            }
            , 'USDTRF5Y': {
                'NEAR': EtcTsyFutures(self.close_date, 5, 'NEAR')
                , 'FAR': EtcTsyFutures(self.close_date, 5, 'FAR')
            }
            , 'USDTRF10Y': {
                'NEAR': EtcTsyFutures(self.close_date, 10, 'NEAR')
                , 'FAR': EtcTsyFutures(self.close_date, 10, 'FAR')
            }
            , 'USDTRFU10Y': {
                'NEAR': EtcTsyFutures(self.close_date, 10, 'NEAR', ultra='U')
                , 'FAR': EtcTsyFutures(self.close_date, 10, 'FAR', ultra='U')
            }
            , 'USDTRF30Y': {
                'NEAR': EtcTsyFutures(self.close_date, 30, 'NEAR')
                , 'FAR': EtcTsyFutures(self.close_date, 30, 'FAR')
            }
            , 'USDTRFU30Y': {
                'NEAR': EtcTsyFutures(self.close_date, 30, 'NEAR', ultra='U')
                , 'FAR': EtcTsyFutures(self.close_date, 30, 'FAR', ultra='U')
            }

            # DEU
            , 'DEUTRF2Y': {
                'NEAR': EtcTsyFutures(self.close_date, 2, 'NEAR', ccy='DEU')
                , 'FAR': EtcTsyFutures(self.close_date, 2, 'FAR', ccy='DEU')
            }
            , 'DEUTRF5Y': {
                'NEAR': EtcTsyFutures(self.close_date, 5, 'NEAR', ccy='DEU')
                , 'FAR': EtcTsyFutures(self.close_date, 5, 'FAR', ccy='DEU')
            }
            , 'DEUTRF10Y': {
                'NEAR': EtcTsyFutures(self.close_date, 10, 'NEAR', ccy='DEU')
                , 'FAR': EtcTsyFutures(self.close_date, 10, 'FAR', ccy='DEU')
            }
            , 'DEUTRF30Y': {
                'NEAR': EtcTsyFutures(self.close_date, 30, 'NEAR', ccy='DEU')
                , 'FAR': EtcTsyFutures(self.close_date, 30, 'FAR', ccy='DEU')
            }

            #FRA
            , 'FRATRF10Y': {
                'NEAR': EtcTsyFutures(self.close_date, 10, 'NEAR', ccy='FRA')
                , 'FAR': EtcTsyFutures(self.close_date, 10, 'FAR', ccy='FRA')
            }

            # ITA
            , 'ITATRF10Y': {
                'NEAR': EtcTsyFutures(self.close_date, 10, 'NEAR', ccy='ITA')
                , 'FAR': EtcTsyFutures(self.close_date, 10, 'FAR', ccy='ITA')
            }

            # GBR
            , 'GBRTRF10Y': {
                'NEAR': EtcTsyFutures(self.close_date, 10, 'NEAR', ccy='GBR')
                , 'FAR': EtcTsyFutures(self.close_date, 10, 'FAR', ccy='GBR')
            }

            # JPN
            , 'JPYTRF10Y': {
                'NEAR': EtcTsyFutures(self.close_date, 10, 'NEAR', ccy='JPY')
                , 'FAR': EtcTsyFutures(self.close_date, 10, 'FAR', ccy='JPY')
            }

        }

        # 평가일 마켓정보
        query = f'''
        SELECT * from FIC_TSY_FUTURE_MKT_DATA
        WHERE 1=1
        AND TDATE = '{self.close_date}'
        '''
        self.df_tsy_fut_mkt_data = pd.read_sql(query, server.conn)

        # 평가(전일) 마켓정보
        query = f'''
        SELECT * from FIC_TSY_FUTURE_MKT_DATA
        WHERE 1=1
        AND TDATE = '{self.ex_date}'
        '''
        self.df_tsy_fut_mkt_data_ex = pd.read_sql(query, server.conn)

        # 국채 선물 유관 금리(통계치)
        ex_date = date_cls.month_add(pd.to_datetime(self.close_date), -12*5, 1).strftime('%Y%m%d')
        query = f'''
        SELECT * from FIC_TSY_FUTURE_RATE
        WHERE 1=1
        AND TDATE >= '{ex_date}'
        -- AND CONTRACT_TYPE = 'NEAR'
        '''
        self.df_tsy_fut_rate_5y = pd.read_sql(query, server.conn)

        # 국채 선물 유관 금리(통계치)
        ex_date = date_cls.month_add(pd.to_datetime(self.close_date), -12 * 5, 1).strftime('%Y%m%d')
        query = f'''
        SELECT * from FIC_TSY_FUTURE_MKT_DATA
        WHERE 1=1
        AND TDATE >= '{ex_date}'
        '''
        self.df_tsy_fut_mkt_data_5y = pd.read_sql(query, server.conn)

        # 국채 선물 BASIS(통계치)
        ex_date = date_cls.month_add(pd.to_datetime(self.close_date), -12 * 5, 1).strftime('%Y%m%d')
        query = f'''
        SELECT * from FIC_TSY_FUTURE_BASIS_DATA
        WHERE 1=1
        AND TDATE >= '{ex_date}'
        '''
        self.df_tsy_fut_basis_data_5y = pd.read_sql(query, server.conn)

    def drop_low_volume(self, df, ccy):

        """
        1. USD 이외 통화
            Tenor별 근/월월물 만기일자가 통일돼 있어 거래량을 묶음으로 관리할 수 있다.
            근월물 Group 거래량 중위값 20% 미만인 경우 Table에 출력하지 않는다.

        2. USD
            Tenor 별 근/월월물 만기일자가 통일되지 않아 거래량을 묶음으로 관리할 수 없다.
            Tenor 별 근월물 거래량 중위값 20% 미만인 경우 Table에 출력하지 않는다.

        :param df:
        :param ccy:
        :return:
        """

        df_tsy_fut_mkt_data_5y = self.df_tsy_fut_mkt_data_5y

        if ccy == "USD":

            for i, rows in df.iterrows():

                tenor = rows["TENOR"]
                trf_id = ccy + "TRF" + tenor

                # 근월물 거래량 중위값
                arr_vol = df_tsy_fut_mkt_data_5y.loc[(df_tsy_fut_mkt_data_5y['TRF_ID'].str.contains(trf_id)) & (
                        df_tsy_fut_mkt_data_5y['CONTRACT_TYPE'] == "NEAR"), 'VOLUME'].to_list()
                median = np.median(arr_vol)

                volume = rows['VOLUME']

                if volume < median / 10:
                    df.loc[i] = ['' for i in range(len(df.loc[0]))]

        else:
            # 전체 근월물 거래량 중위값
            arr_vol = df_tsy_fut_mkt_data_5y.loc[(df_tsy_fut_mkt_data_5y['TRF_ID'].str.contains(ccy)) & (
                    df_tsy_fut_mkt_data_5y['CONTRACT_TYPE'] == "NEAR"), 'VOLUME'].to_list()
            median = np.median(arr_vol)

            for cnt_type in ["NEAR", "FAR"]:

                total_vol = np.sum(df.loc[df["CONTRACT_TYPE"] == cnt_type , 'VOLUME'])

                if total_vol < median / 5:
                    df.loc[df["CONTRACT_TYPE"] == cnt_type] = ['' for i in range(len(df.loc[0]))]

        return df

    @staticmethod
    def is_ultra(trf_id):

        if trf_id in ["USDTRFU10Y", "USDTRFU30Y"]:
            return True
        else:
            return False

    def update_fut_rate(self, ccy, start_date=None, end_date=None):

        if start_date is None:
            query = f'''
            SELECT MAX(TDATE) FROM FIC_TSY_FUTURE_RATE
            WHERE 1=1
            AND TDATE <= '{end_date}'
            AND TRF_ID LIKE '%{ccy}%'
            '''
            df = pd.read_sql(query, server.conn)
            start_date = df.values[0][0]

        if end_date is None:
            end_date = self.close_date

        query = f'''
        select * from FIC_TSY_FUTURE_CTD_DATA
        where 1=1
        AND TDATE <= '{end_date}'
        AND TDATE >= '{start_date}'
        and TRF_ID LIKE '%{ccy}%'
        '''
        df = pd.read_sql(query, server.conn)
        list_date = sorted(list(df["TDATE"].unique()))

        # 기간 설정
        date_cls = easily_used.get_date_cls("KRW")
        q_ = list()
        for t_date in list_date:

            if date_cls.is_good_day(pd.to_datetime(t_date)):
                q_.append(t_date)

        list_date_range = q_

        query = f'''
        DELETE FIC_TSY_FUTURE_RATE
        WHERE 1=1
        AND TDATE <= '{end_date}'
        AND TDATE >= '{start_date}'
        AND TRF_ID LIKE '%{ccy}%'
        '''
        execute(query)

        list_trf_id = self.tsy_future_code[ccy]

        q_ = list()
        for t_date in tqdm(list_date_range):
            for contract_type in ['NEAR', 'FAR']:
                for trf_id in list_trf_id:

                    ultra = 'U' if self.is_ultra(trf_id) else ''
                    tenor = int(trf_id[6:].replace('U', '').replace('Y', ''))

                    cls_tsy_fut = EtcTsyFutures(t_date, tenor, contract_type, ccy=ccy, ultra=ultra)
                    cls_tsy = cls_tsy_fut.cls_tsy

                    trf_id = cls_tsy_fut.future_code

                    ytm = cls_tsy_fut.fut_mkt_rate  # Implied YTM
                    basket_ytm = cls_tsy.ytm
                    swap_rate = cls_tsy_fut.fwd_swap_rate

                    q_.append(pd.DataFrame([t_date, trf_id, contract_type, ytm, basket_ytm, swap_rate]).T)

        df = pd.concat(q_)
        df.columns = ["TDATE", "TRF_ID", "CONTRACT_TYPE", "YTM", "BASKET_YTM", "SWAP"]
        df = df.reset_index(drop=True)

        easily_used.insert_many("FIC_TSY_FUTURE_RATE", df)
        server.conn.commit()

    def update_fut_basis(self, ccy, start_date=None, end_date=None):

        if start_date is None:
            query = f'''
            SELECT MAX(TDATE) FROM FIC_TSY_FUTURE_BASIS_DATA
            WHERE 1=1
            AND TDATE <= '{end_date}'
            AND TRF_ID LIKE '%{ccy}%'
            '''
            df = pd.read_sql(query, server.conn)
            start_date = df.values[0][0]

        if end_date is None:
            end_date = self.close_date

        query = f'''
                select * from FIC_TSY_FUTURE_CTD_DATA
                where 1=1
                AND TDATE <= '{end_date}'
                AND TDATE >= '{start_date}'
                and TRF_ID LIKE '%{ccy}%'
                '''
        df = pd.read_sql(query, server.conn)
        list_date = sorted(list(df["TDATE"].unique()))

        # 기간 설정
        date_cls = easily_used.get_date_cls("KRW", ccy)

        q_ = list()
        for t_date in list_date:

            if date_cls.is_good_day(pd.to_datetime(t_date)):
                q_.append(t_date)

        list_date_range = q_

        query = f'''
        DELETE FIC_TSY_FUTURE_BASIS_DATA
        WHERE 1=1
        AND TDATE <= '{end_date}'
        AND TDATE >= '{start_date}'
        AND TRF_ID LIKE '%{ccy}%'
        '''
        execute(query)

        list_trf_id = self.tsy_future_code[ccy]

        q_ = list()
        for t_date in tqdm(list_date_range):
            for trf_id in list_trf_id:

                tenor = int(trf_id[6:].replace('U', '').replace('Y', ''))
                ultra = 'U' if self.is_ultra(trf_id) else ''

                try:
                    cls_tsy_fut = EtcTsyFutures(t_date, tenor, "NEAR", ccy=ccy, ultra=ultra)
                except:
                    print(trf_id, t_date)
                    continue

                pay_date = cls_tsy_fut.pay_date
                spot_prcie = cls_tsy_fut.cls_tsy.price_dirty
                basis = cls_tsy_fut.net_basis
                basis_bp = cls_tsy_fut.net_basis_bp

                q_.append(pd.DataFrame([t_date, trf_id, pay_date, spot_prcie, basis, basis_bp]).T)

        df = pd.concat(q_)
        df.columns = ["TDATE", "TRF_ID", "PAY_DATE", "SPOT_PRICE", "BASIS", "BASIS_BP"]
        df = df.reset_index(drop=True)

        easily_used.insert_many("FIC_TSY_FUTURE_BASIS_DATA", df)
        server.conn.commit()

    def __get_swap_spread(self, t_date, trf_id, contract_type):

        query = f'''
        SELECT * from FIC_TSY_FUTURE_RATE
        WHERE 1=1
        AND TDATE = '{t_date}'
        AND TRF_ID = '{trf_id}'
        AND CONTRACT_TYPE = '{contract_type}'
        '''

        df = pd.read_sql(query, server.conn)

        if len(df) == 0:
            query = f'''
            SELECT * FROM FIC_TSY_FUTURE_RATE
            WHERE 1=1
            AND TDATE = (
            SELECT MAX(TDATE) FROM FIC_TSY_FUTURE_RATE
            WHERE 1=1
            AND TDATE <= '{t_date}'
            AND TRF_ID = '{trf_id}'
            AND CONTRACT_TYPE = '{contract_type}'
            )
            '''
            df = pd.read_sql(query, server.conn)

        val = (df["YTM"] - df["SWAP"]).values[0]

        return val

    def get_fut_delta(self, trf_id, tenor, near_far):
        """
        국채 선물 DELTA 계산
        :param tenor:
        :param near_far:
        :param delta_type:
        :return:
        """

        cls_tsy_fut_main = self.dict_future_cls[f"{trf_id}"][near_far]

        ultra = 'U' if self.is_ultra(trf_id) else ''

        cls_tsy_fut_delta = EtcTsyFutures(self.close_date, tenor, near_far, ytm_add=0.0001, ultra=ultra, ccy=trf_id[:3])
        delta = (cls_tsy_fut_delta.std_price - cls_tsy_fut_main.std_price) * 100

        return delta

    def get_fut_carry(self, trf_id, tenor, near_far):
        """
        국채 선물 CARRY 계산
        :param tenor:
        :param near_far:
        :return:
        """

        cls_tsy_fut_main = self.dict_future_cls[f"{trf_id}"][near_far]

        ultra = 'U' if self.is_ultra(trf_id) else ''

        cls_tsy_fut_day_add = EtcTsyFutures(self.close_date, tenor, near_far, day_add=1, ultra=ultra, ccy=trf_id[:3])

        carry = (cls_tsy_fut_day_add.std_price - cls_tsy_fut_main.std_price) * 10000

        return carry

    def get_info_table(self, ccy):

        list_trf_id = self.tsy_future_code[ccy]

        q_ = list()
        for contract_type in ['NEAR', 'FAR']:

            q_0 = list()
            for trf_id in list_trf_id:

                tenor = int(trf_id[6:].replace('U', '').replace('Y', ''))
                tenor_nm = str(tenor) + "Y"

                cls_tsy_fut = self.dict_future_cls[trf_id][contract_type]

                underlying_ticker = cls_tsy_fut.uly_ticker
                ctd_fnd = cls_tsy_fut.ctd_fnd
                ctd_ldd = cls_tsy_fut.ctd_ldd

                q_0.append([contract_type, tenor_nm, underlying_ticker, ctd_fnd, ctd_ldd])
            q_.append(pd.DataFrame(q_0))

        df = pd.DataFrame(data=pd.concat(q_).values, columns=['CONTRACT_TYPE', 'TENOR', 'TICKER', 'FND', 'LDD'])

        return df

    def get_market_table(self, ccy):

        list_trf_id = self.tsy_future_code[ccy]

        q_ = list()
        for contract_type in ['NEAR', 'FAR']:

            df_tsy_fut_mkt_data = self.df_tsy_fut_mkt_data[self.df_tsy_fut_mkt_data['CONTRACT_TYPE'] == contract_type]
            df_tsy_fut_mkt_data_ex = self.df_tsy_fut_mkt_data_ex[self.df_tsy_fut_mkt_data_ex['CONTRACT_TYPE'] == contract_type]

            q_0 = list()
            for trf_id in list_trf_id:

                # 평가일
                price = df_tsy_fut_mkt_data.loc[df_tsy_fut_mkt_data['TRF_ID'] == trf_id, 'PRICE'].values[0]
                volume = df_tsy_fut_mkt_data.loc[df_tsy_fut_mkt_data['TRF_ID'] == trf_id, 'VOLUME'].values[0]

                # 평가 전일
                price_ex = df_tsy_fut_mkt_data_ex.loc[df_tsy_fut_mkt_data_ex['TRF_ID'] == trf_id, 'PRICE'].values[0]

                price_chg = price - price_ex

                tenor = int(trf_id[6:].replace('U', '').replace('Y', ''))

                delta = self.get_fut_delta(trf_id, tenor, contract_type)

                q_0.append([price, price_chg, volume, delta])
            q_.append(pd.DataFrame(q_0))

        df = pd.DataFrame(data=pd.concat(q_).values, columns=['RATE', 'CHG', 'VOLUME', 'DELTA'])

        return df

    def get_basket_table(self, ccy):

        list_trf_id = self.tsy_future_code[ccy]

        q_ = list()
        for contract_type in ['NEAR', 'FAR']:

            q_0 = list()
            for trf_id in list_trf_id:

                ultra = 'U' if self.is_ultra(trf_id) else ''
                tenor = int(trf_id[6:].replace('U', '').replace('Y', ''))

                cls_tsy_fut = self.dict_future_cls[trf_id][contract_type]

                cls_tsy = cls_tsy_fut.cls_tsy
                cls_tsy_ex = EtcTsyFutures(self.ex_date, tenor, contract_type, ccy=ccy, ultra=ultra).cls_tsy

                ctd_ticker = cls_tsy.bond_code
                ctd_ytm = cls_tsy.ytm * 100
                ctd_ytm_ex = cls_tsy_ex.ytm * 100

                ytm_chg = (ctd_ytm - ctd_ytm_ex) * 100  # BP

                repo_rate = cls_tsy.repo_rate * 100
                # carry = self.get_fut_carry(tenor=tenor, trf_id=trf_id, near_far=contract_type)
                carry = cls_tsy_fut.net_basis_bp

                q_0.append([ctd_ticker, ctd_ticker, ctd_ytm, ytm_chg, repo_rate, carry])
            q_.append(pd.DataFrame(q_0))

        df = pd.DataFrame(data=pd.concat(q_).values, columns=['CTD', 'CTD', 'YTM', 'CHG', 'REPO', 'CARRY'])

        return df

    def get_implied_table(self, ccy):

        list_trf_id = self.tsy_future_code[ccy]

        q_ = list()
        for contract_type in ['NEAR', 'FAR']:

            q_0 = list()
            for trf_id in list_trf_id:

                cls_tsy_fut = self.dict_future_cls[trf_id][contract_type]

                ytm = cls_tsy_fut.fut_mkt_rate * 100
                swap = cls_tsy_fut.fwd_swap_rate * 100
                swap_spread = cls_tsy_fut.swap_spread * 10000  # BP

                q_0.append([ytm, swap, swap_spread])
            q_.append(pd.DataFrame(q_0))

        df = pd.DataFrame(data=pd.concat(q_).values, columns=['YTM', 'SWAP', 'SPREAD'])

        return df

    def get_swap_spread_chg_table(self, ccy):

        date_cls = easily_used.get_date_cls('KRW')
        list_trf_id = self.tsy_future_code[ccy]

        q_ = list()
        for contract_type in ['NEAR', 'FAR']:

            q_0 = list()
            for trf_id in list_trf_id:

                cls_tsy_fut = self.dict_future_cls[trf_id][contract_type]

                swap_spread = cls_tsy_fut.swap_spread * 10000  # BP 환산

                # 과거 T-@(1D, 1W, 1M)
                chg_0 = swap_spread - self.__get_swap_spread(
                    date_cls.day_add(pd.to_datetime(self.close_date), -1, flag=1).strftime('%Y%m%d'), trf_id, contract_type) * 10000
                chg_1 = swap_spread - self.__get_swap_spread(
                    date_cls.day_add(pd.to_datetime(self.close_date), -7, flag=1).strftime('%Y%m%d'), trf_id, contract_type) * 10000
                chg_2 = swap_spread - self.__get_swap_spread(
                    date_cls.day_add(pd.to_datetime(self.close_date), -30, flag=1).strftime('%Y%m%d'), trf_id, contract_type) * 10000

                q_0.append([chg_0, chg_1, chg_2])

            q_.append(pd.DataFrame(q_0))

        df = pd.DataFrame(data=pd.concat(q_).values, columns=['1D', '1W', '1M'])

        return df

    def get_swap_spread_stat_table(self, ccy):

        def stat_list(arr_data):

            # Outlier 제거 (z_score)
            z_scores = np.abs((arr_data - np.mean(arr_data))) / np.std(arr_data)
            arr_data = arr_data[z_scores < 3]

            avg = arr_data.mean()
            std = arr_data.std()
            q_05 = np.quantile(arr_data, q=0.10)
            q_95 = np.quantile(arr_data, q=0.90)

            rnk = round(100 - percentileofscore(arr_data, arr_data[-1]), 0)

            return [avg, q_05, q_95, std, rnk]

        list_trf_id = self.tsy_future_code[ccy]

        df_tsy_fut_rate_5y = self.df_tsy_fut_rate_5y
        df_tsy_fut_basis_data_5y = self.df_tsy_fut_basis_data_5y

        q_0 = list()
        for trf_id in list_trf_id:

            df = df_tsy_fut_rate_5y[df_tsy_fut_rate_5y['TRF_ID'] == trf_id]
            df = df[df['CONTRACT_TYPE'] == "NEAR"]
            df_0 = df.sort_values("TDATE")

            df = df_tsy_fut_basis_data_5y[df_tsy_fut_basis_data_5y['TRF_ID'] == trf_id]
            df['DAYS'] = (pd.to_datetime(df['PAY_DATE']) - pd.to_datetime(df['TDATE'])).apply(lambda x: x.days)
            df = df[df['DAYS'] >= 40]  # 만기까지 10일 이상 데이터만 모수
            df_1 = df.sort_values("TDATE")

            arr_ytm = np.array(df_0["YTM"])
            arr_swap = np.array(df_0["SWAP"])

            arr_basis_bp = np.array(df_1["BASIS_BP"])
            arr_swap_spread = (arr_ytm - arr_swap) * 10000

            # 통계치 리스트 삽입(SWAP_SPREAD, BASKET_SPREAD)
            q_0.append(pd.DataFrame(stat_list(arr_swap_spread) + stat_list(arr_basis_bp)).T)

        df = pd.DataFrame(data=pd.concat(q_0).values)
        df = pd.concat([df, df]).reset_index(drop=True)  # 월월물 통계도 근월물로 처리한다.

        return df

class MktReportTsyFutures:

    def __init__(self, close_date, file_path):

        self.close_date = close_date
        self.file_path = file_path

        # 한국 국채 선물 코드
        self.krw_tsy_future_code = ['KRWTRF3Y', 'KRWTRF10Y', 'KRWTRF30Y']

        # 외화 국채 선물 CELL 매핑 변수
        self.dict_cell_map = {
            "USD": {
                "TABLE": "B15"
            }
            , "DEU": {
                "TABLE": "B32"
            }
            , "FRA": {
                "TABLE": ["B43", "B47"]
            }
            , "ITA": {
                "TABLE": ["B44", "B48"]
            }
            , "GBR": {
                "TABLE": ["B45", "B49"]
            }
            , "JPY": {
                "TABLE": ["B46", "B50"]
            }

        }

    @staticmethod
    def insert_fnd_ldd(cls_table, ws, range_0, range_1, contract_type='NEAR', ccy='USD'):

        list_trf_id = [x for x in list(cls_table.dict_future_cls.keys()) if isinstance(x, str) and ccy in x]

        for i, excel_idx in enumerate(range(range_0, range_1)):

            trf_id = list_trf_id[i]

            ctd_fnd = cls_table.dict_future_cls[trf_id][contract_type].ctd_fnd
            ctd_ldd = cls_table.dict_future_cls[trf_id][contract_type].ctd_ldd

            ws.range(f'D{excel_idx}').value = ctd_fnd[4:6] + "/" + ctd_fnd[6:8]
            ws.range(f'E{excel_idx}').value = ctd_ldd[4:6] + "/" + ctd_ldd[6:8]

    def insert_table_krw(self, cls_table, ws):

        # 국채 선물 YTM, BASKET_YTM, SWAP 업데이트
        cls_table.update_fut_rate("KRW", end_date=self.close_date)

        # 국채 선물 BASIS 업데이트
        cls_table.update_fut_basis("KRW", end_date=self.close_date)

        # 테이블 구성 생성
        q_df = list()
        q_df.append(cls_table.get_info_table())
        q_df.append(cls_table.get_market_table())
        q_df.append(cls_table.get_theory_table())
        q_df.append(cls_table.get_implied_table())
        q_df.append(cls_table.get_swap_spread_chg_table())
        q_df.append(cls_table.get_swap_spread_stat_table())

        df = pd.concat(q_df, axis=1)
        df = df.reset_index()

        # 전처리
        df.loc[df['LTD'] >= self.close_date, "NOTICE"] = 1
        df.loc[df['LTD'] < self.close_date, "NOTICE"] = -1

        # Notice 여부 기준으로 Sorting 변경
        df = df.sort_values(by=['NOTICE', 'index'], ascending=[False, True]).drop(columns=['index', 'NOTICE'])
        df = df.reset_index(drop=True)

        df['LTD'] = df['LTD'].apply(lambda x: x[4:6] + "/" + x[6:8])

        df.loc[df["LTD"] == min(df["LTD"]), "CONTRACT_TYPE"] = "NEAR"
        df.loc[df["LTD"] == max(df["LTD"]), "CONTRACT_TYPE"] = "FAR"
        df = cls_table.drop_low_volume(df)
        df = df.drop(columns=['CONTRACT_TYPE'])

        # Table 초기화
        rows, cols = df.shape
        ws.range('B6').value = np.empty((rows, cols), dtype=object)

        # 데이터 삽입
        ws.range('B6').value = df.values

        self.insert_krw_basket_name(cls_table, ws, df)

    def insert_krw_basket_name(self, cls_table, ws, df):

        str_data = ' * '
        for cnt_type in ["NEAR", "FAR"]:
            if (cnt_type == 'FAR') & (df.iloc[-1].values[0] == ''):
                continue
            str_data += cnt_type + ": "
            for tenor_nm in ["3Y", "10Y", "30Y"]:
                str_data += tenor_nm + "("
                cls_fut = cls_table.dict_krw_fut[tenor_nm][cnt_type]
                for krw_tsy in cls_fut.basket_tsy:
                    bond_name = krw_tsy.bond_name
                    bond_name = bond_name.split('(')[1].split(')')[0]
                    str_data += bond_name + ", "
                str_data = str_data[:-2]
                str_data += ") , "

            str_data = str_data[:-2]
            str_data += '      '

        ws.range('B12').value = str_data

    def insert_table(self, cls_table, ws, ccy):

        # fut_rate 업데이트
        cls_table.update_fut_rate(ccy, end_date=self.close_date)

        # fut_rate 업데이트
        cls_table.update_fut_basis(ccy, end_date=self.close_date)

        # Table 데이터 생성
        q_df = list()
        q_df.append(cls_table.get_info_table(ccy))
        q_df.append(cls_table.get_market_table(ccy))
        q_df.append(cls_table.get_basket_table(ccy))
        q_df.append(cls_table.get_implied_table(ccy))
        q_df.append(cls_table.get_swap_spread_chg_table(ccy))
        q_df.append(cls_table.get_swap_spread_stat_table(ccy))

        df = pd.concat(q_df, axis=1)

        # 전처리
        df.loc[df['FND'] >= self.close_date, "NOTICE"] = 1
        df.loc[df['FND'] < self.close_date, "NOTICE"] = -1

        # USD 국채 선물은 TENOR별 근/월월물 간 FND 가 상이해서 별도 로직 필요
        if ccy == 'USD':
            for i, rows in df.iterrows():

                if rows["NOTICE"] == -1:
                    tenor = rows['TENOR']
                    index_id = df.loc[(df["TENOR"] == tenor) & (df["NOTICE"] == 1)].index[0]

                    df.loc[i] = df.loc[index_id]
                    df = df.drop(index=[index_id])

        df = df.reset_index()

        # Notice 여부 기준으로 Sorting 변경
        df = df.sort_values(by=['NOTICE', 'index'], ascending=[False, True]).drop(columns=['index', 'NOTICE'])
        df = df.reset_index(drop=True)

        df['FND'] = df['FND'].apply(lambda x: x[4:6] + "/" + x[6:8])
        df['LDD'] = df['LDD'].apply(lambda x: x[4:6] + "/" + x[6:8])

        df = cls_table.drop_low_volume(df, ccy)
        df = df.drop(columns=['CONTRACT_TYPE'])

        # 엑셀 Insert
        if ccy in ["FRA", "ITA", "GBR", "JPY"]:

            # Table 초기화
            loc_table_0 = self.dict_cell_map[ccy]["TABLE"][0]
            loc_table_1 = self.dict_cell_map[ccy]["TABLE"][1]

            rows, cols = 1, len(df.columns)
            ws.range(loc_table_0).value = np.empty((rows, cols), dtype=object)

            df.loc[0].values[0] = ccy if ccy != 'JPY' else 'JPN'
            ws.range(loc_table_0).value = df.loc[0].values

            rows, cols = 1, len(df.columns)
            ws.range(loc_table_1).value = np.empty((rows, cols), dtype=object)

            df.loc[1].values[0] = '' if df.loc[1].values[1] == '' else ccy
            ws.range(loc_table_1).value = df.loc[1].values

        else:

            # Table 초기화
            loc_table = self.dict_cell_map[ccy]["TABLE"]
            rows, cols = df.shape
            ws.range(loc_table).value = np.empty((rows, cols), dtype=object)

            ws.range(loc_table).value = df.values

    def run(self):

        wb = xw.Book(self.file_path)
        ws = wb.sheets['TSY FUT']
        ws.range('AD2').value = pd.to_datetime(self.close_date).strftime('%Y-%m-%d')

        # Table 1 : 한국 국채 선물
        cls_table = KrwTsyFutTable(self.close_date)
        self.insert_table_krw(cls_table, ws)

        # Table 2 : 해외 국채 선물
        cls_table = EtcTsyFutTable(self.close_date)

        self.insert_table(cls_table, ws, "USD")
        self.insert_table(cls_table, ws, "DEU")
        self.insert_table(cls_table, ws, "FRA")
        self.insert_table(cls_table, ws, "ITA")
        self.insert_table(cls_table, ws, "GBR")
        self.insert_table(cls_table, ws, "JPY")
