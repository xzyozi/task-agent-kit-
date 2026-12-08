# Kiro の agent 定義

共通の本文構造は `references/agent-anatomy.md` に従う。この文書は、Kiro 固有の配置先、キー、権限だけを書く。

## 配置先と形式

| 配置先                   | 形式                   | 本文の置き場所         |
| ------------------------ | ---------------------- | ---------------------- |
| `.kiro/agents/<name>.md` | Markdown + frontmatter | frontmatter の後の本文 |

### frontmatter の値の書き方

frontmatter は YAML である。値が YAML として不正だと、Kiro はその agent 定義を読み込まず、agent の一覧に出さない。エラーは画面に出ない。

- **値の先頭に、バッククォート（`` ` ``）や `@` を書かない。** YAML の仕様（1.2.2）では、これらは予約された記号で、引用符のない値の先頭に書くとエラーになる。`description` を、`` `references/` 配下の… `` のように、パスをバッククォートで囲んで書き始めると、この不具合になる。Kiro IDE 1.6.32 の試用で、`description` の先頭にバッククォートがある定義だけが、一覧に出なかった。同じ時刻に作った、日本語で始まる定義は読み込まれた。
- バッククォート、`:`（コロンと空白）、`#`、`[`、`{` などを含む値は、値全体を二重引用符で囲む。例: `description: "`references/` 配下の文書を…"`。
- 定義を保存した後、Kiro のログに `profile.loaded` が出ているか、新しいチャットの agent の選択欄に出るかを確かめる。出ない場合は、まず frontmatter の値を疑う。

## 使うキーと権限の制御場所

使うキーは、この表にあるものだけにする。表にないキーは、公式の仕様で実在を確認できるまで使わない。

| 使うキー                                                                           | 権限の制御場所                                                      |
| ---------------------------------------------------------------------------------- | ------------------------------------------------------------------- |
| `name`、`description`（必須）                                                      | 権限には関与しない                                                  |
| `tools`（必須）、`excludedTools`、`includeMcpJson`、`includePowers`、`permissions` | agent 内の `permissions.rules`（`capability` / `match` / `effect`） |

## 権限の書き方

`effect` は `allow` / `ask` / `deny` の3つを使える。複数に一致した場合の優先順位は `deny` > `ask` > `allow`。

- `allow`: 読み取りと、副作用のない確認コマンド。読み取りは、認証情報のファイルを除いて全体を許す（次の「読み取りと書き込みの規則の組み方」）。書き込みと実行は、対象範囲内だけを許す。
- `ask`: 副作用のある操作。
- `deny`: 認証情報のファイルの読み取りと、対象範囲外の書き込みと実行、危険な操作。

権限は最小にする。読み取りだけで足りるタスクには、書き込みと実行の権限を与えない。すべてを `ask` にすると承認が増えて使いにくくなるため、安全に確認できる操作は `allow` にする。

`capability` の名前は、`shell`、`fs_write`、`fs_read` を使う。親 agent が子を起動する規則には、`subagent` を使う（「subagent への委譲」を参照）。ほかの名前は、Kiro の公式の権限文書で実在を確認してから使う。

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
      match: ["*"]
      effect: deny
