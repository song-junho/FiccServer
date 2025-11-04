import os
import sys
import tkinter as tk
from tkinter import filedialog, ttk, messagebox
from threading import Thread
import traceback

# -------- 경로 설정 --------
server_path = r'C:\Users\Administrator\PycharmProjects\FiccServer'
sys.path.insert(0, server_path)
os.chdir(server_path)

# -------- 기본 경로 --------
DEFAULT_TEMPLATE_PATH = r"\\10.20.6.62\부서공유폴더_10.20.6.62\일간보고서_V2\마켓레포트\MarketReport_template.xlsx"
DEFAULT_SAVE_DIR = r"\\10.20.6.62\부서공유폴더_10.20.6.62\일간보고서_V2\마켓레포트"


class MarketReportApp:
    def __init__(self, root):
        self.root = root
        self.root.title("MarketReport Maker")
        self.root.geometry("400x300")

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(expand=True, fill='both')

        self.sheet1 = ttk.Frame(self.notebook)
        self.notebook.add(self.sheet1, text="Sheet1")

        self.sheet2 = ttk.Frame(self.notebook)
        self.notebook.add(self.sheet2, text="Sheet2")

        self.create_sheet1()
        self.create_sheet2()

        self.root.after(100, self._loading)
        # self.root.after(100, self._loading_tasks)

    def create_sheet1(self):
        tk.Label(self.sheet1, text="날짜 (YYYYMMDD):").grid(row=0, column=0, columnspan=2)
        self.calc_date = tk.StringVar(value="wait...")
        self.date_entry = tk.Entry(self.sheet1, textvariable=self.calc_date, width=20, state="disabled")
        self.date_entry.grid(row=0, column=2, columnspan=2, sticky="w")

        self.visible_var = tk.BooleanVar(value=True)
        tk.Checkbutton(self.sheet1, text="엑셀 창 보이기", variable=self.visible_var).grid(row=1, column=0, columnspan=5)

        self.use_template_var = tk.BooleanVar(value=False)
        tk.Checkbutton(self.sheet1, text="템플릿 파일 수동 선택", variable=self.use_template_var).grid(row=2, column=0, columnspan=5)

        self.use_save_dir_var = tk.BooleanVar(value=False)
        tk.Checkbutton(self.sheet1, text="저장 경로 수동 선택", variable=self.use_save_dir_var).grid(row=3, column=0, columnspan=5)

        self.auto_save_var = tk.BooleanVar(value=True)
        tk.Checkbutton(self.sheet1, text="자동 저장", variable=self.auto_save_var).grid(row=4, column=0, columnspan=5)

        self.tsy_run = tk.BooleanVar(value=True)
        tk.Checkbutton(self.sheet1, text="TSY", variable=self.tsy_run).grid(row=5, column=0, columnspan=1)

        self.irs_run = tk.BooleanVar(value=True)
        tk.Checkbutton(self.sheet1, text="IRS", variable=self.irs_run).grid(row=5, column=1, columnspan=1)

        self.ss_run = tk.BooleanVar(value=True)
        tk.Checkbutton(self.sheet1, text="SS", variable=self.ss_run).grid(row=5, column=2, columnspan=1)

        self.ccbasis_run = tk.BooleanVar(value=True)
        tk.Checkbutton(self.sheet1, text="CC BASIS", variable=self.ccbasis_run).grid(row=5, column=3, columnspan=1)

        self.fx_run = tk.BooleanVar(value=True)
        tk.Checkbutton(self.sheet1, text="FX", variable=self.fx_run).grid(row=5, column=4, columnspan=1)

        self.tsyfut_run = tk.BooleanVar(value=True)
        tk.Checkbutton(self.sheet1, text="TSYFUT", variable=self.tsyfut_run).grid(row=6, column=0, columnspan=1)

        self.cds_run = tk.BooleanVar(value=True)
        tk.Checkbutton(self.sheet1, text="CDS", variable=self.cds_run).grid(row=6, column=1, columnspan=1)

        self.run_button = tk.Button(self.sheet1, text="실행", command=self.run, state='disabled')
        self.run_button.grid(row=7, column=0, columnspan=2)
        self.close_button = tk.Button(self.sheet1, text="닫기", command=self.exit_app)
        self.close_button.grid(row=7, column=2, columnspan=2)

        self.result_label = tk.Label(self.sheet1, text="")
        self.result_label.grid(row=8, column=0, columnspan=5, rowspan=5)

        self.pb = ttk.Progressbar(self.sheet1, mode="indeterminate", length=60)
        self.pb.grid(row=0, column=4, padx=8)
        self.pb.start(10)

    def create_sheet2(self):
        frame = tk.Frame(self.sheet2)
        frame.pack(expand=True, fill='both', padx=5, pady=5)

        self.log_text = tk.Text(frame, height=10, wrap='word')
        self.log_text.pack(side=tk.LEFT, expand=True, fill='both')

        scrollbar = tk.Scrollbar(frame, command=self.log_text.yview)
        scrollbar.pack(side=tk.RIGHT, fill='y')
        self.log_text.config(yscrollcommand=scrollbar.set)

    def _loading(self):
        Thread(target=self._worker_load_default_date, daemon=True).start()

    def _loading_tasks(self):
        Thread(target=self._worker_load_tasks, daemon=True).start()

    def _worker_load_default_date(self):
        try:
            # 여기서 무거운 모듈들을 import (GUI는 이미 떠 있음)
            import pandas as pd
            from server.lib.sub_module import easily_used
            # (필요하다면 여기서 미리 가져와 캐시해도 됨)
            # from server.jobs.excel_report import MktReportCcBasis, MktReportIrs, MktReportSs, MktReportTsy, MktReportFx

            date_cls = easily_used.get_date_cls("KRW")
            default_date = date_cls.day_add(pd.Timestamp.today().normalize(), -1, 1).strftime('%Y%m%d')

            # 메인 스레드에서 UI 업데이트
            self.root.after(0, self._on_default_date_ready, default_date)

            import shutil
            import xlwings as xw
            from pathlib import Path
            from datetime import datetime
            from server.jobs.excel_report import MktReportCcBasis, MktReportIrs, MktReportSs, MktReportTsy, MktReportFx, MktReportTsyFutures, MktReportCDS
            self.shutil = shutil
            self.xw = xw
            self.Path = Path
            self.dt = datetime

            self.mr_tsy = MktReportTsy
            self.mr_irs = MktReportIrs
            self.mr_ss = MktReportSs
            self.mr_ccbasis = MktReportCcBasis
            self.mr_fx = MktReportFx
            self.mr_tsyfut = MktReportTsyFutures
            self.mr_cds = MktReportCDS
            self.root.after(0, lambda: self.run_button.config(state='normal'))
        except Exception:
            err = traceback.format_exc()
            self.root.after(0, self._on_default_date_failed, err)

    # ---- UI 반영 ----
    def _on_default_date_ready(self, default_date: str):
        self.pb.stop(); self.pb.grid_remove()
        self.date_entry.config(state="normal")
        self.calc_date.set(default_date)  # wait... → 계산된 값

    def _on_default_date_failed(self, err_text: str):
        self.pb.stop(); self.pb.grid_remove()
        self.date_entry.config(state="normal")
        self.calc_date.set("")  # 비워두고 사용자가 직접 입력하게
        messagebox.showerror("초기화 실패", f"default_date 계산에 실패했습니다.\n\n{err_text}")

    def _worker_load_tasks(self):
        from server.jobs.excel_report import MktReportCcBasis, MktReportIrs, MktReportSs, MktReportTsy, MktReportFx, MktReportTsyFutures
        self.mr_tsy = MktReportTsy
        self.mr_irs = MktReportIrs
        self.mr_ss = MktReportSs
        self.mr_ccbasis = MktReportCcBasis
        self.mr_fx = MktReportFx
        self.mr_tsyfut = MktReportTsyFutures
        self.root.after(0, lambda: self.run_button.config(state='normal'))

    def run(self):
        self.result_label.config(text="🔄 보고서 생성 중입니다...")
        self.root.update()

        date_str = self.date_entry.get()
        if not date_str:
            self.result_label.config(text="❗ 날짜를 입력하세요.")
            return

        try:
            self.dt.strptime(date_str, "%Y%m%d")
        except ValueError:
            self.result_label.config(text="❗ 날짜 형식은 YYYYMMDD입니다.")
            return

        # 템플릿 경로
        if self.use_template_var.get():
            template_path = filedialog.askopenfilename(
                title="엑셀 템플릿 선택",
                initialdir=os.path.dirname(DEFAULT_TEMPLATE_PATH),
                filetypes=[("Excel files", "*.xlsx *.xlsm")]
            )
            if not template_path:
                self.result_label.config(text="❗ 템플릿을 선택하지 않았습니다.")
                return
        else:
            template_path = DEFAULT_TEMPLATE_PATH

        # 저장 경로
        if self.use_save_dir_var.get():
            save_dir = filedialog.askdirectory(
                title="저장할 폴더 선택",
                initialdir=DEFAULT_SAVE_DIR
            )
            if not save_dir:
                self.result_label.config(text="❗ 저장 경로를 선택하지 않았습니다.")
                return
        else:
            save_dir = DEFAULT_SAVE_DIR

        self.run_button.config(state='disabled')

        base_name = f"MarketReport_{date_str}.xlsx"
        copy_path = os.path.join(save_dir, base_name)
        if not os.path.exists(copy_path):
            self.log("🔄 복사본 생성중...")
            self.shutil.copyfile(template_path, copy_path)

        args = (base_name, date_str, copy_path)

        Thread(target=self.main_work, args=args).start()

    def main_work(self, base_name, date_str, copy_path):
        self.log("🔄 엑셀 여는 중...")

        book, app, own_app = self.open_workbook(base_name, copy_path, self.visible_var.get())
        '''
        try:
            book = xw.Book(base_name)
        except:
            app = xw.App(visible=visible_var.get(), add_book=False)
            book = app.books.open(copy_path)
        '''
        try:
            if self.tsy_run.get():
                self.log("🔄 TSY 시트 생성중...")
                self.mr_tsy(date_str, copy_path).run()
                self.log("🔄 TSYR 시트 생성중...")
                self.mr_tsy(date_str, copy_path, krwtsy='KRWTSYR', sheet_name='TSYR').run()
            if self.irs_run.get():
                self.log("🔄 IRS 시트 생성중...")
                self.mr_irs(date_str, copy_path).run()
            if self.ss_run.get():
                self.log("🔄 SS 시트 생성중...")
                self.mr_ss(date_str, copy_path).run()
            if self.ccbasis_run.get():
                self.log("🔄 CCS 시트 생성중...")
                self.mr_ccbasis(date_str, copy_path).run()
            if self.fx_run.get():
                self.log("🔄 FX 시트 생성중...")
                self.mr_fx(date_str, copy_path).run()
            if self.tsyfut_run.get():
                self.log("🔄 TSYFUT 시트 생성중...")
                self.mr_tsyfut(date_str, copy_path).run()
            if self.cds_run.get():
                self.log("🔄 CDS 시트 생성중...")
                self.mr_cds(date_str, copy_path).run()
            self.log(f"✅ 생성 완료: {copy_path}")
            if self.auto_save_var.get():
                book.save()
                self.log(f"✅ 자동 저장 완료")

        finally:
            # 결과 파일/앱은 닫지 않는다(요구사항 1 충족).
            # 단, Python에서의 COM 참조만 끊어 메모리 누수/잠금 방지.
            try:
                # book.close() 또는 app.quit() 호출 금지
                pass
            finally:
                # 참조 해제(가비지 컬렉션 유도)
                try:
                    del book
                except Exception:
                    pass
                try:
                    del app
                except Exception:
                    pass
        self.root.after(0, lambda: self.run_button.config(state='normal'))
        self.root.after(0, lambda: self.result_label.config(text="✅ 생성 완료"))

    def exit_app(self):
        self.root.destroy()

    def log(self, message):
        def append():
            self.log_text.insert(tk.END, message + '\n')
            self.log_text.see(tk.END)

        self.root.after(0, append)

    # ________ 엑셀 오프너 _______
    def open_workbook(self, base_name: str, copy_path: str, visible: bool):
        """
        1) 이미 열린 같은 파일이 있으면 그 워크북에 붙기 (버전 무관, 닫지 않음)
        2) 없으면 '실행 중인 Excel 앱'을 재사용하여 열기 (가능하면 2019/365=16.x)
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

        # 2) 실행 중인 Excel 앱 재사용 (되도록 2019/365=16.x)
        target_app = None
        try:
            # 우선 16.x(2016/2019/365) 선호
            for pid in xw.apps.keys():
                app = xw.apps[pid]
                try:
                    if app.version.startswith("16"):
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

# ---- 사용 예시 ----
# book, app, own_app = open_workbook(base_name, copy_path, visible_var.get())
# ... 작업 ...
# if own_app:
#     app.quit()




if __name__ == "__main__":
    # -------- GUI 구성 --------
    root = tk.Tk()
    MarketReportApp(root)
    root.mainloop()


