# maintenance

テンプレートリポジトリ自体を保守する人のための文書とスキルを置く。
テンプレートを使うプロジェクトの通常の作業では、読まない・変更しない。

## 構成

| パス                           | 役割                                                                                        |
| ------------------------------ | ------------------------------------------------------------------------------------------- |
| `MAINTENANCE.md`               | 保守時の確認項目と、動作確認の進め方                                                        |
| `check.py`                     | 機械的な確認をまとめて実行するスクリプト（標準ライブラリだけ。何も変更しない）              |
| `pr_draft.py`                  | PR のタイトルと本文の骨格を作るスクリプト（標準ライブラリだけ。何も変更しない）             |
| `skills/template-trial-clone/` | 試用コピー（一時ディレクトリかホームディレクトリの直下への clone）を作る skill とスクリプト |
| `verify/`                      | Kiro CLI で、初期設定などの動作を、シナリオとして自動で確認するスクリプトと、シナリオの定義 |

## 配布先での扱い

テンプレートを使うプロジェクトには、このディレクトリは不要である。
初期設定の完了時（`SETUP.md` の手順 5）に、削除するかどうかをユーザーに確認する。

削除すると、`.github/workflows/check.yml` は、`maintenance/check.py` がないことを検出して、改行コードと BOM だけを確認する。ワークフローは、そのまま残してよい。

## skill の使い方

この skill は、ツールが自動では検出しない場所にある。どのツールでも、次のどちらかで使う。

- 明示的に読ませる: `maintenance/MAINTENANCE.md` が指す `skills/template-trial-clone/SKILL.md` を、agent に読ませる。スクリプトは、リポジトリのルートから `python maintenance/skills/template-trial-clone/scripts/setup_trial.py` の形で実行する。
- 自動検出させる: `skills/template-trial-clone/` を、フォルダごと、使うツールの個人用の配置先（`references/skills.md` の「生成する skill の配置先」の表）へコピーする。コピーした後は、`SKILL.md` の `scripts/...` が、skill のフォルダからの相対パスで動く。このリポジトリ内の配置先（`.kiro/skills/`、`.agents/skills/`、`.claude/skills/`）へコピーすると、配布先に残る。コピーしない。
