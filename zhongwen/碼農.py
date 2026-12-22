#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""碼農：中文 Ollama 程式修改、Git diff、既有及新增單元測試。"""
import argparse
import ast
import io
import tokenize
import difflib
import importlib.metadata
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import urllib.request

版本 = '2026.12.20.1'
單檔讀取上限 = 18000
原始碼總量上限 = 45000
單檔修改上限 = 30000
每輪編輯上限 = 12
系統提示 = '''你是繁體中文 Python 程式維護工程師，保留現有架構和介面。新自訂函式使用中文名稱。
僅回傳 JSON：{"edits":[{"path":"模組.py","old":"逐字匹配的唯一舊片段","new":"替換片段"}],"summary":"摘要"}。
修改現有檔案 old 必須逐字匹配且唯一；新增檔案 old 必須為空。只能編輯必要的 .py 檔案。
如果已有測試檔，可以沿用；如果新增功能，請增加有意義的 測*.py 或 test_*.py 測試。
不要把既有檔案當成新檔案。不要改動不相關程式。'''


def 執行命令(參數, 工作目錄=None, 逾時=120):
    環境 = os.environ.copy()
    環境.update(PYTHONIOENCODING='utf-8', PYTHONUTF8='1')
    return subprocess.run(參數, cwd=工作目錄, capture_output=True, text=True,
                          encoding='utf-8', errors='replace', env=環境, timeout=逾時)


def git(專案, *參數):
    return 執行命令(['git', *參數], 專案)


def 取已安裝套件清單():
    return sorted({套件.metadata.get('Name', 套件.name)
                   for 套件 in importlib.metadata.distributions()}, key=str.casefold)


def 檢查環境():
    print('Python:', sys.version.split()[0], sys.executable)
    print('Git:', shutil.which('git') or '未安裝')
    print('Ollama:', shutil.which('ollama') or '未安裝')
    try:
        with urllib.request.urlopen('http://127.0.0.1:11434/api/tags', timeout=5) as 回應:
            print('本機模型:', ', '.join(項['name'] for 項 in json.load(回應).get('models', [])))
    except Exception as 錯誤:
        print('Ollama 無法連線:', 錯誤)
    print('標準模組:', ', '.join(sorted(sys.stdlib_module_names)))
    print('第三方發行套件:', ', '.join(取已安裝套件清單()))
    print(f'單檔讀取 {單檔讀取上限} bytes；上下文原始碼 {原始碼總量上限} bytes；'
          f'修改後單檔 {單檔修改上限} bytes；每輪 {每輪編輯上限} 項；預設 4096 tokens。')


def 取得安全路徑(專案, 名稱):
    if not isinstance(名稱, str) or '\\' in 名稱 or ':' in 名稱:
        raise ValueError('不合法路徑')
    路徑 = PurePosixPath(名稱)
    if not 名稱 or 路徑.is_absolute() or 路徑.suffix != '.py' or any(
        部分 == '..' or 部分.startswith('.') or 部分 in ('venv', '__pycache__', 'node_modules')
        for 部分 in 路徑.parts):
        raise ValueError('不允許修改路徑：' + str(名稱))
    檔案 = (專案 / 名稱).resolve()
    if not 檔案.is_relative_to(專案) or 檔案.is_symlink():
        raise ValueError('路徑超出專案或是符號連結')
    return 檔案


def 擷取專案原始碼(專案):
    片段, 總量 = [], 0
    for 檔案 in sorted(專案.rglob('*.py')):
        try:
            名稱 = 檔案.relative_to(專案).as_posix()
            取得安全路徑(專案, 名稱)
            if 檔案.stat().st_size > 單檔讀取上限:
                continue
            文字 = f'\n### {名稱}\n{檔案.read_text(encoding="utf-8")}\n'
            大小 = len(文字.encode('utf-8'))
            if 總量 + 大小 > 原始碼總量上限:
                break
            片段.append(文字)
            總量 += 大小
        except (OSError, UnicodeError, ValueError):
            continue
    return ''.join(片段) or '(沒有可讀取的原始碼)'


