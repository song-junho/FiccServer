from dataset import *
import bds_import
import bds_export
from ficcserver_connect import *
from bds_risk_id_handler import RiskIdHandler
import pickle
from datetime import timedelta


def push_bds(bds, code):
    output_id = f"BookDataset_cache_{code}"
    server.redis_client.set(output_id, pickle.dumps(bds), timedelta(seconds=2000))


def get_bds(yesterday=None, today=None, sdate=None, edate=None, time='closed',
                     fx_update=False, est_mode=False, update=False, code=None):

    # 지정된 코드를 통한 불러오기
    if code is not None:
        output_id = f"BookDataset_cache_{code}"
        if server.redis_client.get(output_id) is None:
            raise RuntimeError("No code")
        return pickle.loads(server.redis_client.get(output_id))

    func_nm = inspect.currentframe().f_code.co_name
    output_id = f"{func_nm},{sdate},{edate},{est_mode}"

    if est_mode:
        time_default = 'pre-market'
    else:
        time_default = 'closed'

    if (server.redis_client.get(output_id) is None) or update or fx_update:
        bds = BookDataset(yesterday, today, sdate, edate, fx_update=fx_update, est_mode=est_mode, time=time_default)
        print(output_id, type(bds))
        server.redis_client.set(output_id, pickle.dumps(bds), timedelta(seconds=2000))

    else:
        bds = pickle.loads(server.redis_client.get(output_id))

    bds.refresh_data(yesterday, today, time)

    return bds


