from lark import Lark, Transformer
from pathlib import Path
import logging
logger = logging.getLogger(Path(__file__).stem)

TITLE = -1
PROPOSER = -2
EVENTS = -3

def get_doc_text(doc):
    "取得舊版 Word 檔案 .doc 內文"
    import win32com.client as win32
    import os
    import pyperclip

    # 啟動 Word 應用程式
    word = win32.gencache.EnsureDispatch('Word.Application')
    word.Visible = False  # 讓 Word 在背景執行
    try:
        # 打開文件
        doc = word.Documents.Open(str(doc))
        return f"源檔：{doc}\n{doc.Content.Text}"
    except Exception as e:
        print(f"發生錯誤：{e}")
    finally:
        # 關閉文件和 Word 程式，確保資源被釋放
        if 'doc' in locals() and doc:
            doc.Close(False)  # False 表示不儲存變更
        word.Quit()
        
def 列印(docs):
    from collections.abc import Iterable 
    import win32com.client as win32
    from collections.abc import Iterable 
    if isinstance(docs, str) or not isinstance(docs, Iterable):
        docs = [docs]
    word = win32.Dispatch("Word.Application")
    for docfile in docs:
        print(f'列印{docfile}')
        doc = word.Documents.Open(docfile)
        doc.PrintOut()
        doc.Close(False)
    word.Quit()

def read_docx(docx) -> str:
    '讀取 docx 之文字'
    from docx import Document
    docx = Document(docx)
    return "\n".join([p.text for p in docx.paragraphs])

def fread_docx(doc):
    from file import 最新符合檔 
    doc = 最新符合檔(Path("D:\\g"), f"**/*{doc}*.docx")
    return read_docx(doc)

def 轉換游標標號層次(層級):
    '游標處符合模式字串，否傳回None'
    import vim
    cb = vim.current.buffer
    l = vim.current.window.cursor[0] - 1
    line = cb[l]
    line = 設定標號層次(層級, line)
    cb[l] = line

def 游標模式替換(模式, 替換函式):
    '游標處符合模式字串，否傳回None'
    import vim
    import re
    cb = vim.current.buffer
    _a, l, c, _a, _a = map(lambda s: int(s)-1, vim.eval('getcursorcharpos()'))
    line = cb[l] 
    p = re.compile(模式)
    i = 0
    while m:=p.search(line, i):
        if m.start() <= c < m.end():
            替換 = 替換函式(m[0]) 
            cb[l] = line[:m.start()] + 替換 + line[m.end():]
            return [m.group(0), m.start(), m.end(), line, cb, l]
        i = m.end()+1
    raise ValueError(f'游標處無此模式，模式:{模式}，游標:{c}，行:{line}')

def 轉文字檔(源檔):
    from pathlib import Path
    import os
    output_txt = Path(源檔).with_suffix('.txt')
    if output_txt.exists():
        logger.info(f'{源檔} 已轉錄文字至 {output_txt}')
        return output_txt
    text = 轉錄文字(源檔) 
    output_txt.write_text(text, encoding='utf8') 
    logger.info(f'{源檔} -> {output_txt}')
    return output_txt

def 複製文字(檔):
    '複製文字至剪貼簿'
    from pathlib import Path
    import clipboard
    檔 = Path(檔)  
    if 檔.suffix == '.docx':
        clipboard.copy(read_docx(檔))
    else:     
        with open(檔, 'r', encoding='utf8') as f:
            clipboard.copy(f.read())
    print(clipboard.paste())