def 詢問(訊息, 模型='qwen2.5-coder:3b', 上下文長度=4096):
# def 詢問(訊息, 模型='gemma3:4b', 上下文長度=4096):
# def 詢問(訊息, 模型='qwen3:4b', 上下文長度=4096):
    '''
    一、4G 顯存及 16G 內存與 Qwen2.5-Coder-3B 條件下，
        上下文長度 num_ctx 最佳是 4096，約 250–350 行程式碼。
    '''
    資料 = {'model': 模型, 'messages': 訊息, 'stream': False, 'format': 'json',
            'options': {'temperature': 0.1, 'num_ctx': 上下文長度, 'num_predict': 2600}}
    請求 = urllib.request.Request('http://127.0.0.1:11434/api/chat',
             json.dumps(資料, ensure_ascii=False).encode('utf-8'),
             {'Content-Type': 'application/json'})
    with urllib.request.urlopen(請求, timeout=600) as 回應:
        return json.loads(json.load(回應)['message']['content'])


def 取測試檔清單(專案):
    return sorted(set(專案.glob('測*.py')) | set(專案.glob('test_*.py')))


def 準備局部修改(專案, 方案, 需求=''):
    編輯 = 方案.get('edits') if isinstance(方案, dict) else None
    if not isinstance(編輯, list) or not 1 <= len(編輯) <= 每輪編輯上限:
        raise ValueError('edits 數量不合規')
    暫存 = {}
    for 項目 in 編輯:
        if not isinstance(項目, dict) or not all(isinstance(項目.get(鍵), str)
                                               for 鍵 in ('path', 'old', 'new')):
            raise ValueError('缺少 path、old、new')
        名稱, 舊, 新 = 項目['path'], 項目['old'], 項目['new']
        檔案 = 取得安全路徑(專案, 名稱)
        if 檔案 not in 暫存:
            暫存[檔案] = 檔案.read_text(encoding='utf-8') if 檔案.exists() else None
        原文 = 暫存[檔案]
        if 原文 is None:
            if 舊:
                raise ValueError('新增檔案 old 必須為空：' + 名稱)
            修改後 = 新
        else:
            if not 舊 or 原文.count(舊) != 1:
                raise ValueError('舊片段無法唯一匹配：' + 名稱)
            修改後 = 原文.replace(舊, 新, 1)
        if len(修改後.encode('utf-8')) > 單檔修改上限:
            raise ValueError('檔案超過修改上限：' + 名稱)
        compile(修改後, 名稱, 'exec')
        暫存[檔案] = 修改後
    有新測試 = any(檔案.name.startswith(('測', 'test_')) for 檔案 in 暫存)
    if not 有新測試 and not 取測試檔清單(專案):
        匹配 = re.search('「(.+?)」', 需求)
        新檔 = [檔案 for 檔案 in 暫存 if not 檔案.exists() and not 檔案.name.startswith(('測','test_'))]
        if 匹配 and ('印出' in 需求 or '輸出' in 需求) and len(新檔) == 1:
            程式檔 = 新檔[0]
            測試檔 = 專案 / ('測觀迎.py' if 程式檔.stem == '歡迎' else '測' + 程式檔.stem + '.py')
            測試內容 = (
                'import subprocess\nimport sys\nimport unittest\nfrom pathlib import Path\n\n'
                'class 測試程式輸出(unittest.TestCase):\n'
                '    def test_輸出內容(self):\n'
                f'        程式 = Path(__file__).resolve().parent / {程式檔.name!r}\n'
                '        結果 = subprocess.run([sys.executable, "-X", "utf8", str(程式)],\n'
                '            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15)\n'
                '        self.assertEqual(結果.returncode, 0, 結果.stderr)\n'
                f'        self.assertIn({匹配.group(1)!r}, 結果.stdout)\n')
            compile(測試內容, str(測試檔), 'exec')
            暫存[測試檔] = 測試內容
            print('已自動建立輸出測試：', 測試檔.name)
        else:
            raise ValueError('沒有既有測試，也沒有新測試；請模型提供 測*.py 或 test_*.py')
    return 暫存