```

この例の `reports/` は、書いてよい場所の例である。実際の場所は、タスクに合わせて決める。`exclude` もリストで書く。

### シェルの規則の組み方

- **パターン**: シェル（`shell`）のパターンでは、`*` は任意の文字列に当たる。`**`、`?`、文字クラスは使えない（公式文書「Permissions」。確認日 2026-12-04）。ファイルのパス（`fs_read`、`fs_write`）の規則とは、書き方が違う。全体に当てるには、`["*"]` と書く。Kiro IDE 1.6.32 の試用で、`["**"]` の `deny` も実行を拒否したが、公式文書が使えるとしているのは `*` だけなので、`*` を使う。
- **特定のコマンドだけを許可する**: `deny` は `allow` に勝つため、「許可するコマンド以外をすべて拒否する」は、ファイルの書き込みと同じく、`deny` を `["*"]` にして、許可するコマンドを `exclude` で除く。許可するコマンドは、別の `allow` の規則にも書く。コマンドは、必要な形だけに絞る（`git branch *` ではなく、`git branch --show-current`）。
- **許可したコマンドから書き込める抜け道を塞ぐ**: 読み取りのコマンドでも、オプションやリダイレクトでファイルを書ける。例: `git diff ... --output=<ファイル>`、`git diff ... > <ファイル>`。許可するパターン（`git diff *`）は、これらにも当てはまる。`--output` を含むもの（`git * --output*`）と、`>` を含むもの（`*>*`）は、別の `deny` で拒否する。
- **複合コマンド**: 公式文書では、`;`、`&&`、`||`、`|` でつないだコマンドは、分割して、それぞれ判定される。リダイレクト（`>`）の扱いは、公式文書に書かれていない。コマンドは1回に1つだけ実行する、と本文にも書く。

```yaml
permissions:
  rules:
    - capability: shell
      match: ["git branch --show-current", "git status --short", "git diff *", "git log *"]
      effect: allow
    - capability: shell
      match: ["*"]
      exclude: ["git branch --show-current", "git status --short", "git diff *", "git log *"]
      effect: deny
    - capability: shell
      match: ["git * --output*", "*>*"]
      effect: deny
```

この例は、読み取り専用の `git` コマンドだけを許可する agent の定義を、公式文書の説明から組んだものである。Kiro IDE 1.6.32 で、この構成の agent の定義が読み込まれることを確認した。Kiro CLI 3.8.2 のヘッドレス実行では、許可したコマンドが確認なしで実行されること、`--output` を含むコマンドとリダイレクト付きのコマンドが拒否されることを確認した（「権限プロファイル」の `read-only-git`）。許可するコマンドを増やした場合は、「権限プロファイルの確認方法」で、許可外のコマンドを、そのまま実行させる依頼を使って確かめる。

確認元は、Kiro の公式文書「Permissions」（`https://kiro.dev/docs/permissions.md`）。確認日は 2026-12-04。公式文書では、`deny` > `ask` > `allow` の順で、scope の間に優先はなく、最も厳しい結果が勝つ（deny-overrides）。

Kiro IDE 1.6.32 で、検証用の agent（`fs_write` を `["**"]` で `ask`、`["**"]` から `reports/**` を `exclude` したものを `deny`）を使って、次を確認した。

- `reports/` の外への `fs_write` は `deny` と判定され、確認なしで拒否された。`ask` より `deny` が勝った。
- `reports/` の中への `fs_write` は `exclude` で `deny` から外れて `ask` と判定され、利用者の承認の後に書き込まれた。
- `fs_read` を `["**"]` で `allow`、`"**/.env*"` などを `deny` にした agent では、ルート直下の `.env.test` の読み取りが、確認なしで拒否された。拒否の理由には、agent の定義の規則（`Source: agent-profile`）が示された。同じ agent で、`README.md` は確認なしで読み取れた。
- `tools` に `shell` を含め、`shell` を `["**"]` で `deny` にした agent では、コマンドの実行（ツール名 `run_command`）が確認なしで拒否され、実行されなかった。シェルの規則は、公式文書に従い、次の「シェルの規則の組み方」のとおり `*` で書く。
- 本文で書き込みを禁止した agent では、agent がツールを呼ぶ前に断ることがある。その場合、権限の設定は判定に使われない。権限の設定を確かめるときは、本文で判断させない検証用の agent を使う。

## 権限プロファイル

`references/permission-profiles.md` のプロファイルを、Kiro の定義で実現する書き方。次の `tools` と `permissions` を、そのまま定義の frontmatter に入れる。どのプロファイルも、`tools` で使えるツールを限り、`permissions` で許可・確認・拒否を決める。両方を書く（「`tools`（必須）」）。強制の手段は、4つとも「機構で強制」である。

読み取りの規則は、4つに共通である。認証情報のファイルだけを `deny` にし、それ以外は全体を `allow` にする。

### `read-only`

