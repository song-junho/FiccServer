import numpy as np
import pandas as pd
import server
from server.db.query_pkg.fic_numeric_pack import FicNumericPack
from .hierarchy_refactor import HierarchyRefactor
from tqdm import tqdm
from server.lib.screen import BondData
from openpyxl.utils import get_column_letter, column_index_from_string
from server.db.ficc_mongo_db import FiccMongoDB
from server.lib.asset_group_config import ASSET_GROUP_INFO
from server.lib.screen import Screener
from server.lib.sub_module import easily_used

LIST_STAT_INFO = [
    ['notional', 'SUM', None]
    , ['duration', 'WGT_AVG', 'notional']
    , ['dv01', 'SUM', None]
    , ['ytm', 'WGT_AVG', 'notional']
    , ['credit_sprd', 'WGT_AVG', 'notional']
    , ['credit_sprd_tr_6m', 'WGT_AVG', 'notional']
    , ['credit_sprd_tr_1y', 'WGT_AVG', 'notional']
    , ['swap_sprd', 'WGT_AVG', 'notional']
    , ['swap_sprd_tr_6m', 'WGT_AVG', 'notional']
    , ['swap_sprd_tr_1y', 'WGT_AVG', 'notional']

]

# 키값 내 순서를 정의하기 위해 선언
LIST_GROUP_NAME = ['국채_매수', '국채_매도', '공사채', '카드채', '캐피탈채', '증권채', '회사채', '후순위/사모', 'FRN', '유동화',
                           'CP/STB', '전환/교환사채']

def set_book_report_data(t_date, is_refresh=True, list_group_name=None):
    """
    전체 섹터 혹은 개별 섹터에 대한 데이터 생성 후, MongoDB에 업로드

        1) 기존 데이터에서 특정 Sector 만 수정을 원한다면
            => set_book_report_data('20250409', False, ['회사채'])

        2) 전체 데이터를 수정하겠다면
            => set_book_report_data('20250409', True)

    :param t_date:
    :param is_refresh:
    :param list_group_name:
    :return:
    """

    if list_group_name is None:
        list_group_name = LIST_GROUP_NAME

    # DB 호출
    cls_mongo_db = FiccMongoDB()
    cls_mongo_db.set_db('FiccReport')
    cls_mongo_db.set_collection('BookReport')

    # Refresh 여부 (list_group_name 에 포함된 내용에 대해서만!!)
    # 1) is_refresh = True 라면 기존 데이터를 삭제하고 새로 생성한다.
    # 2) is_refresh = False 라면 기존 데이터가 없는 경우에만 새로 생성한다.
    if is_refresh:
        if cls_mongo_db.coll.find_one({'date': t_date}) is None:
            dict_book_report_data = {
                'sector': {}  # sector 내 종목 정보
            }
        else:
            dict_book_report_data = cls_mongo_db.coll.find_one({'date':t_date})['data']
            for group_name in list_group_name[:]:
                dict_book_report_data['sector'][group_name] = {}

            cls_mongo_db.coll.delete_many({'date': t_date})  # 제거
    else:
        if cls_mongo_db.coll.find_one({'date': t_date}) is None:
            dict_book_report_data = {
                'sector': {}  # sector 내 종목 정보
            }
        else:
            print(t_date , ' 이미 존재합니다.')
            return

    for group_name in list_group_name[:]:
        dict_book_report_data['sector'][group_name] = create_bond_report_data(group_name, t_date)

    # 키값 순서 정렬
    dict_book_report_data['sector'] = {group_name: dict_book_report_data['sector'][group_name] for group_name in LIST_GROUP_NAME}

    dict_data = {
        'date': t_date
        , 'data': dict_book_report_data
    }

    cls_mongo_db.coll.insert_one(dict_data)

