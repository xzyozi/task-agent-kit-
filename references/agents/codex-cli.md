# Codex CLI の agent 定義

共通の本文構造は `references/agent-anatomy.md` に従う。この文書は、Codex CLI 固有の配置先、キー、権限だけを書く。

## 配置先と形式

| 配置先                      | 形式                     | 本文の置き場所                |
| --------------------------- | ------------------------ | ----------------------------- |
| `.codex/agents/<name>.toml` | TOML（1ファイル1 agent） | `developer_instructions` の値 |

`templates/agent.md` は Markdown のままにする。Codex を選んだ場合だけ、雛形の本文を `developer_instructions` に入れた `.toml` に変換して出力する。

`developer_instructions` には、TOML の複数行リテラル文字列（`'''` で囲む。エスケープ不要）を使う。本文に `'''` が含まれる場合だけ、複数行基本文字列（`"""`）に切り替え、`\` と `"` をエスケープする。出力後は TOML として構文が正しいことを確認する。

## 使うキーと権限の制御場所

使うキーは、この表にあるものだけにする。表にないキーは、公式の仕様で実在を確認できるまで使わない。

| 使うキー                                                                                | 権限の制御場所                                                                                                    |
| --------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| `name`、`description`、`developer_instructions`（必須）                                 | 権限には関与しない                                                                                                |
| `model`、`model_reasoning_effort`、`model_reasoning_summary`、`model_verbosity`（任意） | 権限には関与しない                                                                                                |
| `features.* = false`（機能の無効化）                                                    | sandbox と approval は親セッションから継承し、agent ファイルでは上書きできない。コマンド許可は `rules` で制御する |

## subagent への委譲

親子構成の共通契約は `references/subagents.md` に従う。この節は、Codex CLI 固有のキー、権限、制約だけを書く。

確認元は、公式文書「Subagents」（`https://learn.chatgpt.com/docs/agent-configuration/subagents`。`https://developers.openai.com/codex/subagents` から移転している）。確認日は 2026-11-20。ここに書いた事項は公式文書で確認したもので、実機での動作は確認していない。

### 確認できた事項

- subagent の機能は、現行の Codex で既定で有効。無効にするには、設定の `agents.enabled` を `false` にする。
- 親（メインのスレッド）が委譲するのは、利用者が直接依頼した場合、または適用される `AGENTS.md` や skill の指示が委譲を求めている場合。したがって、親の委譲規則は、親専用の agent 定義ではなく、`AGENTS.md` に書ける。
- 利用者は、プロンプトで子の名前を挙げて委譲を依頼できる。
- 子は、`.codex/agents/<名前>.toml`（プロジェクト）または `~/.codex/agents/`（個人）に、1ファイル1つの TOML で定義する。必須のキーは `name`、`description`、`developer_instructions` の3つ。`name` が識別子の正本で、ファイル名との一致は慣習にとどまる。
- 任意のキーは、`model`、`model_reasoning_effort`、`model_reasoning_summary`、`model_verbosity`。
- 子の機能を減らすには、`features.shell_tool`、`features.apps`、`features.plugins`、`features.memories`、`features.request_permissions_tool` を `false` にする。個別の skill は `skills.config` で無効にする。
- **子は、親の権限、プロバイダ、MCP サーバを継承する。** `sandbox_mode`、`approval_policy`、`model_provider`、`mcp_servers` を子の定義に書いても、親の設定を上書きできない。
- 子の `developer_instructions` で編集を禁じても、それは指示にすぎない。読み取り専用のサンドボックスは作られない。サンドボックスと承認は、親のセッションで設定する。
- 組み込みの子は、`default`（汎用）、`worker`（実装・修正）、`explorer`（読み取り中心の調査）の3つ。同名のカスタム定義があれば、カスタムが優先される。
- 並列に開く子の数の上限は、`agents.max_concurrent_threads_per_session` で設定する。未設定の場合の既定値は、Codex が決める。`agents.max_threads` は旧名の別名。
- 書き込みを伴う並列実行は、競合と調整の負荷が増える。公式文書は、並列は読み取り中心の作業から始めるよう勧めている。

子の例（読み取り専用の調査）。

```toml
name = "worker_a"
description = "<子の役割>"
developer_instructions = '''
ファイルを編集しない。
調査結果は、根拠となるファイルと行を添えて報告する。
'''
```

### 本リポジトリの規則との対応

| 規則（`references/subagents.md`） | Codex CLI での実現方法                                                                                               |
| --------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| 委譲は1階層                       | 子が孫を起動できるかは未確認。子の `developer_instructions` で、再委譲を禁じる。権限機構では強制できない             |
| 権限は親以下                      | 子は親の権限を継承し、広げられない。子を狭めるには、`features.*` を `false` にする。読み取り専用にする強制手段はない |
| subagent の一覧は固定             | 呼べる子を限定する許可リストは未確認。`AGENTS.md` に、委譲先の一覧を書き、一覧にない子へ委譲しないよう指示する       |
| 承認は親だけが取る                | 子は親の承認ポリシーを継承する。承認の確認がどこに表示されるかは未確認                                               |

### 生成してよい構成と、生成しない構成

- **生成してよい構成:** メインのスレッドを親とし、`.codex/agents/<名前>.toml` の専門 subagent を委譲先にする構成。親の委譲規則は、`AGENTS.md` に書く。
- **生成しない構成:** 子を、読み取り専用の権限機構で強制する前提の構成。子の権限は、親のサンドボックスと承認に従うため、強制できない。読み取り専用は、親のセッションの設定で担保する。

### 未確認の事項

次は、公式文書で確認できていない。推測で書かず、利用者が実機で確認する。

- 子が、さらに別の子を起動できるか。
- 呼べる子を限定する許可リスト。
- `name` に、ハイフンを使えるか。公式文書の例は、アンダースコア（`pr_explorer`）を使っている。
- 逐次実行を強制する設定。公式文書は、並列実行を前提に説明している。逐次は、`AGENTS.md` に「1件ずつ委譲し、結果を検証してから次へ進む」と書いて担保する。
- 子の承認確認が、どこに表示されるか。
- 実機での動作。この節の事項は、すべて公式文書の記述であり、実機では確認していない。
