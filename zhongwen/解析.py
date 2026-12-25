"""各擁有者獨立借貸規則；第一次讀 Sheets，之後使用記憶體 Regex。"""
import re
from threading import RLock

_鎖 = RLock()
_快取 = {}

class 科目解析器:
    def __init__(self, 借項資料, 貸項資料):
        self.借項 = self.編譯(借項資料)
        self.貸項 = self.編譯(貸項資料)

    @staticmethod
    def 編譯(資料):
        rules = []
        for index, row in enumerate(資料):
            if str(row.get('啟用', 'TRUE')).strip().lower() in ('false', '0', '否', 'no'):
                continue
            name = str(row.get('科目', '')).strip()
            word = str(row.get('關鍵字', '')).strip()
            if not name or not word:
                raise ValueError(f'關鍵字表第{index+2}列資料不完整')
            try:
                order = int(row.get('順序') or index+1)
                pat = re.compile('(' + word + ')', re.IGNORECASE)
            except (ValueError, re.error) as e:
                raise ValueError(f'關鍵字表第{index+2}列無效：{e}') from e
            rules.append((order, index, pat, name))
        if not rules:
            raise ValueError('關鍵字表沒有啟用規則')
        rules.sort(key=lambda r: (r[0], r[1]))
        return [(pat, name) for _, _, pat, name in rules]

    def 取借項(self, 文字):
        return next((name for pat, name in self.借項 if pat.search(文字)), '食')

    def 取貸項(self, 文字):
        return next((name for pat, name in self.貸項 if pat.search(文字)), '現金')

def 取解析器(擁有者, spreadsheet):
    with _鎖:
        if 擁有者 not in _快取:
            借 = spreadsheet.worksheet('借項關鍵字').get_all_records()
            貸 = spreadsheet.worksheet('貸項關鍵字').get_all_records()
            _快取[擁有者] = 科目解析器(借, 貸)
        return _快取[擁有者]

def 重載(擁有者):
    with _鎖:
        _快取.pop(擁有者, None)

def 轉換舊檔(檔案):
    """只轉換資料，並不寫入 Sheets；保留原始順序。"""
    from pathlib import Path
    rows = [['順序', '科目', '關鍵字', '啟用']]
    for line in Path(檔案).read_text(encoding='utf-8').splitlines():
        parts = line.strip().split()
        if not parts:
            raise ValueError('原始檔含空行')
        if len(parts) < 2:
            raise ValueError(f'缺少關鍵字：{line}')
        for word in parts[1:]:
            rows.append([len(rows), parts[0], word, 'TRUE'])
    return rows

def 匯入舊關鍵字(擁有者, 借貸="借", 覆寫=False):
    """將舊版關鍵字檔匯入指定擁有者的 Google Sheets。"""
    import os
    import json
    import base64
    import gspread

    from pathlib import Path
    from google.oauth2.service_account import Credentials
    from .帳簿管理 import 取帳簿ID

    if 借貸 not in ("借", "貸"):
        raise ValueError("借貸只能是「借」或「貸」")

    # 1. 讀取舊版關鍵字
    檔案 = (
        Path(__file__).parent
        / "resource"
        / f"{借貸}項關鍵字"
    )

    資料 = 轉換舊檔(檔案)

    # 2. Google Sheets 認證
    憑證 = json.loads(
        base64.b64decode(
            os.environ["SERVICE_ACCOUNT_KEY_B64"]
        )
    )

    scope = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]

    creds = Credentials.from_service_account_info(
        憑證, scopes=scope
    )

    client = gspread.authorize(creds)

    # 3. 取得擁有者的帳簿
    帳簿ID = 取帳簿ID(擁有者, client)
    sh = client.open_by_key(帳簿ID)

    # 4. 取得或建立工作表
    名稱 = f"{借貸}項關鍵字"

    try:
        wks = sh.worksheet(名稱)

        if not 覆寫:
            raise ValueError(
                f"{擁有者}的「{名稱}」已存在，"
                "為避免覆蓋，停止匯入。"
            )

        wks.clear()

    except gspread.WorksheetNotFound:
        wks = sh.add_worksheet(
            title=名稱,
            rows=max(len(資料) + 10, 100),
            cols=4
        )

    # 5. 寫入關鍵字
    wks.update(
        range_name=f"A1:D{len(資料)}",
        values=資料
    )

    # 6. 清除指定擁有者的解析快取
    重載(擁有者)

    return f"{擁有者}的「{名稱}」匯入完成，共{len(資料)-1}筆關鍵字。"
