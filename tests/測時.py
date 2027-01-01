import unittest

class Test(unittest.TestCase):

    def test(self):
        from zhongwen.時 import 取時間, 一分鐘, 擇日, 取期間
        from zhongwen.時 import 取日期, 今日, 取小寫民國日期
        from zhongwen.時 import 取正式民國日期
        from zhongwen.時 import 取民國期間
        from zhongwen.時 import 取相對日期
        from zhongwen.時 import 取干支紀年
        from zhongwen.時 import 取本週五
        from pandas import Timestamp, Timedelta
        from datetime import datetime, date
        from zhongwen.時 import 上月, 上年度
        from pandas import Period
        import pandas as pd
        y = 取相對日期('8891')
        print(y)
        self.assertFalse(True)
        y = 取干支紀年('68.7.29')
        p = 取期間('115.8')
        print(p)
        t = '全家代付品寄送二手書至讀冊費用45元'
        d = 取相對日期(t)
        print(d)
        t = '周四全家代付品寄送二手書至讀冊費用45元'
        d = 取相對日期(t)
        print(d)
        # 測取日期包含位置選項
        m = '115.6.19至佛堂獻端午晚香，回程開車經小路撞到狗，回到美崙提款洗車，分錄為借記行400元，貸記現金400元'
        self.assertEqual(取日期(m, 包含位置=True), (Timestamp(2026,6,19), 0, 8))

        # 測取相對日期係先取日期
        m = '115.6.19至佛堂獻端午晚香，回程開車經小路撞到狗，回到美崙提款洗車，分錄為借記行400元，貸記現金400元'
        self.assertEqual(取相對日期(m, 傳回日期起迄位置=True), (Timestamp(2026,6,19), (0, 8)))

        # 取相對日期
        # self.assertEqual(取相對日期('美崙牛排500元', True), 今日)
        # self.assertEqual(取相對日期('5.19'), 取日期('20260519'))
        # self.assertEqual(取相對日期('昨'), 取日期('20260619'))
        # self.assertEqual(取相對日期('我昨'), 取日期('20260619'))
        # self.assertEqual(取相對日期('我昨', True)[0], 取日期('20260619'))
        # self.assertEqual(取相對日期('昨', True), 取日期('20260619'))
        self.assertFalse(True)

        self.assertEqual(取期間(取日期('20190331')), 取日期('20190331'))
        self.assertEqual(取期間('112'), Period('2023', 'Y-DEC'))
        self.assertEqual(取期間('2024'), Period('2024', 'Y-DEC'))
        self.assertEqual(取期間('11310'), Period('202410', 'M'))
        self.assertEqual(取期間('11503'), Period('202603', 'M'))
        self.assertEqual(取期間('113/10'), Period('202410', 'M'))
        self.assertEqual(取期間('113/1'), Period('202401', 'M'))
        self.assertEqual(取期間('2024-10'), Period('202410', 'M'))
        self.assertEqual(取期間('202411'), Period('202411', 'M'))
        self.assertEqual(取期間('2020-01'), Period('202001', 'M'))
        self.assertEqual(取期間('2024Q2'), Period('2024Q2', 'Q-DEC'))
        self.assertEqual(取期間('2024Q2'), Period('2024Q2', 'Q-DEC'))
        self.assertEqual(取期間('99年年度'), Period('2010', 'Y-DEC'))
        self.assertEqual(取期間('112年'), Period('2023', 'Y-DEC'))
        self.assertEqual(取期間('112年年度'), Period('2023', 'Y-DEC'))
        self.assertEqual(取期間('112年第3季'), Period('2023Q3', 'Q-DEC'))
        self.assertEqual(取期間('112年上半年'), Period('2023-1', '6M'))
        self.assertEqual(取期間('112年\r\n上半年'), Period('2023-1', '6M'))
        self.assertEqual(取期間('112年前半年度'), Period('2023-1', '6M'))
        self.assertEqual(取期間('112年後半年度'), Period('2023-7', '6M'))

        self.assertEqual(取民國期間('112年'), '112年度')
        self.assertEqual(取民國期間('2024Q3'), '113年第3季')
        self.assertEqual(取民國期間('112年上半年'), '112年前半年度')

        self.assertIsInstance(上月, Period)
        self.assertIsInstance(上年度, Period)

        from zhongwen.時 import 取季別年數季數, 取日期
        self.assertEqual(取季別年數季數(取日期('20231101')), (2023, 4))
        self.assertEqual(取季別年數季數('2023Q2'), (2023, 2))

        from zhongwen.時 import 全年期別分割, 取期間
        from pandas import period_range
        import pandas as pd
        ps, rps = 全年期別分割(pd.Period('2024-06', freq='6M'))
        print(ps)
        print(rps)
        # print(period_range('2024Q1', periods=3, freq='Q'))

        from zhongwen.時 import 去年同期, 取期間
        p = 取期間('2024Q3')
        self.assertEqual(去年同期(p), 取期間('2023Q3'))
        p = pd.Period('2024-06', freq='6M')
        self.assertEqual(去年同期(p), pd.Period('2023-06', freq='6M'))

        from zhongwen.時 import 自起始年底按年列舉至本年底
        from zhongwen.時 import 取日期
        ds = 自起始年底按年列舉至本年底(111)
        ys = pd.date_range(取日期('1111231'), 取日期('1131231'), freq='YE')
        # self.assertEqual(ds
                        # ,list(pd.date_range(取日期('1111231'), 取日期('1131231'), freq='YE')))

        from zhongwen.時 import 取民國年月
        self.assertEqual(取民國年月('11311'), '11311')

        f = 取本週五()
        # 今加班截止時間 = 取時間('14:23') + (60*3-32)* 一分鐘 
        self.assertEqual(取時間('14:38'), Timestamp('14:38'))
        self.assertEqual(取日期('1121231'), Timestamp('2023-12-31'))
        self.assertEqual(取日期('2022/6/3 上午 12:00:00'), Timestamp(2022,6,3) )
        self.assertEqual(取日期('2020.01.05'), Timestamp(2020,1,5))
        self.assertEqual(取日期('20200105'), Timestamp(2020,1,5))
        self.assertEqual(取日期('111/07/01 02:22:34'), Timestamp(2022,7,1))
        self.assertEqual(取日期('110/12/27'), Timestamp(2021,12,27))
        self.assertEqual(取日期('088/02/01'), Timestamp(1999,2,1))
        self.assertEqual(取日期('110.11.10'), Timestamp(2021,11,10))
        self.assertEqual(取日期('111.9.23'), Timestamp(2022,9,23))
        self.assertEqual(取日期('0920526'), Timestamp(2003,5,26))


        now = Timestamp.now()
        # self.assertEqual(取日期('12.24'), Timestamp(now.year,12,24))
        self.assertEqual(取日期(datetime(2022,2,1,23,11)), Timestamp(2022,2,1))
        self.assertEqual(取日期('1110527'), Timestamp(2022,5,27))

        self.assertEqual(取日期('1110213.000000'), Timestamp(2022,2,13))
        self.assertEqual(取日期(1110213), Timestamp(2022,2,13))
        self.assertEqual(取日期(1110213.0), Timestamp(2022,2,13))
        self.assertEqual(取日期(date(2022,7,29)), Timestamp(2022,7,29))

        self.assertEqual(今日, Timestamp.today().normalize())
        self.assertEqual(取小寫民國日期('115年1月24日'), '一月二十四日')
        self.assertEqual(取正式民國日期('115年2月4日', 含星期=True), '115年2月4日(三)')

if __name__ == '__main__':
    import logging
    logging.basicConfig(level=logging.INFO)
    logging.getLogger('googleclient').setLevel(logging.CRITICAL)
    logging.getLogger('matplotlib').setLevel(logging.CRITICAL)
    logging.getLogger('faker').setLevel(logging.CRITICAL)
    unittest.main()
