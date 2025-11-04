import os
import cx_Oracle
import server
import pandas as pd
import config
import pickle
from datetime import timedelta

def set_worker(task_nm):

    with server.redis_client.lock("worker_monitor_lock"):

        df_worker_monitor = pickle.loads(server.redis_client.get('worker_monitor'))
        df_worker_monitor.loc[df_worker_monitor["worker"] == os.getpid(), "status"] = "RUN"
        df_worker_monitor.loc[df_worker_monitor["worker"] == os.getpid(), "task_nm"] = task_nm

        server.redis_client.set('worker_monitor', pickle.dumps(df_worker_monitor))

def set_task_monitor(task_nm, close_date):

    with server.redis_client.lock("task_monitor_lock"):

        cache = server.redis_client.get("task_monitor")
        if cache is None:
            # task monitor 생성
            df = pd.DataFrame(columns=["pid", "task_nm", "value_date", "start_time", "end_time", "run_time", "status"])
            df = pd.concat([df, pd.DataFrame({
                df.columns[0]: [os.getpid()]
                , df.columns[1]: [task_nm]
                , df.columns[2]: [close_date]
                , df.columns[3]: ['']
                , df.columns[4]: ['']
                , df.columns[5]: ['']
                , df.columns[6]: ['NONE']
            })])

            server.redis_client.set("task_monitor", pickle.dumps(df), timedelta(seconds=6000))
        else:
            df = pickle.loads(cache)

            # 해당 Task 가 monitor 에 없는 경우 추가
            if len(df[df["task_nm"] == task_nm]) == 0:

                df = pd.concat([df, pd.DataFrame({
                    df.columns[0]: [os.getpid()]
                    , df.columns[1]: [task_nm]
                    , df.columns[2]: [close_date]
                    , df.columns[3]: ['']
                    , df.columns[4]: ['']
                    , df.columns[5]: ['']
                    , df.columns[6]: ['NONE']
                })])
                server.redis_client.set("task_monitor", pickle.dumps(df), timedelta(seconds=6000))

            else:
                status = df.loc[df["task_nm"] == task_nm, "status"].values[0] == 'SUCCESS'
                if status in ['SUCCESS', 'FAIL', 'NONE']:
                    df.loc[df["task_nm"] == task_nm, "pid"] = os.getpid()
                    df.loc[df["task_nm"] == task_nm, "task_nm"] = task_nm
                    df.loc[df["task_nm"] == task_nm, "value_date"] = close_date
                    df.loc[df["task_nm"] == task_nm, "start_time"] = ''
                    df.loc[df["task_nm"] == task_nm, "end_time"] = ''
                    df.loc[df["task_nm"] == task_nm, "run_time"] = ''
                    df.loc[df["task_nm"] == task_nm, "status"] = 'NONE'

                elif status == 'RUN':
                    raise task_nm + ' 이미 실행 중 입니다.'