def get_book_flow_date_list(t_date):


    """
    6개 일자로 관리


    전일,전달(말),(Q-1)말, (Q-2)말,

    """
    cls_date_cls = easily_used.get_date_cls("KRW")

    close_date = t_date

    q_ = []
    # 1. 전일
    t_date = cls_date_cls.day_add(pd.to_datetime(close_date), -1, 3)
    t_date = cls_date_cls.get_good_day(t_date, 3)
    q_.append(t_date.strftime('%Y%m%d'))

    # 2. 전달(말)
    i = 0
    while True:
        t_date = cls_date_cls.month_add(pd.to_datetime(close_date), -1-i, 3)
        t_date = pd.to_datetime(t_date).to_period('M').end_time.date()
        t_date = cls_date_cls.get_good_day(t_date, 3)
        i += 1
        if q_[-1] > t_date.strftime('%Y%m%d'):
            q_.append(t_date.strftime('%Y%m%d'))
            break


    # 3. 전분기말
    i = 0
    while True:
        t_date = cls_date_cls.month_add(pd.to_datetime(close_date), -3-i, 3)
        t_date = pd.to_datetime(t_date).to_period('Q').end_time.date()
        t_date = cls_date_cls.get_good_day(t_date, 3)
        i += 1
        if q_[-1] > t_date.strftime('%Y%m%d'):
            q_.append(t_date.strftime('%Y%m%d'))
            break

    # 3. 전분기말
    i = 0
    while True:
        t_date = cls_date_cls.month_add(pd.to_datetime(close_date), -6-i, 3)
        t_date = pd.to_datetime(t_date).to_period('Q').end_time.date()
        t_date = cls_date_cls.get_good_day(t_date, 3)
        i += 1
        if q_[-1] > t_date.strftime('%Y%m%d'):
            q_.append(t_date.strftime('%Y%m%d'))
            break

    # 3. 전분기말
    i = 0
    while True:
        t_date = cls_date_cls.month_add(pd.to_datetime(close_date), -9-i, 3)
        t_date = pd.to_datetime(t_date).to_period('Q').end_time.date()
        t_date = cls_date_cls.get_good_day(t_date, 3)
        i += 1
        if q_[-1] > t_date.strftime('%Y%m%d'):
            q_.append(t_date.strftime('%Y%m%d'))
            break

    # 3. 전분기말
    i = 0
    while True:
        t_date = cls_date_cls.month_add(pd.to_datetime(close_date), -12-i, 3)
        t_date = pd.to_datetime(t_date).to_period('Q').end_time.date()
        t_date = cls_date_cls.get_good_day(t_date, 3)
        i += 1
        if q_[-1] > t_date.strftime('%Y%m%d'):
            q_.append(t_date.strftime('%Y%m%d'))
            break

    q_.insert(0, close_date)

    return q_

