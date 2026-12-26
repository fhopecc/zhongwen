"""日文離線分詞、假名與 JMdict_e.gz 英文詞義查詢。"""
from functools import lru_cache
from pathlib import Path
import gzip
from contextlib import closing
import time
import os
import sqlite3
import tempfile
import importlib
import subprocess
import sys
import functools

def _jaconv():
    return importlib.import_module("jaconv")

日文辭典路徑 = Path.home() / "jmdict.sqlite3"
預設JMdict來源 = Path(__file__).resolve().parent / "resource" / "JMdict_e.gz"

def 設定環境(來源檔=預設JMdict來源, 資料庫=日文辭典路徑, 重新建立=False):
    """安裝必要套件並建立離線 JMdict 辭典；已存在時預設不重建。"""
    套件 = ["jaconv", "sudachipy", "sudachidict_full", "lxml"]
    print("安裝日文處理套件：" + ", ".join(套件), flush=True)
    subprocess.run([sys.executable, "-m", "pip", "install", *套件], check=True)
    importlib.invalidate_caches()
    _分詞器.cache_clear()
    # 立即驗證分詞辭典可載入，避免安裝成功但執行時才出錯。
    _分詞器()
    來源檔, 資料庫 = Path(來源檔), Path(資料庫)
    if 資料庫.is_file() and not 重新建立:
        print(f"日文辭典已存在，略過匯入：{資料庫}")
        return 資料庫
    if not 來源檔.is_file():
        raise FileNotFoundError(
            f"找不到 JMdict 原始檔：{來源檔}\n"
            "請先將 JMdict_e.gz 放入 zhongwen/resource/ 目錄。")
    return 建立日文辭典(來源檔, 資料庫)

@lru_cache(maxsize=1)
def _分詞器():
    from sudachipy import dictionary
    return dictionary.Dictionary(dict="full").create()

def 日文分詞(文字: str, 模式="C", 詳細=False):
    from sudachipy import tokenizer
    模式表 = {"A": tokenizer.Tokenizer.SplitMode.A,
              "B": tokenizer.Tokenizer.SplitMode.B,
              "C": tokenizer.Tokenizer.SplitMode.C}
    if 模式 not in 模式表:
        raise ValueError("模式必須為 A、B 或 C")
    結果 = _分詞器().tokenize(文字, 模式表[模式])
    if not 詳細:
        return [詞.surface() for 詞 in 結果]
    return [{"詞彙": 詞.surface(), "原形": 詞.dictionary_form(),
             "假名": _jaconv().kata2hira(詞.reading_form()),
             "詞性": 詞.part_of_speech()[0],
             "起點": 詞.begin(), "終點": 詞.end()} for 詞 in 結果]


def 取假名(文字: str, 片假名=False):
    讀音 = "".join(詞.reading_form() for 詞 in _分詞器().tokenize(文字))
    return 讀音 if 片假名 else _jaconv().kata2hira(讀音)


