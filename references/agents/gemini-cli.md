# Gemini CLI の agent 定義

共通の本文構造は `references/agent-anatomy.md` に従う。この文書は、Gemini CLI 固有の配置先、キー、権限だけを書く。

## 配置先と形式

| 配置先                     | 形式                   | 本文の置き場所         |
| -------------------------- | ---------------------- | ---------------------- |
| `.gemini/agents/<name>.md` | Markdown + frontmatter | frontmatter の後の本文 |

## 名前の制約

`name` には、小文字・数字・ハイフン・アンダースコアのみ使える。

## 使うキーと権限の制御場所

使うキーは、この表にあるものだけにする。表にないキーは、公式の仕様で実在を確認できるまで使わない。

| 使うキー                                               | 権限の制御場所                                                                                         |
| ------------------------------------------------------ | ------------------------------------------------------------------------------------------------------ |
| `name`、`description`（必須）                          | 権限には関与しない                                                                                     |
| `kind`、`model`、`temperature`、`timeout_mins`（任意） | 権限には関与しない                                                                                     |
| `tools`、`mcpServers`、`max_turns`                     | Policy Engine（`~/.gemini/policies/*.toml`）。agent 定義側に approval に相当するキーは確認できていない |

## 権限プロファイル

`references/permission-profiles.md` のプロファイルを、Gemini CLI の定義で実現する書き方。agent 定義では、`tools` で使えるツールを限る。

確認元は、Gemini CLI の公式文書「File system tools」（`https://geminicli.com/docs/tools/file-system/`）と「Shell tool」（`https://geminicli.com/docs/tools/shell/`）。確認日は 2026-12-07。公式文書の記述で、実機では確認していない。

| プロファイル    | `tools`                                                      | 強制の手段                                                                                                                                   |
| --------------- | ------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------- |
| `read-only`     | `[read_file, list_directory, glob, grep_search]`             | 機構で強制。`write_file` とシェルを与えない                                                                                                  |
| `scoped-write`  | `[read_file, list_directory, glob, grep_search, write_file]` | 書き込みの種類は機構で強制する。公式文書では、`write_file` は利用者の承認が要る。書き込み先の限定は本文のみ。Policy Engine の記法は未確認    |
| `read-only-git` | 書かない                                                     | 本文のみ。シェルのツール名は `run_shell_command`。コマンドを限る設定は、`settings.json` の `tools.core` にあり、agent 定義に書けるかは未確認 |
| `custom`        | 承認した内容に合わせる                                       | 承認した内容による                                                                                                                           |

- `tools` を省略すると、親のセッションのツールをすべて継承する（「subagent への委譲」）。プロファイルでは、必ず `tools` を書く。
- `read-only-git` が必要なタスクでは、「本文のみ」の担保を計画で明示し、承認を得る。承認が得られない場合は、`read-only` に変え、履歴の確認を利用者に依頼する。

## subagent への委譲

親子構成の共通契約は `references/subagents.md` に従う。この節は、Gemini CLI 固有のキー、権限、制約だけを書く。

確認元は、Gemini CLI の公式文書「Subagents」（`https://geminicli.com/docs/core/subagents/`）。確認日は 2026-11-20。ここに書いた事項は公式文書で確認したもので、実機での動作は確認していない。

### 確認できた事項

- subagent は、メインの agent に、同名のツールとして公開される。メインの agent がそのツールを呼ぶと、タスクが子へ委譲され、子は結果をメインの agent へ報告する。
- subagent は既定で有効。無効にするには、`settings.json` の `experimental.enableAgents` を `false` にする。
- 子は、`.gemini/agents/*.md`（プロジェクト）または `~/.gemini/agents/*.md`（個人）に Markdown で定義する。先頭は YAML frontmatter で、本文が子のシステムプロンプトになる。
- frontmatter のキーは次のとおり。

