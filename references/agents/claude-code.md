# Claude Code の agent 定義

共通の本文構造は `references/agent-anatomy.md` に従う。この文書は、Claude Code 固有の配置先、キー、権限だけを書く。

## 配置先と形式

| 配置先                     | 形式                   | 本文の置き場所         |
| -------------------------- | ---------------------- | ---------------------- |
| `.claude/agents/<name>.md` | Markdown + frontmatter | frontmatter の後の本文 |

## 使うキーと権限の制御場所

使うキーは、この表にあるものだけにする。表にないキーは、公式の仕様で実在を確認できるまで使わない。

| 使うキー                                     | 権限の制御場所                                                                                |
| -------------------------------------------- | --------------------------------------------------------------------------------------------- |
| `name`、`description`（必須）                | 権限には関与しない                                                                            |
| `tools`、`disallowedTools`、`permissionMode` | コマンド単位の allow / ask / deny は `.claude/settings.json` に書く。agent 定義側では書けない |

## subagent への委譲

親子構成の共通契約は `references/subagents.md` に従う。この節は、Claude Code 固有のキー、権限、制約だけを書く。

確認元は、Claude Code の公式文書「Create custom subagents」（`https://code.claude.com/docs/en/sub-agents`）。確認日は 2026-11-20。ここに書いた事項は公式文書で確認したもので、実機での動作は確認していない。

### 確認できた事項

- `.claude/agents/<name>.md` の agent は、subagent として呼べる。必須の frontmatter は `name` と `description` だけ。
- 同名の定義がある場合の優先順位は、管理設定、`--agents` フラグ、`.claude/agents/`、`~/.claude/agents/`、プラグインの順。
- frontmatter のキー名は、表記が公式と完全に一致しないと無視される。エラーは出ない。`disallowedTools` や `permissionMode` のような camelCase の綴りを確認する。
- 親は、`description` から委譲先を選ぶ。利用者が名前で指定することもできる。
- ファイルを追加・変更すると、数秒以内に検出される。再起動は不要。ただし `--add-dir` で追加したディレクトリは監視されないため、再起動が必要。
- 子の `tools` は、使えるツールの許可リスト。`disallowedTools` は拒否リストで、両方ある場合は `disallowedTools` を先に適用する。`tools` を省略すると、利用可能なツールをすべて継承する。
- `AskUserQuestion` は、`tools` に書いても、子には与えられない。
- 親（`claude --agent <名前>` で起動したメインスレッド）が呼べる子を限定するには、`tools` に `Agent(<名前>, <名前>)` を書く。`Agent` を `tools` に含めない場合、その親は subagent を起動できない。この限定の記法は、`--agent` で起動したメインスレッドだけで効く。子の定義の中では、括弧の中の指定は無視される。
- 限定の許可リストに含まれない子を起動しようとすると、要求は失敗する。親には、許可された子の種類だけが示される。
- 特定の子だけを無効にするには、設定の `permissions.deny` に `Agent(<名前>)` を書く。`<名前>` は子の `name` と一致させる。`--disallowedTools "Agent(<名前>)"` でも指定できる。
- 子の定義の `tools` に `Agent` を含める、または `tools` を省略すると、その子は孫を起動できる。既定の入れ子は、メインの会話から数えて3階層まで。孫の起動を止めるには、子の `tools` から `Agent` を外すか、`disallowedTools` に `Agent` を入れる。`CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH` に `1` を設定すると、入れ子をなくせる。
- `permissionMode` は、親の権限モードに従って扱いが変わる。
  - 親が `bypassPermissions`、`acceptEdits`、`auto` の場合、子は親と同じモードで動く。子の `permissionMode` は無視される。
  - 親が `plan` の場合、子も `plan` のまま。
  - 親が `default` または `dontAsk` の場合、子の `permissionMode` が有効になる。ただし `bypassPermissions` の指定は、親のモードが優先される。
  - 子で未設定の場合は、親のモードを継承する。
- コマンド単位の拒否は、設定の `permissions.deny` に書く。親にも子にも適用される。`disallowedTools` に `Bash(git push *)` のような指定を書いても、Bash ツール全体が外れる。
- 並列実行の上限は、既定で20。`CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS` で変更できる。メインの会話から起動したカスタム subagent は、既定でバックグラウンドで動く。
- バックグラウンドの子が承認を必要とした場合、確認はメインのセッションに表示される。
- プラグインで配布された subagent では、`permissionMode`、`mcpServers`、`hooks` は無視される。

親の例（`claude --agent <親の名前>` で起動する）。

```yaml
---
name: <親の名前>
description: <親の役割>
tools: Agent(worker-a, worker-b), Read
---
```

子の例（孫を起動させない）。

```yaml
---
name: worker-a
description: <子の役割>
tools: Read, Grep, Glob
---
```

### 本リポジトリの規則との対応

| 規則（`references/subagents.md`） | Claude Code での実現方法                                                                                              |
| --------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| 委譲は1階層                       | 子の `tools` を省略せず、`Agent` を含めない。必要なら `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH` を `1` にする            |
| 権限は親以下                      | 子の `tools` を最小にする。親を `default` で運用する（親が `bypassPermissions` などの場合、子のモードを狭められない） |
| subagent の一覧は固定             | 親を `claude --agent` で起動し、`tools` に `Agent(<名前>, ...)` を列挙する                                            |
| 承認は親だけが取る                | `AskUserQuestion` は子に与えられない。バックグラウンドの子の承認確認は、メインのセッションに表示される                |

### 未確認の事項

次は、公式文書で確認できていない。推測で書かず、利用者が実機で確認する。

- 逐次実行を強制する設定。公式文書では、メインの会話から起動したカスタム subagent はバックグラウンドで動くと説明されている。逐次は、親の本文で「1件ずつ委譲し、結果を検証してから次へ進む」と指示して担保する。
- 通常のメインの会話（`--agent` を使わない場合）で、呼べる子を許可リストで限定する方法。拒否リスト（`permissions.deny`）で個別に無効にする方法しか確認していない。
- 実機での動作。この節の事項は、すべて公式文書の記述であり、実機では確認していない。
