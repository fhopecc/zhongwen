from zhongwen.text import 刪空格, 轉樣式表字串
from diskcache import Cache
from pathlib import Path
import functools
cache = Cache(Path.home() / 'cache' / Path(__file__).stem)

倉頡字根表 = str.maketrans("abcdefghijklmnopqrstuvwxy"
                          ,"日月金木水火土竹戈十大中一弓人心手口尸廿山女田難卜" )

def mhtml2txt(mhtml) -> str:
    from email import message_from_file
    from bs4 import BeautifulSoup

    # 1. 讀取 MHTML 檔案
    with open(str(mhtml), 'r', encoding='utf-8', errors='ignore') as f:
        msg = message_from_file(f)

    # 2. 遍歷檔案零件，找出 HTML 核心內容
    html_content = ""
    for part in msg.walk():
        if part.get_content_type() == "text/html":
            # 取得解碼後的 HTML 原始碼
            html_content = part.get_payload(decode=True).decode('utf-8', errors='ignore')
            break

    # 3. 移除標籤並擷取純文字
    if html_content:
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # 移除不用要的腳本與樣式
        for tags in soup(['script', 'style']):
            tags.extract()
            
        pure_text = soup.get_text(separator='\n', strip=True)
        return f"mhtml：{mhtml}\n{pure_text}"
    else:
        raise ValueError("找不到 HTML 內容")

def 移除文後重覆出現詞(文, 詞):
    text = 文
    targe = 詞
    idx = text.find(target)

    # 如果找不到，find() 會回傳 -1
    if idx == -1:
        return text

    # 算出第一次出現的結尾位置
    first_occurrence_end = idx + len(target)

    # 保留到第一次出現結束的地方，之後的內容全部清除 target
    keep_part = text[:first_occurrence_end]
    clean_part = text[first_occurrence_end:].replace(target, "")

    return keep_part + clean_part

def 左補齊(文, 行寬=30):
    from cjkwrap import cjklen
    return 文 + ' ' * (行寬-cjklen(文))

def 右補齊(文, 行寬=30):
    from cjkwrap import cjklen
    return ' ' * (行寬-cjklen(文)) + 文

def 定寬折行補齊(文, 行寬=30, 對齊方向='左') -> list:
    import cjkwrap
    ls = cjkwrap.wrap(文, 行寬)
    return [左補齊(l, 行寬) if 對齊方向=='左' else 右補齊(l, 行寬) for l in ls]

def 取行內連結(行):
    '''
    一、取單行字串之首個連結。
    二、連結係指參照到某個位置。
    三、傳回類型、路徑、定位點
    三、類型：檔案搜尋連結、檔案連結、URL
    '''
    from pathlib import Path
    import re
    import os

    # 檔案搜尋連結
    pattern = r"\[\[file:(.*?)::\*(.*?)\](\[.*\])?\]"
    match = re.search(pattern, 行)
    if match:
        full_path = match.group(1)
        search_target = match.group(2)
        # 使用 os.path.basename 取得純檔名
        file_name = os.path.basename(full_path)
        return {"類型":"檔案搜尋連結"
               ,"路徑": full_path
               ,"定位點": f"{search_target}" # 保留原本要求的星號
        }


    # 檔案連結
    pattern = r"\[\[file:(.*?)\](\[.*\])?\]"
    match = re.search(pattern, 行)
    if match:
        p = match.group(1)
        s = Path(p).suffix
        return {"類型":"檔案連結"
               ,"路徑": p
               ,"副檔名": s
        }
 
    pattern = r'https?://[a-zA-Z0-9-.]+(?:/[^]\s()<>]+|)'
    match = re.search(pattern, 行)
    if match:
        url = match.group(0)
        return {"類型":"URL"
               ,"路徑": url
               ,"定位點": ""
        }

    return None

def 加總文內金額(文) -> int:
    '''文內形如「110元」之金額數加總'''
    import re
    pattern = r'(\d+)元'
    prices = re.findall(pattern, 文)
    total = sum(int(price) for price in prices)
    return total

def 清理中文空格(text):
    import re
    return re.sub(r'(?<=[\u4e00-\u9fa5])[ \u3000]+(?=[\u4e00-\u9fa5])', '', text)   

@functools.cache
def 取停用詞():
    import pandas as pd
    return pd.read_csv(Path(__file__).parent / 'resource' / '停用詞.csv')

@functools.cache
def 取分隔詞模式(程式語言=None):
    if 程式語言=='vim':
        return python_re_to_vim_magic(取分隔詞模式())
    df = 取停用詞()
    pat = df.iloc[:, 0].values
    pat = '|'.join(pat)
    return rf"(?:[\uff00-\uffef\u3000-\u303f\s,.?;:/\\\"'|~!@#$%^&*()\[\]{{}}\=\+\-]|{pat})+"

