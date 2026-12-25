from lark import Lark, Transformer, Tree
from datetime import datetime, timedelta
from diskcache import Cache
from pathlib import Path
from dataclasses import dataclass
from zhongwen.快取 import 快取至記憶體
from typing import Self
import logging
cache = Cache(Path.home() / 'cache')
logger = logging.getLogger(Path(__file__).stem)

def 取交易日(日期):
    '將日期以日記帳交易語言表達，即115.4.4'
    from zhongwen.時 import 取民國日期
    return f'{取民國日期(日期, 格式="%Y.%M.%D")}'

@dataclass
class 紀錄:
    '''
    一、紀錄由科目及金額組成，金額正數為借項、負數為貸項。
    二、預設表達如次：「借食400元」及「貸現金400元」。
    '''
    科目: str
    金額: int

    def __str__(self):
        借貸 = '借' if (金額:=self.金額) > 0 else '貸'
        return f"{借貸}{self.科目}{abs(金額)}元"

    def __repr__(self):
        return self.__str__() # 除錯模式亦套用相同表達

class 交易:
    '''
    一、交易欄位：日期、交易事項、紀錄清單。
    二、檢核交易之紀錄清單是否平衡，即金額加總應為零。
    三、紀錄清單為科目一、金額一、科目二、金額二等，金額正為借方，負表貸方。
    四、預設表達如次：
        115.6.19至佛堂獻端午晚香，回程開車經小路撞到狗，回到美崙提款洗車，分錄為借記行400元，貸記現金400元
    '''
    @staticmethod
    def 取紀錄清單(紀錄清單):
        return [紀錄(科目, 金額) for 科目, 金額 in zip(紀錄清單[0::2], 紀錄清單[1::2])]

    def __init__(self, 日期, 交易事項: str, *紀錄清單):
        from zhongwen.時 import 取日期
        self.日期 = 取日期(日期)
        self.交易事項 = 交易事項
        self.紀錄清單 = self.取紀錄清單(紀錄清單)
        i = 0
        for e in self.紀錄清單:
            i+=e.金額
        if i != 0:
            msg = f'交易分錄{self.紀錄清單}借貸不平衡，借貸散總為{i}'
            raise ValueError(msg)

    def __str__(self):
        ds = (d for d in self.紀錄清單 if d.金額 > 0)
        cs = (c for c in self.紀錄清單 if c.金額 < 0)
        es = f'借記'
        es += '、'.join(f'{d.科目}{d.金額:,.0f}元' for d in ds)
        es += '，貸記'
        es += '、'.join(f'{c.科目}{-c.金額:,.0f}元' for c in cs)
        return f'{取交易日(self.日期)}{self.交易事項}，分錄為{es}'

    def __repr__(self):
        return self.__str__() # 除錯模式亦套用相同表達

    @property
    def 多行表達(self) -> str:
        '''體例：
        7.2(四)縣府福利社購當歸茶葉蛋2顆
        借：食25元
          貸：現金25元
        '''
        from zhongwen.數 import 取中文星期
        d = self.日期
        ms = []
        日期 = f'{d.month}.{d.day}({取中文星期(d.dayofweek)})'
        ms.append(日期+self.交易事項)
        for e in self.紀錄清單:
            if (debit:=e.金額) > 0:
                debit = f'{debit:,}元'
                ms.append(f'{e.科目} {debit}')
            else:
                credit = -e.金額
                credit = f'{credit:,}元'
                ms.append(f'  {e.科目} {credit}')
        return '\n'.join(ms)

    @classmethod
    def 自文字解析(cls, 文:str, 借項解析=None, 貸項解析=None) -> Self:
        from zhongwen.數 import 取數值
        from zhongwen.時 import 取相對日期
        借項解析 = 取借項 if 借項解析 is None else 借項解析
        貸項解析 = 取貸項 if 貸項解析 is None else 貸項解析
        日期 = 借項科目 = 貸項科目 = 金額 = ''
        日期, (日期起, 日期迄)= 取相對日期(文, True)
        # 日期 = 取交易日(日期)

        交易事項 = 文[:日期起] + 文[日期迄:]
        try:
            交易事項, 紀錄清單 = 交易事項.split('，分錄為')
            紀錄清單 = cls.解析複合紀錄(紀錄清單)
            from itertools import chain
            紀錄清單 = list(chain.from_iterable(紀錄清單))
        except ValueError:
            借項科目 = 借項解析(交易事項)
            貸項科目 = 貸項解析(交易事項)
            金額 = 取金額(交易事項)
            if 金額 is None:
                raise ValueError(f'「{交易事項}」無金額！')
            紀錄清單 = (借項科目, 金額, 貸項科目, -金額)
        return cls(日期, 交易事項, *紀錄清單)

    @staticmethod
    def 解析複合紀錄(分錄文字: str):
        import re
        # 1. 利用「貸記」作為分界點，拆出借方區塊與貸方區塊
        # split_parts[0] 會是借方文字，split_parts[1] 會是貸方文字
        split_parts = re.split(r'貸記', 分錄文字)
        借方文字 = split_parts[0]
        # 補回被切掉的「貸記」以便後續統一模式比對
        貸方文字 = '貸記' + split_parts[1] if len(split_parts) > 1 else ''

        # 2. 定義提取科目與金額的通用模式
        # 匹配：中文字/英數字(科目) + 數字(金額) + 元
        item_pattern = r"([\u4e00-\u9fa5\w]+?)(\d+)元"
        結果清單 = []

        # 3. 解析借方區（金額為正）
        借方項目 = re.findall(item_pattern, 借方文字)
        for 科目, 金額文字 in 借方項目:
            # 排除可能不小心抓到「借記」這兩個字的情況
            乾淨科目 = 科目.replace('借記', '').strip()
            結果清單.append((乾淨科目, int(金額文字)))

        # 4. 解析貸方區（金額為負）
        貸方項目 = re.findall(item_pattern, 貸方文字)
        for 科目, 金額文字 in 貸方項目:
            乾淨科目 = 科目.replace('貸記', '').strip()
            結果清單.append((乾淨科目, -int(金額文字)))
        return 結果清單

