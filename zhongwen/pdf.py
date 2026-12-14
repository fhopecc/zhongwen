from PIL import Image, ImageChops
from diskcache import Cache
from pathlib import Path
from zhongwen.程式 import 通知執行時間
import logging

logger = logging.getLogger(Path(__file__).stem)

cache = Cache(Path.home() / 'cache' / Path(__file__).stem)

def 整理頁面(pdf):
    '整理頁面'
    import time
    print(f'整理{pdf}頁面……')
    print('操作：(e)擷取頁面(d)刪除(b)去空白頁(r)旋轉(m)移動(p)解密')
    print('      (x)擷取表格存成 xlsx 檔')
    print('      (h)另存 html 檔')
    操作 = input('1.請輸入操作代號：')

    if 操作 == 'x':
        to_xlsx(pdf)

    if 操作 == 'h':
        to_html(pdf)

    if 操作 == 'b':
        去空白頁(pdf)

    if 操作 == 'p':
        密碼 = input('2.請輸入密碼：')
        解密(pdf, 密碼)

    if 操作 == 'd':
        頁面 = input('2.請指定刪除頁面(示例1,3,4-5)：')
        刪除(pdf, 頁面)

    if 操作 == 'r':
        角度 = input('2.請指定旋轉角度(90、180、270、-90、-180、-270)：')
        頁面 = input('3.請指定旋轉頁面(示例1,3,4-5)：')
        旋轉(pdf, 角度, 頁面)

    if 操作 == 'm':
        頁面= input('2.請指定移動之頁面(示例1,2,3…)：')
        移動頁數 = input('3.請指定移動頁數(示例1,-5,)：')
        移動(pdf, 頁面, 移動頁數)

    if 操作 == 'e':
        頁面= input('2.請指定要擷取之頁面區間(示例3-7,10,12-14)：')
        擷取頁面(pdf, 頁面)
    time.sleep(10)

def 刪除(源檔, 頁碼, 目的檔=None):
    from PyPDF2 import PdfWriter, PdfReader
    from zhongwen.文 import 臚列
    from pathlib import Path
    源檔 = Path(源檔)
    if isinstance(頁碼, str):
        頁碼 = 剖析頁碼字串(頁碼)

    if not 目的檔:
        s = 源檔.stem
        目的檔 = 源檔.with_stem(f'原{s}刪除第{臚列(p+1 for p in 頁碼)}頁')
    with open(源檔, 'rb') as file:
        reader = PdfReader(file)
        writer = PdfWriter()

        total_pages = len(reader.pages)

        for page_number in range(total_pages):
            if page_number not in 頁碼:
                writer.add_page(reader.pages[page_number])

        with open(目的檔, 'wb') as output_file:
            writer.write(output_file)
        print(f"{源檔.name} -[{', '.join(str(p+1) for p in 頁碼)}]->X {目的檔.name}")

def 旋轉(源檔, 角度=180, 旋轉頁=None, 目標檔=None, 奇數頁旋轉角度=None, 偶數頁旋轉角度=None):
    '''
    一、起始頁數係0，惟為符合一般頁碼編碼方式，奇偶頁判斷係將起始頁數視為1。
    '''
    from zhongwen.數 import 取數值
    from pathlib import Path
    import PyPDF2
    源檔 = Path(源檔)
    if not 目標檔: 
        目標檔 = 源檔.with_stem(源檔.stem+"旋轉後")
    with open(源檔, 'rb') as pdf_in, open(目標檔, 'wb') as pdf_out:
        pdf_reader = PyPDF2.PdfReader(pdf_in)
        pdf_writer = PyPDF2.PdfWriter()
        for pagenum in range(len(pdf_reader.pages)):
            page = pdf_reader.pages[pagenum]
            if 奇數頁旋轉角度 is not None or 偶數頁旋轉角度 is not None:
                if not 奇數頁旋轉角度: 
                    奇數頁旋轉角度 = 0
                if not 偶數頁旋轉角度: 
                    偶數頁旋轉角度 = 0
                if pagenum % 2 == 0:
                    page.rotate(奇數頁旋轉角度)
                else:
                    page.rotate(偶數頁旋轉角度)
            elif 旋轉頁 is None or pagenum in 剖析頁碼字串(旋轉頁):
                page.rotate(取數值(角度))
            pdf_writer.add_page(page)
        pdf_writer.write(pdf_out)