def 嘗試函式改名(專案, 需求):
    匹配 = re.search(r'(?:修正|修改|更改|重命名).*?([^\s]+\.py).*?(?:函數|函式|方法).*?(?:名稱為|改為|命名為)\s*([^\s]+)', 需求)
    if not 匹配:
        return None
    檔案 = 取得安全路徑(專案, 匹配.group(1))
    新名稱 = 匹配.group(2)
    if not 檔案.exists() or not 新名稱.isidentifier():
        return None
    樹 = ast.parse(檔案.read_text(encoding='utf-8'))
    函式 = [節點 for 節點 in 樹.body if isinstance(節點, (ast.FunctionDef, ast.AsyncFunctionDef))]
    if len(函式) != 1:
        return None
    舊名稱 = 函式[0].name
    if 舊名稱 == 新名稱:
        return None
    暫存 = {}
    for 目標 in [檔案, *取測試檔清單(專案)]:
        原文 = 目標.read_text(encoding='utf-8')
        詞彙 = []
        for 詞 in tokenize.generate_tokens(io.StringIO(原文).readline):
            if 詞.type == tokenize.NAME and 詞.string == 舊名稱:
                詞 = 詞._replace(string=新名稱)
            詞彙.append(詞)
        新文 = tokenize.untokenize(詞彙)
        if 新文 != 原文:
            compile(新文, str(目標), 'exec')
            暫存[目標] = 新文
    print(f'AST 改名：{舊名稱} → {新名稱}；同步修改測試呼叫。')
    return 暫存


def 嘗試增加日期(專案, 需求):
    """簡單的「某檔案增加印出今日日期」以確定性局部修改處理。"""
    匹配 = re.search(r'([^\s]+\.py)', 需求)
    if not 匹配:
        return None
    其餘需求 = 需求.replace(匹配.group(1), '', 1)
    if not (any(詞 in 其餘需求 for 詞 in ('增加', '新增', '加入', '添加'))
            and any(詞 in 其餘需求 for 詞 in ('印出', '輸出', '顯示'))
            and any(詞 in 其餘需求 for 詞 in ('今日日期', '今天日期', '今天的日期', '今日的日期'))):
        return None
    檔案 = 取得安全路徑(專案, 匹配.group(1))
    原文 = 檔案.read_text(encoding='utf-8')
    樹 = ast.parse(原文)
    主區塊 = [節點 for 節點 in 樹.body if isinstance(節點, ast.If)
              and isinstance(節點.test, ast.Compare)
              and ast.unparse(節點.test) == "__name__ == '__main__'"]
    if len(主區塊) != 1:
        return None
    if 'date.today()' in 原文:
        raise ValueError('檔案已有今日日期輸出，請先檢查')
    行 = 原文.splitlines(keepends=True)
    區塊 = 主區塊[0]
    if not 區塊.body:
        return None
    最後 = 區塊.body[-1].end_lineno
    縮排 = ' ' * 區塊.body[0].col_offset
    if 行 and not 行[最後 - 1].endswith(('\n', '\r')):
        行[最後 - 1] += '\n'
    行.insert(最後, 縮排 + 'print(date.today())\n')
    新文 = 'from datetime import date\n' + ''.join(行)
    compile(新文, str(檔案), 'exec')
    測試檔 = 專案 / ('測' + 檔案.stem + '日期.py')
    if 測試檔.exists():
        raise ValueError('日期測試檔已存在，請先檢查：' + 測試檔.name)
    測試內容 = (
        'import unittest\nimport subprocess\nimport sys\n'
        'from datetime import date\nfrom pathlib import Path\n\n'
        'class 測試日期輸出(unittest.TestCase):\n'
        '    def test_今日日期(self):\n'
        f'        程式 = Path(__file__).resolve().parent / {檔案.name!r}\n'
        '        結果 = subprocess.run([sys.executable, "-X", "utf8", str(程式)], '
        'capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15)\n'
        '        self.assertEqual(結果.returncode, 0, 結果.stderr)\n'
        '        self.assertIn(str(date.today()), 結果.stdout)\n'
    )
    compile(測試內容, str(測試檔), 'exec')
    return {檔案: 新文, 測試檔: 測試內容}


