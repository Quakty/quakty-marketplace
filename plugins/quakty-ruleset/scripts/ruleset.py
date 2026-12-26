#!/usr/bin/env python3
"""檢查 CLAUDE.md 規範的標籤、層級、到期與重複。

ruleset.py check [路徑...]  檢查（預設：使用者層級 + 目前專案），有違規時 exit 1
ruleset.py mark  [路徑...]  記錄「今天已完成審查」
ruleset.py hook             Claude Code hook 入口，從 stdin 讀 JSON
"""
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

MAX_LAYERS = 5
MIN_RULES = 3
REVIEW_EVERY_DAYS = 30
NAMES = ("CLAUDE.md", "CLAUDE.local.md")
SKIP_DIRS = {"node_modules", "venv", "vendor"}
CONFIG = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude").resolve()
FORMAT = "格式：- 規範內容 #why: 原因 #review: YYYY-MM-DD（或 #until: 日期或失效原因，或 #forever，三選一）"

TAG = re.compile(r"(?<![A-Za-z0-9_/#&])#(?:(why|review|until):|(forever)(?![\w-]):?)")
ITEM = re.compile(r"\s*(?:[-*+]|\d+[.)])\s+")
FENCE = re.compile(r"\s*(`{3,}|~{3,})")
# 標題、引用、分隔線、@import、單獨一行的 XML 標籤：不是規範
NOT_RULE = re.compile(r"\s*(?:#{1,6}(?:\s|$)|>|([-*_])(?:\s*\1){2,}\s*$|@\S+\s*$|</?[A-Za-z][^>]*>\s*$)")


def parse_rules(text):
    """回傳 [(行號, 文字)]。頂層清單項目與一般段落都算規範，否則改寫成段落就能規避。"""
    text = re.sub(r"<!--.*?-->", lambda m: "\n" * m[0].count("\n"), text, flags=re.S)
    rules, cur, base, fence, blank = [], None, None, None, False
    for no, line in enumerate(text.splitlines(), 1):
        line = line.expandtabs(4)
        f = FENCE.match(line)
        if fence:
            if f and f[1].startswith(fence) and not line.strip(" `~"):
                fence = None
            continue
        if f:
            fence = f[1]
            continue
        if not line.strip():
            blank = True
            continue
        indent = len(line) - len(line.lstrip())
        nested = cur is not None and base is not None and indent >= base + 2
        if not nested and NOT_RULE.match(line):
            cur = None
        elif not nested and ITEM.match(line):
            cur, base = [no, ITEM.sub("", line, count=1)], indent
            rules.append(cur)
        elif nested or (cur and not blank):
            cur[1] += " " + line.strip()
        else:
            cur, base = [no, line.strip()], None
            rules.append(cur)
        blank = False
    return [tuple(r) for r in rules]


def parse_tags(text):
    """回傳 (規範內容, [(標籤, 值)])；行內程式碼裡的 # 不算標籤。"""
    text = re.sub(r"`[^`]*`", lambda m: m[0].replace("#", "＃"), text)
    hits = list(TAG.finditer(text))
    ends = [h.start() for h in hits[1:]] + [len(text)]
    tags = [(h[1] or h[2], text[h.end():end].strip()) for h, end in zip(hits, ends)]
    return (text[:hits[0].start()] if hits else text).strip(), tags


def iso_date(value):
    m = re.match(r"\d{4}-\d{2}-\d{2}(?!\d)", value)
    try:
        return dt.date.fromisoformat(m[0]) if m else None
    except ValueError:
        return None


def tag_errors(body, tags):
    names = [n for n, _ in tags]
    errors = []
    if not body:
        errors.append("規範內容須寫在標籤之前")
    if names.count("why") != 1:
        errors.append(f"#why 必須剛好一個，目前 {names.count('why')} 個")
    life = [n for n in names if n != "why"]
    if len(life) != 1:
        errors.append(f"#review／#until／#forever 必須剛好一個，目前 {len(life)} 個")
    for name, value in tags:
        if name in ("why", "until") and not value:
            errors.append(f"#{name} 不可空白")
        if name == "review" and not iso_date(value):
            errors.append("#review 須為有效日期 YYYY-MM-DD")
        # 寫壞的日期若當成「原因」，就永遠不會到期
        if name == "until" and re.match(r"\d{4}\s*[-/.年]", value) and not iso_date(value):
            errors.append("#until 的日期須為有效的 YYYY-MM-DD")
    return errors


def git(cwd, *args, stdin=None):
    try:
        r = subprocess.run(["git", "-C", str(cwd), *args], input=stdin, capture_output=True, text=True)
    except OSError:
        return None
    return r.stdout if r.returncode in (0, 1) else None


