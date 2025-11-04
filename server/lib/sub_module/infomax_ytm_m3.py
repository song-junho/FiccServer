import xlwings as xw
import time
import pandas as pd
from server.lib.screen import Screener
import server
from server.db.ficc_sql import read_sql
from dateutil.relativedelta import relativedelta
import socket

# 인포맥스 함수 작성용(예시 틀)
DICT_PARMAS = {
    'item_type': 'BND'
    , 'bond_code': 'KR6001431C32'
    , 'columns': '민평3사 수익률(산출일)'
    , 'start_date': '2025-01-01'
    , 'end_date': '2025-02-17' # 익일 민평 금리를 알고 싶어도 익일자가 아닌 금일자를 넣어야함
}


def get_ficc_bond(t_date):

    cls_screener = Screener(t_date)

    list_bond_code = cls_screener.get_combined_list({
        'my_bond': [True]
    })

    return list_bond_code

def get_list_straight_bond(t_date):

    # Straight Bond 에 해당되는 채권만 호출
    cls_screener = Screener(t_date)
    list_bond_code = cls_screener.get_combined_list({
        'my_bond': [True]
        , 'asset_type': [1, 4]
        , 'rate_id': ['FIXED']
        , 'bond_ccy': ['KRW']
        , 'abs_type': [None]
    })

    return list_bond_code

def set_excel_mode(file_dir=None):

    hostname = socket.gethostname()
    ip = socket.gethostbyname(hostname)

    if ip == '10.20.6.62':

        # 열려있는 모든 엑셀 app 종료
        for app in xw.apps:
            app.quit()

        # visible False가 되면 인포맥스 함수가 업뎃이 안됨
        app = xw.App(visible=True, add_book=False)

        # excel mode
        app.display_alerts = False
        app.screen_updating = True
        app.enable_events = False

        if file_dir is None:
            wb = app.books.add()
        else:
            wb = app.books.open(file_dir)
    else:

        # visible False가 되면 인포맥스 함수가 업뎃이 안됨
        app = xw.App(visible=True)

        if file_dir is None:
            wb = app.books[0]
        else:
            wb = app.books.open(file_dir)

    return app, wb

def create_infomax_min3_ytm(t_date):

    # FICC Bond 에 해당되는 채권만 호출
    list_bond_code = get_ficc_bond(t_date)

    app, wb = set_excel_mode()

    # 인포맥스 추가기능 사용 강제
    addin_path = r"C:\Infomax\bin\excel\infomaxexcel.xlam"
    app.api.Workbooks.Open(addin_path)

    ws = wb.sheets['Sheet1']

    # 시작 위치 설정('A2')
    start_index = 2
    start_col = 'A'

    for i, bond_code in enumerate(list_bond_code):

        fomuler_cell = start_col + str(start_index + i)

        DICT_PARMAS['bond_code'] = bond_code
        DICT_PARMAS['end_date'] = (pd.to_datetime(t_date) + relativedelta(days=1)).strftime('%Y-%m-%d')

        params_str = ''

        for key, val in DICT_PARMAS.items():
            params_str += f'"{val}",'

        params_str = params_str[:-1]
        fomula = f'IMDH({params_str})'

        ws.range(fomuler_cell).value = "=" + fomula

    # 인포맥스 함수가 작동되길 기다리는 time 얼추 30초면 됨 (향후 오차가 보이면 time 늘리기)
    time.sleep(30)

    # [bond_code, ytm] 형식 dataframe 반환
    last_cell = 'B' + str(start_index + i)
    list_ytm = ws.range(f'B2:{last_cell}').value
    df = pd.DataFrame(columns=['tdate', 'bond_code', 'ytm_m3'], data=[[t_date, x, y] for x, y in zip(list_bond_code, list_ytm)])

    # APP 종료
    app.quit()

    server.lib.easily_used.insert_many("INFOMAX_BOND_BOOK_YTM", df)

    # 민평3사 업데이트는 블벅PC에서 작동하는게 아니기 때문에, 임시로 별도의 커밋을 허용한다.
    server.conn.commit()

def get_bond_ytm_m3(t_date, bond_code):

    query = f'''
        select * from INFOMAX_BOND_BOOK_YTM
        where 1=1
        and tdate = '{t_date}'
        and bond_code = '{bond_code}'
        '''
    df = read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

    if len(df) == 0:
        val = 0
    else:
        val = df['ytm_m3'].values[0]

    return val