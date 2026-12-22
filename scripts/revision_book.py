"""Host-independent version ledger. A host owns identifiers, files and atomic publication.

A branch tip is work in progress. A decision pins one exact revision, independent
of the editor cursor. Nothing here knows about Pen, After Effects or the disk.
"""
import hashlib
import json
from datetime import datetime


def ensure(ok, message):
    if not ok:
        raise ValueError(message)


def text(value, limit, required=False):
    ensure(isinstance(value, str), "请输入文字")
    value = value.strip()
    ensure((value or not required) and len(value) <= limit and
           all(c.isprintable() for c in value), f"请填写单行文字，最多 {limit} 字")
    return value


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def signature(data):
    payload = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode()).hexdigest()


class RevisionBook:
    """Use one ephemeral instance per transaction, write data only on success."""

    def __init__(self, data, parents, current):
        if data is None:
            data = dict(schema=1, confirmed=None, events=[], branches={
                "main": dict(name="主方案", tip=current, archived=False)
            }, versions={key: dict(parent=parent, branch="main", status="legacy")
                         for key, parent in parents.items()})
        ensure(data.get("schema") == 1, "版本记录格式不兼容")
        self.data = data
        self.versions = data["versions"]
        self.branches = data["branches"]
        self.current = current
        ensure(set(self.versions) == set(parents) and
               (not parents or current in parents) and
               (not data["confirmed"] or data["confirmed"] in parents),
               "版本历史不一致，请核对备份")
        for key, entry in self.versions.items():
            ensure(entry["parent"] == parents[key] and entry["branch"] in self.branches
                   and (not parents[key] or parents[key] in parents), "版本来源有误")
        for key, branch in self.branches.items():
            ensure((not parents and not branch["tip"]) or
                   self.versions.get(branch["tip"], {}).get("branch") == key,
                   "方案版本不完整")

    @property
    def confirmed(self):
        return self.data["confirmed"]

    def branch(self, rev):
        return self.branches[self.versions[rev]["branch"]]

    def can_review(self, rev):
        branch = self.branch(rev)
        return (not branch["archived"] and branch["tip"] == rev
                and self.versions[rev]["status"] == "pending")

    def pending_count(self):
        return sum(self.can_review(b["tip"]) for b in self.branches.values() if b["tip"])

    def superseded(self, rev):
        """A new tip after a rollback may be a sibling, not a descendant."""
        branch = self.branch(rev)
        tip, seen = branch["tip"], set()
        while tip and self.branch(tip) is branch:
            ensure(tip not in seen, "方案版本来源循环")
            seen.add(tip)
            tip = self.versions[tip]["parent"]
            if tip == rev:
                return True
        return False

    def can_archive(self, rev):
        b = self.branch(rev)
        return (not b["archived"] and b["tip"] == rev and b is not self.branch(self.current)
                and (not self.confirmed or b is not self.branch(self.confirmed)))

    def baseline(self, rev):
        row = self.versions[rev]
        if "decision" in row:
            return row["decision"]["baseline"]
        if self.can_review(rev) and self.confirmed:
            return self.confirmed
        return row["parent"]

    def guard(self, rev, context):
        # An unrelated report preview never invalidates a pending decision.
        return signature([context, rev, self.current, self.confirmed, self.branch(rev),
                          self.versions[rev], self.baseline(rev)])

    def check(self, rev, context, guard):
        ensure(rev in self.versions and guard == self.guard(rev, context),
               "版本、说明或确认稿已变，请刷新历史后重新查看")

    def summary(self):
        """A shared view of the editor cursor, confirmed revision and actionable tips."""
        return dict(branch=self.branch(self.current)["name"] if self.current else "",
                    current=self.current, confirmed=self.confirmed, pending=self.pending_count())

    def record_preview(self, rev, context, guard, *, blocked=False):
        """Only call after producing the comparison for this exact pair of revisions."""
        self.check(rev, context, guard)
        previews = self.data.setdefault("previews", {})
        if blocked or not self.can_review(rev):
            previews.pop(rev, None)
            return False
        previews[rev] = guard
        return True

    def branch_name(self, name):
        name = text(name, 32, True)
        ensure(all(b["name"].casefold() != name.casefold() for b in self.branches.values()),
               "方案名已存在，请换个名称")
        return name

    def add(self, rev, parent, *, fork=None, **metadata):
        ensure(rev not in self.versions and
               ((not self.versions and not parent) or parent in self.versions), "无效的版本来源")
        if fork is not None:
            ensure(parent and rev not in self.branches, "请从已有版本创建方案")
            key = rev
            self.branches[key] = dict(name=self.branch_name(fork), tip=rev, archived=False)
        else:
            key = self.versions[parent]["branch"] if parent else "main"
            ensure(not self.branches[key]["archived"], "归档方案只能派生新方案")
            self.branches[key]["tip"] = rev
        self.versions[rev] = dict(metadata, branch=key, parent=parent, date=now(),
                                  status="base" if fork is not None else "pending")
        self.current = rev

    def annotate(self, rev, title, author):
        item = self.versions[rev]
        ensure(not self.branch(rev)["archived"] and "decision" not in item, "已审核或归档，不能修改说明")
        item.update(title=text(title, 80, True), author=text(author, 32) or "未标注")

    def archive(self, rev):
        ensure(self.can_archive(rev), "请选择非当前、未含确认稿的方案末版")
        self.branch(rev)["archived"] = True
        self.data["events"].append(dict(action="archive", revision=rev, date=now()))

    def decide(self, rev, action, note, guard, *, context):
        # Every adapter must re-check freshness, even if it never displays a history list.
        self.check(rev, context, guard)
        ensure(action in ("approve", "reject"), "无效的决定")
        row = self.versions[rev]
        ensure(self.can_review(rev), "只能审核未归档方案的待审末版")
        ensure(self.data.get("previews", {}).get(rev) == guard and guard, "请先查看此版本的修改对照")
        decision = dict(action=action, revision=rev, date=now(), note=text(note, 300, action == "reject"),
                        baseline=self.baseline(rev), guard=guard, prior=self.confirmed)
        self.data["events"].append(decision)
        row.update(decision=decision, status="approved" if action == "approve" else "rejected")
        if action == "approve":
            self.data["confirmed"] = rev
