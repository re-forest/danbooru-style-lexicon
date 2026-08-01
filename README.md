# danbooru-style-lexicon

[English](README.en.md) | [繁體中文（台灣）](README.zh-TW.md)

這是一套衍生自 Danbooru 的視覺風格詞彙庫與 Hermes 外掛，可將簡單的
風格需求擴寫成適合 Krea2 Turbo 工作流程使用的英文提示詞片段。

## 提供的功能

- 固定版本的詞彙庫快照，共有 568 筆紀錄：250 筆可輸出、318 筆封鎖，
  以及 44 筆核心項目。
- `style_lexicon_search`：搜尋相關的風格候選項目。
- `style_lexicon_get`：依穩定 ID 讀取指定紀錄。
- `expand-krea2-style` skill：引導 Hermes 將詞彙庫當作補充知識使用，
  而不是把它當成完整的提示詞產生器。

預期流程如下：

1. 使用者以自然語言向 Hermes 提供簡單的風格描述。
2. Hermes 將描述翻譯或解讀成英文搜尋概念。
3. 外掛回傳相關的詞彙庫片段。
4. Hermes 挑選有用的片段；若詞彙庫未涵蓋需求，也可以補充一般英文。
5. Hermes 產生英文提示詞或風格片段，交給下一階段的 ComfyUI Krea2
   Turbo 工作流程使用。

## 適用範圍與限制

- 這不是完整的 Danbooru 標籤資料庫。
- 只有 `krea2_emit: true` 的紀錄可作為源自詞彙庫的提示詞片段輸出。
- 被封鎖的紀錄不可直接從詞彙庫輸出，但不代表 Hermes 不能以一般自然
  語言表達相同概念。
- 詞彙庫內容是由大型語言模型協助產生的草稿，尚未逐筆人工潤飾。
- 這個外掛是針對 Hermes 與 Krea2 Turbo 工作流程設計，不保證在所有
  大型語言模型或影像模型上都有相同行為。
- 本專案為獨立專案，與 Danbooru 無關。

## 安裝

Hermes 外掛與 skill 的安裝方式請參閱 [INSTALL.md](INSTALL.md)。

## 開發與驗證

執行可重現的測試套件：

```powershell
python -m unittest discover -s tests -v
```

驗證詞彙庫並檢查搜尋行為：

```powershell
python scripts/validate_lexicon.py
python scripts/probe_retrieval.py
```

建立可發布的外掛壓縮檔：

```powershell
python scripts/build_release.py
```

## 資料來源與授權

本詞彙庫衍生自公開的
[`CheNing233/datasets_danbooru_tag_wiki`](https://huggingface.co/datasets/CheNing233/datasets_danbooru_tag_wiki)
資料集，並針對本專案的搜尋與提示詞擴寫用途進行轉換。

本專案的程式碼與原創文件以 MIT License 釋出。衍生自來源的 wiki 文字，
仍受原始貢獻者與來源所適用的條款及姓名標示要求約束。
