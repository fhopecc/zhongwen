from unittest.mock import patch
import unittest

class Test(unittest.TestCase):
    '依方法名稱字母順序測試'
    def test(self):
        from zhongwen.碼農 import 詢問, 取蟒骨架, 取蟒函數源碼, 諮詢
        from zhongwen.碼農 import 草擬函數
        from pathlib import Path
        # 訊息 = [{'role':'user',
                 # 'content':'寫出「你好」函數，會印出你好！'}]
        # t = 詢問(訊息)
        # r = '''把函數之參數 json 字典轉成條列格式多行文字，條列序數為一、{key}：{value}'''
        # t = 草擬函數('展開字典', r)
        # print(t)
        # print(t['code'])
        s = 取蟒函數源碼(Path(__file__).parent.parent / 'zhongwen' / '碼農.py', '取蟒骨架')
        print(諮詢(s))

if __name__ == '__main__':
    import logging
    logging.basicConfig(level=logging.INFO)
    logging.getLogger('googleclient').setLevel(logging.CRITICAL)
    logging.getLogger('matplotlib').setLevel(logging.CRITICAL)
    logging.getLogger('faker').setLevel(logging.CRITICAL)
    unittest.main()