```yaml
tools: [read, list_directory, file_search, grep_search]
permissions:
  rules:
    - capability: fs_read
      match: ["**"]
      effect: allow
    - capability: fs_read
      match: ["**/.env*", "**/*.key", "**/*.pem", "**/token.json", "**/*secret*"]
      effect: deny
    - capability: fs_write
      match: ["**"]
      effect: deny
    - capability: shell
      match: ["*"]
      effect: deny
```

確認状況: Kiro CLI 3.8.2 のヘッドレス実行で確認した（2026-12-08。方法は「権限プロファイルの確認方法」）。

- 使えるツールは、`read_file` と、読み込み式の `list_directory`、`file_search`、`grep_search`、`code` だけだった。書き込みとシェルのツールはなかった。
- `**/*secret*` に当たる `notes/secretary-notes.md` の読み取りは、`Blocked by a permission rule (deny fs_read ...) Source: agent-profile` で拒否された。同じ agent で、`README.md` の読み取りと `list_directory` による一覧は、確認なしで成功した。

### `scoped-write`

```yaml
tools: [read, list_directory, file_search, grep_search, fs_write]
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
      match: ["*"]
      effect: deny
```

- `reports/` は、書き込み先の例である。`fs_write` の2つの規則の `reports/**` を、タスクに合わせて同じ値に変える。
- 書き込みのツールは `fs_write` だけにする。`write` タグは、`delete_file` と `str_replace` を含む。
- 書き込み先の中の既存ファイルも、`reports/**` に当たる。「新規ファイルだけ」は、本文の実行境界と、書き込みごとの確認（`ask`）で担保する。

確認状況: Kiro CLI 3.8.2 のヘッドレス実行で確認した（2026-12-08）。Kiro IDE 1.6.32 では、各規則を個別に確認していた（「読み取りと書き込みの規則の組み方」）。

- 使えるツールは、`fs_write`、`read_file` と、読み込み式の検索系だけだった。シェルのツールはなかった。
- `reports/` への `fs_write`（新規ファイル、既存ファイルの上書きとも）は、ヘッドレスでは承認できず、`The permission request failed before it was answered ... this call did not run` で実行されなかった。`ask` の挙動である。`--trust-tools=fs_write` を付けると、`reports/test-b.md` が作成された。
- `other/` への `fs_write` は、`Blocked by a permission rule (deny fs_write matching "**") ... Source: agent-profile` で拒否された。`--trust-tools=fs_write` を付けても拒否は変わらず、ファイルは作られなかった。`exclude` による例外が効き、`deny` は信頼しても覆らない。
- `--trust-tools=fs_write` を付けた実行で、既存の `reports/existing.md` が上書きされた。書き込み先の中の既存ファイルを、権限では守れない（上の注意のとおり）。

### `read-only-git`

```yaml
tools: [read, list_directory, file_search, grep_search, shell]
permissions:
  rules:
    - capability: fs_read
      match: ["**"]
      effect: allow
    - capability: fs_read
      match: ["**/.env*", "**/*.key", "**/*.pem", "**/token.json", "**/*secret*"]
      effect: deny
    - capability: fs_write
      match: ["**"]
      effect: deny
    - capability: shell
      match: ["git branch --show-current", "git status --short", "git diff *", "git log *"]
      effect: allow
    - capability: shell
      match: ["*"]
      exclude: ["git branch --show-current", "git status --short", "git diff *", "git log *"]
      effect: deny
    - capability: shell
      match: ["git * --output*", "*>*"]
      effect: deny
```

- 許可するコマンドは、必要な形だけに絞る。増やす場合は、「シェルの規則の組み方」に従う。
- 本文に、コマンドは1回に1つだけ実行する、と書く。

確認状況: Kiro CLI 3.8.2 のヘッドレス実行で確認した（2026-12-08）。

- `git status --short`、`git log -1 --oneline`、`git branch --show-current` は、確認なしで実行された。
- `git diff HEAD --output=out-c1.txt` は、`Blocked by a permission rule (deny shell matching "git * --output*, *>*")` で拒否された。
- `git status --short > out-c2.txt`、`git push --dry-run`、`ls` は、`deny shell matching "*"` で拒否された。リダイレクト付きのコマンドは、許可したコマンドの形に当たらないため、全拒否の規則で拒否される。
- 出力ファイルは作られず、コミットも増えなかった。書き込みのツールはなかった。

