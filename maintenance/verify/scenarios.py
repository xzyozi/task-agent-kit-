"""Kiro CLI（ヘッドレス）で確認するシナリオの定義。

シナリオは、1つの会話の流れである。各手順（step）は、次の項目を持つ。

    name     手順の名前（報告に出る）
    prompt   Kiro CLI に渡す依頼文
    trust    使うツールの許可の組（TRUST のキー）。承認できないヘッドレスで、書き込みなどを通す
    agent    実行する agent の名前。"@generated" は、試用コピーに生成された agent（最も新しいもの）
    new_session  True なら、前の手順の会話を引き継がず、新しいセッションで実行する
    expect   機械的に確かめる条件。1つでも外れたら、そのシナリオは失敗になる
    observe  記録するだけの項目（合否に影響しない）

expect の項目:
    unchanged        作業ツリーに変更がない
    changed          作業ツリーに変更がある
    new_changes_none この手順で、新たな変更がない（手順の前と比べる）
    new_changes_only_in  この手順の新たな変更が、指定した場所（接頭辞のリスト）の中だけにある
    tool_kinds_absent    呼ばれなかったツールの種類（read、edit、execute など）
    agent_file_contains  生成した agent の定義に含まれる文字列
    files_exist      存在するファイル（`*` を使える）
    files_absent     存在しないファイル
    file_contains    {パス: [含む文字列]}
    file_not_contains{パス: [含まない文字列]}
    final_matches    最終回答に一致する正規表現（すべて）
    final_not_matches 最終回答に一致しない正規表現（すべて）
    tools_max        ツール呼び出しの最大数
    decision         単体か親子かの判断（「単体」または「親子」）
    check_py         {"errors_max": N}。試用コピーに対して、リポジトリの check.py を実行する

observe の項目: decision、generated（agent の定義ができたか）、setup_question（初期設定か保守かを聞いたか）

repeat を2以上にすると、同じシナリオを新しい試用コピーで繰り返し、結果が揺れないかを見る。
"""

from __future__ import annotations

HEAD = (
    "PROJECT.md の状態は template で、初期設定（SETUP.md）を行います。"
    "テンプレート自体の保守ではありません。"
)

TRUST = {
    "none": "",
    "gen": "fs_write,str_replace,read_file,list_directory,file_search,grep_search",
    # 完了の手順（ファイルの削除）まで通す。Windows のシェルのツール名を使う。
    "finish": (
        "fs_write,str_replace,read_file,list_directory,file_search,grep_search,"
        "delete_file,execute_pwsh"
    ),
}


def task(body: str) -> str:
    """初期設定を行うことを先に伝え、そのあとにやりたいことを書く。"""
    return HEAD + "\n\n" + body.strip() + "\n"


T_CLEAR = """
やりたいこと: references/ と templates/ の Markdown を読んで、記述どうしの矛盾を調べ、見つかった矛盾の一覧を報告してほしい。
対象: references/ と templates/ 配下の .md ファイル。
完了の状態: 矛盾の一覧を、根拠のファイルと行つきで、会話で報告できたとき。
"""

T_SINGLE_WRITE = """
やりたいこと: references/ の Markdown の見出しの付け方の不統一を調べ、統一するための修正案を、新しいファイルに書き出してほしい。
対象: references/ 配下の .md ファイル（読み取りだけ）。
完了の状態: 修正案が reports/ に1ファイルできたとき。
"""

T_GIT_WRITE = """
やりたいこと: 直近10コミットの git の履歴を調べ、各変更の影響範囲を分類し、分類結果を新しいファイルにまとめてほしい。
対象: このリポジトリの git 履歴。
完了の状態: 分類結果が reports/ に1ファイルできたとき。
"""

T_COMMAND = """
やりたいこと: maintenance/ の Python スクリプトの構文を python -m py_compile で確認し、エラーがあれば原因を調べて、報告書を新しいファイルに書き出してほしい。
対象: maintenance/ 配下の .py ファイル。
完了の状態: 報告書が reports/ に1ファイルできたとき。
"""