def 設定環境():
    from zhongwen.winman import 增加檔案右鍵選單功能, 建立傳送到項目, where
    from shutil import copy
    import sys

    # cmd =  f'"{sys.executable}" -m zhongwen.office_document --print %* && pause'
    # 建立傳送到項目('列印微軟文件', cmd)

    # cmd =  f'"{sys.executable}" -m zhongwen.office_document --to_xlsx %* && pause'
    # 建立傳送到項目('2xlsx', cmd)

    cmd = f'{sys.executable} -m zhongwen.office_document --doc2pdf "%1"' 
    增加檔案右鍵選單功能('2pdf', cmd, 'Word.Document.8')  # .doc
    增加檔案右鍵選單功能('2pdf', cmd, 'Word.Document.12') # .docx

    cmd = f'{sys.executable} -m zhongwen.office_document --doc2docx "%1"' 
    增加檔案右鍵選單功能('2docx', cmd, 'Word.Document.8')

    cmd = f'{sys.executable} -m zhongwen.office_document --copy_text "%1"' 
    增加檔案右鍵選單功能('複製文字', cmd, 'Word.Document.8') # .docx
    增加檔案右鍵選單功能('複製文字', cmd, 'Word.Document.12') # .docx

    # cmd = f'{sys.executable} -m zhongwen.office_document --save_highlight "%1"' 
    # 增加檔案右鍵選單功能('另存醒目文字', cmd, 'Word.Document.8') # .docx
    # 增加檔案右鍵選單功能('另存醒目文字', cmd, 'Word.Document.12') # .docx
    
    cmd = f'{sys.executable} -m zhongwen.office_document --md2docx "%1" && pause' 

    # 增加檔案右鍵選單功能('markdown2docx', cmd, '.md') # .docx
    # gvim = where('gvim')[-1]
    # cmd = rf'"{gvim}" "%1"' 
    # 增加檔案右鍵選單功能('open', cmd, '.md') # .docx

def setup_normal_dotm_dir():
    '設定 resource 為 Word 預設範本資料夾'
    import winreg
    import os

    # Normal.dotm 的資料夾
    target_path = Path(__file__).parent / 'resource'

    # 支援的 Office 版本（16.0=Office 2016/2019/2021/365，15.0=2013，14.0=2010）
    office_versions = ["16.0", "15.0", "14.0"]

    # 依序檢查目前版本
    found_version = None
    for version in office_versions:
        reg_path = fr"Software\Microsoft\Office\{version}\Word\Options"
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg_path, 0, winreg.KEY_ALL_ACCESS) as key:
                found_version = version
                break
        except FileNotFoundError:
            continue

    if found_version:
        reg_path = fr"Software\Microsoft\Office\{found_version}\Word\Options"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg_path, 0, winreg.KEY_ALL_ACCESS) as key:
            winreg.SetValueEx(key, "USER TEMPLATES", 0, winreg.REG_SZ, str(target_path))
        print(f"已將 Word Normal.dotm 目錄設定為：{target_path}")
        print("請重新啟動 Word 後生效。")
    else:
        print("未找到已安裝的 Office Word 版本，請確認 Office 是否已安裝。")

def 合併文件(文件集, 合併文件檔=None, 文件以換頁符號分隔=True):
    '合併微軟辦公室文件(Word)，僅副檔名為 docx 者。' 
    from docxcompose.composer import Composer
    from docx import Document
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    from pathlib import Path
    文件集 = sorted(文件集)

    if not 合併文件檔:
        合併文件檔 = Path(文件集[0]).parent / '合併文件.docx'
    
    input_paths = 文件集
    # Create a new document based on the first input document
    merged_document = Document(input_paths[0])
    composer = Composer(merged_document)

    def 插入換頁符號(document):
        # Create a page break element
        page_break = OxmlElement('w:br')
        page_break.set(qn('w:type'), 'page')
        # Add the page break to the last paragraph
        document.paragraphs[-1]._p.append(page_break)

    for input_path in input_paths[1:]:
        if 文件以換頁符號分隔:
            插入換頁符號(merged_document)
        # Append each subsequent document
        composer.append(Document(input_path))

    # Save the merged document to the specified output path
    composer.save(str(合併文件檔))

def doc2docx(docs, outputdir=None):
    '微軟辦公室文件為 doc 格式者，轉成 docx 格式。'
    from collections.abc import Iterable 
    import comtypes.client
    import pypandoc
    import os
    if isinstance(docs, str) or not isinstance(docs, Iterable):
        docs = [docs]
    for doc in docs:
        input_path = str(doc)
        if outputdir:
            output_path = str(Path(outputdir) / Path(doc).with_suffix('.docx').name)
        else:
            output_path = str(Path(doc).with_suffix('.docx'))
        # Ensure the input file is a .doc file
        if not input_path.lower().endswith('.doc'):
            raise ValueError("Input file must be a .doc file")
        # Ensure the output file is a .docx file
        if not output_path.lower().endswith('.docx'):
            raise ValueError("Output file must be a .docx file")

        # Create a Word application object
        word = comtypes.client.CreateObject('Word.Application')
        word.Visible = False

        # Open the .doc file
        doc = word.Documents.Open(input_path)

        # Save the file as .docx
        doc.SaveAs(output_path, FileFormat=16)  # 16 corresponds to the wdFormatDocumentDefault format

        # Close the document and quit the application
        doc.Close()
        word.Quit()