class BookDataset(Dataset):
    def __init__(self, yesterday=None, today=None, sdate=None, edate=None, fx_update=False, est_mode=False, time='closed'):
        '''

        '''
        super().__init__(pd.DataFrame(
            columns=['level', 'ccy', 'asset_type', 'curve_0', 'curve_1', 'curve_2', 'asset_code',
                     'total_krw', 'total_ccy', 'fx_delta', 'carry', 'roll',
                     'mtm', 'delta_0', 'delta_1', 'delta_2', 'etc', 'resid', 'newdeal']))

        self.today = today
        self.yesterday = yesterday
        self.fsdate = 20250331
        self.sdate = sdate
        self.edate = edate
        self.est_mode = est_mode
        if time not in ['pre-market', 'closed']:
            raise ValueError("time 초기값은 'pre-market' 또는 'closed' 여야 합니다.")
        self.time = time
        self.time_list = ['pre-market', 'closed']
        if time not in self.time_list:
            self.time_list.append(time)

        self.ids = {'date', 'fund_code', 'time', 'id', 'ccy', 'risk_id', 'rate_id'}
        self.RH = RiskIdHandler()
        self.fx_update = fx_update
        self.tables = {'book', 'mkt', 'risk', 'info', 'deal', 'fx_rate', 'pl', 'pl_fraction', 'risk_id_n'}

        self.book = BdsBook(self.yesterday, self.today, self.sdate, self.edate, self.fsdate, self.est_mode)
        self.mkt = BdsMkt(self.yesterday, self.today, self.sdate, self.edate, self.time, self.fsdate)
        self.risk = BdsRisk(self.yesterday, self.sdate, self.edate - 1, fx_update=self.fx_update)
        self.info = BdsInfo(self.sdate, self.edate, self.fsdate)
        self.deal = BdsDeal(self.yesterday, self.today, self.sdate, self.edate, self.est_mode)

        self.upload({
            'fx_rate': pd.DataFrame(columns=['ccy', 'fx_rate'])
        })
        self.upload({
            'pl': pd.DataFrame(columns=['ccy', 'fund_code', 'id',
                                        'mtm_id_0', 'mtm_id_1', 'mtm_id_2', 'mtm_id_3',
                                        'pl_krw', 'pl_fx', 'pl_loc',
                                        'pl_krw_theta', 'pl_krw_mtm', 'pl_krw_res',
                                        'pl_krw_theta_0', 'pl_krw_theta_1',
                                        'pl_krw_mtm_0', 'pl_krw_mtm_1', 'pl_krw_mtm_2', 'pl_krw_mtm_3',
                                        'pl_krw_res_0', 'pl_krw_res_1',
                                        'pl_loc_theta', 'pl_loc_mtm', 'pl_loc_res',
                                        'pl_loc_theta_0', 'pl_loc_theta_1',
                                        'pl_loc_mtm_0', 'pl_loc_mtm_1', 'pl_loc_mtm_2', 'pl_loc_mtm_3',
                                        'pl_loc_res_0', 'pl_loc_res_1'])
        })
        self.upload({
            'pl_fraction': pd.DataFrame(columns=['ccy', 'fund_code', 'id', 'risk_id', 'plf_loc', 'plf_krw'])
        })
        self.upload({
            'risk_id_n': pd.DataFrame(columns=['risk_id', 'risk_id_n'])
        })
        self.upload({
            'otc': pd.DataFrame(columns=['date', 'fund_code', 'id', 'otc_value', 'book_value', 'otc_book_diff'])
        })
        self.upload({
            'vbond': pd.DataFrame(columns=['date', 'fund_code', 'id', 'biz_value', 'ficc_value', 'biz_ficc_diff'])
        })
        self.gen_unit()
        self.refresh_data(self.yesterday, self.today, self.time)

    def upload_time(self, time, vrate_intraday_df, fut_intraday_df, eq_intraday_df=None):
        df_1 = vrate_intraday_df.copy()
        df_2 = fut_intraday_df.copy()
        df_3 = eq_intraday_df.copy()
        print(df_3)
        df_1['time'] = time
        df_2['time'] = time
        df_3['time'] = time
        self.mkt.vrate_intraday.update(df_1)
        self.mkt.fut_intraday.update(df_2)
        self.mkt.eq_intraday.update(df_3)
        if time not in self.time_list:
            self.time_list.append(time)

    def export_data(self):
        '''
        JUN_PL_FRACTION에 self.pl_fraction 업로드
        '''
        data = self.gather('sector', 'type', 'plf_loc', 'plf_krw').rename(columns={'type': 'asset_type'})
        data['tdate'] = str(self.today)
        col = ['tdate', 'ccy', 'asset_type', 'sector', 'fund_code', 'id', 'risk_id', 'plf_loc', 'plf_krw']
        data = data[col]

        print('기존 데이터 삭제')
        bds_export.delete_data("JUN_PL_FRACTION", self.today)

        print('DB 업로드 시작')
        bds_export.upload_data("JUN_PL_FRACTION", data)


    def refresh_data(self, yesterday, today, time):
        if (yesterday is None) or (today is None) or (time is None):
            return

        if time not in self.time_list:
            raise ValueError(f"{time}이 time_list에 포함되어 있지 않습니다.")

        if (yesterday != self.yesterday) or (today != self.today) or (time != self.time):
            self.mkt.refresh_data(yesterday, today, time)
            if (yesterday != self.yesterday) or (today != self.today):
                self.book.refresh_data(yesterday, today)
                self.deal.refresh_data(yesterday, today)
                if yesterday != self.yesterday:
                    self.risk.refresh_data(yesterday)
            self.today = today
            self.yesterday = yesterday
            self.time = time

        self.pl.drain()
        self.pl_fraction.drain()
        self.otc.drain()

        # self.fx_rate update
        df = self.mkt.gather('mkt_value_today', where='risk_id.str.contains("FX000M0Y")') \
            .rename(columns={'mkt_value_today': 'fx_rate'})
        df['ccy'] = df['risk_id'].str[:3]
        self.fx_rate.update(df)
        # [est_mode = True일 경우] 업데이트 안된 환율은 전일자 환율 사용
        if self.est_mode:
            df = self.mkt.gather('mkt_value_yesterday', where='risk_id.str.contains("FX000M0Y")') \
                .rename(columns={'mkt_value_yesterday': 'fx_rate'})
            df['ccy'] = df['risk_id'].str[:3]
            self.fx_rate.update(df, write_option='supplement')

        # self.pl - pl_fx, pl_loc update
        df = self.gather('risk_value', 'mkt_value',
                         where='risk_value != 0 and risk_id.str.contains("FX000M0Y")')
        df['ccy'] = df['risk_id'].str[:3]
        df['pl_fx'] = df['risk_value'] * df['mkt_value']
        self.pl.update(df)

        if not self.est_mode:
            self.pl.update(self.gather('book_pl').rename(columns={'book_pl': 'pl_loc'}))

            self.pl.data['pl_loc'] = self.pl.data['pl_loc'].fillna(0)
            self.pl.data['pl_fx'] = self.pl.data['pl_fx'].fillna(0)

            # self.pl - pl_krw update
            df = self.gather('pl_loc', 'pl_fx', 'fx_rate', 'sector')
            df_add = self.gather('risk_value',      # 대고객RP theta만큼 보정 (residual을 KRW에 몰아넣기 위함)
                             where='''
                             id like "CUSTOMERRP%" and id ^= "CUSTOMERRPKRW"
                             and (risk_id like "%CR%" or risk_id like "%%RL") 
                             ''')\
                .groupby(['fund_code', 'id'])['risk_value'].sum().reset_index()
            df = df.merge(df_add, on=['fund_code', 'id'], how='outer')
            df['pl_loc'] = df['pl_loc'] + df['risk_value'].fillna(0)
            df['pl_krw'] = df['fx_rate'] * df['pl_loc'] + df['pl_fx']

            # 임시 - customerRP 수정
            adj_value = df.query('sector == "CUSTOMERRP" and ccy != "KRW"')['pl_krw'].sum()
            df.loc[df['id'] == "CUSTOMERRPKRW", 'pl_krw'] \
                = df.loc[df['id'] == "CUSTOMERRPKRW", 'pl_krw'] - adj_value
            df.loc[df['id'] == "CUSTOMERRPKRW", 'pl_loc'] \
                = df.loc[df['id'] == "CUSTOMERRPKRW", 'pl_loc'] - adj_value

            self.pl.update(df)

            # NEWDEAL
            df = self.gather('newdeal')
            df['risk_id'] = df['ccy'] + 'ND000E0Y'
            df['plf_loc'] = df['newdeal']
            self.pl_fraction.update(df)

        # pl_fraction plf_loc(carry, roll, mtm, res -> sum = pl_loc) update
        df = self.gather('risk_value', 'mkt_value',
                         where='risk_value != 0 and ~risk_id.str.contains("FX000M0Y")')
        df['plf_loc'] = (df['risk_value'] * df['mkt_value']).fillna(0)
        df['ccy'] = df['risk_id'].str[:3]

        if len(self.mkt.gather('mkt_value_today', where='risk_id.str.contains("FT")')) > 0:
            # 나머지 모든 리스크는 FT 리스크에 모두 포함되어 있음. 나머지 리스크들을 빼주어서 FT가 베이시스 리스크를 의미하도록 함.
            group_sum = df.groupby(['id', 'fund_code'])['plf_loc'].transform('sum')
            others_sum = group_sum - df['plf_loc']
            mask = df['risk_id'].str.contains('FT', na=False)
            df.loc[mask, 'plf_loc'] = df.loc[mask, 'plf_loc'] - others_sum[mask]

        self.pl_fraction.update(df)

        if not self.est_mode:
            df_1 = self.gather('plf_loc').groupby(['ccy', 'fund_code', 'id'])[['plf_loc']].sum().reset_index()
            df_2 = self.gather('pl_loc')
            df = df_1.merge(df_2, on=['ccy', 'fund_code', 'id'], how='outer')
            df['plf_loc'] = df['pl_loc'].fillna(0) - df['plf_loc'].fillna(0)
            df['risk_id'] = df['ccy'] + 'RE000E0Y'
            self.pl_fraction.update(df)
        else:
            df = self.gather('plf_loc').groupby(['ccy', 'fund_code', 'id'])[['plf_loc']].sum().reset_index()
            df = df.rename(columns={'plf_loc': 'pl_loc'})
            self.pl.update(df)
            df = self.gather('pl_loc', 'pl_fx', 'fx_rate')
            df['pl_krw'] = df['fx_rate'] * df['pl_loc'].fillna(0) + df['pl_fx'].fillna(0)
            self.pl.update(df)

        # pl_fraction plf_krw update
        df = self.gather('plf_loc', 'fx_rate')
        df['plf_krw'] = df['fx_rate'] * df['plf_loc']
        self.pl_fraction.update(df)

        df = self.gather('pl_fx')
        df['risk_id'] = df['ccy'] + 'FX000M0Y'
        df['plf_krw'] = df['pl_fx']
        df['plf_loc'] = 0
        self.pl_fraction.update(df)
        self.pl_fraction.data.fillna(0)

        # self.risk_id_n
        df = self.pl_fraction.data[['risk_id']].drop_duplicates().reset_index(drop=True)
        df['risk_id_n'] = self.RH.risk_id_to_n(df['risk_id'])
        self.risk_id_n.update(df)

        # self.pl mtm_id
        df = self.gather('plf_loc', 'plf_krw', 'risk_id_n')
        df['mtm_id'] = df['risk_id_n'] // 10 ** 4 % (10 ** 5)  # 2(타입) + 3(커브) 자리

        df_carry = df.query('mtm_id == 10000') \
            .rename(columns={'plf_loc': 'pl_loc_theta_0', 'plf_krw': 'pl_krw_theta_0'})
        self.pl.update(df_carry)
        df_roll = df.query('mtm_id == 11000') \
            .rename(columns={'plf_loc': 'pl_loc_theta_1', 'plf_krw': 'pl_krw_theta_1'})
        self.pl.update(df_roll)
        df_nwd = df.query('mtm_id == 60000') \
            .rename(columns={'plf_loc': 'pl_loc_res_0', 'plf_krw': 'pl_krw_res_0'})
        self.pl.update(df_nwd)
        df_res = df.query('mtm_id == 70000') \
            .rename(columns={'plf_loc': 'pl_loc_res_1', 'plf_krw': 'pl_krw_res_1'})
        self.pl.update(df_res)

        df = df.query('mtm_id >= 20000 and mtm_id < 50000 and not (mtm_id == 22001 and ccy != "KRW")')  # theta, FX, ND, RE 제외 & 외국채 CS(=0) 제외

        def risk_id_link(df: pd.DataFrame, num_col, id_cols=['ccy', 'fund_code', 'id'], k=4):
            """
            df: 원본 DataFrame
            id_cols: id 역할을 하는 컬럼명 (str or list)
            num_col: 숫자 컬럼명
            k: 뽑을 최대 개수 (default 4)

            return: id_cols + [r0..r{k-1}] 열을 가진 DataFrame
            """
            if isinstance(id_cols, str):
                id_cols = [id_cols]

            def topk(nums):
                arr = sorted(set(nums))[:k]  # 중복 제거 + 정렬 + 최대 k개
                arr += [0] * (k - len(arr))  # 부족하면 0으로 채우기
                return arr

            result = (
                df.groupby(id_cols)[num_col]
                .apply(topk)
                .apply(pd.Series)
                .rename(columns={i: f"{num_col}_{i}" for i in range(k)})
                .reset_index()
            )
            return result

        df_link = risk_id_link(df, 'mtm_id')
        self.pl.update(df_link)

        for ccy in ['loc', 'krw']:
            for i in range(4):
                df_temp = df.merge(df_link.rename(columns={f'mtm_id_{i}': 'mtm_id'}),
                                   on=['ccy', 'fund_code', 'id', 'mtm_id'], how='inner') \
                    .rename(columns={f'plf_{ccy}': f'pl_{ccy}_mtm_{i}'})
                if len(df_temp) > 0:
                    self.pl.update(df_temp.groupby(['ccy', 'fund_code', 'id'])[[f'pl_{ccy}_mtm_{i}']].sum().reset_index())

        for ccy in ['loc', 'krw']:
            self.pl[f'pl_{ccy}_theta'] = self.pl[f'pl_{ccy}_theta_0'].fillna(0) + self.pl[f'pl_{ccy}_theta_1'].fillna(0)
            self.pl[f'pl_{ccy}_mtm'] = self.pl[f'pl_{ccy}_mtm_0'].fillna(0) + self.pl[f'pl_{ccy}_mtm_1'].fillna(0) + \
                                      self.pl[f'pl_{ccy}_mtm_2'].fillna(0) + self.pl[f'pl_{ccy}_mtm_3'].fillna(0)

        self.pl.data = self.pl.data.fillna(0)
        self.pl['pl_loc_res'] = self.pl['pl_loc'] - self.pl['pl_loc_theta'] - self.pl['pl_loc_mtm']
        self.pl['pl_krw_res'] = self.pl['pl_krw'] - self.pl['pl_krw_theta'] - self.pl['pl_krw_mtm'] - self.pl['pl_fx']

        if not self.est_mode:
            # OTC DIFF
            date_list = [self.fsdate, self.yesterday, self.today]
            df_fx = self.mkt.ccy_basic.data.rename(columns={'mkt_value': 'fx_rate', 'risk_id': 'ccy'})
            df_fx['ccy'] = df_fx['ccy'].str[:3]
            df_1 = self.book.gather('book_pl_cum', 'fx_rate', dfs=df_fx, where="date in @date_list")
            df_1['book_pl_cum'] = df_1['book_pl_cum'] * df_1['fx_rate']
            df_1 = df_1.groupby(['date', 'fund_code', 'id'])[['book_pl_cum']].sum().reset_index()
            df_2 = self.book.gather('book_pl_otc', where="date in @date_list")
            df = df_1.merge(df_2, on=['date', 'fund_code', 'id'], how='inner')\
                .rename(columns={'book_pl_cum': 'book_value', 'book_pl_otc': 'otc_value'})
            df['otc_book_diff'] = df['otc_value'] - df['book_value']
            self.otc.update(df)

            # VBOND DIFF
            date_list = [self.fsdate, self.yesterday, self.today]
            df_fx = self.mkt.ccy_basic.data.rename(columns={'mkt_value': 'fx_rate', 'risk_id': 'ccy'})
            df_fx['ccy'] = df_fx['ccy'].str[:3]
            df_1 = self.book.gather('book_pl_cum', 'book_pl_ficc', 'fx_rate', dfs=df_fx, where="date in @date_list")
            df_1['book_pl_cum'] = df_1['book_pl_cum'] * df_1['fx_rate']
            df_1['book_pl_ficc'] = df_1['book_pl_ficc'] * df_1['fx_rate']
            df = df_1[['date', 'fund_code', 'id', 'book_pl_cum', 'book_pl_ficc']]\
                .rename(columns={'book_pl_cum': 'biz_value', 'book_pl_ficc': 'ficc_value'})
            df['biz_ficc_diff'] = df['biz_value'] - df['ficc_value']
            self.vbond.update(df)


