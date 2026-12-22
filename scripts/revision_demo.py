"""In-memory poster editor example. Run with Python alone, no file or host access."""
import json
from copy import deepcopy

from revision_book import RevisionBook, signature


class Poster:
    """The editor owns page snapshots. RevisionBook owns review semantics."""

    def __init__(self, state):
        state = deepcopy(state)
        self.document = state["document"]
        self.pages = state["pages"]
        parents = {key: page["parent"] for key, page in self.pages.items()}
        self.book = RevisionBook(state.get("workflow"), parents, state["current"])

    def snapshot(self):
        return deepcopy(dict(document=self.document, pages=self.pages,
                             current=self.book.current, workflow=self.book.data))

    def add(self, key, parent, *, fork=None, **changes):
        fields = deepcopy(self.fields(parent))
        if not all(isinstance(v, str) for v in changes.values()):
            raise ValueError("示例只支持文本字段")
        if fork is not None and changes:
            raise ValueError("先从原稿派生，再保存修改")
        fields.update(changes)
        self.book.add(key, parent, fork=fork, fingerprint=signature(fields))
        self.pages[key] = dict(parent=parent, fields=fields)

    def fields(self, key):
        if key is None:
            return {}
        fields = self.pages[key]["fields"]
        if signature(fields) != self.book.versions[key].get("fingerprint"):
            raise ValueError("海报快照已变化，请重新核实")
        return dict(fields)

    def compare(self, key):
        base = self.book.baseline(key)
        before, after = self.fields(base), self.fields(key)
        changes = {k: [before.get(k), after.get(k)] for k in sorted(before.keys() | after.keys())
                   if before.get(k) != after.get(k)}
        guard = self.book.guard(key, self.document)
        allowed = self.book.record_preview(key, self.document, guard)
        return dict(baseline=base, target=key, changes=changes, canReview=allowed, token=guard)

    def decide(self, preview, action, note=""):
        key = preview["target"]
        self.fields(key)
        self.fields(self.book.baseline(key))
        self.book.decide(key, action, note, preview["token"], context=self.document)


def example():
    poster = Poster(dict(document="summer-posters", pages={}, current=None))
    poster.add("draft", None, title="夏日展", color="白")
    poster.add("blue-base", "draft", fork="蓝色")
    poster.add("blue", "blue-base", color="蓝")
    outdated = poster.compare("blue")
    poster.decide(poster.compare("draft"), "approve")
    # Simulate a second invocation reading the persisted, host-specific document.
    poster = Poster(json.loads(json.dumps(poster.snapshot())))
    try:
        poster.decide(outdated, "approve")
    except ValueError as exc:
        stopped = str(exc)
    else:
        raise AssertionError("stale preview accepted")
    preview = poster.compare("blue")
    poster.decide(preview, "reject", "保留白色背景")
    return dict(summary=poster.book.summary(), stale=stopped,
                comparison=preview, decisions=poster.book.data["events"])


if __name__ == "__main__":
    print(json.dumps(example(), ensure_ascii=False, indent=2))