def 修復測試檔引用(專案, 修改, 目標名稱):
    """只修復測試檔內指向已不存在 .py 的字串常數；納入同次 diff/還原。"""
    if not 目標名稱 or not (專案 / 目標名稱).is_file():
        return 修改
    for 測試檔 in 取測試檔清單(專案):
        if 測試檔 in 修改:
            continue
        原文 = 測試檔.read_text(encoding='utf-8')
        try:
            常數 = [節點.value for 節點 in ast.walk(ast.parse(原文))
                    if isinstance(節點, ast.Constant) and isinstance(節點.value, str)]
        except SyntaxError:
            continue
        舊檔名 = {值 for 值 in 常數 if 值.endswith('.py') and '/' not in 值
                  and '\\' not in 值 and not (專案 / 值).exists()}
        if len(舊檔名) != 1:
            continue
        舊名 = next(iter(舊檔名))
        # 僅修改確定不存在的檔案引用，不更動其他文字或程式邏輯。
        詞彙 = []
        for 詞 in tokenize.generate_tokens(io.StringIO(原文).readline):
            if 詞.type == tokenize.STRING:
                try:
                    if ast.literal_eval(詞.string) == 舊名:
                        詞 = 詞._replace(string=repr(目標名稱))
                except (ValueError, SyntaxError):
                    pass
            詞彙.append(詞)
        新文 = tokenize.untokenize(詞彙)
        if 新文 != 原文:
            compile(新文, str(測試檔), 'exec')
            修改[測試檔] = 新文
            print(f'修復既有測試引用：{測試檔.name}：{舊名} → {目標名稱}')
    return 修改


def 還原(備份):
    for 檔案, 原文 in 備份.items():
        if 原文 is None:
            檔案.unlink(missing_ok=True)
        else:
            檔案.write_bytes(原文)


def 單元測試(專案):
    from types import SimpleNamespace
    測試檔案 = 取測試檔清單(專案)
    if not 測試檔案:
        return SimpleNamespace(returncode=1, stdout='找不到測試檔', stderr='')
    輸出, 狀態 = [], 0
    for 檔案 in 測試檔案:
        結果 = 執行命令([sys.executable, '-X', 'utf8', '-m', 'unittest', 檔案.stem, '-v'], 專案, 90)
        文字 = 結果.stdout + '\n' + 結果.stderr
        輸出.append(文字)
        if 結果.returncode or 'Ran 0 tests' in 文字:
            狀態 = 結果.returncode or 1
    return SimpleNamespace(returncode=狀態, stdout='\n'.join(輸出), stderr='')


def 顯示修改差異(專案, 修改, 備份):
    名稱 = [檔案.relative_to(專案).as_posix() for 檔案 in 修改]
    差異 = git(專案, '-c', 'core.quotePath=false', 'diff', '--', *名稱).stdout
    for 檔案, 文字 in 修改.items():
        if 備份[檔案] is None:
            差異 += ''.join(difflib.unified_diff([], 文字.splitlines(True),
                fromfile='/dev/null', tofile=檔案.relative_to(專案).as_posix()))
    print('\n修改差異：\n' + 差異[:18000])
    return 名稱


