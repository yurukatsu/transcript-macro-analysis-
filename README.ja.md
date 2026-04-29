# transcript-macro-analysis

[English README is here](README.md).

LSEG earnings call トランスクリプトを LLM で分析するためのフレームワーク。
コスト転嫁・データセンター capex・AI による雇用影響・プライベートクレジット悪化
など、各分析テーマを **Topic クラス**として実装し、企業横断で構造化された
（引用に紐付いた）`Mention` 列を生成する。

## アーキテクチャ

各レイヤを抽象基底クラス (ABC) で定義した 2 段階パイプライン:

```
DataSource  →  Extractor  ──Section ごと、Topic ごと──>  Mentions (Pydantic)
                  │                                       │
                  └─ LLM ──structured_output──┐           │
                                              ▼           ▼
                                         Topic prompt    Store (JSONL)
                                                          │
                                                          ▼
                                                       Aggregator → Aggregation
```

- **Stage 1 — Extraction.** `(transcript, headline)` ペアごとに、各 Section を
  LLM に渡し、Topic に応じた構造化抽出 (`Mention[]`) を得る。citations は section
  text の verbatim 部分文字列に縛る。
- **Stage 2 — Aggregation.** 蓄積された Mention を時系列・業種・センチメント
  分布などの軸で集計する横断分析。

各レイヤは `Base*` ABC を [`core/`](src/transcript_macro_analysis/core) に置き、
具象実装は同階層の sibling パッケージに分けてある。

## セットアップ

```bash
uv sync
```

`pyproject.toml` で hatchling backend を宣言済みなので
`uv run python -c "import transcript_macro_analysis"` がそのまま動く。

## クイックスタート

[`scripts/run_extractor.py`](scripts/run_extractor.py) は汎用ランナー —
[`scripts/_lib.py`](scripts/_lib.py) の registry から `--topic` で
選んで 1 イベントに対し抽出する:

```python
from pathlib import Path

from transcript_macro_analysis import JsonFileDataSource
from transcript_macro_analysis.extractors.section_extractor import (
    SectionLevelExtractor,
)
from transcript_macro_analysis.llm.ollama import OllamaClient
from transcript_macro_analysis.stores.jsonl_store import JsonlStore
from transcript_macro_analysis.topics.pricing_power import (
    PricingPowerMention,
    PricingPowerTopic,
)

source = JsonFileDataSource(Path("data/raw"))
transcript, headline = source.load("16583227")  # FedEx

topic = PricingPowerTopic()
llm = OllamaClient(model="qwen3.5:0.8b", num_ctx=16384)
store = JsonlStore(
    "data/extractions",
    registry={topic.name: PricingPowerMention},
)
extractor = SectionLevelExtractor(llm=llm, topic=topic, store=store)

extractor.run([(transcript, headline)])
mentions = store.query(topic.name, event_id="16583227")
```

CLI から:

```bash
uv run python scripts/run_extractor.py --topic pricing_power
uv run python scripts/run_extractor.py --topic datacenter_capex --scope transcript
```

利用可能なトピックは [`scripts/_lib.py`](scripts/_lib.py) の
`TOPIC_REGISTRY` に列挙。トピッククラスができていれば 1 行追加するだけで
CLI に反映される。

### Section 単位 vs. Transcript 単位の抽出

2 つの具象 Extractor が選択可能:

- `SectionLevelExtractor` — Section ごと (Prepared Remarks / Q&A / ...) に
  1 LLM コール。ローカライズ精度が高く、section 帰属は extractor 側で stamp。
  デフォルトで上記スクリプトが使用
- `TranscriptLevelExtractor` — 全 Section を `=== Section: ... ===` マーカ付き
  で 1 つの prompt に詰めて **1 LLM コール**。Q&A が Prepared Remarks を引く
  ような **クロスセクション推論** に有利。section 帰属は引用文の verbatim
  サブストリング検索で post-hoc に復元

API コールせずにプロンプト中身を確認するには:

```bash
uv run python scripts/inspect_prompts.py --scope section     # default
uv run python scripts/inspect_prompts.py --scope transcript
```

## ディレクトリ構成

