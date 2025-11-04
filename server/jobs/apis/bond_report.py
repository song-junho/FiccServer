from server.lib.excel import table_foramt_config
from server.lib.excel.excel_control import XlDataFrameDisplayer, XlDataFrameDisplayType, XlRangeDisplayer
import xlwings as xw
import pandas as pd
import pickle
import win32com.client as win32
from server.lib.excel import book_report_funcs
import time

const = win32.constants


COLUMN_LIST = {
    'raw': ['bond_name', 'issue_date', 'mty_date', 'asset_holder', 'credit_grade', 'cpn_rate', 'notional',
       'dv01', 'duration', 'ytm_m3', 'ytm', 'ytm_chg_1d', 'credit_sprd',
       'credit_sprd_chg_1d', 'credit_sprd_tr_6m', 'credit_sprd_tr_1y',
       'swap_sprd', 'swap_sprd_tr_6m', 'swap_sprd_tr_1y', 'swap_sprd_chg_1d',
       'swap_sprd_chg_1w', 'swap_sprd_chg_1m', 'swap_sprd_chg_3m']

    , '국채_매수': ['bond_name', 'issue_date', 'mty_date', 'credit_grade', 'cpn_rate', 'notional',
       'dv01', 'duration', 'ytm_m3', 'ytm', 'ytm_chg_1d', 'credit_sprd',
       'credit_sprd_chg_1d', 'credit_sprd_tr_6m', 'credit_sprd_tr_1y',
       'swap_sprd', 'swap_sprd_tr_6m', 'swap_sprd_tr_1y', 'swap_sprd_chg_1d',
       'swap_sprd_chg_1w', 'swap_sprd_chg_1m', 'swap_sprd_chg_3m']

    , '국채_매도': ['bond_name', 'issue_date', 'mty_date', 'slb_date_b', 'credit_grade', 'cpn_rate', 'notional',
       'dv01', 'duration', 'ytm_m3', 'ytm', 'ytm_chg_1d', 'credit_sprd',
       'credit_sprd_chg_1d', 'credit_sprd_tr_6m', 'credit_sprd_tr_1y',
       'swap_sprd', 'swap_sprd_tr_6m', 'swap_sprd_tr_1y', 'swap_sprd_chg_1d',
       'swap_sprd_chg_1w', 'swap_sprd_chg_1m', 'swap_sprd_chg_3m']

    # ABS, CP/STB, FRN 은 별도 칼럼
    , 'FRN': ['bond_name', 'issue_date', 'mty_date', 'credit_grade', 'base_rate_nm', 'add_margin', 'notional',
       'dv01', 'duration', 'ytm_m3', 'ytm', 'ytm_chg_1d', 'credit_sprd',
       'credit_sprd_chg_1d', 'credit_sprd_tr_6m', 'credit_sprd_tr_1y',
       'swap_sprd', 'swap_sprd_tr_6m', 'swap_sprd_tr_1y', 'swap_sprd_chg_1d',
       'swap_sprd_chg_1w', 'swap_sprd_chg_1m', 'swap_sprd_chg_3m']

    ,'후순위/사모': ['bond_name', 'issue_type', 'issue_date', 'mty_date', 'credit_grade', 'cpn_rate', 'notional',
           'dv01', 'duration', 'subordinate_bm_spread', 'ytm_m3', 'ytm', 'ytm_chg_1d', 'credit_sprd',
           'credit_sprd_chg_1d', 'credit_sprd_tr_6m', 'credit_sprd_tr_1y',
           'swap_sprd', 'swap_sprd_tr_6m', 'swap_sprd_tr_1y', 'swap_sprd_chg_1d',
           'swap_sprd_chg_1w', 'swap_sprd_chg_1m', 'swap_sprd_chg_3m']

    , '유동화': ['bond_name', 'issue_type', 'u_asset_type', 'asset_holder', 'issue_date', 'mty_date', 'term_opt_type', 'credit_grade', 'base_rate_nm', 'add_margin', 'cpn_rate', 'notional',
       'dv01', 'duration', 'ytm_m3', 'ytm', 'ytm_chg_1d', 'credit_sprd',
       'credit_sprd_chg_1d',
       'swap_sprd', 'swap_sprd_chg_1d',
       'swap_sprd_chg_1w', 'swap_sprd_chg_1m', 'swap_sprd_chg_3m']

    , 'CP/STB': ['bond_name', 'u_asset_type', 'asset_holder', 'issue_date', 'mty_date', 'credit_grade', 'notional',
       'dv01', 'duration', 'cp_ytm', 'ytm', 'ytm_chg_1d', 'credit_sprd',
       'credit_sprd_chg_1d',
       'swap_sprd', 'swap_sprd_chg_1d',
       'swap_sprd_chg_1w', 'swap_sprd_chg_1m', 'swap_sprd_chg_3m']

    , '전환/교환사채':['bond_name', 'issue_date', 'mty_date', 'credit_grade', 'seniority', 'issue_type', 'cpn_rate', 'notional', 'dv01', 'conv_price', 'conv_start_date', 'conv_end_date', 'next_call_date', 'next_put_date', 'kap_price', 'kap_price_chg', 'eqty_price', 'eqty_price_chg']

    , 'issuer_group': ['issuer_nm', 'notional', 'notional_chg', 'dv01', 'duration', 'ytm',
       'credit_sprd', 'swap_sprd', 'swap_sprd_tr_6m', 'swap_sprd_tr_1y', '3M',
       '6M', '9M', '1Y', '18M', '2Y', '30M', '3Y', '4Y', '5Y', '7Y', '10Y',
       '20Y']

    , 'sector_group': ['sector_nm', 'notional', 'notional_chg', 'dv01', 'duration', 'ytm',
                       'credit_sprd', 'swap_sprd', 'swap_sprd_tr_6m', 'swap_sprd_tr_1y', '3M',
                       '6M', '9M', '1Y', '18M', '2Y', '30M', '3Y', '4Y', '5Y', '7Y', '10Y',
                       '20Y']

    , 'hierarchy_group': ['std_col', 'notional', 'notional_chg', 'dv01', 'duration', 'ytm',
                               'credit_sprd', 'swap_sprd', 'swap_sprd_tr_6m', 'swap_sprd_tr_1y', '3M',
                               '6M', '9M', '1Y', '18M', '2Y', '30M', '3Y', '4Y', '5Y', '7Y', '10Y',
                               '20Y']

    , 'hierarchy_group_STB': ['std_col', 'notional', 'notional_chg', 'dv01', 'duration', 'ytm',
                                   'credit_sprd', 'swap_sprd', 'swap_sprd_tr_6m', 'swap_sprd_tr_1y', '1W', '2W', '3W', '1M', '2M', '3M',
                                   '6M', '9M', '1Y', '18M', '2Y']
}