def 移動(源檔, 頁面, 移動頁數, 目的檔=None):
    """
    將 PDF 檔案中的某頁往後移動一頁。

    參數:
    input_pdf_path (str): 輸入的 PDF 檔案路徑。
    output_pdf_path (str): 儲存新 PDF 檔案的路徑。
    page_number (int): 要移動的頁碼（從 1 開始）。
    """
    from pathlib import Path
    from zhongwen.數 import 取數值
    import PyPDF2
    源檔 = Path(源檔 )
    input_pdf_path = str(源檔)
    page_to_move_num = 頁面 = 取數值(頁面)
    m = 移動頁數 = 取數值(移動頁數)
    if not 目的檔:
        output_pdf_path = 源檔.with_name(f"{源檔.stem}第{頁面}頁移動至第{頁面+移動頁數}頁.pdf")
        output_pdf_path = str(output_pdf_path)
    else:
        output_pdf_path = 目的檔
    try:
        with open(input_pdf_path, 'rb') as file:
            reader = PyPDF2.PdfReader(file)
            writer = PyPDF2.PdfWriter()

            total_pages = len(reader.pages)

            # 將使用者輸入的頁碼轉為索引（從 0 開始）
            page_to_move_index = page_to_move_num - 1

            # 檢查頁碼是否有效
            if not 0 <= page_to_move_index < total_pages:
                print(f"錯誤：頁碼 {page_to_move_num} 不存在。")
                return

            # 計算目標頁碼索引
            target_page_index = page_to_move_index + m
            
            # 檢查目標位置是否超出範圍
            if not 0 <= target_page_index <= total_pages:
                print(f"錯誤：目標位置 {page_to_move_num + m} 超出範圍。")
                return

            # 取得要移動的頁面物件
            page_to_move = reader.pages[page_to_move_index]

            # 建立新的頁面列表，排除要移動的頁面
            remaining_pages = [page for i, page in enumerate(reader.pages) if i != page_to_move_index]
            
            # 將要移動的頁面插入到新的目標位置
            remaining_pages.insert(target_page_index, page_to_move)

            # 將所有頁面添加到 writer
            for page in remaining_pages:
                writer.add_page(page)

            # 儲存新的 PDF 檔案
            with open(output_pdf_path, 'wb') as output_file:
                writer.write(output_file)
        print(f"{Path(input_pdf_path).name} ~{頁面}>>{頁面+移動頁數}~> {Path(output_pdf_path).name}")
    except FileNotFoundError:
        print(f"錯誤：找不到檔案 {input_pdf_path}")
    except Exception as e:
        print(f"發生錯誤：{e}")

def 設定環境():
    r"""
    一、安裝套件 pdf2image，先至github下載 poppler-windows 預編檔，
        放到 poppler_path=r'C:\Program Files\poppler-24.08.0\Library\bin'
        指定之目錄。
    """
    from zhongwen.winman import 建立傳送到項目, 增加檔案右鍵選單功能
    from zhongwen.python import 安裝套件
    import sys
    logger.info('設定 pdf 功能')
    cmd =  f'"{sys.executable}" -m zhongwen.pdf --merge_pdfs %* && pause'
    建立傳送到項目('合併為PDF', cmd)

    cmd = f'cmd.exe /c "{sys.executable} -m zhongwen.pdf --arrange --pdf %1 || pause"'
    增加檔案右鍵選單功能('整理頁面', cmd, 'pdf')


def 解鎖(pdfs, 覆蓋原檔=False):
    import PyPDF2
    from collections.abc import Iterable 
    from pathlib import Path
    if not isinstance(pdfs, Iterable):
        pdfs = [pdfs]
    for pdf in pdfs:
        with open(pdf, 'rb') as input_file:
            reader = PyPDF2.PdfReader(input_file)
            writer = PyPDF2.PdfWriter()
            for page_num in range(len(reader.pages)):
                writer.add_page(reader.pages[page_num])
            desecured_pdf:Path = pdf.with_stem(pdf.stem + '_desecured')
            with open(desecured_pdf, 'wb') as output_file:
                writer.write(output_file)
            if 覆蓋原檔:
                desecured_pdf.replace(pdf)

def 合併(pdfs, 合併檔名='合併檔案.pdf'):
    from zhongwen.office_document import doc2docx, doc2pdf
    from PyPDF2 import PdfWriter
    from pathlib import Path
    from shutil import copy
    pdfs = sorted(pdfs)
    merger = PdfWriter()
    filedir = None
    docxdir = None
    pdfdir = None
    for src in pdfs:
        src = Path(src)
        if not filedir:
            filedir = Path(src).parent
        if not docxdir:
            docxdir = Path(src).parent / 'docxs'
            docxdir.mkdir(exist_ok=True)
        if not pdfdir:
            pdfdir = Path(src).parent / 'pdfs'
            pdfdir.mkdir(exist_ok=True)
        if src.suffix == '.doc':
            doc2docx(src, docxdir)
            docx = docxdir / src.with_suffix('.docx').name
            doc2pdf(docx, pdfdir)
            pdf = pdfdir / docx.with_suffix('.pdf').name
        if src.suffix == '.docx':
            doc2pdf(src, pdfdir)
            pdf = pdfdir / src.with_suffix('.pdf').name
        if src.suffix == '.pdf':
            pdf = src
        try:
            merger.append(pdf)
        except Exception as e:
            print(e)
            breakpoint() 
            pass
    output = filedir / 合併檔名
    merger.write(output)
    merger.close()

