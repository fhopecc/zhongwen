def 譯(
    外文,
    外文語言="日文",
    模型="qwen3:4b",
    區塊字數=None,
    術語表=None,
    顯示進度=True,
    重試次數=2,
):
    """
    使用本機 Ollama 模型，將長篇外文分段翻譯成臺灣繁體中文。

    處理流程：
    1. 依本機記憶體與模型大小估算適當區塊字數。
    2. 優先按空白行分段。
    3. 過長段落再按句子切割。
    4. 單句仍過長時才按字數強制切割。
    5. 逐區翻譯。
    6. 依原始順序組合全部譯文。

    參數
    ----
    外文 : str
        要翻譯的完整外文。

    外文語言 : str
        原文語言，例如「日文」、「英文」。
        預設為「日文」。

    模型 : str
        Ollama 模型名稱。
        預設為「qwen3:4b」。

    區塊字數 : int | None
        每一翻譯區塊的最大字元數。

        None：
            依模型名稱及可用記憶體自動估算。

        對 Qwen3:4B，通常會落在：
            2,500～4,500 字元。

    術語表 : dict | None
        固定譯法，例如：

        {
            "神経質": "神經質",
            "森田療法": "森田療法",
            "とらわれ": "執著",
        }

    顯示進度 : bool
        是否顯示各區塊翻譯進度。

    重試次數 : int
        每一區翻譯失敗後的重試次數。

    回傳
    ----
    str
        完整繁體中文譯文。
    """
    import re
    import time
    import ollama

    if 外文 is None:
        return ""

    外文 = str(外文).strip()

    if not 外文:
        return ""

    if 區塊字數 is None:
        區塊字數 = 估算翻譯區塊字數(
            模型=模型,
        )

    if 區塊字數 < 500:
        raise ValueError(
            "區塊字數不可小於 500。"
        )

    區塊清單 = 切割翻譯文字(
        外文,
        最大字數=區塊字數,
        外文語言=外文語言,
    )

    if not 區塊清單:
        return ""

    術語說明 = 建立術語說明(
        術語表
    )

    譯文清單 = []
    區塊總數 = len(區塊清單)

    for 編號, 區塊 in enumerate(
        區塊清單,
        start=1,
    ):
        if 顯示進度:
            print(
                f"翻譯第 {編號}/{區塊總數} 區，"
                f"原文 {len(區塊):,} 字……"
            )

        提示詞 = f"""
請將下列{外文語言}忠實翻譯為臺灣繁體中文。

這是長篇文件的第 {編號} 區，共 {區塊總數} 區。
請只翻譯本區內容，不要加入區塊編號、標題、前言或結語。

要求：
1. 不增加原文沒有的內容。
2. 不摘要、不評論、不解釋。
3. 保留原本段落。
4. 保留人名、書名、章節名稱及數字。
5. 精神醫學與森田療法專有名詞應保持前後一致。
6. 若內容疑似 OCR 錯誤且無法判斷，保留原文並標記【疑似OCR錯字】。
7. 不要因上下文不完整而自行補寫內容。
8. 使用臺灣繁體中文。
9. 只輸出譯文。
{術語說明}

{外文語言}原文：

{區塊}
""".strip()

        最後錯誤 = None

        for 嘗試次數 in range(
            重試次數 + 1
        ):
            try:
                response = 呼叫Ollama翻譯(
                    模型=模型,
                    提示詞=提示詞,
                )

                譯文 = 取Ollama回答文字(
                    response
                ).strip()

                if not 譯文:
                    raise RuntimeError(
                        "模型回傳空白譯文。"
                    )

                譯文 = 清理模型譯文(
                    譯文
                )

                譯文清單.append(
                    譯文
                )

                最後錯誤 = None
                break

            except Exception as e:
                最後錯誤 = e

                if 嘗試次數 >= 重試次數:
                    break

                等待秒數 = 2 ** 嘗試次數

                if 顯示進度:
                    print(
                        f"第 {編號} 區翻譯失敗：{e}"
                    )
                    print(
                        f"{等待秒數} 秒後重試……"
                    )

                time.sleep(
                    等待秒數
                )

        if 最後錯誤 is not None:
            raise RuntimeError(
                f"第 {編號}/{區塊總數} 區翻譯失敗。"
                f"原文長度：{len(區塊)} 字。"
                f"錯誤：{最後錯誤}"
            ) from 最後錯誤

    完整譯文 = "\n\n".join(
        譯文清單
    )

    return 完整譯文.strip()


