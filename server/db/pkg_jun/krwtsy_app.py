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

class KrwtsyjApp:
    def __init__(self, root):
        self.root = root
        self.root.title("KRWTSYJ")
        self.root.geometry("400x200")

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
        tk.Label(self.sheet1, text="From (YYYYMMDD):").grid(row=0, column=0, columnspan=2)
        self.from_date = tk.StringVar(value="wait...")
        self.from_date_entry = tk.Entry(self.sheet1, textvariable=self.from_date, width=20, state="disabled")
        self.from_date_entry.grid(row=0, column=2, columnspan=2, sticky="w")

        tk.Label(self.sheet1, text="To (YYYYMMDD):").grid(row=1, column=0, columnspan=2)
        self.to_date = tk.StringVar(value="wait...")
        self.to_date_entry = tk.Entry(self.sheet1, textvariable=self.to_date, width=20, state="disabled")
        self.to_date_entry.grid(row=1, column=2, columnspan=2, sticky="w")

        self.run_button = tk.Button(self.sheet1, text="업로드", command=self.run, state='disabled')
        self.run_button.grid(row=2, column=0, columnspan=2)
        self.close_button = tk.Button(self.sheet1, text="닫기", command=self.exit_app)
        self.close_button.grid(row=2, column=2, columnspan=2)

        self.result_label = tk.Label(self.sheet1, text="")
        self.result_label.grid(row=3, column=0, columnspan=5, rowspan=5)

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
        self.from_date_entry.config(state="normal")
        self.to_date_entry.config(state="normal")
        self.from_date.set(default_date)  # wait... → 계산된 값
        self.to_date.set(default_date)  # wait... → 계산된 값

    def _on_default_date_failed(self, err_text: str):
        self.pb.stop(); self.pb.grid_remove()
        self.from_date_entry.config(state="normal")
        self.to_date_entry.config(state="normal")
        self.from_date.set("")  # 비워두고 사용자가 직접 입력하게
        self.to_date.set("")
        messagebox.showerror("초기화 실패", f"default_date 계산에 실패했습니다.\n\n{err_text}")

    def run(self):
        self.result_label.config(text="🔄 데이터 생성 중입니다...")
        self.log(f"🔄 계산 중")
        self.root.update()

        from_date = self.from_date.get()
        to_date = self.to_date.get()

        try:
            self.dt.strptime(from_date, "%Y%m%d")
            self.dt.strptime(to_date, "%Y%m%d")
        except ValueError:
            self.result_label.config(text="❗ 날짜 형식은 YYYYMMDD입니다.")
            return

        self.run_button.config(state='disabled')

        args = (from_date, to_date)
        Thread(target=self.main_work, args=args).start()

    def main_work(self, from_date, to_date):
        try:
            from KRWTSYJ_upload import upload_krwtsyj
            upload_krwtsyj(from_date, to_date)
            self.log(f"✅ 업로드 완료")
            self.result_label.config(text="완료")

        except Exception:
            err = traceback.format_exc()
            self.log(f"업로드 실패")
            self.log(f"{err}")
            self.result_label.config(text="비정상 종료")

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


