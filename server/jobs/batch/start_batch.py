import server
from server.jobs import Job
from server.jobs.batch.task import Task

from server.jobs.batch import (
    GenTradeInfo, GenCpnAndFixingCpn, CalcCloseBond, CalcCloseSwap, CalcCloseSpot,
    CalcSwapEtc, CloseEqty, CloseCpFunding, CalcFunding, CalcEtc, CalcFwdCcy,
    UpdateCcpAdjustment, CcySwapUpdate, CalcMktRateExp, CalcPv01, GenCcyBasisSlope,
    CalcBizOneCashFlow, CalcStatData, ConvexAdjust, CloseAnalytics, #UpdateKpSectorRate,
    SetCurves, SetRisk, CloseCarryMorning, Ccypart1closeRenewal,
    CloseCurveRiskNight, AdjustSofrswapRisk, CheckCurveRiskData, CloseCurveRisk, CreateInfomaxMIN3
                               )
from server.jobs.test_op import create_copy_table
from multiprocessing import Process
import pickle
import pandas as pd
import config
from datetime import timedelta
import os

class StartBatch(Task):

    """
    배치 전체 실행

     . 멀티프로세스 구조에서 각 프로세스간에 task(class)의 자원(status)를 공유하기 위해서는 BaseManager를 활용해야함.
     . 그러나, 이는 Proxy signal 간 데이터 공유라 속도 저하 이슈가 있음
     . 멀티프로세스를 통한 효율성 향상에 위배됨.
     . 조금 부자연스러울 수 있으나, 다른 데이터구조(list, dict)를 통해 task의 status를 관리하는 것이 더 나을 것으로 판단.

      . redis(cache) 자원 사용 [최종]
        - task_monitor(key)에 해당 되는 dataframe을 생성해 task의 진행 과정을 관리한다.
        - task의 status를 변경 하는 경우 동시 참조 방지를 위해 process가 lock을 건다.

    """

    def __init__(self, logger, close_date):

        super().__init__(logger, close_date, self.__class__.__name__)

    def set_job(self, job_nm, batch_type):

        self.list_task = []

        # 1. 오전 배치
        if batch_type == "AM":

            if job_nm == "ALL_SERIAL":

                self.all_task = Job([
                    GenTradeInfo(server.logger, self.close_date)
                    , GenCpnAndFixingCpn(server.logger, self.close_date)
                    , CalcCloseBond(server.logger, self.close_date)
                    , CalcCloseSwap(server.logger, self.close_date)
                    , CalcCloseSpot(server.logger, self.close_date)
                    , CalcSwapEtc(server.logger, self.close_date)
                    , CloseEqty(server.logger, self.close_date)
                    , CloseCpFunding(server.logger, self.close_date)
                    , CalcFunding(server.logger, self.close_date)
                    , CalcEtc(server.logger, self.close_date)
                    , CalcFwdCcy(server.logger, self.close_date)
                    , UpdateCcpAdjustment(server.logger, self.close_date)
                    , CcySwapUpdate(server.logger, self.close_date)
                    , CalcMktRateExp(server.logger, self.close_date)
                    , CalcPv01(server.logger, self.close_date)
                    , GenCcyBasisSlope(server.logger, self.close_date)
                    #, UpdateKpSectorRate(server.logger, self.close_date)
                    , CalcBizOneCashFlow(server.logger, self.close_date)
                    , CalcStatData(server.logger, self.close_date)


                    , CloseCurveRisk(server.logger, self.close_date)
                    # , ConvexAdjust(server.logger, self.close_date)
                    , CloseAnalytics(server.logger, self.close_date)
                    ], "ALL_SERIAL"
                )

                self.list_task.append([self.all_task])

            elif job_nm == "ALL_PARALLEL":

                self.job_0 = Job([
                    GenTradeInfo(server.logger, self.close_date)
                    , GenCpnAndFixingCpn(server.logger, self.close_date)
                    , CalcCloseBond(server.logger, self.close_date)
                    , CalcCloseSwap(server.logger, self.close_date)
                    , CalcCloseSpot(server.logger, self.close_date)
                    , CalcSwapEtc(server.logger, self.close_date)
                    , CloseEqty(server.logger, self.close_date)
                    , CalcEtc(server.logger, self.close_date)
                    , CalcFunding(server.logger, self.close_date)
                    , CalcFwdCcy(server.logger, self.close_date)
                ], "job_0")

                self.job_1 = Job([
                    GenTradeInfo(server.logger, self.close_date)
                    , GenCpnAndFixingCpn(server.logger, self.close_date)
                    , CalcCloseSwap(server.logger, self.close_date)
                    , CloseEqty(server.logger, self.close_date)
                    , CloseCpFunding(server.logger, self.close_date)
                    , UpdateCcpAdjustment(server.logger, self.close_date)
                    #여기에 펀딩 카피
                ], "job_1")

                self.job_2 = Job([
                    CcySwapUpdate(server.logger, self.close_date)
                    , CalcMktRateExp(server.logger, self.close_date)
                    , CalcPv01(server.logger, self.close_date)
                    , GenCcyBasisSlope(server.logger, self.close_date)
                    #, UpdateKpSectorRate(server.logger, self.close_date)
                    , CalcBizOneCashFlow(server.logger, self.close_date)
                    , CalcStatData(server.logger, self.close_date)
                ], "job_2")

                self.job_3 = Job([
                    CloseCurveRisk(server.logger, self.close_date)
                    # , ConvexAdjust(server.logger, self.close_date)
                    #, CloseAnalytics(server.logger, self.close_date)
                ], "job_3")

                self.job_4 = Job([
                    #CloseCarryMorning(server.logger, self.close_date)
                    CreateInfomaxMIN3(server.logger, self.close_date)
                ], "job_4")

                self.list_task.append([self.job_0, self.job_1])
                self.list_task.append([self.job_2, self.job_3, self.job_4])

        # 2. 저녁 배치(E파 전송 제외)
        elif batch_type == "PM":

            if job_nm == "ALL_SERIAL":
                self.all_task = Job([
                    Ccypart1closeRenewal(server.logger, self.close_date)
                    , CloseCurveRiskNight(server.logger, self.close_date)
                    , AdjustSofrswapRisk(server.logger, self.close_date)
                    # , CheckCurveRiskData(server.logger, self.close_date)
                ], "ALL_SERIAL"
                )
                self.list_task.append([self.all_task])

        else:
            raise

        # task_monitor 초기화
        q_ = []
        for phase in self.list_task:
            for job in phase:
                for task in job.list_task:

                    q_.append(pd.DataFrame(columns=["pid", "task_nm", "status", "value_date", "start_time", "end_time", "run_time"],
                                   data=[['', type(task).__name__, "NONE", 0, 0, 0, 0]]))
        df_task_monitor = pd.concat(q_)
        df_task_monitor = df_task_monitor.drop_duplicates("task_nm").reset_index(drop=True)  # 중복 제거

        # task monitor 캐시 공간에 저장
        server.redis_client.set("task_monitor", pickle.dumps(df_task_monitor), timedelta(seconds=6000))

        # task montior lock 삭제
        server.redis_client.delete('task_monitor_lock')

    def mp_func(self, pid, job):

        server.close_date = self.close_date
        job.set_pid(os.getpid())
        job.run()

    def run_job(self, job_nm, batch_type):

        self.set_job(job_nm, batch_type)

        if batch_type == "AM":

            if job_nm == "ALL_PARALLEL":

                # multiprocess 실행
                process_list = []
                for i, phase in enumerate(self.list_task):
                    for job in phase:
                        p = Process(target=self.mp_func, args=("phase_" + str(i), job))
                        p.start()
                        process_list.append(p)
                    for proc in process_list:
                        proc.join()

                    # Job 수행 결과 'FAIL' 이 있는 경우, 다음 Phase 로 넘어가지 않는다.
                    df = pickle.loads(server.redis_client.get('task_monitor'))
                    if "FAIL" in df["status"].to_list():
                        raise df.loc[df["status"] == "FAIL", "task_nm"].values[0] + " FAIL"

            elif job_nm == "ALL_SERIAL":
                self.mp_func("phase_0", self.list_task[0][0])
            else:
                raise

        elif batch_type == "PM":
            if job_nm == "ALL_SERIAL":
                self.mp_func(job_nm, self.list_task[0][0])
            else:
                raise
        else:
            raise "존재하지 않는 batch_type: " + batch_type

    def run(self, **kwargs):

        super().run()
        try:
            batch_type = kwargs["batch_type"]

            # task_monitor 정의
            if server.redis_client.get("task_monitor") is None:
                # task monitor 생성
                df = pd.DataFrame(columns=["task_nm", "value_date", "start_time", "end_time", "run_time", "result"])
                df["task_nm"] = config.TASK_LIST[batch_type]
                df["value_date"] = ''
                df["start_time"] = ''
                df["end_time"] = ''
                df["run_time"] = ''
                df["result"] = 'NONE'
                df = df.rename(columns={"result": "status"})

                server.redis_client.set("task_monitor", pickle.dumps(df), timedelta(seconds=6000))

            self.run_job(kwargs["job_nm"], batch_type)

            # 테스트 배치가 아닌 경우 원본 테이블 백업
            if server.IS_TEST is False:
                create_copy_table(self.close_date, 'python')

        except Exception as e:

            self.fail(e)

        self.success()
