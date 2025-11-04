import server
from server.db.ficc_sql import execute

def delete_data(table_name, tdate, ttime=None):
    if ttime is None:
        query = f'''
        delete from {table_name}
        where tdate = '{tdate}'
        '''
    else:
        query = f'''
        delete from {table_name}
        where tdate = '{tdate}'
        and ttime = '{ttime}'
        '''
    execute(query)
def upload_data(table_name, df):
    # 1) 컬럼명을 리스트로
    cols = df.columns.tolist()

    # 2) VALUES 자리(:1, :2, …) 동적으로 만들기
    placeholders = ",".join([f":{i + 1}" for i in range(len(cols))])

    # 3) INSERT 구문 만들기
    query = f"""
    INSERT INTO {table_name} ({','.join(cols)})
    VALUES ({placeholders})
    """

    rows= list(df.itertuples(index=False, name=None))

    with server.conn.cursor() as cur:
        cur.executemany(query, rows, batcherrors=True, arraydmlrowcounts=True)

    server.conn.commit()