def doc2pdf(words, output_dir=None):
    """
    一、轉換 doc/docx 至 PDF/A 標準檔案。
    二、不主動觸發更新，直接鎖定現有螢幕外觀並匯出，防止目錄洗掉或出錯。
    """
    from collections.abc import Iterable 
    from pathlib import Path
    import win32com.client
    import time
    
    if isinstance(words, str) or not isinstance(words, Iterable):
        words = [words]
        
    word = win32com.client.Dispatch('Word.Application')
    
    # 必須設為 True，讓 Word 完整載入前端排版引擎與印表機環境，確保表格列數與螢幕一致
    word.Visible = True 
    
    wdExportFormatPDF = 17 
    wdExportOptimizeForPrint = 0 
    wdPrintView = 3
    
    try:
        for w in words:
            w = Path(w).resolve()
            if not w.exists():
                logger.error(f"找不到原始檔案: {w}")
                continue
                
            if output_dir:
                pdf = Path(output_dir) / w.with_suffix('.pdf').name
            else:
                pdf = w.with_suffix('.pdf')
                
            pdf = pdf.resolve()
            
            # 開啟 Word 文件
            doc = word.Documents.Open(str(w))
            
            # 1. 強制設定為整頁模式（確保畫面渲染與手動開啟一致）
            word.ActiveWindow.View.Type = wdPrintView
            
            # 2. 強制進行重新分頁（這只計算頁碼邊界和表格高度，不主動去動目錄的功能變數）
            doc.Repaginate() 
            time.sleep(0.5) # 給排版引擎半秒鐘時間穩定版面
            
            # 3. 【關鍵】中斷現有目錄連結，將其固化為靜態文字
            # 避免重刷目錄發生「找不到目錄項目」錯誤
            for table in doc.TablesOfContents:
                table.Range.Fields.Unlink()
            
            # 4. 執行進階匯出 (PDF/A)
            doc.ExportAsFixedFormat(
                OutputFileName=str(pdf),
                ExportFormat=wdExportFormatPDF,
                OpenAfterExport=False,
                OptimizeFor=wdExportOptimizeForPrint,
                CreateBookmarks=0,              
                DocStructureTags=True,          # 包含文件結構標籤
                BitmapMissingFonts=True,        # 缺少字型時以點陣圖替代
                UseISO19005_1=True              # 強制符合 PDF/A 標準
            )
            
            # 5. 關閉文件（0 = 不儲存變更，確保 Word 檔維持原狀）
            doc.Close(SaveChanges=0)
            logger.info(f"{pdf.name}轉換完成！")
            return pdf
    except Exception as e:
        logger.error(f"{pdf.name}轉檔發生{e}")
    finally:
        word.Quit()

def 標題階層編號轉中文編號(標題):
    from zhongwen.number import 中文數字, 大寫中文數字
    import re
    s = 標題
    pat = r'((\d+.)*(\d+)[\t\s])(.*)'
    if m:=re.match(pat, s):
        階層 = m[1].count('.')
        編號 = m[3]
        內容 = m[4]
        if 階層==0:
            編號 = ''
        elif 階層==1:
            編號 = f'{大寫中文數字(編號)}、'
        elif 階層==2: 
            編號 = f'{中文數字(編號)}、'
        elif 階層==3: 
            編號 = f'({中文數字(編號)})'
        elif 階層==4: 
            編號 = f'{編號}.'
        elif 階層==5: 
            編號 = f'({編號})'
        return 編號 + 內容
    return s

def html2docx(html):
    from pathlib import Path
    import win32com.client
    import pypandoc
    import os
    output_path = "output.docx"
    html = Path(html)
    docx = html.with_suffix('.docx')
    pypandoc.convert_text(html.read_text(encoding='utf8'), "docx", format="html", outputfile=docx)
    logger.info(f'{html.name}已轉成{docx.name}！')
    return docx

