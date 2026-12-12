"""圖片與 Windows 截圖 OCR 工具。

支援：
- PaddleOCR / Tesseract
- 中文簡繁轉換
- 傳統日文直排：欄位由右至左，同欄由上至下
"""

from pathlib import Path
from statistics import median
from zhongwen.程式 import 通知執行時間
import os
import tempfile


待識圖目錄 = Path(tempfile.gettempdir()) / "to_ocr"

# 模型與轉換器快取
_PADDLE_OCR = None
_OPENCC = {}


def 設定環境():
    """建立「截圖辨字」桌面捷徑。"""
    import sys
    import subprocess
    import importlib.util
    import winshell

    if importlib.util.find_spec("ndlocr_lite") is None:
        print("正在安裝 NDLOCR-Lite...")
        subprocess.run([sys.executable, "-m", "pip", "install", "ndlocr-lite"], check=True)
    else:
        print("NDLOCR-Lite 已安裝。")

    待識圖目錄.mkdir(parents=True, exist_ok=True)
    程式路徑 = Path(__file__).resolve()
    捷徑路徑 = os.path.join(winshell.desktop(), "截圖辨字.lnk")

    winshell.CreateShortcut(
        Path=捷徑路徑,
        Target=sys.executable,
        Arguments=f'"{程式路徑}" --OCR --engine paddle',
        Icon=(sys.executable, 0),
        Description="截圖辨字",
    )
    print("建立捷徑[截圖辨字]。")


def 安裝語言資料():
    """安裝 Tesseract 日文及日文直排語言資料。"""
    from zhongwen.檔 import 下載

    program_files = os.environ.get("ProgramFiles")
    if not program_files:
        raise FileNotFoundError("找不到 ProgramFiles 環境變數。")

    tesseract執行檔清單 = list(
        Path(program_files).glob(r"**/tesseract.exe")
    )
    if not tesseract執行檔清單:
        raise FileNotFoundError("在 Program Files 中找不到 tesseract.exe。")

    tessdata_dir = tesseract執行檔清單[0].parent / "tessdata"
    網址清單 = [
        (
            "https://github.com/tesseract-ocr/tessdata_fast/"
            "raw/refs/heads/main/jpn.traineddata"
        ),
        (
            "https://github.com/tesseract-ocr/tessdata_fast/"
            "raw/refs/heads/main/jpn_vert.traineddata"
        ),
    ]

    for 網址 in 網址清單:
        下載(網址, 儲存目錄=tessdata_dir)


def 取圖(圖):
    """將圖片載入記憶體，統一回傳獨立的 PIL RGB Image。

    支援 str、Path、PIL Image、bytes、OpenCV BGR/BGRA ndarray。
    若傳入 ndarray，預設遵循原 取圖陣列() 的 OpenCV 色彩順序。
    """
    from io import BytesIO
    from PIL import Image
    import numpy as np

    if isinstance(圖, Image.Image):
        return 圖.convert("RGB")
    if isinstance(圖, (str, Path)):
        路徑 = Path(圖)
        if not 路徑.is_file():
            raise FileNotFoundError(f"圖片檔案不存在：{路徑}")
        with Image.open(路徑) as im:
            return im.convert("RGB")
    if isinstance(圖, bytes):
        with Image.open(BytesIO(圖)) as im:
            return im.convert("RGB")
    if isinstance(圖, np.ndarray):
        import cv2
        if 圖.ndim == 2:
            return Image.fromarray(圖).convert("RGB")
        if 圖.ndim == 3 and 圖.shape[2] == 3:
            return Image.fromarray(cv2.cvtColor(圖, cv2.COLOR_BGR2RGB))
        if 圖.ndim == 3 and 圖.shape[2] == 4:
            return Image.fromarray(cv2.cvtColor(圖, cv2.COLOR_BGRA2RGB))
    raise TypeError("圖必須是圖片路徑、PIL Image、bytes 或 OpenCV ndarray。")


def load_paddle_ocr():
    """載入並快取 PaddleOCR；不傳入 PP-Structure 專用參數。"""
    global _PADDLE_OCR

    if _PADDLE_OCR is None:
        from paddleocr import PaddleOCR

        print("正在載入 PaddleOCR 模型，第一次執行可能需要下載模型……")
        _PADDLE_OCR = PaddleOCR(
            enable_mkldnn=False,
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )
        print("PaddleOCR 模型載入完成。")

    return _PADDLE_OCR