@functools.cache
@cache.memoize('取倉頡碼')
def 取倉頡碼(字元=None):
    from zhongwen.檔 import 下載
    from pandas import read_csv

    if 字元:
        return 取倉頡碼().get(字元, [字元])
    try:
        f = 下載('https://github.com/Jackchows/Cangjie5/raw/master/Cangjie5_TC.txt')
    except Exception as e:
        print(f'下載倉頡碼表發生錯誤如次：{e}，改用內建碼表。')
        f = Path(__file__).parent / r'resource\Cangjie5_TC.txt'

    df = read_csv(f, encoding='latin1'
                 ,skiprows=12
                 ,sep='\t'
                 ,names=['漢字','倉頡碼','標註']
                 )
    def convert(latin1:str):
        try:
            return latin1.encode('latin1').decode('utf8', errors='replace') 
        except AttributeError:
            return latin1
    df['漢字'] = df.漢字.map(convert)
    d = {}
    for index, row in df.iterrows():
        if not row['漢字'] in d:
            d[row['漢字']] = row['倉頡碼']
    return d

def 首碼搜尋表示式(char, text):
    cs = set()
    for i, c in enumerate(text):
        if c == char or 取倉頡碼(c)[0] == char:
            cs.add(c)
    return f'[{"".join(cs)}]'


@functools.cache
@cache.memoize()
def 取臺灣字頻序號(字=None):
    '''
    一、查詢指定字之臺灣字頻序號，即依字頻遞減排序號。
    二、未指定字則傳回臺灣字頻序號表，係以字為鍵而序號為值之 dict 物件。
    三、未列入統計字則傳回最大序號加一即 5732。 
    四、資料來源取自國語辭典簡編本編輯資料字詞頻統計報告，
　　    統計所得之單字數為 5731 字，頻次總數為 1982882 次。
    五、網址：(https://language.moe.gov.tw/001/Upload/files/SITE_CONTENT/M0001/PIN/F11.HTML)
    '''
    from zhongwen.表 import 顯示
    from pathlib import Path
    import pandas as pd
    if 字:
        try:
            return 取臺灣字頻序號()[字]
        except KeyError:
            return 5732
    f = Path(__file__).parent / r'resource\BIAU1.TXT'
    df = pd.read_csv(f) 
    print(df.shape)
    df = df.query("字.str.len()==1") # 排除如[口白]無造字，以雙字元表達字型者
    return dict(zip(df.字, df.字頻序號))
 
@functools.cache
@cache.memoize()
def 倉頡檢字(倉頡碼=None):
    '''
    一、查詢指定倉頡碼之候選字，並依碼長、字頻序號及候選字序遞增排序。
    二、倉頡碼可用倉頡字根或其對應英文字母指定。
    三、候選字為字及倉頡字根碼，如：張弓尸一女、簡竹日弓日
    四、未指定倉頡碼則傳回前綴樹，前綴樹值係倉頡字根碼加字。
    '''
    from zhongwen.檔 import 下載
    from pandas import read_csv
    from marisa_trie import Trie
    from pathlib import Path
    if 倉頡碼:
        倉頡碼 = 倉頡碼.translate(倉頡字根表)
        t : Trie = 倉頡檢字()
        return sorted([c[-1] + c[:-1] for c in t.keys(倉頡碼) if len(c) > len(倉頡碼)]
                     ,key = lambda s:(len(s), 取臺灣字頻序號(s[0]), s))
    try:
        f = 下載('https://github.com/Jackchows/Cangjie5/raw/master/Cangjie5_TC.txt')
    except Exception as e:
        print(f'下載倉頡碼表發生錯誤如次：{e}，改用內建碼表。')
        f = Path(__file__).parent / r'resource\Cangjie5_TC.txt'
    df = read_csv(f, encoding='latin1'
                 ,skiprows=12
                 ,sep='\t'
                 ,names=['漢字','倉頡碼','標註']
                 )
    def convert(latin1:str):
        try:
            return latin1.encode('latin1').decode('utf8', errors='replace') 
        except AttributeError:
            return latin1
    df['漢字'] = df.漢字.map(convert)
    df['倉頡碼字'] = df.倉頡碼.map(lambda s: s.translate(倉頡字根表))+df.漢字
    return Trie(df.倉頡碼字.tolist())

