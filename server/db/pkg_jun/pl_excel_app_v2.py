import os
import sys
import tkinter as tk
from tkinter import filedialog, ttk, messagebox
# import ttkbootstrap as ttk
from threading import Thread
import traceback

# -------- 경로 설정 --------
server_path = r'C:\Users\Administrator\PycharmProjects\FiccServer'
sys.path.insert(0, server_path)
os.chdir(server_path)

# -------- 기본 경로 --------
DEFAULT_TEMPLATE_PATH = r"\\10.20.6.62\부서공유폴더_10.20.6.62\박준\App\Template_v5.xlsx"
DEFAULT_SAVE_DIR = r"\\10.20.6.62\부서공유폴더_10.20.6.62\일간보고서_V2\손익추정 및 보고 파일_10.20.6.62"


class PlApp:
    def __init__(self, root):

        self.root = root
        self.bds = None
        self.date_cls = None
        self.date_cls_us = None
        self.redis = None

        self.template_path = tk.StringVar()
        self.template_path.set(DEFAULT_TEMPLATE_PATH)
        self.save_dir = tk.StringVar()
        self.save_dir.set(DEFAULT_SAVE_DIR)
        self.file_name = tk.StringVar(value="wait...")
        self.file_path = None
        self.yesterday = tk.StringVar(value="wait...")
        self.today = tk.StringVar(value="wait...")
        self.yesterday_config = tk.StringVar(value="N/A")
        self.today_config = tk.StringVar(value="N/A")
        self.sdate = self.yesterday
        self.edate = self.today
        self.date_expand = tk.BooleanVar(value=False)
        self.intraday = tk.BooleanVar(value=False)
        self.time = tk.StringVar(value="closed")
        self.time_config = tk.StringVar(value="N/A")
        self.time_new = tk.StringVar(value="time1")
        self.cache_code = tk.StringVar()
        self.cache_code_config = tk.StringVar()
        self.cache_code_flag = tk.BooleanVar(value=False)
        self.est_mode_config = tk.StringVar()
        self.plp_sdate = tk.StringVar(value="yyyymmdd")
        self.plp_edate = tk.StringVar(value="yyyymmdd")

        self.xwbook = None
        self.xwapp = None

        self.default_sheet = {}

        self.frame1 = tk.Frame(self.root)
        self.frame1.grid(row=0, column=0, sticky="nsew")
        self.frame2 = tk.Frame(self.root)
        self.frame2.grid(row=1, column=0, sticky="nsew")
        self.frame3 = tk.Frame(self.root)
        self.frame3.grid(row=0, column=1, rowspan=2, sticky="nsew")

        self.notebook1 = ttk.Notebook(self.frame1)
        self.notebook1.pack(expand=True, fill='both')
        self.notebook2 = ttk.Notebook(self.frame2)
        self.notebook2.pack(expand=True, fill='both')
        self.notebook3 = ttk.Notebook(self.frame3)
        self.notebook3.pack(expand=True, fill='both')

        self.create_tab1_1()
        self.create_tab1_2()
        self.create_tab1_3()
        self.create_tab1_4()
        self.create_tab2_1()
        self.create_tab3_1()

        self.root.after(100, self._loading)

    def create_tab1_1(self):
        tab1 = ttk.Frame(self.notebook1)
        self.notebook1.add(tab1, text="START")

        tk.Label(tab1, text="템플릿 파일 :").grid(row=0, column=0, padx=5, pady=5)
        self.template_path_entry = ttk.Entry(tab1, textvariable=self.template_path, width=50)
        self.template_path_entry.grid(row=0, column=1, columnspan=3, padx=5, pady=5)
        self.template_path_browse = ttk.Button(tab1, text="찾아보기", command=self.cmd_template_path_browse)
        self.template_path_browse.grid(row=0, column=4, padx=5, pady=5)

        tk.Label(tab1, text="저장 경로 :").grid(row=1, column=0, padx=5, pady=5)
        self.save_dir_entry = ttk.Entry(tab1, textvariable=self.save_dir, width=50)
        self.save_dir_entry.grid(row=1, column=1, columnspan=3, padx=5, pady=5)
        self.save_dir_browse = ttk.Button(tab1, text="찾아보기", command=self.cmd_save_dir_browse)
        self.save_dir_browse.grid(row=1, column=4, padx=5, pady=5)

        tk.Label(tab1, text="파일 이름 :").grid(row=2, column=0, padx=5, pady=5)
        self.file_name_entry = ttk.Entry(tab1, textvariable=self.file_name, width=50, state="disabled")
        self.file_name_entry.grid(row=2, column=1, columnspan=3, padx=5, pady=5)
        self.pb = ttk.Progressbar(tab1, mode="indeterminate", length=60)
        self.pb.grid(row=2, column=4, padx=5, pady=5)
        self.pb.start(10)

        tk.Label(tab1, text="Yesterday :").grid(row=3, column=0, padx=5, pady=5)
        self.yesterday_entry = ttk.Entry(tab1, textvariable=self.yesterday, width=15, state="disabled")
        self.yesterday_entry.grid(row=3, column=1, padx=5, pady=5)

        tk.Label(tab1, text="Today :").grid(row=3, column=2, padx=5, pady=5)
        self.today_entry = ttk.Entry(tab1, textvariable=self.today, width=15, state="disabled")
        self.today_entry.grid(row=3, column=3, padx=5, pady=5)
        tk.Checkbutton(tab1, text="당일", variable=self.intraday, command=self.func_intraday) \
            .grid(row=3, column=4, columnspan=1)

        tk.Label(tab1, text="Sdate :").grid(row=4, column=0, padx=5, pady=5)
        self.sdate_entry = ttk.Entry(tab1, textvariable=self.yesterday, width=15, state="disabled")
        self.sdate_entry.grid(row=4, column=1, padx=5, pady=5)

        tk.Label(tab1, text="Edate :").grid(row=4, column=2, padx=5, pady=5)
        self.edate_entry = ttk.Entry(tab1, textvariable=self.today, width=15, state="disabled")
        self.edate_entry.grid(row=4, column=3, padx=5, pady=5)
        tk.Checkbutton(tab1, text="확장", variable=self.date_expand, command=self.func_date_expand) \
            .grid(row=4, column=4, columnspan=1)

        tk.Label(tab1, text="Time :").grid(row=5, column=0, padx=5, pady=5)
        self.time_entry = ttk.Combobox(tab1, textvariable=self.time, state="readonly", width=13)
        self.time_entry['values'] = ("closed", "pre-market")
        self.time_entry.grid(row=5, column=1, padx=5, pady=5)
        tk.Label(tab1, text="Code :").grid(row=5, column=2, padx=5, pady=5)
        self.cache_code_entry = ttk.Combobox(tab1, textvariable=self.cache_code, state="disabled", width=13)
        self.cache_code_entry.grid(row=5, column=3, padx=5, pady=5)
        tk.Checkbutton(tab1, text="캐시 불러오기", variable=self.cache_code_flag, command=self.func_cache_code) \
            .grid(row=5, column=4, columnspan=1)



        self.open_button = ttk.Button(tab1, text="Open Excel",
                                      command=lambda: self.run_thread('Open Excel', self.open_button)
                                      , state="disabled")
        self.open_button.grid(row=6, column=0, padx=5, pady=5)

        self.load_button = ttk.Button(tab1, text="Load", state="disabled",
                                      command=lambda: self.run_thread('load BookDataset', self.load_button))
        self.load_button.grid(row=6, column=1, padx=5, pady=5)

        self.run_all_button = ttk.Button(tab1, text="Run All",
                                         command=lambda: self.run_thread('write All', self.run_all_button))
        self.run_all_button.grid(row=6, column=2, padx=5, pady=5)

        self.close_button = ttk.Button(tab1, text="Close", command=self.exit_app)
        self.close_button.grid(row=6, column=4, padx=5, pady=5)

    def create_tab1_2(self):
        tab = ttk.Frame(self.notebook1)
        self.notebook1.add(tab, text="MAIN_Intraday")
        tk.Label(tab, text="Quick Process for Intraday PL Estimation")\
            .grid(row=0, column=0, padx=5, pady=5, columnspan=5, sticky='w')
        tk.Label(tab, text="1. 파일 생성 & 세팅").grid(row=1, column=0, padx=5, pady=5, columnspan=5, sticky='w')
        process_button = ttk.Button(tab, text="Step 1",
                                    command=lambda: self.run_thread('Main Step 1', process_button))
        process_button.grid(row=2, column=0, padx=5, pady=5)
        tk.Label(tab, text="2. 마켓 데이터 입력 [수기입력(장중) 국/통 Chg 값 입력, FUT도 확인 권장]")\
            .grid(row=3, column=0, padx=5, pady=5, columnspan=5, sticky='w')
        process_button = ttk.Button(tab, text="Step 2 (시트로 이동)",
                                    command=lambda: self.run_thread('Main Step 2', process_button))
        process_button.grid(row=4, column=0, padx=5, pady=5)
        tk.Label(tab, text="3. 시장 데이터 업로드 & 결과 산출").grid(row=5, column=0, padx=5, pady=5, columnspan=5, sticky='w')
        process_button = ttk.Button(tab, text="Step 3",
                                    command=lambda: self.run_thread('Main Step 3', process_button))
        process_button.grid(row=6, column=0, padx=5, pady=5)

    def create_tab1_3(self):
        tab = ttk.Frame(self.notebook1)
        self.notebook1.add(tab, text="Sheets")
        style = ttk.Style()
        style.configure("lefttab.TNotebook", tabposition='wn')
        self.notebook1_3 = ttk.Notebook(tab, style="lefttab.TNotebook")
        self.notebook1_3.pack(expand=True, fill='both')
        self.create_tab1_3_1()
        self.create_tab1_3_2()
        self.create_tab1_3_3()
        self.create_tab1_3_4()
        self.create_tab1_3_5()
        self.create_tab1_3_6()
        self.create_tab1_3_7()
        self.create_tab1_3_8()
        self.create_tab1_3_9()

    def create_tab1_3_1(self):
        tab = ttk.Frame(self.notebook1_3)
        self.notebook1_3.add(tab, text="FUT")
        process_button = ttk.Button(tab, text="Run",
                                    command=lambda: self.run_thread('write FUT', process_button))
        process_button.grid(row=0, column=0, padx=5, pady=5)

    def create_tab1_3_2(self):
        tab = ttk.Frame(self.notebook1_3)
        self.notebook1_3.add(tab, text="수기입력(장중)")
        process_button = ttk.Button(tab, text="Run",
                                    command=lambda: self.run_thread('write 수기입력(장중)', process_button))
        process_button.grid(row=0, column=0, padx=5, pady=5)

    def create_tab1_3_3(self):
        tab = ttk.Frame(self.notebook1_3)
        self.notebook1_3.add(tab, text="MKT_DAILY")
        process_button = ttk.Button(tab, text="Run",
                                    command=lambda: self.run_thread('write MKT_DAILY', process_button))
        process_button.grid(row=0, column=0, padx=5, pady=5)
        process_button2 = ttk.Button(tab, text="Reset",
                                    command=lambda: self.run_thread('reset MKT_DAILY', process_button2))
        process_button2.grid(row=0, column=1, padx=5, pady=5)
        tk.Label(tab, text="Generate new intraday snapshot").grid(row=1, column=0, columnspan=3, padx=5, pady=5)
        tk.Label(tab, text="time :").grid(row=2, column=0, padx=5, pady=5)
        self.time_new_entry = ttk.Entry(tab, textvariable=self.time_new)
        self.time_new_entry.grid(row=2, column=1, padx=5, pady=5)

        process_button3 = ttk.Button(tab, text="Read & Upload",
                                     command=lambda: self.run_thread('read MKT_DAILY', process_button3))
        process_button3.grid(row=3, column=0, padx=5, pady=5)

    def create_tab1_3_4(self):
        tab = ttk.Frame(self.notebook1_3)
        self.notebook1_3.add(tab, text="RISK")
        process_button = ttk.Button(tab, text="Run",
                                    command=lambda: self.run_thread('write RISK', process_button))
        process_button.grid(row=0, column=0, padx=5, pady=5)

    def create_tab1_3_5(self):
        tab = ttk.Frame(self.notebook1_3)
        self.notebook1_3.add(tab, text="PL_종합")
        process_button = ttk.Button(tab, text="Run",
                                    command=lambda: self.run_thread('write PL_종합', process_button))
        process_button.grid(row=0, column=0, padx=5, pady=5)

    def create_tab1_3_6(self):
        tab = ttk.Frame(self.notebook1_3)
        self.notebook1_3.add(tab, text="PL_Indiv")
        process_button = ttk.Button(tab, text="Run",
                                    command=lambda: self.run_thread('write PL_Indiv', process_button))
        process_button.grid(row=0, column=0, padx=5, pady=5)

    def create_tab1_3_7(self):
        tab = ttk.Frame(self.notebook1_3)
        self.notebook1_3.add(tab, text="OTC_Diff")
        process_button = ttk.Button(tab, text="Run",
                                    command=lambda: self.run_thread('write OTC_Diff', process_button))
        process_button.grid(row=0, column=0, padx=5, pady=5)

    def create_tab1_3_8(self):
        tab = ttk.Frame(self.notebook1_3)
        self.notebook1_3.add(tab, text="VBOND_Diff")
        process_button = ttk.Button(tab, text="Run",
                                    command=lambda: self.run_thread('write VBOND_Diff', process_button))
        process_button.grid(row=0, column=0, padx=5, pady=5)


    def create_tab1_3_9(self):
        tab = ttk.Frame(self.notebook1_3)
        self.notebook1_3.add(tab, text="PL_EST")
        process_button = ttk.Button(tab, text="Run",
                                    command=lambda: self.run_thread('write PL_EST', process_button))
        process_button.grid(row=0, column=0, padx=5, pady=5)

    def create_tab1_4(self):
        tab = ttk.Frame(self.notebook1)
        self.notebook1.add(tab, text="기간 손익")
        tk.Label(tab, text="지정된 기간의 손익 추정\n* 해당 기간의 데이터가 모두 DB에 업로드 되어 있어야 함") \
            .grid(row=0, column=0, padx=5, pady=5, columnspan=4, sticky='w')

        tk.Label(tab, text="From :").grid(row=1, column=0, padx=5, pady=5)
        self.plp_sdate_entry = ttk.Entry(tab, textvariable=self.plp_sdate, width=15)
        self.plp_sdate_entry.grid(row=1, column=1, padx=5, pady=5)
        tk.Label(tab, text="To :").grid(row=1, column=2, padx=5, pady=5)
        self.plp_edate_entry = ttk.Entry(tab, textvariable=self.plp_edate, width=15)
        self.plp_edate_entry.grid(row=1, column=3, padx=5, pady=5)

        process_button = ttk.Button(tab, text="Run",
                                    command=lambda: self.run_thread('write 기간 손익', process_button))
        process_button.grid(row=2, column=0, padx=5, pady=5)

    def create_tab2_1(self):
        tab1 = ttk.Frame(self.notebook2)
        self.notebook2.add(tab1, text="로그")
        self.log_text = tk.Text(tab1, height=20, wrap='word')
        self.log_text.grid(row=0, column=0, sticky="nsew")

        scrollbar = tk.Scrollbar(tab1, orient="vertical", command=self.log_text.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.log_text.config(yscrollcommand=scrollbar.set)

    def create_tab3_1(self):
        tab1 = ttk.Frame(self.notebook3)
        self.notebook3.add(tab1, text="config")
        tk.Label(tab1, text="today :").grid(row=0, column=0, padx=5, pady=5)
        tk.Label(tab1, text="yesterday :").grid(row=1, column=0, padx=5, pady=5)
        tk.Label(tab1, text="time :").grid(row=2, column=0, padx=5, pady=5)
        tk.Label(tab1, text="code :").grid(row=4, column=0, padx=5, pady=5)
        self.today_config_entry = ttk.Entry(tab1, textvariable=self.today_config, width=15)
        self.today_config_entry.grid(row=0, column=1, columnspan=1, padx=5, pady=5)
        self.yesterday_config_entry = ttk.Entry(tab1, textvariable=self.yesterday_config, width=15)
        self.yesterday_config_entry.grid(row=1, column=1, columnspan=1, padx=5, pady=5)
        self.time_config_entry = ttk.Combobox(tab1, textvariable=self.time_config, state="readonly", width=13)
        self.time_config_entry.grid(row=2, column=1, columnspan=1, padx=5, pady=5)
        process_button = ttk.Button(tab1, text="Refresh",
                                    command=lambda: self.run_thread('refresh BookDataset', process_button))
        process_button.grid(row=3, column=0, columnspan=2, padx=5, pady=5)
        self.cache_code_config_entry = ttk.Entry(tab1, textvariable=self.cache_code_config, width=15)
        self.cache_code_config_entry.grid(row=4, column=1, columnspan=1, padx=5, pady=5)
        process_button = ttk.Button(tab1, text="Save Cache",
                                    command=lambda: self.run_thread('save cache', process_button))
        process_button.grid(row=5, column=0, columnspan=2, padx=5, pady=5)
        tk.Label(tab1, text="est. mode :").grid(row=6, column=0, padx=5, pady=5)
        self.est_mode_config_entry = ttk.Entry(tab1, textvariable=self.est_mode_config, state="disabled", width=15)
        self.est_mode_config_entry.grid(row=6, column=1, columnspan=1, padx=5, pady=5)
        tk.Label(tab1, text="JUN_PL_FRACTION").grid(row=7, column=0, columnspan=2, padx=5, pady=5)
        tk.Label(tab1, text="* BookDataset 내부 분개\n데이터 업로드").grid(row=8, column=0, columnspan=2)
        process_button = ttk.Button(tab1, text="Upload to DB",
                                    command=lambda: self.run_thread('Upload to DB 1', process_button))
        process_button.grid(row=9, column=0, columnspan=2, padx=5, pady=5)
        tk.Label(tab1, text="\nJUN_PL_SEGMENT").grid(row=10, column=0, columnspan=2, padx=5, pady=5)
        tk.Label(tab1, text="* PL_EST 시트 세그먼트 별\n손익 업로드").grid(row=11, column=0, columnspan=2)
        process_button = ttk.Button(tab1, text="Upload to DB",
                                    command=lambda: self.run_thread('Upload to DB 2', process_button))
        process_button.grid(row=12, column=0, columnspan=2, padx=5, pady=5)


    def cmd_template_path_browse(self):
        path = filedialog.askopenfilename(
            title="엑셀 템플릿 파일 선택",
            initialdir=os.path.dirname(self.template_path.get()),
            initialfile=self.template_path.get(),
            filetypes=[("Excel Files", "*.xlsx *.xlsm *.xls")]
        )
        if path:
            self.template_path.set(path)

    def cmd_save_dir_browse(self):
        path = filedialog.askdirectory(
            title="엑셀 저장 폴더 선택",
            initialdir=self.save_dir.get()
        )
        if path:
            self.save_dir.set(path)

    def _loading(self):
        Thread(target=self._worker_load_default_date, daemon=True).start()

    def _worker_load_default_date(self):
        try:
            # 여기서 무거운 모듈들을 import (GUI는 이미 떠 있음)
            import pandas as pd
            from server.lib.sub_module import easily_used
            # (필요하다면 여기서 미리 가져와 캐시해도 됨)
            # from server.jobs.excel_report import MktReportCcBasis, MktReportIrs, MktReportSs, MktReportTsy, MktReportFx

            self.date_cls = easily_used.get_date_cls("KRW")
            self.date_cls_us = easily_used.get_date_cls("USD")

            import shutil
            import xlwings as xw
            from pathlib import Path
            from datetime import datetime
            from server import redis_client
            self.redis = redis_client
            self.shutil = shutil
            self.xw = xw
            self.Path = Path
            self.dt = datetime

            # 메인 스레드에서 UI 업데이트
            self.root.after(0, self._on_default_date_ready)
            self.root.after(0, lambda: self.load_button.config(state='normal'))
            self.root.after(0, lambda: self.open_button.config(state='normal'))
        except Exception:
            err = traceback.format_exc()
            self.root.after(0, self._on_default_date_failed, err)

    # ---- UI 반영 ----
    def _on_default_date_ready(self):
        self.func_intraday()  # 날자 세팅
        self.pb.stop()
        self.pb.grid_remove()
        self.yesterday_entry.config(state="normal")
        self.today_entry.config(state="normal")
        self.file_name_entry.config(state="normal")

    def _on_default_date_failed(self, err_text: str):
        self.pb.stop()
        self.pb.grid_remove()
        self.yesterday_entry.config(state="normal")
        self.today_entry.config(state="normal")
        self.file_name_entry.config(state="normal")
        self.today.set("")  # 비워두고 사용자가 직접 입력하게
        self.yesterday.set("")
        self.file_name.set(".xlsx")
        self.log(f"default_date 계산에 실패했습니다.\n\n{err_text}")

    def func_date_expand(self):
        if self.date_expand.get():
            self.sdate_entry.config(state='normal')
            self.edate_entry.config(state='normal')
            self.sdate = tk.StringVar(value=self.yesterday.get())
            self.edate = tk.StringVar(value=self.today.get())
            self.sdate_entry.config(textvariable=self.sdate)
            self.edate_entry.config(textvariable=self.edate)
        else:
            self.sdate_entry.config(state='disabled')
            self.edate_entry.config(state='disabled')
            self.sdate = self.yesterday
            self.edate = self.today
            self.sdate_entry.config(textvariable=self.yesterday)
            self.edate_entry.config(textvariable=self.today)

    def func_intraday(self):
        if self.date_cls is not None:
            import pandas as pd
            if self.intraday.get():
                today = self.date_cls.day_add(pd.Timestamp.today().normalize(), 0, 1).strftime('%Y%m%d')
                yesterday = self.date_cls.day_add(pd.Timestamp.today().normalize(), -1, 1).strftime('%Y%m%d')
                self.root.after(0, lambda: self.today.set(today))
                self.root.after(0, lambda: self.yesterday.set(yesterday))
                self.file_name.set(f'PLReport_{today}_T.xlsx')
                self.time.set('pre-market')
            else:
                today = self.date_cls.day_add(pd.Timestamp.today().normalize(), -1, 1).strftime('%Y%m%d')
                yesterday = self.date_cls.day_add(pd.Timestamp.today().normalize(), -2, 1).strftime('%Y%m%d')
                self.root.after(0, lambda: self.today.set(today))
                self.root.after(0, lambda: self.yesterday.set(yesterday))
                self.file_name.set(f'PLReport_{today}_F.xlsx')
                self.time.set('closed')
        else:
            return

    def func_cache_code(self):
        if self.redis is not None:
            if self.cache_code_flag.get():
                pattern = "BookDataset_cache_"

                ids = tuple(
                    k.decode().split(pattern, 1)[-1]
                    for k in self.redis.scan_iter(match=f"{pattern}*")
                )
                self.cache_code_entry['values'] = ids
                self.cache_code_entry.config(state='readonly')
            else:
                self.cache_code_entry.config(state='disabled')

    def func_config_update(self):
        self.root.after(0, lambda: self.yesterday_config.set(self.bds.yesterday))
        self.root.after(0, lambda: self.today_config.set(self.bds.today))
        self.root.after(0, lambda: self.func_est_mode_config(self.bds.est_mode))
        self.root.after(0, lambda: self.time_config.set(self.bds.time))
        self.root.after(0, lambda: self.time_config_entry.configure(values=tuple(self.bds.time_list)))

    def func_est_mode_config(self, var):
        if var is True:
            self.est_mode_config.set("손익 미확정 - 추정 중")
        else:
            self.est_mode_config.set("손익 확정 - 분개 중")

    def func_pivot(self, df, index, columns, values, index_list=None, column_list=None):
        import pandas as pd
        import numpy as np
        pivoted = df.pivot_table(index=index, columns=columns, values=values, aggfunc='sum')

        rows = []
        if index_list is not None:
            for c in index_list:
                if c in pivoted.index:
                    rows.append(pivoted.loc[[c]])
                else:
                    rows.append(pd.DataFrame([[np.nan] * len(pivoted.columns)],
                                             index=[c], columns=pivoted.columns))

            result = pd.concat(rows, axis=0)
        else:
            result = pivoted
        if column_list is not None:
            result = result.reindex(columns=column_list)
        result.columns = result.columns.values

        return result

    def check_requirement(self, required: list[str]):
        # 규칙 테이블 정의
        rules = {
            "wb": {
                "attr": ["xwbook", "xwapp"],
                "action": "create",  # or "error"
                "creator": self.start_wb # action=="create"일 때만 사용
            },
            "bds": {
                "attr": ["bds"],
                "action": "error",
                "errmsg": "BookDataset 속성이 초기화되지 않았습니다."
            },
        }

        for name in required:
            action_flag = False
            rule = rules.get(name)
            if rule is None:
                raise RuntimeError(f"{name['attr']}는 규칙이 정의되지 않았습니다.")

            for attr in rule['attr']:
                if not hasattr(self, attr):
                    raise AttributeError(f"{attr} 속성이 존재하지 않습니다.")

                if getattr(self, attr) is None:
                    action_flag = True

            if action_flag:
                if rule["action"] == "create":
                    setattr(self, attr, rule["creator"]())
                elif rule["action"] == "error":
                    raise RuntimeError(rule["errmsg"])

    def run_thread(self, task, button=None):
        if button is not None:
            Thread(target=self.thread_run_button, args=(task, button)).start()

    def thread_run_button(self, task, button):
        self.root.after(0, lambda: button.config(state='disabled'))
        try:
            if task in ('Open Excel', 'Main Step 1'):
                self.start_wb(view_log=True)
            if task in ('load BookDataset', 'Main Step 1'):
                self.work_load_bds()
            if task in ('write FUT', 'write All', 'Main Step 1'):
                self.work_write_fut()
            if task in ('write 수기입력(장중)', 'write All', 'Main Step 1'):
                self.work_write_intraday()
            if task == 'Main Step 2':
                self.work_main_step2()
            if task == 'Main Step 3':
                self.work_main_step3()
            if task == 'read MKT_DAILY':
                self.work_read_mkt_daily()
            if task == 'refresh BookDataset':
                self.work_refresh_bds()
            if task in ('write MKT_DAILY', 'write All', 'Main Step 1', 'Main Step 3'):
                self.work_write_mkt_daily()
            if task in ('write RISK', 'write All', 'Main Step 1', 'Main Step 3'):
                self.work_write_risk()
            if task in ('write PL_종합', 'write All', 'Main Step 3'):
                self.work_write_pl_jonghap()
            if task in ('write PL_Indiv', 'write All', 'Main Step 3'):
                self.work_write_pl_indiv()
            if task in ('write OTC_Diff', 'write All', 'Main Step 3'):
                self.work_write_otc_diff()
            if task in ('write VBOND_Diff', 'write All', 'Main Step 3'):
                self.work_write_vbond_diff()
            if task in ('write PL_EST', 'write All', 'Main Step 3'):
                self.work_write_pl_est()
            if task == 'reset MKT_DAILY':
                self.work_reset_mkt_daily()
            if task == 'save cache':
                self.work_save_cache()
            if task == 'Upload to DB 1':
                self.work_export_data()
            if task == 'Upload to DB 2':
                self.work_export_pl_est()
            if task == 'write 기간 손익':
                self.work_write_pl_period()

            self.log_finish(task)
            self.end_wb()
        except Exception:
            err = traceback.format_exc()
            self.log_finish(task, success=False, error=err)
        self.root.after(0, lambda: button.config(state='enabled'))

    def work_main_step2(self):
        self.check_requirement(['wb'])
        ws = self.xwbook.sheets['수기입력(장중)']
        ws.activate()

        #블룸버그 엑셀파일 값 가져오기
        links = self.xwbook.api.LinkSources(1)
        if links is not None:
            for link in links:
                print(link)
                self.xwbook.api.UpdateLink(Name=link, Type=1)

    def work_main_step3(self):
        self.check_requirement(['wb', 'bds'])
        from datetime import datetime
        time = datetime.now().strftime("%H:%M:%S")
        self.work_read_mkt_daily(time=time, sheet_name='MKT_DAILY_E')
        self.work_refresh_bds(time=time)


    def work_refresh_bds(self, time=None):
        yesterday = int(self.yesterday_config.get())
        today = int(self.today_config.get())
        if time is None:
            time = self.time_config.get()
        self.bds.refresh_data(yesterday, today, time)
        self.func_config_update()

    def work_load_bds(self):
        from bookdataset import get_bds
        if self.cache_code_flag.get() and len(str(self.cache_code.get())) > 0:
            self.log(f"BookDataset 캐시 로드중...")
            cache_code = self.cache_code.get()
            self.bds = get_bds(code=cache_code) \
                .rebuild(where='fund_code != "FO999"')  # FVOCI 제외
        else:
            update = self.cache_code_flag.get()
            yesterday = int(self.yesterday.get())
            today = int(self.today.get())
            sdate = int(self.sdate.get())
            edate = int(self.edate.get())
            intraday = self.intraday.get()
            time = self.time.get()

            self.root.after(0, lambda: self.today_config.set(self.today.get()))
            self.root.after(0, lambda: self.yesterday_config.set(self.yesterday.get()))
            self.root.after(0, lambda: self.time_config.set(time))


            self.log(f"BookDataset 생성중...(intraday = {intraday}, time = {time})")
            self.bds = get_bds(yesterday=yesterday, today=today, sdate=sdate, edate=edate,
                                        fx_update=False, est_mode=intraday, time=time, update=True) \
                .rebuild(where='fund_code != "FO999"')  # FVOCI 제외

        # config 값들 업데이트 및 버튼 정상화
        self.func_config_update()
        self.load_button.config(state='normal')

    def work_save_cache(self):
        self.check_requirement(['bds'])
        code = self.cache_code_config.get()
        if code is None :
            raise RuntimeError(f"code가 비어있습니다.")
        else:
            from bookdataset import push_bds
            push_bds(self.bds, code)
            self.log(f"Cache Saved (code = {code})")

    def work_export_data(self):
        self.check_requirement(['bds'])
        self.bds.export_data()
        self.log(f"pl fraction data upload complete [JUN_PL_FRACTION]")


    def work_write_fut(self):
        self.check_requirement(['wb', 'bds'])
        ws = self.xwbook.sheets['FUT']
        yesterday = self.yesterday_config.get()
        today = self.today_config.get()
        import pandas as pd
        today_us = self.date_cls_us.day_add(pd.Timestamp(today), -1, 1).strftime('%Y%m%d')
        yesterday_us = self.date_cls_us.day_add(pd.Timestamp(yesterday), -1, 1).strftime('%Y%m%d')
        values = [[yesterday, yesterday_us], [today, today_us]]
        ws.range('C2').value = values
        df = self.bds.gather('risk_value', 'type', where='risk_id like "%FT%"') \
            .groupby(['id', 'type']).sum().reset_index()
        df = df.sort_values('id')
        df['code'] = df['id']
        df['var'] = 'FUT'
        df.loc[df['type'].isin(['KRWFUT', 'DOLLARFUT']), 'code'] = df.loc[df['type'].isin(
            ['KRWFUT', 'DOLLARFUT']), 'code'].str[3:11]
        df.loc[df['type'] == 'USDFUT', 'code'] = "CBT:" + df.loc[df['type'] == 'USDFUT', 'code']
        df.loc[df['type'] == 'USDFUT', 'var'] = 'FRN'
        ws.range('S24').value = df[['type', 'id', 'code', 'risk_value']].values
        ws.range('AF24').value = df[['var']].values

        ws.api.Calculate()

    def work_write_intraday(self):
        self.check_requirement(['wb', 'bds'])
        ws = self.xwbook.sheets['수기입력(장중)']
        yesterday = self.yesterday_config.get()
        today = self.today_config.get()
        values = [[yesterday], [today]]
        ws.range('D2').value = values

        df = self.bds.mkt.gather('mkt_value_yesterday', where='risk_id like "USDSW000M%"')
        df['risk_id_n'] = self.bds.RH.risk_id_to_n(df['risk_id'])
        df['mkt_value_yesterday'] *= 100
        df = df.sort_values('risk_id_n').reset_index()
        ws.range('Z8').value = df.loc[2:, 'mkt_value_yesterday'].values.reshape(-1, 1)
        ws.range('Z28').value = df.loc[:1, 'mkt_value_yesterday'].values.reshape(-1, 1)

        df_1 = self.bds.mkt.gather('mkt_value_yesterday', where='risk_id like "USDBS000M%"')
        df_1['risk_id_n'] = self.bds.RH.risk_id_to_n(df_1['risk_id'])
        df_1['mkt_value_yesterday'] *= 100
        df_1 = df_1.sort_values('risk_id_n').reset_index()
        ws.range('W8').value = (df.loc[2:, 'mkt_value_yesterday'].values +
                                 df_1['mkt_value_yesterday'].values).reshape(-1, 1)


    def work_write_pl_indiv(self):
        self.check_requirement(['wb', 'bds'])
        ws = self.xwbook.sheets['PL_Indiv']
        self.eraser(ws, 'A4')
        cols = ['ccy', 'type', 'sector', 'id', 'asset_name', 'fund_code', 'mtm_id_0', 'mtm_id_1', 'mtm_id_2',
                'pl_krw', 'pl_fx', 'pl_krw_theta',
                'pl_krw_mtm', 'pl_krw_mtm_0', 'pl_krw_mtm_1', 'pl_krw_mtm_2',
                'pl_krw_res_0', 'pl_krw_res_1',
                'pl_loc', 'pl_loc_theta',
                'pl_loc_mtm', 'pl_loc_mtm_0', 'pl_loc_mtm_1', 'pl_loc_mtm_2',
                'pl_loc_res_0', 'pl_loc_res_1'
                ]
        df = self.bds.gather(cols).sort_values(['type', 'sector', 'id', 'ccy', 'fund_code'])[cols]
        # ws.range('A3').value = df.columns.values
        ws.range('A4').value = df.values

    def work_write_pl_jonghap(self):
        self.check_requirement(['wb', 'bds'])
        ws = self.xwbook.sheets['PL_종합']
        self.eraser(ws, 'B5')
        cols1 = ['id_ccy', 'type', 'sector', 'id', 'asset_name']
        cols2 = ['pl_krw', 'pl_fx', 'pl_krw_theta',
                 'pl_krw_mtm', 'pl_krw_res_0', 'pl_krw_res_1'
                 ]
        df = self.bds.gather(cols1 + cols2).groupby(cols1)[cols2].sum().reset_index()
        df = df.sort_values(cols1)[cols1 + cols2]
        # ws.range('B4').value = df.columns.values
        ws.range('B5').value = df.values

    def work_write_otc_diff(self):
        self.check_requirement(['wb', 'bds'])
        ws = self.xwbook.sheets['OTC_Diff']
        self.eraser(ws, 'B9')
        if not self.bds.est_mode:
            date_list = [self.bds.today, self.bds.yesterday, self.bds.fsdate]
            col1 = ['id_ccy', 'type', 'sector', 'id', 'asset_name']
            col2 = ['otc_value', 'book_value', 'otc_book_diff']
            for i in range(3):
                cols = col1 + [s + f"_{i}" for s in col2]
                target_date = date_list[i]
                df = self.bds.gather(col1 + col2, where="date = @target_date and type in ('IRS', 'CRS', 'FXFWD')")[col1 + col2]
                df.columns = cols
                if i != 0:
                    result = result.merge(df, on=col1, how='outer')
                else:
                    result = df

            result = result.sort_values(col1)
            ws.range('B9').value = result.values
            ws.range('G2').value = result.jquery("id_ccy='KRW' and type = 'IRS'").iloc[:, 5:].sum().values/10 ** 8
            ws.range('G3').value = result.jquery("id_ccy='USD' and type = 'IRS'").iloc[:, 5:].sum().values/10 ** 8
            ws.range('G4').value = result.jquery("type = 'CRS'").iloc[:, 5:].sum().values/10 ** 8
            ws.range('G5').value = result.jquery("type = 'FXFWD'").iloc[:, 5:].sum().values/10 ** 8
            ws.range('G6').value = result.iloc[:, 5:].sum().values/10 ** 8

            ws.range('G1').value = date_list[0]
            ws.range('J1').value = date_list[1]
            ws.range('M1').value = date_list[2]

    def work_write_vbond_diff(self):
        self.check_requirement(['wb', 'bds'])
        ws = self.xwbook.sheets['VBOND_Diff']
        self.eraser(ws, 'B8')
        if not self.bds.est_mode:
            date_list = [self.bds.today, self.bds.yesterday, self.bds.fsdate]
            col1 = ['id_ccy', 'type', 'sector', 'id', 'asset_name']
            col2 = ['biz_value', 'ficc_value', 'biz_ficc_diff']
            for i in range(3):
                cols = col1 + [s + f"_{i}" for s in col2]
                target_date = date_list[i]
                df = self.bds.gather(col1 + col2, where="date = @target_date and type = 'VBOND'")[col1 + col2]
                df.columns = cols
                if i != 0:
                    result = result.merge(df, on=col1, how='outer')
                else:
                    result = df

            result = result.sort_values(col1)
            ws.range('B8').value = result.values
            ws.range('G2').value = result.jquery("id_ccy='KRW'").iloc[:, 5:].sum().values/10 ** 8
            ws.range('G3').value = result.jquery("id_ccy='USD'").iloc[:, 5:].sum().values/10 ** 8
            ws.range('G4').value = result.jquery("not id_ccy in ('KRW', 'USD')").iloc[:, 5:].sum().values/10 ** 8
            ws.range('G5').value = result.iloc[:, 5:].sum().values/10 ** 8

            ws.range('G1').value = date_list[0]
            ws.range('J1').value = date_list[1]
            ws.range('M1').value = date_list[2]

    def work_write_risk(self):
        self.check_requirement(['wb', 'bds'])
        ws = self.xwbook.sheets['RISK']
        import pandas as pd
        import numpy as np

        # RISK
        df = self.bds.gather('sector', 'risk_value', where='not sector like "E\_%"')
        df['risk_id_n'] = self.bds.RH.risk_id_to_n(df['risk_id'])
        df['tenor'] = df['risk_id_n'] % 1000
        df['curve'] = df['risk_id_n'] // 10000
        df['curve_id'] = df['risk_id'].str[0:5]
        df = df[(df['tenor'] > 0) & (df['curve'] != 10122001)]
        priority_list = ['KRWSW', 'KRWBS', 'USDSW', 'USDBS', 'USDCC', 'KRWTSY']
        mask = (df['curve'] == 10022001)
        df.loc[mask, 'curve_id'] = 'KRWTSY'
        mask = (~df['curve_id'].isin(priority_list))
        df.loc[mask, 'curve_id'] = df.loc[mask, 'sector']
        df = df.groupby(['curve_id', 'curve', 'tenor'])[['risk_value']].sum().reset_index()
        tenors = [3, 6, 9, 12, 18, 24, 30, 36, 48, 60, 72, 84, 96, 108, 120, 180, 240, 300, 360]
        df = df.pivot(index=['curve_id', 'curve'], columns='tenor', values='risk_value').reindex(columns=tenors).fillna(
            0)
        df['sum'] = df.sum(axis=1)
        df = df.sort_values('sum').reset_index(1)
        for i in range(len(priority_list)):
            cid = priority_list[i]
            if cid not in df.index:
                df.loc[cid] = 0

        secondary_list = list(df.index[df['curve'] // 10 ** 3 == 10122]) + list(df.index[df.index.str[0:2] == 'E_'])
        df = df.loc[priority_list + [i for i in df.index if not i in priority_list + secondary_list] + secondary_list]
        curves = df['curve']
        curve_ids = df.index.values

        df = df.reset_index().set_index(['curve_id', 'curve']) / (10 ** 8)
        ws.range('H60').value = df.values
        df = df.reset_index()
        ws.range('C8').value = df['curve_id'].values.reshape(-1, 1)
        ws.range('G8').value = df['curve'].values.reshape(-1, 1)

        # MKT CHG
        df = self.bds.gather('mkt_value')
        df['risk_id_n'] = self.bds.RH.risk_id_to_n(df['risk_id'])
        df['tenor'] = df['risk_id_n'] % 1000
        df['curve'] = df['risk_id_n'] // 10000
        df = df[(df['tenor'] > 0) & (df['curve'] != 10122001)]

        df = self.func_pivot(df, 'curve', 'tenor', 'mkt_value', index_list=curves, column_list=tenors) * 10000
        ws.range('G110').value = df.reset_index().values

        # PL FRACTION
        df = self.bds.gather('sector', 'plf_loc', where='not sector like "E\_%"')
        df['risk_id_n'] = self.bds.RH.risk_id_to_n(df['risk_id'])
        df['tenor'] = df['risk_id_n'] % 1000
        df['curve'] = df['risk_id_n'] // 10000
        df['curve_id'] = df['risk_id'].str[0:5]
        df = df[(df['tenor'] > 0) & (df['curve'] != 10122001)]
        priority_list = ['KRWSW', 'KRWBS', 'USDSW', 'USDBS', 'USDCC', 'KRWTSY']
        mask = (df['curve'] == 10022001)
        df.loc[mask, 'curve_id'] = 'KRWTSY'
        mask = (~df['curve_id'].isin(priority_list))
        df.loc[mask, 'curve_id'] = df.loc[mask, 'sector']
        df = self.func_pivot(df, 'curve_id', 'tenor', 'plf_loc', index_list=curve_ids, column_list=tenors) / 10000
        df['sum'] = df.sum(axis=1)
        # KP 채권은 RESIDUAL을 크래딧 스프레드에 의한 것으로 간주
        if 'KPKEXIM' in curve_ids:
            temp_df = self.bds.gather('sector', 'plf_loc', where='sector = "KPKEXIM" and risk_id like "%RE%"')
            df.loc['KPKEXIM', 'sum'] = df.loc['KPKEXIM', 'sum'] + temp_df['plf_loc'].sum() / 10000
        ws.range('G160').value = df.reset_index().values

        ccys = ['KRW', 'USD', 'EUR', 'JPY', 'GBP', 'CNH', 'HKD']
        risks = ['CR', 'RL', 'FX']

        df = self.bds.gather('risk_value', where='not risk_id like "%FT%"')
        df['risk_id_n'] = self.bds.RH.risk_id_to_n(df['risk_id'])
        df = df[(df['risk_id_n'] % (10 ** 3) == 0)]
        df['ccy'] = df['risk_id'].str[0:3]
        df['risk'] = df['risk_id'].str[3:5]
        df = df.groupby(['ccy', 'risk'])[['risk_value']].sum().reset_index()
        df = self.func_pivot(df, 'ccy', 'risk', 'risk_value', index_list=ccys, column_list=risks)
        ws.range('AF60').value = df.values / 10 ** 4

        df = self.bds.gather('mkt_value', where='not risk_id like "%FT%"')
        df['risk_id_n'] = self.bds.RH.risk_id_to_n(df['risk_id'])
        df = df[(df['risk_id_n'] % (10 ** 3) == 0)]
        df['ccy'] = df['risk_id'].str[0:3]
        df['risk'] = df['risk_id'].str[3:5]
        df = df.groupby(['ccy', 'risk'])[['mkt_value']].sum().reset_index()
        df = self.func_pivot(df, 'ccy', 'risk', 'mkt_value', index_list=ccys, column_list=risks)
        ws.range('AF110').value = df.values

        df = self.bds.gather('plf_krw', where='not risk_id like "%FT%"')
        df['risk_id_n'] = self.bds.RH.risk_id_to_n(df['risk_id'])
        df = df[(df['risk_id_n'] % (10 ** 3) == 0)]
        df['ccy'] = df['risk_id'].str[0:3]
        df['risk'] = df['risk_id'].str[3:5]
        df = df.groupby(['ccy', 'risk'])[['plf_krw']].sum().reset_index()
        df = self.func_pivot(df, 'ccy', 'risk', 'plf_krw', index_list = ccys, column_list=risks)
        ws.range('AF160').value = df.values / 10 ** 4

    def work_write_mkt_daily(self):
        self.check_requirement(['wb', 'bds'])
        ws = self.xwbook.sheets['MKT_DAILY_I']

        # CURVE ZONE
        def _fill_table1(df, RH, start_cell, mult):
            df = df.jquery(
                '''
                (risk_id like "%SW%")\
                or (risk_id like "%BS%")\
                or (risk_id like "%USDCC%")\
                '''
            )
            df['risk_id_n'] = RH.risk_id_to_n(df['risk_id'])
            df['mkt_value'] *= mult
            df['sector_n'] = df['risk_id_n'] // 10 ** 4
            df['tenor_n'] = df['risk_id_n'] % 10 ** 3
            df = df[df['tenor_n'] >= 3]
            df = df.pivot(index=['tenor_n'], columns='sector_n', values='mkt_value')
            ws.range(start_cell).value = df.values

        time = self.time_config.get()
        today = self.today_config.get()
        ws.range('E1').value = today
        ws.range('E2').value = time

        if time != "pre-market":
            _fill_table1(self.bds.gather('mkt_value'), self.bds.RH, 'O8', 10000)
            col = 'mkt_value_today'
            _fill_table1(self.bds.mkt.gather(col).rename(columns={col: 'mkt_value'}), self.bds.RH, 'E8', 100)
        col = 'mkt_value_yesterday'
        _fill_table1(self.bds.mkt.gather(col).rename(columns={col: 'mkt_value'}), self.bds.RH, 'J8', 100)

        # FX ZONE
        df = self.bds.mkt.gather('mkt_value_today', 'mkt_value_yesterday', how='outer').jquery(
            '''
            risk_id like "%FX%"\
            and not risk_id like "KRWFX%"
            '''
        )
        df['risk_id_n'] = self.bds.RH.risk_id_to_n(df['risk_id'])
        df['ccy_n'] = df['risk_id_n'] // 10 ** 9
        df = df.sort_values('ccy_n')
        df['chg'] = (df['mkt_value_today'] - df['mkt_value_yesterday']).fillna(0)
        ws.range('V8').value = df[['mkt_value_today', 'mkt_value_yesterday', 'chg']].values

        # FUT ZONE
        df = self.bds.gather('risk_value', 'type', where='risk_id like "%FT%"') \
            .groupby(['id', 'type']).sum().reset_index()
        df = df.sort_values('id')
        df['code'] = df['id']
        # df['var'] = 'FUT'
        df.loc[df['type'].isin(['KRWFUT', 'DOLLARFUT']), 'code'] = df.loc[df['type'].isin(
            ['KRWFUT', 'DOLLARFUT']), 'code'].str[3:11]
        df.loc[df['type'] == 'USDFUT', 'code'] = "CBT:" + df.loc[df['type'] == 'USDFUT', 'code']
        # df.loc[df['type'] == 'USDFUT', 'var'] = 'FRN'
        ws.range('Z8').value = df[['type', 'id', 'code']].values
        # ws.range('AF24').value = df[['var']].values
        if time != "pre-market":
            df_1 = self.bds.mkt.gather('mkt_value_today', where='risk_id like "%FT%"')
            df_1 = self.bds.gather('mkt_value_today', 'risk_value', dfs=df_1)
            df_1 = df_1.drop_duplicates('id').sort_values('id')
            ws.range('AC8').value = df_1['mkt_value_today'].values.reshape(-1, 1)

        df_1 = self.bds.mkt.gather('mkt_value_yesterday', where='risk_id like "%FT%"')
        df_1 = self.bds.gather('mkt_value_yesterday', 'risk_value', dfs=df_1)
        df_1 = df_1.drop_duplicates('id').sort_values('id')
        ws.range('AD8').value = df_1['mkt_value_yesterday'].values.reshape(-1, 1)


    def work_write_pl_est(self):
        self.check_requirement(['wb', 'bds'])
        ws = self.xwbook.sheets['PL_EST']

        today = self.today_config.get()
        time = self.time_config.get()
        ws.range("O4").value = today
        ws.range("O2").value = f"'{time}"

        df = self.bds.gather('plf_krw', 'type', 'sector')
        df_res = df.jquery('sector like "E\_%"')
        df = df.jquery('not (sector like "E\_%")')

        values = []
        # 캐리
        query = 'risk_id like "%CR%"'
        value = df.jquery(query)['plf_krw'].sum()
        df = df.jquery(f"not({query})")
        values.append(value)
        # 롤다운
        query = 'risk_id like "%RL%"'
        value = df.jquery(query)['plf_krw'].sum()
        df = df.jquery(f"not({query})")
        values.append(value)
        # KRW SWAP
        query = 'risk_id like "%SW%" and ccy = "KRW"'
        value = df.jquery(query)['plf_krw'].sum()
        df = df.jquery(f"not({query})")
        values.append(value)
        # KRW BS
        query = 'risk_id like "%BS%" and ccy = "KRW"'
        value = df.jquery(query)['plf_krw'].sum()
        df = df.jquery(f"not({query})")
        values.append(value)
        # KRW FT
        query = 'risk_id like "%FT%" and ccy = "KRW" and type ^= "DOLLARFUT"'
        value = df.jquery(query)['plf_krw'].sum()
        df = df.jquery(f"not({query})")
        values.append(value)
        # KRW CS
        query = 'risk_id like "%CS%" and ccy = "KRW"'
        value = df.jquery(query)['plf_krw'].sum()
        df = df.jquery(f"not({query})")
        values.append(value)
        # KRW BOND RE
        query = 'risk_id like "%RE%" and type = "BOND" and ccy = "KRW"'
        value = df.jquery(query)['plf_krw'].sum()
        df = df.jquery(f"not({query})")
        values.append(value)
        # KRW CPSTB RE
        query = 'risk_id like "%RE%" and type = "CPSTB" and ccy = "KRW"'
        value = df.jquery(query)['plf_krw'].sum()
        df = df.jquery(f"not({query})")
        values.append(value)
        # USD SWAP
        query = 'risk_id like "%SW%" and ccy = "USD"'
        value = df.jquery(query)['plf_krw'].sum()
        df = df.jquery(f"not({query})")
        values.append(value)
        # USD BS
        query = 'risk_id like "%BS%" and ccy = "USD"'
        value = df.jquery(query)['plf_krw'].sum()
        df = df.jquery(f"not({query})")
        values.append(value)
        # USD FT
        query = 'risk_id like "%FT%" and ccy = "USD"'
        value = df.jquery(query)['plf_krw'].sum()
        df = df.jquery(f"not({query})")
        values.append(value)
        # USD CC
        query = 'risk_id like "%CC%" and ccy = "USD"'
        value = df.jquery(query)['plf_krw'].sum()
        df = df.jquery(f"not({query})")
        values.append(value)
        # USD FX
        query = 'risk_id like "USDFX%" or (risk_id like "%FT%" and type = "DOLLARFUT")'
        value = df.jquery(query)['plf_krw'].sum()
        df = df.jquery(f"not({query})")
        values.append(value)
        # USD KP spread
        query = 'risk_id like "USDRE%" and type = "BOND"'
        value = df.jquery(query)['plf_krw'].sum()
        df = df.jquery(f"not({query})")
        values.append(value)
        # USD 선물시간차
        value = 0
        values.append(value)
        # 기타 FX
        query = 'risk_id like "%FX%"'
        value = df.jquery(query)['plf_krw'].sum()
        df = df.jquery(f"not({query})")
        values.append(value)
        # EXOTIC (가스공사 / 종근당)
        query = 'id = "KR6185751FA4"'
        value = df_res.jquery(query)['plf_krw'].sum()
        df_res = df_res.jquery(f"not({query})")
        values.append(value)
        value = df_res['plf_krw'].sum()     # 일단 종근당이 아닌건 전부 가스공사에 집계 (TOTAL 정합성)
        values.append(value)
        # EQ / EQFUT (키움증권)
        query = 'type in ("EQUITY","EQFUT") and not risk_id like "%ND%"'
        value = df.jquery(query)['plf_krw'].sum()
        df = df.jquery(f"not({query})")
        values.append(value)
        # New Deal
        query = 'risk_id like "%ND%"'
        value = df.jquery(query)['plf_krw'].sum()
        df = df.jquery(f"not({query})")
        values.append(value)
        # VBOND 오차
        query = 'risk_id like "%RE%" and sector = "VBOND"'
        value = df.jquery(query)['plf_krw'].sum()
        df = df.jquery(f"not({query})")
        values.append(value)
        # Residual
        query = 'risk_id like "%RE%"'
        value = df.jquery(query)['plf_krw'].sum()
        df = df.jquery(f"not({query})")
        values.append(value)
        print(df)

        import numpy as np
        values = np.array(values).reshape(-1,1)
        ws.range("H7").value = values / 10000

        from server.lib.sub_module import easily_used
        yesterday = self.yesterday_config.get()
        today = self.today_config.get()

        def get_bond_px (tdate, code):
            query = \
                f'''
                    select nvl(DIRTYPRICE, 0) AS VAL
                    from if_bond_data
                    where TDATE = '{tdate}' and CODE='{code}' AND DATASOURCE='KAP'
                    '''
            try:
                return easily_used.request_query(query).values[0][0]
            except:
                return np.nan
        px_1 = get_bond_px(today, 'KR350801GBB8')
        chg_1 = px_1 - get_bond_px(yesterday, 'KR350801GBB8')
        px_2 = get_bond_px(today, 'KR6185751FA4')
        chg_2 = px_2 - get_bond_px(yesterday, 'KR6185751FA4')
        px_3 = get_bond_px(today, 'KR703949K031')
        chg_3 = px_3 - get_bond_px(yesterday, 'KR703949K031')
        ws.range("K46").value = [[px_1, px_2, px_3], [chg_1, chg_2, chg_3]]

        # 키움증권RCPS용 임시코드
        import plapp_dbconn

        stock_code = 'KR7039490008'
        fut_code = 'KR41HEWB0000'
        ws.range("M48").value = plapp_dbconn.get_equity_p(today, stock_code)
        try:
            ws.range("M49").value = plapp_dbconn.get_equity_p(today, fut_code) * 10
        except Exception:
            ws.range("M49").value = 0

        ws.range("W45").value = plapp_dbconn.get_rcps_conv(today, stock_code)
        ws.range("W46").value = plapp_dbconn.get_yesterday_data(yesterday, "RCPS_AMT")
        ws.range("W47").value = plapp_dbconn.get_yesterday_data(yesterday, "VBOND_DIFF")
        ws.range("W48").value = plapp_dbconn.get_yesterday_data(yesterday, "FICC_PL_Y")
        ws.range("W49").value = plapp_dbconn.get_yesterday_data(yesterday, "BIZ_PL_Y")
        ws.range("W50").value = plapp_dbconn.get_yesterday_data(yesterday, "FX_POSITION")



        import pandas as pd

        df = self.bds.gather('plf_krw', 'sector', 'type')
        df_res = df.jquery('sector like "E\_%"')
        df = df.jquery('not (sector like "E\_%")')

        df['risk'] = df['risk_id'].str[3:5]
        mask = df['risk'].isin(['CR','RL', 'SW', 'BS', 'CS', 'FT', 'CC', 'FX', 'ND'])
        df.loc[~mask, 'risk'] = 'RE'

        df.loc[~df['ccy'].isin(['KRW', 'USD']), 'ccy'] = 'ETC'
        df['index'] = df['ccy'] + df['risk']
        df['plf_krw'] = df['plf_krw']/10000
        types = ['BOND', 'CPSTB', 'KRWFUT', 'USDFUT', 'IRS', 'CRS', 'VBOND', 'DOLLARFUT',
                 'FUNDING', 'FEE', 'INTERNAL',
                 'FXSPOT', 'FXFWD', 'FXFUND', 'FXOPT']
        df.loc[~df['type'].isin(types), 'type'] = 'ETC'
        df2 = df.groupby(['index'])['plf_krw'].sum().reset_index()
        df2['type'] = 'TOTAL'
        df = pd.concat([df, df2])

        cols = ['TOTAL'] + types + ['ETC']
        rows = ['KRWCR', 'USDCR', 'ETCCR', 'KRWRL', 'USDRL', 'ETCRL',
                'KRWSW', 'KRWBS', 'KRWFT', 'KRWCS', 'USDSW', 'USDBS', 'USDFT', 'USDCC', 'USDFX', 'ETCFX',
                'KRWND', 'USDND', 'ETCND', 'KRWRE', 'USDRE', 'ETCRE']

        df = self.func_pivot(df, 'index', 'type', 'plf_krw', index_list=rows, column_list=cols)
        ws.range("V7").value = df.values

        # EXOTIC (가스공사 / 종근당)
        df_res['index'] = '기타'
        df_res['plf_krw'] = df_res['plf_krw']/10000
        mask = (df_res['id'] == "KR6185751FA4")
        df_res.loc[mask, 'index'] = "종근당"
        mask = (df_res['id'] == "KR350801GBB8")
        df_res.loc[mask, 'index'] = "가스공사"

        df_res['type'] = "EXPLAINED"
        mask = (df_res['risk_id'].str.contains("RE", na=False))
        df_res.loc[mask, 'type'] = "UNEXPLAINED"

        rows = ["종근당", "가스공사", "기타"]
        cols = ["EXPLAINED", "UNEXPLAINED"]

        df_res = self.func_pivot(df_res, 'index', 'type', 'plf_krw', index_list=rows, column_list=cols)
        ws.range("W32").value = df_res.values

        import bds_import
        df = bds_import.pl_segment(today, today, only_closed=False, only_total=True)
        self.eraser(ws, "J72", "M94")

        if len(df) > 0:
            mapping = {'KRWCR': 0, 'USDCR': 0, 'ETCCR': 0,
                   'KRWRL': 1, 'USDRL': 1, 'ETCRL': 1,
                   'KRWSW': 2, 'KRWSWA': 2,
                   'KRWBS': 3, 'KRWBSA': 3,
                   'KRWFT': 4, 'KRWFTA': 4,
                   'KRWCS': 5,
                   'KRWREB': 6,
                   'KRWREC': 7,
                   'USDSW': 8, 'USDSWA': 8,
                   'USDBS': 9, 'USDBSA': 9,
                   'USDFT': 10, 'USDFTA': 10,
                   'USDCC': 11,
                   'USDFX': 12, 'USDFXA': 12,
                   'USDREB': 13,
                   'USDFTB': 14,
                   'ETCFX': 15,
                   'EXOTIC1': 16,
                   'EXOTIC': 17,
                   'EQUITY': 18,
                   'KRWND': 19, 'USDND': 19, 'ETCND': 19,
                   'KRWREV': 20, 'USDREV': 20, 'ETCREV': 20,
                   'KRWRE': 21, 'USDRE': 21, 'ETCRE': 21, 'KRWREA': 21, 'USDREA': 21, 'ETCREA': 21
                   }
            df['row'] = df['sgmt'].map(mapping)
            rows = list(range(22))
            cols = df['ttime'].drop_duplicates().sort_values(ascending=False)
            df = self.func_pivot(df, 'row', 'ttime', 'pls_krw', index_list=rows, column_list=cols)

            ws.range("J73").value = df.values
            ws.range("J72").value = ("'"+cols).values


    def work_export_pl_est(self):
        self.check_requirement(['wb'])
        ws = self.xwbook.sheets['PL_EST']
        today = self.today_config.get()
        time = self.time_config.get()
        import pandas as pd
        import bds_export
        cols = ['TOTAL', 'BOND', 'CPSTB', 'KRWFUT', 'USDFUT', 'IRS', 'CRS', 'VBOND', 'DOLLARFUT',
                'FUNDING', 'FEE', 'INTERNAL',
                'FXSPOT', 'FXFWD', 'FXFUND', 'FXOPT', 'ETC']
        rows = ['KRWCR', 'USDCR', 'ETCCR', 'KRWRL', 'USDRL', 'ETCRL',
                'KRWSW', 'KRWBS', 'KRWFT', 'KRWCS', 'USDSW', 'USDBS', 'USDFT', 'USDCC', 'USDFX', 'ETCFX',
                'KRWND', 'USDND', 'ETCND', 'KRWRE', 'USDRE', 'ETCRE']

        # BASIC
        vals = ws.range("V7", "AL28").value
        df = pd.DataFrame([(r, c, vals[i][j]) for i, r in enumerate(rows) for j, c in enumerate(cols)],
                          columns=["sgmt", "asset_type", "pls_krw"])
        df['config'] = "BASE"

        # ADDITIONAL
        val1 = ws.range("AN7", "AN28").value
        val2 = ws.range("AO7", "AO28").value
        df2 = pd.DataFrame(zip(val1, val2), columns=["sgmt", "pls_krw"]).dropna()
        df2['asset_type'] = "TOTAL"
        df2['config'] = "ADDITIONAL"

        df = pd.concat([df, df2]).dropna()
        df['tdate'] = str(today)
        df['ttime'] = str(time)
        bds_export.delete_data("JUN_PL_SEGMENT", today, time)
        bds_export.upload_data("JUN_PL_SEGMENT", df)
        self.log(f"pl segment data upload complete [JUN_PL_SEGMENT]")

        import plapp_dbconn
        plapp_dbconn.delete_etcdata(today)
        plapp_dbconn.export_etcdata(today, "RCPS_AMT", ws.range("X46").value)
        plapp_dbconn.export_etcdata(today, "VBOND_DIFF", ws.range("X47").value)
        plapp_dbconn.export_etcdata(today, "FICC_PL_Y", ws.range("X48").value)
        plapp_dbconn.export_etcdata(today, "BIZ_PL_Y", ws.range("X49").value)
        plapp_dbconn.export_etcdata(today, "FX_POSITION", ws.range("X50").value)
        self.log(f"etc data upload complete [JUN_PL_ETCDATA]")

    def work_write_pl_period(self):
        self.check_requirement(['wb'])
        ws = self.xwbook.sheets['기간 손익']
        sdate = self.plp_sdate.get()
        edate = self.plp_edate.get()
        import pandas as pd
        import bds_import
        df = bds_import.pl_segment(sdate, edate)
        #날짜 입력
        ws.range("K5").value = sdate
        ws.range("L5").value = edate
        #BASE
        df_1 = df.jquery('config = "BASE"')
        cols = ['TOTAL', 'BOND', 'CPSTB', 'KRWFUT', 'USDFUT', 'IRS', 'CRS', 'VBOND', 'DOLLARFUT',
                'FUNDING', 'FEE', 'INTERNAL',
                'FXSPOT', 'FXFWD', 'FXFUND', 'FXOPT', 'ETC']
        rows = ['KRWCR', 'USDCR', 'ETCCR', 'KRWRL', 'USDRL', 'ETCRL',
                'KRWSW', 'KRWBS', 'KRWFT', 'KRWCS', 'USDSW', 'USDBS', 'USDFT', 'USDCC', 'USDFX', 'ETCFX',
                'KRWND', 'USDND', 'ETCND', 'KRWRE', 'USDRE', 'ETCRE']
        df_1 = self.func_pivot(df, 'sgmt', 'asset_type', 'pls_krw', index_list=rows, column_list=cols)
        ws.range("Q7").value = df_1.values
        # ADDITIONAL
        df_1 = df.jquery('config = "ADDITIONAL"')
        cols = ['TOTAL']
        rows = ['KRWFTA', 'USDFTA', 'USDFTB', 'USDFXA', 'KRWSWA', 'KRWBSA', 'USDSWA', 'USDBSA', 'EXOTIC', 'KRWREA',
                'USDREA', 'ETCREA', 'KRWREB', 'KRWREC', 'USDREB', 'KRWREV', 'USDREV', 'ETCREV', 'EXOTIC1', 'EQUITY']
        df_1 = self.func_pivot(df, 'sgmt', 'asset_type', 'pls_krw', index_list=rows, column_list=cols)
        ws.range("AI7").value = df_1.values


    def work_read_mkt_daily(self, time=None, sheet_name='MKT_DAILY'):
        self.check_requirement(['wb', 'bds'])
        ws = self.xwbook.sheets[sheet_name]
        if time is None:
            time = self.time_new.get()

        import pandas as pd
        # BASIC 커브 장중 데이터 로드
        table = ws.range("E8", "I27").value
        col = ws.range("E7", "I7").value
        row = ws.range("D8", "D27").value
        df = pd.DataFrame(table, columns=col, index=row)
        df = df.reset_index().melt(id_vars='index', var_name='col', value_name='mkt_value')
        df['risk_id'] = df['col'] + df['index']
        df['mkt_value'] = df['mkt_value'] / 100

        # CREDIT 커브 로드
        table = ws.range("E35", "V60").value
        col = ws.range("E33", "V33").value
        row = ws.range("D35", "D60").value
        df_1 = pd.DataFrame(table, columns=col, index=row)
        df_1 = df_1.reset_index().melt(id_vars='index', var_name='col', value_name='chg_value')
        df_1 = df_1.dropna(subset='index')
        df_1['risk_id'] = self.bds.RH.risk_n_to_id(df_1['index'].astype('int64') * 10000 + 1000 + df_1['col'].astype('int64'))
        df_1['chg_value'] = df_1['chg_value'] / 10000
        df_1 = self.bds.mkt.gather('chg_value', 'mkt_value_yesterday', dfs=df_1)
        df_1['mkt_value'] = df_1['mkt_value_yesterday'] + df_1['chg_value']
        df_1 = df_1.drop_duplicates(subset='risk_id')

        df = pd.concat([df, df_1])

        val1 = ws.range("AA8", "AA27").value
        val2 = ws.range("AC8", "AC27").value
        df2 = pd.DataFrame(zip(val1, val2), columns=['risk_id', 'mkt_value']).dropna()

        val1 = ws.range("AH8", "AH27").value
        val2 = ws.range("AJ8", "AJ27").value
        df3 = pd.DataFrame(zip(val1, val2), columns=['risk_id', 'mkt_value']).dropna()

        self.bds.upload_time(time, df, df2, df3)
        self.func_config_update()

    def work_reset_mkt_daily(self):
        self.check_requirement(['wb'])
        ws = self.xwbook.sheets['MKT_DAILY']
        ws.range('A1').value = self.default_sheet['MKT_DAILY']

    def log_finish(self, message, success = True, error="Unknown"):
        if success:
            self.log(f"[작업 완료]: {message}")
        else:
            self.log(f"[작업 실패]: {message}")
            self.log(f"[ERROR]: {error}")

    def log(self, message):
        def append():
            self.log_text.insert(tk.END, message + '\n')
            self.log_text.see(tk.END)

        self.root.after(0, append)

    def save_default_sheet(self, sheet_name):
        self.check_requirement(['wb'])
        ws = self.xwbook.sheets[sheet_name]
        used_rng = ws.used_range
        sheet_values = used_rng.formula

        self.default_sheet[sheet_name] = sheet_values


    def eraser(self, ws, from_cell, to_cell=None):
        if to_cell is None:
            last_row = ws.cells.last_cell.row
            last_col = ws.cells.last_cell.column
            rng = ws.range(from_cell, (last_row, last_col))
        else:
            rng = ws.range(from_cell, to_cell)
        rng.clear_contents()

    def open_excel(self):
        self.file_path = os.path.join(self.save_dir.get(), self.file_name.get())
        if not os.path.exists(self.file_path):
            self.log("🔄 복사본 생성중...")
            self.shutil.copyfile(self.template_path.get(), self.file_path)
            self.log("복사본 생성 완료")
        else:
            self.log("경로에 파일 존재: 여는 중")

        self.start_wb()
        self.save_default_sheet('MKT_DAILY')
        self.log("파일 열기 완료")
        self.end_wb()

    def start_wb(self, view_log=False):
        self.file_path = os.path.join(self.save_dir.get(), self.file_name.get())
        if not os.path.exists(self.file_path):
            self.log("🔄 복사본 생성중...")
            self.shutil.copyfile(self.template_path.get(), self.file_path)
            self.log("복사본 생성 완료")
        else:
            if view_log:
                self.log("경로에 파일 존재: 여는 중")
        self.xwbook, self.xwapp, _ = self.open_workbook(self.file_name.get(), self.file_path, visible=True)
        if view_log:
            self.log("파일 열기 완료")


    def end_wb(self):
        try:
            del self.xwbook
            self.xwbook = None
        except Exception:
            pass
        try:
            del self.xwapp
            self.xwapp = None
        except Exception:
            pass

    def open_workbook(self, base_name: str, copy_path: str, visible: bool):
        """
        1) 이미 열린 같은 파일이 있으면 그 워크북에 붙기 (버전 무관, 닫지 않음)
        2) 없으면 '실행 중인 Excel 앱'을 재사용하여 열기
        3) 실행 중인 앱이 하나도 없으면 새 App을 만들고 열기 (기본적으로 2019가 올라옴)
        반환: (book, app, own_app)
          - own_app=True : 이 호출에서 새 App을 만든 경우(단, 기본 정책상 닫지 않음)
        """
        import xlwings as xw
        from pathlib import Path

        target_name = Path(base_name).name.lower()
        abs_path = str(Path(copy_path).resolve())

        # 1) 이미 열린 워크북 탐색
        try:
            for pid in xw.apps.keys():
                app = xw.apps[pid]
                for wb in app.books:
                    try:
                        if Path(wb.fullname).name.lower() == target_name:
                            # 사용자가 열어둔 앱/워크북을 존중: 보이기 설정은 변경하지 않음
                            return wb, app, False
                    except Exception:
                        pass
        except Exception:
            pass

        # 2) 실행 중인 Excel 앱 재사용
        target_app = None
        try:
            # 16.x(2016/2019/365) 선호 or 14.x (2010) 선호
            for pid in xw.apps.keys():
                app = xw.apps[pid]
                try:
                    if app.version.startswith("14"):
                        target_app = app
                        break
                except Exception:
                    pass
            # 없으면 실행 중인 아무 앱이나 재사용
            if target_app is None:
                for pid in xw.apps.keys():
                    target_app = xw.apps[pid]
                    break
        except Exception:
            target_app = None

        if target_app is not None:
            # 기존 앱의 표시 상태는 건드리지 않음(다른 작업 방해 방지)
            book = target_app.books.open(abs_path, update_links=False, read_only=False)
            return book, target_app, False

        # 3) 실행 중인 앱이 없으면 새 App 생성 (기본 COM: 64비트라면 2019가 뜸)
        app = xw.App(visible=bool(visible), add_book=False)
        try:
            book = app.books.open(abs_path, update_links=False, read_only=False)
            # 중요: 숨김으로 띄운 채 오래 방치하면 크래시가 날 수 있으므로
            # 새로 띄운 경우이고 visible=False라면 안정성을 위해 보이게 전환
            if not visible:
                app.visible = True  # 결과 파일을 사용자에게 보여주며 안정성 확보
            return book, app, True
        except Exception:
            try:
                app.quit()
            except Exception:
                pass
            raise

    def end_workbook(self, xwbook=None, xwapp=None):
        if xwbook is None:
            xwbook = self.xwbook
        if xwapp is None:
            xwapp = self.xwapp
        try:
            del xwbook
        except Exception:
            pass
        try:
            del xwapp
        except Exception:
            pass

    def exit_app(self):
        self.root.destroy()


# 실행
if __name__ == "__main__":
    root = tk.Tk()
    root.title("손익 분개")
    root.geometry("800x600")
    # root = tk.Window(themename="newtheme")
    # import ttkbootstrap as tb
    # style = tb.Style("flatly")
    # style.master = root
    app = PlApp(root)
    root.mainloop()