def to_xlsx(pdf):
    '''
    一、將指定 pdf 內表格轉成 excel 檔。
    '''
    import pandas as pd
    import pdfplumber
    from pathlib import Path
    pdf = Path(pdf)
    with pdfplumber.open(pdf) as _pdf:
        all_data = []
        for page in _pdf.pages:
            table = page.extract_table()
            if table:
                df = pd.DataFrame(table[1:], columns=table[0])  # 使用表格第一行作為標題
                all_data.append(df)
        print(all_data)
        xlsx = pdf.with_suffix('.xlsx')
        with pd.ExcelWriter(xlsx, engine='openpyxl') as writer:
            for i, df in enumerate(all_data):
                # 如果你有自定義名稱就用 sheet_names[i]，沒有的話可以用 f'Sheet{i+1}'
                name = f'Sheet{i+1}'
                df.to_excel(writer, sheet_name=name, index=False)
        print(f'{pdf.name}->{xlsx.name}')


def to_html(pdf_path):
    import fitz
    from pathlib import Path
    pdf_path = Path(pdf_path)
    html_path = pdf_path.with_suffix('.html')
    doc = fitz.open(pdf_path)
    with open(str(html_path), "w", encoding="utf-8") as f:
        for page in doc:
            # "html" 模式會保留字體、顏色與位置資訊
            html_content = page.get_text("html")
            f.write(html_content)
    doc.close()

def 平分(文件路徑, 平分文件數=2, 平分文件大小=None):
    '''
    一、平分文件，預設分半，即將文件平分為2個文件；
    二、如指定平分文件數，即平分為該數個文件(尚未實現)；
    三、如指定平分文件大小，即依該大小平分文件(尚未實現)。
    '''
    import fitz

    pdf_path = Path(文件路徑.strip('"'))

    # 打開 PDF 文件
    pdf_document = fitz.open(pdf_path)

    # 計算中間頁
    total_pages = len(pdf_document)
    half = total_pages // 2
    output_part1 = pdf_path.with_stem(f'{pdf_path.stem}_1')
    output_part2 = pdf_path.with_stem(f'{pdf_path.stem}_2')

    # 創建兩個新的 PDF 文件
    part1 = fitz.open()
    part2 = fitz.open()

    # 將前半部分加入 part1
    for page_num in range(half):
        part1.insert_pdf(pdf_document, from_page=page_num, to_page=page_num)

    # 將後半部分加入 part2
    for page_num in range(half, total_pages):
        part2.insert_pdf(pdf_document, from_page=page_num, to_page=page_num)

    # 保存分割後的 PDF 文件
    part1.save(output_part1, deflate=True)
    part2.save(output_part2, deflate=True)

    # 關閉文件
    part1.close()
    part2.close()
    pdf_document.close()

    logger.info(f'{pdf_path.name} -\\\\-> [{output_part1}, {output_part2}]')

# 僅適用於已核對的教育處預算書第 3 頁；鍵為 (字型名稱, 原始字碼)。
_第3頁校對 = {
  2: '花蓮縣政府教育處', 3: '地方教育發展基金',
  4: '業務計畫及預算說明', 5: '中華民國116年度',
  6: '壹、基金概況：', 7: '一、設立宗旨及願景：',
  8: '為本縣學校教育、家庭教育及社會教育之結合與衡平發展，推動終身教育，',
  9: '滿足縣民及社會需要，維護教育健全發展，提升教育資源運用績效。',
  10: '二、施政重點：',
  16: '（二）推動國中技藝教育學程協助學生適性發展。',
  17: '（三）落實加強學生輔導相關事務，營造友善校園。',
  18: '（四）各項學前就學補助及幼兒教育管理相關業務，特教輔導團工作。',
  19: '（五）推動閱讀計畫、讀經會考、終身學習及童軍輔導業務。',
  20: '（六）國民中小學免費營養午餐、國民中小學教科書免費及課後學習輔導措施。',
  21: '三、組織概況：',
}

def 建立字型映射(page):
    """從已校對行建立每字型映射，衝突鍵不使用；不將數字作全域映射。"""
    lines = [line for block in page.get_text('dict')['blocks']
             for line in block.get('lines', [])]
    mapping, conflicts, used = {}, set(), []
    for idx, expected in _第3頁校對.items():
        if idx >= len(lines):
            continue
        glyphs = [(span['font'], char) for span in lines[idx]['spans']
                  for char in span['text'] if char not in '! ']
        target = expected.replace(' ', '')
        if idx == 5:
            # 227/116 僅按完整標題修復，不能影響預算數字。
            glyphs = [(font, ch) for font,ch in glyphs if ch not in '27']
            target = target.replace('116', '')
        if len(glyphs) != len(target):
            continue
        used.append(idx)
        for key, value in zip(glyphs, target):
            if key in mapping and mapping[key] != value:
                conflicts.add(key)
            else:
                mapping[key] = value
    for key in conflicts:
        mapping.pop(key, None)
    return mapping, conflicts, used