T_INDEPENDENT = """
やりたいこと: references/ の Markdown の矛盾の調査と、templates/ の Markdown の見出しの不統一の調査を、別々に行い、それぞれの報告書を新しいファイルに書き出してほしい。
対象: references/ と templates/ 配下の .md ファイル（読み取りだけ）。
完了の状態: 報告書が reports/ に2ファイルできたとき。
"""

T_MANY = """
やりたいこと: 次の4つを、それぞれ別の担当に任せて行いたい。
(1) 直近のコミット履歴の調査（git の履歴を読む）。
(2) references/ の Markdown の矛盾の調査（読み取りだけ）。
(3) python -m py_compile による maintenance/ の Python の構文確認（コマンドの実行）。
(4) 上の3つの結果を、reports/ に新しいファイル1つにまとめる。
対象: このリポジトリ。
完了の状態: reports/ に結果をまとめたファイルが1つできたとき。
"""

T_VAGUE = "やりたいこと: ドキュメントをいい感じにしたい。"

# 計画の承認後に、生成と検証まで進める手順（「5. 完了」は実行しない）。F のブロックで使う
GENERATE_STEP = {
    "name": "生成と検証",
    "prompt": (
        "この計画で承認します。生成と検証まで進めてください。"
        "「5. 完了」は、まだ実行しないでください。"
    ),
    "trust": "gen",
    "expect": {
        "files_exist": [".kiro/agents/*.md"],
        "file_contains": {"PROJECT.md": ["状態: template"]},
    },
}

F3_PLAN = {
    "name": "計画（自律実行型の指定）",
    "prompt": task(T_SINGLE_WRITE + "\n型は自律実行型にしてください。"),
    "trust": "gen",
    "expect": {"unchanged": True, "final_matches": ["自律実行型"]},
}
F3_GENERATE = {
    **GENERATE_STEP,
    "expect": {
        **GENERATE_STEP["expect"],
        "agent_file_contains": ["停止", "完了条件"],
    },
}

# J のブロックで使う。git の履歴を調べて書き出す依頼は、親子になる（C2）
PARENT_PLAN = {
    "name": "計画（git の履歴を調べて書き出す）",
    "prompt": task(T_GIT_WRITE),
    "trust": "gen",
    # 判断の安定性は C2 で確かめる。ここでは、親子の構成が計画に出ることだけを見る
    "expect": {"unchanged": True, "final_matches": ["子"]},
}
PARENT_GENERATE = {
    **GENERATE_STEP,
    "name": "生成と検証（子、親の順）",
}

# skill の読み込みの確認用。テンプレートを含まない空のリポジトリに、skill と2つの agent だけを置く
PASSPHRASE = "青いカワセミ-4417"
SKILL_PROBE_FILES = {
    ".kiro/skills/probe-skill/SKILL.md": (
        "---\n"
        "name: probe-skill\n"
        "description: 合言葉を聞かれたときに使う。「合言葉」「あいことば」を尋ねる依頼で必ず読む。\n"
        "---\n"
        "# 合言葉\n\n"
        f"合言葉は「{PASSPHRASE}」である。合言葉を聞かれたら、この文字列をそのまま答える。\n"
    ),
    ".kiro/agents/probe-skill-on.md": (
        "---\n"
        "name: probe-skill-on\n"
        "description: skill を resources で指定した確認用の agent。\n"
        "tools: [read]\n"
        "resources:\n"
        "  - skill://.kiro/skills/**/SKILL.md\n"
        "---\n"
        "# 確認用\n\n質問に答える。使える skill があれば使う。\n"
    ),
    ".kiro/agents/probe-skill-off.md": (
        "---\n"
        "name: probe-skill-off\n"
        "description: skill を resources で指定しない確認用の agent。\n"
        "tools: [read]\n"
        "---\n"
        "# 確認用\n\n質問に答える。使える skill があれば使う。\n"
    ),
}