def load_opencc(使用臺灣詞彙=True):
    """依設定載入並快取 OpenCC 轉換器。"""
    設定 = "s2twp" if 使用臺灣詞彙 else "s2t"
    if 設定 not in _OPENCC:
        try:
            from opencc import OpenCC
        except ImportError as e:
            raise ImportError(
                "尚未安裝 OpenCC。請執行：\n"
                "py -m pip install opencc-python-reimplemented"
            ) from e
        _OPENCC[設定] = OpenCC(設定)
    return _OPENCC[設定]


def 轉為繁體(文字, 使用臺灣詞彙=True):
    """將中文轉為繁體；轉換失敗時保留原文。"""
    if 文字 is None:
        return ""

    文字 = str(文字)
    if not 文字:
        return 文字

    try:
        return load_opencc(使用臺灣詞彙).convert(文字)
    except Exception as e:
        print(f"繁體中文轉換失敗：{e}")
        return 文字


def 正規化OCR方框(方框):
    """把 rec_boxes 或 rec_polys 統一成 (x1, y1, x2, y2)。"""
    if 方框 is None:
        return None

    if hasattr(方框, "tolist"):
        方框 = 方框.tolist()

    try:
        值 = list(方框)
    except TypeError:
        return None

    try:
        if len(值) == 4 and all(
            not isinstance(項, (list, tuple)) and not hasattr(項, "tolist")
            for 項 in 值
        ):
            x1, y1, x2, y2 = map(float, 值)
        else:
            點 = []
            for 項 in 值:
                if hasattr(項, "tolist"):
                    項 = 項.tolist()
                if isinstance(項, (list, tuple)) and len(項) >= 2:
                    點.append((float(項[0]), float(項[1])))

            if not 點:
                return None

            x座標 = [點座標[0] for 點座標 in 點]
            y座標 = [點座標[1] for 點座標 in 點]
            x1, x2 = min(x座標), max(x座標)
            y1, y2 = min(y座標), max(y座標)
    except (TypeError, ValueError):
        return None

    x1, x2 = sorted((x1, x2))
    y1, y2 = sorted((y1, y2))
    return x1, y1, x2, y2


def 取Paddle方框清單(辨識結果):
    """優先取 rec_boxes，沒有時改取 rec_polys 或 dt_polys。"""
    for 欄位 in ("rec_boxes", "rec_polys", "dt_polys"):
        值 = 辨識結果.get(欄位)
        if 值 is None:
            continue
        try:
            if len(值):
                return list(值)
        except TypeError:
            continue
    return []


