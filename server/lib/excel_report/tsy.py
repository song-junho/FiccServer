import server
from server.lib.sub_module import easily_used
from server.lib.screen import BondData
from server.db.query_pkg.fic_numeric_pack import FicNumericPack
from abc import *
import pandas as pd

class Tsy(metaclass=ABCMeta):

    """
    국채 선물의 바스켓 채권
    """

    def __init__(self, bond_code, close_date, pay_date, ccy="KRW"):

        self.bond_code = bond_code

        self.close_date = close_date
        self.pay_date = pay_date  # 결제일

        # 환
        self.ccy = ccy

        # 이자 지급 주기
        if self.ccy in ["KRW", "USD", "ITA", "GBR", "JPY"]:
            self.freq = 2
        elif self.ccy in ["DEU", "CHE", "FRA"]:
            self.freq = 1
        else:
            self.freq = 2

        # 채권의 기본 정보
        self.ytm = None
        self.cpn_rate = None
        self.cpn = None

        self.issue_date = None
        self.mty_date = None

        # 채권 현금스케줄
        self.df_cpn_sch = None

        self.price = None

        # 선도 가격 및 조달 금리
        self.repo_rate = None
        self.fwd_price = None
        self.fwd_rate = None

    def get_cpn_schedule(self):

        if self.ccy == "KRW":
            bond_type = "KRWTSY_FUT"
        else:
            bond_type = self.ccy + "TSY"

        if self.issue_date is None:

            # 발행일자가 없는경우 적당히 넣어도 무방하다(보통 만기일 기준으로 스케줄링)
            date_cls = easily_used.get_date_cls("KRW", self.ccy)
            issue_date = date_cls.month_add(pd.to_datetime(self.close_date), -3*12, conv=1).strftime('%Y%m%d')

        else:
            issue_date = self.issue_date

        df_cpn_sch = easily_used.gen_bond_cpn_schedule(issue_date, self.mty_date, self.ccy, self.cpn_rate,
                                                       bond_type=bond_type)

        return df_cpn_sch

    def get_repo_rate(self, mty_len, is_krw=True):
        """
        1일물 콜금리, 91일 CD금리, 1년 통안증권을 바탕으로 선형보간한 조달금리 반환
        """

        if is_krw:

            query = f'''
            select * from mmkt_rate
            where 1=1
            and tdate = '{self.close_date}'
            and rate_id in ('KRWCALLON', 'KRWCD3M', 'MSB1Y')
            '''
            df_repo_rate = pd.read_sql(query, server.conn)

            df_repo_rate.loc[df_repo_rate['RATE_ID'] == 'KRWCALLON', 'CVG'] = 1
            df_repo_rate.loc[df_repo_rate['RATE_ID'] == 'KRWCD3M', 'CVG'] = 91
            df_repo_rate.loc[df_repo_rate['RATE_ID'] == 'MSB1Y', 'CVG'] = 365

            x_list = df_repo_rate['CVG'].to_list()
            y_list = df_repo_rate['MID'].to_list()

            val = easily_used.interp_extrap(x_list, y_list, mty_len)
        else:

            map_curve = {
                "USD": "USD_SWAP_SOFR"
                , "DEU": "EUR_SWAP_ESTR"
                , "CHE": "EUR_SWAP_ESTR"
                , "FRA": "EUR_SWAP_ESTR"
                , "ITA": "EUR_SWAP_ESTR"
                , "GBR": "GBP_SWAP_SONIA"
                , "JPY": "JPY_SWAP_TONA"
            }

            curve_id = map_curve[self.ccy]

            cls_curve = server.api.curves.get_curve(curve_id, self.close_date)
            val = cls_curve.get_flt_rate(self.close_date, self.pay_date)

        return val

    def bootstrap(self, price, ytm, cpn_rate, mty_date, t_date):

        # 1. 뉴턴법을 통한 추출
        max_iter = 100
        for i in range(max_iter):

            pv = self.calc_bond_price(ytm, cpn_rate, mty_date, t_date, freq=self.freq) - price
            if abs(pv) < 0.1 ** 10:
                break
            else:
                pv_0 = self.calc_bond_price(ytm - 0.0001, cpn_rate, mty_date, t_date, freq=self.freq) - price
                pv_diff = (pv - pv_0) / 0.0001
                ytm = ytm - (pv / pv_diff)

        return ytm

    def calc_bond_price(self, ytm, cpn_rate, mty_date, t_date, freq=2, dcb=2):

        """
        개별 국채의 가격 반환
        """

        cpn = cpn_rate * 100

        df_cpn_sch = self.df_cpn_sch

        n = len(df_cpn_sch[df_cpn_sch['pay_date'] >= t_date])

        # 직전 이자지급일 추출, 없다면 발행일자
        if len(df_cpn_sch[df_cpn_sch['pay_date'] <= t_date]['pay_date']) == 0:
            last_pay_date = df_cpn_sch.loc[0, 'start_date']
        else:
            last_pay_date = df_cpn_sch[df_cpn_sch['pay_date'] <= t_date]['pay_date'].values[-1]

        next_pay_date = df_cpn_sch[df_cpn_sch['pay_date'] >= t_date]['pay_date'].values[0]

        last_pay_date = pd.to_datetime(last_pay_date)
        next_pay_date = pd.to_datetime(next_pay_date)

        pv_cpn = sum([cpn / freq / (1 + ytm / freq) ** i for i in range(0, n)])
        pv_notional = 100 / (1 + ytm / freq) ** (n - 1)

        # 잔여 할인율
        if self.ccy == "KRW":
            t = (next_pay_date - last_pay_date).days
            d = (next_pay_date - pd.to_datetime(t_date)).days

            dcf_residual = 1 / (1 + ytm / freq * d / t)
        else:
            last_cvg = FicNumericPack().getcvg(pd.to_datetime(t_date)
                                               , pd.to_datetime(next_pay_date)
                                               , dcb=dcb)

            dcf_residual = 1 / (1 + ytm / freq) ** (freq * last_cvg)

        val = (pv_cpn + pv_notional) * dcf_residual

        return val