def 建立日文辭典(來源檔=預設JMdict來源, 資料庫=日文辭典路徑):
    """匯入 JMdict_e.gz（或 XML），完成後原子替換資料庫。"""
    from lxml import etree
    來源檔, 資料庫 = Path(來源檔), Path(資料庫)
    if not 來源檔.is_file():
        raise FileNotFoundError(來源檔)
    資料庫.parent.mkdir(parents=True, exist_ok=True)
    fd, 暫存名稱 = tempfile.mkstemp(prefix="jmdict_", suffix=".sqlite3", dir=資料庫.parent)
    os.close(fd)
    暫存 = Path(暫存名稱)
    數量 = 0
    try:
        with closing(sqlite3.connect(暫存)) as db:
            # closing 確保 Windows 改名之前關閉 SQLite 連線。
            db.executescript("""
                CREATE TABLE entry (id INTEGER PRIMARY KEY);
                CREATE TABLE form (entry_id INTEGER NOT NULL, text TEXT NOT NULL,
                                   reading INTEGER NOT NULL);
                CREATE TABLE gloss (entry_id INTEGER NOT NULL, sense_no INTEGER NOT NULL,
                                    lang TEXT NOT NULL, text TEXT NOT NULL);
                CREATE TABLE reading_restr (entry_id INTEGER NOT NULL, reading TEXT NOT NULL,
                                           kanji TEXT NOT NULL);
                CREATE TABLE sense_restr (entry_id INTEGER NOT NULL, sense_no INTEGER NOT NULL,
                                         kind TEXT NOT NULL, text TEXT NOT NULL);
            """)
            開啟 = gzip.open if 來源檔.suffix.lower() == ".gz" else open
            with 開啟(來源檔, "rb") as f:
                context = etree.iterparse(f, events=("end",), tag="entry",
                                          load_dtd=True, resolve_entities=True,
                                          no_network=True, huge_tree=True)
                for _, entry in context:
                    seq = entry.findtext("ent_seq")
                    if seq:
                        eid = int(seq)
                        db.execute("INSERT INTO entry VALUES (?)", (eid,))
                        for item in entry.findall("k_ele"):
                            text = item.findtext("keb")
                            if text:
                                db.execute("INSERT INTO form VALUES (?,?,0)", (eid, text))
                        for item in entry.findall("r_ele"):
                            reading = item.findtext("reb")
                            if reading:
                                db.execute("INSERT INTO form VALUES (?,?,1)", (eid, reading))
                                for restriction in item.findall("re_restr"):
                                    if restriction.text:
                                        db.execute("INSERT INTO reading_restr VALUES (?,?,?)",
                                                   (eid, reading, restriction.text))
                        for i, sense in enumerate(entry.findall("sense"), 1):
                            for kind, tag in (("kanji", "stagk"), ("reading", "stagr")):
                                for restriction in sense.findall(tag):
                                    if restriction.text:
                                        db.execute("INSERT INTO sense_restr VALUES (?,?,?,?)",
                                                   (eid, i, kind, restriction.text))
                            for gloss in sense.findall("gloss"):
                                lang = gloss.get("{http://www.w3.org/XML/1998/namespace}lang", "eng")
                                if gloss.text:
                                    db.execute("INSERT INTO gloss VALUES (?,?,?,?)",
                                               (eid, i, lang, gloss.text))
                        數量 += 1
                        if 數量 % 10000 == 0:
                            db.commit()
                            print(f"已匯入 {數量:,} 筆")
                    entry.clear()
                    while entry.getprevious() is not None:
                        del entry.getparent()[0]
            db.executescript("""
                CREATE INDEX idx_form_text ON form(text);
                CREATE INDEX idx_form_entry ON form(entry_id);
                CREATE INDEX idx_gloss_entry ON gloss(entry_id,lang);
                CREATE INDEX idx_read_restr ON reading_restr(entry_id,reading);
                CREATE INDEX idx_sense_restr ON sense_restr(entry_id,sense_no);
            """)
            db.commit()
        # Windows 上可能有短暫的防毒掃描或檔案索引鎖定。
        for 次數 in range(5):
            try:
                os.replace(暫存, 資料庫)
                break
            except PermissionError:
                if 次數 == 4:
                    raise
                time.sleep(1)
    except Exception:
        # 保留已建立的暫存資料庫，以便在 Windows 解除鎖定後恢復。
        print(f"匯入未完成，暫存資料庫保留於：{暫存}")
        raise
    查日文詞義.cache_clear()
    print(f"完成：{數量:,} 筆，{資料庫}")
    return 資料庫