def 取最近詞首(字串, 欄數):
    import re
    text = 字串
    column = 欄數
    if column <= 0 or column > len(text):
        return None
    sub_text = text[0:column]

    pattern = r'(\w+)\W*$'
    
    match = re.search(pattern, sub_text)

    if match:
        return match.group(1)
    
    if re.search(r'\w$', sub_text) and not re.search(r'\W', sub_text):
         return sub_text
         
    return None

@functools.cache
def 取強調詞字首樹(文):
    '強調詞係以「」、【】、[]、''等符號所夾註之詞'
    from marisa_trie import Trie
    import re
    pat = r'"(.+?)"|\'(.+?)\'|「(.+?)」|【(.+?)】|\[([^\'"]+?)\]'
    return Trie([''.join(r) for r in re.findall(pat, 文)])

def 取強調詞補全選項(文:str, 行, 欄):
    '行及欄是以1起始'
    import re
    t = 取強調詞字首樹(文)
    l = 文.splitlines()[行-1]
    prefix = l[:欄]
    while prefix:
        if t.has_keys_with_prefix(prefix):
            cs = [{'word':c[len(prefix):], 'abbr':c, 'kind':'強調詞'} for c in t.keys(prefix)]
            return cs
        prefix = prefix[1:]
    return []

@functools.cache
def 取文內簡稱字首樹(文):
    from marisa_trie import Trie
    import re
    pat = r'\(下稱(.+?)\)'
    return Trie(re.findall(pat, 文))

def 取簡稱補全選項(文:str, 行, 欄):
    '行及欄是以1起始'
    import re
    t = 取文內簡稱字首樹(文)
    l = 文.splitlines()[行-1]
    prefix = l[:欄]
    while prefix:
        if t.has_keys_with_prefix(prefix):
            cs = [{'word':c[len(prefix):], 'abbr':c, 'kind':'簡稱'} for c in t.keys(prefix)]
            return cs
        prefix = prefix[1:]
    return []

@functools.cache
def 取詞字首樹(文):
    '找出字串詞。'
    from marisa_trie import Trie
    import re
    return Trie([w for w in re.split(取分隔詞模式(), 文) if len(w)>0])

def 取詞補全選項(文:str, 行, 欄):
    '行及欄是以1起始'
    import re
    t = 取詞字首樹(文)
    l = 文.splitlines()[行-1]
    # prefixes = re.split(取分隔詞模式(), l[:欄])
    # if prefixes and (prefix:=prefixes[-1]) and t.has_keys_with_prefix(prefix):
    #     return [{'word':c[len(prefix):], 'abbr':c, 'kind':'詞'} for c in t.keys(prefix)]
    prefix = l[:欄]
    while prefix:
        if t.has_keys_with_prefix(prefix):
            cs = [{'word':c[len(prefix):], 'abbr':c, 'kind':'詞'} for c in t.keys(prefix)]
            return cs
        prefix = prefix[1:]
    return []

@functools.cache
def 取英文單字首樹(文):
    '找出字串中包含英文單字，單字包含底線。'
    from marisa_trie import Trie
    import re
    pat = r'\b[a-zA-Z_-]+\b'
    return Trie(re.findall(pat, 文))

def 取英文單字補全選項(文:str, 行, 欄):
    '行及欄是以1起始'
    import re
    t = 取英文單字首樹(文)
    l = 文.splitlines()[行-1]
    pat = r'\b[a-zA-Z_-]+\b'
    prefixes = re.findall(pat, l[:欄])
    if prefixes and (prefix:=prefixes[-1]) and t.has_keys_with_prefix(prefix):
        return [{'word':c[len(prefix):], 'abbr':c, 'kind':'英文單字'} for c in t.keys(prefix)]
    return []

def geturl(文):
    '''
    一、找出文中首個 url，如找不到傳回空白。
    '''
    import re
    url_pattern = re.compile(r'https?://[a-zA-Z0-9-.]+(?:/[^]\s()<>]+|)')
    urls = url_pattern.findall(文)
    if urls:
        for url in urls:
            return url
    else:
        return ''

def 取路徑(文, 光標位置=None):
    '''
    一、取單行字串中路徑。
    二、支援 orgmode link 語法，不比對包含 ] 之路徑。
    三、指定游標欄號為數值，僅傳回欄號下之路徑。
    '''
    import re
    pattern = r'[a-zA-Z]:\\(?:[^]\\\/:*?"<>|\r\n]+\\)*[^]\\\/:*?"<>|\r\n]*'
    if not 光標位置:
        return list(re.finditer(pattern, 文))
    for m in re.finditer(pattern, 文):
        start, end = m.span()
        if start <= 光標位置 < end:
            return m.group(0)
    return ''