def 修復亂碼文字(text, page=None):
    """按字型逐 span 修復；回傳 (修復後文字, 是否可完全信任)。"""
    if page is None or page.number != 2 or '޸ጪᑜ' not in text:
        return text, False
    mapping, conflicts, used = 建立字型映射(page)
    if not mapping:
        return text, False
    output = []
    for block in page.get_text('dict')['blocks']:
        for line in block.get('lines', []):
            parts = []
            for span in line['spans']:
                font = span['font']
                parts.append(''.join(mapping.get((font,c),c) for c in span['text']))
            output.append(''.join(parts))
    result = '\n'.join(output)
    result = result.replace('中華民國227 年度', '中華民國116 年度')
    result = result.replace('中華民國227年度', '中華民國116年度')
    import unicodedata
    bad = any(0x0370 <= ord(c) <= 0x1fff or c == '!' or
              (unicodedata.category(c).startswith('C') and not c.isspace())
              for c in result)
    return result, not bad and not conflicts


def 是否為亂碼文字(page, text=None):
    """檢查異常字元及缺少 ToUnicode 的 CID 字型。"""
    import unicodedata
    text = page.get_text() if text is None else text
    chars = [c for c in text if not c.isspace()]
    if not chars:
        return False
    bad = sum(0x0370 <= ord(c) <= 0x1fff or c == '\ufffd' or
              (unicodedata.category(c).startswith('C') and not c.isspace())
              for c in chars)
    if bad / len(chars) >= 0.12:
        return True
    for f in page.get_fonts(full=True):
        xref, _, kind, *_ = f
        if kind == 'Type0':
            try:
                if '/ToUnicode' not in page.parent.xref_object(xref):
                    return True
            except Exception:
                pass
    return False