class Scope:
    """一個使用者層級或專案層級的檢查範圍。"""

    def __init__(self, path):
        path = Path(path).resolve()
        if path.is_file():
            path = path.parent
        self.is_user = path == CONFIG
        self.root = path
        self.repo = str(path)
        out = None if self.is_user else git(path, "rev-parse", "--path-format=absolute", "--show-toplevel", "--git-common-dir")
        self.is_git = bool(out)
        if out:
            top, common = out.splitlines()
            # 同一 repo 的所有 worktree 共用 git-common-dir，以此認定是同一份規範
            self.root, self.repo = Path(top).resolve(), str(Path(common).resolve())
        self.marker = CONFIG / "quakty-ruleset" / hashlib.sha256(self.repo.encode()).hexdigest()[:16]

    def layer_of(self, path):
        return path.parent.parent if path.parent.name == ".claude" and not self.is_user else path.parent

    def files(self):
        if self.is_user:
            found = [self.root / n for n in NAMES]
        else:
            found = []
            for d, dirs, names in os.walk(self.root):
                here = Path(d)
                # 巢狀 repo、submodule、worktree 有自己的範圍
                if here != self.root and (".git" in dirs or ".git" in names):
                    dirs[:] = []
                    continue
                found += [here / n for n in NAMES if n in names]
                if ".claude" in dirs:
                    found += [here / ".claude" / n for n in NAMES]
                # shortcut: 家目錄或其上層只看根層，要支援把家目錄當專案時再改
                stop = here == Path.home() or here in Path.home().parents
                dirs[:] = [] if stop else sorted(x for x in dirs if x[0] != "." and x not in SKIP_DIRS)
        found = [p for p in found if p.is_file() and not (self.is_user is False and p.resolve().parent == CONFIG)]
        nested = [str(p) for p in found if self.layer_of(p) != self.root and p.name == "CLAUDE.md"]
        if self.is_git and nested:
            ignored = set((git(self.root, "check-ignore", "-z", "--stdin", stdin="\0".join(nested)) or "").split("\0"))
            found = [p for p in found if str(p) not in ignored]
        return found


def scan(scopes):
    """回傳 (files, errors, due, dups)。errors 為 (相關檔案, 行號, 訊息)，due 為 (檔案, 行號, 訊息, 日期)。"""
    today = dt.date.today()
    files, errors, due, bodies, reported, seen = [], [], [], {}, set(), set()

    def fresh(scope, path, msg):
        """同一 repo 的不同 worktree 出現同樣問題時只報一次。"""
        key = (scope.repo, str(path.relative_to(scope.root)), msg)
        return key not in reported and not reported.add(key)

    for scope in {s.root: s for s in scopes}.values():
        layers = {}
        for path in scope.files():
            if path.resolve() in seen:
                continue
            seen.add(path.resolve())
            text = path.read_text(encoding="utf-8-sig", errors="replace")
            # 工具產生的檔案會被覆寫，改了也沒用
            if re.match(r"\s*<!--(?:(?!-->).)*do not edit", text, re.S | re.I):
                continue
            rules = parse_rules(text)
            layers.setdefault(scope.layer_of(path), []).append((path, len(rules)))
            for no, raw in rules:
                body, tags = parse_tags(raw)
                for msg in tag_errors(body, tags):
                    if fresh(scope, path, f"{msg}：{body[:40]}"):
                        errors.append(([path], no, f"{msg}：{body[:40]}"))
                for name, value in tags:
                    date = iso_date(value) if name in ("review", "until") else None
                    if date and date <= today:
                        msg = f"{'需重新檢視' if name == 'review' else '已失效'}（{date}）：{body[:40]}"
                        if fresh(scope, path, msg):
                            due.append((path, no, msg, date))
                key = " ".join(body.split()).casefold().strip(" 。.;；")
                if key:
                    bodies.setdefault(key, {}).setdefault(scope.repo, {}).setdefault(scope.root, []).append((path, no))
        for layer, members in sorted(layers.items()):
            parents = [p for p in layers if p != scope.root and p in layer.parents]
            level = 1 if layer == scope.root else len(parents) + 2
            count = sum(n for _, n in members)
            files += [(level, n, p, scope) for p, n in members]
            paths = [p for p, _ in members]
            if layer != scope.root and count < MIN_RULES:
                up = max(parents, key=lambda p: len(p.parts), default=scope.root)
                msg = f"此層只有 {count} 條規範（至少 {MIN_RULES} 條），請併入上層 {up} 的 CLAUDE.md 並刪除此檔"
                if fresh(scope, paths[0], "min"):
                    errors.append((paths, 1, msg))
            if level > MAX_LAYERS and fresh(scope, paths[0], "depth"):
                chain = [p for d in parents for p, _ in layers[d]]
                errors.append((paths + chain, 1, f"第 {level} 層，超過上限 {MAX_LAYERS} 層"))

    dups = []
    for by_repo in bodies.values():
        # 每個 repo 只取一個 worktree（出現最多次者），跨 worktree 的相同規範不算重複
        places = [x for by_root in by_repo.values() for x in max(by_root.values(), key=len)]
        if len(places) > 1:
            dups.append(places)
    return files, errors, due, dups


