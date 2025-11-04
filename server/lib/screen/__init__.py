from server.lib.sub_module import easily_used, BmCurve
from functools import reduce
import pandas as pd
from server.lib.curve import IrsCurve
from datetime import datetime
import numpy as np
from server.db.ficc_sql import read_sql
from server.lib.sub_module import infomax_ytm_m3
from server.db.query_pkg.fic_numeric_pack import FicNumericPack
import server
from server.lib import pricing
import math

class Screener:

    def __init__(self, close_date):

        self.df_bond_info = easily_used.get_bond_info_sub(close_date)
        self.df_curve_bond_sector = easily_used.get_curve_bond_sector()
        self.df_bond_book = easily_used.get_bond_book(close_date)

        # 증권채
        self.df_bond_security = easily_used.get_fisis_cmp_info()

    def get_screened_bond(self, field_nm, field_val):

        df_bond_info = self.df_bond_info
        df_curve_bond_sector = self.df_curve_bond_sector

        if field_nm == 'my_bond':
            return self.df_bond_book['bond_code'].to_list()

        if field_nm == 'bond_sector':

            if field_val == 'SEC':

                # 이름으로 매핑하는거라 추후 에러 가능성 있음!!
                list_cmp_nm = self.df_bond_security.loc[self.df_bond_security['fisis_sector_cd']=='F', 'cmp_nm'].to_list()
                list_bond_code = df_bond_info.loc[
                    df_bond_info['issuer_name'].isin(list_cmp_nm), 'bond_code'].to_list()

            else:
                list_sector_id = df_curve_bond_sector.loc[
                    df_curve_bond_sector['inner_bond_sector'] == field_val, 'curve_id_kbp'].to_list()

                list_bond_code = df_bond_info.loc[
                    df_bond_info['bond_sector'].isin(list_sector_id), 'bond_code'].to_list()

            return list_bond_code

        if field_val is None:
            list_bond_code = df_bond_info.loc[df_bond_info[field_nm].isna(), 'bond_code'].to_list()
        elif str(field_val)[0] == '!':
            list_bond_code = df_bond_info.loc[df_bond_info[field_nm] != field_val[1:], 'bond_code'].to_list()
        else:
            list_bond_code = df_bond_info.loc[df_bond_info[field_nm] == field_val, 'bond_code'].to_list()

        return list_bond_code

    def set_screeend_keys(self, dict_of_list_screened, field_nm, field_val):
        if field_nm not in list(dict_of_list_screened.keys()):
            dict_of_list_screened[field_nm] = dict()

        dict_of_list_screened[field_nm][field_val] = self.get_screened_bond(field_nm, field_val)

    def get_combined_list(self, bond_type: dict):
        """
        조건에 맞는 종목 리스트 반환

        :param bond_type: screening 필터 조건 ex) 'filter_type': {'my_bond':[True]
                                                                , 'bond_ccy':['KRW']
                                                                ,'asset_type':[1, 4]
                                                                ,'rate_id':['FIXED']
                                                                ,'issue_type':['010', '100']
                                                                ,'seniority':['1','2']
                                                                ,'term_opt_type':[None]
                                                                ,'abs_type':[None]
                                                                ,'bond_sector':['FIN']
        :return: [bond_code, bond_code, ...]
        """

        dict_of_list_screened = dict()
        q_ = list()

        # 1. 각 Field 조건에 해당되는 종목코드 필터링
        for field_nm, field_values in bond_type.items():

            for value in field_values:
                self.set_screeend_keys(dict_of_list_screened, field_nm, value)

        # 2. 각 종목코드 리스트 취합
        for field_nm, field_val in dict_of_list_screened.items():

            # 필드
            field_list = list()

            # 필든 내 값에 대해서는 'OR' 로 연산한다.
            for i, list_bond_code in field_val.items():
                field_list.extend(list_bond_code)

            # extend 후 set으로 중복을 처리한다.
            field_list = list(set(field_list))

            q_.append(field_list)

        res = list(reduce(lambda x, y: set(x).intersection(y), q_))

        return res