def 辨詞(行, 游標位置=None):
    '''
    一、辨識字串中的數字、日期、URL、檔案路徑等詞項，並傳回其類與起迄位置。
    二、若指定游標位置，則僅傳回該位置下之詞項，無則傳回 None。
    三、類、詞、起、迄為結果項。
    '''
    from zhongwen.數 import 全數字表
    import re
    
    結果 = []
    
    # 模式定義
    模式集 = {
        "日期": r'\d{2,4}[-/年]\d{1,2}[-/月]\d{1,2}日?',
        "數字": fr'\(?-?[{全數字表}]+[點.]?[{全數字表}]*[%]?\)?', 
        "URL": r'https?://[a-zA-Z0-9-.]+(?:/[^]\s()<>]+|)',
        "金額": fr'[{全數字表}]+元',
        "檔案路徑": r'"[^"]+"|(?:[a-zA-Z]:/|/|\b)[^" \r\n\t]+',
    }

    # 為了避免重疊，依特定順序或長度比對，此處採簡單逐一比對
    for 類型, 模式 in 模式集.items():
        for m in re.finditer(模式, 行):
            結果.append({
                "類": 類型,
                "詞": m.group(0),
                "起": m.start(),
                "迄": m.end()
            })
            
    # 過濾掉被包含在其他項目內的子項目
    # 先按長度降序排序，長度相同則按起始位置排序
    排序結果 = sorted(結果, key=lambda x: (x['迄'] - x['起'], -x['起']), reverse=True)
    
    最終結果 = []
    for 項目 in 排序結果:
        是否被包含 = False
        for 已保項目 in 最終結果:
            if 項目['起'] >= 已保項目['起'] and 項目['迄'] <= 已保項目['迄']:
                是否被包含 = True
                break
        if not 是否被包含:
            最終結果.append(項目)

    排序後的結果 = sorted(最終結果, key=lambda x: x['起'])

    if 游標位置 is not None:
        for 項目 in 排序後的結果:
            if 項目['起'] <= 游標位置 < 項目['迄']:
                return 項目
        return None

    # 最後按起始位置排序回傳
    return 排序後的結果

def 刪除空行(文):
    return "\n".join(line for line in 文.splitlines() if line.strip())

def 刪除中文字間空白(文):
    import re
    new_text = re.sub(r'(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])', '', 文)
    return new_text

def 臚列(清單):
    '''
    一、清單轉為一個臚列字串，形式如：["甲", "乙", "丙"] -> "甲、乙及丙"
    '''
    from collections.abc import Iterable 
    import pandas as pd
    if not isinstance(清單, Iterable) and pd.isna(清單):
        return ''
    if isinstance(清單, str) or not isinstance(清單, Iterable):
        清單 = [清單]
    
    項目 = [str(i) for i in 清單 if pd.notna(i)]
    try:
        if type(項目) == list:
            if len(項目) > 1:
                return f"{'、'.join(項目[:-1])}及{項目[-1]}" if len(項目) else ''
            return 項目[0]
    except IndexError: pass
    return str(項目)

def 取清單(臚列字串):
    '''
    一、將臚列字串轉成各項字串清單。
    二、臚列字串為其反操作。
    '''
    import re
    x = 臚列字串
    臚列字串 = re.split(r'、|及', x)
    if len(臚列字串) > 1:
        return 臚列字串

    臚列字串 = re.split(',', x)
    if len(臚列字串) > 1:
        return 臚列字串

    return 臚列字串

def 取集合(臚列字串):
    '''
    一、將臚列字串轉成各項字串集合。
    '''
    return set(取清單(臚列字串))

def 刪除末尾句號(字串):
    from zhongwen.text import 去除字串末句號
    return 去除字串末句號(字串)

def 隨機中文(最大字串長度):
    import random 
    return ''.join(chr(random.randint(0x4E00, 0x9FA5)) 
              for _ in range(random.randint(1, 最大字串長度)))


def 臚列標題(文, 級別=3) -> str:
    """### 標題甲\n### 標題乙 -> 1.標題甲；2.標題乙
    """
    from zhongwen.數 import 取中文數字, 取數值
    import re
    級別 = 取數值(級別)
    pattern = re.compile(rf'^{"#" * 級別}\s+(.+)$')
    lines = 文.splitlines()
    
    results = []
    counter = 1
    
    for line in lines:
        match = pattern.match(line.strip())
        if match:
            numbered = f"({取中文數字(counter)}){match.group(1)}"
            results.append(numbered)
            counter += 1
    
    return '；'.join(results)