def create_bond_report_data(group_name, t_date):

    """
    북 레포트 내 개별 섹터 테이블 생성

    :param group_name:
    :param t_date:
    :return:
    """
    def sorting_abs(df_):

        """
        ABS sorting은 별도의 기준으로 돌아가기 떄문에 필요한 Sorting 로직 설정

        :param df_:
        :return:
        """

        df = df_.copy()

        # 발행사-신용보강 그룹 내 최소 만기값
        df_min_date_0 = df.groupby(['issuer_nm', 'asset_holder', 'issue_type']).min().reset_index(drop=False)[
            ['asset_holder', 'issuer_nm', 'issue_type', 'mty_date']]

        # 신용보강-기초자산 그룹 내 최소 만기값
        df_min_date_1 = df.groupby(['asset_holder', 'u_asset_type', 'issue_type']).min().reset_index(drop=False)[
            ['u_asset_type', 'asset_holder', 'issue_type', 'mty_date']]

        df_min_date_0 = df_min_date_0.rename(columns={'mty_date': 'min_date_0'})
        df_min_date_1 = df_min_date_1.rename(columns={'mty_date': 'min_date_1'})

        df = pd.merge(left=df, right=df_min_date_0, on=['asset_holder', 'issuer_nm', 'issue_type'], how='right')
        df = pd.merge(left=df, right=df_min_date_1, on=['u_asset_type', 'asset_holder', 'issue_type'], how='right')

        # 동일 asset_holder일때, min_date_1 이 겹치는 경우 직관적이지 않게 배열됨. 그래서 asset_holder를 상위 소팅 계층으로 변경
        df = df.sort_values(
            ['issue_type', 'u_asset_type', 'min_date_1', 'asset_holder', 'min_date_0', 'mty_date', 'issuer_nm',
             'bond_name']).reset_index(drop=True)

        return df

    query = f'''
    select * from fic_credit_grade
    '''
    df = pd.read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
    df_cs_score = df.copy()

    # 종목 스크리너
    cls_screener = Screener(t_date)

    # 필요한 종목코드들 사전 호출
    list_straight_bond = cls_screener.get_combined_list(ASSET_GROUP_INFO['straight']['filter_type'])
    list_sec_bond = cls_screener.get_combined_list(ASSET_GROUP_INFO['증권채']['filter_type'])

    sector_data = dict()

    if group_name == '후순위/사모':
        list_0 = cls_screener.get_combined_list(ASSET_GROUP_INFO['후순위']['filter_type'])
        list_1 = cls_screener.get_combined_list(ASSET_GROUP_INFO['사모']['filter_type'])

        list_bond_code = list(set(list_1) | set(list_0))

        list_bond_code = list(set(list_bond_code) - {'KR6185751FA4'})

        column_info = ASSET_GROUP_INFO['후순위']['column_info']

    else:
        list_bond_code = cls_screener.get_combined_list(
            ASSET_GROUP_INFO['국채' if '국채' in group_name else group_name]['filter_type'])
        column_info = ASSET_GROUP_INFO['국채' if '국채' in group_name else group_name]['column_info']

    # 유동화 및 CP/STB 는 Straight 필터링을 하지 않는다.
    if group_name in ['유동화', 'CP/STB', '후순위/사모', 'FRN', '전환/교환사채']:
        pass
    elif group_name == '회사채':
        list_bond_code = list(set(list_bond_code) & set(list_straight_bond))
        list_bond_code = list(set(list_bond_code) - set(list_sec_bond))  # 증권채 제외
    else:
        list_bond_code = list(set(list_bond_code) & set(list_straight_bond))

    if '매수' in group_name:
        df = get_table_value(list_bond_code, column_info, t_date, buy_sell='buy').reset_index(drop=True)

    elif '매도' in group_name:
        df = get_table_value(list_bond_code, column_info, t_date, buy_sell='sell').reset_index(drop=True)

    else:
        df = get_table_value(list_bond_code, column_info, t_date)

    # credit score 추가
    if '국채' in group_name:
        df['credit_grade'] = 'AAA'

    df = pd.merge(left=df, right=df_cs_score, on='credit_grade', how='left')

    if len(df) == 0:
        sector_data['raw'] = None
        sector_data['hierarchy_group'] = None

    elif group_name in ['전환/교환사채']:
        sector_data['raw'] = df.to_dict(orient='record')

    elif group_name in ['유동화', 'CP/STB']:

        df = df.rename(columns={'issuer_name': 'issuer_nm'})

        if group_name == 'CP/STB':
            df.loc[df['u_asset_type'].isna(), 'u_asset_type'] = '기업신용'

        df = sorting_abs(df)

        df['asset_holder'] = df['asset_holder'].str.replace(' ', '')

        sector_data['raw'] = df.to_dict(orient='record')
        sector_data['hierarchy_group'] = get_df_hierarchy(t_date, df, ['u_asset_type', 'asset_holder'], group_name=group_name).to_dict(
            orient='record')

    else:

        sector_data['raw'] = df.to_dict(orient='record')
        sector_data['hierarchy_group'] = get_df_hierarchy(t_date, df, ['credit_grade', 'issuer_nm']).to_dict(
            orient='record')

    return sector_data


def get_table_value(list_bond_code, list_col_nm, t_date, buy_sell='buy'):
    list_res = list()
    for bond_code in list_bond_code:

        cls_bond_data = BondData(bond_code, t_date, buy_sell)

        # SELL 인 경우 없을 수 있음
        if len(cls_bond_data.df_bond_book) == 0:
            continue

        q_ = list()
        for col_nm in list_col_nm:
            try:
                q_.append(cls_bond_data.get_value(col_nm))
            except:
                q_.append('')
                print('err', bond_code, col_nm)

        list_res.append(q_)

    df = pd.DataFrame(list_res, columns=list_col_nm)
    df = df.sort_values('mty_date').reset_index(drop=True)

    return df

def get_tenor_booked_table(t_date
                           , df
                           , list_tenor_nm=None
                           , std_col='notional'):
    """
    만기 구간별 booked Table
    """

    if list_tenor_nm is None:
        list_tenor_nm = ['3M', '6M', '9M', '1Y', '18M', '2Y', '30M', '3Y', '4Y', '5Y', '7Y', '10Y',
                         '20Y']

    df_tenor_booked = pd.DataFrame(columns=list_tenor_nm, data=[[0] * len(list_tenor_nm)])
    for _, rows in df.iterrows():
        df_ = get_tenor_filled_row(t_date, rows[std_col], rows['mty_date'], list_tenor_nm)

        df_tenor_booked += df_

    return df_tenor_booked