def 嘗試檔案改名(專案, 需求, 自動確認=False):
    """明確的檔案改名，不交給語言模型猜測程式碼修改。"""
    匹配 = re.fullmatch(r'\s*([^\s]+\.py)\s*(?:改為|更名為|重新命名為|重命名為)\s*([^\s]+\.py)\s*', 需求)
    if not 匹配:
        return None
    舊名稱, 新名稱 = 匹配.groups()
    舊檔 = 取得安全路徑(專案, 舊名稱)
    新檔 = 取得安全路徑(專案, 新名稱)
    if not 舊檔.is_file() or 新檔.exists():
        raise ValueError('原檔不存在，或目標檔名已存在')
    # 保留既有測試，並同步調整其檔名引用與模組 import。
    備份 = {}
    for 測試檔 in 取測試檔清單(專案):
        原文 = 測試檔.read_text(encoding='utf-8')
        新文 = 原文.replace(舊名稱, 新名稱)
        舊模組, 新模組 = Path(舊名稱).stem, Path(新名稱).stem
        if 舊模組 != 新模組:
            詞彙 = []
            for 詞 in tokenize.generate_tokens(io.StringIO(新文).readline):
                if 詞.type == tokenize.NAME and 詞.string == 舊模組:
                    詞 = 詞._replace(string=新模組)
                詞彙.append(詞)
            新文 = tokenize.untokenize(詞彙)
        if 新文 != 原文:
            compile(新文, str(測試檔), 'exec')
            備份[測試檔] = 測試檔.read_bytes()
    # 顯示預計的檔名異動；不更改程式內容。
    print(f'檔案改名：{舊名稱} → {新名稱}（程式內容保持不變）')
    if 備份:
        print('同步調整測試引用：', ', '.join(檔案.name for 檔案 in 備份))
    if not 自動確認 and input('確認檔案改名並執行測試？[y/N] ').strip().lower() != 'y':
        print('已取消，沒有修改')
        return 1
    已改名 = False
    try:
        舊檔.rename(新檔)
        已改名 = True
        for 測試檔 in 備份:
            文字 = 備份[測試檔].decode('utf-8').replace(舊名稱, 新名稱)
            if Path(舊名稱).stem != Path(新名稱).stem:
                詞彙 = []
                for 詞 in tokenize.generate_tokens(io.StringIO(文字).readline):
                    if 詞.type == tokenize.NAME and 詞.string == Path(舊名稱).stem:
                        詞 = 詞._replace(string=Path(新名稱).stem)
                    詞彙.append(詞)
                文字 = tokenize.untokenize(詞彙)
            測試檔.write_text(文字, encoding='utf-8')
        結果 = 單元測試(專案)
        print(結果.stdout[-9000:])
        if 結果.returncode or 'Ran 0 tests' in 結果.stdout:
            raise RuntimeError('單元測試未通過，已取消改名')
        加入 = git(專案, 'add', '-A', '--', 舊名稱, 新名稱,
                    *(檔案.relative_to(專案).as_posix() for 檔案 in 備份))
        if 加入.returncode:
            raise RuntimeError(加入.stderr)
        提交 = git(專案, '-c', 'core.quotePath=false', '-c', 'user.name=Local Coder', '-c',
                   'user.email=local-coder@localhost', 'commit', '-m', f'AI: {需求[:70]}')
        if 提交.returncode:
            raise RuntimeError(提交.stderr)
        print('測試通過並提交 Git：\n' + 提交.stdout)
        return 0
    except Exception as 錯誤:
        print('檔案改名失敗：', 錯誤)
        if 已改名 and 新檔.exists():
            新檔.rename(舊檔)
        for 測試檔, 原文 in 備份.items():
            測試檔.write_bytes(原文)
        git(專案, 'reset', '--quiet')
        return 2