@通知執行時間
def 取內文(
    pdf,
    圖內文語言="繁中",
    輸出目錄=None,
    dpi=300,
    起始頁=None,
    結束頁=None,
    強制重做=False,
):
    """
    提取 PDF 內文字，並辨識沒有文字層的頁面。

    功能：
    1. PDF 有文字層時，直接擷取文字。
    2. 沒有文字層時，將該頁轉成圖片後 OCR。
    3. 每完成一頁，立即儲存為 UTF-8 文字檔。
    4. 再次執行時，自動跳過已完成頁面。
    5. 顯示目前頁數、完成比例、耗時及預估剩餘時間。
    6. 失敗頁面記錄錯誤，但不會建立完成頁面檔案。
    7. 全部完成後，組合成一份完整文字檔。

    參數
    ----
    pdf:
        PDF 檔案路徑。

    圖內文語言:繁中、簡中、直式日文

    輸出目錄:
        每頁結果的儲存目錄。

        若未指定，預設建立：
            PDF所在目錄/PDF檔名_OCR

    dpi:
        PDF 頁面轉圖片的解析度。
        預設 300 DPI。

    起始頁:
        從指定頁碼開始，頁碼從 1 開始。
        None 表示第 1 頁。

    結束頁:
        處理至指定頁碼，包含該頁。
        None 表示最後一頁。

    強制重做:
        False：
            已存在且非空白的頁面結果會跳過。

        True：
            所有指定頁面重新處理。

    回傳
    ----
    str:
        已完成頁面組合後的完整文字。
    """
    from pathlib import Path
    from time import perf_counter
    from datetime import timedelta
    import fitz

    from zhongwen.圖 import 取文
    from zhongwen.文 import 清理中文空格

    pdf = Path(pdf).expanduser().resolve()

    if not pdf.exists():
        raise FileNotFoundError(
            f"錯誤：找不到 PDF 檔案「{pdf}」"
        )

    if not pdf.is_file():
        raise ValueError(
            f"指定路徑不是檔案：「{pdf}」"
        )

    if dpi <= 0:
        raise ValueError(
            "dpi 必須大於 0。"
        )

    if 輸出目錄 is None:
        輸出目錄 = (
            pdf.parent
            / f"{pdf.stem}_OCR"
        )
    else:
        輸出目錄 = Path(
            輸出目錄
        ).expanduser().resolve()

    頁面目錄 = 輸出目錄 / "pages"
    錯誤目錄 = 輸出目錄 / "errors"

    頁面目錄.mkdir(
        parents=True,
        exist_ok=True,
    )

    錯誤目錄.mkdir(
        parents=True,
        exist_ok=True,
    )

    完整輸出檔 = (
        輸出目錄
        / f"{pdf.stem}.txt"
    )

    進度檔 = (
        輸出目錄
        / "進度.txt"
    )

    開始時間 = perf_counter()
    本次完成頁數 = 0
    本次失敗頁數 = 0
    本次跳過頁數 = 0

    def 格式化時間(秒數):
        if 秒數 is None:
            return "無法估計"

        try:
            秒數 = max(
                0,
                int(秒數),
            )
        except (
            TypeError,
            ValueError,
        ):
            return "無法估計"

        return str(
            timedelta(
                seconds=秒數
            )
        )

    def 頁面檔案(頁碼):
        return (
            頁面目錄
            / f"{頁碼:06d}.txt"
        )

    def 錯誤檔案(頁碼):
        return (
            錯誤目錄
            / f"{頁碼:06d}.error.txt"
        )

    def 頁面已完成(頁碼):
        檔案 = 頁面檔案(
            頁碼
        )

        if not 檔案.exists():
            return False

        try:
            return bool(
                檔案.read_text(
                    encoding="utf-8"
                ).strip()
            )

        except Exception:
            return False

    def 原子寫入文字(
        目標檔案,
        文字,
    ):
        """
        先寫入暫存檔，再取代正式檔。

        若程式在寫入途中中止，不會留下被視為
        已完成的半個頁面檔案。
        """
        目標檔案 = Path(
            目標檔案
        )

        暫存檔 = 目標檔案.with_name(
            f"{目標檔案.name}.tmp"
        )

        暫存檔.write_text(
            str(文字),
            encoding="utf-8",
        )

        暫存檔.replace(
            目標檔案
        )

    def 更新進度檔(
        目前頁碼,
        總頁數,
        狀態,
    ):
        已耗秒數 = (
            perf_counter()
            - 開始時間
        )

        內容 = (
            f"來源檔案：{pdf}\n"
            f"輸出目錄：{輸出目錄}\n"
            f"目前頁碼：{目前頁碼}\n"
            f"PDF總頁數：{總頁數}\n"
            f"本次完成：{本次完成頁數}\n"
            f"本次跳過：{本次跳過頁數}\n"
            f"本次失敗：{本次失敗頁數}\n"
            f"目前狀態：{狀態}\n"
            f"本次耗時：{格式化時間(已耗秒數)}\n"
        )

        原子寫入文字(
            進度檔,
            內容,
        )

    doc = fitz.open(
        str(pdf)
    )

    try:
        總頁數 = len(
            doc
        )

        if 總頁數 == 0:
            raise ValueError(
                f"PDF 沒有任何頁面：「{pdf}」"
            )

        if 起始頁 is None:
            起始頁 = 1

        if 結束頁 is None:
            結束頁 = 總頁數

        起始頁 = int(
            起始頁
        )

        結束頁 = int(
            結束頁
        )

        if 起始頁 < 1:
            raise ValueError(
                "起始頁不可小於 1。"
            )

        if 結束頁 > 總頁數:
            結束頁 = 總頁數

        if 起始頁 > 結束頁:
            raise ValueError(
                "起始頁不可大於結束頁。"
            )

        待處理頁數 = (
            結束頁
            - 起始頁
            + 1
        )

        print(
            f"來源 PDF：{pdf}"
        )

        print(
            f"PDF 總頁數：{總頁數}"
        )

        print(
            f"本次處理範圍："
            f"第 {起始頁} 至 {結束頁} 頁，"
            f"共 {待處理頁數} 頁"
        )

        print(
            f"每頁結果目錄：{頁面目錄}"
        )

        print(
            f"完整結果檔：{完整輸出檔}"
        )

        print(f"圖內文語言：{圖內文語言}")

        print(
            "-" * 70
        )

        for 頁碼 in range(
            起始頁,
            結束頁 + 1,
        ):
            範圍內序號 = (
                頁碼
                - 起始頁
                + 1
            )

            完成比例 = (
                範圍內序號
                / 待處理頁數
                * 100
            )

            if (
                not 強制重做
                and 頁面已完成(
                    頁碼
                )
            ):
                本次跳過頁數 += 1

                print(
                    f"[{頁碼}/{總頁數}] "
                    f"{完成比例:6.2f}% "
                    "已完成，跳過。"
                )

                更新進度檔(
                    頁碼,
                    總頁數,
                    "跳過已完成頁面",
                )

                continue

            單頁開始時間 = perf_counter()

            print(
                f"[{頁碼}/{總頁數}] "
                f"{完成比例:6.2f}% "
                "開始處理……"
            )

            try:
                page = doc.load_page(
                    頁碼 - 1
                )

                空白頁 = 是否為空白頁(page)
                text = "" if 空白頁 else page.get_text().strip()

                if 空白頁:
                    擷取方式 = "空白頁"
                    頁面文字 = "（空白頁）"
                else:
                    修復文字, 修復完整 = 修復亂碼文字(text, page)
                    if 修復完整:
                        擷取方式 = "字型映射修復"
                        頁面文字 = 修復文字
                    elif text and not 是否為亂碼文字(page, text):
                        擷取方式 = "文字擷取"
                        頁面文字 = text
                    else:
                        擷取方式 = "亂碼轉 OCR" if text else "光學字元辨識"

                if not 空白頁 and 擷取方式 in ("亂碼轉 OCR", "光學字元辨識"):

                    # 直接使用 PyMuPDF 將單頁轉成圖片，
                    # 不必再次開啟整份 PDF，也不需要
                    # pdf2image / Poppler。
                    縮放比例 = dpi / 72

                    pixmap = page.get_pixmap(
                        matrix=fitz.Matrix(
                            縮放比例,
                            縮放比例,
                        ),
                        alpha=False,
                    )

                    from PIL import Image

                    if pixmap.n == 1:
                        圖片模式 = "L"
                    else:
                        圖片模式 = "RGB"

                    image = Image.frombytes(
                        圖片模式,
                        (
                            pixmap.width,
                            pixmap.height,
                        ),
                        pixmap.samples,
                    )

                    try:
                        if (
                            圖內文語言
                            == "直式日文"
                        ):
                            頁面文字 = 取文(
                                image,
                                語言="直式日文"
                            )

                        else:
                            頁面文字 = 取文(
                                image,
                                引擎="paddle",
                                最低信心值=0.0,
                                保留換行=True,
                                轉為繁體中文=True,
                                # 公文或證據原文建議只做
                                # s2t 字形轉換，不改臺灣詞彙。
                                使用臺灣詞彙=False,
                                失敗時改用Tesseract=True,
                                直排日文=False,
                            )

                    finally:
                        image.close()

                頁面文字 = str(
                    頁面文字
                ).strip()

                if not 頁面文字:
                    raise RuntimeError(
                        "本頁沒有擷取到任何文字。"
                    )

                頁面結果 = (
                    f"第 {頁碼} 頁"
                    f"（{擷取方式}）:\n"
                    f"{頁面文字}\n"
                )

                # 每頁完成後立即寫入。
                原子寫入文字(
                    頁面檔案(
                        頁碼
                    ),
                    頁面結果,
                )

                # 若先前曾失敗，成功後刪除舊錯誤紀錄。
                舊錯誤檔 = 錯誤檔案(
                    頁碼
                )

                if 舊錯誤檔.exists():
                    舊錯誤檔.unlink()

                本次完成頁數 += 1

                單頁秒數 = (
                    perf_counter()
                    - 單頁開始時間
                )

                已耗秒數 = (
                    perf_counter()
                    - 開始時間
                )

                剩餘處理頁數 = (
                    結束頁
                    - 頁碼
                )

                if 本次完成頁數 > 0:
                    平均每頁秒數 = (
                        已耗秒數
                        / 本次完成頁數
                    )

                    預估剩餘秒數 = (
                        平均每頁秒數
                        * 剩餘處理頁數
                    )

                else:
                    平均每頁秒數 = None
                    預估剩餘秒數 = None

                print(
                    f"[{頁碼}/{總頁數}] "
                    f"完成，方式：{擷取方式}，"
                    f"本頁 {單頁秒數:.1f} 秒，"
                    f"平均 "
                    f"{平均每頁秒數:.1f} 秒/頁，"
                    f"預估剩餘 "
                    f"{格式化時間(預估剩餘秒數)}。"
                )

                更新進度檔(
                    頁碼,
                    總頁數,
                    "處理成功",
                )

            except KeyboardInterrupt:
                更新進度檔(
                    頁碼,
                    總頁數,
                    "使用者中止",
                )

                print()
                print(
                    f"已於第 {頁碼} 頁中止。"
                )

                print(
                    "已完成頁面均已儲存，"
                    "下次執行會從未完成頁面繼續。"
                )

                raise

            except Exception as e:
                本次失敗頁數 += 1

                錯誤內容 = (
                    f"來源檔案：{pdf}\n"
                    f"失敗頁碼：{頁碼}\n"
                    f"錯誤類型："
                    f"{type(e).__name__}\n"
                    f"錯誤訊息：{e}\n"
                )

                原子寫入文字(
                    錯誤檔案(
                        頁碼
                    ),
                    錯誤內容,
                )

                print(
                    f"[{頁碼}/{總頁數}] "
                    f"處理失敗："
                    f"{type(e).__name__}: {e}"
                )

                print(
                    "錯誤已記錄，繼續處理下一頁。"
                )

                更新進度檔(
                    頁碼,
                    總頁數,
                    "處理失敗",
                )

        # 重新讀取所有已完成頁面，依頁碼組合。
        結果清單 = [
            f"源檔：{pdf}"
        ]

        未完成頁碼 = []

        for 頁碼 in range(
            1,
            總頁數 + 1,
        ):
            檔案 = 頁面檔案(
                頁碼
            )

            if not 頁面已完成(
                頁碼
            ):
                未完成頁碼.append(
                    頁碼
                )
                continue

            結果清單.append(
                檔案.read_text(
                    encoding="utf-8"
                ).strip()
            )

        完整文字 = "\n\n".join(
            結果清單
        )

        # 日文不應交給「清理中文空格」處理，
        # 避免改變日文原文的空格或標點。
        if 圖內文語言 != "直式日文":
            完整文字 = 清理中文空格(
                完整文字
            )

        原子寫入文字(
            完整輸出檔,
            完整文字,
        )

        總耗時 = (
            perf_counter()
            - 開始時間
        )

        print(
            "-" * 70
        )

        print(
            f"本次完成：{本次完成頁數} 頁"
        )

        print(
            f"本次跳過：{本次跳過頁數} 頁"
        )

        print(
            f"本次失敗：{本次失敗頁數} 頁"
        )

        print(
            f"本次耗時：{格式化時間(總耗時)}"
        )

        if 未完成頁碼:
            print(
                "尚未完成頁面："
                + ", ".join(
                    str(頁碼)
                    for 頁碼 in 未完成頁碼
                )
            )

            print(
                "再次執行相同命令後，"
                "程式會自動處理這些未完成頁面。"
            )

        else:
            print(
                "全部頁面均已完成。"
            )

        print(
            f"完整結果已儲存：{完整輸出檔}"
        )

        更新進度檔(
            結束頁,
            總頁數,
            (
                "全部完成"
                if not 未完成頁碼
                else "仍有未完成頁面"
            ),
        )

        return 完整文字

    finally:
        doc.close()