def get_stat_data(
        stat_type
        , list_val
        , list_std=None
):
    """
    통계 데이터 반환

    :param stat_type: 통계 타입 (ex. SUM, AVG, WGT_AVG)
    :param list_val: 통계 모수 데이터 리스트
    :param list_std: WGT_AVG의 기준 데이터 필드
    :return:
    """
    if stat_type == 'SUM':

        res = sum(list_val)

    elif stat_type == 'AVG':

        res = np.mean(list_val)

    elif stat_type == 'WGT_AVG':

        if list_std is None:
            raise

        if sum(list_std) == 0:
            res = 0
        else:
            res = sum([x * y for x, y in zip(list_std, list_val)]) / sum(list_std)
    else:
        raise

    return res


def get_stat_table(df
                   , list_stat_col=None):
    """
    :param df:
    :param list_stat_col:
    :return:
    """

    if list_stat_col is None:
        list_stat_col = ['notional', 'dv01', 'duration', 'ytm', 'credit_sprd', 'swap_sprd',
                         'swap_sprd_tr_6m', 'swap_sprd_tr_1y']

    # ABS 와 같이 stat_col에 해당되는 데이터가 없는 경우가 있음
    list_stat_col = list(set(list_stat_col) & set(df.columns))

    q_ = list()
    for col_nm in list_stat_col:

        if col_nm in ['notional', 'dv01']:

            list_val = df[col_nm].to_list()
            stat_data = get_stat_data('SUM', list_val, None)

        elif col_nm in ['duration', 'dv01', 'ytm', 'credit_sprd', 'swap_sprd', 'swap_sprd_tr_6m',
                        'swap_sprd_tr_1y']:

            list_val = df[col_nm].to_list()
            list_std = df['notional'].to_list()
            stat_data = get_stat_data('WGT_AVG', list_val, list_std)
        else:
            raise

        q_.append(stat_data)

    df_res = pd.DataFrame(data=[q_], columns=list_stat_col)

    return df_res


def get_tenor_filled_row(
        close_date
        , notional
        , mty_date
        , list_tenor_nm=None
):

    if list_tenor_nm is None:
        list_tenor_nm = ['3M', '6M', '9M', '1Y', '18M', '2Y', '30M', '3Y', '4Y', '5Y', '7Y', '10Y', '20Y']

    df_tenor_booked = pd.DataFrame(columns=list_tenor_nm)

    is_filled = False  # 충족되는 만기 구간에 들어갔는지 유무

    bond_cvg = FicNumericPack().getcvg(close_date, mty_date) * 12  # 월 환산

    for tenor_nm in list_tenor_nm:

        # 이미 filled 됐다면 0 입력
        if is_filled:
            val = 0

        # filled 되지 않은 경우 탐색
        else:

            tenor_len = FicNumericPack().get_tenor_len(tenor_nm)

            if bond_cvg <= tenor_len:
                val = notional
                is_filled = True
            else:
                val = 0

        df_tenor_booked.loc[0, tenor_nm] = val

    return df_tenor_booked