class BdsRisk(Dataset):
    '''
    risk_value 는 risk_id 통화 기준 (KRW 변환 X)
    '''

    def __init__(self, today, sdate, edate, fx_update=False):
        super().__init__(pd.DataFrame(
            columns=['fund_code', 'id', 'risk_id', 'risk_value']
        ))
        self.sdate = sdate
        self.edate = edate
        self.today = today
        self.ids = {'date', 'fund_code', 'id', 'risk_id', 'rate_id'}
        self.tables = set()
        self.RH = RiskIdHandler()
        self.fx_update = fx_update

        self.upload({'theta': bds_import.risk_theta(self.sdate, self.edate, fx_update=self.fx_update)})
        self.upload({'raw_delta': bds_import.risk_delta(self.sdate, self.edate)})
        self.upload({'fx_position': bds_import.risk_fx_position(self.sdate, self.edate)})
        self.upload({'fut': bds_import.risk_fut(self.sdate, self.edate)})
        self.upload({'eq': bds_import.risk_eq(self.sdate, self.edate)})

        self.refresh_data(self.today)

    def refresh_data(self, today):
        self.today = today
        self.drain()

        if self.today is None:
            return

        self.theta.update(bds_import.risk_theta_marketrp(today))

        self.update(self.theta.data.query('date == @today'))
        self.update(self.rate_to_risk(self.raw_delta.data.query('date == @today')))
        self.update(self.fx_position.data.query('date == @today'))
        self.update(self.fut_to_risk(self.fut.data.query('date == @today')))
        self.update(self.eq_to_risk(self.eq.data.query('date == @today')))

    def rate_to_risk(self, df):
        return self.RH.transform_risk(df).groupby(['date', 'fund_code', 'id', 'risk_id']).sum().reset_index()

    def fut_to_risk(self, df):
        df['risk_id'] = self.RH.fut_to_risk_id(df['risk_id'])
        return df

    def eq_to_risk(self, df):
        df['risk_id'] = self.RH.eq_to_risk_id(df['risk_id'])
        return df


