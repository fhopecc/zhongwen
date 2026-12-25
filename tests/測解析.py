import importlib.util
from pathlib import Path
from unittest.mock import Mock

def test_不同擁有者隔離與快取():
    import zhongwen.解析 as mod
    def sheet(name):
        s = Mock()
        s.worksheet.return_value.get_all_records.side_effect = [
            [{'順序': 1, '科目': name, '關鍵字': '早餐', '啟用': 'TRUE'}],
            [{'順序': 1, '科目': '現金', '關鍵字': '現金', '啟用': 'TRUE'}],
        ]
        return s
    a, b = sheet('食'), sheet('育')
    assert mod.取解析器('甲', a).取借項('早餐') == '食'
    assert mod.取解析器('乙', b).取借項('早餐') == '育'
    assert mod.取解析器('甲', a).取借項('未知') == '食'
    assert a.worksheet.call_count == 2
    mod.重載('甲')
    assert mod.取解析器('乙', b).取借項('早餐') == '育'

def test_帳簿對應管理者及非管理者():
    mod = 載入('帳簿管理')
    c = Mock()
    c.open_by_key.return_value.worksheet.return_value.get_all_records.return_value = [
        {'擁有者': '嘉品', 'Spreadsheet ID': 'other-sheet-id', '啟用': 'TRUE'}]
    assert mod.取帳簿ID('稜剛', c) == mod.管理帳簿ID()
    assert mod.取帳簿ID('嘉品', c) == 'other-sheet-id'
    assert mod.取帳簿ID('嘉品', c) == 'other-sheet-id'
    assert c.open_by_key.call_count == 1
