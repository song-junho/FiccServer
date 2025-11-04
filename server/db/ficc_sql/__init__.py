import server
import pandas as pd
from .TEST_CONFIG import *
import re

def replace_table(query):

    if server.IS_TEST:

        for items in TEST_CONFIG.MAPPING_TABLE.items():
            real_tb = "(?<!')\\b" + re.escape(items[0]) + "\\b(?<!')"
            new_tb = items[1][0]
            query = re.sub(real_tb, new_tb, query, flags=re.IGNORECASE)
    else:
        pass

    return query

def read_sql(query, conn=None):

    query = replace_table(query)

    conn = server.conn if conn is None else conn

    df = pd.read_sql(query, conn)
    return df

def execute(query, cursor = None, is_create_test=False):
    if cursor == None:
        connection = server.conn.cursor()
    else:
        connection = cursor
    if is_create_test:
        # test table을 생성하는 과정인 경우 replace 시 오류 발생
        pass
    else:
        query = replace_table(query)
    connection.execute(query)

def executemany(query, data_list, cursor=None):
    if cursor == None:
        cursor = server.conn.cursor()

    query = replace_table(query)
    cursor.executemany(query, data_list)