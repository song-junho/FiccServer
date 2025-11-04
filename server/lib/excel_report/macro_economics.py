from xbbg import blp
import pandas as pd
import server
from server.lib.sub_module import easily_used
import calendar
from datetime import datetime, date
from server.db.ficc_sql import execute
from tqdm import tqdm
import time
import numpy as np


class MacroEconomics:

    GDP_TICKER = ["GDP CQOQ", "KOGDPQOQ", "JGDPAGDP", "EUGNEMUQ", "UKGRABIQ Index", "GRGDPPGQ Index", "FRGEGDPQ Index"]

    def __init__(self, close_date, start_date=None):

        self.start_date = close_date if start_date is None else start_date
        self.close_date = close_date

        self.df_info = self.get_macro_info()
        self.df_release_sch = self.get_release_schedule()

    @staticmethod
    def __update_data(table_nm, df_data, start_date, end_date, ticker):

        if table_nm in ["FIC_MACRO_RELEASE_DATA", "FIC_MACRO_CONSENSUS_DATA"]:

            query = f'''delete from {table_nm}
                        where 1=1
                        and release_date <= '{end_date}'
                        and release_date >= '{start_date}'
                        and ticker = '{ticker}'
                        '''

        elif table_nm in ["FIC_MACRO_LAST_DATA"]:
            query = f'''delete from {table_nm}
                        where 1=1
                        and ref_date <= '{end_date}'
                        and ref_date >= '{start_date}'
                        and ticker = '{ticker}'
                        '''
        else:
            raise

        execute(query)

        server.lib.easily_used.insert_many(table_nm, df_data)

    def __is_exist_consensus(self, ticker):

        cns = self.df_info.loc[self.df_info['TICKER'] == ticker, "CONSENSUS"].values[0]

        if cns == 'O':
            return True
        else:
            return False

    def __get_freq(self, ticker):
        """
        Freq 반환
        """
        return self.df_info.loc[self.df_info['TICKER'] == ticker, 'FREQ'].values[0]

    def __get_release_date(self, ticker):
        """
        발표일자 반환
        """

        df = self.df_release_sch.loc[self.df_release_sch["TICKER"] == ticker]

        if len(df) == 0:
            return None
        else:
            return df["RELEASE_DATE"].values[0]

    def __get_ticker_list(self, ticker_type="ALL", t_date=None):

        """
        Ticker 리스트 반환
        """

        # 모든 Ticker
        if ticker_type == 'ALL':
            return self.df_info['TICKER'].to_list()

        # t_date 이전에 발표된 Ticker
        if ticker_type == 'RELEASE':
            t_date = self.close_date if t_date is None else t_date
            list_ticker = self.df_release_sch.loc[self.df_release_sch["RELEASE_DATE"] <= t_date, "TICKER"].to_list()
            return list_ticker

        # 발표일자가 정해지지 않은 Ticker
        if ticker_type == 'NO_RELEASE':
            list_ticker = set(self.df_info['TICKER'].to_list()) - set(self.df_release_sch["TICKER"].to_list())
            list_ticker = list(list_ticker)
            return list_ticker

    @staticmethod
    def get_macro_info():
        query = f"""
        select * from FIC_MACRO_INFO
        """
        df = pd.read_sql(query, server.conn)

        return df

    @staticmethod
    def get_release_schedule():
        query = f"""
                select * from FIC_MACRO_RELEASE_SCHEDULE
                """
        df = pd.read_sql(query, server.conn)
        df['RELEASE_DATE'] = df["RELEASE_TIME"].apply(lambda x: x.split(' ')[0].replace('/', ''))

        return df

    @staticmethod
    def quarter_end_yyyymmdd(t_date: datetime) -> date:
        """해당 분기의 분기말"""
        y, m = t_date.year, t_date.month
        q_end_month = ((m - 1) // 3 + 1) * 3  # 3, 6, 9, 12 중 하나
        last_day = calendar.monthrange(y, q_end_month)[1]  # 그 달의 마지막 날
        return date(y, q_end_month, last_day)

    def get_ref_date(self, t_date, freq='M', add=-1):
        date_cls = easily_used.get_date_cls("KRW")
        if freq == 'D':
            ref_date = pd.to_datetime(t_date)
            ref_date = date_cls.day_add(ref_date, k=(add+1), flag=1)
        elif freq == 'W':
            ref_date = date_cls.week_add(pd.to_datetime(t_date), k=add, conv=1)
            ref_date = date_cls.end_of_week(ref_date)
        elif freq == 'M':
            ref_date = date_cls.month_add(pd.to_datetime(t_date), k=add, conv=0)
            ref_date = date_cls.end_of_month(ref_date)
        elif freq == 'Q':
            ref_date = date_cls.month_add(pd.to_datetime(t_date), k=add*3, conv=0)
            ref_date = self.quarter_end_yyyymmdd(ref_date)
        elif freq == 'Y':
            ref_date = date_cls.month_add(pd.to_datetime(t_date), k=add*3*12, conv=0)
            ref_date = self.quarter_end_yyyymmdd(ref_date)
        else:
            raise

        ref_date = ref_date.strftime('%Y%m%d')

        return ref_date

    def update_macro_release_schedule(self):
        """
        Macro 데이터 발표 일자 업데이트
          * 업데이트를 하기전에 기존 발표 일자(Release date)로 매크로 데이터를 조회해야한다.
        """

        df_info = self.df_info

        # 전체 매크로 Ticker 리스트
        tickers = df_info['TICKER'].to_list()

        # 매크로 발표 일자 및 시간
        df = blp.bdp(tickers, ["ECO_FUTURE_RELEASE_DATE"])
        df.index.name = 'TICKER'
        df = df.reset_index(drop=False)
        df = df.rename(columns={'eco_future_release_date': 'RELEASE_TIME'})

        query = f'''delete from FIC_MACRO_RELEASE_SCHEDULE'''
        execute(query)

        server.lib.easily_used.insert_many("FIC_MACRO_RELEASE_SCHEDULE", df)

    def update_release_data(self, ticker: list, start_date=None, end_date=None):
        """
        Update 발표치 데이터
        """

        end_date = end_date if self.close_date is None else end_date
        start_date = end_date if start_date is None else start_date

        freq = self.df_info.loc[self.df_info['TICKER'] == ticker, 'FREQ'].values[0]

        # GDP 데이터는
        if ticker in self.GDP_TICKER:
            q_ = list()
            for release_stage_override in ['A', 'P', 'F']:
                # Release Date
                df_data = blp.bdh(ticker, ["ACTUAL_RELEASE"], start_date, end_date
                                     , release_date_override='1'
                                     , release_stage_override=release_stage_override)
                q_.append(df_data)
            df_data = pd.concat(q_)
            df_data = df_data.sort_index()
        else:

            # Release Date
            df_data = blp.bdh(ticker, ["ACTUAL_RELEASE"], start_date, end_date
                                 , release_date_override='1')

        df_data = df_data.reset_index(drop=False)
        # 발표치가 없는 데이터는 따로 업데이트 하지 않는다. (발표 스케줄은 있는데 실제로 데이터는 없는 경우도 존재함, CPUPXCHG Index)
        if len(df_data) == 0:
            return 0
        df_data.columns = ["RELEASE_DATE", "VAL"]
        df_data['TICKER'] = ticker
        df_data['RELEASE_DATE'] = df_data['RELEASE_DATE'].apply(lambda x: x.strftime('%Y%m%d'))
        df_data['REF_DATE'] = df_data['RELEASE_DATE'].apply(lambda x: self.get_ref_date(x, freq=freq))

        # update DB
        self.__update_data("FIC_MACRO_RELEASE_DATA", df_data, start_date, end_date, ticker)

    def update_consensus_data(self, ticker: list, start_date=None, end_date=None):
        """
        Update 예측치 데이터
            * GDP 데이터 같은 잠정치(A, P, F) 따로 조회되지 않는것으로 보인다.
        """

        end_date = end_date if self.close_date is None else end_date
        start_date = end_date if start_date is None else start_date

        freq = self.df_info.loc[self.df_info['TICKER'] == ticker, 'FREQ'].values[0]

        # Release Date
        df_data = blp.bdh(ticker, ["BN_SURVEY_HIGH", "BN_SURVEY_MEDIAN", "BN_SURVEY_LOW"], start_date, end_date
                             , release_date_override='1')

        df_data = df_data.reset_index(drop=False)

        # 발표치가 없는 데이터는 따로 업데이트 하지 않는다. (발표 스케줄은 있는데 실제로 데이터는 없는 경우도 존재함, CPUPXCHG Index)
        if len(df_data) == 0:
            print(ticker)
            return 0

        df_data.columns = ["RELEASE_DATE", "HIGH", "MID", "LOW"]

        df_data['TICKER'] = ticker
        df_data['RELEASE_DATE'] = df_data['RELEASE_DATE'].apply(lambda x: x.strftime('%Y%m%d'))
        df_data['REF_DATE'] = df_data['RELEASE_DATE'].apply(lambda x: self.get_ref_date(x, freq=freq))

        # update DB
        self.__update_data("FIC_MACRO_CONSENSUS_DATA", df_data, start_date, end_date, ticker)

    def update_last_data(self, ticker: list, start_date=None, end_date=None):
        """
        Update LAST 데이터
        """

        end_date = end_date if self.close_date is None else end_date
        start_date = end_date if start_date is None else start_date

        # Release Date
        df_data = blp.bdh(ticker, ["PX_LAST"], start_date, end_date)

        df_data = df_data.reset_index(drop=False)
        # 발표치가 없는 데이터는 따로 업데이트 하지 않는다. (발표 스케줄은 있는데 실제로 데이터는 없는 경우도 존재함, CPUPXCHG Index)
        if len(df_data) == 0:
            return 0
        df_data.columns = ["REF_DATE", "VAL"]
        df_data['TICKER'] = ticker
        df_data['REF_DATE'] = df_data['REF_DATE'].apply(lambda x: x.strftime('%Y%m%d'))

        # update DB
        self.__update_data("FIC_MACRO_LAST_DATA", df_data, start_date, end_date, ticker)

    # Temp
    def upload_historical_data(self, list_ticker, start_date='20000101', end_date='20251016'):
        """
        긴 시계열을 업로드할때 사용
        """

        for ticker in tqdm(list_ticker):
            self.update_release_data(ticker, start_date=start_date, end_date=end_date)
            self.update_last_data(ticker, start_date=start_date, end_date=end_date)
            if self.__is_exist_consensus(ticker):
                self.update_consensus_data(ticker, start_date=start_date, end_date=end_date)
            time.sleep(np.random.uniform(0, 2))

    def upload_data(self, table_type, t_date, is_release_exist=True):
        """
        Table Type 에 맞게 데이터 업로드
         . 실제 발표일과 BDH API CALL 해서 찍히는 Release_date 가  불일치하는 경우가 많다.
         . 넉넉히 기준일자(Close_date) 에서 freq * (-3) 범위로 조회해서 업데이트한다.
        """

        date_cls = easily_used.get_date_cls("KRW")

        # 업로드 대상 Ticker 초기화
        if is_release_exist:
            list_ticker = self.__get_ticker_list(ticker_type="RELEASE", t_date=self.close_date)
        else:
            list_ticker = self.__get_ticker_list(ticker_type="NO_RELEASE")

        # Table type 에 맞게 Ticker 데이터 업로드
        if table_type == 'RELEASE':
            for ticker in tqdm(list_ticker):
                # Date Range
                freq = self.__get_freq(ticker)
                start_date = self.get_ref_date(self.close_date, freq=freq, add=-3)
                self.update_release_data(ticker, start_date=start_date, end_date=self.close_date)

        elif table_type == 'CONSENSUS':
            for ticker in tqdm(list_ticker):
                # Date Range
                freq = self.__get_freq(ticker)
                start_date = self.get_ref_date(self.close_date, freq=freq, add=-3)
                end_date = self.get_ref_date(self.close_date, freq=freq, add=3)
                if self.__is_exist_consensus(ticker):
                    self.update_consensus_data(ticker, start_date=start_date, end_date=end_date)

        elif table_type == 'LAST':
            for ticker in tqdm(list_ticker):
                # Date Range
                freq = self.__get_freq(ticker)
                start_date = self.get_ref_date(self.close_date, freq=freq, add=-3)
                self.update_last_data(ticker, start_date=start_date, end_date=self.close_date)

    def upload_today_release_data(self):
        """
        발표일자 스케줄이 Close Date를 지난 Ticker 들 정보를 쌓는다.
        """

        date_cls = easily_used.get_date_cls("KRW")

        # 1. Release Date 가 있는 경우
        self.upload_data(table_type="RELEASE", t_date=self.close_date, is_release_exist=True)
        self.upload_data(table_type="LAST", t_date=self.close_date, is_release_exist=True)

        t_date = date_cls.week_add(pd.to_datetime(self.close_date), k=-1, conv=1).strftime("%Y%m%d")
        self.upload_data(table_type="CONSENSUS", t_date=t_date, is_release_exist=True)

        # 2. Release Date 가 없는 경우 (Consensus Data 는 없기 때문에 업로드 x)
        # self.upload_data(table_type="RELEASE", t_date=self.close_date, is_release_exist=False)
        self.upload_data(table_type="LAST", t_date=self.close_date, is_release_exist=False)
