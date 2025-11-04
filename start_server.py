import uvicorn
from fastapi import FastAPI
from server.api import batch, curves, test_op, utils, schedule, rp, db, batch_monitor, etc, vbond, pricer
from server.lib import easily_used
import os
import redis
import psutil
import pickle
import schedule as sched
from server.api.batch import *
import threading
from server.lib import batch_scheduler

app = FastAPI()
redis_client = redis.StrictRedis(host="10.20.6.62", port=6379, charset="utf-8", db=0, max_connections=20)

global is_scheduled
worker_num = 8

# 라우터 정의
app.include_router(batch.router)
# app.include_router(excel_report.routes)
app.include_router(curves.router)
app.include_router(test_op.router)
app.include_router(utils.router)
app.include_router(schedule.router)
app.include_router(rp.router)
app.include_router(db.router)
app.include_router(batch_monitor.router)
app.include_router(etc.router)
app.include_router(vbond.router)
app.include_router(pricer.router)

@app.on_event("startup")
def startup_event():
    time.sleep(os.getpid()/10000)
    if redis_client.get('is_lock') is None:
        redis_client.set('is_lock', 'True')

        # ip 주소가 10.20.6.62 인 블벅 pc에서만 예약작업 스케쥴링
        if easily_used.get_local_ip() == '10.20.6.62':

            # 민평3사 데이터 업데이트
            #sched.every().day.at('06:10').do(batch_scheduler.batch_ytm_min3)

            # 전 영업일 작업
            sched.every().day.at('06:45').do(batch_scheduler.batch_morning_start)
            # 당일 작업 (1) - 매매기준율 업로드 - MMKT_CCY_BAISC 테이블 업로드
            sched.every().day.at('09:25').do(batch_scheduler.run_batch_upload_basic_rate)

            # 당일 작업 (1) - 해외채권 데이터 업로드 - MMKT_BL_BOND_YIELD 테이블 업로드
            sched.every().day.at('16:58').do(batch_scheduler.run_batch_upload_us_bond)

            thread = threading.Thread(target=batch_scheduler.schedule_runner, daemon=True)
            thread.start()
            server.redis_client.set('scheduled_task', pickle.dumps(list(sched.get_jobs())))
            print(os.getpid(), "batch is scheduled")

    return 0

if "main" in __name__:

    if __name__ == "__main__":

        redis_client.flushdb()

        # main server PID 저장
        redis_client.set('MAIN_SERVER_ID', os.getpid())

        uvicorn.run("start_server:app", host="0.0.0.0", port=8000, workers=worker_num, access_log=False)

    else:
        # worker monitor 생성
        if redis_client.get('worker_monitor') is None:
            if redis_client.get('MAIN_SERVER_ID') is not None:

                main_server_id = int(redis_client.get('MAIN_SERVER_ID'))
                parent = psutil.Process(main_server_id)
                children = parent.children(recursive=False)
                child_pids = [child.pid if 'python' in child.name() else '' for child in children]
                if '' in child_pids:
                    child_pids.remove('')
                df = pd.DataFrame({
                    "worker": child_pids
                    , "status": ["NONE" for _ in range(len(child_pids))]
                    , "task_nm": ["" for _ in range(len(child_pids))]
                }).reset_index(drop=True)

                redis_client.set('worker_monitor', pickle.dumps(df))
