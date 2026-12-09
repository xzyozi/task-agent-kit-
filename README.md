# task-agent-kit

特定タスクを消化する agent 構成（入口・安全規約・agent 定義）を、新しいプロジェクトで
素早く立ち上げるためのテンプレートリポジトリ。

このリポジトリ自体がテンプレートである。clone（または GitHub の「Use this template」）した
プロジェクトのルートで、agent が `SETUP.md` に従って対話しながら穴埋めする。

## 使い方

1. このリポジトリを clone する（または「Use this template」で新規リポジトリを作る）。
2. clone したプロジェクトのルートを agent で開く。`AGENTS.md` が `SETUP.md` の実行を指示する。
3. やりたいこと（消化したいタスク、その対象、完了の状態）を伝える。agent が、権限、単体か親子か、名前などを決めて、由来つきの計画を示す。
4. 計画を承認すると、agent が `PROJECT.md` と agent 定義を生成し、検証する。
5. 完了の承認をすると `SETUP.md` が削除され、`PROJECT.md` の状態が `configured` になる。

## 単体と親子

agent は、やりたいことから、単体の agent にするか、親 agent と subagent（子）の構成にするかを、自動で判断する。判断の基準は `references/agent-anatomy.md`、親子の契約は `references/subagents.md` にある。計画で、判断の理由を示す。利用者は、単体か親子かを指定してもよい。

- 委譲は1階層まで。子が孫へ委譲することはない。
- 子の権限は、親の権限を超えない。
- 子は3つまで自動で生成する。4つ以上になる場合は、生成せずに、分け方を利用者に確認する。
- 子への書き込みは、委譲依頼と親の一覧の両方で許されている場合だけ許す。
- ツールによっては、親専用の定義ファイルを生成しない。委譲の仕様と未確認の事項は、`references/agents/` のツール別の文書に書く。Kiro は Kiro CLI で確認済み。Claude Code、Gemini CLI、Codex CLI は公式文書にもとづき、実機では未確認。

## 構成

| パス                               | 役割                                                         |
| ---------------------------------- | ------------------------------------------------------------ |
| `SETUP.md`                         | 最初に実行する手順。agent への指示そのもの                   |
| `AGENTS.md`                        | AI ツール共通の入口                                          |
| `PROJECT.md`                       | プロジェクトの状態と範囲（穴埋め対象）                       |
| `CLAUDE.md` / `GEMINI.md`          | Claude Code / Gemini CLI 用の薄い入口                        |
| `references/`                      | agent が参照する正本（agent 定義の構造、共通の安全規約など） |
| `templates/`                       | 穴埋めして使う agent 定義・skill の雛形                      |
| `maintenance/`                     | テンプレート自体の保守用。通常の作業では読まない             |
| `.github/workflows/`               | PR での機械的な確認（保守用の確認と、改行・BOM の確認）      |
| `.gitattributes` / `.editorconfig` | 改行 LF・文字コード UTF-8 を機械的に固定する設定             |

Kiro と Codex は `AGENTS.md` を直接読む。

## 設計方針

- 文書はそのまま agent への指示になる形で書く。人間向けの説明と agent 向けの指示を別々に持たない。
- 同じ内容を複数の場所に書かない。この README は案内にとどめ、詳細は各正本を指す。
- 配布先で動くよう、必須の手順はリポジトリ内に持つ。グローバルの skill は任意の補助とする。
- コードのライブラリやプラグイン機構、入口の自動生成スクリプトは作らない。
- 作成するファイルは UTF-8（BOM なし）/ LF とする。

## テンプレート自体の保守

このリポジトリの原本を保守する場合は、`SETUP.md` を実行しない。`maintenance/MAINTENANCE.md` に従う。