class BondData:

    def __init__(self, bond_code, close_date, buy_sell='buy'):

        self.close_date = close_date
        self.bond_code = bond_code
        self.date_cls = easily_used.get_date_cls("KRW")

        df_bond_info = easily_used.get_bond_info_sub(close_date)
        df_bond_book = easily_used.get_bond_book(close_date)

        # buy, sell 처럼 복수면...?
        if buy_sell == 'buy':
            self.df_bond_book = df_bond_book[(df_bond_book['bond_code'] == bond_code) & (df_bond_book['notional'] > 0)]
            if len(self.df_bond_book) == 0:
                fund_codes = []
            else:
                fund_codes = list(self.df_bond_book['fund_code'].values)
            self.df_bond_anal = easily_used.get_bond_anal(close_date, bond_code)
            self.df_bond_anal = self.df_bond_anal[self.df_bond_anal['fund_code'].isin(fund_codes)]

        elif buy_sell == 'sell':
            self.df_bond_book = df_bond_book[(df_bond_book['bond_code'] == bond_code) & (df_bond_book['notional'] < 0)]
            if len(self.df_bond_book) == 0:
                fund_codes = []
            else:
                fund_codes = list(self.df_bond_book['fund_code'].values)
            self.df_bond_anal = easily_used.get_bond_anal(close_date, bond_code)
            self.df_bond_anal = self.df_bond_anal[self.df_bond_anal['fund_code'].isin(fund_codes)]
        else:
            raise

        if len(self.df_bond_book) > 1:
            self.df_bond_book = self.df_bond_book.groupby('tdate').sum().reset_index()
            self.df_bond_book['bond_code'] = bond_code

        if len(self.df_bond_anal) > 1:
            delta = sum(self.df_bond_anal[self.df_bond_anal['analytics_type'] == 'DELTA']['analytics_val'])
            self.df_bond_anal.loc[self.df_bond_anal['analytics_type'] == 'DELTA', 'analytics_val'] = delta

        self.df_bond_info = df_bond_info[df_bond_info['bond_code'] == bond_code]
        # self.df_bond_anal = easily_used.get_bond_anal(close_date, bond_code)
        self.df_bond_price = easily_used.get_bond_price(close_date, bond_code)

        if len(self.df_bond_info) == 0:
            query = f'''
            SELECT * from mmkt_bl_bond_info
            '''
            df = easily_used.request_query(query)
            self.df_bond_info = df[df['bond_code'] == bond_code]
            self.df_bond_anal = self.df_bond_anal[self.df_bond_anal['opt_date'] == 'N'].reset_index(drop=True)
        else:
            # opt_date = 'N' 옵션 일자 산정 x
            if self.df_bond_info['equity_opt_type'].values[0] in ['10', '32']:
                pass
            else:
                self.df_bond_anal = self.df_bond_anal[self.df_bond_anal['opt_date'] == 'N'].reset_index(drop=True)

        # 민평3사 YTM(없는애들은 0)
        self.ytm_m3 = infomax_ytm_m3.get_bond_ytm_m3(close_date, bond_code)

        # 전환관련 정보
        self.df_conv_bond_info = easily_used.get_conv_bond_info()

    def get_swap_rate(self, t_date):

        cls_irs_curve = IrsCurve('KRW_SWAP_CD3M', t_date)
        mty_date = self.get_value('mty_date')

        val = cls_irs_curve.get_par_swap(cls_irs_curve.close_date, mty_date, 3)

        return val

    def get_ytm_rate(self, t_date):

        if t_date is None:
            t_date = self.close_date

        query = f"""
        SELECT *
        FROM MMKT_BL_BOND_YIELD
        WHERE TDATE = '{t_date}'
        AND BOND_CODE = '{self.bond_code}'
        """
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        if len(df) > 0:
            val = df['yield'].values[0]
            return val

        # 1. bond_anal에 t_date일자에 값이 있는 경우
        df = easily_used.get_bond_anal(t_date, self.bond_code, '=')

        if len(df) > 0:
            val = df.loc[df['analytics_type'] == 'YIELD', 'analytics_val'].values[0]
            return val

        # 2. bond_anal에 t_date일자에 값이 없는 경우, 이전 YTM 사용
        df = easily_used.get_bond_anal(t_date, self.bond_code, '>=')
        if len(df) > 0:
            val = df.loc[df['analytics_type'] == 'YIELD', 'analytics_val'].values[0]
            return val

        # 3. bond_anal에 값이 없는 경우, 블룸버그 데이터 사용
        query = f"""
        SELECT *
        FROM MMKT_BL_BOND_YIELD
        WHERE TDATE = '{t_date}'
        AND BOND_CODE = '{self.bond_code}'
        """
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        if len(df) > 0:
            val = df['yield'].values[0]
            return val

        # 4. IF_BOND_DATA 사용
        query = f"""
        SELECT *
        FROM if_bond_data
        WHERE tdate = '{t_date}'
        AND code = '{self.bond_code}'
        """
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        if len(df) > 0:
            val = np.mean(df['ytm'].values) / 100  # 2사 평균
            return val

    def get_cp_ytm_rate(self, t_date=None):

        """
        CP/STB 할인금리

        :param t_date:
        :return:
        """

        if t_date is None:
            t_date = self.close_date

        price = self.get_kap_price()
        mty_date = self.get_value('mty_date')

        mty_cvg = FicNumericPack().getcvg(t_date, mty_date, 2)

        val = (1 - price / 10000) / mty_cvg * 100
        val = round(val, 3)

        return val

    def get_sprd(self, base_type='SWAP', t_date=None):
        """
        채권 YTM 과 Base 금리의 Spread

        """

        if '국채' in self.get_value('bond_name'):
            return 0

        if t_date is None:
            t_date = self.close_date
            df = self.df_bond_anal.copy()

        else:
            df = easily_used.get_bond_anal(t_date, self.bond_code).copy()

        if len(df) == 0:

            return None

        else:

            if base_type == 'SWAP':

                ytm = df.loc[df['analytics_type'] == 'YIELD', 'analytics_val'].values[0]
                base = df.loc[df['analytics_type'] == 'SWAP', 'analytics_val'].values[0]

            elif base_type == 'CREDIT':

                ytm = df.loc[df['analytics_type'] == 'YIELD', 'analytics_val'].values[0]
                base = df.loc[df['analytics_type'] == 'CREDIT', 'analytics_val'].values[0]

            elif base_type == 'SOFR':

                curve = server.api.curves.get_curve('USD_SWAP_SOFR', t_date)

                base = curve.get_par_swap(t_date, self.get_value('mty_date'), freq=6)

                ytm = df.loc[df['analytics_type'] == 'YIELD', 'analytics_val'].values[0]

        val = (ytm - base) * (10 ** 4)

        return val

    def get_sprd_chg(self, base_type='SWAP', date_chg=-1):

        ex_date = self.date_cls.day_add(pd.to_datetime(self.close_date), date_chg, 1).strftime('%Y%m%d')

        sprd_0 = self.get_sprd(base_type)
        sprd_1 = self.get_sprd(base_type, ex_date)

        # sprd_1 값에 해당되는 통계 데이터가 없다면 0값
        if sprd_1 is None:
            return 0
        else:
            val = sprd_0 - sprd_1
            return val

    def get_kap_price_chg(self, date_chg=-1):

        ex_date = self.date_cls.day_add(pd.to_datetime(self.close_date), date_chg, 1).strftime('%Y%m%d')

        price = self.get_kap_price(self.close_date)
        price_ex = self.get_kap_price(ex_date)

        val = price - price_ex

        return val

    def get_eqty_price_chg(self, date_chg=-1):

        ex_date = self.date_cls.day_add(pd.to_datetime(self.close_date), date_chg, 1).strftime('%Y%m%d')

        price = self.get_eqty_price(self.close_date)
        price_ex = self.get_eqty_price(ex_date)

        val = price - price_ex

        return val

    def get_ytm_chg(self, date_chg=-1):

        ex_date = self.date_cls.day_add(pd.to_datetime(self.close_date), date_chg, 1).strftime('%Y%m%d')

        ytm_0 = self.get_ytm_rate(self.close_date)
        ytm_1 = self.get_ytm_rate(ex_date)

        val = ytm_0 - ytm_1
        val = val * 100 * 100

        return val

    def get_tr(self, base_type='SWAP', term_nm='6M'):
        """
        채권 TotalReturn , Base 금리 설정
        """

        if term_nm == '6M':
            term_len = 0.5

        elif term_nm == '12M':
            term_len = 1.0
        else:
            raise

        mty_date = pd.to_datetime(self.get_value('mty_date'))
        mty_len = round((mty_date - datetime.today()).days / 365, 3)

        carry = self.get_sprd(base_type)

        if (mty_len <= 1.0) & (term_nm == '12M'):
            return carry
        elif (mty_len <= 0.5) & (term_nm == '6M'):
            return carry
        else:
            df = self.df_bond_anal.copy()

            # 간혹 특이 보증채는 없는 CURVE를 사용해서 TotalReturn 계산이 안됨 => Carry 반환
            if 'YIELD_ROLLED_{}'.format(term_nm) in df['analytics_type'].to_list():
                ytm_r = df.loc[df['analytics_type'] == 'YIELD_ROLLED_{}'.format(term_nm), 'analytics_val'].values[0]
                base_r = df.loc[df['analytics_type'] == '{}_ROLLED_{}'.format(base_type, term_nm), 'analytics_val'].values[
                    0]
                dlt_r = df.loc[df['analytics_type'] == 'DELTA_ROLLED_{}'.format(term_nm), 'analytics_val'].values[0]
            else:
                return carry

            carry = carry / (10 ** 4)
            roll = carry - (ytm_r - base_r)

            rolling = (roll * dlt_r) / term_len
            val = (carry + rolling) * (10 ** 4)
            val = round(val, 1)

            return val

    def get_dv01(self):

        delta = self.df_bond_anal.loc[self.df_bond_anal['analytics_type'] == 'DELTA', 'analytics_val'].values[0]

        val = delta // (10 ** 4)

        return val

    def get_call_date(self):

        df_call_schedule = easily_used.get_bond_opt_schedule(self.bond_code)
        df_call_schedule = df_call_schedule[df_call_schedule['exercise_start_date'] >= self.close_date].reset_index(drop=True)

        exercise_start_date = df_call_schedule.loc[0, 'exercise_start_date']
        exercise_end_date = df_call_schedule.loc[0, 'exercise_end_date']

        cls_date_cls = easily_used.get_date_cls('KRW')

        # 1. 평가일 < 행사일(시작)
        if self.close_date < exercise_start_date:
            call_date = exercise_start_date

        # 2. 행사일(시작) <= 평가일 <= 행사일(종료)
        elif (exercise_start_date <= self.close_date) & (self.close_date <= exercise_end_date):
            call_date = cls_date_cls.day_add(pd.to_datetime(self.close_date), 1, 3).strftime('%Y%m%d')

        # 3. 행사일(종료) < 평가일
        elif exercise_end_date < self.close_date:
            call_date = df_call_schedule.loc[1, 'exercise_start_date']
        else:
            raise

        return call_date

    def get_eqty_price(self, t_date=None):

        if t_date is None:
            t_date = self.close_date

        eqty_code = self.get_value('eqty_code')[1:]  # A005930
        df_mmky_eqty = easily_used.get_mmkt_equity(t_date)

        price = df_mmky_eqty.loc[df_mmky_eqty['ticker'] == eqty_code, 'px_last'].values[0]

        return price

    def get_kap_price(self, t_date=None):

        if t_date is None:
            t_date = self.close_date

        df_kap_data = easily_used.get_kap_data(t_date, use_cash=False)

        price = df_kap_data.loc[df_kap_data['code'] == self.bond_code, 'dirtyprice'].values[0]

        return price

    def get_kp_sector(self, sector_type='GROUP'):

        query = f'''
                SELECT BOND_INFO.BOND_CODE,
                                NVL(SECTOR_INFO.SECTOR, 'FINAA') AS SECTOR,
                                NVL(SECTOR_INFO.GROUPING, 'UNKNOWN') AS GROUP_SECTOR
                         FROM   MMKT_BL_BOND_INFO BOND_INFO
                         INNER JOIN MMKT_BL_BOND_ISSUER SECTOR_INFO --KP_SECTOR_ISSUER
                                    ON BOND_INFO.ISSUER_EQUITY_TICKER= SECTOR_INFO.ISSUER_EQUITY_TICKER
                                    AND BOND_INFO.COLLAT_TYPE= SECTOR_INFO.COLLAT_TYPE
                                    AND BOND_INFO.bond_code = '{self.bond_code}'
                '''
        df = easily_used.request_query(query)

        if sector_type == 'GROUP':
            sector = df['group_sector'].values[0]
        else:
            sector = df['sector'].values[0]

        return sector

    def get_kp_credit_grade(self):

        query = f'''
        select * from MMKT_BL_BOND_INFO
        WHERE 1=1
         and bond_code = '{self.bond_code}'
        '''

        df = easily_used.request_query(query)
        val = df['rating'].values[0]

        return val

    def get_kp_bm_tenor(self, t_date=None):

        """
        KP채권의 밴치마크 Tenor 산출
        :return:
        """

        if t_date is None:
            t_date = self.close_date

        mty_date = self.get_value('mty_date')
        mty_year = int(mty_date[:4])

        t_date_year = int(t_date[:4])

        mty_len = mty_year - t_date_year

        if mty_len < 4:
            bm_tenor = '2Y'
        elif mty_len < 7:
            bm_tenor = '5Y'
        else:
            bm_tenor = '10Y'

        return bm_tenor

    def get_kp_bm_rate(self, t_date=None):

        if t_date is None:
            t_date = self.close_date

        bm_tenor = self.get_value('kp_bm_tenor')
        rate_id = 'USDTSY' + bm_tenor

        query = f'''
        select * from mmkt_rate
        where 1=1
        and tdate = '{t_date}'
        and rate_id = '{rate_id}'
        '''
        df = easily_used.request_query(query)
        val = df['mid'].values[0]

        return val

    def get_kp_bm_spread(self, t_date=None):

        if t_date is None:
            t_date = self.close_date

        query = f'''
        SELECT *
        FROM MMKT_BL_BOND_YIELD
        WHERE TDATE = '{t_date}'
        and bond_code = '{self.bond_code}'
        '''
        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        if len(df) == 0:
            kp_bm_rate = self.get_kp_bm_rate(t_date)
            ytm = self.get_ytm_rate(t_date)

            val = ytm - kp_bm_rate
        else:
            # 변동금리 채권인 경우 DM이 적용된 val 반환
            if df['field'].values[0] == 'DISC_MRGN_MID':
                val = df['value'] .values[0]/ 10000
            else:
                kp_bm_rate = self.get_kp_bm_rate(t_date)
                ytm = self.get_ytm_rate(t_date)

                val = ytm - kp_bm_rate

        return val

    def get_kp_bm_spread_chg(self, date_chg=-1):

        ex_date = self.date_cls.day_add(pd.to_datetime(self.close_date), date_chg, 1).strftime('%Y%m%d')

        val_0 = self.get_kp_bm_spread(self.close_date)
        val_1 = self.get_kp_bm_spread(ex_date)

        val = val_0 - val_1

        return val

    def get_bb_ytm(self, t_date=None):

        if t_date is None:
            t_date = self.close_date

        df_bb_rate = easily_used.get_mmkt_bb_bond_rate(t_date, self.bond_code)

        val = df_bb_rate['yield'].values[0]

        return val

    def get_bb_ytm_spread(self, t_date=None):
        """
        블룸버그 YTM - 벤치마크 금리

        :param t_date:
        :return:
        """

        if t_date is None:
            t_date = self.close_date

        kp_bm_rate = self.get_kp_bm_rate(t_date)
        ytm = self.get_bb_ytm(t_date)

        val = ytm - kp_bm_rate

        return val

    def get_bb_spread_chg(self, date_chg=-1):

        ex_date = self.date_cls.day_add(pd.to_datetime(self.close_date), date_chg, 1).strftime('%Y%m%d')

        val_0 = self.get_bb_ytm_spread(self.close_date)
        val_1 = self.get_bb_ytm_spread(ex_date)

        val = val_0 - val_1

        return val

    def get_slb_date(self, slb_type='borrow'):
        """
        차입일자 중 가장 오래된(min) 일자 반환
        :return:
        """

        if slb_type == 'borrow':
            hacked_value = '차입'.encode('euc-kr').hex().upper()
        elif slb_type == 'lend':
            hacked_value = '대여'.encode('euc-kr').hex().upper()

        query = f'''
        select min(slb_date) from FIC_SLB_INFO x
        left outer join fic_bond_info y
            on x.bond_short_code = y.bond_short_code
        where 1=1
        and x.tdate = '{self.close_date}'
        and y.bond_code = '{self.bond_code}'
        and x.slb_type = UTL_RAW.CAST_TO_VARCHAR2('{hacked_value}')
        and x.fund_code in (SELECT FUND_CODE FROM FIC_FUND_CODE WHERE DEP_TYPE = 352)
        '''

        df = easily_used.request_query(query)
        val = df.values[0][0]

        return val

    def get_subordinate_bm_ytm(self):

        cls_bm_curve = BmCurve(self.close_date)

        query = f'''
        select * from fic_credit_grade
        '''
        df = pd.read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df_cs_score = df.copy()

        query = f'''
        select curve_id_kbp, curve_id, credit_grade, inner_bond_sector from mmkt_bond_curve_new
        where 1=1
        and rate_type = 'BOND'
        and upload_flag = 'Y'
        '''
        df = pd.read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df_sector_info = df.copy()

        query = f'''
        select utl_raw.cast_to_raw(issuer_name) as issuer_name, mty_date, bond_sector, credit_grade
        from fic_bond_info
        where 1=1
        and bond_code = '{self.bond_code}'
        '''

        df = read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df["issuer_name"] = df["issuer_name"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
        df["issuer_name"] = df["issuer_name"].apply(lambda x: x.replace('(주)', ''))
        df["issuer_name"] = df["issuer_name"].apply(lambda x: x.replace('(재)', ''))
        df["issuer_name"] = df["issuer_name"].apply(lambda x: x.replace('(유)', ''))
        df["issuer_name"] = df["issuer_name"].apply(lambda x: x.replace('유한회사', ''))
        df["issuer_name"] = df["issuer_name"].apply(lambda x: x.replace('주식회사', ''))

        df_bond_info = df.copy()

        issuer_name = df['issuer_name'].values[0]
        mty_date = df['mty_date'].values[0]

        real_grade = df_bond_info['credit_grade'].values[0]

        credit_score = df_cs_score.loc[df_cs_score['credit_grade'] == real_grade, 'credit_score'].values[0]
        credit_score += 1

        credit_grade = df_cs_score.loc[df_cs_score['credit_score'] == credit_score, 'credit_grade'].values[0]

        curve_id = df_sector_info.loc[df_sector_info['curve_id_kbp'] == df_bond_info['bond_sector'].values[0], 'curve_id'].values[0]
        curve_id = curve_id.replace(real_grade, '') + credit_grade

        remain_mty = FicNumericPack().getcvg(pd.to_datetime(self.close_date), mty_date, dcb=1) * 12

        # 1. 발행사 커브
        df_curve = cls_bm_curve.get_issuer_curve_imr(issuer_name)

        # 2. 업종 커브
        if len(df_curve) == 0:
            df_curve = cls_bm_curve.get_sector_curve(self.bond_code, 'KRW', curve_id=curve_id)

        val = pricing.get_ytm_sector_curve(remain_mty, df_curve)

        return val

    def get_value(self, col_nm):

        bond_code = self.bond_code

        if col_nm in ['bond_code', 'bond_name', 'issuer_name', 'bond_sector', 'issue_date', 'mty_date', 'credit_grade', 'seniority', 'add_margin', 'issue_type', 'term_opt_type', 'rate_id']:

            val = self.df_bond_info[col_nm].values[0]

            if col_nm == 'seniority':
                if val in ['1', '2']:
                    val = ''  # 선순위
                else:
                    val = '후순위'
            elif col_nm == 'issue_type':
                if val == '001':
                    val = '사모'
                else:
                    val = ''
            elif col_nm == 'term_opt_type':
                if val == '1':
                    val = 'CALL'
                else:
                    val = ''

            elif col_nm == 'add_margin':
                val = val * 100

            elif col_nm == 'bond_sector':
                df_curve_info = easily_used.get_bond_curve_info()[['curve_id_kbp', 'curve_id']]

                val = df_curve_info.loc[df_curve_info['curve_id_kbp'] == val, 'curve_id'].values[0]

        elif col_nm in ['duration', 'ytm', 'cpn_rate']:

            if col_nm == 'duration':
                dv01 = self.df_bond_anal.loc[self.df_bond_anal['analytics_type'] == 'DELTA', 'analytics_val'].values[0]
                notional = self.get_value('notional')

                val = dv01 / (notional * (10 ** 4)) * (-1)
                val = abs(val)  # 임시.. duration은 절대값으로..
                val = round(val, 2)

            elif col_nm == 'ytm':

                if len(self.df_bond_anal) == 0:
                    query = f"""
                    SELECT *
                    FROM MMKT_BL_BOND_YIELD
                    WHERE TDATE = '{self.close_date}'
                    AND BOND_CODE = '{self.bond_code}'
                    """
                    df = read_sql(query, server.conn)
                    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

                    val = df['yield'].values[0]

                else:
                    val = self.df_bond_anal.loc[self.df_bond_anal['analytics_type'] == 'YIELD', 'analytics_val'].values[0]
                val *= 100
                val = round(val, 3)

            elif col_nm == 'cpn_rate':
                val = self.df_bond_info[col_nm].values[0]
                val *= 100
                val = round(val, 3)

            return val

        elif col_nm in ['eqty_code', 'conv_price', 'conv_start_date', 'conv_end_date']:

            val = self.df_conv_bond_info.loc[self.df_conv_bond_info['bond_code'] == self.bond_code, col_nm].values[0]

            return val

        elif col_nm == 'cp_ytm':

            val = self.get_cp_ytm_rate()

            return val

        elif col_nm == 'ytm_m3':

            val = self.ytm_m3

            return val

        elif col_nm == 'base_rate_nm':

            val = easily_used.get_base_rate_nm(self.close_date, self.bond_code)

            return val

        elif col_nm in ['notional']:
            val = self.df_bond_book.loc[self.df_bond_book['bond_code'] == bond_code, col_nm].values[0]
            val = val / (10 ** 8)
            # val = math.ceil(val)  # 올림처리

        elif col_nm in ['dv01']:
            val = self.get_dv01()

        elif col_nm in ['asset_holder', 'u_asset_type']:
            df = easily_used.get_assetholder(self.bond_code)
            if len(df) == 0:
                val = ''
            else:
                val = df[col_nm].values[0]
                val = '' if val is pd.NaT else val

        elif col_nm == 'ytm_chg_1d':

            val = self.get_ytm_chg(date_chg=-1)
            val = round(val, 1)

        elif col_nm == 'credit_sprd':

            val = self.get_sprd('CREDIT')
            val = round(val, 1)

        elif col_nm == 'credit_sprd_tr_6m':

            val = self.get_tr('CREDIT', '6M')
            val = round(val, 1)

        elif col_nm == 'credit_sprd_tr_1y':

            val = self.get_tr('CREDIT', '12M')

        elif col_nm == 'credit_sprd_chg_1d':

            val = self.get_sprd_chg('CREDIT', date_chg=-1)
            val = round(val, 1)

        elif col_nm == 'swap_sprd':

            val = self.get_sprd('SWAP')
            val = round(val, 1)

        elif col_nm == 'swap_sprd_tr_6m':

            val = self.get_tr('SWAP', '6M')
            val = round(val, 1)

        elif col_nm == 'swap_sprd_tr_1y':

            val = self.get_tr('SWAP', '12M')
            val = round(val, 1)

        elif col_nm == 'swap_sprd_chg_1d':

            val = self.get_sprd_chg('SWAP', date_chg=-1)
            val = round(val, 1)

        elif col_nm == 'swap_sprd_chg_1w':

            val = self.get_sprd_chg('SWAP', date_chg=-5)
            val = round(val, 1)

        elif col_nm == 'swap_sprd_chg_1m':

            val = self.get_sprd_chg('SWAP', date_chg=-20)
            val = round(val, 1)

        elif col_nm == 'swap_sprd_chg_3m':

            val = self.get_sprd_chg('SWAP', date_chg=-60)
            val = round(val, 1)

        elif col_nm == 'last_fixing_date':

            # FRN 만 반환
            if self.df_bond_info['rate_id'].values[0] == 'FIXED':
                val = np.nan
            else:
                val = easily_used.get_last_fixing(self.bond_code)

        elif col_nm == 'next_call_date':

            val = self.get_call_date()

        elif col_nm == 'next_put_date':
            # 우선 PUT 은 없으니까 임시로!
            val = ''

        elif col_nm == 'kap_price':

            val = self.get_kap_price()
            val = round(val)

        elif col_nm == 'eqty_price':

            val = self.get_eqty_price()
            val = round(val)

        elif col_nm == 'kap_price_chg':

            val = self.get_kap_price_chg()
            val = round(val)

        elif col_nm == 'eqty_price_chg':

            val = self.get_eqty_price_chg()
            val = round(val)

        elif col_nm == 'bond_sector_kp':

            val = self.get_kp_sector(sector_type='INDIV')

        elif col_nm == 'bond_sector_kp_group':

            val = self.get_kp_sector(sector_type='GROUP')

        elif col_nm == 'kp_credit_grade':

            val = self.get_kp_credit_grade()

        elif col_nm == 'kp_bm_tenor':

            val = self.get_kp_bm_tenor()

        elif col_nm == 'kp_bm_rate':

            val = self.get_kp_bm_rate()
            val *= 100
            val = round(val, 3)

        elif col_nm == 'kp_bm_sprd':

            val = self.get_kp_bm_spread()
            val *= 10000
            val = round(val, 3)

        elif col_nm == 'kp_bm_sprd_chg_1d':

            val = self.get_kp_bm_spread_chg(date_chg=-1)
            val *= 10000
            val = round(val, 3)

        elif col_nm == 'bb_ytm':

            val = self.get_bb_ytm()
            val *= 100
            val = round(val, 3)

        elif col_nm == 'bb_ytm_sprd':

            val = self.get_bb_ytm_spread()
            val *= 10000
            val = round(val, 3)

        elif col_nm == 'bb_ytm_sprd_chg_1d':

            val = self.get_bb_spread_chg(date_chg=-1)
            val *= 10000
            val = round(val, 3)

        elif col_nm == 'sofr_sprd':

            val = self.get_sprd('SOFR')
            val = round(val, 1)

        elif col_nm == 'sofr_sprd_chg_1d':

            val = self.get_sprd_chg('SOFR', date_chg=-1)
            val = round(val, 1)

        elif col_nm == 'sofr_sprd_chg_1w':

            val = self.get_sprd_chg('SOFR', date_chg=-5)
            val = round(val, 1)

        elif col_nm == 'sofr_sprd_chg_1m':

            val = self.get_sprd_chg('SOFR', date_chg=-20)
            val = round(val, 1)

        elif col_nm == 'sofr_sprd_chg_3m':

            val = self.get_sprd_chg('SOFR', date_chg=-60)
            val = round(val, 1)

        elif col_nm == 'slb_date_b':

            val = self.get_slb_date('borrow')

        elif col_nm == 'slb_date_l':

            val = self.get_slb_date('lend')

        elif col_nm == 'subordinate_bm_ytm':

            val = self.get_subordinate_bm_ytm()
            val *= 100

        elif col_nm == 'subordinate_bm_spread':

            val = self.get_ytm_rate(self.close_date) - self.get_subordinate_bm_ytm()
            val *= 10000

        return val