def 合併(文檔集):
    merged_content = ""
    for filename in 文檔集:
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                content = f.read()
                merged_content += f"###{filename}###\n{content}\n" 
            print(f"成功讀取檔案: {filename}")
        except FileNotFoundError:
            print(f"錯誤：找不到檔案 {filename}，已跳過。")
        except Exception as e:
            print(f"讀取檔案 {filename} 時發生錯誤: {e}")
    return merged_content


def 取完整路徑(檔案集):
    "處理檔案清單，並為沒有路徑的檔案加上當前目錄。"
    from pathlib import Path
    if len(檔案集) == 1:
        目錄 = Path(檔案集[0])
        if 目錄.is_dir():
            return [p for p in 目錄.rglob('*') if p.is_file()]
    # 取得當前工作目錄的 Path 物件
    current_directory = Path.cwd()
    # 使用列表推導式來處理每個路徑
    full_paths = [
        # 建立一個 Path 物件
        Path(p) if Path(p).is_absolute() else current_directory / p
        for p in 檔案集
    ]
    return full_paths

def get_pandoc_text(source):
    import subprocess
    # 1. 使用 subprocess.run() 執行 Pandoc 指令
    # capture_output=True 會捕捉標準輸出
    # text=True 會將輸出解碼為文字，而不是二進位資料
    # encoding='utf-8' 確保以 UTF-8 編碼來處理輸出
    try:
        result = subprocess.run(
            ['pandoc', '-s', '-t', 'plain', f'{source}'],
            capture_output=True,
            text=True,
            encoding='utf-8',
            check=True
        )
        return f"源檔：{source}\n{result.stdout}"
    except subprocess.CalledProcessError as e:
        print(f"執行指令時發生錯誤：{e}")
        print(f"錯誤訊息：\n{e.stderr}")
    except FileNotFoundError:
        print("錯誤：Pandoc 未安裝或不在系統路徑中。")

def 轉錄文字(源檔集) -> str:
    '將 .docx、.m4a、.pdf 轉錄文字'
    from zhongwen.音 import 轉錄文字 as 音訊轉錄文字
    from zhongwen.office_document import get_doc_text
    from zhongwen.pdf import 取內文
    from zhongwen.信 import 取信函內文
    from pyperclip import paste
    import os
    print(f'轉錄參數：{源檔集}')
    源檔集 = 取完整路徑(源檔集)
    text = ''
    for s in 源檔集:
        print(f'處理檔案：{s}')
        if s.suffix == ".txt":
            text += s.read_text(encoding='utf8')
        elif s.suffix == ".eml":
            text += 取信函內文(s)
        elif s.suffix == ".docx":
            text += get_pandoc_text(s)
        elif s.suffix == ".doc":
            text += get_doc_text(s)
        elif s.suffix.lower() == ".pdf":
            text += 取內文(s)
        elif s.suffix == ".m4a":
            text += 音訊轉錄文字(s)
        elif s.suffix == ".mhtml":
            text += mhtml2txt(s)
        else:
            text += "源檔：{s}尚無轉錄文字程式。"
        text += "\n\n"
    return text

def escape_vim_string(s:str):
    return s.replace('\\', '\\\\')

def 去標籤(字串):
    import re
    字串 = 字串.replace('\u200b', '')
    字串 = 字串.replace('\xff', '')
    return re.sub(r'<.*?>', '', 字串)

class 萌典尚無定義之字詞(Exception):pass
def 查萌典(字詞):
    '傳回定義清單'
    from .檔 import 抓取
    import requests
    import logging
    import json
    url = f'https://www.moedict.tw/{字詞}.json'
    try:
        d = 抓取(url, return_json=True)
        hs = d['heteronyms']
        def 取定義(異名):
            h = 異名
            try:
                m = h['bopomofo']
                m += '：'
            except KeyError:
                m = ''
            ds = h['definitions']
            m += ''.join([去標籤(d["def"]) for d in ds])
            return m
        return [取定義(h) for h in hs]
    except (json.JSONDecodeError, requests.exceptions.HTTPError):
        raise 萌典尚無定義之字詞(字詞) 

def 是否為中文字元(char:str):
    return '\u4e00' <= char <= '\u9fa5'

def 是否為中文符號(char:str):
    import re
    chinese_punctuation_pattern = re.compile(r'[\u3000-\u303F\uFF00-\uFFEF\u2000-\u206F]')
    return bool(re.match(chinese_punctuation_pattern, char))

def 是否為平假名(c:str):
    return "\u3041" <= c <= "\u3096"

def 是否為片假名(c:str):
    return "\u30A1" <= c <= "\u30F6"