def get_end_row_num(ws):

    res = 0

    list_B_value = ws.range('B2:B1000').value  # B칼럼 value

    for i, B_value in enumerate(list_B_value):

        if B_value is None:

            if list_B_value[i + 3] is None:
                res = i+2  # 인덱스 미스 매칭 보정 + 그림이 확대되는 경우 row가 늘어나는것을 감안
                break
            else:
                continue

    return res

def reset_sheet(ws):

    reset_range = 'A1:BB500'

    # 전체 사진 초기화
    for shape in ws.shapes:
        shape.delete()

    # 프린트 영역 초기화
    ws.api.PageSetup.PrintArea = ""

    # 전체 테두리 초기화
    ws.range(reset_range).api.Borders.LineStyle = None

    # format 초기화
    ws.range(reset_range).api.NumberFormat = ''

    # 색상 초기화
    ws.range(reset_range).color = (255, 255, 255)

    # ROw 너비 초기화
    ws.api.Rows.RowHeight = 18
    ws.api.Columns.ColumnWidth = 8

    # 데이터 초기화
    ws.range(reset_range).value = ''

    ws.range(reset_range).api.Font.Bold = False

def create_excel_bond_report_sheet(file_path, sheet_name, table_data, table_type, table_name, ex_date, close_date, reset_on=True):

    df = pd.DataFrame(table_data[table_type])

    wb = xw.Book(file_path)

    # if '국채' in sheet_name:
    #     sheet_name = '국채'

    ws = wb.sheets['국채' if '국채' in sheet_name else sheet_name.replace('/', '')]

    # Sheet 내 연속 테이블 만들기 설정
    if reset_on:
        start_cell = 'B4'

        reset_sheet(ws)

        if sheet_name == '전환/교환사채':

            # 전일자, 평가일자 기입
            ws.range('R2').value = '전일'
            ws.range('R3').value = '평가일'
            ws.range('S2').value = pd.to_datetime(ex_date).strftime('%Y-%m-%d')
            ws.range('S3').value = pd.to_datetime(close_date).strftime('%Y-%m-%d')

            XlRangeDisplayer().range_border_normal(ws.range('R2:S3'), 'THIN')
            ws.range('R2:S3').api.HorizontalAlignment = -4108

        elif sheet_name == 'CP/STB':

            # 전일자, 평가일자 기입
            ws.range('U2').value = '전일'
            ws.range('U3').value = '평가일'
            ws.range('V2').value = pd.to_datetime(ex_date).strftime('%Y-%m-%d')
            ws.range('V3').value = pd.to_datetime(close_date).strftime('%Y-%m-%d')

            XlRangeDisplayer().range_border_normal(ws.range('U2:V3'), 'THIN')
            ws.range('U2:V3').api.HorizontalAlignment = -4108

        else:
            # 전일자, 평가일자 기입
            ws.range('W2').value = '전일'
            ws.range('W3').value = '평가일'
            ws.range('X2').value = pd.to_datetime(ex_date).strftime('%Y-%m-%d')
            ws.range('X3').value = pd.to_datetime(close_date).strftime('%Y-%m-%d')

            XlRangeDisplayer().range_border_normal(ws.range('W2:X3'), 'THIN')
            ws.range('W2:X3').api.HorizontalAlignment = -4108

    else:

        sheet_end_row_num = get_end_row_num(ws)  # sheet 에서 가장 마지막 데이터 row 출력
        table_start_row = sheet_end_row_num + 3  # 마지막 row에서 3칸 밑에서 시작
        start_cell = 'B' + str(table_start_row)

    # table_name
    if table_type == 'raw':
        table_name += '- 개별'
    elif table_type == 'issuer_group':
        table_name += '- 발행사별'
    elif table_type == 'sector_group':
        table_name += '- 섹터별'
    elif table_type == 'hierarchy_group':
        table_name += '- 그룹별'

    ws[start_cell].value = table_name
    ws[start_cell].api.HorizontalAlignment = const.xlLeft
    ws[start_cell].api.Font.Bold = True

    # set display range
    table_start_range = 'B' + str(int(start_cell[1:])+1)
    named_range = ws.range(table_start_range)

    # set display format
    display_type = XlDataFrameDisplayType()
    display_type.set_format(table_foramt_config.bond_report_format)
    display_type.summary = True

    # make displayer class and set dataframe, display format
    displayer = XlDataFrameDisplayer()
    displayer.is_hierarchy_group = True if table_type == 'hierarchy_group' else False
    displayer.set_display_type(display_type)

    # column_list 세팅
    if table_type == 'raw':
        if sheet_name in ['국채_매수', '국채_매도', 'FRN', '유동화', 'CP/STB', '전환/교환사채', '후순위/사모']:
            display_column_list = COLUMN_LIST[sheet_name]
        else:
            display_column_list = COLUMN_LIST[table_type]
    else:
        if sheet_name in ['CP/STB']:
            display_column_list = COLUMN_LIST['hierarchy_group_STB']
        else:
            display_column_list = COLUMN_LIST[table_type]

    displayer.set_dataframe(df.reset_index(drop=True).reindex(columns=display_column_list))

    # dispaly dataframe to excel
    displayer.display_dataframe(named_range)

    # 사진 복사
    if (table_type == 'hierarchy_group') & ('국채_매도' not in table_name) & (sheet_name != 'CP/STB'):

        ws.range('A1').column_width = 10
        ws.range('Y1').column_width = 1

        copy_range = ws.range(f"A2:Y{get_end_row_num(ws)+1}")

        # 최대 10번만 반복
        for i in range(10):
            copy_range.api.CopyPicture(Appearance=1, Format=1)
            time.sleep(0.5)
            try:
                ws.api.Paste(Destination=ws.range('AA2').api)
                break
            except:
                continue

    elif sheet_name == '전환/교환사채':

        ws.range('A1').column_width = 10
        ws.range('T1').column_width = 1

        copy_range = ws.range(f"A2:T{get_end_row_num(ws)+1}")

        # 최대 10번만 반복
        for i in range(10):
            copy_range.api.CopyPicture(Appearance=1, Format=1)
            time.sleep(0.5)
            try:
                ws.api.Paste(Destination=ws.range('AA2').api)
                break
            except:
                continue

    elif (table_type == 'hierarchy_group') & (sheet_name == 'CP/STB'):

        ws.range('A1').column_width = 10
        ws.range('W1').column_width = 1

        ws.range('V1').column_width = 12

        copy_range = ws.range(f"A2:W{get_end_row_num(ws)+1}")

        # 최대 10번만 반복
        for i in range(10):
            copy_range.api.CopyPicture(Appearance=1, Format=1)
            time.sleep(0.5)
            try:
                ws.api.Paste(Destination=ws.range('AA2').api)
                break
            except:
                continue

    else:
        col_letter = book_report_funcs.shift_excel_column(shift=len(display_column_list), col_letter='B')

        ws.range('A1').column_width = 10
        ws.range(col_letter+'1').column_width = 1

        copy_range = ws.range(f"A{start_cell[1:]}:{col_letter}{get_end_row_num(ws)+1}")

        # 최대 10번만 반복
        for i in range(10):
            copy_range.api.CopyPicture(Appearance=1, Format=1)
            time.sleep(0.5)
            try:
                ws.api.Paste(Destination=ws.range(f'AA{int(start_cell[1:])+2}').api)
                break
            except:
                continue

    if table_type == 'raw':

        # 사진 너비(width) max값으로 통일
        max_width = max(ws.shapes, key=lambda x:x.width).width
        for shape in ws.shapes:
            shape.width = max_width

        if sheet_name == '전환/교환사채':
            # 프린트 영역
            ws.api.PageSetup.PrintArea = 'AB2:BB52'

        else:
            # 프린트 영역
            if get_end_row_num(ws)+5 <= 54:
                ws.api.PageSetup.PrintArea = 'AB2:BF54'
            else:
                ws.api.PageSetup.PrintArea = f'AB2:BF{get_end_row_num(ws)+5}'
                ws.api.PageSetup.PrintTitleRows = f'${table_start_row+1}:${table_start_row+1}'

    ws.api.PageSetup.Zoom = False
    ws.api.PageSetup.FitToPagesWide = 1
    ws.api.PageSetup.FitToPagesTall = 3
    ws.api.PageSetup.Orientation = 2
