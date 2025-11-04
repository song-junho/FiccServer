import os
import cx_Oracle
import server
import pandas as pd
import config

def check_db_conn():

    today = pd.Timestamp('today')

    try:
        server.conn.ping()
    except:
        print(os.getpid(), ",", str(today) + ", Connection is dead")
        reset_db_conn()

def reset_db_conn():
    """
    DB Connection 끊어진 경우 Connection 재설정
    :return:
    """

    today = pd.Timestamp('today')

    # db connection 정의
    db_type = server.db_type

    dsn = cx_Oracle.makedsn(config.DB_INFO[db_type]["IP"], config.DB_INFO[db_type]["PORT"], service_name=config.DB_INFO[db_type]["SERVICE_NAME"])

    server.conn = cx_Oracle.connect(user='SPT', password='SPT', dsn=dsn, encoding='UTF-8')
    server.conn.callTimeout = 600 * 1000  # milliseconds
    server.conn.cursor()

    print(os.getpid(), ",", str(today) + ", Connection Reset")