def 是否為字元(c:str):
    import string
    # 檢查字元是否為符號
    if c in string.punctuation or 是否為中文符號(c) or c.isspace():
        return False
    return True

全型表 = {i: i + 0xFEE0 for i in range(0x21, 0x7F)}
全型表[0x20] = 0x3000
半型表 = {v: k for k, v in 全型表.items()}

def 轉全型(s):
    return s.translate(全型表)

def 轉半型(s):
    return s.translate(半型表).replace('—', '-')

重碼字 ='車路類例宅金易勒精神行煉練復療溜樓例列量料飯旅冷靈禮福利老六數歷里不拉簾來說度便力錄連年爐讀益'
重碼字+='立異理狀'
正體字 ='車路類例宅金易勒精神行煉練復療溜樓例列量料飯旅冷靈禮福利老六數歷里不拉簾來說度便力錄連年爐讀益'
正體字+='立異理狀'

def 是否為重碼字(字串:str):
    return 字串[0] in 重碼字 

def 校正中文字(字串:str):
    t = str.maketrans(重碼字, 正體字)
    return 字串.translate(t)


from opencc import OpenCC

# 預先初始化 OpenCC 實例，避免重複建立以提升效能
cc_s2t = OpenCC('s2t')
cc_t2s = OpenCC('t2s')

# 定義標點符號與全半形映射表
PUNCT_MAP = {
    '(': '「', '「': '(',
    ')': '」', '」': ')',
    '[': '【', '【': '[',
    ']': '】', '】': ']',
    ',': '，', '，': ',',
    ';': '；', '；': ';',
    '.': '。', '。': '.',
    '?': '？', '？': '?',
    ':': '：', '：': ':',
}

def 字元切換(string: str) -> str:
    '''
    一、大小寫字母，舉如拉丁字母，進行大小寫切換。
    二、中文字母進行簡繁切換。
    三、日文字母平片假名切換。
    四、符號則為全半型轉換。
    五、重碼字母進行校正。
    六、二位元01切換。
    '''
    if not string:
        return string

    def switch_case(c: str) -> str:
        # 1. 標點符號與全半形轉換
        if c in PUNCT_MAP:
            return PUNCT_MAP[c]

        # 2. 重碼字校正
        if 是否為重碼字(c):
            return 校正中文字(c)

        # 3. 中文字元簡繁切換
        if 是否為中文字元(c):
            r = cc_s2t.convert(c)
            if r == c:
                return cc_t2s.convert(c)
            return r

        # 4. 日文平片假名切換 (注意 Unicode 邊界值修正)
        if 是否為平假名(c):
            return chr(ord(c) + 0x60)
        if 是否為片假名(c):
            return chr(ord(c) - 0x60)

        # 5. 二位元01切換
        if c in ['01']:
            if c == '0': return '1'
            else: return '0'

        # 5. 拉丁字母大小寫轉換 (若無其他規則則直接進行大小寫切換)
        if c.islower():
            return c.upper()
        elif c.isupper():
            return c.lower()

        return c

    if len(string) == 1:
        return switch_case(string)

    return ''.join(map(switch_case, string))

def 翻譯(word):
    from pygtrans import Translate
    client = Translate()
    # 翻译句子
    text = client.translate(word, 'zh-tw')
    return text.translatedText

def 安裝雅黑混合字型():
    import win32gui
    def callback(font, tm, fonttype, names):
        names.append(font.lfFaceName)
        return True
    fontnames = []
    hdc = win32gui.GetDC(None)
    win32gui.EnumFontFamilies(hdc, None, callback, fontnames)
    win32gui.ReleaseDC(hdc, None)
    字型已安裝 = "Microsoft YaHei Mono" in fontnames

    if 字型已安裝:
        print('雅黑混合字型已安裝！')
        return 
    from pathlib import Path
    font = Path(__file__).parent.parent / 'font' / 'MSYHMONO.ttf'
    cmd = f'''$FONTS = 0x14
$objShell = New-Object -ComObject Shell.Application
$objFolder = $objShell.Namespace($FONTS)
$objFolder.CopyHere("{font}")
'''
    import subprocess
    result = subprocess.run(["powershell", "-Command", cmd], capture_output=True)
    if result.returncode !=0:
        raise WindowsError(f'執行 powershell 發生錯誤：{result}；指令{cmd}')
    print(f'安裝雅黑混合字型完成!')