class BdsMkt(Dataset):
    def __init__(self, yesterday=None, today=None, sdate=None, edate=None, time='closed', fsdate=None):
        super().__init__(pd.DataFrame(
            columns=['risk_id', 'mkt_value']
        ))
        self.today = today
        self.yesterday = yesterday
        self.sdate = sdate
        self.edate = edate
        self.time = time
        self.fsdate = fsdate

        self.ids = {'date', 'time', 'id', 'risk_id', 'rate_id'}
        # self.tables = set()
        self.RH = RiskIdHandler()

        self.upload({'mkt_today': pd.DataFrame(columns=['risk_id', 'mkt_value_today'])})
        self.upload({'mkt_yesterday': pd.DataFrame(columns=['risk_id', 'mkt_value_yesterday'])})

        self.upload({'vrate_close': bds_import.mkt_vrate_close(self.sdate, self.edate)})
        self.upload({'ccy_basic': bds_import.mkt_ccy_basic(self.sdate, self.edate, self.fsdate)})
        self.upload({'fut_close': bds_import.mkt_fut_close(self.sdate, self.edate)})
        self.upload({'eq_close': bds_import.mkt_eq_close(self.sdate, self.edate)})

        self.upload({'vrate_intraday': pd.DataFrame(columns=['time', 'risk_id', 'mkt_value'])})
        self.upload({'fut_intraday': pd.DataFrame(columns=['time', 'risk_id', 'mkt_value'])})
        self.upload({'eq_intraday': pd.DataFrame(columns=['time', 'risk_id', 'mkt_value'])})

        currencies = list(self.RH.risk_ccy_dict)
        rows = []
        for ccy in currencies:
            rows.append({'risk_id': f"{ccy}CR000T0Y", 'mkt_value': 1})
            rows.append({'risk_id': f"{ccy}RL000T0Y", 'mkt_value': 1})
        self.upload({'carry_roll': pd.DataFrame(rows)})

        self.refresh_data(self.yesterday, self.today, self.time)

    def fut_to_risk(self, df):
        df['risk_id'] = self.RH.fut_to_risk_id(df['risk_id'])
        return df

    def eq_to_risk(self, df):
        df['risk_id'] = self.RH.eq_to_risk_id(df['risk_id'])
        return df

    def refresh_data(self, yesterday, today, time):
        self.yesterday = yesterday
        self.today = today
        self.time = time
        self.drain()
        self.mkt_today.drain()
        self.mkt_yesterday.drain()
        if (self.yesterday is None) or (self.today is None) or (self.time is None):
            return

        self.mkt_today.update(self.ccy_basic.data.query('date == @today')
                              .rename(columns={'mkt_value': 'mkt_value_today'}))
        self.mkt_yesterday.update(self.RH.transform_mkt(self.vrate_close.data.query('date == @yesterday'))
                                  .rename(columns={'mkt_value': 'mkt_value_yesterday'}))
        self.mkt_yesterday.update(self.ccy_basic.data.query('date == @yesterday')
                                  .rename(columns={'mkt_value': 'mkt_value_yesterday'}))
        self.mkt_yesterday.update(self.fut_to_risk(self.fut_close.data.query('date == @yesterday'))
                                  .rename(columns={'mkt_value': 'mkt_value_yesterday'}))
        self.mkt_yesterday.update(self.eq_to_risk(self.eq_close.data.query('date == @yesterday'))
                                  .rename(columns={'mkt_value': 'mkt_value_yesterday'}))

        if self.time == 'closed':
            self.mkt_today.update(self.RH.transform_mkt(self.vrate_close.data.query('date == @today'))
                                  .rename(columns={'mkt_value': 'mkt_value_today'}))
            self.mkt_today.update(self.fut_to_risk(self.fut_close.data.query('date == @today'))
                                      .rename(columns={'mkt_value': 'mkt_value_today'}))
            self.mkt_today.update(self.eq_to_risk(self.eq_close.data.query('date == @today'))
                                      .rename(columns={'mkt_value': 'mkt_value_today'}))

        elif self.time != 'pre_market':
            self.mkt_today.update(self.vrate_intraday.data.query('time == @time')
                                  .rename(columns={'mkt_value': 'mkt_value_today'}))
            self.mkt_today.update(self.fut_to_risk(self.fut_intraday.data.query('time == @time'))
                                  .rename(columns={'mkt_value': 'mkt_value_today'}))
            self.mkt_today.update(self.eq_to_risk(self.eq_intraday.data.query('time == @time'))
                                  .rename(columns={'mkt_value': 'mkt_value_today'}))


        df = self.gather('mkt_value_today', 'mkt_value_yesterday', how='outer')
        df['mkt_value'] = (df['mkt_value_today'] - df['mkt_value_yesterday']).fillna(0)
        self.update(df)
        self.update(self.carry_roll.data)