def 排序直排日文區塊(區塊清單):
    """依傳統直排順序排序：欄位右至左，同欄上至下。"""
    有方框 = []
    無方框 = []

    for 原順序, 原區塊 in enumerate(區塊清單):
        方框 = 正規化OCR方框(原區塊.get("方框"))
        if 方框 is None:
            無方框.append((原順序, 原區塊))
            continue

        x1, y1, x2, y2 = 方框
        區塊 = dict(原區塊)
        區塊["方框"] = 方框
        區塊["_中心x"] = (x1 + x2) / 2
        區塊["_寬"] = max(1.0, x2 - x1)
        區塊["_高"] = max(1.0, y2 - y1)
        區塊["_原順序"] = 原順序
        有方框.append(區塊)

    if not 有方框:
        return [區塊 for _, 區塊 in 無方框]

    直排寬度 = [
        區塊["_寬"]
        for 區塊 in 有方框
        if 區塊["_高"] >= 區塊["_寬"] * 0.8
    ]
    典型欄寬 = median(直排寬度 or [區塊["_寬"] for 區塊 in 有方框])
    欄位容差 = max(4.0, 典型欄寬 * 0.6)
    欄清單 = []

    for 區塊 in sorted(
        有方框,
        key=lambda 項: (-項["_中心x"], 項["方框"][1], 項["_原順序"]),
    ):
        x1, _y1, x2, _y2 = 區塊["方框"]

        # 橫向標題或頁眉獨立處理，避免被併進正文直欄。
        if 區塊["_寬"] > 區塊["_高"] * 1.5:
            欄清單.append(
                {
                    "區塊": [區塊],
                    "中心x": 區塊["_中心x"],
                    "左": x1,
                    "右": x2,
                    "典型寬": 區塊["_寬"],
                    "獨立": True,
                }
            )
            continue

        最佳欄 = None
        最佳距離 = float("inf")

        for 欄 in 欄清單:
            if 欄.get("獨立"):
                continue

            重疊 = max(0.0, min(x2, 欄["右"]) - max(x1, 欄["左"]))
            較窄寬 = max(1.0, min(區塊["_寬"], 欄["典型寬"]))
            重疊率 = 重疊 / 較窄寬
            距離 = abs(區塊["_中心x"] - 欄["中心x"])
            容差 = max(欄位容差, 較窄寬 * 0.75)

            if (重疊率 >= 0.35 or 距離 <= 容差) and 距離 < 最佳距離:
                最佳欄 = 欄
                最佳距離 = 距離

        if 最佳欄 is None:
            欄清單.append(
                {
                    "區塊": [區塊],
                    "中心x": 區塊["_中心x"],
                    "左": x1,
                    "右": x2,
                    "典型寬": 區塊["_寬"],
                    "獨立": False,
                }
            )
            continue

        最佳欄["區塊"].append(區塊)
        最佳欄["左"] = min(最佳欄["左"], x1)
        最佳欄["右"] = max(最佳欄["右"], x2)
        最佳欄["中心x"] = median([項["_中心x"] for 項 in 最佳欄["區塊"]])
        最佳欄["典型寬"] = median([項["_寬"] for 項 in 最佳欄["區塊"]])

    # 欄位由右至左。
    欄清單.sort(
        key=lambda 欄: (
            -欄["右"],
            min(項["方框"][1] for 項 in 欄["區塊"]),
        )
    )

    結果 = []
    for 欄 in 欄清單:
        # 同欄由上至下。
        欄內區塊 = sorted(
            欄["區塊"],
            key=lambda 項: (項["方框"][1], -項["_中心x"], 項["_原順序"]),
        )
        for 區塊 in 欄內區塊:
            結果.append(
                {鍵: 值 for 鍵, 值 in 區塊.items() if not 鍵.startswith("_")}
            )

    # 無座標資料無法可靠重排，保留原順序並放在最後。
    結果.extend(區塊 for _, 區塊 in sorted(無方框, key=lambda 項: 項[0]))
    return 結果


def _取Paddle結果字典(頁結果):
    """相容 PaddleOCR 結果物件的 json 屬性或 json() 方法。"""
    資料 = getattr(頁結果, "json", 頁結果)
    if callable(資料):
        資料 = 資料()
    if not isinstance(資料, dict):
        return None
    辨識結果 = 資料.get("res", 資料)
    return 辨識結果 if isinstance(辨識結果, dict) else None


def paddleocr(
    圖,
    最低信心值=0.0,
    保留換行=True,
    轉為繁體中文=True,
    使用臺灣詞彙=True,
    直排日文=False,
):
    """使用 PaddleOCR 辨識圖片；可重建右至左直排日文閱讀順序。"""
    if not 0.0 <= 最低信心值 <= 1.0:
        raise ValueError("最低信心值必須介於 0.0 與 1.0 之間。")

    ocr = load_paddle_ocr()
    import cv2
    import numpy as np
    圖陣列 = cv2.cvtColor(np.asarray(取圖(圖)), cv2.COLOR_RGB2BGR)
    結果 = ocr.predict(圖陣列)
    全部區塊 = []

    for 頁結果 in 結果:
        辨識結果 = _取Paddle結果字典(頁結果)
        if 辨識結果 is None:
            continue

        辨識文字 = 辨識結果.get("rec_texts", [])
        信心值 = 辨識結果.get("rec_scores", [])
        方框清單 = 取Paddle方框清單(辨識結果)
        頁區塊 = []

        for 索引, 原文字 in enumerate(辨識文字):
            文字 = str(原文字).strip()
            if not 文字:
                continue

            分數 = 1.0
            if 索引 < len(信心值):
                try:
                    分數 = float(信心值[索引])
                except (TypeError, ValueError):
                    分數 = 1.0
            if 分數 < 最低信心值:
                continue

            方框 = None
            if 索引 < len(方框清單):
                方框 = 正規化OCR方框(方框清單[索引])

            頁區塊.append({"文字": 文字, "分數": 分數, "方框": 方框})

        if 直排日文:
            頁區塊 = 排序直排日文區塊(頁區塊)
        全部區塊.extend(頁區塊)

    分隔符號 = "\n" if 保留換行 else ""
    文字 = 分隔符號.join(區塊["文字"] for 區塊 in 全部區塊)

    # OpenCC 是中文簡繁轉換器，日文模式不可套用。
    if 轉為繁體中文 and not 直排日文:
        文字 = 轉為繁體(文字, 使用臺灣詞彙=使用臺灣詞彙)
    return 文字


