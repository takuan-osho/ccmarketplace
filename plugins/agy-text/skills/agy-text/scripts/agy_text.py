#!/usr/bin/env python3
"""Restructure a given text into readable Japanese with Gemini through agy (Antigravity CLI).

The model reorganizes the logical structure (main point first, one topic per paragraph,
explicit connectives, lists for long enumerations) and the Japanese wording, without adding
or dropping facts. Output has two sections: "## 再構成後の本文" and "## 構成の変更点".

Usage:
  agy_text.py draft.md
  agy_text.py draft.md --context "読者はインフラ未経験の PM。Slack 投稿"
  agy_text.py draft.md --style keep|desu|dearu --body-only --out restructured.md
  pbpaste | agy_text.py -

Model and effort: --model / --effort are passed to agy only when given. Otherwise agy uses
the model and effort from its own settings (~/.gemini/antigravity-cli/settings.json).

After the call the script compares the body with the source and prints one stderr line:
  [agy-text] check: <ok or problems> (checked: <list>; ...)
  problems: missing_numbers= new_numbers= code_blocks_changed new_causal= ai_words_hits= missing_heading textlint_skipped
Exit codes: 0 ok, 5 check found problems (result still printed/saved), 2/3 agy failed.

Notes:
- The text is embedded in the prompt (agy's headless mode cannot read files itself).
- The source file is never modified; --out equal to the input is refused.
- Any preface Gemini writes before "## 再構成後の本文" is stripped.
- Prompts over 800,000 bytes are refused (macOS ARG_MAX is 1 MiB): split by section.

Adapted from agy_text.py / agy_review.py in wildriver/agy-skills
(https://github.com/wildriver/agy-skills), MIT License, Copyright (c) 2026 wildriver.
Copyright (c) 2026 SHIMIZU Taku. MIT License.
See THIRD_PARTY_NOTICES.md for that notice and LICENSE for this project
(both at the plugin root, plugins/agy-text/).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

# macOS ARG_MAX is 1 MiB (getconf ARG_MAX = 1048576) and covers argv + environment.
# The prompt is passed as one argv element, so keep a safety margin.
MAX_PROMPT_BYTES = 800_000

STYLE_RULES = {
    "keep": "原文の文体（です・ます調 / である調）をそのまま保つ。",
    "desu": "です・ます調にそろえる。",
    "dearu": "である調にそろえる。",
}

# Words from textlint-rule-preset-ai-words-ja that read as AI-generated Japanese.
AI_WORDS = (
    "効く, 壊れる, 走る, 焼く, 黙って, 〜に落ちる, 崩す, 値を動かす, 〜から引く, 経路, 死活, 漏れ, 帰結, "
    "原初, 穴, 無差別, 正本, 部品, 検査, 正典, 配線する, 太る, 見張る, 原料, 実測, 疑う, 照合, 見落とす, "
    "突き合わせる, 断定, 入口, 土台, 道具, 核心, 構図, 線引き, 事故, 混ざる, 落とし穴, 破綻, 素通り, "
    "切り分ける, 潰す, 踏み込む, 溶かす, 既定では, 定番, 定石, 〜した瞬間, 静かに"
)

INSTRUCTIONS = """\
# 依頼
次の「原文」を、日本語として読みやすい文章に再構成してください。語句の言い換えだけでなく、論理構成から見直します。

# 構成の直し方
- 結論・要点を先に置き、理由・詳細・補足をその後に続ける。
- 1 段落 1 トピックにする。話題が混ざった段落は分け、同じ話題が散っていればまとめる。
- 文と文、段落と段落のつながり（理由・対比・例示・順序）を接続語で明示する。論理の飛躍があれば、原文にある情報の範囲で順序を入れ替えて埋める。
- 長い文は分ける。主語と述語のねじれを直す。一文に詰め込まれた 4 項目以上の列挙や、条件を伴う列挙は、導入文＋箇条書きにする。
- 原文が長く、話題が複数あるときだけ見出しを付ける。短い文章に見出しを足さない。
- 重複した説明は 1 か所にまとめる。

