import schedule as sched
from server.lib import easily_used
import requests
import datetime
import time
import pandas as pd
from server.db.connection import *

BATCH_DAYS = ['tuesday', 'wednesday', 'thursday', 'friday', 'saturday']
BIZ_DAYS = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday']

#UTILS
def get_today():
    return datetime.datetime.today().date().strftime('%Y%m%d')

def get_prev_date():
    tdate = get_today()
    date_cls = easily_used.get_date_cls("KRW")
    last_date = date_cls.day_add(pd.to_datetime(tdate), -1, 1).strftime('%Y%m%d')
    return last_date

def schedule_runner():
    while True:
        sched.run_pending()
        time.sleep(10)

def request_http(http_str):
    respone = requests.get(http_str)
    return respone

def check_batch_is_done(tdate, task_name):
    df = easily_used.request_query(f"select * from fic_server_log where close_date = '{tdate}' and module_nm = '{task_name}' and success = 1")

    if len(df) == 0:
        is_done = False
    else:
        is_done = True
    return is_done

def batch_ytm_min3():

    check_db_conn()
    date_cls = easily_used.get_date_cls("KRW")
    prvdate = get_prev_date()

    # 수행조건1. 작업이 수행되지 않았을 경우 수행(공휴일 중복 처리를 방지하기 위해)
    # 수행조건2. 타켓일자가 영업일인경우
    if not check_batch_is_done(prvdate, 'CreateInfomaxMIN3') and date_cls.is_good_day(pd.to_datetime(prvdate)):
        run_batch_ytm_min3()

def batch_swap_morning_start():

    check_db_conn()
    date_cls = easily_used.get_date_cls("KRW")
    prvdate = get_prev_date()

    # 수행조건1. 작업이 수행되지 않았을 경우 수행(공휴일 중복 처리를 방지하기 위해)
    # 수행조건2. 타켓일자가 영업일인경우
    if not check_batch_is_done(prvdate, 'CloseCurveRiskNight') and date_cls.is_good_day(pd.to_datetime(prvdate)):
        run_batch_swap_value()

#%% BATCH
def batch_morning_start():

    check_db_conn()
    date_cls = easily_used.get_date_cls("KRW")
    prvdate = get_prev_date()

    # 수행조건1. 작업이 수행되지 않았을 경우 수행(공휴일 중복 처리를 방지하기 위해)
    # 수행조건2. 타켓일자가 영업일인경우
    if not check_batch_is_done(prvdate, 'UpdateMorningData') and date_cls.is_good_day(pd.to_datetime(prvdate)):
        run_batch_upload_morning_market_data()

    # 수행조건1. 선행작업(updateMorningData) task가 끝났을경우
    # 수행조건2. 같은 작업이 수행되지 않았을 경우 수행(공휴일 중복 처리를 방지하기 위해)
    # 수행조건3. 타켓일자가 영업일인경우
    if check_batch_is_done(prvdate, 'UpdateMorningData') == True:
        if not check_batch_is_done(prvdate, 'CloseCurveRisk') and date_cls.is_good_day(pd.to_datetime(prvdate)):
            run_batch_start_morning_batch()

    return 0

def run_batch_ytm_min3():

    prvdate = get_prev_date()
    http_str = f"http://127.0.0.1:8000/batch/create_infomax_min3_ytm/{prvdate}"
    return request_http(http_str)

def run_batch_swap_value():
    prvdate = get_prev_date()
    http_str = f"http://127.0.0.1:8000/batch/start_batch/{prvdate}/ALL_SERIAL/PM"
    return request_http(http_str)

def run_batch_upload_morning_market_data():
    prvdate = get_prev_date()
    http_str = f"http://127.0.0.1:8000/batch/update_morning_data/{prvdate}"
    return request_http(http_str)

def run_batch_start_morning_batch():
    check_db_conn()
    prvdate = get_prev_date()
    if check_batch_is_done(prvdate, 'UpdateMorningData'):
        http_str = f"http://127.0.0.1:8000/batch/new_batch_start/{prvdate}"
        return request_http(http_str)
    else:
        print("Check UpdateMorningData task is Done")
        return 0
def run_batch_upload_us_bond():
    check_db_conn()
    tdate = get_today()
    date_cls = easily_used.get_date_cls("KRW")
    if date_cls.is_good_day(pd.to_datetime(tdate)):
        http_str = f"http://127.0.0.1:8000/batch/upload_us_bond_data/{tdate}"
        return request_http(http_str)
    else:
        print('today is holiday~')
        return 0
def run_batch_upload_basic_rate():
    check_db_conn()
    tdate = get_today()
    date_cls = easily_used.get_date_cls("KRW")
    if date_cls.is_good_day(pd.to_datetime(tdate)):
        http_str = f"http://127.0.0.1:8000/batch/upload_basic_rate/{tdate}"
        return request_http(http_str)
    else:
        print('today is holiday~')
        return 0
