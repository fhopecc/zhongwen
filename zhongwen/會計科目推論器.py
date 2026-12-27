"""從日記帳訓練預訓練中文 BERT，預測一借一貸科目。"""
import argparse
import random
from pathlib import Path
import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset
from transformers import AutoConfig, AutoModel, AutoTokenizer
from huggingface_hub import snapshot_download
from safetensors.torch import save_file

預訓練模型 = "hfl/rbt3"
模型目錄 = Path.cwd() / "會計科目推論器_BERT"
安全模型目錄 = Path.home() / ".cache" / "會計科目推論器" / "rbt3"
最大長度 = 64


def 取得安全預訓練模型():
    """只對可信任的 HFL 官方舊權重執行一次 pickle 載入及格式轉換。"""
    安全權重 = 安全模型目錄 / "model.safetensors"
    if 安全權重.is_file():
        return 安全模型目錄
    安全模型目錄.mkdir(parents=True, exist_ok=True)
    snapshot_download(repo_id=預訓練模型, local_dir=str(安全模型目錄),
                      allow_patterns=["config.json", "pytorch_model.bin", "vocab.txt",
                                      "tokenizer.json", "tokenizer_config.json",
                                      "special_tokens_map.json", "added_tokens.json"])
    舊權重 = 安全模型目錄 / "pytorch_model.bin"
    if not 舊權重.is_file():
        raise FileNotFoundError(f"找不到權重：{舊權重}")
    權重 = torch.load(舊權重, map_location="cpu", weights_only=False)
    if not isinstance(權重, dict) or not all(isinstance(v, torch.Tensor) for v in 權重.values()):
        raise ValueError("預訓練權重不是張量字典")
    # clone() 真正解除共享記憶體；contiguous() 單獨使用不夠。
    save_file({k: v.detach().clone().contiguous() for k, v in 權重.items()}, str(安全權重))
    return 安全模型目錄


def 取得訓練資料(擁有者="稜剛"):
    from 財務.日記帳 import 日記帳
    df = 日記帳(擁有者).df
    必要 = {"日期", "備註", "科目", "借", "貸"}
    if not 必要.issubset(df.columns):
        raise ValueError(f"缺少欄位：{必要 - set(df.columns)}")
    df = df.dropna(subset=["日期", "備註", "科目"]).copy()
    df["備註"] = df["備註"].astype(str).str.strip()
    df["科目"] = df["科目"].astype(str).str.strip()
    df = df[(df["備註"] != "") & (df["科目"] != "")]
    資料 = []
    for (_, 事項), 分錄 in df.groupby(["日期", "備註"], sort=False):
        借 = 分錄.loc[分錄["借"] > 0, "科目"].tolist()
        貸 = 分錄.loc[分錄["貸"] > 0, "科目"].tolist()
        if len(借) == len(貸) == 1 and 分錄["借"].sum() == 分錄["貸"].sum():
            資料.append((事項, 借[0], 貸[0]))
    if not 資料:
        raise ValueError("沒有符合一借一貸且借貸平衡的資料")
    return 資料


