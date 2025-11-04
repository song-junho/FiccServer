from server.lib.excel import book_report_funcs
from tqdm import tqdm
import pandas as pd
from server.jobs.apis import bond_report
from server.jobs.batch.task import Task
import xlwings as xw
import numpy as np
import win32com.client as win32
from server.db.ficc_mongo_db import FiccMongoDB
from server.lib import easily_used

class ExcelBondReport(Task):

    def __init__(self, logger, close_date, ex_date):

        super().__init__(logger, close_date, self.__class__.__name__)

        self.wb = xw.Book(r'C:\Program Files\채권\test_report.xlsx')

        self.close_date = close_date
        self.ex_date = ex_date

        self.list_tdate = book_report_funcs.get_book_flow_date_list(close_date)

        self.dict_t = book_report_funcs.create_notion_chg(self.close_date, self.ex_date)

    def get_data(self, sector_nm, list_tdate):
        """
        Book Flow 를 생성하기 위한 재구조화 데이터
        :param sector_nm:
        :param list_tdate:
        :return:
        """

        cls_mongo_db = FiccMongoDB()
        cls_mongo_db.set_db('FiccReport')
        cls_mongo_db.set_collection('BookReport')

        q_ = list()
        # 평가일 데이터
        df_flow = book_report_funcs.get_df_port_flow(list_tdate[0])
        std_val = df_flow[df_flow['sector_nm'] == sector_nm]['val'].to_list()
        q_.append(np.array(std_val))

        for tdate in list_tdate[1:]:
            df_flow = book_report_funcs.get_df_port_flow(tdate)
            list_val = df_flow[df_flow['sector_nm'] == sector_nm]['val'].to_list()

            q_.append(np.array(std_val) - np.array(list_val))

        return pd.DataFrame(q_).T.values

    def create_sector_sheet(self, sector_nm=None, data_refesh=False):

        # data를 다시 설정하고 시트 업데이트
        if data_refesh:
            book_report_funcs.set_book_report_data(self.close_date, is_refresh=True, list_group_name=[sector_nm])

        dict_t = self.dict_t

        # DB(mongo) 내에 sector_nm이 없는 경우 pass
        if sector_nm not in dict_t['sector'].keys():
            if sector_nm in ['국채_매수', '국채_매도']:
                pass
            else:
                print(sector_nm , '데이터 없음')
                return

        table_nm, table_data = sector_nm, dict_t['sector'][sector_nm]

        if table_data['raw'] is None:

            const = win32.constants
            if sector_nm == "국채_매도":
                return 0
            ws = self.wb.sheets[table_nm.replace('/', '')]
            bond_report.reset_sheet(ws)
            ws['B4'].value = table_nm + '- 개별'
            ws['B4'].api.HorizontalAlignment = const.xlLeft
            ws['B4'].api.Font.Bold = True

            ws.api.PageSetup.PrintArea = 'B2:W44'

            return

        # 1)계층 그룹 테이블, 2)개별 채권 테이블 페이지 출력
        for table_type in ['hierarchy_group', 'raw']:

            # 발행사 그룹 테이블이 첫 테이블이니 reset_on = True
            if (table_nm != '국채_매도') and (table_type == 'hierarchy_group'):
                reset_on = True
            else:
                reset_on = False

            if (table_nm == '전환/교환사채') and (table_type == 'hierarchy_group'):
                continue
            elif (table_nm == '전환/교환사채') and (table_type == 'raw'):
                reset_on = True

            bond_report.create_excel_bond_report_sheet(file_path=r'C:\Program Files\채권\test_report.xlsx'
                           , sheet_name=table_nm
                           , table_data=table_data  # dataframe 으로 변환해서 전달
                           , table_type=table_type
                           , table_name=table_nm
                           , ex_date=self.ex_date
                           , close_date=self.close_date
                           , reset_on=reset_on
                           )
        print(table_nm, '  |  FINISH!')

    def create_book_flow_sheet(self):

        ws = self.wb.sheets['book_flow']

        # 평가 및 기준일자 세팅
        ws.range("AC1").value = pd.to_datetime(self.ex_date).strftime('%Y-%m-%d')
        ws.range("AC2").value = pd.to_datetime(self.close_date).strftime('%Y-%m-%d')

        dict_loc = {
            "총계": ["D6", "D8"]
            , "국채_매수": ["D17", "D19"]
            , "국채_매도": ["D28", "D30"]
            , "공사채": ["D39", "D41"]

            , "카드채": ["N6", "N8"]
            , "캐피탈채": ["N17", "N19"]
            , "증권채": ["N28", "N30"]
            , "회사채": ["N39", "N41"]

            , "후순위/사모": ["X6", "X8"]
            , "FRN": ["X17", "X19"]
            , "유동화": ["X28", "X30"]
            , "CP/STB": ["X39", "X41"]
        }

        list_loc = \
            [["F5", "G5", "H5", "I5", "J5"]
                , ["P5", "Q5", "R5", "S5", "T5"]
                , ["Z5", "AA5", "AB5", "AC5", "AD5"]]

        list_group_name = book_report_funcs.LIST_GROUP_NAME
        list_group_name.insert(0, "총계")

        for locs in list_loc:
            for i, tdate in enumerate(self.list_tdate[2:]):
                tdate = tdate[:4] + "-" + tdate[4:6]
                ws.range(locs[i]).value = tdate

        for sector_nm in list_group_name:

            if sector_nm in ['전환/교환사채']:
                continue

            flow_table = self.get_data(sector_nm, self.list_tdate)

            ws.range(dict_loc[sector_nm][0]).value = flow_table

    def create_tenor_metrix_sheet(self):

        ws = self.wb.sheets['tenor_metrix']

        # 평가 및 기준일자 세팅
        ws.range("AF1").value = pd.to_datetime(self.ex_date).strftime('%Y-%m-%d')
        ws.range("AF2").value = pd.to_datetime(self.close_date).strftime('%Y-%m-%d')

        dict_loc = {
            "notional": ["C5"]
            , "credit_sprd": ["C23"]
            , "credit_sprd_tr_6m": ["C41"]
            , "credit_sprd_tr_1y": ["C59"]

            , "dv01": ["S5"]
            , "swap_sprd": ["S23"]
            , "swap_sprd_tr_6m": ["S41"]
            , "swap_sprd_tr_1y": ["S59"]

        }

        for data_type in dict_loc.keys():
            tenor_metrix = pd.DataFrame(self.dict_t['tenor_metrix'][data_type]).values

            ws.range(dict_loc[data_type][0]).value = tenor_metrix

    def ytm_count(self):
        qeury = f"""
            select *
            from INFOMAX_BOND_BOOK_YTM
            where tdate = '{self.close_date}'
        """
        df = easily_used.request_query(qeury)
        return len(df)

    def check_ytm_data(self):
        df_book = easily_used.get_bond_book(self.close_date)
        book_cnt = len((set(df_book['bond_code'].to_list())))

        ytm_cnt = self.ytm_count()

        res = True if ytm_cnt == book_cnt else False
        if res is False:
            raise RuntimeError('check INFOMAX_BOND_BOOK_YTM data')
            return False
        return True

    def create_report(self):

        """
        Book 레포트 개별 섹터 페이지 관련 데이터 업데이트

        :param sheet_nm: 특정 시트만 생성하고 싶을시 진행
        :return:
        """

        # Book Flow sheet 생성
        self.create_book_flow_sheet()

        # Tenor Metix sheet 생성
        self.create_tenor_metrix_sheet()

        # 개별 섹터 sheet 생성
        for table_nm in tqdm(self.dict_t['sector'].keys()):
            self.create_sector_sheet(sector_nm=table_nm)

    def run(self, **kwargs):
        super().run()

        try:
            self.check_ytm_data()
            self.create_report()

        except Exception as e:
            self.fail(e)

        self.success()