```
src/transcript_macro_analysis/
├── core/                    # 抽象基底クラス (契約)
│   ├── llm.py               # BaseLLMClient
│   ├── data_source.py       # BaseDataSource
│   ├── store.py             # BaseStore
│   ├── extractor.py         # BaseExtractor
│   ├── aggregator.py        # BaseAggregator
│   ├── topic.py             # BaseTopic
│   ├── sentiment.py         # Sentiment / SentimentMention / BaseSentimentTopic
│   ├── schema.py            # BaseMention / BaseAggregation
│   ├── metadata.py          # BaseMetadataResolver
│   └── types.py             # TranscriptModel / HeadlineModel (lsegkd エイリアス)
├── llm/                     # LLM クライアント具象
│   ├── openai.py            # OpenAIClient (本番デフォルト)
│   ├── anthropic.py         # AnthropicClient (Claude Opus / Sonnet / Haiku)
│   └── ollama.py            # OllamaClient (ローカル / テスト用)
├── data_sources/            # データソース具象
│   └── json_file.py         # JsonFileDataSource
├── stores/                  # ストア具象
│   └── jsonl_store.py       # JsonlStore
├── extractors/              # エクストラクタ具象
│   ├── section_extractor.py    # SectionLevelExtractor    (Section 1 つ = 1 call)
│   ├── transcript_extractor.py # TranscriptLevelExtractor (transcript 全体で 1 call)
│   └── _render.py              # ダイアログ / roster の共通レンダリング
├── aggregators/             # Stage-2 アグリゲータ具象
│   └── event_sentiment.py   # EventSentimentAggregator (event 1 行に集約)
├── metadata/                # イベントメタデータ resolver 具象
│   └── parquet_cache.py     # ParquetEventMetadataResolver
└── topics/                  # 分析テーマ具象
    ├── pricing_power.py            # PricingPowerTopic
    ├── cost_hedging_margin.py      # CostHedgingMarginTopic
    ├── oil_geopolitical_risk.py    # OilGeopoliticalRiskTopic
    ├── datacenter_capex.py         # DatacenterCapexTopic
    ├── ai_workforce_displacement.py # AIWorkforceDisplacementTopic
    └── private_credit_deterioration.py # PrivateCreditDeteriorationTopic
```

## イベントメタデータ層

集計時に mentions と企業 / セクター / Ticker を JOIN するためのレイヤ。
**ソース知識を `src/` に閉じ込めない**ため 2 段構成:

- **Bootstrap (1 回限り)**: [`scripts/build_event_metadata.py`](scripts/build_event_metadata.py)
  が全 headline と `data/raw/security_code_list.csv` を主 RIC で JOIN し、
  `data/processed/event_metadata.parquet` を書き出す
- **Runtime (恒久)**: `ParquetEventMetadataResolver` が `BaseEventMetadataResolver`
  ABC 越しにその parquet を読む

将来ソースが API / DB に変わっても、build script を差し替えるだけで `src/`
側は無傷。

```python
from transcript_macro_analysis import ParquetEventMetadataResolver

resolver = ParquetEventMetadataResolver("data/processed/event_metadata.parquet")
df = resolver.to_dataframe()  # mentions 側との JOIN キー
resolver.resolve("16583227")  # 単一イベントのメタを dict で
```

## 拡張ポイント

| 何を足す？             | 何を継承する？                            | どこに置く？        |
| ---------------------- | ---------------------------------------- | ------------------- |
| 分析トピック           | `BaseSentimentTopic` (or `BaseTopic`)    | `topics/`           |
| LLM プロバイダ         | `BaseLLMClient`                          | `llm/`              |
| データソース           | `BaseDataSource`                         | `data_sources/`     |
| ストレージ             | `BaseStore`                              | `stores/`           |
| 抽出粒度               | `BaseExtractor` (turn 単位 / RAG など)   | `extractors/`       |
| イベントメタデータ     | `BaseEventMetadataResolver`              | `metadata/`         |
| 集計                   | `BaseAggregator`                         | `aggregators/`      |

`BaseSentimentTopic` の派生クラスに必要なものは 3 つ:

1. `name` / `description` クラス属性
2. `mention_schema` — `SentimentMention` を継承し、トピック固有フィールドを
   `Field(description=...)` で記述（description は LLM の JSON schema にも乗る）
3. `score_rubric()` — `[-2, +2]` の 5 段階それぞれの意味を返す関数。
   この rubric はそのままプロンプトに埋め込まれるので、anchor のないスコアは
   発生しない設計

詳細は [docs/adding_topics.ja.md](docs/adding_topics.ja.md) を参照。

## テスト

```bash
uv run pytest
```

[`tests/conftest.py`](tests/conftest.py) に `FakeLLMClient` と最小の
`transcript`/`headline` ビルダーを置いてあるので、モデル呼び出しや実データ
ファイル無しで全テストが走る。

## ドキュメント

- [docs/adding_topics.md](docs/adding_topics.md) — 新トピック追加マニュアル (英語)
- [docs/adding_topics.ja.md](docs/adding_topics.ja.md) — 同上（日本語）

## 開発

```bash
uv run isort .
uv run ruff check --fix .
uv run ruff format .
```

公開関数・メソッドはすべて Google-style docstring (`Args:` / `Returns:` /
必要に応じて `Raises:`) で書く。新規コードもこの規約に揃えること。