class 會計科目推論器(nn.Module):
    def __init__(self, 科目數, 從磁碟載入=False):
        super().__init__()
        if 從磁碟載入:
            self.bert = AutoModel.from_config(AutoConfig.from_pretrained(模型目錄, local_files_only=True))
        else:
            self.bert = AutoModel.from_pretrained(取得安全預訓練模型(), use_safetensors=True,
                                                  local_files_only=True)
        維度 = self.bert.config.hidden_size
        self.借方 = nn.Linear(維度, 科目數)
        self.貸方 = nn.Linear(維度, 科目數)

    def forward(self, input_ids, attention_mask):
        cls = self.bert(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state[:, 0]
        return self.借方(cls), self.貸方(cls)


class 會計資料集(Dataset):
    def __init__(self, 資料, tokenizer, 科目編碼):
        self.資料, self.tokenizer, self.科目編碼 = 資料, tokenizer, 科目編碼

    def __len__(self):
        return len(self.資料)

    def __getitem__(self, i):
        事項, 借, 貸 = self.資料[i]
        x = self.tokenizer(事項, max_length=最大長度, truncation=True,
                           padding="max_length", return_tensors="pt")
        return (x["input_ids"][0], x["attention_mask"][0],
                torch.tensor(self.科目編碼[借]), torch.tensor(self.科目編碼[貸]))


def 分割資料(資料):
    # 同一會計事項不跨訓練及驗證集。
    事項 = sorted({r[0] for r in 資料})
    random.Random(42).shuffle(事項)
    驗證事項 = set(事項[:max(1, round(len(事項) * 0.2))]) if len(事項) > 1 else set()
    return ([r for r in 資料 if r[0] not in 驗證事項],
            [r for r in 資料 if r[0] in 驗證事項])


def 儲存模型(模型, tokenizer, 科目):
    模型目錄.mkdir(parents=True, exist_ok=True)
    模型.bert.config.save_pretrained(模型目錄)
    tokenizer.save_pretrained(模型目錄)
    torch.save({"模型": {k: v.detach().cpu() for k, v in 模型.state_dict().items()},
                "科目": 科目}, 模型目錄 / "模型.pt")


def 載入模型(裝置):
    資料 = torch.load(模型目錄 / "模型.pt", map_location="cpu", weights_only=True)
    tokenizer = AutoTokenizer.from_pretrained(模型目錄, local_files_only=True)
    模型 = 會計科目推論器(len(資料["科目"]), 從磁碟載入=True)
    模型.load_state_dict(資料["模型"])
    return 模型.to(裝置).eval(), tokenizer, 資料["科目"]


def 訓練(資料, 裝置, 回合=5, 批量=4):
    科目 = sorted({科 for _, 借, 貸 in 資料 for 科 in (借, 貸)})
    科目編碼 = {科: i for i, 科 in enumerate(科目)}
    tokenizer = AutoTokenizer.from_pretrained(取得安全預訓練模型(), local_files_only=True)
    模型 = 會計科目推論器(len(科目)).to(裝置)
    訓練資料, 驗證資料 = 分割資料(資料)
    if not 訓練資料:
        raise ValueError("訓練資料不足")
    train_loader = DataLoader(會計資料集(訓練資料, tokenizer, 科目編碼), batch_size=批量, shuffle=True)
    valid_loader = (DataLoader(會計資料集(驗證資料, tokenizer, 科目編碼), batch_size=批量)
                    if 驗證資料 else None)
    optimizer = torch.optim.AdamW(模型.parameters(), lr=2e-5)
    loss_fn = nn.CrossEntropyLoss()
    print(f"訓練 {len(訓練資料)} 筆；驗證 {len(驗證資料)} 筆；科目 {len(科目)} 種")
    最佳準確率 = -1.0
    for epoch in range(回合):
        模型.train()
        總損失 = 0.0
        for ids, mask, 借, 貸 in train_loader:
            ids, mask, 借, 貸 = [x.to(裝置) for x in (ids, mask, 借, 貸)]
            optimizer.zero_grad()
            預測借, 預測貸 = 模型(ids, mask)
            loss = loss_fn(預測借, 借) + loss_fn(預測貸, 貸)
            loss.backward()
            optimizer.step()
            總損失 += loss.item()
        正確 = 總數 = 0
        if valid_loader:
            模型.eval()
            with torch.no_grad():
                for ids, mask, 借, 貸 in valid_loader:
                    ids, mask, 借, 貸 = [x.to(裝置) for x in (ids, mask, 借, 貸)]
                    預測借, 預測貸 = 模型(ids, mask)
                    正確 += ((預測借.argmax(-1) == 借) & (預測貸.argmax(-1) == 貸)).sum().item()
                    總數 += len(借)
        準確率 = 正確 / 總數 if 總數 else 0.0
        print(f"回合 {epoch+1}/{回合}，平均損失 {總損失/len(train_loader):.4f}，"
              f"借貸同時正確率 {準確率:.1%}" if 總數 else
              f"回合 {epoch+1}/{回合}，平均損失 {總損失/len(train_loader):.4f}（無驗證集）")
        if 準確率 > 最佳準確率:
            最佳準確率 = 準確率
            儲存模型(模型, tokenizer, 科目)
    return 載入模型(裝置)


def 推論(模型, tokenizer, 科目, 事項):
    裝置 = next(模型.parameters()).device
    x = tokenizer(事項, max_length=最大長度, truncation=True, return_tensors="pt").to(裝置)
    模型.eval()
    with torch.no_grad():
        借, 貸 = 模型(x["input_ids"], x["attention_mask"])
    return 科目[借.argmax(-1).item()], 科目[貸.argmax(-1).item()]


def main():
    parser = argparse.ArgumentParser(description="日記帳 BERT 一借一貸科目推論")
    parser.add_argument("--user", default="稜剛")
    parser.add_argument("--train", action="store_true")
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=4)
    args = parser.parse_args()
    if args.epochs < 1 or args.batch_size < 1:
        parser.error("epochs 和 batch-size 必須大於 0")
    torch.manual_seed(42)
    裝置 = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"運算裝置：{裝置}")
    if (模型目錄 / "模型.pt").is_file() and not args.train:
        模型, tokenizer, 科目 = 載入模型(裝置)
        print(f"已載入模型：{模型目錄}")
    else:
        資料 = 取得訓練資料(args.user)
        print(f"取得訓練資料：{len(資料)} 筆")
        模型, tokenizer, 科目 = 訓練(資料, 裝置, args.epochs, args.batch_size)
        print(f"已儲存並載入最佳模型：{模型目錄}")
    while True:
        try:
            事項 = input("會計事項（結束離開）：").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if 事項 == "結束":
            break
        if 事項:
            借, 貸 = 推論(模型, tokenizer, 科目, 事項)
            print(f"借方：{借}；貸方：{貸}")


if __name__ == "__main__":
    main()