def 設定環境():
    from zhongwen.windows import 建立傳送到項目
    from zhongwen.windows import 增加檔案右鍵選單功能, 增加資料夾右鍵選單功能
    import sys
    cmd = f"powershell.exe -NoExit -Command \"$env:Path += ';$env:LOCALAPPDATA\\Microsoft\\WinGet\\Links'; py -m zhongwen.文 -o -c -f %*\""
    建立傳送到項目('轉錄至文檔', cmd)

    cmd = f'{sys.executable} -m zhongwen.文 -o -c -f "%1"' 
    增加資料夾右鍵選單功能('轉錄至文檔', cmd)

    cmd = f'{sys.executable} -m zhongwen.文 -c -f "%1"' 
    增加檔案右鍵選單功能('複製文字', cmd, r'SystemFileAssociations\.txt')


def python_re_to_vim_magic(py_pattern: str) -> str:
    """
    將 Python re (PCRE 風格) 的正規表示式轉換為 Vim (magic 風格)。

    Vim magic 模式需要轉義的特殊字符：() + ? | {} <>
    注意：此函數假設輸入的 Python 模式是有效的。

    Args:
        py_pattern: Python re 模組使用的正規表示式字串。

    Returns:
        適用於 Vim magic 模式的正規表示式字串。
    """
    import re
    vim_pattern = py_pattern.replace('(', r'\(')
    vim_pattern = vim_pattern.replace(')', r'\)')
    
    vim_pattern = vim_pattern.replace('+', r'\+')
    vim_pattern = vim_pattern.replace('?', r'\?')

    vim_pattern = vim_pattern.replace('|', r'\|')

    vim_pattern = vim_pattern.replace('{', r'\{')
    vim_pattern = vim_pattern.replace('}', r'\}')
    
    vim_pattern = vim_pattern.replace(r'\(?:', r'\%(')
    vim_pattern = vim_pattern.replace(r'\)', ')') # 臨時還原 \)
    vim_pattern = vim_pattern.replace(r'\%()', r'\%(\)') # 重新轉義
    
    vim_pattern = py_pattern
    
    def escape_vim_char(match):
        char = match.group(0)
        if char in '()|?+{}<>':
            return r'\%s' % char
        return char

    replacements = {
        '(': r'\(', ')': r'\)', 
        '+': r'\+', '?': r'\?', 
        '|': r'\|', 
        '{': r'\{', '}': r'\}',
        '\\': r'\\', # 確保反斜線本身被保留
    }

    for py_char, vim_char in replacements.items():
        # 注意：這是一個簡化處理，無法區分字元集 [] 內外
        # 在實際使用中，如果遇到問題，需要寫更複雜的狀態機或使用 regex 進行非捕獲判斷
        vim_pattern = vim_pattern.replace(py_char, vim_char)

    # 處理非捕獲群組 (?:...) -> \(\) (忽略非捕獲特性，轉為標準群組)
    vim_pattern = vim_pattern.replace(r'\(?:', r'\(')

    return vim_pattern.replace(r'\\', r'\\\\') # 確保反斜線在輸出時被正確表示

def 保留首個最長重覆子字串(s: str) -> str:
    """
    找出字串中出現兩次或以上的最長子字串，並從字串中移除其所有出現。
    """
    n = len(s)
    longest_lrs = ""  # 最長重複子字串
    max_len = 0

    # 暴力法：檢查所有可能的子字串
    # LRS 的長度從 n-1 遞減到 1
    for length in range(n - 1, 0, -1):
        for i in range(n - length + 1):
            substring = s[i : i + length]
            
            # 檢查這個子字串是否重複出現 (必須 >= 2 次)
            if s.count(substring) >= 2:
                if length > max_len:
                    max_len = length
                    longest_lrs = substring
                    # 找到最長的後，立即跳出
                    break
        
        if longest_lrs:
            break
            
    if longest_lrs:
        lrs_len = len(longest_lrs)
        
        # 找到第一次出現的位置
        first_index = s.find(longest_lrs)
        
        # 構造新字串：
        # A. 字串開頭到第一次出現的 LRS 結束為止
        prefix_with_lrs = s[:first_index + lrs_len]
        
        # B. 第一次出現 LRS 之後的剩餘字串
        suffix_to_process = s[first_index + lrs_len:]
        
        # C. 將剩餘字串 (suffix_to_process) 中所有 LRS 替換為空字串
        # 由於我們只對 suffix 進行替換，prefix 中的 LRS (即第一次出現的那個) 會被保留。
        remaining_cleaned = suffix_to_process.replace(longest_lrs, "")
        
        return prefix_with_lrs + remaining_cleaned
    else:
        return s

