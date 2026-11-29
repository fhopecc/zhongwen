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
    import winshell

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


def 取圖陣列(圖):
    """把路徑、PIL Image、bytes 或 ndarray 轉成 OpenCV BGR ndarray。"""
    import io

    import cv2
    import numpy as np
    from PIL import Image

    if isinstance(圖, np.ndarray):
        return 圖

    圖片 = None

    if isinstance(圖, (str, Path)):
        圖檔 = Path(圖)
        if not 圖檔.exists():
            raise FileNotFoundError(f"圖片檔案不存在：{圖檔}")
        try:
            圖片 = Image.open(圖檔).convert("RGB")
        except Exception as e:
            raise ValueError(
                f"無法讀取圖片檔案「{圖檔}」，請檢查檔案是否損壞或格式是否受支援。錯誤：{e}"
            ) from e

    elif isinstance(圖, Image.Image):
        圖片 = 圖.convert("RGB")

    elif isinstance(圖, bytes):
        try:
            圖片 = Image.open(io.BytesIO(圖)).convert("RGB")
        except Exception as e:
            raise ValueError(
                f"無法從二進位資料讀取圖片，請檢查資料是否為有效圖片格式。錯誤：{e}"
            ) from e

    else:
        raise ValueError(
            "不支援的圖片輸入類型。請提供檔案路徑、PIL.Image、bytes 或 NumPy ndarray。"
        )

    圖陣列 = np.array(圖片)
    if 圖陣列.ndim == 3 and 圖陣列.shape[2] == 3:
        圖陣列 = cv2.cvtColor(圖陣列, cv2.COLOR_RGB2BGR)
    return 圖陣列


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
    結果 = ocr.predict(取圖陣列(圖))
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


def tesseract(
    圖,
    保留換行=True,
    轉為繁體中文=True,
    使用臺灣詞彙=True,
    直排日文=False,
):
    """使用 Tesseract；日文直排模式使用 jpn_vert 與 PSM 5。"""
    import io

    import numpy as np
    import pytesseract
    from PIL import Image

    if isinstance(圖, (str, Path)):
        image = Image.open(圖)
    elif isinstance(圖, bytes):
        image = Image.open(io.BytesIO(圖))
    elif isinstance(圖, Image.Image):
        image = 圖
    elif isinstance(圖, np.ndarray):
        import cv2

        圖陣列 = 圖
        if 圖陣列.ndim == 3:
            圖陣列 = cv2.cvtColor(圖陣列, cv2.COLOR_BGR2RGB)
        image = Image.fromarray(圖陣列)
    else:
        raise ValueError(
            "不支援的圖片輸入類型。請提供檔案路徑、PIL.Image、bytes 或 ndarray。"
        )

    if 直排日文:
        文字 = pytesseract.image_to_string(
            image,
            lang="jpn_vert",
            config="--psm 5",
        )
    else:
        文字 = pytesseract.image_to_string(image, lang="chi_tra")

    if 保留換行:
        行清單 = [行.strip() for 行 in 文字.splitlines() if 行.strip()]
        文字 = "\n".join(行清單)
    else:
        文字 = 文字.replace("\n", "").strip()

    if 轉為繁體中文 and not 直排日文:
        文字 = 轉為繁體(文字, 使用臺灣詞彙=使用臺灣詞彙)
    return 文字

@通知執行時間
def 取圖內文(
    圖,
    引擎="paddle",
    最低信心值=0.0,
    保留換行=True,
    轉為繁體中文=True,
    使用臺灣詞彙=True,
    失敗時改用Tesseract=True,
    直排日文=False,
):
    """取得圖片文字；PaddleOCR 失敗時可改用 Tesseract。"""
    引擎 = 引擎.lower().strip()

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
                保留換行=保留換行,
                轉為繁體中文=轉為繁體中文,
                使用臺灣詞彙=使用臺灣詞彙,
                直排日文=直排日文,
            )

    if 引擎 == "tesseract":
        return tesseract(
            圖,
            保留換行=保留換行,
            轉為繁體中文=轉為繁體中文,
            使用臺灣詞彙=使用臺灣詞彙,
            直排日文=直排日文,
        )

    raise ValueError(f"不支援的 OCR 引擎：{引擎}。可用引擎為 paddle 或 tesseract。")


def 截圖辨字(
    引擎="paddle",
    最低信心值=0.0,
    保留換行=False,
    轉為繁體中文=True,
    使用臺灣詞彙=True,
    直排日文=False,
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

            文字 = 取圖內文(
                圖檔,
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
            class_atom,
            "監聽截圖",
            0,
            0,
            0,
            0,
            0,
            0,
            wc.hInstance,
            None,
        )
        ctypes.windll.user32.AddClipboardFormatListener(hwnd)
        win32gui.PumpMessages()

    if 引擎.lower() in {"paddle", "paddleocr"}:
        try:
            load_paddle_ocr()
        except Exception as e:
            print(f"PaddleOCR 載入失敗：{e}")
            print("後續辨識將嘗試使用 Tesseract。")

    if 轉為繁體中文 and not 直排日文:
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
        choices=["paddle", "tesseract"],
        default="paddle",
        help="OCR 引擎，預設為 paddle",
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
        文字 = 取圖內文(
            args.image,
            引擎=args.engine,
            最低信心值=args.min_score,
            保留換行=args.keep_newline,
            轉為繁體中文=轉繁體,
            使用臺灣詞彙=使用臺灣詞彙,
            直排日文=args.vertical_japanese,
        )
        print(文字)
    elif args.OCR:
        截圖辨字(
            引擎=args.engine,
            最低信心值=args.min_score,
            保留換行=args.keep_newline,
            轉為繁體中文=轉繁體,
            使用臺灣詞彙=使用臺灣詞彙,
            直排日文=args.vertical_japanese,
        )
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