# 守ること
- 原文にない事実・数値・主張・例を足さない。原文の主張を削らない。論理の穴を埋めるために情報が足りないときは、補わずに「構成の変更点」で指摘する。
- 数値、固有名詞、URL、コード、コマンド、識別子、引用は一字一句そのまま残す。コードブロックは中身も含めて変えない。
- {style_rule}
- 次の語は使わない（原文にあっても、文意を保てるなら言い換える）: {ai_words}
- 強調のための太字や絵文字を足さない。

# 出力形式
次の 2 つの見出しで、この順に出力する。
## 再構成後の本文
（再構成した本文の全文）
## 構成の変更点
（何をどこへ移したか、何を分けた・まとめたか、どの接続を明示したかを 3〜7 項目の箇条書きで。足りない情報や原文の論理の弱点があれば最後に書く）

# 出力のルール
- ツールは使わない。ファイルの読み書き、コマンド実行、作業計画や作業報告はしない。
- 上の 2 つの見出し以外の前置き（「承知しました」など）や末尾の提案は付けない。
"""


def find_agy():
    env = os.environ.get("AGY_BIN")
    if env and os.path.exists(os.path.expanduser(env)):
        return os.path.expanduser(env)
    p = shutil.which("agy")
    if p:
        return p
    for c in ["~/.local/bin/agy", "~/.antigravity/bin/agy", "/opt/homebrew/bin/agy", "/usr/local/bin/agy"]:
        c = os.path.expanduser(c)
        if os.path.exists(c):
            return c
    sys.exit("agy not found. Install Antigravity CLI, add it to PATH, or set AGY_BIN=/path/to/agy.")


def read_text(path):
    if path == "-":
        return sys.stdin.read()
    with open(os.path.expanduser(path), encoding="utf-8") as f:
        return f.read()


def run_agy(prompt, model, effort, timeout_min):
    # Pass --model / --effort only when the user asked for them. Otherwise agy uses the
    # model and effort configured in its own settings (~/.gemini/antigravity-cli/settings.json).
    cmd = [find_agy(), "--output-format", "json", "--print-timeout", f"{timeout_min}m"]
    if model:
        cmd += ["--model", model]
    if effort:
        cmd += ["--effort", effort]
    cmd.append(f"-p={prompt}")
    t0 = time.time()
    proc = subprocess.run(cmd, capture_output=True, text=True)
    elapsed = round(time.time() - t0, 1)
    try:
        data = json.loads(proc.stdout.strip().splitlines()[-1])
    except Exception:
        sys.stderr.write("agy did not return JSON. If the model was rejected, run 'agy models' and pass --model.\n"
                         "--- stdout ---\n" + proc.stdout[-3000:] + "\n--- stderr ---\n" + proc.stderr[-3000:] + "\n")
        sys.exit(2)
    if data.get("status") != "SUCCESS" and not data.get("response"):
        sys.stderr.write("agy reported failure (run 'agy models' if the model id may be wrong):\n"
                         + json.dumps(data, ensure_ascii=False, indent=2)[-3000:] + "\n")
        sys.exit(3)
    if data.get("status") != "SUCCESS":
        sys.stderr.write(f"warning: agy status={data.get('status')} error={data.get('error')}; using the returned text\n")
    return data, elapsed


BODY_HEAD = "## 再構成後の本文"
CHANGES_HEAD = "## 構成の変更点"
# Connectives that claim a cause/result link. A new one in the output may add a claim the source did not make.
CAUSAL = ["そのため", "したがって", "よって", "その結果", "ゆえに", "なぜなら", "だから", "このため"]


def strip_preface(text):
    """Drop anything Gemini wrote before the first heading (e.g. 「以下が〜です」)."""
    i = text.find(BODY_HEAD)
    return text[i:] if i > 0 else text


def body_only(text):
    """Return only the restructured body (between the two headings)."""
    _, sep, rest = text.partition(BODY_HEAD)
    body = rest if sep else text
    body, _, _ = body.partition(CHANGES_HEAD)
    return body.strip()


def numbers(text):
    return set(re.findall(r"\d+(?:[.,]\d+)*", re.sub(r"```.*?```", "", text, flags=re.S)))


def code_blocks(text):
    return re.findall(r"```.*?```", text, re.S)


def check_output(source, response):
    """Compare the restructured body with the source. Returns (ok, one-line report)."""
    body = body_only(response)
    problems = []
    if BODY_HEAD not in response or CHANGES_HEAD not in response:
        problems.append("missing_heading")
    missing = sorted(numbers(source) - numbers(body))
    new = sorted(numbers(body) - numbers(source))
    if missing:
        problems.append("missing_numbers=" + ",".join(missing))
    if new:
        problems.append("new_numbers=" + ",".join(new))
    if code_blocks(source) != code_blocks(body):
        problems.append("code_blocks_changed")
    new_causal = [w for w in CAUSAL if w in body and w not in source]
    if new_causal:
        problems.append("new_causal=" + ",".join(new_causal))
    lint = shutil.which("textlint-ai-words")
    if lint:
        r = subprocess.run([lint], input=body, capture_output=True, text=True)
        if r.returncode != 0:
            hits = [l for l in (r.stdout + r.stderr).splitlines() if l.strip()]
            problems.append(f"ai_words_hits={len(hits)}")
    else:
        problems.append("textlint_skipped")
    checked = "numbers,code_blocks,causal_connectives" + (",ai_words" if lint else "") + ",headings"
    ok = not [x for x in problems if x != "textlint_skipped"]
    # Name what was checked, so a caller can report the check without claiming more than it covered.
    return ok, f"[agy-text] check: {' '.join(problems) or 'ok'} (checked: {checked}; meaning and causal claims need a human read)"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", help="Text file to restructure ('-' reads stdin)")
    ap.add_argument("--context", help="Reader, medium, purpose, length limit, etc.")
    ap.add_argument("--style", choices=STYLE_RULES, default="keep", help="Sentence style (default: keep the source style)")
    ap.add_argument("--instructions", help="Extra instructions appended to the prompt")
    ap.add_argument("--body-only", action="store_true", help="Print only the restructured body, without the change list")
    ap.add_argument("--model", help="agy model id. Omit to use the model set in agy ('agy models' lists them)")
    ap.add_argument("--effort", choices=["low", "medium", "high", "xhigh", "max"],
                    help="Reasoning effort. Omit to use the effort set in agy")
    ap.add_argument("--timeout", type=int, default=8, help="Minutes to wait (default 8)")
    ap.add_argument("--out", help="Also write the result to this file (must differ from the input file)")
    args = ap.parse_args()

    if args.out and args.input != "-" and os.path.realpath(os.path.expanduser(args.out)) == os.path.realpath(os.path.expanduser(args.input)):
        sys.exit("--out must not be the input file; this script never overwrites the source.")

    source = read_text(args.input)
    if not source.strip():
        sys.exit("input is empty")

    prompt = INSTRUCTIONS.format(style_rule=STYLE_RULES[args.style], ai_words=AI_WORDS)
    if args.context:
        prompt += "\n# 背景（読者・媒体・目的など）\n" + args.context.strip() + "\n"
    if args.instructions:
        prompt += "\n# 追加の指示\n" + args.instructions.strip() + "\n"
    prompt += "\n# 原文\n<<<\n" + source + "\n>>>\n"

    size = len(prompt.encode("utf-8"))
    if size > MAX_PROMPT_BYTES:
        sys.exit(f"input too large for one call ({size} bytes > {MAX_PROMPT_BYTES}). Split it by section and run each part.")

    data, elapsed = run_agy(prompt, args.model, args.effort, args.timeout)
    text = strip_preface(data.get("response", "").strip())
    ok, report = check_output(source, text)
    if args.body_only:
        text = body_only(text)

    out_text = text + "\n"
    if args.out:
        op = os.path.abspath(os.path.expanduser(args.out))
        os.makedirs(os.path.dirname(op), exist_ok=True)
        with open(op, "w", encoding="utf-8") as f:
            f.write(out_text)
    sys.stdout.write(out_text)
    u = data.get("usage", {})
    sys.stderr.write(f"[agy-text] model={args.model or 'agy-setting'} effort={args.effort or 'agy-setting'} chars_in={len(source)} seconds={elapsed} "
                     f"in={u.get('input_tokens')} out={u.get('output_tokens')}"
                     + (f" saved={args.out}" if args.out else "") + "\n")
    sys.stderr.write(report + "\n")
    if not ok:
        sys.exit(5)  # result is printed and saved; exit 5 tells the caller the check found problems


if __name__ == "__main__":
    main()