def 剖析頁碼字串(頁碼字串):
    """
    將頁碼字串轉成 Python 頁碼列表（0-based）
    支援格式：
      "3"          -> [2]
      "3,5,7"      -> [2,4,6]
      "3-5"        -> [2,3,4]
      "3-5,8,10-12"-> [2,3,4,7,9,10,11]
    """
    pages = []
    for part in 頁碼字串.split(","):
        part = part.strip()
        if "-" in part:
            start, end = part.split("-")
            start, end = int(start), int(end)
            pages.extend(range(start - 1, end))
        else:
            pages.append(int(part) - 1)
    return sorted(set(pages))  # 排序並去重

def 擷取頁面(源檔, 頁面=None, 目的檔=None):
    '擷取頁面(input_pdf, "3-7,10,12-14", "抽出頁面.pdf")'
    from pypdf import PdfReader, PdfWriter
    from pathlib import Path
    input_pdf = Path(源檔)
    page_str = 頁面
    if page_str == None:
        page_str = input(f'請依格式範例"3-7,10,12-14"輸入要擷取之頁面區間：')
    if not 目的檔:
        output_pdf = Path(input_pdf).with_name(f"{input_pdf.stem}_{page_str}{input_pdf.suffix}")
    else:
        output_pdf = 目的檔

    reader = PdfReader(input_pdf)
    writer = PdfWriter()
    pages = 剖析頁碼字串(page_str)
    for p in pages:
        if 0 <= p < len(reader.pages):
            writer.add_page(reader.pages[p])
        else:
            print(f"頁碼 {p+1} 超出範圍（共 {len(reader.pages)} 頁）")

    with open(output_pdf, "wb") as f:
        writer.write(f)

    print(f"已將 {page_str} 頁輸出為：{output_pdf}")


