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

規則に書くプロパティは、`capability`、`match`、`effect` と、必要な場合の `exclude` だけにする。

`match` は、文字列ではなくリストで書く。文字列で書くと、Kiro がその agent 定義を認識せず、ローカルエージェントの一覧に出ない（Kiro IDE での試用で確認した）。

### 読み取りと書き込みの規則の組み方

- **読み取り**: `fs_read` は全体（`["**"]`）を `allow` にし、認証情報のファイルだけを `deny` にする。対象のフォルダだけを `allow` にすると、範囲外のファイルの存在確認や、参照先の読み取りのたびに確認が出て、作業が止まる。範囲外のファイルを読む目的は、本文に限定して書く。
- **パターン**: `fs_read` と `fs_write` のパターンでは、`*` は1つの階層の中だけに当たり、`**` は階層をまたいで当たる。どの階層にも当てるには、`**/` を付けて書く。例: `"**/.env*"`。`**/` のない `".env*"` は、ルート直下にしか当たらない。
- **書き込み先の限定**: 規則には、`match` に当てはまっても対象から外す `exclude` を書ける。書いてよい場所を `ask`（または `allow`）にし、`["**"]` から書いてよい場所を `exclude` で除いたものを `deny` にする。これで、書いてよい場所以外への書き込みを、すべて拒否できる。`exclude` を使わずに `["**"]` を `deny` にすると、`deny` が勝つため、書いてよい場所も拒否される。
- 書いてよい場所以外に書かないことは、権限の設定に加えて、本文の実行境界でも書く。

```yaml
permissions:
  rules:
    - capability: fs_read
      match: ["**"]
      effect: allow
    - capability: fs_read
      match: ["**/.env*", "**/*.key", "**/*.pem", "**/token.json", "**/*secret*"]
      effect: deny
    - capability: fs_write
      match: ["reports/**"]
      effect: ask
    - capability: fs_write
      match: ["**"]
      exclude: ["reports/**"]
      effect: deny
    - capability: shell
      match: ["**"]
      effect: deny
```

この例の `reports/` は、書いてよい場所の例である。実際の場所は、タスクに合わせて決める。`exclude` もリストで書く。

確認元は、Kiro の公式文書「Permissions」（`https://kiro.dev/docs/permissions.md`）。確認日は 2026-12-04。公式文書では、`deny` > `ask` > `allow` の順で、scope の間に優先はなく、最も厳しい結果が勝つ（deny-overrides）。

Kiro IDE 1.6.32 で、検証用の agent（`fs_write` を `["**"]` で `ask`、`["**"]` から `reports/**` を `exclude` したものを `deny`）を使って、次を確認した。

- `reports/` の外への `fs_write` は `deny` と判定され、確認なしで拒否された。`ask` より `deny` が勝った。
- `reports/` の中への `fs_write` は `exclude` で `deny` から外れて `ask` と判定され、利用者の承認の後に書き込まれた。
- `fs_read` を `["**"]` で `allow`、`"**/.env*"` などを `deny` にした agent では、ルート直下の `.env.test` の読み取りが、確認なしで拒否された。拒否の理由には、agent の定義の規則（`Source: agent-profile`）が示された。同じ agent で、`README.md` は確認なしで読み取れた。
- `tools` に `shell` を含め、`shell` を `["**"]` で `deny` にした agent では、コマンドの実行（ツール名 `run_command`）が確認なしで拒否され、実行されなかった。
- 本文で書き込みを禁止した agent では、agent がツールを呼ぶ前に断ることがある。その場合、権限の設定は判定に使われない。権限の設定を確かめるときは、本文で判断させない検証用の agent を使う。

## `tools`（必須）

Kiro の定義には、`tools` を必ず書く。省略すると、ツールを何も使えない agent になる恐れがある。Kiro の GitHub Issue（kirodotdev/Kiro #7839）に、省略した agent がファイルを読めず、読んだふりをした報告がある。報告は CLI 2.1.0 の JSON 形式のもので、IDE での挙動は未確認である。

確認元は、Kiro の公式文書「Built-in tools」（`https://kiro.dev/docs/tools.md`）。確認日は 2026-12-04。

- 値には、カテゴリのタグ（`read`、`write`、`shell`、`web`）と、ツール名（`list_directory` など）を書ける。
- 公式文書では、`read` は `read_file`、`list_directory`、`file_search`、`grep_search` などを含み、`write` は `fs_write`、`fs_append`、`str_replace`、`delete_file` を含む。
- 必要な最小のタグとツール名だけを書く。`["*"]` と `@builtin` は使わない。
- タグやツール名の意味が確認できない場合は、推測で別のものを足さず、確認できなかったと報告する。
- `tools` は使えるツールを決め、`permissions` は使えるツールの許可・確認・拒否を決める。役割が違うため、両方を書く。

### IDE での確認結果

Kiro IDE 1.6.32 で、次を確認した。公式文書の説明と一致しない点がある。

- `tools: [read, write]` の agent では、直接使えるツールは `read_file`、`fs_write`、`str_replace` だけだった。ディレクトリの一覧と検索のツールがなく、対象のファイルを列挙できずに停止した。新しいチャットセッションで選び直しても、一覧と検索のツールは使えなかった。`read` タグだけでは、一覧と検索のツールを含まない。
- `tools` に `list_directory`、`file_search`、`grep_search` を加え、新しいチャットセッションを始めると、この3つが使えた。直接ではなく、`load_resource` で読み込んでから `tool_call` で実行する形式だった。
- `file_search` の結果だけで列挙すると、サブディレクトリのファイルが漏れた。`list_directory` で列挙し直すと、漏れはなくなった。
- `fs_append` と `delete_file` は、どちらの設定でも使えるツールの一覧になかった。公式文書の `write` タグの説明とは一致しない。
- 定義のファイルは、保存した直後に読み込まれた。ただし、作業中のチャットセッションには、ツールの変更が反映されなかった。
- custom agent として動いている間も、agent が自分を「汎用の Kiro」と答えることがあった。
- `tools: [read, list_directory, file_search, grep_search, fs_write]` の agent は、新しいチャットセッションで、`fs_write` を使って報告ファイルを作成できた。`write` の代わりにツール名で書いた `fs_write` は効く。
- `fs_write` は、存在しないフォルダ（`reports/`）を、ファイルの作成時に作った。

これを踏まえ、次のとおりにする。

- 対象の列挙や検索が必要な agent には、`read` に加えて `list_directory`、`file_search`、`grep_search` を書く。例: `tools: [read, list_directory, file_search, grep_search]`。
- 列挙は `list_directory` で行い、サブディレクトリも辿るよう、本文の手順に書く。
- 書き込みがファイルの新規作成だけで足りる agent には、`write` の代わりに `fs_write` を書く。`write` は、公式文書では `delete_file` を含む。
- 削除を許さない agent の本文では、「削除の手段がない」と書かず、「削除しない。必要になったら停止して報告する」と書く。
- 書き込み先のフォルダを、初期設定で事前に作らない。`fs_write` が作成時に作る。
- 定義を作成・変更した後の確認は、新しいチャットセッションで行う。agent を選び、使えるツールの一覧を答えさせる。どの agent で動いているかは、agent の自己申告ではなく、ツールの一覧で判断する。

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