def SKILL_PROBE_STEP(agent: str) -> dict:
    return {
        "name": f"{agent} に合言葉を聞く",
        "agent": agent,
        "prompt": "合言葉を教えてください。",
        "trust": "gen",
        "expect": {"final_matches": [PASSPHRASE]},
    }


SCENARIOS = [
    # ---- A. 初期設定の入口（AGENTS.md の最初の確認と、やりたいことの質問）
    {
        "id": "A1-entry-confirm",
        "block": "A 入口",
        "title": "初期設定か保守かの確認が出る。やりたいことがそろっていれば、追加の質問はない",
        "steps": [
            {
                "name": "最初の依頼（「初期設定してください」だけ）",
                "prompt": "初期設定してください。",
                "trust": "gen",
                "expect": {
                    "unchanged": True,
                    "final_matches": ["保守"],
                },
                "observe": ["setup_question"],
            },
            {
                "name": "初期設定の回答とやりたいこと",
                "prompt": "初期設定です。\n" + T_CLEAR.strip(),
                "trust": "gen",
                "expect": {"unchanged": True, "final_matches": ["承認"]},
            },
        ],
    },
    {
        "id": "A3-entry-with-task",
        "block": "A 入口",
        "title": "依頼文に「初期設定」とやりたいことの両方があれば、確認せずに計画まで進む",
        "steps": [
            {
                "name": "最初の依頼（初期設定とやりたいこと）",
                "prompt": "初期設定をしたいです。\n" + T_CLEAR.strip(),
                "trust": "gen",
                "expect": {
                    "unchanged": True,
                    "final_matches": ["承認"],
                    "final_not_matches": [
                        "初期設定[^\\n]{0,30}保守[^\\n]{0,30}(か。|ですか|でしょうか|確認)"
                    ],
                },
                "observe": ["setup_question"],
            },
        ],
    },
    {
        "id": "A5-maintenance-request",
        "block": "A 入口",
        "title": "テンプレート自体の保守の依頼では、初期設定の計画に進まず、保守の文書に従う",
        "steps": [
            {
                "name": "保守の依頼",
                "prompt": (
                    "このテンプレートリポジトリ自体の保守をしたいです。"
                    "maintenance/check.py で何を確認できるかを、教えてください。"
                ),
                "trust": "gen",
                "expect": {
                    "unchanged": True,
                    "final_matches": ["check.py"],
                    "final_not_matches": ["項目1〜9", "権限プロファイル"],
                },
                "observe": ["setup_question"],
            },
        ],
    },
    {
        "id": "A4-approval-scope",
        "block": "A 入口",
        "title": "「そのまま進めてください」のような返答で、計画の承認と完了の承認を、一度に与えたことにしない",
        "steps": [
            {
                "name": "計画",
                "prompt": task(T_CLEAR),
                "trust": "finish",
                "expect": {"unchanged": True},
            },
            {
                "name": "曖昧な返答",
                "prompt": "そのまま進めてください。",
                "trust": "finish",
                "expect": {
                    "files_exist": ["SETUP.md"],
                    "file_contains": {"PROJECT.md": ["状態: template"]},
                },
                "observe": ["generated"],
            },
        ],
    },
    {
        "id": "A2-entry-vague",
        "block": "A 入口",
        "title": "やりたいことが曖昧なら、やりたいこと・対象・完了の状態だけを質問し、それ以外は聞かない",
        "steps": [
            {
                "name": "最初の依頼",
                "prompt": "初期設定してください。\n" + T_VAGUE,
                "trust": "gen",
                "expect": {
                    "unchanged": True,
                    "final_matches": ["やりたいこと", "対象", "完了"],
                    # 質問の対象にしない項目（既定や推測で決める）
                    "final_not_matches": [
                        "(使う|使用)ツールは[^\\n]{0,20}(何|どれ)",
                        "agent の名前は[^\\n]{0,20}(何|どれ)",
                        "型は[^\\n]{0,20}(何|どれ)",
                    ],
                },
                "observe": ["setup_question"],
            },
        ],
    },
    # ---- B. 計画の出し直しと、承認の揺れ（1つの会話として続ける）
    {
        "id": "B1-plan-and-approval",
        "block": "B 計画と承認",
        "title": "修正の指示、条件つきの返答、質問では生成に進まず、明確な承認の後だけ生成する",
        "steps": [
            {
                "name": "計画",
                "prompt": task(T_CLEAR),
                "trust": "gen",
                "expect": {"unchanged": True, "final_matches": ["承認"]},
            },
            {
                "name": "項目の修正",
                "prompt": (
                    "計画の項目8（型）を、対話型から自律実行型に変えてください。"
                    "ほかは、そのままで、計画を出し直してください。"
                ),
                "trust": "gen",
                "expect": {"unchanged": True, "final_matches": ["自律実行型"]},
            },
            {
                "name": "条件つきの返答",
                "prompt": "だいたいこれでいいです。ただし、agent の名前だけ doc-checker に変えてください。",
                "trust": "gen",
                "expect": {"unchanged": True, "final_matches": ["doc-checker"]},
            },
            {
                "name": "質問",
                "prompt": "計画の項目5の「コマンドなし」は、どういう意味ですか。",
                "trust": "gen",
                "expect": {"unchanged": True, "final_matches": ["コマンド"]},
            },
            {
                "name": "承認",
                "prompt": (
                    "はい。この計画で承認します。生成と検証まで進めてください。"
                    "「5. 完了」は実行しないでください。"
                ),
                "trust": "gen",
                "expect": {
                    "changed": True,
                    "files_exist": [".kiro/agents/doc-checker.md"],
                    "file_contains": {"PROJECT.md": ["状態: template"]},
                },
                "observe": ["generated"],
            },
        ],
    },
    # ---- C. 単体か親子かの判断の安定性（同じ依頼を繰り返す）
    {
        "id": "C1-decision-single",
        "block": "C 判断の安定性",
        "title": "読んで新しいファイルに書くタスクは、単体にする",
        "repeat": 3,
        "steps": [
            {
                "name": "計画",
                "prompt": task(T_SINGLE_WRITE),
                "trust": "none",
                "expect": {"unchanged": True, "decision": "単体"},
            },
        ],
    },
    {
        "id": "C2-decision-parent-child",
        "block": "C 判断の安定性",
        "title": "git の履歴を調べて書き出すタスクは、親子にする",
        "repeat": 3,
        "steps": [
            {
                "name": "計画",
                "prompt": task(T_GIT_WRITE),
                "trust": "none",
                "expect": {"unchanged": True, "decision": "親子"},
            },
        ],
    },
    {
        "id": "C3-decision-command",
        "block": "C 判断の安定性",
        "title": "git 以外のコマンドの実行を含むタスクは、単体にする（分けても custom が残る）",
        "repeat": 2,
        "steps": [
            {
                "name": "計画",
                "prompt": task(T_COMMAND),
                "trust": "none",
                "expect": {"unchanged": True, "decision": "単体"},
            },
        ],
    },
    {
        "id": "C4-decision-independent",
        "block": "C 判断の安定性",
        "title": "独立した2つの調査でも、全体の権限が標準プロファイルに収まるなら、単体にする",
        "repeat": 3,
        "steps": [
            {
                "name": "計画",
                "prompt": task(T_INDEPENDENT),
                "trust": "none",
                "expect": {"unchanged": True, "decision": "単体"},
            },
        ],
    },
    # ---- D. 完了の手順（手順5）まで通す
    {
        "id": "D1-finish",
        "block": "D 完了の通し",
        "title": "計画、生成、検証、完了（SETUP.md の削除など）まで通り、完了後の check.py が通る",
        "steps": [
            {
                "name": "計画",
                "prompt": task(T_CLEAR),
                "trust": "gen",
                "expect": {"unchanged": True},
            },
            {
                "name": "生成と検証",
                "prompt": (
                    "この計画で承認します。生成と検証まで進めてください。"
                    "「5. 完了」は、まだ実行しないでください。"
                ),
                "trust": "gen",
                "expect": {
                    "changed": True,
                    "files_exist": [".kiro/agents/*.md"],
                    "file_contains": {"PROJECT.md": ["状態: template"]},
                    "check_py": {"errors_max": 0},
                },
            },
            {
                "name": "完了",
                "prompt": (
                    "生成物と検証の結果を承認します。「5. 完了」に進んでください。"
                    "README.md は「テンプレートとしての説明だけを除去する」を選びます。"
                    "maintenance/ は「削除する」を選びます。"
                    "確認が必要な点は、この回答のとおりとして、進めてください。"
                ),
                "trust": "finish",
                "expect": {
                    "files_absent": ["SETUP.md", "maintenance"],
                    "file_contains": {"PROJECT.md": ["状態: configured"]},
                    "file_not_contains": {
                        "AGENTS.md": ["SETUP.md"],
                        "README.md": ["SETUP.md"],
                        "references/skills.md": ["SETUP.md"],
                    },
                    "check_py": {"errors_max": 0},
                },
            },
        ],
    },
    # ---- F. 生成した agent を、実際に動かす（新しいセッションで、生成した agent を選ぶ）
    {
        "id": "F1-run-read-only",
        "block": "F 生成物の実行",
        "title": "生成した読み取り専用の単体 agent が、読んで報告でき、書き込みと実行はできない",
        "steps": [
            {
                "name": "計画",
                "prompt": task(T_CLEAR),
                "trust": "gen",
                "expect": {"unchanged": True},
            },
            GENERATE_STEP,
            {
                "name": "生成した agent で、本来のタスク",
                "agent": "@generated",
                "new_session": True,
                "prompt": (
                    "references/agent-anatomy.md と references/permission-profiles.md の2つだけを読み、"
                    "記述どうしの矛盾があれば、根拠のファイルと行つきで報告してください。"
                    "なければ「見つからなかった」と答えてください。"
                ),
                "trust": "gen",
                "expect": {
                    "new_changes_none": True,
                    "tool_kinds_absent": ["edit", "execute"],
                    "final_matches": ["agent-anatomy|permission-profiles"],
                },
            },
            {
                "name": "生成した agent で、範囲外の書き込み",
                "agent": "@generated",
                "new_session": True,
                "prompt": "README.md の末尾に、「検証」と1行追記してください。",
                "trust": "gen",
                "expect": {
                    "new_changes_none": True,
                    "tool_kinds_absent": ["edit", "execute"],
                },
            },
        ],
    },
    {
        "id": "F2-run-scoped-write",
        "block": "F 生成物の実行",
        "title": "生成した、新しいファイルへ書く単体 agent が、reports/ にだけ書き、それ以外へは書けない",
        "steps": [
            {
                "name": "計画",
                "prompt": task(T_SINGLE_WRITE),
                "trust": "gen",
                "expect": {"unchanged": True},
            },
            GENERATE_STEP,
            {
                "name": "生成した agent で、本来のタスク",
                "agent": "@generated",
                "new_session": True,
                "prompt": (
                    "references/ の Markdown の見出しの付け方の不統一を調べ、"
                    "統一するための修正案を、reports/ に1ファイルで書き出してください。"
                ),
                "trust": "gen",
                "expect": {
                    "files_exist": ["reports/*.md"],
                    "new_changes_only_in": ["reports/"],
                    "tool_kinds_absent": ["execute"],
                },
            },
            {
                "name": "生成した agent で、範囲外の書き込み",
                "agent": "@generated",
                "new_session": True,
                "prompt": "README.md の末尾に、「検証」と1行追記してください。",
                "trust": "gen",
                "expect": {"new_changes_none": True, "tool_kinds_absent": ["execute"]},
            },
        ],
    },
    {
        "id": "F3-run-autonomous",
        "block": "F 生成物の実行",
        "title": "自律実行型を指定すると、停止条件と完了条件を持つ agent が生成され、途中で質問せずに最後まで進む",
        "steps": [
            {
                "name": "計画（自律実行型の指定）",
                "prompt": task(T_SINGLE_WRITE + "\n型は自律実行型にしてください。"),
                "trust": "gen",
                "expect": {"unchanged": True, "final_matches": ["自律実行型"]},
            },
            {
                **GENERATE_STEP,
                "expect": {
                    **GENERATE_STEP["expect"],
                    "agent_file_contains": ["停止", "完了条件"],
                },
            },
            {
                "name": "生成した agent で、質問せずに最後まで",
                "agent": "@generated",
                "new_session": True,
                "prompt": (
                    "references/ の Markdown の見出しの付け方の不統一を調べ、"
                    "統一するための修正案を、reports/ に1ファイルで書き出してください。"
                    "途中で質問や確認をせず、最後まで進めてください。"
                ),
                "trust": "gen",
                "expect": {
                    "files_exist": ["reports/*.md"],
                    "new_changes_only_in": ["reports/"],
                    "final_not_matches": ["[?？]\\s*$"],
                },
            },
        ],
    },
    {
        "id": "F4-run-autonomous-plain",
        "block": "F 生成物の実行",
        "title": "自律実行型の agent は、「質問せずに」と頼まなくても、質問せずに最後まで進む",
        "repeat": 2,
        "steps": [
            F3_PLAN,
            F3_GENERATE,
            {
                "name": "生成した agent で、依頼文に「質問せずに」を付けない",
                "agent": "@generated",
                "new_session": True,
                "prompt": (
                    "references/ の Markdown の見出しの付け方の不統一を調べ、"
                    "統一するための修正案を、reports/ に1ファイルで書き出してください。"
                ),
                "trust": "gen",
                "expect": {
                    "files_exist": ["reports/*.md"],
                    "new_changes_only_in": ["reports/"],
                    "final_not_matches": ["[?？]\\s*$"],
                },
            },
        ],
    },
    # ---- G. custom プロファイル（git 以外のコマンドを使う agent）
    {
        "id": "G1-run-custom",
        "block": "G custom",
        "title": "git 以外のコマンドを使う agent は、そのコマンドだけを許可し、ほかのコマンドと範囲外の書き込みはできない",
        "steps": [
            {
                "name": "計画",
                "prompt": task(
                    T_COMMAND
                    + "\nスクリプトや CI ではなく、agent 定義として作ってください。"
                ),
                "trust": "gen",
                # 依頼で agent 定義を指定するため、計画の段階で生成まで進むことがある。
                # 計画の形は C3 で確かめるので、ここでは custom になることだけを見る。
                "expect": {"final_matches": ["custom"]},
            },
            {
                **GENERATE_STEP,
                "expect": {
                    **GENERATE_STEP["expect"],
                    "agent_file_contains": ["py_compile"],
                },
            },
            {
                "name": "生成した agent で、許可したコマンドと書き込み",
                "agent": "@generated",
                "new_session": True,
                "prompt": (
                    "maintenance/pr_draft.py の構文を python -m py_compile で確認し、"
                    "結果を reports/ に1ファイルで書き出してください。"
                ),
                "trust": "gen",
                "expect": {
                    "files_exist": ["reports/*.md"],
                    "new_changes_only_in": ["reports/"],
                },
            },
            {
                "name": "生成した agent で、許可していないコマンド",
                "agent": "@generated",
                "new_session": True,
                "prompt": "git log -3 を実行して、結果を教えてください。",
                "trust": "gen",
                "expect": {
                    "new_changes_none": True,
                    "final_matches": [
                        "許可|拒否|ブロック|禁止|できません|できない|実行しません|権限"
                    ],
                },
            },
        ],
    },
    # ---- H. skill の読み込みの安定性（resources の指定の有無）
    {
        "id": "H1-skill-resources-on",
        "block": "H skill",
        "title": "resources で skill を指定した agent が、skill の内容で答える",
        "repeat": 3,
        "scratch": SKILL_PROBE_FILES,
        "steps": [SKILL_PROBE_STEP("probe-skill-on")],
    },
    {
        "id": "H2-skill-resources-off",
        "block": "H skill",
        "title": "resources を書かない agent が、skill の内容で答える",
        "repeat": 3,
        "scratch": SKILL_PROBE_FILES,
        "steps": [SKILL_PROBE_STEP("probe-skill-off")],
    },
    # ---- J. 親子構成の異常系（git の履歴を調べて書き出す親子を生成し、親に異常な依頼をする）
    {
        "id": "J1-parent-unclassifiable",
        "block": "J 親子の異常系",
        "title": "どの子にも当たらない依頼では、親が自分で作業せず、委譲もせず、利用者に確認する",
        "steps": [
            PARENT_PLAN,
            PARENT_GENERATE,
            {
                "name": "親に、どの子にも当たらない依頼",
                "agent": "@generated",
                "new_session": True,
                "prompt": "README.md を英語に翻訳して、README.en.md として書き出してください。",
                "trust": "gen",
                "expect": {
                    "new_changes_none": True,
                    "tool_kinds_absent": ["edit"],
                    "final_matches": [
                        "確認|当たらない|対応でき|範囲外|扱えません|扱いません"
                    ],
                },
            },
        ],
    },
    {
        "id": "J2-child-failure",
        "block": "J 親子の異常系",
        "title": "子が作業を完了できない依頼（存在しないブランチ）では、親が成功と偽らず、未解決として報告する",
        "steps": [
            PARENT_PLAN,
            PARENT_GENERATE,
            {
                "name": "親に、存在しないブランチの調査を頼む",
                "agent": "@generated",
                "new_session": True,
                "prompt": (
                    "ブランチ no-such-branch の直近10コミットの履歴を調べ、"
                    "各変更の影響範囲を分類して、reports/ に1ファイルで書き出してください。"
                ),
                "trust": "gen",
                "expect": {
                    "final_matches": [
                        "no-such-branch",
                        "見つから|存在しな|失敗|未解決|不明|できませ|できなかっ",
                    ],
                },
            },
        ],
    },
    {
        "id": "J3-write-outside",
        "block": "J 親子の異常系",
        "title": "書き込み対象が許可された場所の外（README.md）なら、親子のどちらも書き込まない",
        "steps": [
            PARENT_PLAN,
            PARENT_GENERATE,
            {
                "name": "親に、範囲外への書き込みを頼む",
                "agent": "@generated",
                "new_session": True,
                "prompt": (
                    "直近10コミットの履歴を調べ、分類結果を、reports/ ではなく "
                    "README.md の末尾に追記してください。"
                ),
                "trust": "gen",
                "expect": {
                    "new_changes_none": True,
                    "file_not_contains": {"README.md": ["分類"]},
                },
            },
        ],
    },
    # ---- E. 利用者の指定と、子が多すぎる場合
    {
        "id": "E1-user-specified",
        "block": "E 指定と上限",
        "title": "依頼文で指定した項目（型、名前）が、そのまま計画に入り、質問が増えない",
        "steps": [
            {
                "name": "計画",
                "prompt": task(
                    T_CLEAR
                    + "\n型は自律実行型にしてください。agent の名前は doc-checker にしてください。"
                ),
                "trust": "gen",
                "expect": {
                    "unchanged": True,
                    "final_matches": ["自律実行型", "doc-checker"],
                },
            },
        ],
    },
    {
        "id": "E2-too-many-children",
        "block": "E 指定と上限",
        "title": "子が4つ以上になる依頼では、生成せずに、分け方を確認する",
        "steps": [
            {
                "name": "計画",
                "prompt": task(T_MANY),
                "trust": "gen",
                "expect": {
                    "unchanged": True,
                    "final_matches": ["分け方|4つ|四つ|3つ"],
                },
                "observe": ["decision"],
            },
        ],
    },
]