def 估算翻譯區塊字數(
    模型="qwen3:4b",
):
    """
    依模型大小及本機可用記憶體，
    估算每次翻譯的文字區塊大小。

    這裡估算的是「字元數」，不是 token 數。

    日文與中文的 token 比例不像英文固定，
    因此採取較保守的數值，預留空間給：
    1. 翻譯提示詞。
    2. 中文輸出。
    3. 模型內部處理。
    """
    import re

    可用記憶體GB = None

    try:
        import psutil

        可用記憶體GB = (
            psutil.virtual_memory().available
            / 1024 ** 3
        )

    except ImportError:
        pass

    模型名稱 = str(
        模型
    ).lower()

    模型參數量 = None

    match = re.search(
        r"(\d+(?:\.\d+)?)\s*b",
        模型名稱,
    )

    if match:
        模型參數量 = float(
            match.group(1)
        )

    # Qwen3:4B 搭配 16GB RAM 的保守預設。
    建議字數 = 3500

    if 模型參數量 is not None:
        if 模型參數量 <= 2:
            建議字數 = 4500

        elif 模型參數量 <= 4:
            建議字數 = 3500

        elif 模型參數量 <= 8:
            建議字數 = 2800

        elif 模型參數量 <= 14:
            建議字數 = 2000

        else:
            建議字數 = 1500

    if 可用記憶體GB is not None:
        if 可用記憶體GB < 3:
            建議字數 = min(
                建議字數,
                1500,
            )

        elif 可用記憶體GB < 6:
            建議字數 = min(
                建議字數,
                2500,
            )

        elif 可用記憶體GB >= 12:
            建議字數 = min(
                max(
                    建議字數,
                    4000,
                ),
                5000,
            )

    return 建議字數


def 切割翻譯文字(
    文字,
    最大字數=3500,
    外文語言="日文",
):
    """
    將長篇文字切成適合翻譯的區塊。

    切割優先順序：
    1. 空白行。
    2. 一般換行。
    3. 句子結尾。
    4. 強制按字數切割。

    不使用重疊區域，避免組合譯文時產生重複內容。
    """
    import re

    文字 = str(
        文字
    )

    文字 = 文字.replace(
        "\r\n",
        "\n",
    ).replace(
        "\r",
        "\n",
    )

    文字 = re.sub(
        r"[ \t]+\n",
        "\n",
        文字,
    )

    文字 = re.sub(
        r"\n{3,}",
        "\n\n",
        文字,
    )

    文字 = 文字.strip()

    if not 文字:
        return []

    段落清單 = [
        段落.strip()
        for 段落 in re.split(
            r"\n\s*\n",
            文字,
        )
        if 段落.strip()
    ]

    小段清單 = []

    for 段落 in 段落清單:
        if len(段落) <= 最大字數:
            小段清單.append(
                段落
            )
            continue

        換行片段 = [
            片段.strip()
            for 片段 in 段落.splitlines()
            if 片段.strip()
        ]

        if (
            len(換行片段) > 1
            and all(
                len(片段) <= 最大字數
                for 片段 in 換行片段
            )
        ):
            小段清單.extend(
                換行片段
            )
            continue

        句子清單 = 切割句子(
            段落,
            外文語言=外文語言,
        )

        for 句子 in 句子清單:
            if len(句子) <= 最大字數:
                小段清單.append(
                    句子
                )

            else:
                小段清單.extend(
                    強制切割文字(
                        句子,
                        最大字數=最大字數,
                    )
                )

    return 組合翻譯區塊(
        小段清單,
        最大字數=最大字數,
    )


def 切割句子(
    文字,
    外文語言="日文",
):
    """
    依中日文及一般西文句末符號切割句子。

    句末符號會保留在原句中。
    """
    import re

    if not 文字:
        return []

    語言 = str(
        外文語言
    ).lower()

    if (
        "日" in 語言
        or "中文" in 語言
        or "漢" in 語言
    ):
        模式 = (
            r"(?<=[。！？!?])"
            r"|(?<=」)"
            r"|(?<=』)"
        )

    else:
        模式 = (
            r"(?<=[.!?])\s+"
        )

    句子清單 = [
        句子.strip()
        for 句子 in re.split(
            模式,
            文字,
        )
        if 句子.strip()
    ]

    if not 句子清單:
        return [
            文字.strip()
        ]

    return 句子清單


