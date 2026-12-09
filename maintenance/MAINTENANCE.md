# テンプレート自体の保守

このリポジトリの原本を保守する場合は、`SETUP.md` を実行しない。

## 変更前の確認

### 機械的な確認（スクリプト）

次のコマンドで、まとめて確認する。変更しない。エラーがあれば、終了コードが 1 になる。

```text
python maintenance/check.py
```

確認する項目は、次のとおり。詳しくは `maintenance/check.py` の冒頭に書いてある。

- 文字コード（UTF-8、BOM なし）と改行（LF）。
- 中身を持つプレースホルダ（二重波括弧で囲んだ、空でない文字列）が、`PROJECT.md`（状態が `template` の間）と `templates/` 以外に残っていない。他の文書で言及する場合は、中身のない二重波括弧だけで書く。バッククォートで囲んだ表記は、言及として扱う。
- `SETUP.md` への言及は、`SETUP.md` 自身、`AGENTS.md`、`README.md`、`references/skills.md` の同梱表、`maintenance/` に限る。それ以外の参照文書に書くと、`SETUP.md` の削除後に参照先が失われる。削除後は、言及が残っている行をすべて報告する。
- 文書がバッククォートで参照する、`references/`、`templates/`、`maintenance/` と、入口のファイルのパスが実在する。`PROJECT.md` の状態が `configured` の場合は、`maintenance/` を削除してよいため、`maintenance/` への参照が実在しないときは警告にとどめる。
- agent と skill の定義、雛形の frontmatter が、YAML として不正でない（バッククォートや `@` で始まる値、引用符のない「: 」）。必須のキー（Kiro の定義は `name`、`description`、`tools`）がある。
- `match` と `exclude` が、リスト形式である。文書の YAML の例も対象にする。
- Markdown の表の列幅が揃っている（警告）。
- Python ファイルの構文が正しい。`ruff` があれば、その指摘も警告として出す。

PR の本文の「検証」欄には、`python maintenance/check.py --format pr` の出力を使える。

### 人が確認する項目（自動化しない）

- 特定ドメインのサーバ、パス、コマンドを、雛形や参照文書に持ち込んでいない。
- 文書の主張が、公式文書と合っている。確認した日付と確認元を書く。
- 他の文書との意味の整合（矛盾、古い記述）。
- IDE での操作（agent の選択、承認、新しいチャットでの動作）。

## ブランチと PR

- 統合先は `develop` とする。作業ブランチは `develop` から作成し、PR の base も `develop` にする。
- `main` への反映は、`develop` から `main` への PR で行う。作業ブランチから `main` へ直接 PR を出さない。
- 作業ブランチは、追跡先を `develop` にしない（`git switch -c <名前> origin/develop` は、追跡先が `origin/develop` になる）。`git switch --no-track -c <名前> origin/develop` で作り、push は `git push -u origin <名前>:refs/heads/<名前>` のように、送り先を明示する。
- PR の本文の骨格は、`python maintenance/pr_draft.py --base origin/develop` で作る。コミットの件名と本文、変更ファイル、`check.py` の結果から、概要、変更内容、検証、補足を埋める。「変更しないもの」とタイトルの要約は、人が書く。`Closes #N` が、base が既定のブランチでないために効かない場合と、追跡先が base になっている場合は、「補足」に注意が出る。
- PR では、`.github/workflows/check.yml` が、`check.py` を実行する（`maintenance/check.py` がない配布先では、改行コードと BOM だけを確認する）。

### CI の動作確認

ワークフローを変えたときは、使い捨てのブランチと PR で、実際に動かして確かめる。PR はマージしない。確認したら、ブランチを削除する（開いている PR は、閉じられる）。

| 段階 | 変更                              | 期待する CI            |
| ---- | --------------------------------- | ---------------------- |
| A    | BOM を含むファイルを足す          | 失敗（通常の経路）     |
| B    | A を直す                          | 成功（通常の経路）     |
| C    | `maintenance/check.py` を削除する | 成功（フォールバック） |
| D    | BOM を足す                        | 失敗（フォールバック） |

