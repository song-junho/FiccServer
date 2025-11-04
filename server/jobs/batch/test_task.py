from server.jobs.batch.task import Task
import time
from datetime import datetime
import server

class TestTask0(Task):

    def __init__(self, logger, close_date, sleep_time):

        super().__init__(logger, close_date, self.__class__.__name__)
        self.sleep_time = sleep_time

    def run(self, **kwargs):
        super().run()

        try:
            time.sleep(self.sleep_time)
            self.insert_db()  # 테스트

        except Exception as e:
            self.fail(e)
        self.success()


class TestTask1(Task):

    def __init__(self, logger, close_date, sleep_time):

        super().__init__(logger, close_date, self.__class__.__name__)
        self.sleep_time = sleep_time

    def run(self, **kwargs):
        super().run()

        try:
            time.sleep(self.sleep_time)
            self.insert_db()  # 테스트

        except Exception as e:
            self.fail(e)
        self.success()

class TestTask2(Task):

    def __init__(self, logger, close_date, sleep_time):

        super().__init__(logger, close_date, self.__class__.__name__)
        self.sleep_time = sleep_time

    def run(self, **kwargs):
        super().run()

        try:
            time.sleep(self.sleep_time)
            self.insert_db()  # 테스트
        except Exception as e:
            self.fail(e)
        self.success()

class TestTask3(Task):

    def __init__(self, logger, close_date, sleep_time):

        super().__init__(logger, close_date, self.__class__.__name__)
        self.sleep_time = sleep_time

    def run(self, **kwargs):
        super().run()

        try:
            time.sleep(self.sleep_time)
            self.insert_db()  # 테스트
            server.conn.commit()
        except Exception as e:
            self.fail(e)
        self.success()

class TestTask4(Task):

    def __init__(self, logger, close_date, sleep_time):

        super().__init__(logger, close_date, self.__class__.__name__)
        self.sleep_time = sleep_time

    def run(self, **kwargs):
        super().run()

        try:
            time.sleep(self.sleep_time)
            self.insert_db()  # 테스트
        except Exception as e:
            self.fail(e)
        self.success()
