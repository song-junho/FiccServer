
from fastapi import APIRouter
from server.jobs.batch import *
import server
import asyncio
import pickle
import signal
import psutil
import time

router = APIRouter(
    prefix="/utils"
)


def lock_reset():
    for key_nm in server.redis_client.keys():
        if "lock" in str(key_nm):
            server.redis_client.delete(key_nm)

@router.get("/cache_reset")
async def cache_reset():
    '''
    redis cache reset
    :return:?
    '''
    server.redis_client.flushdb()

@router.get("/shutdown")
async def shutdown():
    '''
    서버 실행 중지
    :return:?
    '''

    df_worker_monitor = pickle.loads(server.redis_client.get('worker_monitor'))

    for _, rows in df_worker_monitor.iterrows():

        if rows["status"] == "RUN":

            loop_count = 0
            while True:

                parent = psutil.Process(rows["worker"])
                children = parent.children(recursive=True)
                child_pids = [child.pid if 'python' in child.name() else '' for child in children]
                if '' in child_pids:
                    child_pids.remove('')

                if len(child_pids) == 0:

                    if loop_count == 0:

                        df_worker_monitor = df_worker_monitor.loc[df_worker_monitor["worker"] != rows["worker"]].reset_index(drop=True)

                        server.redis_client.set('worker_monitor', pickle.dumps(df_worker_monitor))

                        os.kill(rows["worker"], signal.SIGTERM)
                        server.logger.logging_info('Worker Deleted')
                        lock_reset()
                        server.redis_client.delete('task_monitor')
                        break

                    else:
                        df_worker_monitor.loc[df_worker_monitor["worker"] == rows["worker"], "status"] = "NONE"
                        df_worker_monitor.loc[df_worker_monitor["worker"] == rows["worker"], "task_nm"] = ""

                        server.redis_client.set('worker_monitor', pickle.dumps(df_worker_monitor))

                        server.logger.logging_info('Worker Stopped')
                        lock_reset()
                        server.redis_client.delete('task_monitor')
                        break

                for pid in child_pids:
                    os.kill(pid, signal.SIGTERM)

                time.sleep(5)

                loop_count += 1

