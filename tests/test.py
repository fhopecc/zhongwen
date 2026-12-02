def 測試(類型='sii'):
    import time
    from zhongwen.檔 import 建立相容連線
    url = 'https://mopsov.twse.com.tw/mops/web/ajax_t51sb01'
    payload = {  # ← 照 爬取資料() 原本的 payload 填寫
        'encodeURIComponent': 1, 'step': 1, 'firstin': 1,
        'TYPEK': 類型, 'code': '',
    }
    開始 = time.perf_counter()
    r = 建立相容連線().post(url, data=payload, timeout=(10, 30), stream=True)
    print('狀態', r.status_code, '標頭長度', r.headers.get('Content-Length'))
    總量 = 0
    for 區塊 in r.iter_content(65536):
        總量 += len(區塊)
        print(f'{time.perf_counter()-開始:6.1f}秒 已收 {總量:,} bytes')
    print('完成', 總量)


if __name__ == '__main__':
    測試()