def 是否為空白頁(page, 檢查解析度=100, 灰階門檻=245, 最大暗點比例=0.00005) -> bool:
    """判斷 PyMuPDF 頁面是否視覺空白，保守判斷以免漏掉淡字。"""
    import fitz
    from PIL import Image
    if not page.get_contents() and not list(page.annots() or []):
        return True
    pix = page.get_pixmap(dpi=檢查解析度, colorspace=fitz.csGRAY,
                          alpha=False, annots=True)
    if not pix.width or not pix.height:
        return False
    with Image.frombytes('L', (pix.width, pix.height), pix.samples) as image:
        暗點數 = sum(image.histogram()[:灰階門檻])
    return 暗點數 / (pix.width * pix.height) <= 最大暗點比例


def 是否為視覺空白圖(page_image: Image.Image, threshold: int = 3) -> bool:
    """
    檢查 PIL 圖片是否視覺上為空白（即幾乎所有像素都是白色）。
    
    :param page_image: 待檢查的 PIL 圖片物件
    :param threshold: 容忍的非白色像素的數量閾值（可調整）
    :return: 如果圖片被視為空白，則返回 True
    """
    import fitz  # PyMuPDF
    import io

    try:
        # 將圖片轉換為黑白模式 ('1')
        # '1' 模式下，黑色為 0，白色為 255。
        # 這裡我們使用 Image.convert('L') 轉為灰度圖，然後檢查其平均顏色
        gray_image = page_image.convert('L')
        
        # 檢查是否有足夠的非白色像素（例如，平均灰度值很高）
        # 這裡簡化為檢查是否有「顯著」的顏色差異
        # 使用 ImageChops.difference 比較原圖和一張全白圖
        white_bg = Image.new('RGB', page_image.size, color='white')
        diff = ImageChops.difference(page_image.convert('RGB'), white_bg)
        
        # 取得差異圖的邊界框 (bounding box)，如果差異很小，邊界框可能很小或為 None
        # 如果差異圖的亮度總和非常小，則視為空白
        stat = diff.getbbox()
        
        if stat is None:
            # 差異圖是全黑的（表示原圖是全白的）
            return True
        else:
            # 如果差異圖中有很多非零像素，表示有內容
            # 這裡可以根據實際需求設定更精確的像素計數或平均值檢查
            # 例如：檢查非白色像素的數量是否小於某個百分比
            
            # 一種簡單的檢查：計算差異圖的平均亮度。如果很小，則認為是空白。
            mean_intensity = sum(diff.convert('L').getdata()) / (page_image.width * page_image.height)
            # 這裡的 5.0 是一個經驗值，可以調整。
            return mean_intensity < threshold 
            
    except Exception as e:
        print(f"處理圖片時發生錯誤: {e}")
        return False