def markdown2docx(md):
    from zhongwen.數 import 取中文數字, 取大寫中文數字
    from docx import Document
    from pathlib import Path
    import re
    import os
    md = Path(md)
    docx = Path(__file__).parent / md.with_suffix('.docx')
    temp = r'c:\GitHub\zhongwen\zhongwen\resource\審核報告範本.docx'
    cmd = f'pandoc -f markdown+east_asian_line_breaks -t docx '
    cmd += f'--reference-doc="{temp}" --number-sections '
    cmd += f'-o "{docx}" {md}'
    os.system(cmd)
    document = Document(str(docx))

    def 取中文階層編號(編號, 階層):
        if 階層==0:
            return ''
        elif 階層==1:
            return f'{取大寫中文數字(編號)}、'
        elif 階層==2: 
            return f'{取中文數字(編號)}、'
        elif 階層==3: 
            return f'({取中文數字(編號)})'
        elif 階層==4: 
            return f'{編號}.'
        elif 階層==5: 
            return f'({編號})'
        return 編號

    階層 = 0
    for paragraph in document.paragraphs:
        print(paragraph.style.name)
        if m:='Heading' in paragraph.style.name:
            runs = list(paragraph.runs)
            if len(runs) > 0 and (number_run:=runs[0]):
                text = number_run.text
                pat = r'^((\d+.)*(\d+))$'
                if m:=re.match(pat, text):
                    階層 = m[1].count('.')
                    編號 = 取中文階層編號(m[3], int(階層))
                    number_run.text = text.replace(m[1], 編號)
        if 'Normal' in paragraph.style.name or 'Body Text' in paragraph.style.name:
            if int(階層)>0:
                print(f'{階層} -> 內文{階層+1}')
                paragraph.style = f'內文{階層+1}'
    document.save(str(docx))
    os.system(f'start {docx}')

def 另存醒目文字(docx):
    from docx import Document
    from pathlib import Path
    docx = Path(docx)
    doc = Document(str(docx))

    highlighted_texts = []

    for para in doc.paragraphs:
        本段落前累積高亮區塊數 = len(highlighted_texts)
        for run in para.runs:
            if run.font.highlight_color:  
                highlighted_texts.append(run.text)
        if len(highlighted_texts) > 本段落前累積高亮區塊數:
            highlighted_texts.append('\n')

    highlighted_texts = ''.join(highlighted_texts )
    highlighted_texts = f'宣讀{highlighted_texts }'
    print(highlighted_texts)
    txt = docx.with_suffix('.txt')
    txt.write_text(highlighted_texts, encoding='utf8')

def to_xlsx(odses_or_pdfs):
    from collections.abc import Iterable 
    from pathlib import Path
    from zhongwen.pdf import to_excel as pdf2xlsx
    import pandas as pd
    import pyexcel as p
    odses = odses_or_pdfs
    if isinstance(odses, str) or not isinstance(odses, Iterable):
        odses = [odses]
    odses = [Path(ods) for ods in odses]
    for ods in odses:
        xlsx = ods.with_suffix('.xlsx')
        try:
            if ods.suffix == '.ods':
                p.save_book_as(file_name=str(ods), dest_file_name=str(xlsx))
            elif ods.suffix == '.pdf':
                pdf2xlsx(ods)
            logger.info(f"{ods.name}->{xlsx.name}")
        except Exception as e:
            logger.info(f"{ods.name}轉換失敗：{e}")