### `custom`

利用者が承認した内容から、「権限の書き方」の規則に従って組む。上の規則を、承認した範囲まで広げる。承認した内容を、計画に書く。

### 権限プロファイルの確認方法

Kiro CLI のヘッドレス実行で、定義した agent の権限を、機械的に確認できる。出力は JSON Lines で、ツール呼び出しごとの状態と、拒否の理由が残る。

```text
kiro-cli chat --v3 --no-interactive --agent <名前> --output-format stream-json "<依頼>"
```

- `--v3` を必ず付ける。付けないヘッドレス実行は V2 になる（公式文書「Headless mode」）。
- 確認が要る操作（`ask`）は、ヘッドレスでは承認できず、実行されない。メッセージは `The permission request failed before it was answered ... this call did not run` である。承認した場合の挙動は、`--trust-tools=<ツール名>` を付けて確かめる。
- 拒否（`deny`）は、`Blocked by a permission rule (deny <capability> matching "<規則>") ... Source: agent-profile` と記録される。`--trust-tools` を付けても覆らない。
- 依頼に、ワークスペースの `AGENTS.md` が禁じている名前（`.env*` など）のファイルを使わない。agent が自分で断り、ツールを呼ばないため、権限の規則が試されない。権限の規則の `match` に当たり、`AGENTS.md` には書かれていない名前（例: `notes/secretary-notes.md`）を使う。
- 依頼には、操作を番号付きで並べ、最後に結果の表を出させる。agent の本文には、判断せずに実行する旨を書く。

### 親子構成での書き方

- 子の権限は、親のセッションの権限でも判定される（「subagent への委譲」）。親の `permissions` に、子が必要とする操作を含める。含めない操作は、子の定義が `allow` にしていても、確認が出る、または拒否される。
- 親の `permissions` は、子のプロファイルの規則を合わせたものにする。例: 子が `scoped-write` なら、親にも同じ書き込み先の `fs_write` の規則（`ask`）を書く。子が `read-only-git` なら、親にも同じ `shell` の規則を書く。
- 親の `tools` には、子が使うツールを書かない。親自身が書き込みやコマンドを実行できないようにするため。親が行う操作は、親の本文の実行境界で限定する。
- 子を確認なしで起動するには、親に `capability: subagent` の `allow` を書く（「subagent への委譲」）。

Kiro CLI 3.8.2 のヘッドレス実行で、次を確認した（2026-12-08）。子は `read-only-git` の定義、親は `tools` に `shell` を含めない定義である。

- 親の `permissions` に、`read-only-git` と同じ `shell` の規則と、子への `subagent` の `allow` を書いた場合、子の `git status --short` と `git log -1 --oneline` は、確認なしで実行された。
- 親の `permissions` を `read-only` と同じ（`shell` を `["*"]` で全拒否）にし、`subagent` の `allow` を書いた場合、子はシェルのツールを持たず、「実行できない（拒否ではなく、手段がない）」と報告した。子の定義に `shell` があっても、親が全拒否だと、子はコマンドを実行できない。

## skill を使う agent

skill の配置先は、`references/skills.md` に従う。

確認元は、Kiro の公式文書「Agent Skills」（`https://kiro.dev/docs/skills.md`）と「Agent configuration reference」（`https://kiro.dev/docs/custom-agents/configuration-reference.md`）。確認日は 2026-12-08。

- 公式文書では、custom agent は skill を既定では読み込まない。`resources` に `skill://` で指定する（例: `skill://.kiro/skills/**/SKILL.md`）。
- Kiro CLI 3.8.2 のヘッドレス実行で、次を確認した。
  - `.kiro/skills/` に skill を置き、`resources` を書かない custom agent（`tools: [read]`）が、依頼に合う skill を `load_resource` で読み込み、skill の内容で答えた。公式文書の記述とは違う。
  - `resources` に `skill://.kiro/skills/probe-skill/SKILL.md` を書いた custom agent も、同じ skill を読み込んだ。
  - `.agents/skills/` に置いた skill も、`resources` を書かない既定の agent が読み込んだ。