def ndlocr(圖, 保留換行=True):
    """使用 NDLOCR-Lite 辨識日文書籍；輸出保留原始日文字形。

    初次執行需預先下載模型；離線時須已具備模型快取。
    """
    import subprocess
    import sys
    import tempfile

    with tempfile.TemporaryDirectory(prefix="ndlocr_") as 暫存:
        目錄 = Path(暫存)
        圖檔 = 目錄 / "input.png"
        輸出 = 目錄 / "result"
        輸出.mkdir()
        取圖(圖).save(圖檔)
        命令 = [sys.executable, "-m", "ndlocr_lite", "--sourceimg", str(圖檔), "--output", str(輸出)]
        # 官方套件提供 ndlocr-lite 命令列；Windows 下可使用 Scripts 中的 exe。
        import shutil
        執行檔 = shutil.which("ndlocr-lite")
        if 執行檔:
            命令 = [執行檔, "--sourceimg", str(圖檔), "--output", str(輸出)]
        else:
            raise RuntimeError("找不到 ndlocr-lite。請先執行：py -m pip install ndlocr-lite，並確認 Scripts 已加入 PATH。")
        結果 = subprocess.run(命令, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
        if 結果.returncode:
            raise RuntimeError(f"NDLOCR-Lite 執行失敗：{結果.stderr or 結果.stdout}")
        文字檔 = sorted(輸出.rglob("*.txt"))
        if not 文字檔:
            raise RuntimeError("NDLOCR-Lite 未產生 TXT 結果；請檢查輸出格式及安裝版本。")
        文字 = "\n".join(檔.read_text(encoding="utf-8-sig") for 檔 in 文字檔).strip()
        return 文字 if 保留換行 else "".join(文字.splitlines())


def tesseract(
    圖,
    語言="繁中",
    保留換行=True,
    轉為繁體中文=True,
    使用臺灣詞彙=True,
    直排日文=False,
):
    """使用 Tesseract；日文直排模式使用 jpn_vert 與 PSM 5。"""
    import pytesseract
    image = 取圖(圖)

    if 直排日文:
        文字 = pytesseract.image_to_string(
            image,
            lang="jpn_vert",
            config="--psm 5",
        )
    else:
        文字 = pytesseract.image_to_string(image, lang={"繁中":"chi_tra", "簡中":"chi_sim", "日文":"jpn"}.get(語言, "chi_tra"))

    if 保留換行:
        行清單 = [行.strip() for 行 in 文字.splitlines() if 行.strip()]
        文字 = "\n".join(行清單)
    else:
        文字 = 文字.replace("\n", "").strip()

    if 轉為繁體中文 and not 直排日文:
        文字 = 轉為繁體(文字, 使用臺灣詞彙=使用臺灣詞彙)
    return 文字

@通知執行時間
def 取文(
    圖,
    語言="繁中",
    引擎="auto",
    最低信心值=0.0,
    保留換行=True,
    轉為繁體中文=True,
    使用臺灣詞彙=True,
    失敗時改用Tesseract=True,
    直排日文=False,
):
    """
    一、取圖內文。
    二、語言選項包含：繁中、簡中、日文、直式日文。
    """
    語言 = {"chi_tra":"繁中", "chi_sim":"簡中", "jpn":"日文", "vertical_japan":"直式日文"}.get(語言, 語言)
    if 語言 not in {"繁中", "簡中", "日文", "直式日文"}:
        raise ValueError(f"不支援的 OCR 語言：{語言}")
    直排日文 = 直排日文 or 語言 == "直式日文"
    if 語言 != "繁中":
        轉為繁體中文 = False
    # 尊重使用者指定的引擎；日文預設由 auto 選擇。
    if 引擎 == "auto":
        引擎 = "ndlocr" if 直排日文 else "tesseract" if 語言 == "日文" else "paddle"
    引擎 = 引擎.lower().strip()

    if 引擎 in {"ndlocr", "ndlocr-lite"}:
        if 語言 not in {"日文", "直式日文"} and not 直排日文:
            raise ValueError("NDLOCR-Lite 僅用於日文辨識。")
        return ndlocr(圖, 保留換行=保留換行)

    if 引擎 in {"paddle", "paddleocr"}:
        try:
            return paddleocr(
                圖,
                最低信心值=最低信心值,
                保留換行=保留換行,
                轉為繁體中文=轉為繁體中文,
                使用臺灣詞彙=使用臺灣詞彙,
                直排日文=直排日文,
            )
        except Exception as e:
            if not 失敗時改用Tesseract:
                raise
            print(f"PaddleOCR 辨識失敗：{e}")
            print("改用 Tesseract 辨識。")
            return tesseract(
                圖,
                語言=語言,
                保留換行=保留換行,
                轉為繁體中文=轉為繁體中文,
                使用臺灣詞彙=使用臺灣詞彙,
                直排日文=直排日文,
            )

    if 引擎 == "tesseract":
        return tesseract(
            圖,
            語言=語言,
            保留換行=保留換行,
            轉為繁體中文=轉為繁體中文,
            使用臺灣詞彙=使用臺灣詞彙,
            直排日文=直排日文,
        )

    raise ValueError(f"不支援的 OCR 引擎：{引擎}。可用引擎為 auto、ndlocr、paddle 或 tesseract。")


def 截圖辨字(
    引擎="paddle",
    最低信心值=0.0,
    保留換行=False,
    轉為繁體中文=True,
    使用臺灣詞彙=True,
    直排日文=False,
    語言="繁中",
):
    """監聽 Windows 剪貼簿截圖，OCR 後把文字複製回剪貼簿。"""
    import ctypes
    import threading
    import time

    import clipboard
    import win32api
    import win32clipboard
    import win32con
    import win32gui
    from PIL import Image, ImageGrab

    正在處理剪貼簿 = False

    def 儲存截圖():
        nonlocal 正在處理剪貼簿
        if 正在處理剪貼簿:
            return

        剪貼簿已開啟 = False
        有點陣圖 = False
        try:
            win32clipboard.OpenClipboard()
            剪貼簿已開啟 = True
            有點陣圖 = win32clipboard.IsClipboardFormatAvailable(win32con.CF_BITMAP)
        except Exception:
            return
        finally:
            if 剪貼簿已開啟:
                win32clipboard.CloseClipboard()

        if not 有點陣圖:
            return

        try:
            圖片 = ImageGrab.grabclipboard()
            if not isinstance(圖片, Image.Image):
                return

            正在處理剪貼簿 = True
            待識圖目錄.mkdir(parents=True, exist_ok=True)
            圖檔 = 待識圖目錄 / f"{time.time_ns()}.png"
            圖片.save(圖檔, "PNG")
            print(f"辨識圖片：{圖檔}")

            文字 = 取文(
                圖檔,
                語言="直式日文" if 直排日文 else 語言,
                引擎=引擎,
                最低信心值=最低信心值,
                保留換行=保留換行,
                轉為繁體中文=轉為繁體中文,
                使用臺灣詞彙=使用臺灣詞彙,
                失敗時改用Tesseract=True,
                直排日文=直排日文,
            )
            clipboard.copy(文字)
            print("-" * 60)
            print(文字)
            print("-" * 60)
            print("辨識結果已複製至剪貼簿。")
        except Exception as e:
            print(f"截圖辨字失敗：{e}")
        finally:
            正在處理剪貼簿 = False

    def 監聽截圖(hwnd, msg, wparam, lparam):
        del hwnd, wparam, lparam
        if msg == 0x031D:  # WM_CLIPBOARDUPDATE
            儲存截圖()
        return 0

    def runner():
        wc = win32gui.WNDCLASS()
        wc.lpfnWndProc = 監聽截圖
        wc.lpszClassName = "監聽截圖"
        wc.hInstance = win32api.GetModuleHandle(None)
        try:
            class_atom = win32gui.RegisterClass(wc)
        except Exception:
            class_atom = wc.lpszClassName

        hwnd = win32gui.CreateWindow(
            class_atom,       # lpClassName
            "監聽截圖",        # lpWindowName
            0,                # dwStyle
            0,                # x
            0,                # y
            0,                # nWidth
            0,                # nHeight
            0,                # hWndParent
            0,                # hMenu
            wc.hInstance,     # hInstance
            None,             # lpParam
        )
        ctypes.windll.user32.AddClipboardFormatListener(hwnd)
        win32gui.PumpMessages()

    if 引擎.lower() in {"paddle", "paddleocr"} or (引擎.lower() == "auto" and 語言 in {"繁中", "簡中"} and not 直排日文):
        try:
            load_paddle_ocr()
        except Exception as e:
            print(f"PaddleOCR 載入失敗：{e}")
            print("後續辨識將嘗試使用 Tesseract。")

    if 轉為繁體中文 and 語言 == "繁中" and not 直排日文:
        try:
            load_opencc(使用臺灣詞彙)
            print("已啟用 OpenCC 繁體中文轉換。")
        except Exception as e:
            print(f"OpenCC 載入失敗：{e}")
            print("OCR 將保留原始辨識結果。")

    執行緒 = threading.Thread(target=runner, daemon=True)
    執行緒.start()

    print(f"啟動截圖辨字，OCR 引擎：{引擎}")
    if 直排日文:
        print("已啟用日文直排模式：右至左、上至下；不執行 OpenCC。")
    elif 轉為繁體中文:
        print("辨識結果將轉為繁體中文。")
    else:
        print("辨識結果將保留原始字形。")

    print("按 Win + Shift + S 後，以滑鼠選取螢幕截圖範圍。")
    print("辨識結果將儲存至系統剪貼簿。")

    while 執行緒.is_alive():
        執行緒.join(0.25)


def 取圖內表(圖檔, 服務金鑰=None):
    """使用 Gemini 解析圖片表格並回傳 OrgMode 表格。"""
    import PIL.Image
    from google import genai

    try:
        from fhopecc import 金鑰

        服務金鑰 = 金鑰.__gemini_api_key__
    except Exception:
        if not 服務金鑰:
            raise ValueError("請提供服務金鑰！")

    client = genai.Client(api_key=服務金鑰)
    image = PIL.Image.open(圖檔)
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=[
            (
                "請精確解析圖中表格並轉換為 OrgMode 表格格式，"
                "同時確保每列數據對齊。如有合併儲存格，請盡量還原其邏輯結構。"
            ),
            image,
        ],
    )
    return response.text



