from server.lib import easily_used
from server.api.batch.config import task_name_config
import pandas as pd
import pickle
import server
from server.lib.sub_module.check_data import *

def get_batch_monitor(tdate):
    qeury = f"""
        select *
        from (
            select l.*, row_number() over (partition by module_nm order by start_time desc) as rn
              from fic_server_log l
              where l.close_date = '{tdate}'
                and success = 1
        )
        where rn = 1
            
    """
    df = easily_used.request_query(qeury)

    df['close_date'] = df['close_date'].map(easily_used.fdate10).map(str)

    return df


def get_close_monitor(tdate):

    qeury = f"""
        select *
        from (
            select l.*, row_number() over (partition by MACRO_NAME order by start_time desc) as rn
              from fic_close_log l
              where l.target_date = '{tdate}'
        )
        where rn = 1

    """
    df = easily_used.request_query(qeury)

    df['target_date'] = df['target_date'].map(easily_used.fdate10).map(str)

    return df

def fetch_task_list(tdate, batch_type):
    #tdate: 마감 타겟일자 batch_type: 'AM' OR 'PM'
    if batch_type == "AM":
        ls = [[key, item['CLASS_NAME'], item['API'], item['DESCRIPTION']] for key, item in task_name_config.items()]
        df = pd.DataFrame(ls, columns=['task_name', 'class_name', 'api_name', 'description'])

        cache = server.redis_client.get('task_monitor')
        if cache == None:
            df_redis = pd.DataFrame([], columns=['task_nm', 'start_time', 'value_date', 'end_time', 'run_time', 'status'])
        else:
            df_redis = pickle.loads(server.redis_client.get('task_monitor'))
            df_redis = df_redis[df_redis['value_date'] == tdate]
        df_ret = df.merge(df_redis, left_on='class_name', right_on='task_nm', how='left')

        df_db = get_batch_monitor(tdate)
        df_db['success'] = df_db['success'].map({1:'SUCCESS', 0: 'FAIL'}).fillna('WAIT')
        df_db['run_time_db'] = (pd.to_datetime(df_db['end_time'], errors='coerce') - pd.to_datetime(df_db['start_time'], errors='coerce')).dt.total_seconds().fillna('-')
        df_final = df_ret.merge(df_db, left_on='class_name', right_on='module_nm', how='left', suffixes=("", "_db"))

        df_final['final_start_time'] = df_final[['start_time', 'start_time_db']].bfill(axis=1).iloc[:, 0].fillna('-')
        df_final['final_end_time'] = df_final[['end_time', 'end_time_db']].bfill(axis=1).iloc[:, 0].fillna('-')
        df_final['final_status'] = df_final[['status', 'success']].bfill(axis=1).iloc[:, 0].fillna('-')
        df_final['final_run_time'] = df_final[['run_time', 'run_time_db']].bfill(axis=1).iloc[:, 0].fillna('-')
        df_final['final_status'] = df_final[['status', 'success']].bfill(axis=1).iloc[:, 0].fillna('WAIT')
        df_final = df_final.reindex(columns=['task_name', 'class_name', 'api_name', 'description', 'final_start_time', 'final_end_time', 'final_run_time','final_status'])
        df_final['num'] = range(1, len(df) + 1)
        return df_final.to_dict(orient="records")
    else:
        return [{}]

def fetch_batch_monitor(tdate):
    df = get_batch_monitor(tdate)
    return df.to_dict(orient="records")

def fetch_check_batch(tdate, module_nm):
    if module_nm in ['send_eqder_dcf_morning', 'send_eqder_dcf']:
        df = get_close_monitor(tdate)
        ret = df[df.macro_name == module_nm]
    else:
        df = get_batch_monitor(tdate)
        ret = df[df.module_nm == module_nm]

    if len(ret) == 0:
        is_done = '미완료'
    else:
        is_done = '완료'
    return [{'is_done': is_done}]

def fetch_error_msg(tdate):
    ls_func = [check_kap_price, check_bond_risk, check_swap_risk, check_new_bond_info, check_new_bond_sector, check_bond_cpn, check_swap_schedule, check_bond_analytics, check_infomax_data_upload, check_infomax_slb_data, check_slb_fee_info, check_mmkt_ccy_basic]
    msg = ''
    for func in ls_func:
        ret = func(tdate)
        if ret['status'] == False:
           msg += ret['msg'] + '\n'
    if msg == '':
        msg = '기본 에러 확인 이상 없음.'
    return [{'msg': msg}]

def fetch_market_check(tdate):
    dict_func = {
        'dts': check_dts,
        'bb': check_batch,
        'infomax': check_infomax_data_upload,
        'basic': check_mmkt_ccy_basic,
        'etc':check_slb_fee_info
    }
    res_dict = {}
    for key in dict_func:
        ret = dict_func[key](tdate)
        if ret['status'] == False:
            res_dict[key] = 'FAIL'
        else:
            res_dict[key] = 'SUCCESS'

    return [res_dict]

def fetch_risk_check(tdate):
    dict_func = {
        'bond_delta': check_bond_risk,
        'swap_delta': check_swap_risk,
        'bond_theta': check_bond_theta,
        'swap_theta': check_swap_theta,
        'analytics': check_bond_analytics
    }
    res_dict = {}
    for key in dict_func:
        ret = dict_func[key](tdate)
        if ret['status'] == False:
            res_dict[key] = 'FAIL'
        else:
            res_dict[key] = 'SUCCESS'

    return [res_dict]