def get_tenor_stats_table(
        df_data
        , val_name
        , wgt_name=None
        , stat_type='SUM'
        , list_tenor_nm=None
):
    """
    Tenor별 가중평균 ASW 산출
    """

    if list_tenor_nm is None:
        list_tenor_nm = ['3M', '6M', '9M', '1Y', '18M', '2Y', '30M', '3Y', '4Y', '5Y', '7Y', '10Y', '20Y']

    # 1. 재구조화
    df = df_data.copy()

    # 2 tenor 구간에 있는 종목 추출
    list_data = []

    # 3. wgt 기준 데이터
    list_std = None

    for i, tenor_nm in enumerate(list_tenor_nm):

        cvg_0 = FicNumericPack().get_tenor_len(list_tenor_nm[i]) / 12

        if stat_type == 'WGT_AVG':

            if i == 0:
                list_std = df.loc[df['cvg'] <= cvg_0, wgt_name].to_list()
                list_val = df.loc[df['cvg'] <= cvg_0, val_name].to_list()
            elif i == len(list_tenor_nm)-1:
                cvg_ex = FicNumericPack().get_tenor_len(list_tenor_nm[i - 1]) / 12
                list_std = df.loc[df['cvg'] > cvg_ex, wgt_name].to_list()
                list_val = df.loc[df['cvg'] > cvg_ex, val_name].to_list()
            else:
                cvg_ex = FicNumericPack().get_tenor_len(list_tenor_nm[i - 1]) / 12

                list_std = df.loc[(df['cvg'] > cvg_ex) & (df['cvg'] <= cvg_0), wgt_name].to_list()
                list_val = df.loc[(df['cvg'] > cvg_ex) & (df['cvg'] <= cvg_0), val_name].to_list()

        elif stat_type == 'SUM':

            if i == 0:
                list_val = df.loc[df['cvg'] <= cvg_0, val_name].to_list()
            elif i == len(list_tenor_nm)-1:
                cvg_ex = FicNumericPack().get_tenor_len(list_tenor_nm[i - 1]) / 12
                list_val = df.loc[df['cvg'] > cvg_ex, val_name].to_list()
            else:
                cvg_ex = FicNumericPack().get_tenor_len(list_tenor_nm[i - 1]) / 12
                list_val = df.loc[(df['cvg'] > cvg_ex) & (df['cvg'] <= cvg_0), val_name].to_list()

        elif stat_type == 'AVG':

            if i == 0:
                list_val = df.loc[df['cvg'] <= cvg_0, val_name].to_list()
            elif i == len(list_tenor_nm)-1:
                cvg_ex = FicNumericPack().get_tenor_len(list_tenor_nm[i - 1]) / 12
                list_val = df.loc[df['cvg'] > cvg_ex, val_name].to_list()
            else:
                cvg_ex = FicNumericPack().get_tenor_len(list_tenor_nm[i - 1]) / 12
                list_val = df.loc[(df['cvg'] > cvg_ex) & (df['cvg'] <= cvg_0), val_name].to_list()
        else:
            raise

        if len(list_val) > 0:
            stat_val = get_stat_data(stat_type, list_val, list_std)
        else:
            stat_val = 0

        list_data.append(round(stat_val, 1))

    res = pd.DataFrame(data=[list_data], columns=list_tenor_nm)

    return res


def create_notion_chg(t_date, ex_date):

    # MongoDB 호출
    cls_mongo_db = FiccMongoDB()
    cls_mongo_db.set_db('FiccReport')
    cls_mongo_db.set_collection('BookReport')

    dict_book_report_data_tdate = cls_mongo_db.coll.find_one({'date':t_date})['data']
    dict_book_report_data_ex_date = cls_mongo_db.coll.find_one({'date': ex_date})['data']

    head_name = 'std_col'
    group_name = "hierarchy_group"

    # 전일 대비 notional 변화 생성
    for sector_name in dict_book_report_data_tdate['sector'].keys():
        
        # 따로 그룹을 잡지 않는 raw 데이터
        if sector_name in ['전환/교환사채']:
            continue

        df_0 = pd.DataFrame(dict_book_report_data_tdate['sector'][sector_name][group_name])
        df_1 = pd.DataFrame(dict_book_report_data_ex_date['sector'][sector_name][group_name])

        if len(df_0) == 0:
            continue

        # 신규로 생긴 그룹인 경우 이전 데이터가 없어 chg값을 못만듬. 따라서 평가일 df_0를 copy 한다.
        if len(df_1) == 0:
            df_1 = df_0.copy()
            for i in df_1.index:
                df_1.loc[i] = [0 for _ in range(len(df_1.columns))]

        df_merge = pd.merge(left=df_0[[head_name, 'high_col', 'notional']],
                            right=df_1[[head_name, 'high_col', 'notional']], how='left', on=[head_name, 'high_col'])

        df_merge['notional_chg'] = df_merge['notional_x'] - df_merge['notional_y']

        df = pd.merge(left=df_0, right=df_merge[[head_name, 'high_col', 'notional_chg']],
                      on=[head_name, 'high_col', 'high_col'], how='left')

        # 신규 취득 시 , notional 값 대체
        df.loc[df['notional_chg'].isna(), 'notional_chg'] = df.loc[df['notional_chg'].isna(), 'notional']

        last_col = df.columns[-1]
        col_data = df.pop(last_col)

        df.insert(2, last_col, col_data)

        dict_book_report_data_tdate['sector'][sector_name][group_name] = df.to_dict()

    return dict_book_report_data_tdate

