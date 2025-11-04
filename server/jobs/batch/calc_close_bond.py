import server
from server.db.query_pkg.fic_close_main import FicCloseMain
from server.db.query_pkg.test_mh import TEST_MH
from server.db.query_pkg.test_sjh import TEST_SJH

from server.jobs.batch.task import Task
from server.lib import market_data
from server.lib.sub_module import easily_used
from server.db.ficc_sql import read_sql, execute
import pandas as pd
import numpy as np

class CalcCloseBond(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def fix_repo_accrued(self):
        """
        기관간 RP 미지급금 이자

        :return:
        """

        # 1. 기관간 RP 거래 (BizOne)
        df_repo = TEST_SJH().rp_accured_interest_amount(self.close_date)

        if len(df_repo) == 0:
            return

        # 2. 기존 bond_book
        df_bond_book = easily_used.get_repo_book(self.close_date)

        # 3. 기존 repo booking 제거
        for bond_code in df_repo["bond_code"].to_list():
            query = f'''
            delete from fic_bond_book
            where bond_code = '{bond_code}' 
            and tdate = '{self.close_date}'
            '''
            execute(query)

        # 4. 기관간 RP 데이터 insert
        df = df_bond_book[df_bond_book["bond_code"].isin(df_repo["bond_code"])].reset_index(drop=True)
        df = pd.merge(left=df, right=df_repo, on="bond_code", how="left")

        df["eval_int"] = df["frcr_tday_deal_prls_amt"] * (-1)
        df["eval_amt"] = df["eval_clean"] + df["eval_int"]

        df["eval_pl_int"] = df["eval_int"] - df["book_int"]
        df["eval_pl"] = df["eval_amt"] - df["book_amt"]

        server.lib.easily_used.insert_many("FIC_BOND_BOOK", df[df_bond_book.columns])

    def fix_repo_payed(self):
        """
        기관간 RP 매도 이자

        :return:
        """

        # 전일자
        date_cls = easily_used.get_date_cls("KRW")
        last_date = date_cls.day_add(pd.to_datetime(self.close_date), -1).strftime('%Y%m%d')

        # 1. 기관간 RP 매도이자 거래 (BizOne)
        df_repo = TEST_SJH().rp_payed_interest_amount(self.close_date)

        if len(df_repo) == 0:
            return

        # 2. 기존 bond_book
        df_bond_book = easily_used.get_bond_book(last_date)

        # 3. 외화 RP 정보
        query = f'''
        select * from fic_bond_info
        where 1=1
        and asset_type = 11
        and mty_date >= '{self.close_date}'
        -- and issue_date <= '{self.close_date}'  -- 선매출 채권인 경우가 있음
        '''
        df = read_sql(query)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        df_rp_info = df.copy()

        # 4. 기존 repo booking 제거
        for bond_code in df_rp_info["bond_code"].to_list():

            query = f'''
            delete from fic_cash_flow
            where 1=1
            and cparty_code = '{bond_code}' 
            and tdate = '{self.close_date}' 
            '''
            execute(query)

            query = f'''
            delete from fic_ccy_trade
            where 1=1
            and cparty_code = '{bond_code}' 
            and tdate = '{self.close_date}' 
            '''
            execute(query)

            # 전일자 데이터 엎어치기
            query = f'''
            update fic_bond_book
            set (trd_pl_int, trd_pl) = (
                select TRD_PL_INT, TRD_PL
                FROM fic_bond_book
                where 1=1
                and tdate = '{last_date}' 
                and bond_code = '{bond_code}' 
            )
            where 1=1
            and bond_code = '{bond_code}' 
            and tdate = '{self.close_date}' 
            '''
            execute(query)

        # 5. 기관간 RP 매도 이자 거래 (BizOne)
        for _, rows in df_repo.iterrows():

            bond_code = rows["bond_code"]
            ccy = rows["repo_tr_crcd"]
            int_amt = rows["frcr_tday_deal_prls_amt"] * (-1)

            # 5-1. cash_flow 업데이트
            query = f'''
            select max(deal_seq) as deal_seq
            from fic_cash_flow
            WHERE tdate = '{self.close_date}' 
            and fund_code = 'RP998'
            '''
            df = read_sql(query)
            deal_seq = 0 if df["DEAL_SEQ"].values[0] is None else df["DEAL_SEQ"].values[0]

            query = f'''
            INSERT INTO fic_cash_flow VALUES (
            {deal_seq+1}, '{self.close_date}', '{ccy}', {int_amt}, '{bond_code}',
            'USD Corp Repo', 'RP998', 'bond_cpn', 1
            )
            '''
            execute(query)

            fx_rate = market_data.get_rate(self.close_date, "KRW"+ccy, is_ccy_basic=True)
            sell_buy = 1 if int_amt > 0 else -1

            # 5-2. ccy_trade 업데이트
            query = f'''
            select max(deal_seq) as deal_seq
            from fic_ccy_trade
            WHERE tdate = '{self.close_date}' 
            and fund_code = 'RP998'
            '''
            df = read_sql(query)
            deal_seq = 0 if df["DEAL_SEQ"].values[0] is None else df["DEAL_SEQ"].values[0]

            query = f'''
            INSERT INTO fic_ccy_trade VALUES (
            {deal_seq + 1}, '{self.close_date}', 'KRW', '{ccy}', 
            {sell_buy}, '{self.close_date}', {int_amt}, {fx_rate},
            {int_amt*fx_rate}, '{bond_code}', '외화기관간 Repo', 'RP998', '{'RP998@KRWUSD@'+self.close_date}', 's', 2
            )
            '''
            execute(query)

            # 5-3. bond_book 업데이트
            try:
                trd_pl = df_bond_book.loc[df_bond_book["bond_code"] == bond_code, "trd_pl"].values[0]
                trd_pl_int = df_bond_book.loc[df_bond_book["bond_code"] == bond_code, "trd_pl_int"].values[0]
            except:
                continue

            trd_pl = 0 if np.isnan(trd_pl) else trd_pl
            trd_pl_int = 0 if np.isnan(trd_pl_int) else trd_pl_int

            query = f'''
            update fic_bond_book
            set trd_pl = {trd_pl}, trd_pl_int = {trd_pl_int}
            where 1=1
            and tdate = '{self.close_date}'
            and bond_code = '{bond_code}'
            '''
            execute(query)

    def ccy_bond_close(self):
        FicCloseMain().ccy_bond_close(self.close_date, "KRW", 352, "ALL", "ALL")

    def calc_fvoci_bond(self):
        TEST_MH().calc_fvoci_bond(self.close_date)

    def run(self, **kwargs):
        super().run()
        try:

            self.ccy_bond_close()
            self.fix_repo_accrued()
            self.fix_repo_payed()
            self.calc_fvoci_bond()

        except Exception as e:
            self.fail(e)
        self.success()
