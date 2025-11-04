from server.lib.curve import IrsCurve, CcsCurve
import server
from datetime import datetime, timedelta
import pandas as pd
import pickle
from tqdm import tqdm
from server.jobs.batch.task import Task
from multiprocessing import Pool
from server.db.ficc_sql import read_sql


class SetCurves(Task):

    def __init__(self, logger, close_date, is_delta=False, day_add=0):

        super().__init__(logger, close_date, self.__class__.__name__)

        self.is_delta = is_delta
        self.day_add = day_add

        self.list_build_curve_id = ["KRW_SWAP_CD3M", "USD_SWAP_SOFR", "KRWUSD_CCS_3L_SOFR"]
        self.df_data_set = pd.DataFrame(data=[
                                        [0, '', 0]
                                        ,[1, '', 0]
                                        ,[0, 3, 1]
                                        ,[0, 6, 1]
                                        ,[0, 9, 1]
                                        ,[0, 12, 1]
                                        ,[0, 18, 1]
                                        ,[0, 24, 1]
                                        ,[0, 30, 1]
                                        ,[0, 36, 1]
                                        ,[0, 48, 1]
                                        ,[0, 60, 1]
                                        ,[0, 72, 1]
                                        ,[0, 84, 1]
                                        ,[0, 96, 1]
                                        ,[0, 108, 1]
                                        ,[0, 120, 1]
                                        ,[0, 3, 2]
                                        ,[0, 6, 2]
                                        ,[0, 9, 2]
                                        ,[0, 12, 2]
                                        ,[0, 18, 2]
                                        ,[0, 24, 2]
                                        ,[0, 30, 2]
                                        ,[0, 36, 2]
                                        ,[0, 48, 2]
                                        ,[0, 60, 2]
                                        ,[0, 72, 2]
                                        ,[0, 84, 2]
                                        ,[0, 96, 2]
                                        ,[0, 108, 2]
                                        ,[0, 120, 2]
                                        ], columns=["day_add", "shift_tenor_len", "shift"])

        self.df_build_curve_set = None

    def set_build_curve_set(self):

        query = f'''
        select * from fic_build_curve
        '''
        df = pd.read_sql(query, server.conn)
        df.columns = list(map(lambda x: x.lower(), df.columns))  # 칼럼명 소문자 변환
        fic_build_curve = df.copy()
        fic_build_curve = fic_build_curve[["build_curve_id", "ccy", "ccy2"]].drop_duplicates(
            ["build_curve_id", "ccy", "ccy2"])

        df_data_set = self.df_data_set.copy()

        q_ = []
        for build_curve_id in self.list_build_curve_id:

            df_data_set["build_curve_id"] = build_curve_id
            df = df_data_set.copy()

            q_.append(df)

        self.df_build_curve_set = pd.concat(q_)
        self.df_build_curve_set = pd.merge(left=self.df_build_curve_set, right=fic_build_curve[["build_curve_id", "ccy", "ccy2"]], on="build_curve_id",
                 how="left")

    def mp_func(self, df_build_curve_set, is_delta=False):

        df_build_curve_set = pd.DataFrame(df_build_curve_set)
        df_build_curve_set.columns = self.df_build_curve_set.columns

        for i, rows in tqdm(df_build_curve_set.iterrows(), total=len(df_build_curve_set)):

            build_curve_id = rows["build_curve_id"]
            shift_tenor_len = rows["shift_tenor_len"]
            shift = rows["shift"]
            day_add = rows["day_add"]
            ccy = rows["ccy"]
            ccy2 = rows["ccy2"]

            # 이종 통화 커브
            if ccy != ccy2:

                for std_ccy in [ccy, ccy2, ccy+ccy2]:
                    server.api.get_curve(build_curve_id, self.close_date, std_ccy=std_ccy, shift_tenor_len=shift_tenor_len, shift=shift,
                                         day_add=day_add, is_delta=is_delta)
            # 단일 통화 커브
            else:
                # multiprocess 대상
                server.api.get_curve(build_curve_id, self.close_date, shift_tenor_len=shift_tenor_len, shift=shift,
                                     day_add=day_add, is_delta=is_delta)

    def build_curve(self):
        """
        build_curve_id 의 curve 인스턴스 생성
        :return:
        """

        process_count = 10

        # 입력 값 리스트 생성
        n = int(len(self.df_build_curve_set[:]) / process_count)
        list_build_curve_set = list(self.df_build_curve_set.itertuples(index=False, name=None))

        input_list = [[list_build_curve_set[i * n:(i + 1) * n]] for i in range((len(list_build_curve_set) + n - 1) // n)]

        process_count = len(input_list)

        p = Pool(process_count)

        p.starmap(self.mp_func, input_list)
        p.close()
        p.join()

        # for i, rows in self.df_build_curve_set.iterrows():
        #
        #     build_curve_id = rows["build_curve_id"]
        #     shift_tenor_len = rows["shift_tenor_len"]
        #     shift = rows["shift"]
        #     day_add = rows["day_add"]
        #     ccy = rows["ccy"]
        #     ccy2 = rows["ccy2"]
        #
        #     # 이종 통화 커브
        #     if ccy != ccy2:
        #
        #         for std_ccy in [ccy, ccy2, ccy+ccy2]:
        #             server.api.get_curve(build_curve_id, self.close_date, std_ccy=std_ccy, shift_tenor_len=shift_tenor_len, shift=shift,
        #                                  day_add=day_add, is_delta=is_delta)
        #     # 단일 통화 커브
        #     else:
        #         # multiprocess 대상
        #         server.api.get_curve(build_curve_id, self.close_date, shift_tenor_len=shift_tenor_len, shift=shift,
        #                              day_add=day_add, is_delta=is_delta)

    def run(self, **kwargs):

        super().run()
        try:

            self.set_build_curve_set()
            self.build_curve()

        except Exception as e:

            self.fail(e)

        self.success()