def set_high_col(df_hcy):

    df = df_hcy.copy()
    max_hcy_val = df['hierarchy'].max()

    df['high_col'] = ''

    for i, rows in df.iterrows():

        std_col = rows['std_col']
        hcy_val = rows['hierarchy']  # 내 계층

        # 1. 본인 row의 윗줄 중 hierarchy 값이 상단인 것들을 찾는다.
        for n in range(i, -1, -1):

            if hcy_val == max_hcy_val:
                break
            else:

                if hcy_val + 1 == df.loc[n, 'hierarchy']:
                    high_col = df.loc[n, 'std_col']
                    df.loc[i, 'high_col'] = high_col + df.loc[i, 'high_col']
                    break

    return df


def get_df_hierarchy(t_date, df, list_std_col, list_sort=None, group_name=None):

    if list_sort is None:
        list_sort = ['notional', 'dv01']

    cls_hcy = HierarchyRefactor(list_std_col, list_sort, t_date=t_date, group_name=group_name)
    cls_hcy.run(df, list_std_col)

    df_res = cls_hcy.get_hierarchy_data()
    df_res = df_res.reset_index(drop=True)
    df_res = set_high_col(df_res)

    return df_res


def get_rate_id(bond_code):
    query = f'''
    select * from fic_bond_cpn
    where 1=1
    and bond_code = '{bond_code}'
    '''
    df = pd.read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

    rate_id = df['rate_id'].values[0]

    return rate_id


def get_curve_id(t_date, rate_id):
    query = f'''
    select * from mmkt_rate
    where 1=1
    and tdate = '{t_date}'
    and rate_id = '{rate_id}'
    '''
    df = pd.read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

    curve_id = df['curve_id'].values[0]

    return curve_id


def get_curve_nm(curve_id):
    query = f'''
    select curve_id, utl_raw.cast_to_raw(curve_id_kr) as curve_id_kr from SECTOR_CURVE_GRADE
    where 1=1
    and curve_id = '{curve_id}'
    '''
    df = pd.read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
    df["curve_id_kr"] = df["curve_id_kr"].apply(lambda x: x.decode('euc-kr') if pd.notnull(x) else pd.NaT)

    res = df['curve_id_kr'].values[0]

    return res


def get_tenor_nm(t_date, rate_id):
    query = f'''
    select * from mmkt_rate
    where 1=1
    and tdate = '{t_date}'
    and rate_id = '{rate_id}'
    '''
    df = pd.read_sql(query, server.conn)
    df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환

    tenor_name = df.loc[df['rate_id'] == rate_id, 'tenor_name'].values[0]

    return tenor_name


def get_base_rate_nm(t_date, bond_code):
    """
    변동금리의 기준금리 반환
    """
    rate_id = get_rate_id(bond_code)

    if rate_id == 'FIXED':
        res = ''
    else:
        curve_id = get_curve_id(t_date, rate_id)
        tenor_name = get_tenor_nm(t_date, rate_id)

        curve_nm = get_curve_nm(curve_id)

        res = curve_nm + tenor_name

    return res

def shift_excel_column(shift: int, col_letter='A') -> str:
    """
    index(숫자) => 엑셀 열값으로 변환

    :param shift:
    :param col_letter:
    :return:
    """

    col_num = column_index_from_string(col_letter)
    new_col_num = col_num + shift

    return get_column_letter(new_col_num)


def set_tenor_metrix(t_date):
    """
    Tenor Metirx 데이터 DB 업데이트
    :param t_date:
    :return:
    """

    cls_mongo_db = FiccMongoDB()
    cls_mongo_db.set_db('FiccReport')
    cls_mongo_db.set_collection('BookReport')

    dict_t = cls_mongo_db.coll.find_one({'date': t_date})['data']

    dict_t['tenor_metrix'] = dict()

    for stat_info in LIST_STAT_INFO:
        stat_type = stat_info[1]
        val_name = stat_info[0]
        wgt_name = stat_info[2]

        set_stat_data(dict_t, t_date, stat_type, val_name, wgt_name)

    cls_mongo_db.coll.delete_many({'date': t_date})

    dict_data = {
        'date': t_date
        , 'data': dict_t
    }

    cls_mongo_db.coll.insert_one(dict_data)


