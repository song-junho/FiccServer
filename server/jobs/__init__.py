import time
import server
import pickle
import pandas as pd
from datetime import datetime

class Job:

    def __init__(self, list_task, job_nm):

        self.pid = None
        self.start_time = None
        self.end_time = None

        self.list_task = list_task
        self.job_nm = job_nm

    def set_pid(self, pid):
        self.pid = pid

    def get_status(self, task):
        """
        task_status 반환

        :param task:
        :return:
        """

        try:
            df = pickle.loads(server.redis_client.get("task_monitor"))
            t_status = df.loc[df["task_nm"] == type(task).__name__, "status"].values[0]
        except:
            print(type(task).__name__)
            raise

        return t_status

    def run(self):

        self.start_time = datetime.today().strftime("%Y-%m-%d %H:%M:%S")

        for task in self.list_task:
            # task 동시 참조 방지
            with server.redis_client.lock("task_lock" + "_" + task.task_nm):

                while True:

                    task.set_pid(self.pid)
                    t_status = self.get_status(task)

                    if t_status == "NONE":
                        try:
                            task.run()
                            break
                        except Exception as e:
                            raise
                    elif t_status == "RUN":
                        time.sleep(10)
                        continue
                    elif t_status == "SUCCESS":
                        break

            t_status = self.get_status(task)

            if t_status == "SUCCESS":
                continue
            elif t_status == "FAIL":
                raise
            else:
                raise

        self.end_time = datetime.today().strftime("%Y-%m-%d %H:%M:%S")
        run_time = (pd.to_datetime(self.end_time) - pd.to_datetime(self.start_time)).seconds





