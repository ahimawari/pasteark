"""Clipboard flow tests with a fake in-memory clipboard (synthetic data)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pasteark.clipboard import ClipboardWatcher, clean_once


class FakeClipboard:
    def __init__(self, text=None):
        self.text = text
        self.writes = 0

    def get(self):
        return self.text

    def set(self, t):
        self.text = t
        self.writes += 1
        return True


def test_clean_once_masks_and_reports():
    cb = FakeClipboard("电话 13812345678，邮箱 test@example.com")
    n = clean_once(cb.get, cb.set, use_ark=False)
    assert n == 2
    assert cb.text == "电话 138****5678，邮箱 te***@example.com"


def test_clean_once_leaves_clean_text_untouched():
    cb = FakeClipboard("订单号 123456789012345678 已发货")
    assert clean_once(cb.get, cb.set, use_ark=False) == 0
    assert cb.writes == 0


def test_clean_once_unreadable():
    cb = FakeClipboard(None)
    assert clean_once(cb.get, cb.set, use_ark=False) == -1


def test_watcher_swaps_in_place_and_skips_own_write():
    cb = FakeClipboard()
    seen = []
    w = ClipboardWatcher(cb.get, cb.set, use_ark=False,
                         on_clean=seen.append)
    assert w.poll_once() == 0          # empty clipboard
    cb.text = "车牌京A12345，电话 13812345678"   # user copies
    assert w.poll_once() == 2          # swapped clean in place
    assert cb.text == "车牌京A***45，电话 138****5678"
    assert seen == [2]
    assert w.poll_once() == 0          # own write not re-processed
    assert cb.writes == 1


def test_watcher_restore_puts_original_back_once():
    cb = FakeClipboard("电话 13812345678")
    w = ClipboardWatcher(cb.get, cb.set, use_ark=False)
    assert w.poll_once() == 1
    assert w.restore() is True
    assert cb.text == "电话 13812345678"
    assert w.poll_once() == 0          # restored original not re-cleaned
    assert w.restore() is False        # nothing left to restore


def test_watcher_new_copy_after_clean_is_processed():
    cb = FakeClipboard("电话 13812345678")
    w = ClipboardWatcher(cb.get, cb.set, use_ark=False)
    assert w.poll_once() == 1
    cb.text = "邮箱 test@example.com"   # user copies something new
    assert w.poll_once() == 1
    assert cb.text == "邮箱 te***@example.com"


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all clipboard tests passed")