def set_book_flow(t_date):
    """
    BOOK FLOW 데이터 DB 업데이트
    :param t_date:
    :return:
    """

    cls_mongo_db = FiccMongoDB()
    cls_mongo_db.set_db('FiccReport')
    cls_mongo_db.set_collection('BookReport')

    dict_t = cls_mongo_db.coll.find_one({'date': t_date})['data']

    df = get_df_port_flow(t_date)

    # book_flow 데이터셋 삽입
    dict_t['book_flow'] = df.to_dict(orient='record')

    # 기존 dict 데이터 삭제
    cls_mongo_db.coll.delete_many({'date': t_date})

    # 새로운 dict 데이터 갱신
    dict_data = {
        'date': t_date
        , 'data': dict_t
    }

    # DB 업로드
    cls_mongo_db.coll.insert_one(dict_data)


def set_stat_data(
        dict_table_info
        , t_date
        , stat_type
        , val_name
        , wgt_name=None
        , list_tenor_nm=None):
    """
    dict_table_info 내 'tenor_metrix' 항목 데이터 생성
    """

    if list_tenor_nm is None:
        list_tenor_nm = ['3M', '6M', '9M', '1Y', '18M', '2Y', '30M', '3Y', '4Y', '5Y', '7Y', '10Y', '20Y']

    q_ = []
    for sector in dict_table_info['sector'].keys():

        if dict_table_info['sector'][sector]['raw'] is None:

            df_ = pd.DataFrame(index=[sector]
                               , data=[[0] * len(list_tenor_nm)]
                               , columns=list_tenor_nm)
            q_.append(df_)

        else:
            df = pd.DataFrame(dict_table_info['sector'][sector]['raw'])
            df['cvg'] = df['mty_date'].apply(lambda x: FicNumericPack().getcvg(t_date, x))

            # 전환/교환사채는 통계치가 notional, dv01 외에는 없음!
            if (sector == '전환/교환사채') & (val_name not in ['notional', 'dv01']):
                df_ = pd.DataFrame(index=[sector]
                                   , data=[[0] * len(list_tenor_nm)]
                                   , columns=list_tenor_nm)
                q_.append(df_)
            else:
                df_ = get_tenor_stats_table(df, val_name, wgt_name, stat_type=stat_type)
                df_.index = [sector]

            q_.append(df_)

    dict_table_info['tenor_metrix'][val_name] = pd.concat(q_).to_dict()


def get_df_port_flow(t_date):
    """
    Book Summary 첫페이지 Book Flow에 해당되는 DataFrame
    """

    cls_mongo_db = FiccMongoDB()
    cls_mongo_db.set_db('FiccReport')
    cls_mongo_db.set_collection('BookReport')

    dict_t = cls_mongo_db.coll.find_one({'date': t_date})['data']

    list_sector = list(dict_t['sector'].keys())
    list_sector.insert(0, '총계')

    q_ = list()

    for sector_nm in list_sector:

        # book_flow 에서 전환/교환사채는 제외하고 연산
        if sector_nm == '전환/교환사채':
            continue

        for stat_info in LIST_STAT_INFO:
            stat_type = stat_info[1]
            val_name = stat_info[0]
            wgt_name = stat_info[2]

            val = sector_stat_data(dict_t, sector_nm, stat_type, val_name, wgt_name)

            q_.append([t_date, sector_nm, val_name, val])

            if (sector_nm == '총계') & (val_name == 'notional'):
                total_notional = val

            if val_name == 'notional':
                q_.append([t_date, sector_nm, 'notional_ratio', int(val/total_notional*100)])

    df = pd.DataFrame(data=q_, columns=['tdate', 'sector_nm', 'val_name', 'val'])

    return df


def sector_stat_data(
        dict_table_info
        , sector_nm
        , stat_type
        , val_name
        , wgt_name=None
):
    list_std = None

    if sector_nm == '총계':

        # wgt를 사용하는 통계에서 '전환/교환사채' 는 제외하고 연산한다.
        if wgt_name is not None:
            list_val = [val for sublist in pd.DataFrame(dict_table_info['tenor_metrix'][val_name]).loc[:'CP/STB'].values for val in
                        sublist]
            list_std = [val for sublist in pd.DataFrame(dict_table_info['tenor_metrix']['notional']).loc[:'CP/STB'].values for val in
                        sublist]
        else:
            list_val = [val for sublist in pd.DataFrame(dict_table_info['tenor_metrix'][val_name]).values for val in
                        sublist]

    else:

        list_val = [val[sector_nm] for val in dict_table_info['tenor_metrix'][val_name].values()]

        if wgt_name is not None:
            list_std = [val[sector_nm] for val in dict_table_info['tenor_metrix'][wgt_name].values()]

    res = get_stat_data(stat_type, list_val, list_std)

    return res