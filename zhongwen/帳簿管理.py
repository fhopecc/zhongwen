"""稜剛帳簿中的「帳簿管理」工作表：擁有者、Spreadsheet ID、啟用。"""
import os
from threading import RLock

_鎖 = RLock()
_對應 = {}

def 管理帳簿ID():
    try:
        return os.getenv('ACCOUNT_ADMIN_SHEET_ID')
    except:
        raise SystemError('未設定 ACCOUNT_ADMIN_SHEET_ID 環境變數')

def 取帳簿ID(擁有者, client):
    if 擁有者 == '稜剛':
        return 管理帳簿ID()
    with _鎖:
        if 擁有者 not in _對應:
            rows = client.open_by_key(管理帳簿ID()).worksheet('帳簿管理').get_all_records()
            matches = [r for r in rows if str(r.get('擁有者', '')).strip() == 擁有者
                       and str(r.get('啟用', 'TRUE')).strip().lower() not in ('false', '0', '否', 'no')]
            if len(matches) != 1:
                raise ValueError(f'擁有者「{擁有者}」在帳簿管理表須有一筆啟用紀錄，實際{len(matches)}筆')
            id_ = str(matches[0].get('Spreadsheet ID', '')).strip()
            if not id_:
                raise ValueError(f'擁有者「{擁有者}」缺少 Spreadsheet ID')
            _對應[擁有者] = id_
        return _對應[擁有者]

def 重載帳簿對應():
    with _鎖:
        _對應.clear()