class 股票交易(交易):
    """股數正值為增加持股，負值為減少持股；允許只有股票股數變動而無金額分錄。"""
    允許科目 = frozenset(('股票', '借券', '股利', '股票處分利益', '股票處分損失'
                         ,'郵局', '土銀', '富邦', '中信'))
    資產科目 = frozenset(('股票',))
    收支科目 = 允許科目 - 資產科目

    def __init__(self, 日期, 交易事項: str, 股票: str, 股數: int, *紀錄清單):
        if not isinstance(股票, str) or not 股票.strip():
            raise ValueError('股票名稱不可空白')
        if isinstance(股數, bool) or not isinstance(股數, int):
            raise TypeError('股數必須為整數')
        if len(紀錄清單) % 2:
            raise ValueError('分錄必須是科目與金額配對')
        if not 紀錄清單:
            # 股票股利或股票分割：僅改變股數，不影響帳面金額。
            if 股數 == 0:
                raise ValueError('無分錄時股數不可為零')
        super().__init__(日期, 交易事項, *紀錄清單)
        self.股票 = 股票.strip()
        self.股數 = 股數

    @classmethod
    def 自文字解析(cls, 文: str) -> Self:
        """解析股票買賣；未提供日期使用今日，未提供手續費按成交額乘0.1425%除3計算。"""
        import re
        from datetime import date
        from decimal import Decimal, ROUND_HALF_UP
        from zhongwen.時 import 取相對日期
        模式 = (r'每股\s*(?P<單價>\d+(?:\.\d+)?)\s*元\s*'
                r'(?P<方向>買進|買入|賣出|賣掉)\s*'
                r'(?P<股票>.+?)\s*(?P<股數>\d[\d,]*)\s*股'
                r'(?:\s*含手續費\s*(?P<手續費>\d[\d,]*)\s*元)?')
        # 先辨識交易細節，再保留前面的交易理由。
        # 日期可省略；有日期時仍沿用原有相對日期解析器。
        交易起點 = re.search(r'每股\s*\d+(?:\.\d+)?\s*元\s*(?:買進|買入|賣出|賣掉)', 文)
        if not 交易起點:
            raise ValueError(f'無法解析股票交易：{文}')
        前段 = 文[:交易起點.start()].strip()
        細節 = 文[交易起點.start():].strip()
        if not 前段 or not re.search(r'\d', 前段) and not re.search(r'今|昨|前|大前', 前段):
            日期 = date.today()
            理由 = 前段
        else:
            try:
                日期, (起, 迄) = 取相對日期(前段, True)
                理由 = (前段[:起] + 前段[迄:]).strip()
            except (ValueError, TypeError, IndexError):
                日期, 理由 = date.today(), 前段
        事項 = f'{理由}{細節}'
        匹配 = re.fullmatch(模式, 細節)
        if not 匹配:
            raise ValueError(f'無法解析股票交易：{文}')
        股數 = int(匹配['股數'].replace(',', ''))
        if 股數 <= 0:
            raise ValueError('股數必須大於零')
        成交金額 = Decimal(匹配['單價']) * 股數
        手續費 = (int(匹配['手續費'].replace(',', '')) if 匹配['手續費'] is not None
                  else int((成交金額 * Decimal('0.001425') / 3).quantize(Decimal('1'), rounding=ROUND_HALF_UP)))
        成交金額 = int(成交金額.quantize(Decimal('1'), rounding=ROUND_HALF_UP))
        買進 = 匹配['方向'] in ('買進', '買入')
        金額 = 成交金額 + 手續費 if 買進 else 成交金額 - 手續費
        if 金額 < 0:
            raise ValueError('手續費不可超過賣出成交金額')
        股票 = 匹配['股票']
        return cls(日期, 事項, 股票, 股數 if 買進 else -股數,
                   '股票', 金額 if 買進 else -金額,
                   f'土銀應付{股票}股款' if 買進 else f'中信應收{股票}股款',
                   -金額 if 買進 else 金額)

    @classmethod
    def 取科目類別(cls, 科目):
        if 科目 not in cls.允許科目:
            raise ValueError(f'不允許科目：{科目}')
        return '資產' if 科目 in cls.資產科目 else '收支'

    def __str__(self):
        異動 = '增加' if self.股數 > 0 else '減少'
        股票異動 = f'股票{self.股票}{異動}{abs(self.股數):,}股'
        if not self.紀錄清單:
            return f'{取交易日(self.日期)}{self.交易事項}，{股票異動}'
        return f'{super().__str__()}，{股票異動}'

    __repr__ = __str__

    @property
    def 多行表達(self):
        if not self.紀錄清單:
            return str(self)
        return super().多行表達 + f'\n股票：{self.股票}，股數：{self.股數:+,}股'