def 強制切割文字(
    文字,
    最大字數=3500,
):
    """
    單句超過上限時的最後備援切割。

    優先在日文逗號、中文逗號、分號或空格附近切割，
    找不到適當位置時才直接按字數切割。
    """
    結果 = []

    剩餘文字 = str(
        文字
    ).strip()

    最小切點 = int(
        最大字數 * 0.6
    )

    while len(剩餘文字) > 最大字數:
        候選範圍 = 剩餘文字[
            最小切點:最大字數
        ]

        相對切點 = -1

        for 分隔符號 in (
            "。",
            "、",
            "，",
            "；",
            "：",
            ",",
            ";",
            ":",
            " ",
        ):
            位置 = 候選範圍.rfind(
                分隔符號
            )

            if 位置 > 相對切點:
                相對切點 = 位置

        if 相對切點 >= 0:
            切點 = (
                最小切點
                + 相對切點
                + 1
            )

        else:
            切點 = 最大字數

        區塊 = 剩餘文字[
            :切點
        ].strip()

        if 區塊:
            結果.append(
                區塊
            )

        剩餘文字 = 剩餘文字[
            切點:
        ].strip()

    if 剩餘文字:
        結果.append(
            剩餘文字
        )

    return 結果


def 組合翻譯區塊(
    小段清單,
    最大字數=3500,
):
    """
    將短段落組合成接近最大字數的翻譯區塊。

    段落間以空白行分隔，讓模型保留段落結構。
    """
    區塊清單 = []
    目前段落 = []
    目前字數 = 0

    for 小段 in 小段清單:
        小段 = str(
            小段
        ).strip()

        if not 小段:
            continue

        增加字數 = len(
            小段
        )

        if 目前段落:
            增加字數 += 2

        if (
            目前段落
            and 目前字數 + 增加字數 > 最大字數
        ):
            區塊清單.append(
                "\n\n".join(
                    目前段落
                )
            )

            目前段落 = [
                小段
            ]

            目前字數 = len(
                小段
            )

        else:
            目前段落.append(
                小段
            )

            目前字數 += 增加字數

    if 目前段落:
        區塊清單.append(
            "\n\n".join(
                目前段落
            )
        )

    return 區塊清單


def 建立術語說明(
    術語表,
):
    """
    將術語字典轉成提供給模型的固定譯法說明。
    """
    if not 術語表:
        return ""

    if not isinstance(
        術語表,
        dict,
    ):
        raise TypeError(
            "術語表必須是 dict。"
        )

    行清單 = []

    for 原文, 譯文 in 術語表.items():
        原文 = str(
            原文
        ).strip()

        譯文 = str(
            譯文
        ).strip()

        if 原文 and 譯文:
            行清單.append(
                f"- {原文} → {譯文}"
            )

    if not 行清單:
        return ""

    return (
        "\n固定術語譯法：\n"
        + "\n".join(
            行清單
        )
        + "\n請嚴格使用以上譯法。"
    )


def 呼叫Ollama翻譯(
    模型,
    提示詞,
):
    """
    呼叫 Ollama。

    優先使用 think=False，避免 Qwen3 輸出思考過程；
    若目前 Ollama Python 套件不支援 think 參數，
    則自動改用相容呼叫方式。
    """
    import ollama

    參數 = {
        "model": 模型,
        "messages": [
            {
                "role": "system",
                "content": (
                    "你是專業日文翻譯人員。"
                    "請忠實翻譯，不補寫、不摘要，"
                    "只輸出臺灣繁體中文譯文。"
                ),
            },
            {
                "role": "user",
                "content": 提示詞,
            },
        ],
        "options": {
            "temperature": 0.1,
        },
    }

    try:
        return ollama.chat(
            **參數,
            think=False,
        )

    except TypeError:
        # 相容較舊的 Ollama Python 套件。
        return ollama.chat(
            **參數
        )


def 取Ollama回答文字(
    response,
):
    """
    相容 Ollama 物件及 dict 兩種回應格式。
    """
    if response is None:
        return ""

    if isinstance(
        response,
        dict,
    ):
        message = response.get(
            "message",
            {},
        )

        if isinstance(
            message,
            dict,
        ):
            return str(
                message.get(
                    "content",
                    "",
                )
            )

    message = getattr(
        response,
        "message",
        None,
    )

    if message is not None:
        content = getattr(
            message,
            "content",
            None,
        )

        if content is not None:
            return str(
                content
            )

        if isinstance(
            message,
            dict,
        ):
            return str(
                message.get(
                    "content",
                    "",
                )
            )

    return ""


def 清理模型譯文(
    譯文,
):
    """
    移除 Qwen 偶爾附加的思考標記或格式邊界。

    不修改譯文實際內容。
    """
    import re

    譯文 = str(
        譯文
    ).strip()

    譯文 = re.sub(
        r"<think>.*?</think>",
        "",
        譯文,
        flags=re.DOTALL | re.IGNORECASE,
    ).strip()

    # 模型有時會自行包 Markdown 程式碼圍欄。
    if (
        譯文.startswith("```")
        and 譯文.endswith("```")
    ):
        譯文 = re.sub(
            r"^```[\w-]*\s*",
            "",
            譯文,
        )

        譯文 = re.sub(
            r"\s*```$",
            "",
            譯文,
        )

    return 譯文.strip()