@lru_cache(maxsize=4096)
def 查日文詞義(詞彙: str, 假名: str = "", 資料庫=None) -> str:
    """JMdict 英文釋義；讀音及詞義限制用於排除不適用的義項。"""
    path = Path(資料庫) if 資料庫 else 日文辭典路徑
    if not path.is_file():
        raise FileNotFoundError(f"尚未建立日文辭典：{path}")
    假名 = _jaconv().kata2hira(假名)
    with sqlite3.connect(path) as db:
        db.row_factory = sqlite3.Row
        candidates = db.execute("SELECT DISTINCT entry_id FROM form WHERE text=?", (詞彙,)).fetchall()
        results = []
        for candidate in candidates:
            eid = candidate[0]
            readings = [r[0] for r in db.execute("SELECT text FROM form WHERE entry_id=? AND reading=1", (eid,))]
            if 假名 and not any(_jaconv().kata2hira(r) == 假名 for r in readings):
                continue
            if 假名:
                relevant = [r for r in readings if _jaconv().kata2hira(r) == 假名]
                if any(db.execute("SELECT 1 FROM reading_restr WHERE entry_id=? AND reading=? LIMIT 1", (eid,r)).fetchone() and
                       not db.execute("SELECT 1 FROM reading_restr WHERE entry_id=? AND reading=? AND kanji=?", (eid,r,詞彙)).fetchone()
                       for r in relevant):
                    continue
            for row in db.execute("SELECT sense_no,text FROM gloss WHERE entry_id=? AND lang='eng' ORDER BY sense_no", (eid,)):
                sense_no, meaning = row
                restrictions = db.execute("SELECT kind,text FROM sense_restr WHERE entry_id=? AND sense_no=?", (eid,sense_no)).fetchall()
                kanji_restr = [r[1] for r in restrictions if r[0] == 'kanji']
                reading_restr = [r[1] for r in restrictions if r[0] == 'reading']
                if kanji_restr and 詞彙 not in kanji_restr:
                    continue
                if reading_restr and 假名 and not any(_jaconv().kata2hira(r) == 假名 for r in reading_restr):
                    continue
                if meaning not in results:
                    results.append(meaning)
    return "; ".join(results[:8]) if results else "Dictionary entry not found"

@functools.cache
def 召日文教師():
    from zhongwen.偶 import 日文教師
    return 日文教師()

def _查游標日文詞(文字: str, 位置: int) -> dict:
    """
    一、如有顯卡則傳回整行文法解說，無則傳回日文詞。
    二、位置係 Python 字元索引，非 UTF-8 位元組索引。
    """
    from sudachipy import tokenizer
    from zhongwen.偶 import 是否有顯示卡
    教師 = 召日文教師()
    if 是否有顯示卡():
        r = 教師.問(文字)
        return {"詞彙": r, "原形": "", "假名": "",
                "詞性": "",
                "字義": ""}
    if not 0 <= 位置 < len(文字):
        return {}
    for 詞 in _分詞器().tokenize(文字, tokenizer.Tokenizer.SplitMode.C):
        if 詞.begin() <= 位置 < 詞.end():
            原形 = 詞.dictionary_form()
            假名 = _jaconv().kata2hira(詞.reading_form())
            return {"詞彙": 詞.surface(), "原形": 原形, "假名": 假名,
                    "詞性": 詞.part_of_speech()[0],
                    "字義": 查日文詞義(原形, 假名)}
    return {}

def 查游標日文詞(文字: str, 位置: int) -> dict:
    import traceback
    from pathlib import Path

    try:
        return _查游標日文詞(文字, 位置)

    except Exception:
        錯誤 = traceback.format_exc()

        紀錄檔 = Path.home() / "vim_japanese_error.log"

        with 紀錄檔.open("a", encoding="utf-8") as f:
            f.write("\n========== 日文查詢錯誤 ==========\n")
            f.write(f"文字：{文字!r}\n")
            f.write(f"位置：{位置!r}\n")
            f.write(錯誤)

        raise


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="建立離線 JMdict SQLite 或查詢日文")
    parser.add_argument("--import-jmdict", dest="source", nargs="?", const=str(預設JMdict來源),
                        help="匯入 JMdict；省略路徑時使用 zhongwen/resource/JMdict_e.gz")
    parser.add_argument("--setup", action="store_true", help="安裝套件並建立日文辭典（若已存在則略過）")
    parser.add_argument("--word", help="查詢日文詞")
    parser.add_argument("--reading", default="", help="假名讀音")
    args = parser.parse_args()
    if args.setup:
        設定環境()
    if args.source:
        建立日文辭典(args.source)
    if args.word:
        print(f"{args.word}【{取假名(args.word)}】\n{查日文詞義(args.word, args.reading)}")
    if not args.setup and not args.source and not args.word:
        parser.print_help()
    r = 查游標日文詞('科学・宗教などときわめて幅の広い方であって、', 0)
