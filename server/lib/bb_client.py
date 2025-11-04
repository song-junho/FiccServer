import pandas as pd
from xbbg import blp
from datetime import datetime
import pytz


class BloombergClient:
    def __init__(self):
        self.request_count = 0
        self.ticker_count = 0
        self.field_count = 0
        self.item_count = 0
        self.init_time = datetime.today()

    def add_req_cnt(self, cnt):
        self.request_count += cnt

    def add_ticker_cnt(self, cnt):
        self.ticker_count += cnt

    def add_field_cnt(self, cnt):
        self.field_count += cnt

    def add_item_cnt(self, cnt):
        self.item_count += cnt

    def count_limit(self, df):
        '''
        :param df: pd.DataFrame return of request api
        '''

        ls_col = df.columns
        ticker_cnt = len(set([item[0] for item in ls_col]))
        field_cnt = len(set([item[1] for item in ls_col]))

        self.add_req_cnt(1)
        self.add_ticker_cnt(ticker_cnt)
        self.add_field_cnt(field_cnt)
        self.add_item_cnt(df.size)

    def get_last_data(self, tickers, fields):
        '''

        :param tickers: str or list of tickers
        :param fields: str or list of fields
        :return: dataframe with column = [field], index = [tickers]
        '''

        included = [ticker for ticker in tickers if any(tsy in ticker for tsy in ['GTDEM', 'GTITL', 'GTFRF'])]  # EURO TSY
        excluded = [ticker for ticker in tickers if not any(tsy in ticker for tsy in ['GTDEM', 'GTITL', 'GTFRF'])]

        q_ = list()
        if len(included) > 0:
            df = blp.bdp(tickers=tickers, flds='YLD_YTM_MID')
            # df = df.rename(columns={fields[0]: 'px_last'})
            q_.append(df)

        if len(excluded) > 0:
            df = blp.bdp(tickers=tickers, flds=fields)
            # df = df.rename(columns={fields[0]: 'px_last'})
            q_.append(df)

        df = pd.concat(q_)

        self.count_limit(df)
        return df
    def get_hist_data(self, tickers, fields, start_date, end_date=None):
        '''

        :param tickers: str or list of tickers
        :param fields: str
        :param start_date: str or datetime
        :param end_date: str or datetime. If None end_date = start_date
        :return: dataframe with column = [(ticker,field)], index = [start_date:end_date]
        '''
        if end_date == None:
            end_date = start_date

        df = blp.bdh(tickers=tickers, flds=fields, start_date=start_date, end_date=end_date)

        if df is not None:
            self.count_limit(df)
        return df

    def get_intraday_data(self, ticker, field, tdate, cutoff=None, ref='KS'):
        '''

        :param ticker: str
        :param field: str [TRADE, BID, ASK, BID_BEST, ASK_BEST, BEST_BID, BEST_ASK]
        :param tdate: str or datetime
        :param cutoff: str ex) '16:30'
        :param ref: str ex) [KS, US, AAPL US Equity etc]
        :return: pd.DataFrame with column = [(ticker,field)], index = [start_date:end_date]
        '''
        if cutoff == None: cutoff = '16:30'

        print(ticker)
        try:
            df = blp.bdib(ticker=ticker, typ=field, dt=tdate, ref=ref, cutoff_time=cutoff)
        except:
            print(ticker)
            df = pd.DataFrame([])
        self.count_limit(df)

        return df

    def get_cutoff_data(self, tickers, field, tdate, cutoff):
        '''
        :param field: [TRADE, BID, ASK, BID_BEST, ASK_BEST, BEST_BID, BEST_ASK] + MID
        :return:
        '''
        temp_df = pd.DataFrame(columns=['tdate', 'cutoff', 'ticker', 'field'])

        for ticker in tickers:
            if field == 'MID':
                df_bid = self.get_intraday_data(ticker, 'BID', tdate, cutoff)
                df_ask = self.get_intraday_data(ticker, 'ASK', tdate, cutoff)
                if len(df_bid) > 0 and len(df_ask) > 0:
                    bid = df_bid.iloc[-1][tuple([ticker, 'close'])]
                    ask = df_ask.iloc[-1][tuple([ticker, 'close'])]
                    value = (bid + ask) / 2
                else:
                    print(ticker, ' is empty')
                    value = None

            else:
                df_api = self.get_intraday_data(ticker, field, tdate, cutoff)
                value = df_api.iloc[-1][tuple([ticker, 'close'])] if len(df_api) > 0 else None

            temp_df = temp_df.append(
                {'tdate': tdate, 'cutoff': cutoff, 'ticker': ticker, 'field': field, 'value': value},
                ignore_index=True)

        return temp_df

    def get_data(self, typ, tickers, field, tdate, cutoff=None):
        '''
        :param typ: str [HIST_END_POINT, END_POINT, CUTOFF]
        :return:
        '''

        if typ == 'HIST_END_POINT':
            df_data = self.get_hist_data(tickers, field, tdate)
            if len(df_data) == 0:
                return None
            df_temp = df_data.transpose()
            df_temp.columns = ['value']
            df_temp['tdate'] = tdate
            df_temp['time_cutoff_tz'] = None
            df_temp['ticker'] = [x[0] for x in df_temp.index]
            df_temp['field'] = [x[1] for x in df_temp.index]
            df_temp[['name', 'source', 'index']] = df_temp['ticker'].str.replace('@', ' ').apply(lambda x: pd.Series(x.split(' ', 2)))

        elif typ == 'END_POINT':
            df_data = self.get_last_data(tickers, field)
            df_temp = pd.DataFrame()
            for i in df_data.columns:
                temp_ = pd.DataFrame(df_data.loc[:, i])
                temp_.columns = ['value']
                temp_['tdate'] = tdate
                temp_['time_cutoff_tz'] = None
                temp_['ticker'] = temp_.index
                temp_['field'] = i.upper()
                temp_[['name', 'source', 'index']] = temp_['ticker'].str.replace('@', ' ').apply(
                    lambda x: pd.Series(x.split(' ', 2)))
                df_temp = df_temp.append(temp_)

        else:
            df_data = self.get_cutoff_data(tickers, field, tdate, cutoff)
            df_data[['name', 'source', 'index']] = df_data['ticker'].str.replace('@', ' ').apply(lambda x: pd.Series(x.split(' ', 2)))

            tz = pytz.timezone('Asia/Seoul')
            year, month, day = int(tdate[:4]), int(tdate[4:6]), int(tdate[6:8])
            hour, minute = map(int, cutoff.split(':'))
            tz_time = tz.localize(datetime(year, month, day, hour, minute))
            df_data['time_cutoff_tz'] = tz_time
            df_temp = df_data

        df_temp['pipe_line'] = 'BLOOMBERG'
        df_temp['update_time'] = datetime.now()
        df_temp = df_temp[~df_temp['value'].isna()]
        return df_temp
