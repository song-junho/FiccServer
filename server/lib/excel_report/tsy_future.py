import server
from server.lib.sub_module import easily_used
from server.lib.excel_report import *
from abc import *
import pandas as pd
import numpy as np

class TsyFutures(metaclass=ABCMeta):

    def __init__(self, close_date, tenor, near_far='NEAR', ccy="KRW", ultra=''):

        self.close_date = close_date

        self.near_far = near_far

        self.ccy = ccy

        # 근월물, 월월물 결제일자
        self.pay_date = None

        # 선물 가상 만기 일자
        self.mty_date = easily_used.get_date_cls(self.ccy).tenor_add(pd.to_datetime(self.close_date), str(tenor) + "Y", 0).strftime('%Y%m%d')

        self.future_code = f'{self.ccy}TRF{ultra}{tenor}Y'

        # REPO 금리
        self.repo_rate = None

        # Underlying Ticker
        self.uly_ticker = self.get_uly_ticker()

    def get_uly_ticker(self):

        query = f'''
        select * from FIC_TSY_FUTURE_INFO
        where 1=1
        and trf_id = '{self.future_code}'
        and contract_type = '{self.near_far}'
        '''
        df = pd.read_sql(query, server.conn)
        val = df['ULY_TICKER'].values[0]

        return val

    def get_fwd_swap_rate(self):

        ccy = self.ccy

        if ccy == "KRW":
            curve_id = "KRW_SWAP_CD3M"
        elif ccy == "USD":
            curve_id = "USD_SWAP_SOFR"
        elif ccy in ["DEU", "CHE", "FRA", "ITA"]:
            curve_id = "EUR_SWAP_ESTR"
        elif ccy == "GBR":
            curve_id = "GBP_SWAP_SONIA"
        elif ccy == "JPY":
            curve_id = "JPY_SWAP_TONA"
        else:
            curve_id = "KRW_SWAP_CD3M"

        cls_curve = server.api.curves.get_curve(curve_id, self.close_date)
        fwd_rate = cls_curve.get_par_swap(self.pay_date, self.mty_date, freq=3)

        return fwd_rate

    def __get_future_iscd(self):

        query = f'''
        select * from fic_bond_info
        where 1=1
        and mty_date ='{self.pay_date}'
        and bond_sector = '{self.future_code}'
        '''
        df = pd.read_sql(query, server.conn)
        val = df['BOND_CODE'].values[0]

        return val

    def get_market_price(self):
        """
        국채 선물 시장 가격
        :return:
        """

        query = f'''
        select * from FIC_TSY_FUTURE_MKT_DATA
        where 1=1
        and tdate ='{self.close_date}'
        and trf_id = '{self.future_code}'
        and contract_type = '{self.near_far.upper()}'
        '''

        df = pd.read_sql(query, server.conn)

        # 월월물이 없다면 근월물 가격으로 대체
        if len(df) == 0:

            near_far = "FAR" if self.near_far == "NEAR" else "NEAR"

            query = f'''
            select * from FIC_TSY_FUTURE_MKT_DATA
            where 1=1
            and tdate ='{self.close_date}'
            and trf_id = '{self.future_code}'
            and contract_type = '{near_far}'
            '''
            df = pd.read_sql(query, server.conn)

        val = df['PRICE'].values[0]

        return val

