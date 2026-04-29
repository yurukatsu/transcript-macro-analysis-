# 新しいセンチメント分析トピックの追加方法

新たな分析テーマを `BaseSentimentTopic` の派生クラスとして追加する手順をまとめる。
パイプラインの Stage 1 (抽出処理) は基盤側で完結しているので、利用者が定義する
のは **「何を抽出するか」** と **「どうスコアリングするか」** の 2 点のみ。

[English version is here](adding_topics.md).

## どの基底クラスを継承するか

| 用途                  | 選択基準                                                                                |
| --------------------- | -------------------------------------------------------------------------------------- |
| `BaseSentimentTopic`  | デフォルト。発言を `[-2, +2]` のトピック固有スケールでスコアリングしたい場合           |
| `BaseTopic`           | スコア無しの純粋な構造化抽出（例: 言及された企業をリスト化するだけ）                  |

マクロ分析テーマ（コスト転嫁・capex センチメント・AI 雇用見通し・クレジット悪化
など）は基本的にスコアリングを伴うので、`BaseSentimentTopic` をデフォルトに。

## 手順

### 1. Mention スキーマを定義する

`SentimentMention` を継承し、トピック固有のフィールドを追加する。フィールドには
**必ず `Field(description=...)` を書く** こと。description は LLM の JSON schema
に乗るので抽出精度に直結する。

```python
# src/transcript_macro_analysis/topics/datacenter_capex.py

from typing import Literal

from pydantic import Field

from ..core.sentiment import BaseSentimentTopic, SentimentMention

CapexDirection = Literal["expanding", "maintaining", "cutting", "unclear"]


class DatacenterCapexMention(SentimentMention):
    direction: CapexDirection | None = Field(
        default=None,
        description=(
            "従前計画と比較して、データセンター capex を拡大 / 維持 / 縮小 "
            "しているか。判断不能なら 'unclear'。"
        ),
    )
    bottleneck: str | None = Field(
        default=None,
        description=(
            "言及された具体的なボトルネック（'GPU supply', 'power', "
            "'permitting' 等）。言及がなければ null。"
        ),
    )
    is_quantitative: bool = Field(
        default=False,
        description="数値（金額・成長率など）が示されている場合に True。",
    )
```

ポイント:

- `SentimentMention` を継承すると `sentiment: Sentiment` フィールドが自動で入る
- 値の集合が決まっているフィールドは `Literal["..."]` を使う。LLM は閉じた集合
  に従いやすくなる
- セクションに当該情報が無い可能性があるフィールドは `Optional` (`default=None`)
  にする。required にすると LLM が無理やり埋めて hallucination する

### 2. Topic クラスを定義する

```python
class DatacenterCapexTopic(BaseSentimentTopic):
    name = "datacenter_capex"
    description = (
        "データセンター / AI インフラ capex の議論: 投資ペース、需要シグナル、"
        "供給ボトルネック (GPU・電力・許認可)。スコアが高いほど投資継続に強気。"
    )
    mention_schema = DatacenterCapexMention

    def score_rubric(self) -> dict[int, str]:
        return {
            -2: "capex を大幅に削減、または計画されていた建設を停止。需要鈍化が明示的。",
            -1: "プロジェクトの縮小または先送り。ペイバックに対し慎重なトーン。",
             0: "混在: 一部進行・一部停止、または中立的なコメント。",
            +1: "計画通りまたは小幅な引き上げ。需要可視性が良好。",
            +2: "計画を超える積極的拡大。capacity-constrained で需要が供給を上回る。",
        }
```

### 3. (任意) 関連性プリフィルタをカスタマイズ

トピックが滅多に話題にならない場合、`is_relevant` を override して明らかに無関係
なセクションを LLM に送らないようにする。**チェックは軽量・false-positive 寄り**
で書くこと — false negative はチャンスを潰す、false positive は単に LLM を呼ぶ
だけで実害が小さい。

```python
KEYWORDS = ("data center", "datacenter", "GPU", "AI infrastructure", "capex")

class DatacenterCapexTopic(BaseSentimentTopic):
    ...

    def is_relevant(self, section_text: str) -> bool:
        lowered = section_text.lower()
        return any(k.lower() in lowered for k in KEYWORDS)
```

### 4. Topic を登録する

(a) `topics/` パッケージから再 export:

```python
# src/transcript_macro_analysis/topics/__init__.py

from .datacenter_capex import DatacenterCapexMention, DatacenterCapexTopic
from .pricing_power import PricingPowerMention, PricingPowerTopic

__all__ = [
    "DatacenterCapexMention",
    "DatacenterCapexTopic",
    "PricingPowerMention",
    "PricingPowerTopic",
]
```

(b) CLI registry (`scripts/_lib.py`) に追加:

```python
class TopicName(str, Enum):
    datacenter_capex = "datacenter_capex"
    pricing_power = "pricing_power"
    # 自分のトピック名をここに追加

TOPIC_REGISTRY = {
    ...
    TopicName.your_topic: (YourTopic, YourMention),
}
```

これで `--topic your_topic` が `scripts/run_extractor.py` /
`scripts/inspect_prompts.py` の両方から自動で利用可能になる。

## スコア rubric の設計

