from abc import *
from datetime import datetime
import server
import pickle
import pandas as pd
from datetime import timedelta
from server.db.connection import *
from server.util import monitor

__all__ = ["Task"]
class Task(metaclass=ABCMeta):

    def __init__(self, logger, close_date, task_nm=None):

        self.start_time = None
        self.end_time = None

        self.pid = None
        self.task_nm = task_nm

        self.logger = logger

        self.close_date = close_date

        # task_monitor 정의
        monitor.set_task_monitor(self.task_nm, self.close_date)

        # DB 연결 확인
        check_db_conn()

    def set_pid(self, pid):
        # task를 수행 중인 process_id
        self.pid = pid

    def set_task_status(self, status):
        """
        task_status 반환

        :param task:
        :return:
        """
        with server.redis_client.lock("task_monitor_lock"):
            # 서로 다른 Process의 동시 참조 방지
            try:
                df = pickle.loads(server.redis_client.get("task_monitor"))
            except:
                print("redis error")
                monitor.set_task_monitor(self.task_nm, self.close_date)
            df.loc[df["task_nm"] == self.task_nm, "pid"] = self.pid
            df.loc[df["task_nm"] == self.task_nm, "status"] = status
            df.loc[df["task_nm"] == self.task_nm, "value_date"] = self.close_date

            run_time = 0
            if status == "RUN":
                self.start_time = datetime.today().strftime("%Y-%m-%d %H:%M:%S")

                df.loc[df["task_nm"] == self.task_nm, "start_time"] = datetime.today().strftime("%Y-%m-%d %H:%M:%S")
            else:
                self.end_time = datetime.today().strftime("%Y-%m-%d %H:%M:%S")
                try:
                    df.loc[df["task_nm"] == self.task_nm, "end_time"] = self.end_time

                    run_time = (pd.to_datetime(self.end_time) - pd.to_datetime(self.start_time)).seconds

                    df.loc[df["task_nm"] == self.task_nm, "run_time"] = run_time
                except:
                    print(self.task_nm)

            server.redis_client.set("task_monitor", pickle.dumps(df), timedelta(seconds=6000))

    def run(self, task_nm=None):
        self.logger.logging_info("START " + self.task_nm)

        if self.task_nm != "StartBatch":
            self.set_task_status("RUN")

    def fail(self, e):
        self.set_task_status("FAIL")

        if len(e.args) > 0:
            self.logger.insert_db(self.task_nm, self.start_time, self.end_time, str(e.args[0]), 0)
        else:
            self.logger.insert_db(self.task_nm, self.start_time, self.end_time, str(e), 0)

        self.logger.logging_error(self.task_nm)
        server.conn.rollback()

        raise e

    def success(self):

        server.conn.commit()

        self.set_task_status("SUCCESS")

        self.logger.logging_info("END " + self.task_nm)
        self.logger.insert_db(self.task_nm, self.start_time, self.end_time, "", 1)

        server.conn.commit()