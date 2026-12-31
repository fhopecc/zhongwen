import datetime
import os
import re
import subprocess
import sys
import time
from pathlib import Path

SUMATRA_EXE = Path(r"C:\Tools\SumatraPDF\SumatraPDF.exe")
SUMATRA_SETTINGS = "fit"  # 依需求改為 "duplex,fit" 或留空
LOG_PATH = Path(r"C:\Tools\batch_print.log")
CMD_NAME = "印至預設印表機.cmd"

WORD_EXTS = {".doc", ".docx", ".docm", ".rtf"}
EXCEL_EXTS = {".xls", ".xlsx", ".xlsm", ".csv"}


def natural_key(path: Path):
    return [
        int(tok) if tok.isdigit() else tok.lower()
        for tok in re.split(r"(\d+)", path.name)
    ]


def log_msg(msg: str):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def get_sendto_dir() -> Path:
    appdata = os.environ.get("APPDATA")
    if not appdata:
        raise RuntimeError("找不到 APPDATA 環境變數，無法定位 SendTo 資料夾。")
    return Path(appdata) / "Microsoft" / "Windows" / "SendTo"


def install() -> Path:
    sendto_dir = get_sendto_dir()
    sendto_dir.mkdir(parents=True, exist_ok=True)

    script_path = Path(__file__).resolve()
    target_cmd = sendto_dir / CMD_NAME

    cmd_content = (
        "@echo off\r\n"
        'if "%~1"=="" exit /b 0\r\n'
        f'py -3 "{script_path}" %*\r\n'
    )

    try:
        target_cmd.write_text(cmd_content, encoding="mbcs")
    except UnicodeEncodeError:
        target_cmd.write_text(cmd_content, encoding="utf-8")

    log_msg(f"已安裝傳送到捷徑：{target_cmd}")
    return target_cmd


def print_pdf_sumatra(path: Path):
    if not SUMATRA_EXE.exists():
        raise FileNotFoundError(f"找不到 SumatraPDF: {SUMATRA_EXE}")
    cmd = [str(SUMATRA_EXE), "-print-to-default"]
    if SUMATRA_SETTINGS:
        cmd += ["-print-settings", SUMATRA_SETTINGS]
    cmd.append(str(path))
    res = subprocess.run(cmd, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"SumatraPDF 結束碼 {res.returncode}")


def print_word_com(paths: list[Path]):
    import win32com.client  # 需要 pip install pywin32

    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    try:
        for p in paths:
            doc = None
            try:
                doc = word.Documents.Open(str(p), ReadOnly=True, AddToRecentFiles=False)
                doc.PrintOut(Background=False)
                log_msg(f"OK [Word] {p.name}")
            except Exception as e:
                log_msg(f"ERR [Word] {p.name}: {e}")
            finally:
                if doc is not None:
                    doc.Close(SaveChanges=False)
            time.sleep(0.5)
    finally:
        word.Quit()


def print_excel_com(paths: list[Path]):
    import win32com.client  # 需要 pip install pywin32

    excel = win32com.client.DispatchEx("Excel.Application")
    excel.Visible = False
    excel.DisplayAlerts = False
    try:
        for p in paths:
            wb = None
            try:
                wb = excel.Workbooks.Open(str(p), ReadOnly=True)
                wb.PrintOut()
                log_msg(f"OK [Excel] {p.name}")
            except Exception as e:
                log_msg(f"ERR [Excel] {p.name}: {e}")
            finally:
                if wb is not None:
                    wb.Close(SaveChanges=False)
            time.sleep(0.5)
    finally:
        excel.Quit()


def main():
    args = sys.argv[1:]
    if "--install" in args:
        install()
        return

    files = [
        Path(arg).resolve()
        for arg in args
        if Path(arg).is_file()
    ]
    if not files:
        return

    files.sort(key=natural_key)

    word_queue: list[Path] = []
    excel_queue: list[Path] = []

    def flush_word():
        if word_queue:
            print_word_com(list(word_queue))
            word_queue.clear()

    def flush_excel():
        if excel_queue:
            print_excel_com(list(excel_queue))
            excel_queue.clear()

    for p in files:
        ext = p.suffix.lower()
        if ext == ".pdf":
            flush_word()
            flush_excel()
            try:
                print_pdf_sumatra(p)
                log_msg(f"OK [PDF] {p.name}")
            except Exception as e:
                log_msg(f"ERR [PDF] {p.name}: {e}")
            time.sleep(0.5)
        elif ext in WORD_EXTS:
            flush_excel()
            word_queue.append(p)
        elif ext in EXCEL_EXTS:
            flush_word()
            excel_queue.append(p)
        else:
            flush_word()
            flush_excel()
            try:
                os.startfile(str(p), "print")
                log_msg(f"OK [Shell:{ext}] {p.name}")
            except Exception as e:
                log_msg(f"ERR [Shell:{ext}] {p.name}: {e}")
            time.sleep(0.8)

    flush_word()
    flush_excel()


if __name__ == "__main__":
    main()