# 視覺模型按需載入，避免一般 OCR 啟動時佔用額外記憶體。
from functools import lru_cache


@lru_cache(maxsize=1)
def _load_florence():
    """載入 Florence-2-base-ft 物件偵測模型；第一次需下載模型。"""
    import torch
    from transformers import AutoProcessor, Florence2ForConditionalGeneration

    # model_id = "microsoft/Florence-2-base-ft"
    model_id = "florence-community/Florence-2-base-ft"
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32
    processor = AutoProcessor.from_pretrained(model_id)
    model = Florence2ForConditionalGeneration.from_pretrained(
        model_id, torch_dtype=dtype
    ).to(device).eval()
    return processor, model, device, dtype


def 取物(圖):
    """使用 Florence-2 偵測物品；回傳物品框、相對位置及各類偵測數量。"""
    from collections import Counter
    import torch

    image = 取圖(圖)
    processor, model, device, dtype = _load_florence()
    task = "<OD>"
    inputs = processor(text=task, images=image, return_tensors="pt")
    inputs = {
        key: value.to(device=device, dtype=dtype) if value.is_floating_point()
        else value.to(device)
        for key, value in inputs.items()
    }
    with torch.inference_mode():
        generated = model.generate(**inputs, max_new_tokens=1024, num_beams=3)
    output = processor.batch_decode(generated, skip_special_tokens=False)[0]
    parsed = processor.post_process_generation(output, task=task, image_size=image.size)
    detected = parsed.get(task, {})
    width, height = image.size
    objects = []
    for label, box in zip(detected.get("labels", []), detected.get("bboxes", [])):
        x1, y1, x2, y2 = [float(v) for v in box]
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        horizontal = "左" if cx < width / 3 else "右" if cx > width * 2 / 3 else "中"
        vertical = "上" if cy < height / 3 else "下" if cy > height * 2 / 3 else "中"
        position = "中央" if horizontal == vertical == "中" else (
            vertical + "方" if horizontal == "中" else
            horizontal + "側" if vertical == "中" else horizontal + vertical
        )
        objects.append({"名稱": str(label), "位置": [x1, y1, x2, y2], "相對位置": position})
    return {
        "圖片尺寸": [width, height],
        "物品": objects,
        "數量": dict(Counter(item["名稱"] for item in objects)),
    }


