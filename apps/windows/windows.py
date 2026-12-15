"""Windows desktop I/O. No keyboard hook, clipboard watcher or persistence of text."""
import ctypes as ct
from ctypes import wintypes as w
from contextlib import contextmanager
import time
import win32gui as gui
import win32api as api
import win32clipboard as cb
from comtypes.client import CreateObject, GetModule
from actions import deliver

user = ct.WinDLL('user32', use_last_error=True)
seq = user.GetClipboardSequenceNumber
seq.restype = w.DWORD
user.RegisterHotKey.argtypes = [w.HWND,ct.c_int,w.UINT,w.UINT]
user.UnregisterHotKey.argtypes = [w.HWND,ct.c_int]

class Stop(Exception):
    pass

@contextmanager
def clipboard(hwnd):
    cb.OpenClipboard(hwnd)
    try:
        yield
    finally:
        cb.CloseClipboard()

class Keyboard(ct.Structure):
    _fields_ = [('vk',w.WORD),('scan',w.WORD),('flags',w.DWORD),('stamp',w.DWORD),
                ('extra',ct.c_size_t)]

class Event(ct.Structure):
    # INPUT union also accommodates MOUSEINPUT.
    _fields_ = [('kind',w.DWORD),('keyboard',Keyboard),('unused',ct.c_byte*8)]

assert ct.sizeof(Event)==(40 if ct.sizeof(w.HWND)==8 else 28)

def insert(text,valid,handle):
    # Native Edit controls accept literal multiline text via EM_REPLACESEL.
    if handle and gui.GetClassName(handle).lower() in ('edit','richedit20w','richedit50w','richeditd2dpt'):
        style=gui.GetWindowLong(handle,-16)
        if style & (0x800|0x20) or (not style&4 and ('\n' in text or '\r' in text)):
            raise Stop('当前文本框无法接收这段内容')
        body=ct.c_wchar_p(text.replace('\r\n','\n').replace('\r','\n').replace('\n','\r\n'))
        if not valid() or held():
            raise Stop('输入目标已变化，已取消')
        result=ct.c_size_t()
        if not user.SendMessageTimeoutW(w.HWND(handle),0xC2,1,body,2,750,ct.byref(result)):
            raise Stop('目标应用没有响应，请检查输入框')
        return
    # Never synthesize Enter/Tab, never swap clipboard data. An accelerator
    # or newline might submit a chat or move to another input control.
    if any(ord(c)<32 or ord(c)==127 for c in text) or len(text)>2048:
        raise Stop('粘贴支持单行短文本。多行内容请在源应用使用脱敏复制。')
    raw = text.encode('utf-16-le')
    events = (Event * len(raw))()
    for i in range(0,len(raw),2):
        code = raw[i] | (raw[i+1]<<8)
        for j in (0,1):
            events[i+j].kind=1
            events[i+j].keyboard=Keyboard(0,code,4|j*2,0,0)
    if not valid() or held():
        raise Stop('输入目标或按键状态已改变，已取消')
    if user.SendInput(len(events),events,ct.sizeof(Event))!=len(events):
        raise Stop('目标应用未完整接收输入，请检查内容')

def held():
    return any(api.GetAsyncKeyState(k)&0x8000 for k in (16,17,18,91,92))

class Session:
    automation = None

    def run(self,owner,copy):
        window = gui.GetForegroundWindow()
        version = seq()
        if not window or (not version and not copy):
            raise Stop('无法确认窗口或剪贴板状态')
        if self.automation is None:
            lib = GetModule('UIAutomationCore.dll')
            self.pattern_type = lib.IUIAutomationTextPattern
            self.automation = CreateObject(lib.CUIAutomation,interface=lib.IUIAutomation)
        uia = self.automation
        el = uia.GetFocusedElement()
        if not el or el.CurrentIsPassword or not el.CurrentHasKeyboardFocus:
            raise Stop('请在非密码文本框中操作')
        def current():
            return (window==gui.GetForegroundWindow() and version==seq()
                    and uia.CompareElements(el,uia.GetFocusedElement())
                    and not el.CurrentIsPassword and el.CurrentHasKeyboardFocus)
        if copy:
            pattern = el.GetCurrentPattern(10014)
            if not pattern:
                raise Stop('应用未提供可读取的文本选区')
            ranges = pattern.QueryInterface(self.pattern_type).GetSelection()
            if not ranges or ranges.Length != 1:
                raise Stop('请先选中一段连续文本')
            selection = ranges.GetElement(0)
            source = selection.GetText(32769)
            if not source:
                raise Stop('未读到选区，剪贴板保持不变')
        else:
            if el.CurrentControlType not in (50004,50030) or not el.CurrentIsEnabled:
                raise Stop('请将光标移入可编辑文本框')
            with clipboard(owner):
                if not cb.IsClipboardFormatAvailable(13):
                    raise Stop('剪贴板里没有纯文本')
                source = cb.GetClipboardData(13)
        def write(result):
            again = pattern.QueryInterface(self.pattern_type).GetSelection()
            if again.Length!=1 or again.GetElement(0).GetText(32769)!=source or not current():
                raise Stop('选区已变化，已取消')
            with clipboard(owner):
                if seq()!=version or window!=gui.GetForegroundWindow():
                    raise Stop('目标已变化，已取消')
                cb.EmptyClipboard()
                cb.SetClipboardText(result,13)
        deadline = time.monotonic()+1.2
        while held() and time.monotonic()<deadline:
            time.sleep(.012)
        if held():
            raise Stop('请松开快捷键后重试')
        deliver(copy,source,current,write,lambda result:insert(result,current,el.CurrentNativeWindowHandle))