def 主程式():
    解析器 = argparse.ArgumentParser(description='碼農：本機中文 Python 開發助手')
    解析器.add_argument('需求', nargs='?')
    解析器.add_argument('--project', default='.')
    解析器.add_argument('--model', default=預設模型)
    解析器.add_argument('--ctx', type=int, default=4096)
    解析器.add_argument('--retries', type=int, default=3)
    解析器.add_argument('--version', action='version', version=f'碼農 {版本}：{__file__}')
    解析器.add_argument('--check', action='store_true')
    解析器.add_argument('--yes', action='store_true')
    參數 = 解析器.parse_args()
    if 參數.check:
        檢查環境()
        return 0
    if not 參數.需求:
        解析器.error('請提供中文需求或 --check')
    if not 1024 <= 參數.ctx <= 8192:
        解析器.error('--ctx 必須在 1024 至 8192 之間')
    專案 = Path(參數.project).expanduser().resolve()
    專案.mkdir(parents=True, exist_ok=True)
    if not (專案 / '.git').is_dir() and git(專案, 'init').returncode:
        解析器.error('Git 初始化失敗')
    排除檔 = 專案 / '.git' / 'info' / 'exclude'
    if 排除檔.parent.is_dir():
        內容 = 排除檔.read_text(encoding='utf-8', errors='replace') if 排除檔.exists() else ''
        if '__pycache__/' not in 內容:
            with 排除檔.open('a', encoding='utf-8') as 串流:
                串流.write('\n__pycache__/\n*.pyc\n')
    # 允許不相關的未提交檔案存在，但絕不覆寫它們或混入 AI commit。
    暫存區 = git(專案, 'diff', '--cached', '--name-only')
    if 暫存區.returncode or 暫存區.stdout.strip():
        解析器.error('Git 暫存區已有變更，請先 commit 或 unstage，避免混入 AI 提交')
    變更清單 = git(專案, '-c', 'core.quotePath=false', 'diff', '--name-only')
    未追蹤清單 = git(專案, '-c', 'core.quotePath=false', 'ls-files', '--others', '--exclude-standard')
    if 變更清單.returncode or 未追蹤清單.returncode:
        解析器.error('無法檢查 Git 工作目錄')
    受保護路徑 = set(變更清單.stdout.splitlines()) | set(未追蹤清單.stdout.splitlines())
    if 受保護路徑:
        print('注意：專案存在未提交或未追蹤檔案；僅允許 AI 修改不衝突的檔案。')
        print('Git 狀態：\n' + git(專案, '-c', 'core.quotePath=false',
                                     'status', '--short', '--untracked-files=all').stdout)
    # 檔案改名涉及原檔，若原檔未提交，先要求使用者保存。
    改名要求 = re.fullmatch(r'\s*([^\s]+\.py)\s*(?:改為|更名為|重新命名為|重命名為)\s*([^\s]+\.py)\s*', 參數.需求)
    if 改名要求 and 改名要求.group(1) in 受保護路徑:
        解析器.error('原檔有未提交或未追蹤變更，請先提交後再改名')
    改名結果 = 嘗試檔案改名(專案, 參數.需求, 參數.yes)
    if 改名結果 is not None:
        return 改名結果
    指定檔案 = re.search(r'([^\s「」]+\.py)', 參數.需求)
    目標名稱 = 指定檔案.group(1) if 指定檔案 else None
    if 目標名稱 and not (專案 / 目標名稱).is_file():
        解析器.error('需求指定的檔案不存在：' + 目標名稱)
    if 目標名稱 and 目標名稱 in 受保護路徑:
        解析器.error('指定檔案有未提交變更，請先 commit：' + 目標名稱)
    訊息 = [{'role':'system','content':系統提示}, {'role':'user',
             'content':'需求：' + 參數.需求 + '\n已安裝套件：' + ', '.join(取已安裝套件清單())[:4500] +
             '\n現有程式：' + 擷取專案原始碼(專案)}]
    for 輪次 in range(max(1, min(參數.retries, 8))):
        備份 = None
        try:
            print(f'第 {輪次+1} 輪：產生局部修改...')
            修改 = 嘗試增加日期(專案, 參數.需求)
            if 修改 is None:
                修改 = 嘗試函式改名(專案, 參數.需求)
            if 修改 is None:
                方案 = 詢問(參數.model, 訊息, 參數.ctx)
                修改 = 準備局部修改(專案, 方案, 參數.需求)
            if 目標名稱:
                非目標 = [檔案.relative_to(專案).as_posix() for 檔案 in 修改
                          if 檔案.relative_to(專案).as_posix() != 目標名稱
                          and not 檔案.name.startswith(('測', 'test_'))]
                if 非目標:
                    raise ValueError('需求指定修改 ' + 目標名稱 +
                                     '，但模型輸出其他程式檔：' + ', '.join(非目標))
            if 目標名稱:
                修改 = 修復測試檔引用(專案, 修改, 目標名稱)
            衝突 = [檔案.relative_to(專案).as_posix() for 檔案 in 修改
                    if 檔案.relative_to(專案).as_posix() in 受保護路徑]
            if 衝突:
                raise ValueError('拒絕覆寫未提交或未追蹤檔案：' + ', '.join(衝突))
            備份 = {檔案: 檔案.read_bytes() if 檔案.exists() else None for 檔案 in 修改}
            for 檔案, 文字 in 修改.items():
                檔案.parent.mkdir(parents=True, exist_ok=True)
                檔案.write_text(文字, encoding='utf-8')
            名稱 = 顯示修改差異(專案, 修改, 備份)
            if not 參數.yes and input('確認並執行測試？[y/N] ').strip().lower() != 'y':
                還原(備份)
                print('已取消並還原')
                return 1
            結果 = 單元測試(專案)
            回饋 = (結果.stdout + '\n' + 結果.stderr)[-9000:]
            print(回饋)
            if 結果.returncode == 0 and 'Ran ' in 回饋 and 'Ran 0 tests' not in 回饋:
                加入 = git(專案, 'add', '--', *名稱)
                if 加入.returncode:
                    raise RuntimeError(加入.stderr)
                提交 = git(專案, '-c', 'core.quotePath=false', '-c', 'user.name=Local Coder', '-c',
                         'user.email=local-coder@localhost', 'commit', '-m', 'AI: ' + 參數.需求[:70])
                if 提交.returncode:
                    raise RuntimeError(提交.stderr)
                print('測試通過並提交 Git：\n' + 提交.stdout)
                return 0
            還原(備份)
            備份 = None
            回饋 = '測試失敗：\n' + 回饋
        except Exception as 錯誤:
            if 備份 is not None:
                還原(備份)
            回饋 = f'{type(錯誤).__name__}: {錯誤}'
            print(回饋)
        git(專案, 'reset', '--quiet')
        訊息.append({'role':'user','content':回饋[-6000:] + '\n請依原始檔案精確產生 edits：' + 擷取專案原始碼(專案)})
    print('未通過測試，沒有提交')
    return 2


