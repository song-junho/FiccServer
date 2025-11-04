from pl_excel_app_v2 import PlApp
from marketreport_app import MarketReportApp
from krwtsy_app import KrwtsyjApp
import tkinter as tk
from tkinter import Menu

# -----------------------------
# 예시 앱
# -----------------------------

class AnalysisApp(tk.Frame):
    def __init__(self, master=None):
        super().__init__(master)
        self.pack(fill="both", expand=True)
        tk.Label(self, text="이것은 AnalysisApp (분석 도구)입니다.", font=("Arial", 14)).pack(pady=20)


# -----------------------------
# 메인 메뉴창
# -----------------------------
class MainApp:
    def __init__(self, root):
        self.root = root
        self.root.title("메인 메뉴")
        self.root.geometry("600x20")

        # 메뉴바 생성
        menubar = Menu(self.root)
        file_menu = Menu(menubar, tearoff=0)
        db_menu = Menu(menubar, tearoff=0)

        # File → New → App 리스트
        file_new_menu = Menu(file_menu, tearoff=0)

        db_upload_menu = Menu(db_menu, tearoff=0)

        # 앱 목록 (추가/삭제 용이)
        self.file_apps = {
            "손익 분개": PlApp,
            "리포트 생성": MarketReportApp
        }
        self.db_apps = {
            "KRWTSY 계산/업로드": KrwtsyjApp,
        }

        # 자동 메뉴 생성
        for name, cls in self.file_apps.items():
            file_new_menu.add_command(label=name, command=lambda c=cls: self.open_new_window(c))

        for name, cls in self.db_apps.items():
            db_upload_menu.add_command(label=name, command=lambda c=cls: self.open_new_window(c))

        file_menu.add_cascade(label="New", menu=file_new_menu)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.quit)
        menubar.add_cascade(label="File", menu=file_menu)

        db_menu.add_cascade(label="Upload", menu=db_upload_menu)
        menubar.add_cascade(label="DB", menu=db_menu)

        self.root.config(menu=menubar)

        # 간단한 안내 레이블
        tk.Label(self.root, text="메뉴 → File → New → 앱 선택", font=("Arial", 12)).pack(pady=0)

    # 앱을 새 창(Toplevel)으로 실행
    def open_new_window(self, app_class):
        new_win = tk.Toplevel(self.root)
        new_win.title(app_class.__name__)
        new_win.geometry("800x600")
        app_class(new_win)  # 앱 클래스 인스턴스 생성


# -----------------------------
# 실행부
# -----------------------------
if __name__ == "__main__":
    root = tk.Tk()
    app = MainApp(root)
    root.mainloop()