Rubric はトピックで最も重要な部分。プロンプトにそのまま埋め込まれるため、
曖昧な anchor は確実にノイズの多いスコアを生む。

### 必須要件

- **`-2, -1, 0, 1, 2` の 5 つすべてに anchor を書く。** 1 つ欠けるとそのスコア
  に対し anchor 無しになる
- **方向を一貫させる。** "高スコア" の意味を 1 つ決めたら（マクロテーマに対する
  強気度合い）、rubric 内で反転させない
- **anchor 同士は排他的に。** ある発言は理想的には 1 つの anchor にきれいに当て
  はまるべき。2 つに当てはまる文が頻発するなら anchor の言葉を絞り直す
- **anchor は検証可能に。** "concrete pricing actions taken" のような表現は
  根拠引用で証明できる。"a positive tone" は証明できない

### 強い anchor / 弱い anchor

| 強い (推奨)                                                                   | 弱い (避ける)                |
| ----------------------------------------------------------------------------- | ---------------------------- |
| "Aggressive, fast pass-through (immediate or pre-emptive pricing actions)"   | "Very positive on pricing"   |
| "Cutting capex sharply or pausing planned builds; demand softening"           | "Bearish capex"              |
| "Stated explicitly with concrete details (numbers, timing, named programs)"   | "High confidence"            |

左列は LLM に「探すべき行動シグナル」を提示している。右列はトートロジー。

### このリポジトリでの方向性ルール

**スコアの方向は「トピック自体に対する強気度合い」で統一**する。「企業にとって
良い」かどうかではない。理由は明快で、マクロ分析は企業横断集計を行うため、
「企業にとっての好材料」はセクター間で符号が反転してしまう（例: 高油価は
産油会社にとっては好材料、航空会社には悪材料）。トピック単位の方向に固定する
ことで、業種横断集計が意味を持つ。

## トピックのテストを書く

`tests/topics/` 以下に既存のパターンに沿って書く:

```python
# tests/topics/test_datacenter_capex.py

from transcript_macro_analysis.core.sentiment import (
    BaseSentimentTopic,
    SentimentMention,
)
from transcript_macro_analysis.topics.datacenter_capex import (
    DatacenterCapexMention,
    DatacenterCapexTopic,
)


def test_topic_inherits_sentiment_machinery() -> None:
    assert issubclass(DatacenterCapexTopic, BaseSentimentTopic)
    assert issubclass(DatacenterCapexMention, SentimentMention)


def test_score_rubric_covers_all_five_anchors() -> None:
    rubric = DatacenterCapexTopic().score_rubric()
    assert set(rubric.keys()) == {-2, -1, 0, 1, 2}
    for v in rubric.values():
        assert isinstance(v, str) and v.strip()
```

LLM をモックした end-to-end 動作確認は
[`tests/extractors/test_section_extractor.py`](../tests/extractors/test_section_extractor.py)
と [`tests/conftest.py`](../tests/conftest.py) の `FakeLLMClient` を参照。

## 抽出を回す

トピックを `scripts/_lib.py` に登録（上記 Step 4(b)）すれば、汎用 CLI が
そのまま使える:

```bash
uv run python scripts/run_extractor.py --topic your_topic
uv run python scripts/run_extractor.py --topic your_topic --scope transcript
```

Python スクリプトからフルコーパスを回す場合:

```python
from transcript_macro_analysis import JsonFileDataSource
from transcript_macro_analysis.extractors.section_extractor import (
    SectionLevelExtractor,
)
from transcript_macro_analysis.llm.openai import OpenAIClient
from transcript_macro_analysis.stores.jsonl_store import JsonlStore
from transcript_macro_analysis.topics.datacenter_capex import (
    DatacenterCapexMention,
    DatacenterCapexTopic,
)

source = JsonFileDataSource("data/raw")
topic = DatacenterCapexTopic()
llm = OpenAIClient(model="gpt-4o-mini")  # ローカルなら OllamaClient
store = JsonlStore(
    "data/extractions",
    registry={topic.name: DatacenterCapexMention},
)
extractor = SectionLevelExtractor(llm=llm, topic=topic, store=store)

extractor.run(source.iter_pairs())  # キャッシュ済みは自動スキップ
```

ストアは `(event_id, topic)` の処理済みペアを覚えているので、再実行すると続きから
進む。

## ありがちな落とし穴

- **LLM が知り得ないメタデータを LLM に書かせない。** `event_id`、
  `section_type`、`section_name` を required にしない。これらはエクストラクタ
  側で post-hoc に stamp される
- **citation hallucination.** `sentiment.citations` は section text の verbatim
  部分文字列でなければならない。デフォルトプロンプトでこのルールを強制している
  ので、`build_extraction_prompt` を override する場合もこの規約を残す
- **広すぎる関連性フィルタ.** `is_relevant` は最適化であり正しさの境界ではない。
  迷ったら関連あり扱いに倒す
- **スキーマの破壊的変更.** 既存 `Mention` のフィールドを rename / 削除すると、
  `data/extractions/{topic}.jsonl` の旧行が deserialise に失敗する。
  `topic.name` を `pricing_power_v2` などに変えて新規ストアにする
- **方向性が暗黙的.** `description` で「スコア高 = ◯◯に強気」と明示する。
  暗黙だと LLM も後段集計も符号を反転しがち
