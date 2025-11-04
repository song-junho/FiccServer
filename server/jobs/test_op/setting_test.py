import pandas as pd
import server
from dateutil.relativedelta import relativedelta
from tqdm import tqdm
from server.db.ficc_sql import read_sql, execute, TEST_CONFIG

def create_test_table(t_date):

    if server.IS_TEST is False:
        raise 'TEST 모드로 변환 후 실행 하시오!!'

    # 먼저 TEST 테이블 전체 삭제
    drop_test_table()

    mapping_table = TEST_CONFIG.MAPPING_TABLE

    for items in tqdm(mapping_table.items()):

        real_table_nm = items[0]
        test_table_nm = items[1][0]

        period = items[1][1]
        sign = items[1][2]
        date_col = items[1][3]

        if period == "A":
            query = f'''
            create table {test_table_nm} as select * from {real_table_nm}
            '''
        else:

            start_date = t_date
            if period == "W":
                start_date = pd.to_datetime(start_date) - relativedelta(weeks=1)
            elif period == "M":
                start_date = pd.to_datetime(start_date) - relativedelta(months=1)
            elif period == "Y":
                start_date = pd.to_datetime(start_date) - relativedelta(years=1)
            else:
                start_date = pd.to_datetime(start_date) - relativedelta(years=3)
            start_date = start_date.strftime('%Y%m%d')

            query = f'''
            create table {test_table_nm} as select * from {real_table_nm}
            where 1=1
            and {date_col} {sign} {t_date}
            and {date_col} >= {start_date}
            '''

        execute(query, is_create_test=True)

def drop_test_table():

    mapping_table = TEST_CONFIG.MAPPING_TABLE
    list_test_table_nm = [x[0] for x in mapping_table.values()]

    for table_nm in list_test_table_nm:
        df = pd.read_sql(f'''select table_name from user_tables where table_name = '{table_nm}' ''', server.conn)
        if len(df) > 0:
            execute(f'''drop table {table_nm}''', is_create_test=True)
        else:
            continue

def create_copy_table(t_date, batch_type):

    if batch_type == 'python':
        _table_nm = '_P'
    elif batch_type == 'vba':
        _table_nm = '_V'
    else:
        raise

    # 1. 복제 테이블 제거
    drop_copy_table(_table_nm)

    # 2. 복제 테이블 생성

    mapping_table = TEST_CONFIG.MAPPING_TABLE
    for items in tqdm(mapping_table.items()):

        real_table_nm = items[0]
        copy_table_nm = real_table_nm + _table_nm

        query = f'''
        select * from {real_table_nm} where rownum = 1
        '''
        df = read_sql(query)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        if 'tdate' not in list(df.columns):

            if real_table_nm in ['FIC_EQTY_INFO', 'FIC_BOND_INFO']:
                query = f'''
                create table {copy_table_nm} as select * from {real_table_nm}
                where 1=1
                and mty_date >= '{t_date}'
                '''
            elif real_table_nm in ['FIC_BOND_CPN', 'FIC_SWAP_SCHEDULE']:
                query = f'''
                create table {copy_table_nm} as select * from {real_table_nm}
                where 1=1
                and pay_date >= '{t_date}'
                '''
            elif real_table_nm in ['TEST_CASH_FLOW']:
                query = f'''
                create table {copy_table_nm} as select * from {real_table_nm}
                where 1=1
                and dealdate = '{t_date}'
                '''

        else:
            query = f'''
            create table {copy_table_nm} as select * from {real_table_nm}
            where 1=1
            and tdate = '{t_date}'
            '''

        execute(query, is_create_test=True)

def drop_copy_table(_table_nm):

    """
    배치 백업용 테이블 제거
    :param table_type:
    :return:
    """

    mapping_table = TEST_CONFIG.MAPPING_TABLE
    list_test_table_nm = [x[0] + _table_nm for x in mapping_table.items()]

    for table_nm in list_test_table_nm:
        df = pd.read_sql(f'''select table_name from user_tables where table_name = '{table_nm}' ''', server.conn)
        if len(df) > 0:
            execute(f'''drop table {table_nm}''', is_create_test=True)
        else:
            continue

def update_real_by_copy(t_date, batch_type):
    """
    백업 테이블의 데이터를 원본 테이블에 update
    :param t_date:
    :param batch_type:
    :return:
    """

    if batch_type == 'python':
        _table_nm = '_P'
    elif batch_type == 'vba':
        _table_nm = '_V'
    else:
        raise

    # 1. 원본 테이블 DELETE
    mapping_table = TEST_CONFIG.MAPPING_TABLE
    for items in tqdm(mapping_table.items()):

        real_table_nm = items[0]
        copy_table_nm = real_table_nm + _table_nm

        query = f'''
            select * from {real_table_nm} where rownum = 1
            '''
        df = read_sql(query)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        if 'tdate' not in list(df.columns):

            if real_table_nm in ['FIC_EQTY_INFO', 'FIC_BOND_INFO']:
                query = f'''
                    delete from {real_table_nm}
                    where 1=1
                    and mty_date >= '{t_date}'
                    '''
            elif real_table_nm in ['FIC_BOND_CPN', 'FIC_SWAP_SCHEDULE']:
                query = f'''
                    delete from {real_table_nm}
                    where 1=1
                    and pay_date >= '{t_date}'
                    '''
            elif real_table_nm in ['TEST_CASH_FLOW']:
                query = f'''
                    delete from {real_table_nm}
                    where 1=1
                    and dealdate = '{t_date}'
                    '''

        else:
            query = f'''
                delete from {real_table_nm}
                where 1=1
                and tdate = '{t_date}'
                '''

        execute(query, is_create_test=True)

    # 2. 복제 테이블 INSERT
    for items in tqdm(mapping_table.items()):

        real_table_nm = items[0]
        copy_table_nm = real_table_nm + _table_nm

        query = f'''
            select * from {real_table_nm} where rownum = 1
            '''
        df = read_sql(query)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

        if 'tdate' not in list(df.columns):

            if real_table_nm in ['FIC_EQTY_INFO', 'FIC_BOND_INFO']:
                query = f'''
                    insert into {real_table_nm} select * from {copy_table_nm}
                    where 1=1
                    and mty_date >= '{t_date}'
                    '''
            elif real_table_nm in ['FIC_BOND_CPN', 'FIC_SWAP_SCHEDULE']:
                query = f'''
                    insert into {real_table_nm} select * from {copy_table_nm}
                    where 1=1
                    and pay_date >= '{t_date}'
                    '''
            elif real_table_nm in ['TEST_CASH_FLOW']:
                query = f'''
                    insert into {real_table_nm} select * from {copy_table_nm}
                    where 1=1
                    and dealdate = '{t_date}'
                    '''

        else:
            query = f'''
                insert into {real_table_nm} select * from {copy_table_nm}
                where 1=1
                and tdate = '{t_date}'
                '''

        execute(query, is_create_test=True)