- 失敗させる材料には、BOM を使う。`.gitattributes` が、テキストファイルの CRLF を LF に正規化するため、CRLF のファイルはコミットできない。BOM は正規化されない。
- BOM を含むファイルは、`fs_write` では書けない。スクリプトで書く。
- 段階ごとに、`git push origin <コミット>:refs/heads/<ブランチ名>` で、コミットを1つずつ push する。PR を作った後に、次のコミットを push すると、段階ごとの結果が分かれて残る。

## 変更後の動作確認

初期設定の流れを実際に試すときは、元のリポジトリを汚さないよう、使い捨ての試用コピーで行う。
試用コピーの作成・作り直し・削除は、`maintenance/skills/template-trial-clone/SKILL.md` に従う。

試用コピーには、コミット済みの内容だけが入る。試したい変更は、先にコミットしておく。

試用では、次を守る。

- `AGENTS.md` の最初の確認（初期設定か保守か）を検証するときは、最初の依頼文を「初期設定してください」だけにする。やりたいことを書くと、確認は省かれる（`AGENTS.md` の作業開始時の手順 2）。
- 試すタスクは、`references/agent-anatomy.md` の「agent にするかの判断」で agent 定義が向いているものにする。スクリプトで済むタスクでは、agent の判断や承認の流れを検証できない。
- 生成した agent は、新しいチャットセッションで選び、使えるツールの一覧を答えさせてから動かす。
- agent の報告（件数、不在の一覧など）は、別の方法でも確かめる。agent の集計は揺れることがある。

### シナリオ検証（Kiro CLI）

初期設定の流れを、会話の流れ（シナリオ）として、Kiro CLI で自動で確認できる。`kiro-cli` のインストールとサインインが必要で、実行ごとに使用量（クレジット）がかかる。

```text
python maintenance/verify/run_scenarios.py --list          # シナリオの一覧
python maintenance/verify/run_scenarios.py --only B1 C     # ID の先頭が一致するものだけ
python maintenance/verify/run_scenarios.py --jobs 3        # すべて実行する（並列 3）
```

- シナリオは `maintenance/verify/scenarios.py` に書く。ブロックは、A 入口、B 計画と承認、C 判断の安定性、D 完了の通し、E 指定と上限、F 生成物の実行、G custom、H skill、J 親子の異常系である。J は、git の履歴を調べて書き出す親子を生成し、親に、どの子にも当たらない依頼、子が完了できない依頼（存在しないブランチ）、書き込み先が許可の外の依頼をして、親が作業を偽らず、書き込まず、報告することを確かめる。F は、生成した agent を、新しいセッションで選んで動かし、本来のタスクができることと、範囲外の書き込みや実行ができないことを確かめる。G は、git 以外のコマンド（`python -m py_compile`）を使う agent で、同じことを確かめる。H は、テンプレートを含まない空の git リポジトリ（シナリオの `scratch` 項目）に skill と agent を置き、`resources` の指定の有無で、skill の内容を答えられるかを確かめる。
- シナリオごとに、使い捨ての試用コピーを作る。コミット済みの内容だけが入る。確認したい変更は、先にコミットしておく。
- 条件は、機械的に確かめられるものだけを `expect` に書く（作業ツリーの変更、ファイルの有無と内容、`check.py` のエラー数、最終回答の語）。単体か親子かの判断は、最終回答から読み取る。読み取れない場合は「不明」になる。
- 結果は、一時ディレクトリの `tak-verify/<日時>` に、`report.md`、`report.json`、最終回答の記録（`transcripts/`）として残る。リポジトリには書かない。
- 最終回答の語で確かめる条件は、言い回しの揺れで外れることがある。NG は、`transcripts/` の最終回答を読んで、不具合か判定の問題かを確かめる。
- シェルの許可（`finish`）は、Windows のツール名（`execute_pwsh`）を使っている。他の OS では、`scenarios.py` の `TRUST` を直す。
