import unittest
from zhongwen.帳 import 交易, 股票交易

class Test股票交易(unittest.TestCase):
    def test_買入(self):
        t = 股票交易('115.6.19', '買入', '台積電', 1000, '股票', 100000, '借券', -100000)
        self.assertIsInstance(t, 交易)
        self.assertEqual(t.股票, '台積電')
        self.assertEqual(t.股數, 1000)
    def test_股票股利無金額分錄(self):
        t = 股票交易('115.6.20', '股票股利', '台積電', 100)
        self.assertEqual(t.紀錄清單, [])
        self.assertIn('無金額分錄', str(t))
        self.assertIn('100', t.多行表達)
    def test_股票分割無金額分錄(self):
        t = 股票交易('115.6.21', '一拆二', '台積電', 1000)
        self.assertEqual(t.股數, 1000)
        self.assertEqual(t.紀錄清單, [])
    def test_處分利益(self):
        t = 股票交易('115.6.22', '賣出', '台積電', -100, '借券', 11000, '股票', -10000, '股票處分利益', -1000)
        self.assertEqual(sum(r.金額 for r in t.紀錄清單), 0)
    def test_處分損失(self):
        t = 股票交易('115.6.22', '賣出', '台積電', -100, '借券', 9000, '股票處分損失', 1000, '股票', -10000)
        self.assertEqual(t.股數, -100)
    def test_現金股利(self):
        t = 股票交易('115.6.22', '配息', '台積電', 0, '借券', 100, '股利', -100)
        self.assertEqual(t.股數, 0)
    def test_科目類別(self):
        self.assertEqual(股票交易.取科目類別('股票'), '資產')
        for k in 股票交易.收支科目:
            self.assertEqual(股票交易.取科目類別(k), '收支')
    def test_非法科目(self):
        with self.assertRaises(ValueError):
            股票交易('115.6.19', '買入', '台積電', 100, '股票', 1000, '現金', -1000)
    def test_不平衡(self):
        for amount in (-900, -1100):
            with self.subTest(amount=amount), self.assertRaises(ValueError):
                股票交易('115.6.19', '買入', '台積電', 100, '股票', 1000, '借券', amount)
    def test_無分錄也無股數變化(self):
        with self.assertRaises(ValueError):
            股票交易('115.6.19', '無異動', '台積電', 0)

if __name__ == '__main__':
    unittest.main()