class KrwTsy(Tsy):
    """
    국채 선물의 바스켓 채권
    """

    def __init__(self, bond_code, close_date, pay_date, day_add=0, ytm_add=0.0000, repo_add=0.0000):

        super().__init__(bond_code, close_date, pay_date)

        self.ccy = "KRW"
        self.bond_name = self.get_bond_name(bond_code)

        self.carry_date = easily_used.get_date_cls("KRW").day_add(pd.to_datetime(close_date), day_add, 1).strftime('%Y%m%d')

        self.days_to_pay = (pd.to_datetime(pay_date) - pd.to_datetime(self.carry_date)).days  # 결제일까지의 일수

        cls_bond_data = BondData(bond_code, self.close_date)

        # 채권의 기본 정보
        self.ytm = cls_bond_data.get_ytm_rate(self.close_date) + ytm_add
        self.cpn_rate = cls_bond_data.get_value('cpn_rate') / 100
        self.cpn = self.cpn_rate * 100

        self.issue_date = cls_bond_data.get_value('issue_date')
        self.mty_date = cls_bond_data.get_value('mty_date')

        self.df_cpn_sch = self.get_cpn_schedule()

        self.price = self.calc_bond_price(self.ytm, self.cpn_rate, self.mty_date, self.carry_date, freq=self.freq)

        # 선도 가격 및 조달 금리
        self.repo_rate = self.get_repo_rate(self.days_to_pay) + repo_add
        self.fwd_price = self.calc_fwd_price(self.price, self.repo_rate)
        self.fwd_rate = self.bootstrap(self.fwd_price, self.ytm, self.cpn_rate, self.mty_date, self.pay_date)

    def get_bond_name(self, bond_code):

        query = f'''
        SELECT * FROM FIC_BOND_INFO
        WHERE 1=1
        AND BOND_CODE = '{bond_code}'
        '''
        df = pd.read_sql(query, server.conn)
        val = df['BOND_NAME'].values[0]

        return val

    @staticmethod
    def get_pv_residual_cpn(day_len, cpn, repo_rate):
        """
        결제일 이전 이자 지급이 있는 경우 해당 이자금액 현재가치
        :param day_len:
        :param cpn:
        :param repo_rate:
        :return:
        """

        pv_cpn = (cpn / 2) / (1 + repo_rate * day_len / 365)

        return pv_cpn

    def calc_fwd_price(self, price, repo_rate):

        """
        개별 국채 선도 가격
        """

        df_cpn_sch = easily_used.gen_bond_cpn_schedule(self.issue_date, self.mty_date, 'KRW', self.cpn_rate)

        next_pay_date = df_cpn_sch[df_cpn_sch['pay_date'] >= self.close_date]['pay_date'].values[0]
        next_pay_date = pd.to_datetime(next_pay_date)

        # 이자락일이 결제일 내에 있는 경우, 이자락일까지의 기간을 산출한다.
        if next_pay_date <= pd.to_datetime(self.pay_date):
            d = (next_pay_date - pd.to_datetime(self.close_date)).days
            pv_residual_cpn = self.get_pv_residual_cpn(d, self.cpn, repo_rate)
        else:
            pv_residual_cpn = 0

        # 선도 가격 산출식
        future_price = (price - pv_residual_cpn) * (1 + repo_rate * self.days_to_pay / 365)

        return future_price