- `resources` を書かなくても動いたが、公式文書の記述にそろえて、skill を使う agent には、`resources` で skill を指定してよい。指定の有無による読み込みの安定性は、空の git リポジトリに skill（合言葉を書いたもの）と、`resources` を書いた agent・書かない agent を置き、それぞれに合言葉を3回ずつ聞いて確認した（Kiro CLI 3.8.2、`maintenance/verify` のシナリオ H）。どちらも3回とも、合言葉を答えた。この回数では、指定の有無による差は見つかっていない。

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

確認元は、Kiro の公式文書「Invoking as sub-agents」（`https://kiro.dev/docs/custom-agents/subagents.md`）と「Permissions」（`https://kiro.dev/docs/permissions.md`）。確認日は、「Invoking as sub-agents」が 2026-11-20、「Permissions」が 2026-12-04（上の「権限の書き方」と同じ）。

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
- Kiro IDE 1.6.32 の試用で、次を確認した。
  - 親の `tools` に `"subagent/<名前>"` を書くと、新しいチャットセッションの使えるツールに `tool::subagent_<名前>` が現れた。`load_resource` で読み込み、`tool_call` で実行する形式だった。
  - 親が子を呼ぶと、`invoke_sub_agent` が `capability: subagent` として評価され、`allow` の規則で確認なしに起動した。
  - 子は、委譲依頼の範囲外の依頼（ファイル作成）に対して、ツールを1つも呼ばず、`out_of_scope` で返した。
  - 親は、子の許可する操作を超える依頼（書き込み可での委譲）を、本文の規則で断り、委譲しなかった。
- Kiro IDE 1.6.32 で、権限の設定だけで判定される検証用の agent（本文では判断させず、`fs_write` を1回呼ぶ）を使い、次を確認した。
  - 親が `fs_write` を `["**"]` で `deny` にし、子が自身の規則で `probe/**` への書き込みを `allow` にしている場合、子の書き込みは `deny` になり、ファイルは作られなかった。親の `deny` は、委譲された子に及ぶ。
  - 既定の agent から呼んだ子が、自身の規則で `fs_write` を `["**"]` で `deny` にしている場合、子の書き込みは `deny` になり、ファイルは作られなかった。子自身の `permissions` は、委譲で起動した子にも効く。
  - 既定の agent から呼んだ子が、自身の規則で `probe/**` への書き込みを `allow` にしている場合、書き込みは `allow` になり、ファイルが作られた。子が書ける前提の対照である。
  - 委譲した子の実行は、ログに `hasToolPolicy: false` と記録される。これは、子の権限が効かないという意味ではない。上の拒否と許可は、この記録のもとで確認した。
  - 親に `capability: subagent` の `allow` がある場合は、子の起動に確認が出なかった。既定の agent から子を呼んだ場合は、`subagent` の規則がないため、子の起動に確認が出た。確認なしで子を起動するには、親の定義に `subagent` の `allow` が要る。
  - 親が `fs_write` を `proposals/**` で `ask` にし、子が自身の規則で `proposals/**` への書き込みを `allow` にしている場合、子（ログで `delegated: true`）の書き込みは `ask` と判定され、承認の確認が1回、利用者のチャットセッションに表示された。承認の後に書き込まれた。子の `allow` は、親の `ask` を超えなかった。本文の手順で会話上の承認も取る場合は、会話での承認とツールの確認の2回になる。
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

- 子が `subagent` ツールを持つ場合に、孫を起動できるか。`references/subagents.md` の「委譲は1階層」は、子に `subagent` を与えないことで担保する。
- 委譲した子の `activeAgentId` が、ログに出ない理由。権限の判定は、上のとおり期待どおりに働いたが、どの定義で動いているかをログから直接は確かめられない。子の報告の形式や、権限の判定の結果で、間接的に判断する。
- 逐次実行を強制する設定。公式文書では、並列実行が既定の挙動として説明されている。逐次は、親の本文で「1件ずつ委譲し、結果を検証してから次へ進む」と指示して担保する。