class KrwTsyFutures:

    def __init__(self, close_date, tenor, near_far='NEAR', day_add=0, ytm_add=0.0000, delta_index=-1):

        self.close_date = close_date

        self.near_far = near_far

        self.future_code = f'KRWTRF{tenor}Y'

        # 근월물, 월월물 결제일자
        self.pay_date = self.__get_near_far_date(near_far=near_far)

        # 선물 가상 만기 일자
        self.mty_date = easily_used.get_date_cls('KRW').tenor_add(pd.to_datetime(self.pay_date), str(tenor) + "Y", 0).strftime('%Y%m%d')

        self.iscd = self.__get_future_iscd()  # 선물 iscd(=rate_id)

        # 선물의 바스켓 채권
        df_basket = easily_used.get_futures_basekts(self.close_date)
        near_date = df_basket['MTY_DATE'].min()

        list_basket_code = df_basket.loc[(df_basket['MTY_DATE'] == self.pay_date) & (df_basket['BOND_SECTOR'] == self.future_code), 'BOND_CODE'].to_list()

        # 30년 국채 선물의 경우 월월물 정보가 늦게 들어오는 이슈가 있다. 근월물 만기로 대체해준다.
        if len(list_basket_code) == 0:
            list_basket_code = df_basket.loc[(df_basket['MTY_DATE'] == near_date) & (
                        df_basket['BOND_SECTOR'] == self.future_code), 'BOND_CODE'].to_list()

        # 바스켓 채권 정보
        self.basket_tsy = list()
        for i, bond_code in enumerate(list_basket_code):

            # Delta 적용 바스켓 채권
            if delta_index == 999:
                cls_tsy = KrwTsy(bond_code, close_date, self.pay_date, day_add=day_add, ytm_add=ytm_add, repo_add=ytm_add)
            elif delta_index == i:
                cls_tsy = KrwTsy(bond_code, close_date, self.pay_date, day_add=day_add, ytm_add=ytm_add)
            else:
                cls_tsy = KrwTsy(bond_code, close_date, self.pay_date, day_add=day_add)

            self.basket_tsy.append(cls_tsy)

        # REPO 금리
        self.repo_rate = self.basket_tsy[0].repo_rate

        # 평균 선도 금리 및 이론가
        self.avg_fwd_rate = self.get_avg_fwd_rate()
        self.fut_fair_price = self.get_future_price(self.avg_fwd_rate, tenor)

        # 시장가격 및 시장금리
        self.fut_mkt_price = self.__get_market_price()
        self.fut_mkt_rate = self.bootstrap(self.fut_mkt_price, self.avg_fwd_rate, tenor)

        # basis
        self.basis = self.fut_mkt_price - self.fut_fair_price
        self.basis_bp = self.__get_net_basis_bp()

        # IRS CURVE
        self.fwd_swap_rate = self.get_fwd_swap_rate()

        # SWAP Spread
        self.swap_spread = self.fut_mkt_rate - self.fwd_swap_rate

        # Underlying Ticker
        self.uly_ticker = self.get_uly_ticker()

    def get_uly_ticker(self):

        query = f'''
        select * from FIC_TSY_FUTURE_INFO
        where 1=1
        and trf_id = '{self.future_code}'
        and contract_type = '{self.near_far}'
        '''
        df = pd.read_sql(query, server.conn)
        val = df['ULY_TICKER'].values[0]

        return val

    def get_fwd_swap_rate(self):

        cls_curve = server.api.curves.get_curve("KRW_SWAP_CD3M", self.close_date)
        fwd_rate = cls_curve.get_par_swap(self.pay_date, self.mty_date, freq=3)

        return fwd_rate

    def __get_near_far_date(self, near_far='NEAR'):

        query = f'''
        select mty_date from FIC_BOND_INFO I
        where 1=1
        and asset_type = 4
        and mty_date > '{self.close_date}'
        and issue_date <= '{self.close_date}'
        and bond_sector = '{self.future_code}'
        '''
        df = pd.read_sql(query, server.conn)

        if near_far == 'NEAR':
            val = min(df['MTY_DATE'])
        elif near_far == 'FAR':
            val = max(df['MTY_DATE'])
        else:
            raise

        return val

    def __get_future_iscd(self):

        query = f'''
        select * from fic_bond_info
        where 1=1
        and mty_date ='{self.pay_date}'
        and bond_sector = '{self.future_code}'
        '''
        df = pd.read_sql(query, server.conn)
        val = df['BOND_CODE'].values[0]

        return val

    def __get_market_price(self):
        """
        국채 선물 시장 가격
        :return:
        """

        query = f'''
        select * from fic_bond_info
        where 1=1
        and bond_sector = '{self.future_code}'
        and mty_date >= '{self.close_date}'
        '''
        df_info = pd.read_sql(query, server.conn)

        if self.near_far.upper() == "NEAR":
            df_info = df_info.sort_values("MTY_DATE").iloc[[0]]
            bond_code = df_info['BOND_CODE'].values[0]
        else:
            df_info = df_info.sort_values("MTY_DATE").iloc[[-1]]
            bond_code = df_info['BOND_CODE'].values[0]

        query = f'''
        select * from if_bond_data
        where 1=1
        and tdate = '{self.close_date}'
        and code = '{bond_code}'
        '''
        df = pd.read_sql(query, server.conn)

        if len(df) > 0:
            val = df["DIRTYPRICE"].values[0]

        else:

            query = f'''
            select * from FIC_TSY_FUTURE_MKT_DATA
            where 1=1
            and tdate ='{self.close_date}'
            and trf_id = '{self.future_code}'
            and contract_type = '{self.near_far.upper()}'
            '''

            df = pd.read_sql(query, server.conn)

            # 월월물이 없다면 근월물 가격으로 대체
            if len(df) == 0:

                near_far = "FAR" if self.near_far == "NEAR" else "NEAR"

                query = f'''
                select * from FIC_TSY_FUTURE_MKT_DATA
                where 1=1
                and tdate ='{self.close_date}'
                and trf_id = '{self.future_code}'
                and contract_type = '{near_far}'
                '''
                df = pd.read_sql(query, server.conn)

            val = df['PRICE'].values[0]

        return val

    def __get_net_basis_bp(self):
        """
        국채 선물 Net Basis
        :return:
        """

        val = self.basis / self.fut_fair_price / FicNumericPack().getcvg(pd.to_datetime(self.close_date), pd.to_datetime(self.pay_date), 1)
        val *= -10000

        return val

    def get_avg_fwd_rate(self):
        """
        평균 선도 금리
        :return:
        """

        q_ = list()
        for cls_tsy in self.basket_tsy:
            q_.append(cls_tsy.fwd_rate)

        # val = round(np.mean(q_), 5)
        val = np.mean(q_)  # Convention 은 소수점 넷째자리 반올림이지만, 원데이터로 사용한다.

        return val

    def get_future_price(self, ytm, n):

        n = 2 * n
        cpn = 5

        pv_cpn = sum([cpn / 2 / (1 + ytm / 2) ** i for i in range(1, n + 1)])
        pv_notional = 100 / (1 + ytm / 2) ** (n)

        val = (pv_cpn + pv_notional)

        return val

    def bootstrap(self, price, ytm, n):
        """
        선물 시장가격 => 선물 시장금리
        """

        # 1. 뉴턴법을 통한 추출
        max_iter = 100
        for i in range(max_iter):

            pv = self.get_future_price(ytm, n) - price
            if abs(pv) < 0.1 ** 10:
                break
            else:
                pv_0 = self.get_future_price(ytm - 0.0001, n) - price
                pv_diff = (pv - pv_0) / 0.0001
                ytm = ytm - (pv / pv_diff)

        return ytm

