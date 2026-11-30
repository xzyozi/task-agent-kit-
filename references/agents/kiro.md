# Kiro の agent 定義

共通の本文構造は `references/agent-anatomy.md` に従う。この文書は、Kiro 固有の配置先、キー、権限だけを書く。

## 配置先と形式

| 配置先                   | 形式                   | 本文の置き場所         |
| ------------------------ | ---------------------- | ---------------------- |
| `.kiro/agents/<name>.md` | Markdown + frontmatter | frontmatter の後の本文 |

## 使うキーと権限の制御場所

使うキーは、この表にあるものだけにする。表にないキーは、公式の仕様で実在を確認できるまで使わない。

| 使うキー                                                                   | 権限の制御場所                                                      |
| -------------------------------------------------------------------------- | ------------------------------------------------------------------- |
| `tools`、`excludedTools`、`includeMcpJson`、`includePowers`、`permissions` | agent 内の `permissions.rules`（`capability` / `match` / `effect`） |

## 権限の書き方

`effect` は `allow` / `ask` / `deny` の3つを使える。複数に一致した場合の優先順位は `deny` > `ask` > `allow`。

- `allow`: 対象範囲内の読み取りと、副作用のない確認コマンド。
- `ask`: 副作用のある操作。
- `deny`: 対象範囲外の操作と、危険な操作。

権限は最小にする。読み取りだけで足りるタスクには、書き込みと実行の権限を与えない。すべてを `ask` にすると承認が増えて使いにくくなるため、安全に確認できる操作は `allow` にする。

`capability` の名前は、`shell`、`fs_write`、`fs_read` を使う。ほかの名前は、Kiro の公式の権限文書で実在を確認してから使う。

`match` は、文字列ではなくリストで書く。文字列で書くと、Kiro がその agent 定義を認識せず、ローカルエージェントの一覧に出ない（Kiro IDE での試用で確認した）。

```yaml
permissions:
  rules:
    - capability: shell
      match: ["**"]
      effect: deny
```

## `tools`（必須）

Kiro の定義には、`tools` を必ず書く。省略すると、ツールを何も使えない agent になる恐れがある。Kiro の GitHub Issue（kirodotdev/Kiro #7839）に、省略した agent がファイルを読めず、読んだふりをした報告がある。報告は CLI 2.1.0 の JSON 形式のもので、IDE での挙動は未確認である。

- 値には、IDE 1.0 の Markdown 形式の例で使われている短縮タグ `read`、`write`、`shell`、`web` を使う。公式の一覧は取得できていない（第三者のサンプルで確認した）。
- 読み取り専用の agent には、`tools: [read]` のように、必要な最小のタグだけを書く。`["*"]` は使わない。
- タグの意味が確認できない場合は、推測で別のタグを足さず、確認できなかったと報告する。
- `tools` は使えるツールを決め、`permissions` は使えるツールの許可・確認・拒否を決める。役割が違うため、両方を書く。

## subagent への委譲

親子構成の共通契約は `references/subagents.md` に従う。この節は、Kiro 固有のキー、権限、制約だけを書く。

確認元は、Kiro の公式文書「Invoking as sub-agents」（`https://kiro.dev/docs/custom-agents/subagents.md`）と「Permissions」（`https://kiro.dev/docs/permissions.md`）。確認日は 2026-11-20。

### 確認できた事項

- `.kiro/agents/` のカスタム agent は、IDE・CLI・Web・Mobile のいずれでも subagent として呼べる。
- 親は、各 agent の `description` から委譲先を選ぶ。利用者が名前で指定することもできる。存在しない agent 名を指定すると、既定の agent へ代替されず失敗する。
- 子は、独立した会話の履歴とコンテキストで動く。steering、MCP サーバ、ワークスペースのファイルアクセス、権限の設定は親と共有する。
- 親（オーケストレーター）が委譲するには、親の `tools` に `subagent` が必要。ないと委譲できない。
- 委譲先を限定するには、`subagent` の代わりに `subagent/<名前>` を `tools` に列挙する。`@builtin` と `*` は、任意の agent を起動できる `invoke_sub_agent` を含むため、親に使わない。
- 子のツールは、子自身の定義の `tools` で決まる。親の `tools` では制限できない。
- 子のツール呼び出しは、親セッションの権限と、子自身の `permissions` の両方で判定する。厳しい結果が勝つ。
  - どちらかが `deny` なら拒否する。
  - どちらかが `ask` なら確認する。
  - 親セッションに該当する規則がなければ、子の規則が `allow` でも確認する。
  - 子の `allow` は、親セッションが許す範囲を超えない。
- `capability: subagent` の規則は、子を確認なしで起動するかだけを決める。子のツール呼び出しは承認しない。
- ヘッドレス実行では、親セッションが許可しない子のツール呼び出しは拒否される。
- 子を承認なしで起動する場合、`permissions.rules` に次の形で書く。`match` はリストで書く。

```yaml
---
name: <親の名前>
description: <親の役割>
tools: [read, "subagent/worker-a", "subagent/worker-b"]
permissions:
  rules:
    - capability: subagent
      match: ["worker-a", "worker-b"]
      effect: allow
---
```

### 本リポジトリの規則との対応

| 規則（`references/subagents.md`） | Kiro での実現方法                                                                    |
| --------------------------------- | ------------------------------------------------------------------------------------ |
| 委譲は1階層                       | 子の `tools` に `subagent`、`subagent/<名前>`、`@builtin`、`*` を含めない            |
| 権限は親以下                      | 親子の権限を両方で判定し、厳しいほうが勝つ。子の定義でも、必要な最小のタグだけにする |
| subagent の一覧は固定             | 親の `tools` に `subagent/<名前>` を列挙する                                         |
| 承認は親だけが取る                | CLI V3 では、子の承認確認は利用者のセッションに表示される                            |

### 未確認の事項

次は、公式文書で確認できていない。推測で書かず、利用者が実機で確認する。

- 子が `subagent` ツールを持つ場合に、孫を起動できるか。上の規則1は、子に `subagent` を与えないことで担保する。
- IDE での `subagent/<名前>` の記法。公式文書は CLI V3 の手順として記載している。
- 逐次実行を強制する設定。公式文書では、並列実行が既定の挙動として説明されている。逐次は、親の本文で「1件ずつ委譲し、結果を検証してから次へ進む」と指示して担保する。