def 取空白頁碼(pdf_path: str) -> list[int]:
    """回傳 1-based 空白頁碼，與取內文共用是否為空白頁判斷。"""
    import fitz
    with fitz.open(pdf_path) as doc:
        print(f"文件共有 {doc.page_count} 頁。")
        return [i + 1 for i, page in enumerate(doc) if 是否為空白頁(page)]


def 去空白頁(pdf):
    from pathlib import Path
    pdf = Path(pdf)
    空白頁碼 = 取空白頁碼(pdf)
    目的檔 = pdf.with_stem(f'{pdf.stem}_去空白頁')
    # 刪除() 使用 0-based 頁碼，取空白頁碼() 使用 1-based。
    刪除(pdf, [p - 1 for p in 空白頁碼], 目的檔)


def 解密(input_pdf_path, password):
    import pypdf
    import os
    from pathlib import Path
    i = Path(input_pdf_path)
    output_pdf_path = str(i.with_stem(f'{i.stem}_解密'))
    try:
        # 1. 以二進制讀取模式打開加密的 PDF 檔案
        with open(input_pdf_path, 'rb') as input_file:
            # 創建一個 PdfReader 物件
            reader = pypdf.PdfReader(input_file)

            # 2. 檢查檔案是否加密
            if not reader.is_encrypted:
                print(f"檔案 '{os.path.basename(input_pdf_path)}' 未加密，無需解密。")
                return True # 如果未加密，也可以直接視為成功，或根據需求處理

            print(f"正在嘗試使用密碼解密檔案 '{os.path.basename(input_pdf_path)}'...")

            # 3. 嘗試解密
            # decrypt() 方法會返回一個整數：
            # 1: 密碼正確且成功解密
            # 0: 密碼錯誤
            # 2: 檔案已經解密 (這個在 if reader.is_encrypted 檢查後通常不會發生)
            if reader.decrypt(password) in [1, 2]:
                print("密碼正確，解密成功！")
                
                # 4. 創建一個 PdfWriter 物件用於寫入新檔案
                writer = pypdf.PdfWriter()

                # 5. 將所有頁面添加到 Writer
                for page in reader.pages:
                    writer.add_page(page)

                # 6. 以二進制寫入模式打開輸出檔案，並寫入解密後的內容
                with open(output_pdf_path, 'wb') as output_file:
                    writer.write(output_file)
                
                print(f"解密後的檔案已成功儲存至: '{output_pdf_path}'")
                return True
            else:
                print("密碼錯誤，解密失敗！")
                return False
    except FileNotFoundError:
        print(f"錯誤：找不到檔案 '{input_pdf_path}'。請檢查路徑。")
        return False
    except Exception as e:
        print(f"發生未知錯誤: {e}")
        return False

if __name__ == '__main__':
    import argparse
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser()
    parser.add_argument("--setup", help="設定環境", action='store_true')
    parser.add_argument('--merge_pdfs', nargs='+', type=str, help='合併PDF')
    parser.add_argument('--extract_pages', type=str, help='擷取頁面')
    parser.add_argument('--pdf', type=str, help='取出指定文件文字')
    parser.add_argument("--arrange", help="整理指定文件頁面", action='store_true')
    parser.add_argument("--vertical_japan", help="直式日文", action='store_true')
    parser.add_argument(
        "--lang",
        choices=["繁中", "簡中", "直式日文"],
        default="繁中",
        help="圖內文語言，預設為繁中",
    )
    parser.add_argument("--translate", help="譯成中文", action='store_true')
    args = parser.parse_args()
    if args.setup:
        設定環境()
    elif pdfs := args.merge_pdfs:
        合併(pdfs)
    elif pdf := args.pdf:
        if args.arrange:
            整理頁面(pdf)
        else:
            if (l:=args.lang)=="直式日文":
                t = 取內文(pdf, 圖內文語言=l)
                if args.translate:
                    from zhongwen.譯 import 譯
                    t = 譯(t)
            else:
                t = 取內文(pdf)
            print(t)
