import xlwings as xw
import pandas as pd

from server.lib.screen import BondData
from server.lib.sub_module import easily_used

from pandas.tseries.offsets import BDay
from datetime import datetime

class KpTradeReport:

    def __init__(self, payload):

        query = f'''
                SELECT * from mmkt_bl_bond_info
                '''
        self.df_bl_bond_info = easily_used.request_query(query)
        self.df_bl_bond_info['cusip'] = self.df_bl_bond_info['cusip'].fillna('')

        date_cls = easily_used.get_date_cls("KRW")

        t_date = payload['close_date']

        if t_date is None:
            self.today_date = datetime.today().strftime('%Y%m%d')
        else:
            self.today_date = t_date

        self.close_date = date_cls.day_add(pd.to_datetime(self.today_date), -2, 1).strftime('%Y%m%d')
        self.ex_date = (pd.to_datetime(self.close_date) - BDay(1)).strftime('%Y%m%d')

        # 1. KP_TRACE 정보 호출
        df = pd.DataFrame(payload['data'])

        df['mty_date'] = df['Maturity'].apply(lambda x: pd.to_datetime(x).strftime('%Y%m%d'))

        df['custom_order'] = (df['Ticker'] == 'HYNMTR').astype(int)

        df_trade_data = df.sort_values(by=['custom_order', 'mty_date']
                                       , ascending=[True, True]).reset_index(drop=True)

        self.df_trade_data = df_trade_data[['real_cusip', 'Ticker', 'Cpn', 'Maturity', 'Yield', 'Spr', 'Sz(M)']]

    def get_trade_txt(self, cusip, raw):

        def normalize(trade_txt=''):

            trade_txt += ticker.ljust(10) + ' '

            trade_txt += str(cpn) + ' '

            trade_txt += str(mmyy) + ' '

            trade_txt += ("(" + str(bm_spread_0) + "/" + str(bm_spread_1) + ")").ljust(12) + ' '

            trade_txt += "@" + str(bb_spread).ljust(4) + " "

            trade_txt += "(" + str(trade_size) + "mio)"

            return trade_txt

        df_bl_bond_info = self.df_bl_bond_info

        try:
            bl_bond_info = df_bl_bond_info[df_bl_bond_info['cusip'].str.contains(cusip)]

            bond_code = bl_bond_info['bond_code'].values[0]

            bm_spread_0 = round(BondData(bond_code, self.close_date, 'buy').get_value('kp_bm_sprd'))
            bm_spread_1 = round(BondData(bond_code, self.ex_date, 'buy').get_value('kp_bm_sprd'))

        except:

            # cusid가 등록되지 않은 경우, 동일 성격 채권 조회
            ticker = raw['Ticker']
            cpn_type = 'FLOATING' if raw['Yield'] == 'N.A.' else 'FIXED'
            mty_date = pd.to_datetime(raw['Maturity']).strftime('%Y%m%d')

            bl_bond_info = df_bl_bond_info[(df_bl_bond_info['name'].str.contains(ticker)) &
                                           (df_bl_bond_info['cpn_type'] == cpn_type) &
                                           (df_bl_bond_info['mty_date'] == mty_date) &
                                           (~df_bl_bond_info['cusip'].str.contains(cusip))]

            bond_code = bl_bond_info['bond_code'].values[0]

            bm_spread_0 = round(BondData(bond_code, self.close_date, 'buy').get_value('kp_bm_sprd'))
            bm_spread_1 = round(BondData(bond_code, self.ex_date, 'buy').get_value('kp_bm_sprd'))

        ticker = bl_bond_info['name'].values[0].split(' ')[0]

        if bl_bond_info['cpn_type'].values[0] == 'FIXED':
            cpn = round(bl_bond_info['cpn'].values[0], 3)
            cpn = f"{cpn:.3f}"
        else:
            cpn = 'Float'

        mty_date = bl_bond_info['mty_date'].values[0]
        mmyy = mty_date[4:6] + "/" + mty_date[2:4]

        bb_spread = round(raw['Spr'])

        trade_size = round(int(raw['Sz(M)'].split('*')[0]) / 1000 if type(raw['Sz(M)']) == str else raw['Sz(M)'] / 1000, 1)

        trade_txt = normalize('')

        return trade_txt

    def create_bond_name(self, cusip):
        """
        채권의 정보가 DB에 없는 경우, bond_name으로 조회하기 위한 용도
        """

        def gcd(a, b):

            while b:
                a, b = b, a % b
            return a

        df_bl_bond_info = self.df_bl_bond_info

        bl_bond_info = df_bl_bond_info[df_bl_bond_info['cusip'].str.contains(cusip)]

        mty_date = bl_bond_info['mty_date'].values[0]
        mmddyy = mty_date[4:6] + "/" + mty_date[6:8] + "/" + mty_date[2:4]

        ticker = bl_bond_info['name'].values[0].split(' ')[0]

        if bl_bond_info['cpn_type'].values[0] == 'FIXED':
            cpn = round(bl_bond_info['cpn'].values[0], 3)
            cpn = f"{cpn:.3f}"

            cpn = float(cpn)
            cpn_s = str(cpn)

            int_part = cpn_s.split('.')[0]
            dcimal_part = cpn_s.split('.')[1]

            numerator = float(cpn) - int(int_part)

            denominator = 10 ** len(dcimal_part)
            numerator = int(float(numerator) * denominator)

            common = gcd(numerator, denominator)

            numerator //= common
            denominator //= common

            fraction = str(numerator) + "/" + str(denominator)

            return ticker + ' ' + int_part + ' ' + fraction + ' ' + mmddyy

        else:
            cpn = 'Float'

            return ticker + ' ' + cpn + ' ' + mmddyy

    def get_kp_trade_txt(self):

        result = ''

        for i, raw in self.df_trade_data.iterrows():

            try:

                cusip = raw['real_cusip'].split('@')[0][:-1]

                trade_txt = self.get_trade_txt(cusip, raw)

                print(str(i).ljust(2), trade_txt)

                result += trade_txt + '\n'
            except:
                print(cusip)

        return result
