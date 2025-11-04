from server.jobs.batch.task import Task
from server.lib.excel import book_report_funcs
from tqdm import tqdm
import warnings
import pandas as pd

warnings.filterwarnings("ignore", message="pandas only supports SQLAlchemy")
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=pd.errors.SettingWithCopyWarning)


class UploadBondReportData(Task):

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)
        self.list_tdate = book_report_funcs.get_book_flow_date_list(close_date)

    def upload_bond_report_data(self, is_refresh_all=False, t_date=None):
        """
        Book 레포트 개별 섹터 페이지 관련 데이터 업데이트

        1. is_refresh_all , 모든일자 재생성 , 이 경우 t_date가 존재해도 모든일자 재생성
        2. t_date , 해당일자만 재생성

        :param refresh_date:
        :param is_refresh: True(해당일자에 해당 되는 데이터 전부 재생성) , False(해당일자에 존재하지 않는 데이터만 생성)
        :return:
        """

        if is_refresh_all:
            refresh_date = self.list_tdate

            # 1. 개별 섹터 페이지 관련 데이터 업데이트(가장 기본이 되는 데이터)
            for t_date in tqdm(self.list_tdate):
                book_report_funcs.set_book_report_data(t_date, is_refresh=True if t_date in refresh_date else False)
                book_report_funcs.set_tenor_metrix(t_date)

        else:
            refresh_date = list()

            if t_date is None:
                # 1. 개별 섹터 페이지 관련 데이터 업데이트(가장 기본이 되는 데이터)
                for t_date in tqdm(self.list_tdate):
                    book_report_funcs.set_book_report_data(t_date, is_refresh=True if t_date in refresh_date else False)
                    book_report_funcs.set_tenor_metrix(t_date)
            else:
                book_report_funcs.set_book_report_data(t_date, is_refresh=True)
                book_report_funcs.set_tenor_metrix(t_date)

        # 2. Tenor Metrix 페이지 관련 데이터 업데이트
        for tdate in self.list_tdate:
            book_report_funcs.set_tenor_metrix(tdate)

        # 3. Book Flow 페이지 관련 데이터 업데이트
        for tdate in self.list_tdate:
            book_report_funcs.set_book_flow(tdate)

    def run(self, **kwargs):
        super().run()

        try:
            self.upload_bond_report_data()

        except Exception as e:
            self.fail(e)

        self.success()
