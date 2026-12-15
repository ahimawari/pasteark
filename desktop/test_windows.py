"""Exercise the session logic against fake OS boundaries on any build host."""
import ctypes as c
from ctypes import wintypes
import sys
from unittest import TestCase
from unittest.mock import MagicMock,patch
from types import SimpleNamespace as Obj
from importlib.util import spec_from_file_location,module_from_spec
from core import ROOT

def mock_windows():
    spec=spec_from_file_location('fake_os',ROOT/'windows.py')
    win=module_from_spec(spec)
    deps={k:MagicMock() for k in ('win32api','win32clipboard','win32gui','comtypes','comtypes.client')}
    with patch.dict(sys.modules,deps),patch.object(c,'WinDLL',create=True),patch.object(wintypes,'DWORD',c.c_uint32):
        spec.loader.exec_module(win)
    win.seq.return_value=4
    win.gui.GetForegroundWindow.return_value=22
    win.api.GetAsyncKeyState.return_value=0
    win.cb.GetClipboardData.return_value='验证码：483926'
    return win

class SessionTests(TestCase):
    def setUp(self):
        self.w=w=mock_windows()
        self.s=s=w.Session()
        s.automation=MagicMock()
        s.pattern_type=object
        self.el=el=s.automation.GetFocusedElement.return_value
        el.CurrentIsPassword=False
        el.CurrentControlType=50004
        el.CurrentNativeWindowHandle=0
        sel=el.GetCurrentPattern.return_value.QueryInterface.return_value.GetSelection.return_value
        sel.Length=1
        self.read=sel.GetElement.return_value.GetText
        self.read.return_value='张三的电话 13812345678'
        w.user.SendInput.side_effect=lambda n,events,size:n

    def test_copy(self):
        self.s.run(1,True)
        self.w.cb.SetClipboardText.assert_called_once_with('[人物A]的电话 [手机1]',13)
        self.w.cb.GetClipboardData.assert_not_called()
        self.w.user.SendInput.assert_not_called()

    def test_stale_after_open(self):
        self.w.seq.side_effect=[4,4,4,5]
        with self.assertRaises(self.w.Stop): self.s.run(1,True)
        self.w.cb.EmptyClipboard.assert_not_called()
        self.w.cb.CloseClipboard.assert_called_once()

    def test_paste(self):
        self.s.run(1,False)
        self.w.cb.EmptyClipboard.assert_not_called()
        self.w.cb.SetClipboardText.assert_not_called()
        n,events,_=self.w.user.SendInput.call_args.args
        self.assertEqual(''.join(chr(events[i].keyboard.scan) for i in range(0,n,2)),'验证码：[验证码1]')

    def test_selection_change(self):
        self.read.side_effect=['张三的电话 13812345678','changed']
        with self.assertRaises(self.w.Stop): self.s.run(1,True)
        self.w.cb.EmptyClipboard.assert_not_called()

    def test_focus_loss(self):
        self.s.automation.CompareElements.return_value=False
        with self.assertRaises(ValueError): self.s.run(1,False)
        self.w.user.SendInput.assert_not_called()

    def test_password(self):
        self.el.CurrentIsPassword=True
        for mode in (False,True):
            with self.assertRaises(self.w.Stop): self.s.run(1,mode)
        self.w.cb.OpenClipboard.assert_not_called()

    def test_no_submit(self):
        self.w.cb.GetClipboardData.return_value='张三的电话 13812345678\n提交'
        with self.assertRaises(self.w.Stop): self.s.run(1,False)
        self.w.user.SendInput.assert_not_called()

    def test_native_multiline(self):
        self.el.CurrentNativeWindowHandle=123
        self.w.gui.GetClassName.return_value='Edit'
        self.w.gui.GetWindowLong.return_value=4
        self.w.cb.GetClipboardData.return_value='张三的电话 13812345678\nABC'
        self.s.run(1,False)
        self.assertEqual(self.w.user.SendMessageTimeoutW.call_args.args[3].value,
                         '[人物A]的电话 [手机1]\r\nABC')
        self.w.cb.EmptyClipboard.assert_not_called()