def last_review(scope):
    try:
        return dt.date.fromisoformat(scope.marker.read_text().strip())
    except (OSError, ValueError):
        return dt.date.min


def show_error(e):
    return f"{e[0][0]}:{e[1]} {e[2]}"


def cmd_check(scopes):
    files, errors, due, dups = scan(scopes)
    print("## 檔案")
    for level, n, path, scope in files:
        print(f"{'使用者層級' if scope.is_user else f'第 {level} 層'} {n} 條 {path}")
    sections = {
        "違規": [show_error(e) for e in errors],
        "到期": [f"{p}:{no} {msg}" for p, no, msg, _ in due],
        "文字相同的規範": [" = ".join(f"{p}:{no}" for p, no in d) for d in dups],
    }
    for title, lines in sections.items():
        print(f"\n## {title}（{len(lines)}）")
        print("\n".join(lines) or "無")
    if errors:
        print(f"\n{FORMAT}")
    return 1 if errors else 0


def cmd_mark(scopes):
    for s in scopes:
        s.marker.parent.mkdir(parents=True, exist_ok=True)
        s.marker.write_text(dt.date.today().isoformat() + "\n")
        print(f"已記錄審查日期：{s.root}")
    return 0


def session_started(transcript):
    try:
        with open(transcript, encoding="utf-8", errors="replace") as f:
            for line in f:
                m = re.search(r'"timestamp":\s*"([^"]+)"', line)
                if m:
                    return dt.datetime.fromisoformat(m[1].replace("Z", "+00:00")).timestamp()
    except (OSError, ValueError):
        pass
    return None


def cmd_hook():
    data = json.loads(sys.stdin.buffer.read())
    event = data["hook_event_name"]
    project = os.environ.get("CLAUDE_PROJECT_DIR") or data["cwd"]

    if event == "SessionStart":
        scopes = [Scope(CONFIG), Scope(project)]
        files, errors, due, _ = scan(scopes)
        notes = []
        if errors:
            notes.append(f"{len(errors)} 項違規")
        active = {f[3].root: f[3] for f in files}.values()
        # 別的 worktree 審查過但尚未合併時，這裡仍是舊日期，不重複提醒
        reviewed = {f[2]: last_review(f[3]) for f in files}
        pending = [d for d in due if d[3] > reviewed[d[0]]]
        if pending:
            notes.append(f"{len(pending)} 條規範到期")
        if any((dt.date.today() - last_review(s)).days >= REVIEW_EVERY_DAYS for s in active):
            notes.append(f"超過 {REVIEW_EVERY_DAYS} 天未審查")
        if notes:
            msg = f"CLAUDE.md 規範：{'、'.join(notes)}。執行 /quakty-ruleset:review 進行審查。"
            print(json.dumps({"systemMessage": msg, "hookSpecificOutput": {
                "hookEventName": event,
                "additionalContext": msg + "先完成使用者的要求，不要自行開始審查或修改既有規範。"}}))
        return 0

    if event == "PostToolUse":
        path = Path(data["tool_input"].get("file_path", ""))
        if path.name not in NAMES or not path.is_file():
            return 0
        path = path.resolve()
        scope = Scope(path)
        if not scope.is_user and not scope.is_git:
            layer = scope.layer_of(path)
            inside = Path(project).resolve() in [layer, *layer.parents]
            scope = Scope(project if inside else layer)
        errors = [e for e in scan([scope])[1] if path in [p.resolve() for p in e[0]]]
    elif event == "Stop":
        start = session_started(data.get("transcript_path", ""))
        if data.get("stop_hook_active") or start is None:
            return 0
        # 只擋本次工作階段動過的檔案（含經由 Bash 修改），既有違規由 SessionStart 提醒
        errors = [e for e in scan([Scope(CONFIG), Scope(project)])[1]
                  if any(p.stat().st_mtime >= start for p in e[0])]
    else:
        return 0
    if errors:
        reason = "CLAUDE.md 不符合規範格式，請修正；若不是你改的檔案，只需告知使用者：\n"
        print(json.dumps({"decision": "block", "reason": reason + "\n".join(map(show_error, errors[:20])) + "\n" + FORMAT}))
    return 0


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8")
    if argv == ["hook"]:
        return cmd_hook()
    if argv and argv[0] in ("check", "mark"):
        missing = [p for p in argv[1:] if not Path(p).exists()]
        if missing:
            print(f"路徑不存在：{', '.join(missing)}", file=sys.stderr)
            return 2
        scopes = [Scope(p) for p in argv[1:] or [CONFIG, "."]]
        return (cmd_check if argv[0] == "check" else cmd_mark)(scopes)
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