class EtcTsyFutures(TsyFutures):

    def __init__(self, close_date, tenor, near_far='NEAR', day_add=0, ytm_add=0.0000, ccy="USD", ultra=''):

        super().__init__(close_date, tenor, near_far=near_far, ccy=ccy, ultra=ultra)

        self.close_date = close_date

        self.near_far = near_far

        self.ccy = ccy

        self.future_code = f'{self.ccy}TRF{ultra}{tenor}Y'

        # CTD Ticker
        self.ctd_ticker = self.__get_ctd_ticker()

        # CTD LDD(Last Delivery Date)
        self.ctd_fnd = self.__get_ctd_fnd()
        self.ctd_ldd = self.__get_ctd_ldd()
        self.pay_date = self.ctd_ldd

        # CTD TSY CLASS
        self.cls_tsy = EtcTsy(self.ccy, self.ctd_ticker, self.near_far, self.close_date, self.ctd_ldd
                              , day_add=day_add
                              , ytm_add=ytm_add
                              , repo_add=ytm_add)

        # 선물 가상 만기 일자
        self.mty_date = self.cls_tsy.mty_date

        # Conversion Factor
        self.ctd_cf = self.cls_tsy.df_ctd_info['CTD_CF'].values[0]

        # REPO 금리
        self.repo_rate = self.get_fwd_swap_rate()

        # 시장가격 및 시장금리
        self.fut_mkt_price = self.get_market_price()

        # 시장가격(선물) -> Conversion -> Dirty
        self.fut_dirty_price = self.__get_dirty_price()

        # Implied YTM(국채 가격 Formula 로 bootstrap)
        self.fut_mkt_rate = self.cls_tsy.bootstrap(self.fut_dirty_price, self.cls_tsy.ytm, self.cls_tsy.cpn_rate, self.mty_date, self.ctd_ldd)

        # IRS CURVE
        self.fwd_swap_rate = self.get_fwd_swap_rate()

        # SWAP Spread
        self.swap_spread = self.fut_mkt_rate - self.fwd_swap_rate

        # Delta 연산을 위한 Price
        self.std_price = self.create_price_by_ctd()

        # Net Basis
        self.net_basis = self.__get_net_basis()  # 원화 국채 선물과 BASIS 기준이 반대

        # Net Basis(BP)
        self.net_basis_bp = self.__get_net_basis_bp()

    def create_price_by_ctd(self):
        """
        CTD 채권으로 Price 생성
        :return:
        """

        # Dirty Price / CTD 채권 Price (연산을 통해 산출된 가격) <- 이게 있어야 DELTA 산출 가능
        ctd_price = self.cls_tsy.price

        # 경과 이자
        acc_value = self.cls_tsy.acc_value()

        # Clean Price
        clean_price = ctd_price - acc_value

        # Clean Price로 변환
        future_price = clean_price / self.ctd_cf

        return future_price

    def __get_dirty_price(self):

        price_clean = self.fut_mkt_price * self.ctd_cf

        # 경과 이자
        acc_value = self.cls_tsy.acc_value()

        # Dirty Price
        price_dirty = acc_value + price_clean

        return price_dirty

    def __get_ctd_data(self):

        """
        CTD 정보 반환
            간혹 월월물 CTD 정보가 누락되는 경우가 발생하는데, 이 경우 근월물 CTD 채권 정보로 대체
        :return:
        """

        query = f'''
        select * from FIC_TSY_FUTURE_CTD_DATA
        where 1=1
        and tdate = '{self.close_date}'
        and trf_id = '{self.future_code}'
        and contract_type = '{self.near_far}'
        '''
        df = pd.read_sql(query, server.conn)

        # # 월월물이 없다면 근월물 가격으로 대체
        # if len(df) == 0:
        #     near_far = "FAR" if self.near_far == "NEAR" else "NEAR"
        #
        #     query = f'''
        #                     select * from FIC_TSY_FUTURE_CTD_DATA
        #                     where 1=1
        #                     and tdate ='{self.close_date}'
        #                     and trf_id = '{self.future_code}'
        #                     and contract_type = '{near_far}'
        #                     '''
        #     df = pd.read_sql(query, server.conn)

        return df

    def __get_ctd_ticker(self):
        """
        국채 선물 CTD 채권 정보 호출
        :return:
        """

        df = self.__get_ctd_data()
        val = df['CTD_TICKER'].values[0]

        return val

    def __get_ctd_ldd(self):
        """
        국채 선물 CTD LDD(Last Delivery Date)
        :return:
        """

        df = self.__get_ctd_data()
        val = df['LDD'].values[0]

        return val

    def __get_ctd_fnd(self):
        """
        국채 선물 CTD FND(Final Notice Date)
        :return:
        """

        df = self.__get_ctd_data()
        val = df['FND'].values[0]

        return val

    def __get_net_basis(self):
        """
        국채 선물 Net Basis
        :return:
        """

        df = self.__get_ctd_data()
        val = df['CTD_NET_BASIS'].values[0] * (-1)  # 원화 국채 선물과 BASIS 기준이 반대

        return val

    def __get_net_basis_bp(self):
        """
        국채 선물 Net Basis
        :return:
        """

        val = self.net_basis / self.cls_tsy.price_dirty / FicNumericPack().getcvg(pd.to_datetime(self.close_date), pd.to_datetime(self.ctd_ldd), 2)
        val *= -10000

        return val