class BdsBook(Dataset):
    def __init__(self, yesterday, today, sdate, edate, fsdate, est_mode=False):
        super().__init__(pd.DataFrame(
            columns=['fund_code', 'id', 'ccy', 'book_pl']
        ))
        self.sdate = sdate
        self.edate = edate
        self.today = today
        self.yesterday = yesterday
        self.fsdate = fsdate
        self.est_mode = est_mode

        self.ids = {'date', 'fund_code', 'id', 'ccy'}
        self.tables = set()
        self.upload({'data_otc': pd.DataFrame(columns=['fund_code', 'id', 'otc_pl'])})

        if not self.est_mode:
            self.upload({'pl_daily': bds_import.book_pl_daily(self.sdate, self.edate, self.fsdate)})
            self.upload({'pl_cum': bds_import.book_pl_cum(self.sdate, self.edate, self.fsdate)})
            self.upload({'pl_otc': bds_import.book_pl_otc(self.sdate, self.edate, self.fsdate)})
            self.upload({'pl_vbond': bds_import.book_pl_vbond(self.sdate, self.edate, self.fsdate)})

            self.refresh_data(self.yesterday, self.today)

    def refresh_data(self, yesterday, today):
        self.today = today
        self.yesterday = yesterday
        self.drain()
        if (self.yesterday is None) or (self.today is None) or self.est_mode:
            return

        df_1 = self.pl_daily.data.query('date > @yesterday and date <= @today')
        df_1 = df_1.groupby(['fund_code', 'id', 'ccy']).sum().reset_index()
        df_1['book_pl'] = df_1['book_pl_daily']
        df_1 = df_1[['fund_code', 'id', 'ccy', 'book_pl']]
        df_1 = df_1[df_1['book_pl'] != 0]

        df_2 = self.pl_cum.data.query('date in (@yesterday, @today)')
        df_2 = df_2.pivot(index=['fund_code', 'id', 'ccy'], columns='date', values='book_pl_cum').fillna(0)
        df_2 = df_2.dropna(how='all').fillna(0)
        df_2['book_pl'] = df_2[today] - df_2[yesterday]
        df_2 = df_2.reset_index()[['fund_code', 'id', 'ccy', 'book_pl']]
        df_2 = df_2[df_2['book_pl'] != 0]

        df = pd.merge(df_1, df_2, on=['fund_code', 'id', 'ccy'], how='outer').fillna(0)
        df['book_pl'] = df['book_pl_x'] + df['book_pl_y']

        self.update(df)

        df_3 = self.pl_otc.data.query('date in (@yesterday, @today)')
        df_3 = df_3.pivot(index=['fund_code', 'id'], columns='date', values='book_pl_otc').fillna(0)
        df_3 = df_3.dropna(how='all').fillna(0)
        df_3['otc_pl'] = df_3[today] - df_3[yesterday]
        df_3 = df_3.reset_index()[['fund_code', 'id', 'otc_pl']]
        self.data_otc.update(df_3)