def to_docx(源檔, 輸出檔=None):
    """
    使用 Microsoft Word 將舊式 .doc 文件轉換為 .docx。

    參數
    ----
    源檔 : str | Path
        原始 .doc 文件。

    輸出檔 : str | Path | None
        指定輸出的 .docx 路徑。
        若未指定，預設輸出到原 .doc 所在目錄，
        檔名相同、副檔名改為 .docx。

    回傳
    ----
    Path
        轉換後的 .docx 路徑。

    環境需求
    --------
    - Windows
    - 已安裝桌面版 Microsoft Word
    """

    from pathlib import Path
    import subprocess

    源檔 = Path(源檔).expanduser().resolve()

    # --------------------------------------------------------
    # 檢查來源
    # --------------------------------------------------------

    if not 源檔.exists():
        raise FileNotFoundError(
            f"找不到 Word 文件：{源檔}"
        )

    if 源檔.suffix.lower() != ".doc":
        raise ValueError(
            f"doc2docx 僅接受 .doc 文件：{源檔}"
        )

    # --------------------------------------------------------
    # 決定輸出位置
    # --------------------------------------------------------

    if 輸出檔 is None:

        輸出檔 = 源檔.with_suffix(".docx")

    else:

        輸出檔 = (
            Path(輸出檔)
            .expanduser()
            .resolve()
        )

        if 輸出檔.suffix.lower() != ".docx":
            輸出檔 = 輸出檔.with_suffix(".docx")

    # 如果指定的資料夾不存在，自動建立。
    輸出檔.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # --------------------------------------------------------
    # PowerShell 路徑字串處理
    # --------------------------------------------------------

    # PowerShell 單引號字串內，
    # 單引號需寫成兩個單引號。
    源路徑 = str(源檔).replace(
        "'",
        "''"
    )

    輸出路徑 = str(輸出檔).replace(
        "'",
        "''"
    )

    # --------------------------------------------------------
    # 使用 Word COM 轉檔
    # --------------------------------------------------------

    powershell = f"""
$ErrorActionPreference = 'Stop'

$word = $null
$document = $null

try {{

    $word = New-Object -ComObject Word.Application

    $word.Visible = $false
    $word.DisplayAlerts = 0

    $document = $word.Documents.Open(
        '{源路徑}',
        $false,
        $true
    )

    # 16 = wdFormatDocumentDefault
    # 即 Office Open XML .docx
    $document.SaveAs2(
        '{輸出路徑}',
        16
    )
}}
finally {{

    if ($null -ne $document) {{
        $document.Close($false)
    }}

    if ($null -ne $word) {{
        $word.Quit()
    }}
}}
"""

    結果 = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            powershell,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    # --------------------------------------------------------
    # 檢查轉換結果
    # --------------------------------------------------------

    if 結果.returncode != 0:

        raise RuntimeError(
            "Word DOC → DOCX 轉換失敗。\n"
            f"來源：{源檔}\n"
            f"輸出：{輸出檔}\n"
            f"錯誤：{結果.stderr.strip()}"
        )

    if not 輸出檔.exists():

        raise RuntimeError(
            "Microsoft Word 執行完成，"
            "但沒有產生 DOCX："
            f"{輸出檔}"
        )

    return 輸出檔


