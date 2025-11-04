import os
import sys
new_dir = r'C:\Users\Administrator\PycharmProjects\FiccServer'
sys.path.insert(0, new_dir)
os.chdir(new_dir)

from concurrent.futures import ThreadPoolExecutor
import time
# From Jun
from infomax_util import *
from dataset import BondDataset
# From FICC
import server
from server.lib.sub_module import easily_used
from server.db.query_pkg.test_j import jdate as jd
from server.db.ficc_sql import execute

def get_krwtsy_list(sdate, edate):
    query = \
    f'''
    SELECT BOND_CODE, utl_raw.cast_to_raw(BOND_NAME) as bond_name, ISSUE_DATE, MTY_DATE, CPN_RATE
    FROM FIC_BOND_INFO
    WHERE BOND_SECTOR = 'A100'
      AND BOND_CODE LIKE 'KR1035%'
      AND MTY_DATE > '{sdate}' AND ISSUE_DATE <= '{edate}'
    ORDER BY MTY_DATE
    '''

    df = easily_used.request_query(query)
    return df

def get_bond_ytm_cs(tdate):
    query = \
    f'''
    SELECT *
    FROM IF_BOND_DATA
    WHERE TDATE = '{tdate}'
      AND DATASOURCE = 'KAP'
      AND CODE LIKE '%KR%'
      AND CODE NOT LIKE '%KRZ%'
    '''
    df = easily_used.request_query(query)
    return df

def get_krwtsy_ytm_single(tdate):
    conn = easily_used.create_connection()
    query = \
    f'''
    SELECT TDATE as "date", CODE as bond_code, YTM/100 as YTM
    FROM IF_BOND_DATA
    WHERE TDATE = '{tdate}'
      AND DATASOURCE = 'KAP'
      AND CODE LIKE 'KR1035%'
    '''
    df = pd.read_sql(query, conn)
    df.columns = [x.lower() for x in df.columns]
    conn.close()
    return df

def get_krwtsy_ytm(tdates, workers=10):
    """
    멀티쓰레드 함수
    :param params:
    :param workers:
    :return:
    """
    with ThreadPoolExecutor(max_workers=workers) as pool:
        res = list(pool.map(get_krwtsy_ytm_single, tdates))
    return pd.concat(res).reset_index(drop=True)

def KRWTSYJ_delete(sdate, edate):
    query = f'''
    delete from MMKT_RATE
    where curve_id = 'KRWTSYJ' and
    tdate >= '{sdate}' and tdate <= '{edate}'
    '''
    execute(query)
def KRWTSYJ_upload(insert_data):
    query = f'''
    insert into MMKT_RATE values {insert_data}
    '''
    execute(query)

#값 세팅
# sdate = '20251022'
# edate = '20251022'
# curve_name = 'KRWTSYJ'


def upload_krwtsyj(sdate, edate , curve_name='KRWTSYJ'):
    df = get_krwtsy_list(sdate, edate)
    df["bond_name"] = df["bond_name"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)
    df["bond_name2"] = df["bond_name"].str.extract(r'\((.*?)\)')[0]
    df["cpn_freq"]=2
    df = df.sort_values('issue_date').reset_index(drop=True)
    krwtsy_info = jd.ymd_num(df)

    tdates = jd.from_to(int(sdate), int(edate), holiday='KRW')
    krwtsy_price = get_krwtsy_ytm(tdates, workers=20)

    bonds = BondDataset(info=krwtsy_info, price=krwtsy_price, today=int(edate), std_curve='DEFAULT', std_ids=None)
    bonds.run()

    param = 10
    smooth_param = 1000 * param
    cid = curve_name
    months = [3, 6, 9, 12, 15, 18, 21, 24, 27, 30,
              33, 36, 42, 48, 54, 60, 66, 72, 78, 84,
              90, 96, 108, 120, 144, 180, 240, 300, 360, 600]

    days = sorted(bonds.price['date'].dropna().unique())
    total = len(days)

    bonds_copy = bonds.rebuild()
    bonds.drain('price')

    for i, day in enumerate(days, 1):
        bonds_temp = bonds_copy.rebuild(where="tdate > @day and date == @day")
        bonds_temp.yesterday_curve(day, curve_id=cid, smooth_param=smooth_param)
        bonds_temp.curve_to_std(curve_id=cid, months=months, today=day, cpn_freq=2)
        bonds = bonds.rebuild(bonds_temp)

        # 진행률 계산
        percent = int(i / total * 100)
        bar = '█' * (percent // 2) + '-' * (50 - percent // 2)
        msg = f"{day} 계산 완료"
        # 출력
        if sys.stdout:
            sys.stdout.write(f"\r|{bar}| {percent}% - {msg}")
            sys.stdout.flush()

    std_bond = bonds.std_bond[bonds.std_bond['curve_id'] == cid]
    print("\n 모든 계산 완료.")

    data = pd.DataFrame()
    data['tdate'] = std_bond['date'].astype(str)
    data['ccy'] = 'KRW'
    data['ccy2'] = 'KRW'
    data['rate_type'] = 'BOND'
    data['curve_id'] = 'KRWTSYJ'
    data['rate_id'] = 'KRWTSYJ'
    data['tenor_name'] = (std_bond['month']//12).astype(str)+'Y'
    data.loc[std_bond['month'] % 12 != 0, 'tenor_name'] = std_bond['month'].astype(str)+'M'
    data['rate_id'] = 'KRWTSYJ'+ data['tenor_name']
    data['rel_tenor_name'] = 'N'
    data['mid'] = std_bond['par_rate'].round(5)
    data['bid'] = std_bond['par_rate'].round(5)
    data['ask'] = std_bond['par_rate'].round(5)

    print('기존 데이터 삭제')
    KRWTSYJ_delete(sdate, edate)

    print('DB 업로드 시작')
    for insert_data in data.values:
        KRWTSYJ_upload(tuple(insert_data))

    server.conn.commit()