def 移除符號分隔值清單重覆子字串項目(字串:str, 分隔符號='；') -> list[str]:
    # 將清單轉換為集合 (Set) 排除重覆並由長至短排序。
    string_list = 字串.split(分隔符號)
    unique_list = sorted(list(set(string_list)), key=len, reverse=True)
    
    filtered_list = [
        item
        for item in unique_list
        # 排除 item == other 的情況 (自身不可能作為自身的真子字串)
        if all(item not in other or item == other
               for other in unique_list)
    ]

    return 分隔符號.join(filtered_list)

def 審核意見轉通知(意見:str) -> str:
    import re

    pat = r'(.+)函為((.+)銷毀(.+)一案)，謹擬具處理意見如說明.，簽請核示。'
    if m:=re.match(pat, 意見):
        通知 = f'貴{m[1][-1]}函為{m[2]}，其中除有關債權債務憑證及因案（如監察、審計、檢察、調查、廉政或稅務等機關調查中、法院審理中，或採購履約爭議處理中）應續予保存者外，其餘本室同意辦理，惟請注意檔案法及相關法令之規定，請查照。'
        return 通知

    pat = r'(.+)函為(.+)，擬予報損一案，謹擬具處理意見如說明二，簽請核示。'
    if m:=re.match(pat, 意見):
        通知 = f'貴{m[1][-1]}函為{m[2]}，擬予報損一案，既經貴府查明符合規定同意辦理，本室已予備查，請查照。'
        return 通知

    pat = r'(.+)聲復(.+)一案，謹擬具處理意見如說明二，簽請鑒核。'
    if m:=re.match(pat, 意見):
        通知 = f'貴{m[1][-1]}聲復{m[2].replace('該', '貴')}一案，核復如說明二，請查照。'
        return 通知


    pat = r'依(.+?)(\d+年.+函)辦理。'
    if m:=re.match(pat, 意見):
        通知 = f'復貴{m[1][-1]}{m[2]}。'
        return 通知

    pat = '.*擬具處理意見如次：'
    if m:=re.match(pat, 意見):
        通知 = f'核復事項：'
        return 通知

    pat = '其餘.*存查.*'
    if m:=re.match(pat, 意見):
        return ''

    意見 = 意見.replace('據復', '承復')
    意見 = 意見.replace('擬復請', '請')
    意見 = 意見.replace('該府', '貴府')
    return 意見


def 分割文檔(input_file, char_limit=450000, encoding="utf-8"):
    '預設45萬字'
    import os
    # 取得原始檔名（不含副檔名）與副檔名
    base_name, ext = os.path.splitext(input_file)

    file_count = 1
    current_char_count = 0
    current_lines = []

    with open(input_file, "r", encoding=encoding) as f:
        for line in f:
            line_len = len(line)

            # 如果加上這行會超過字數上限，且目前已有內容，先寫出為「原始檔名_N.txt」
            if current_char_count + line_len > char_limit and current_lines:
                output_filename = f"{base_name}_{file_count}{ext}"
                with open(output_filename, "w", encoding=encoding) as out_f:
                    out_f.writelines(current_lines)
                print(
                    f"已寫入 {output_filename}，共 {current_char_count} 字"
                )

                # 重置變數準備下一個檔案
                file_count += 1
                current_lines = []
                current_char_count = 0

            current_lines.append(line)
            current_char_count += line_len

        # 寫入最後剩餘的內容
        if current_lines:
            output_filename = f"{base_name}_{file_count}{ext}"
            with open(output_filename, "w", encoding=encoding) as out_f:
                out_f.writelines(current_lines)
            print(f"已寫入 {output_filename}，共 {current_char_count} 字")


if __name__ == "__main__":
    from pyperclip import copy
    from pathlib import Path
    from zhongwen.數 import 取中文數字
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--setup', help="設定環境", action='store_true')
    parser.add_argument('--output', '-o', help="轉錄文字儲存至檔案" ,action='store_true')
    parser.add_argument('--clipboard', '-c', help="轉錄文字複製至剪貼簿", action='store_true')
    parser.add_argument('--files', '-f', nargs='+', help='指定欲轉錄文字之源檔集')
    args = parser.parse_args()
    if args.setup:
        設定環境()
    elif sources := args.files:
        text = 轉錄文字(sources)
        if args.clipboard:
            copy(text)
        if args.output:
            s1 = Path(sources[0])
            if len(sources) > 1:
                輸出文檔 = Path(s1).with_stem(f'{s1.stem[:6]}等{取中文數字(len(sources))}個文檔').with_suffix('.txt')
            else:
                輸出文檔 = Path(s1).with_suffix('.txt')
            with open(str(輸出文檔), 'w', encoding='utf-8') as out_f:
                out_f.write(text)
        print(f"{' '.join(sources)} =~->> {輸出文檔}")
