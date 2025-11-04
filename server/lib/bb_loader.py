import datashader

import server
from server.lib import bb_client, data_manage
from server.lib import easily_used
from server.db.ficc_sql import execute
from datetime import datetime
import pandas as pd

class BBLoader:
    def __init__(self):
        self.client = bb_client.BloombergClient()
        self.lagging_days = 7
        self.lagging_tickers = []

    def loading_morning(self, tdate):
        self.equity(tdate)
        self.fx_opt(tdate)
        self.tsy_future(tdate)
        self.tsy_future_ctd(tdate)
        self.cds(tdate)

        self.market_rate_without_cutoff(tdate)

        ## 휴일자 업데이트 할때 사용
        # self.market_rate_upload(tdate)
        # self.update_mmkt_rate_to_exdate(tdate)
        # server.conn.cursor().callproc('fic_mkt_data_manage.rate_manage', [tdate, tdate])

    def update_mmkt_rate_to_exdate(self, tdate):
        '''
        휴일자 업데이트의 경우 원화 마켓데이터는 휴일자전과 동일
        :param tdate:
        :return:
        '''

        date_cls = easily_used.get_date_cls("KRW")

        ex_date = date_cls.day_add(pd.to_datetime(tdate), -1, flag=1).strftime('%Y%m%d')

        query = f'''
        insert into mmkt_rate (
        tdate
        ,ccy
        ,ccy2
        ,rate_type
        ,curve_id
        ,rate_id
        ,tenor_name
        ,rel_tenor_name
        ,mid
        ,bid
        ,ask
        ) select '{tdate}' as tdate
                ,ccy
                ,ccy2
                ,rate_type
                ,curve_id
                ,rate_id
                ,tenor_name
                ,rel_tenor_name
                ,mid
                ,bid
                ,ask
            from mmkt_rate
            where 1=1
            and tdate = '{ex_date}
            and ccy = 'KRW'
            and ccy2 = 'KRW'
        '''
        execute(query)

        # INSERT: USD SOFR ON -> USD IRS 'USDASFR' ON
        query = f'''
                insert into mmkt_rate (
                tdate
                ,ccy
                ,ccy2
                ,rate_type
                ,curve_id
                ,rate_id
                ,tenor_name
                ,rel_tenor_name
                ,mid
                ,bid
                ,ask
                ) select '{tdate}' as tdate
                        ,ccy
                        ,ccy2
                        ,'IRS' as rate_type
                        ,'USDASFR' as curve_id
                        ,r'USDASFRON' as ate_id
                        ,tenor_name
                        ,rel_tenor_name
                        ,mid
                        ,bid
                        ,ask
                    from mmkt_rate
                    where 1=1
                    and tdate = '{ex_date}
                    and rate_id = 'USDSOFRON'
                '''
        execute(query)

    def loading_night(self, tdate):
        return 0

    def equity(self, tdate):
        df_eqty = data_manage.get_equity_list()
        ls_tickers = list(df_eqty.bbticker.values)
        ls_flds = easily_used.get_table_columns('MMKT_EQUITY')

        df = self.client.get_data(typ='HIST_END_POINT', tickers=ls_tickers, field=ls_flds, tdate=tdate)

        #Upload to FIC_BLOOMBERG_DATA table from bloomberg server
        data_manage.upload_data(df)

        #Upload to MMKT_EQUITY table from FIC_BLOOMBERG_DATA table
        data_manage.update_mmkt_equity(tdate)
        return 0

    def fx_opt(self, tdate):
        df_fx_opt = data_manage.get_fx_opt_list()
        ls_tickers = list(df_fx_opt.ticker.values)
        ls_flds = ['PX_MID']

        df = self.client.get_data(typ='HIST_END_POINT', tickers=ls_tickers, field=ls_flds, tdate=tdate)

        #Upload to FIC_BLOOMBERG_DATA table from bloomberg server
        data_manage.upload_data(df)

        # Upload to FIC_FX_OPT_DATA table from FIC_BLOOMBERG_DATA table
        data_manage.update_fx_opt_data(tdate, df)

        return 0

    def tsy_future(self, tdate):
        """
        Update Table: FIC_TSY_FUTURE_INFO, FIC_TSY_FUTURE_MKT_DATA

        :param tdate:
        :return:
        """

        df_tsy_fut = data_manage.get_tsy_fut_list()
        df_tsy_fut = df_tsy_fut.drop(columns=['uly_ticker'])
        ls_tickers = list(df_tsy_fut.ticker.values)
        ls_tickers = [ x + " Comdty" for x in ls_tickers]

        # Ticker 계층별 필요한 Fields (1. 선물 Tk, 2. Underlying Tk , 3. CTD Tk)
        ls_flds = ['FUT_CUR_GEN_TICKER', 'PX_LAST', 'PX_VOLUME']

        # Main Ticker
        df_0 = self.client.get_last_data(ls_tickers, ls_flds)

        df_1 = self.client.get_hist_data(ls_tickers, ['FUT_CUR_GEN_TICKER', "PX_VOLUME"], tdate, tdate)
        df_1.columns = [x[0] for x in df_1.columns]

        # Data 재구조화
        q_ = list()
        for i, ticker in enumerate(ls_tickers):

            if ticker in list(df_1.columns):
                uly_ticker = df_1[ticker].values[0][0]
                volume = df_1[ticker].values[0][1]
            else:
                uly_ticker = ''
                volume = 0

            df_ = pd.DataFrame(index=[ticker], data=[[uly_ticker, volume]], columns=["fut_cur_gen_ticker", "px_volume"])
            q_.append(df_)
        df_1 = pd.concat(q_)
        df_1.loc[df_1["px_volume"].isna(), "px_volume"] = 0

        # 전일자 ULY_TICKER, PX_VOLUME 데이터로 변환
        # 1. 전일자(close_date) 데이터가 존재하는 경우, get_hist_data 사용
        # 2. 전일자(close_date) 데이터가 존재하지 않는 경우, get_last_data 사용
        # 1번을 우선순위에 두는 이유는 전일자 'gen_ticker' 와 last_data 'gen_ticker' 가 달라지는 시점이 생기기 때문
        # 전일자 CTD 정보를 전환된 'gen_ticker'로 조회하면 잘못된 정보를 가져오는 이슈가 발생

        holiday_ticker = df_1.loc[df_1['fut_cur_gen_ticker'] == ''].index.to_list()
        fixed_ticker = list(set(ls_tickers) - set(holiday_ticker))

        df_0.loc[fixed_ticker, 'fut_cur_gen_ticker'] = df_1.loc[fixed_ticker, 'fut_cur_gen_ticker']
        df_0.loc[fixed_ticker, 'px_volume'] = df_1.loc[fixed_ticker, 'px_volume']

        df = df_0.copy()

        df = df.reset_index(names='ticker')
        df['ticker'] = df['ticker'].apply(lambda x: x.split(' Comdty')[0])

        # Update
        data_manage.update_tsy_fut_data(tdate, df, df_tsy_fut)

        # ticker_merge
        df_tsy_fut = pd.merge(left=df[['ticker', 'fut_cur_gen_ticker']], right=df_tsy_fut, on='ticker')

        # Update
        data_manage.update_tsy_fut_info(df_tsy_fut)

    def tsy_future_ctd(self, tdate):
        """
        Update Table: FIC_TSY_FUTURE_CTD_DATA
        :param tdate:
        :return:
        """

        df_tsy_fut = data_manage.get_tsy_fut_list()
        df_tsy_fut = df_tsy_fut.rename(columns={'uly_ticker': 'fut_cur_gen_ticker'})

        # Ticker 계층별 필요한 Fields (1. 선물 Tk, 2. Underlying Tk , 3. CTD Tk)
        ls_flds_0 = ["FUT_NOTICE_FIRST", "FUT_DLV_DT_LAST", "FUT_CTD", "FUT_CNVS_FACTOR", "FUT_CTD_CUSIP",
                     "FUT_CTD_NET_BASIS"]
        ls_flds_1 = ["YLD_YTM_MID", "PX_LAST", "PX_DIRTY_MID", "CPN", "MATURITY"]

        # Except KRW Future (No CTD Info)
        df_tsy_fut = df_tsy_fut[~df_tsy_fut['trf_id'].str.contains('KRW')].reset_index(drop=True)

        # # temp
        # df_tsy_fut.loc[12, "fut_cur_gen_ticker"] = "JBZ5"
        # df_tsy_fut.loc[13, "fut_cur_gen_ticker"] = "JBH6"

        # underlying Ticker(except EUROPE)
        ls_underlying_ticker_all = df_tsy_fut['fut_cur_gen_ticker'].to_list()

        ls_underlying_ticker_expt_eur = df_tsy_fut[~((df_tsy_fut['trf_id'].str.contains('DEUTRF')) |
                                             (df_tsy_fut['trf_id'].str.contains('FRATRF')) |
                                             (df_tsy_fut['trf_id'].str.contains('ITATRF')) |
                                             (df_tsy_fut['trf_id'].str.contains('GBRTRF')))]['fut_cur_gen_ticker'].to_list()

        ls_underlying_ticker_all = [x + " Comdty" for x in ls_underlying_ticker_all]
        ls_underlying_ticker_expt_eur = [x + " Comdty" for x in ls_underlying_ticker_expt_eur]

        df_0 = self.client.get_last_data(ls_underlying_ticker_all, ls_flds_0)

        # CTD_NET_BASIS
        df_ctd_net_basis = self.client.get_hist_data(ls_underlying_ticker_expt_eur, ["FUT_CTD_NET_BASIS"], tdate, tdate)
        df_ctd_net_basis.columns = [x[0] for x in df_ctd_net_basis.columns]
        # Data 재구조화(CTD_NET_BASIS DATA)
        q_ = list()
        for i, ticker in enumerate(ls_underlying_ticker_expt_eur):

            if ticker in list(df_ctd_net_basis.columns):
                val = df_ctd_net_basis[ticker].values[0]
            else:
                val = 0

            df_ = pd.DataFrame(index=[ticker], data=val, columns=["fut_ctd_net_basis"])
            q_.append(df_)
        df_1 = pd.concat(q_)

        # 유럽 국가를 제외한 익일자 데이터 엎어치기. (유럽 국가 데이터는 8시 넘어서 업데이트가됨 -> Last data 사용)
        # df_0.loc[ls_underlying_ticker_expt_eur, 'fut_ctd_net_basis'] = df_1.loc[ls_underlying_ticker_expt_eur, 'fut_ctd_net_basis']

        df_0 = df_0.reset_index(names='fut_cur_gen_ticker')

        # CTD Ticker
        ls_ctd_ticker = df_0['fut_ctd_cusip'].to_list()
        ls_ctd_ticker = [x + "@BGN Govt" for x in ls_ctd_ticker]
        ls_ctd_ticker = list(set(ls_ctd_ticker))

        df_1 = self.client.get_last_data(ls_ctd_ticker, ls_flds_1)
        df_1 = df_1.reset_index(names='fut_ctd_cusip')
        df_1['fut_ctd_cusip'] = df_1['fut_ctd_cusip'].str[:-9]

        # UPDATE
        data_manage.update_tsy_fut_ctd_data(tdate, df_0, df_1, df_tsy_fut)

    def cds(self, tdate):
        df_info = data_manage.get_cds_list()
        ls_tickers = list(df_info.ticker.values)
        ls_flds = ['PX_LAST']

        df = self.client.get_data(typ='END_POINT', tickers=ls_tickers, field=ls_flds, tdate=tdate)

        #Upload to FIC_BLOOMBERG_DATA table from bloomberg server
        data_manage.upload_data(df)

        df = pd.merge(left=df, right=df_info[['cds_id', 'ticker']], on='ticker')

        # Upload to FIC_FX_OPT_DATA table from FIC_BLOOMBERG_DATA table
        data_manage.update_cds_data(tdate, df)

    def bond(self, tdate, typ='ALL', fill_empty=False):
        dict_typ_flds = {'FIXED': 'BLP_I_SPRD_MID', 'FLOATING': 'DISC_MRGN_MID', 'VARIABLE': 'BLP_I_SPRD_MID'}
        if typ != 'ALL':
            dict_typ_flds = {typ: dict_typ_flds[typ]}

        for key in dict_typ_flds:
            df_bond = data_manage.get_bond_list(tdate, key, fill_empty)
            if len(df_bond) == 0:
                return 0

            ls_tickers = list(df_bond.bbticker.values)
            ls_flds = [dict_typ_flds[key]]


            # 당일 업로드와 과거데이터 업로드
            if tdate == datetime.today().date().strftime('%Y%m%d'):
                df = self.client.get_data(typ='END_POINT', tickers=ls_tickers, field=ls_flds, tdate=tdate)
                print('END_POINT')
            else:
                df = self.client.get_data(typ='HIST_END_POINT', tickers=ls_tickers, field=ls_flds, tdate=tdate)
                print('HIST_END_POINT')

            if df is not None:
                data_manage.upload_data(df)
                data_manage.update_mmkt_bl_bond_yield(tdate, key)
        return 0

    def set_bond_yield(self, tdate, cpn_type):
        curve = server.api.get_curve('USD_SWAP_SOFR', tdate, is_delta=False, curve_ccy='USD')
        df_mkt = easily_used.request_query(
            f'''
            select y.tdate, y.bond_code, y.yield, y.value, i.issue_date, i.mty_date, i.BASIC_SPREAD / 100 as add_margin, i.cpn_freq 
            from mmkt_bl_bond_yield y
            left outer join mmkt_bl_bond_info i on i.bond_code = y.bond_code
            where y.tdate = '{tdate}'
              and i.cpn_type = (case '{cpn_type}' when 'ALL' then i.CPN_TYPE
                                                  else '{cpn_type}'
                                                  end)
            '''
        )
        if cpn_type == 'FIXED' or cpn_type == 'VARIABLE':
            df_mkt['bm_rate'] = df_mkt['mty_date'].map(curve.get_zrate)
            df_mkt['yield'] = df_mkt['bm_rate'] + df_mkt['value'] / 10000
        else:
            date_cls = easily_used.get_date_cls("USD")
            settle_date = date_cls.day_add(pd.to_datetime(tdate), 2, 1)
            settle_date = settle_date.strftime('%Y%m%d')

            for i, row in df_mkt.iterrows():
                issue_date = row['issue_date']
                mty_date = row['mty_date']

                add_margin = row['add_margin']
                dm = row['value'] / 10000
                cpn_freq = 4
                df_mkt.loc[i, 'yield'] = easily_used.get_ytm_by_dm(tdate, settle_date, issue_date, mty_date, add_margin, dm, cpn_freq)
                df_mkt.loc[i, 'bm_rate'] = df_mkt.loc[i, 'yield'] - df_mkt.loc[i, 'value'] / 10000

        for i, row in df_mkt.iterrows():
            self.update_bond_yield(row.tdate, row.bond_code, row.bm_rate, row['yield'])
        return 0

    def update_bond_yield(self, tdate, bond_code, bm_rate, yld):
        query = \
        f'''
        update mmkt_bl_bond_yield
        set bm_rate = '{bm_rate}',
            yield = '{yld}'
        where
            tdate = '{tdate}' and
            bond_code = '{bond_code}'
        '''
        execute(query)
        return 0
    def market_rate_all(self, tdate, typ='ALL'):
        df_rate = data_manage.get_bb_list(typ)
        ls_tickers = list(df_rate.bbticker.values)
        ls_flds = ['PX LAST']

        df = self.client.get_data(typ='HIST_END_POINT', tickers=ls_tickers, field=ls_flds, tdate=tdate)

        data_manage.upload_data(df)

        data_manage.update_mmkt_rate_raw(tdate)
        return 0

    def market_rate_without_cutoff(self, tdate, typ='WITHOUT_CUTOFF'):
        df_rate = data_manage.get_bb_list(typ)
        ls_tickers = list(df_rate.bbticker.values)
        ls_flds = ['PX LAST']

        df = self.client.get_data(typ='HIST_END_POINT', tickers=ls_tickers, field=ls_flds, tdate=tdate)

        data_manage.upload_data(df)

        data_manage.update_mmkt_rate_raw(tdate, typ='WITHOUT_CUTOFF')
        return 0

    def market_rate_upload(self, tdate, typ='ALL'):
        '''
        특정 일자로 강제로 밀어넣는 경우에 사용(예. 한국 휴일)
        :param tdate:
        :param typ:
        :return:
        '''
        df_rate = data_manage.get_bb_list(typ)
        ls_tickers = list(df_rate.bbticker.values)
        ls_flds = ['PX LAST']

        df = self.client.get_data(typ='END_POINT', tickers=ls_tickers, field=ls_flds, tdate=tdate)

        data_manage.upload_data(df)

        data_manage.update_mmkt_rate_raw(tdate, typ=typ)

        return 0

    def market_rate_cutoff(self, tdate, typ='CUTOFF', day_night = 'DAY'):
        '''
        :param
        day_night = [DAY, NIGHT]
        '''

        df_rate = data_manage.get_bb_list(typ)
        if day_night == 'DAY':
            ls_tickers = list(df_rate[df_rate.cutoff <= 1630].bbticker.values)
        else:
            ls_tickers = list(df_rate[df_rate.cutoff > 1630].bbticker.values)

        ls_flds = 'MID'

        df = self.client.get_data(typ='CUTOFF', tickers=ls_tickers, field=ls_flds, tdate=tdate, cutoff='15:00')

        data_manage.upload_data(df)

        data_manage.update_mmkt_rate_raw(tdate)
        return 0

    def market_basic_rate(self, tdate):
        date_cls = easily_used.get_date_cls("KRW")
        last_date = date_cls.day_add(pd.to_datetime(tdate), -1).strftime('%Y%m%d')

        df_rate = easily_used.bb_loader_basic_list()
        ls_tickers = list(df_rate.bbticker.values)

        ls_flds = ['PX LAST']

        df = self.client.get_data(typ='HIST_END_POINT', tickers=ls_tickers, field=ls_flds, tdate=tdate)
        if tdate == datetime.today().date().strftime('%Y%m%d'):
            df_usd = self.client.get_data(typ='END_POINT', tickers=['KOBRUSD CMPT Index'], field=ls_flds, tdate=tdate)
        else:
            df_usd = self.client.get_data(typ='HIST_END_POINT', tickers=['KOBRUSD CMPT Index'], field=ls_flds, tdate=last_date)

        data_manage.upload_data(df)
        if 'KOBRUSD' not in df['name'].values:
            data_manage.upload_data(df_usd)

        data_manage.update_mmkt_ccy_basic(tdate)
        return 0

    def market_lagging(self, start_date, end_date):
        return 0

''''
    def basic_rate(self, tdate):
        #df_list = data_manage.get_basic_rate_list()
        ls_tickers = list(df_list.bbticker.values)
        ls_flds = ['PX LAST']
        start_date = easily_used.get_date_cls("KRW").day_add(tdate,-1)
        start_date = datetime.strptime(start_date, "%Y%m%d").date()

        df = self.client.get_data(typ='HIST_END_POINT', tickers=ls_tickers, field=ls_flds, tdate=tdate)
        df_usd = self.client.get_data(typ='HIST_END_POINT', tickers=ls_tickers, field=ls_flds, tdate=start_date)

        data_manage.upload_data(df)

        data_manage.update_mmkt_bl_bond_yield(tdate)
        return 0
'''