def 取分錄明細等寬字表達(分錄明細:list, 行寬=20, 數寬=7):
    '''
    一、即先列借項、再列貸項，其中貸項縮進1全型字寬，即2空白寛。
        育 400
          現金 400
    '''
    from zhongwen.文 import 左補齊, 右補齊, 定寬折行補齊
    import cjkwrap
    es = sorted(分錄明細, key=lambda e: e[1], reverse=True)
    貸項縮進寬 = 2
    科目寬 = 行寬 - 數寬 - 貸項縮進寬
    res = []
    for e in es:
        if e[1]>0: # 借項
            科目文字 = cjkwrap.wrap(e[0], 科目寬)
            數 = f'{e[1]:,}'
            res.append(f"{左補齊(科目文字[0], 科目寬)}{右補齊(數, 數寬)}")
            for l in 科目文字[1:]:
                res.append(左補齊(l, 行寬))
        else:
            科目文字 = cjkwrap.wrap(e[0], 科目寬)
            數 = f'{e[2]:,}'
            res.append(f"  {左補齊(科目文字[0], 科目寬)}{右補齊(數, 數寬)}")
            for l in 科目文字[1:]:
                res.append(左補齊(f"  {l}", 行寬))
    return '\n'.join(res)

# 備註推論交易
@快取至記憶體
@cache.memoize(tag='關鍵字模式表')
def 載入關鍵字模式表(f=Path(__file__).parent / 'resource' / '借項關鍵字'):
    '關鍵字表不能包含空行'
    import re
    logger.info(f'重新戴入{f}！')
    with open(f, 'r', encoding='utf8') as f:
        ls = f.readlines()
        for l in ls:
            kws = l.strip().split(' ')            
        return [(re.compile("("+'|'.join(kws[1:])+")", flags=re.IGNORECASE)
               ,kws[0]) for kws in [l.strip().split(' ') for l in ls]]

def 重載():
    '''重新載入借貸項關鍵字'''
    載入關鍵字模式表.cache_clear()
    cache.evict('關鍵字模式表')

def 取借項(desc):
    '依備註所含關鍵字推論借項科目'
    for pat in 載入關鍵字模式表(f=Path(__file__).parent / 'resource' / '借項關鍵字'):
        if pat[0].search(desc):
            return pat[1] 
    return '食'

def 取貸項(desc):
    '依 desc 內容關鍵字推論貸項'
    for pat in 載入關鍵字模式表(f=Path(__file__).parent / 'resource' / '貸項關鍵字'):
        if pat[0].search(desc):
            return pat[1] 
    return '現金'

def 取金額(desc):
    '從交易描述取出金額'
    from zhongwen.數 import 取數值
    import re
    pat = r'(\d+)元'
    if m:=re.findall(pat, desc):
        return sum(map(取數值, m))
    return None
