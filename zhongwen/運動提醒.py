import tkinter as tk
import sys
import winreg
from pathlib import Path
from datetime import datetime, timedelta
from threading import Thread
from PIL import Image, ImageDraw
import pystray


啟動項名稱 = "運動提醒"


def 安裝():
    """將目前程式加入目前使用者的 Windows 登入啟動項。"""
    程式路徑 = Path(__file__).resolve()
    解譯器 = Path(sys.executable).resolve()
    if 解譯器.name.lower() in ("python.exe", "pythonw.exe"):
        無視窗解譯器 = 解譯器.with_name("pythonw.exe")
    else:
        raise RuntimeError("無法確認 pythonw.exe 路徑，請使用正式安裝的 Python 執行安裝。")
    if not 無視窗解譯器.is_file():
        raise FileNotFoundError(f"找不到 {無視窗解譯器}")

    命令 = f'"{無視窗解譯器}" "{程式路徑}"'
    with winreg.CreateKeyEx(
        winreg.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\Run",
        0, winreg.KEY_SET_VALUE
    ) as key:
        winreg.SetValueEx(key, 啟動項名稱, 0, winreg.REG_SZ, 命令)
    return 命令


def 解除安裝():
    """移除登入啟動項，不刪除程式。"""
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.DeleteValue(key, 啟動項名稱)
        return True
    except FileNotFoundError:
        return False


class 運動提醒:
    def __init__(self, 間隔分鐘=30):
        self.間隔 = 間隔分鐘 * 60 * 1000

        self.root = tk.Tk()
        self.root.withdraw()

        self.排程 = None
        self.提醒視窗 = None
        self.下次時間 = None
        self.圖示 = None

        self.建立系統匣()
        self.重新計時()

    def 建立圖示(self):
        image = Image.new("RGB", (64, 64), "#1976D2")
        draw = ImageDraw.Draw(image)

        # 簡單的運動人物圖案
        draw.ellipse((26, 8, 38, 20), fill="white")
        draw.line((32, 20, 32, 42), fill="white", width=5)
        draw.line((32, 27, 17, 36), fill="white", width=5)
        draw.line((32, 27, 47, 36), fill="white", width=5)
        draw.line((32, 42, 20, 56), fill="white", width=5)
        draw.line((32, 42, 44, 56), fill="white", width=5)

        return image

    def 建立系統匣(self):
        self.圖示 = pystray.Icon(
            "運動提醒",
            self.建立圖示(),
            "運動提醒",
            menu=pystray.Menu(
                pystray.MenuItem(
                    lambda item: self.取得下次時間(),
                    None,
                    enabled=False
                ),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(
                    "運動回來",
                    self.系統匣運動回來
                ),
                pystray.MenuItem(
                    "結束程式",
                    self.系統匣結束
                )
            )
        )

        Thread(
            target=self.圖示.run,
            daemon=True
        ).start()

    def 取得下次時間(self):
        if self.下次時間 is None:
            return "尚未排程"

        return f"下次提醒：{self.下次時間:%H:%M:%S}"

    def 重新計時(self):
        if self.排程 is not None:
            self.root.after_cancel(self.排程)
            self.排程 = None

        self.下次時間 = datetime.now() + timedelta(
            milliseconds=self.間隔
        )

        self.排程 = self.root.after(
            self.間隔,
            self.提醒
        )

        if self.圖示 is not None:
            self.圖示.title = self.取得下次時間()
            self.圖示.update_menu()

    def 運動回來(self):
        if self.提醒視窗 is not None:
            self.提醒視窗.destroy()
            self.提醒視窗 = None

        self.重新計時()

    def 系統匣運動回來(self, icon, item):
        self.root.after(0, self.運動回來)

    def 提醒(self):
        self.排程 = None
        self.下次時間 = None

        if self.提醒視窗 is not None:
            return

        self.root.bell()

        視窗 = tk.Toplevel(self.root)
        self.提醒視窗 = 視窗

        視窗.title("運動時間到了")
        視窗.geometry("340x170")
        視窗.resizable(False, False)
        視窗.attributes("-topmost", True)

        tk.Label(
            視窗,
            text="已經坐了 30 分鐘！",
            font=("Microsoft JhengHei", 14, "bold")
        ).pack(pady=(20, 8))

        tk.Label(
            視窗,
            text="起來走一走、伸展一下，順便喝杯水喔！",
            font=("Microsoft JhengHei", 11)
        ).pack(pady=5)

        tk.Button(
            視窗,
            text="運動回來",
            font=("Microsoft JhengHei", 11),
            width=14,
            command=self.運動回來
        ).pack(pady=12)

        視窗.protocol("WM_DELETE_WINDOW", lambda: None)
        視窗.lift()
        視窗.focus_force()

        if self.圖示 is not None:
            self.圖示.title = "運動時間到了"
            self.圖示.update_menu()

    def 系統匣結束(self, icon, item):
        self.root.after(0, self.結束)

    def 結束(self):
        if self.排程 is not None:
            self.root.after_cancel(self.排程)

        if self.圖示 is not None:
            self.圖示.stop()

        self.root.destroy()

    def 執行(self):
        self.root.mainloop()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--install":
        print("已設定登入後自動啟動：", 安裝())
    elif len(sys.argv) > 1 and sys.argv[1] == "--uninstall":
        print("已移除啟動項" if 解除安裝() else "啟動項原本不存在")
    else:
        運動提醒(間隔分鐘=30).執行()