| キー           | 必須 | 内容                                                                           |
| -------------- | ---- | ------------------------------------------------------------------------------ |
| `name`         | 必須 | 子の識別子。ツール名として使われる。小文字・数字・ハイフン・アンダースコアのみ |
| `description`  | 必須 | 子の役割。メインの agent が委譲先を選ぶ根拠になる                              |
| `kind`         | 任意 | `local`（既定）または `remote`                                                 |
| `tools`        | 任意 | 子が使えるツールの一覧。省略すると、親のセッションのツールをすべて継承する     |
| `mcpServers`   | 任意 | 子だけに閉じた MCP サーバの設定                                                |
| `model`        | 任意 | 使うモデル。既定は親と同じ                                                     |
| `temperature`  | 任意 | モデルの temperature                                                           |
| `max_turns`    | 任意 | 子が結果を返すまでの最大ターン数。既定は30                                     |
| `timeout_mins` | 任意 | 最大の実行時間（分）。既定は10                                                 |

- `tools` には、ワイルドカードを使える。`*` はすべてのツール、`mcp_*` はすべての MCP ツール、`mcp_<サーバ名>_*` は特定のサーバのツール。
- **子は、他の子を呼べない。** 子に `*` を与えても、他の agent は見えず、呼べない。委譲の深さは、仕様で1階層に制限されている。
- 子は、独立した会話の履歴で動く。使えるのは、`tools` で与えたツールだけ。
- Policy Engine の `[[rules]]` に `subagent` プロパティを書くと、規則を特定の子だけに限定できる。`subagent` を書かない規則は、すべての agent に適用される。
- 子は、Policy Engine から見ると、仮想のツール名として扱われる。子の名前を `toolName` に指定して、子の利用そのものを拒否できる。
- 利用者は、`@<子の名前>` をプロンプトの先頭に書いて、特定の子へ直接委譲できる。
- `/agents` コマンドで、子の有効・無効を対話的に切り替えられる。`settings.json` の `agents.overrides.<名前>` では、`enabled` や `runConfig`（`maxTurns`、`maxTimeMinutes`）を上書きできる。
- 組み込みの子は、`codebase_investigator`、`cli_help`、`generalist`、`browser_agent`（既定で無効）の4つ。

子の例（最小権限の読み取り専用）。

```yaml
---
name: worker-a
description: <子の役割>
tools:
  - read_file
  - grep_search
max_turns: 10
---
```

### 本リポジトリの規則との対応

| 規則（`references/subagents.md`） | Gemini CLI での実現方法                                                                                    |
| --------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| 委譲は1階層                       | 仕様で担保される。子は他の子を呼べない                                                                     |
| 権限は親以下                      | 子の `tools` を、省略せずに最小で列挙する。`tools` を省略すると、親のツールをすべて継承する                |
| subagent の一覧は固定             | 不要な組み込みの子は、`agents.overrides.<名前>.enabled` で無効にする。呼べる子を限定する許可リストは未確認 |
| 子専用の権限                      | Policy Engine の規則に `subagent = "<名前>"` を書く                                                        |

### 生成してよい構成と、生成しない構成

- **生成してよい構成:** メインのセッションを親とし、`.gemini/agents/<名前>.md` の専門 subagent を委譲先にする構成。
- **生成しない構成:** 親専用の agent 定義を置き、それを親として起動する構成。公式文書で、その起動方法を確認できていない。

### 未確認の事項

次は、公式文書で確認できていない。推測で書かず、利用者が実機で確認する。

- Policy Engine の規則の記法。公式文書の中に、`[[rules]]` と `action`、`toolName`、`commandPrefix` を使う例と、`[[rule]]` と `decision` を使う例の2種類がある。どちらが正しいかは確認できていない。
- 親専用の agent 定義を置いて、親として起動する方法。
- 呼べる子を限定する許可リスト。
- 複数の子を並列に実行できるか、その上限。逐次は、親の本文で「1件ずつ委譲し、結果を検証してから次へ進む」と指示して担保する。
- 子の承認確認が、どのセッションに表示されるか。
- 実機での動作。この節の事項は、すべて公式文書の記述であり、実機では確認していない。