def 取蟒骨架(程式檔) -> str:
    import ast
    from pathlib import Path
    程式碼 = Path(程式檔).read_text('utf8')
    樹 = ast.parse(程式碼)
    骨架列表 = []
    for 節點 in 樹.body:
        if isinstance(節點, (ast.Import, ast.ImportFrom)):
            骨架列表.append(ast.unparse(節點))
        elif isinstance(節點, ast.FunctionDef):
            參數 = ast.unparse(節點.args)
            說明 = ast.get_docstring(節點)
            骨架列表.append(f"def {節點.name}({參數}):  # {說明 or ''}")
        elif isinstance(節點, ast.ClassDef):
            骨架列表.append(f"class {節點.name}:")
            for 子節點 in 節點.body:
                if isinstance(子節點, ast.FunctionDef):
                    參數 = ast.unparse(子節點.args)
                    說明 = ast.get_docstring(子節點)
                    骨架列表.append(f"    def {子節點.name}({參數}):  # {說明 or ''}")
    return "\n".join(骨架列表)

def 取蟒函數源碼(檔案路徑: str | Path, 函數名稱: str) -> str:
    """從指定的 .py 檔案中，取出特定函數（含裝飾器）的完整原始碼字串。"""
    import ast
    from pathlib import Path

    原始碼 = Path(檔案路徑).read_text(encoding="utf-8")
    程式碼行 = 原始碼.splitlines()
    語法樹 = ast.parse(原始碼, filename=str(檔案路徑))

    目標類別, _, 目標函數 = 函數名稱.rpartition(".")

    for 節點 in ast.walk(語法樹):
        # 若指定了「類別名.方法名」，先定位到該類別節點
        if 目標類別:
            if isinstance(節點, ast.ClassDef) and 節點.name == 目標類別:
                for 子節點 in 節點.body:
                    if isinstance(子節點, (ast.FunctionDef, ast.AsyncFunctionDef)) and 子節點.name == 目標函數:
                        return _切出節點源碼(程式碼行, 子節點)
        # 否則直接比對函數名稱（涵蓋頂層函數與類別內方法）
        else:
            if isinstance(節點, (ast.FunctionDef, ast.AsyncFunctionDef)) and 節點.name == 目標函數:
                return _切出節點源碼(程式碼行, 節點)

    raise ValueError(f"在「{檔案路徑}」中找不到函數：{函數名稱}")

def _切出節點源碼(程式碼行: list[str], 節點: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    # 若有裝飾器，起始行從第一個裝飾器開始算起
    起始行 = 節點.decorator_list[0].lineno if 節點.decorator_list else 節點.lineno
    結束行 = 節點.end_lineno
    return "\n".join(程式碼行[起始行 - 1 : 結束行])

def 諮詢(源碼, 程式語言='python'):
    m  = f'\n\n```{程式語言}\n\n{源碼}```\n\n'
    m += f'妳是 {程式語言} 程式員，請以300個繁體中文字條列說明上述程式邏輯、潛在錯誤、例外風險、效能瓶頸及改善建議'
    訊息 = [{'role':'user',
             'content':m}]
    return 展開字典(詢問(訊息))

def 草擬函數(名稱, 需求, 程式語言='python'):
    m = f'妳是 {程式語言} 程式員，請寫出滿足「{需求}」之{程式語言}程式碼，並包裝至函數內，其名稱為{名稱}'
    訊息 = [{'role':'user',
             'content':m}]
    return 詢問(訊息)['code']

def 草擬程式碼(需求, 程式語言='python'):
    m = f'妳是 {程式語言} 程式員，請寫出「{需求}」之{程式語言}程式碼'
    訊息 = [{'role':'user',
             'content':m}]
    print(訊息)
    m = 詢問(訊息)
    print(m)
    return m['code']

def 展開字典(json_dict):
    result = ''
    for i, (key, value) in enumerate(json_dict.items(), start=1):
        result += f'{i}. {key}: {value}\n'
    return result

if __name__ == '__main__':
    sys.exit(主程式())