class EtcTsy(Tsy):

    """
    원화 국채 이외 국채
    """

    def __init__(self, ccy, ticker, contract_type, close_date, pay_date, day_add=0, ytm_add=0.0000, repo_add=0.0000):

        super().__init__(ticker, close_date, pay_date, ccy=ccy)

        # 근/월 월물 구분
        self.contract_type = contract_type

        self.carry_date = easily_used.get_date_cls("KRW").day_add(pd.to_datetime(close_date), day_add, 1).strftime(
            '%Y%m%d')

        self.days_to_pay = (pd.to_datetime(pay_date) - pd.to_datetime(self.carry_date)).days  # 결제일까지의 일수

        # Ticker(국채) 정보
        query = f'''
        select * from FIC_TSY_FUTURE_CTD_DATA
        where 1=1
        and tdate = '{close_date}'
        and ctd_ticker = '{self.bond_code}'
        '''
        self.df_ctd_info = pd.read_sql(query, server.conn).loc[[0]]

        # 채권의 기본 정보
        self.ytm = self.df_ctd_info["CTD_YTM"].values[0] / 100 + ytm_add
        self.cpn_rate = self.df_ctd_info["CTD_CPN"].values[0] / 100
        self.cpn = self.df_ctd_info["CTD_CPN"].values[0]

        self.issue_date = None
        self.mty_date = self.df_ctd_info["CTD_MTY_DATE"].values[0]

        self.df_cpn_sch = self.get_cpn_schedule()

        # 채권의 메타정보로 Prcie 연산
        self.price = self.calc_bond_price(self.ytm, self.cpn_rate, self.mty_date, self.carry_date, freq=self.freq, dcb=2)

        # 마켓 Dirty Price
        self.price_clean = self.df_ctd_info["CTD_PRICE"].values[0]
        self.price_dirty = self.df_ctd_info["CTD_PRICE_DIRTY"].values[0]

        # 조달 금리
        self.repo_rate = self.get_repo_rate(self.days_to_pay, is_krw=False) + repo_add

    def acc_value(self):
        """
        Accrued Interest 값
        :return:
        """

        ctd_ldd = self.pay_date
        df_cpn_sch = self.df_cpn_sch
        cpn = self.cpn

        # 마지막 이자 지급일
        last_pay_date = max(df_cpn_sch.loc[df_cpn_sch['pay_date'] < ctd_ldd, 'pay_date']).strftime('%Y%m%d')

        # 경과 이자 기간
        acc_cvg = FicNumericPack().getcvg(pd.to_datetime(last_pay_date), pd.to_datetime(ctd_ldd), 2)

        # (cpn / freq) * (acc_cvg / freq)
        acc_value = cpn * acc_cvg

        return acc_value

