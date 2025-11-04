import pandas as pd
import time
import schedule
from server.lib.sub_module import easily_used
import requests
import server
from server.db.connection import *

def start_batch():

    cls_date_cls = easily_used.get_date_cls("KRW")
    today = pd.Timestamp('today')

    url = f"http://127.0.0.1:8000/batch/start_batch/{today.strftime('%Y%m%d')}/ALL_PARALLEL/AM"

    if cls_date_cls.is_good_day:
        print(str(today) + ", start_batch")
        requests.get(url)

def reset_redis():
    """
    Redis 캐시를 주기적으로 비워준다.
    :return:
    """

    server.redis_client.flushdb()
    today = pd.Timestamp('today')
    print(str(today) + ", reset_redis")

def set_my_schedule():

    # Schedule setting

    # 1. 아침 배치 (VBA 적제 task 에서 request 날리는 방식으로 변경)
    # schedule.every().day.at('07:00').do(start_batch)

    # 2. redis 캐시 리셋
    schedule.every().day.at('06:00').do(reset_redis)
    schedule.every().day.at('12:00').do(reset_redis)

    # 3. DB connection 리셋
    schedule.every().day.at('12:00').do(reset_db_conn)
    schedule.every().day.at('18:00').do(reset_db_conn)

    # schedule.every().day.at('08:20').do(reset_db_conn)
    # schedule.every().day.at('08:30').do(reset_db_conn)
    # schedule.every().day.at('09:00').do(reset_db_conn)

    # 4. DB connection 상태 확인 (10분)
    schedule.every(10).minutes.do(check_db_conn)

    while True:
        schedule.run_pending()
        time.sleep(30)