class BdsInfo(Dataset):
    def __init__(self, sdate, edate, fsdate):
        super().__init__(pd.DataFrame(
            columns=['id', 'sector', 'type', 'asset_name', 'id_ccy']
        ))
        self.sdate = sdate
        self.edate = edate
        self.fsdate = fsdate

        self.ids = {'id'}
        self.tables = set()

        self.upload({'bond': bds_import.info_bond(self.sdate, self.edate)})
        self.upload({'fx_fwd': bds_import.info_fx_fwd(self.fsdate)})
        self.upload({'swap': bds_import.info_swap(self.fsdate)})
        self.upload({'eqty': bds_import.info_eqty(self.sdate, self.edate)})
        self.upload({'funding': bds_import.info_funding(self.sdate, self.edate, self.fsdate)})
        self.upload({'fee': bds_import.info_fee(self.sdate, self.edate)})
        self.upload({'cp_funding': bds_import.info_cp_funding()})

        fx_types = ['SPOT', 'FSET', 'FUND']
        ccys = ['USD', 'EUR', 'GBP', 'CHF', 'JPY', 'CNH', 'HKD']
        # 'CUSTOMERRP', 'FUNDING_HOUSE', 'CCP_ADJ']
        rows = []
        for type in fx_types:
            for ccy in ccys:
                rows.append({'id': 'FX'+ccy+type, 'sector': 'FX'+ccy+type, 'type': 'FX'+type, 'asset_name': '현물환', 'id_ccy': ccy})

        for ccy in ccys + ['KRW']:
            rows.append({'id': 'CUSTOMERRP'+ccy, 'sector': 'CUSTOMERRP', 'type': 'FUNDING', 'asset_name': f'대고객RP({ccy})', 'id_ccy': ccy})
        rows.append({'id': 'FUNDING_HOUSE', 'sector': 'FUNDING_HOUSE', 'type': 'INTERNAL', 'asset_name': '본지점자금', 'id_ccy': 'KRW'})
        rows.append({'id': 'CCP_ADJ', 'sector': 'CCP_ADJ', 'type': 'INTERNAL', 'asset_name': 'CCP조정이자', 'id_ccy': 'KRW'})
        self.upload({'etc': pd.DataFrame(rows)})

        self.refresh_data(self.sdate)

    def refresh_data(self, sdate=None):
        self.drain()
        self.update(self.bond.data)
        self.update(self.fx_fwd.data)
        self.update(self.swap.data)
        self.update(self.eqty.data)
        self.update(self.funding.data)
        self.update(self.fee.data)
        self.update(self.cp_funding.data)
        self.update(self.etc.data)


class BdsDeal(Dataset):
    def __init__(self, yesterday, today, sdate, edate, est_mode=False):
        super().__init__(pd.DataFrame(
            columns=['fund_code', 'id', 'ccy', 'newdeal']
        ))
        self.sdate = sdate
        self.edate = edate
        self.today = today
        self.yesterday = yesterday
        self.est_mode = est_mode

        self.ids = {'date', 'fund_code', 'id', 'ccy'}
        self.tables = set()

        if not self.est_mode:
            self.upload({'newdeal': bds_import.deal_newdeal(self.sdate+1, self.edate)})

            self.refresh_data(self.yesterday, self.today)

    def refresh_data(self, yesterday, today):
        self.today = today
        self.yesterday = yesterday
        self.drain()
        if (self.yesterday is None) or (self.today is None) or self.est_mode:
            return
        df_1 = self.newdeal.data.query('date > @yesterday and date <= @today')
        df_1 = df_1.groupby(['fund_code', 'id', 'ccy']).sum().reset_index().fillna(0)
        df_1 = df_1[df_1['newdeal'] != 0]

        self.update(df_1)
