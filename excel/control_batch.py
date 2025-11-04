import xlwings as xw
import pandas as pd

class ControlBatch:
    """
    ControlBatch.xlsm 을 다루기 위한 Class
    """

    def __init__(self):

        self.bk = None
        self.sh_batch = None
        self.df_job_log = None
        self.df_task_log = None

    # 블룸버그PC로 엑셀 어플리케이션 생성 시, 오류가 발생함..
    # 따라서 엑셀을 켜놓고 서버를 실행해야 한다.
    def set_book(self):

        file_path = r"C:\Users\Administrator\Desktop\개발\control_batch.xlsm"

        # 실행중인 엑셀 어플리케이션 하나에 control_batch를 실행시킨다.
        # -21473570 에러 발생 시, 어플리케이션 내 경고 상태창이 있는지 확인한다!
        # VBA가 실행 중인 경우 에러가 발생한다.
        app = None
        for _app in xw.apps:
            try:
                for book in _app.books:

                    # EXEL_PYTHON 포함된 book 을 가지고 있는 app을 가져온다!
                    if 'control_batch' in book.fullname:
                        app = _app
                        break

                if app is not None:
                    break
            except:
                continue

        if app is None:
            raise 'control_batch.xlsm 실행하시오'

        bk = app.books.open(file_path)

        self.bk = bk

    def set_sheet_log(self, batch_type="AM"):

        self.set_book()

        if batch_type == "AM":
            self.sh_batch = self.bk.sheets("오전마감")
        elif batch_type == "PM":
            self.sh_batch = self.bk.sheets("저녁마감")

        self.df_job_log = self.sh_batch.range("B12").options(pd.DataFrame, index=False, header=True,
                                                             expand="table").value
        self.df_task_log = self.sh_batch.range("M12").options(pd.DataFrame, index=False, header=True,
                                                              expand="table").value

    def is_batch_task(self, task_nm):

        return task_nm in self.df_task_log["task_nm"].to_list()

    def is_batch_job(self, job_nm):

        return job_nm in self.df_job_log["job_nm"].to_list()

    def set_task_log(self, task_nm, start_time, end_time, run_time, status):

        df_task_log = self.df_task_log

        if self.is_batch_task(task_nm):

            index_num = df_task_log.loc[df_task_log["task_nm"] == task_nm].index[0] + 1

            self.sh_batch.range("N" + str(index_num + 12)).value = start_time

            if status == "RUN":
                self.sh_batch.range("O" + str(index_num + 12)).value = ''
                self.sh_batch.range("P" + str(index_num + 12)).value = ''
            else:
                self.sh_batch.range("O" + str(index_num + 12)).value = end_time
                self.sh_batch.range("P" + str(index_num + 12)).value = run_time

            self.sh_batch.range("Q" + str(index_num + 12)).value = status
            if status == "SUCCESS":
                self.sh_batch.range("Q" + str(index_num + 12)).color = (51, 255, 51)
            elif status == "FAIL":
                self.sh_batch.range("Q" + str(index_num + 12)).color = (255, 51, 51)
            elif status == "RUN":
                self.sh_batch.range("Q" + str(index_num + 12)).color = (220, 220, 220)
            else:
                self.sh_batch.range("Q" + str(index_num + 12)).color = (255, 255, 255)

    def set_task_log_reset(self):

        for i in range(13, 40):

            self.sh_batch.range("N" + str(i)).value = ''
            self.sh_batch.range("O" + str(i)).value = ''
            self.sh_batch.range("P" + str(i)).value = ''
            self.sh_batch.range("Q" + str(i)).value = ''

            self.sh_batch.range("N" + str(i)).color = (255, 255, 255)
            self.sh_batch.range("O" + str(i)).color = (255, 255, 255)
            self.sh_batch.range("P" + str(i)).color = (255, 255, 255)
            self.sh_batch.range("Q" + str(i)).color = (255, 255, 255)

    def set_job_log(self, job_nm, start_time, end_time, run_time, status):

        df_job_log = self.df_job_log

        if self.is_batch_job(job_nm):

            index_num = df_job_log.loc[df_job_log["job_nm"] == job_nm].index[0] + 1

            self.sh_batch.range("C" + str(index_num + 12)).value = start_time

            if status == "RUN":
                self.sh_batch.range("D" + str(index_num + 12)).value = ''
                self.sh_batch.range("E" + str(index_num + 12)).value = ''
            else:
                self.sh_batch.range("D" + str(index_num + 12)).value = end_time
                self.sh_batch.range("E" + str(index_num + 12)).value = run_time

            self.sh_batch.range("F" + str(index_num + 12)).value = status
            if status == "SUCCESS":
                self.sh_batch.range("F" + str(index_num + 12)).color = (51, 255, 51)
            elif status == "FAIL":
                self.sh_batch.range("F" + str(index_num + 12)).color = (255, 51, 51)
            elif status == "RUN":
                self.sh_batch.range("F" + str(index_num + 12)).color = (220, 220, 220)
            else:
                self.sh_batch.range("F" + str(index_num + 12)).color = (255, 255, 255)

    def set_job_log_reset(self):

        for i in range(13, 19):

            self.sh_batch.range("C" + str(i)).value = ''
            self.sh_batch.range("D" + str(i)).value = ''
            self.sh_batch.range("E" + str(i)).value = ''
            self.sh_batch.range("F" + str(i)).value = ''

            self.sh_batch.range("C" + str(i)).color = (255, 255, 255)
            self.sh_batch.range("D" + str(i)).color = (255, 255, 255)
            self.sh_batch.range("E" + str(i)).color = (255, 255, 255)
            self.sh_batch.range("F" + str(i)).color = (255, 255, 255)

    def get_curve_check_list(self):

        df = self.bk.sheets('check_list').range('B3').options(pd.DataFrame, index=False, expand='table').value

        return df