def 取事(圖, 模型="gemma3:4b"):
    """以 Ollama 視覺模型產生臺灣繁體中文客觀場景描述。"""
    from io import BytesIO
    import ollama

    image = 取圖(圖)
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    response = ollama.chat(
        model=模型,
        messages=[{
            "role": "user",
            "content": (
                "請用臺灣繁體中文客觀描述圖片：主要場景、可見物品、人物活動、"
                "物品相對位置，以及肉眼可見的破損或異常。"
                "不可猜測地點、日期、人物身分或圖片外的資訊；"
                "不可單憑圖片認定工程不合格。無法確定時請明確說明。"
            ),
            "images": [buffer.getvalue()],
        }],
        options={"temperature": 0.1},
    )
    message = response["message"] if isinstance(response, dict) else response.message
    text = message["content"] if isinstance(message, dict) else message.content
    return (text or "").strip()


def main():
    """命令列進入點。"""
    import argparse

    parser = argparse.ArgumentParser(description="圖片及 Windows 截圖 OCR 工具")
    parser.add_argument("--setup", action="store_true", help="設定環境並建立桌面捷徑")
    parser.add_argument(
        "--install_lang",
        action="store_true",
        help="安裝 Tesseract 日文與日文直排語言資料",
    )
    parser.add_argument("--OCR", action="store_true", help="啟動截圖辨字")
    parser.add_argument(
        "--engine",
        choices=["auto", "ndlocr", "paddle", "tesseract"],
        default="auto",
        help="OCR 引擎；auto 對直式日文使用 NDLOCR-Lite，其餘依語言選擇",
    )
    parser.add_argument(
        "--min_score",
        type=float,
        default=0.0,
        help="PaddleOCR 最低信心值，範圍 0.0 至 1.0",
    )
    parser.add_argument(
        "--keep_newline",
        action="store_true",
        help="保留 OCR 文字區塊換行",
    )
    parser.add_argument(
        "--no_traditional",
        action="store_true",
        help="不要使用 OpenCC，保留 OCR 原始字形",
    )
    parser.add_argument(
        "--no_taiwan_phrases",
        action="store_true",
        help="只進行簡體轉繁體，不轉換臺灣慣用詞彙",
    )
    parser.add_argument("--image", help="直接辨識指定圖片")
    parser.add_argument("--task", choices=["取物", "取事", "取文"], default="取文", help="圖片任務，預設沿用原 OCR")
    parser.add_argument("--language", choices=["繁中", "簡中", "日文", "直式日文"], default="繁中")
    parser.add_argument("--vision_model", default="gemma3:4b", help="辨事使用的 Ollama 模型")
    parser.add_argument(
        "--vertical_japanese",
        action="store_true",
        help="以右至左、同欄上至下的順序辨識直排日文",
    )

    args = parser.parse_args()
    轉繁體 = not args.no_traditional
    使用臺灣詞彙 = not args.no_taiwan_phrases

    # 日文直排不可套用 OpenCC。
    if args.vertical_japanese:
        轉繁體 = False

    if args.setup:
        設定環境()
    elif args.install_lang:
        安裝語言資料()
    elif args.image:
        if args.task == "取物":
            import json
            print(json.dumps(取物(args.image), ensure_ascii=False, indent=2))
        elif args.task == "取事":
            print(取事(args.image, 模型=args.vision_model))
        else:
            print(取文(
                args.image, 語言="直式日文" if args.vertical_japanese else args.language,
                引擎=args.engine, 最低信心值=args.min_score,
                保留換行=args.keep_newline, 轉為繁體中文=轉繁體,
                使用臺灣詞彙=使用臺灣詞彙,
            ))
    elif args.OCR:
        截圖辨字(
            引擎=args.engine,
            最低信心值=args.min_score,
            保留換行=args.keep_newline,
            轉為繁體中文=轉繁體,
            使用臺灣詞彙=使用臺灣詞彙,
            直排日文=args.vertical_japanese or args.language == "直式日文",
            語言=args.language,
        )
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