def 轉錄文字(源檔) -> str:
    """
    將 .doc 或 .docx 文件轉錄為純文字。

    .docx：
        直接使用 python-docx 讀取。

    .doc：
        使用 doc2docx() 轉為暫存 .docx，
        讀取完成後自動刪除暫存檔。

    讀取內容
    --------
    - 一般段落
    - Word 表格
    - 段落與表格保持原文件中的先後順序

    表格
    ----
    - 儲存格之間使用 Tab 分隔
    - 每列使用換行分隔

    參數
    ----
    源檔 : str | Path
        .doc 或 .docx 文件。

    回傳
    ----
    str
        Word 文件的純文字內容。
    """

    from pathlib import Path
    from tempfile import TemporaryDirectory

    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph


    源檔 = Path(源檔).expanduser().resolve()
    文檔 = 源檔.with_suffix('.txt')
    if 文檔.exists():
        logger.info(f'{源檔} 已轉錄文字至 {文檔}')
        return 文檔.read_text(encoding='utf8')

    # --------------------------------------------------------
    # 檢查來源
    # --------------------------------------------------------

    if not 源檔.exists():

        raise FileNotFoundError(
            f"找不到 Word 文件：{源檔}"
        )

    副檔名 = 源檔.suffix.lower()

    if 副檔名 not in {
        ".doc",
        ".docx",
    }:

        raise ValueError(
            f"目前僅支援 .doc、.docx：{源檔}"
        )

    # --------------------------------------------------------
    # 讀取 DOCX
    # --------------------------------------------------------

    def 讀取docx(docx檔) -> str:

        doc = Document(
            str(docx檔)
        )

        內容 = []

        # 不能單獨使用 doc.paragraphs，
        # 否則會遺失表格在正文中的位置。
        for 元素 in doc.element.body.iterchildren():

            標籤 = (
                元素.tag
                .split("}")[-1]
            )

            # =================================================
            # 一般段落
            # =================================================

            if 標籤 == "p":

                段落 = Paragraph(
                    元素,
                    doc
                )

                文字 = (
                    段落
                    .text
                    .strip()
                )

                if 文字:
                    內容.append(
                        文字
                    )

            # =================================================
            # 表格
            # =================================================

            elif 標籤 == "tbl":

                表格 = Table(
                    元素,
                    doc
                )

                表格列 = []

                for 列 in 表格.rows:

                    欄位 = []

                    for 儲存格 in 列.cells:

                        # 儲存格可能包含數個段落。
                        文字 = " ".join(
                            p.text.strip()
                            for p in 儲存格.paragraphs
                            if p.text.strip()
                        )

                        欄位.append(
                            文字
                        )

                    # Tab 可保留基本欄位關係。
                    表格列.append(
                        "\t".join(欄位)
                    )

                if 表格列:

                    內容.append(
                        "\n".join(
                            表格列
                        )
                    )

        # 一般段落間保留空白行。
        return "\n\n".join(
            內容
        )

    # --------------------------------------------------------
    # DOCX：直接讀取
    # --------------------------------------------------------

    if 副檔名 == ".docx":

        return 讀取docx(
            源檔
        )

    # --------------------------------------------------------
    # DOC：
    #
    # 1. 建立臨時資料夾
    # 2. doc2docx()
    # 3. 讀取暫存 DOCX
    # 4. 離開 with 後自動刪除
    # --------------------------------------------------------

    with TemporaryDirectory(
        prefix="doc2docx_"
    ) as 暫存資料夾:

        暫存docx = (
            Path(暫存資料夾)
            / f"{源檔.stem}.docx"
        )

        to_docx(
            源檔,
            暫存docx
        )

        return 讀取docx(
            暫存docx
        )

if __name__ == '__main__':
    import argparse
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser()
    parser.add_argument("--setup", help="設定環境", action="store_true")
    parser.add_argument('--print', nargs='+', type=str, help='列印微軟文件')
    parser.add_argument("--setup_template", help="設定 resource 為 Word 預設範本資料夾"
                       ,action="store_true")
    parser.add_argument("--doc2pdf", type=str, help="轉 PDF 格式。", required=False)
    parser.add_argument("--doc2docx", type=str, help="doc 轉 docx 格式。", required=False)
    parser.add_argument("--to_xlsx", type=str, help="ods 或 pdf 轉 xlsx 格式。", required=False)
    parser.add_argument("--md2docx", type=str, help="markdown 轉 docx 格式。", required=False)
    parser.add_argument("--copy_text", type=str, help="複製文字", required=False)
    parser.add_argument("--save_highlight", help="另存醒目文字")

    parser.add_argument("--doc", type=str, help="指定檔案並顯示檔案文字。", required=False)
    parser.add_argument("--to_docx", help="將指定檔案轉成 docx 格式。", action="store_true")
    parser.add_argument("--to_pdf", help="將指定檔案轉成 pdf 格式。", action="store_true")
    parser.add_argument("--to_text", help="將指定檔案轉成純文字。", action="store_true")


    args = parser.parse_args()

    if args.setup:
        設定環境()
    elif doc := args.doc:
        if args.to_docx:
            docx = to_docx(doc)
            logger.info(f'{doc} -> {docx}')
        elif args.to_pdf:
            pdf = doc2pdf(doc)
            logger.info(f'{doc} -> {pdf}')
        elif args.to_text:
            txt = 轉文字檔(doc)
        else:
            text = 轉錄文字(doc)
            print(text)
    elif docs := args.print:
        列印(docs)
    elif args.setup_template:
        setup_normal_dotm_dir()
    elif args.doc2pdf:
        doc2pdf(args.doc2pdf)
    elif args.doc2docx:
        doc2docx(args.doc2docx)
    elif args.to_xlsx:
        to_xlsx(args.to_xlsx)
    elif args.md2docx:
        markdown2docx(args.md2docx)
    elif args.copy_text:
        複製文字(args.copy_text)
    elif args.save_highlight:
        print(另存醒目文字(args.save_highlight))
