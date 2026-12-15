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
    for attempt in range(9):
        try:
            cb.OpenClipboard(hwnd)
            break
        except Exception:
            if attempt == 8:
                raise Stop("剪贴板正被占用，请稍后重试")
            time.sleep(.015)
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

def crlf(text):
    return text.replace('\r\n','\n').replace('\r','\n').replace('\n','\r\n')

def edit_kind(name):
    name=name.lower()
    if name.startswith('windowsforms10.'):
        name=name.split('.')[1]
    if name=='edit': return 'edit'
    if name in ('richedit20w','richedit50w','richeditd2dpt','richedit60w'):
        return 'rich'

class ThreadInfo(ct.Structure):
    _fields_=[('size',w.DWORD),('flags',w.DWORD),('active',w.HWND),('focus',w.HWND),
              ('other',w.HWND*4),('rect',w.RECT)]

def focused():
    info=ThreadInfo()
    info.size=ct.sizeof(info)
    if user.GetGUIThreadInfo(0,ct.byref(info)):
        return info.focus

def message(h,msg,a=0,b=0):
    out=ct.c_size_t()
    if not user.SendMessageTimeoutW(w.HWND(h),msg,a,b,2,750,ct.byref(out)):
        raise Stop('无法读取或写入，请检查应用是否响应及权限是否一致')
    return out.value

def safe_edit(h):
    if gui.GetWindowLong(h,-16)&0x20 or message(h,0xD2):
        raise Stop('密码框不支持此操作')

def native_selection(h,kind):
    # Only system-marshalled messages below WM_USER work across processes.
    safe_edit(h)
    left,right=w.DWORD(),w.DWORD()
    message(h,0xB0,ct.byref(left),ct.byref(right))
    a,b=left.value,right.value
    if a>=b: raise Stop('请先选中一段文本')
    if b-a>65536: raise Stop('请缩短选区')
    size=message(h,14)
    if size>1048576: raise Stop('文档过大，请在较小的文本框中操作')
    buf=ct.create_unicode_buffer(size+2)
    count=message(h,13,len(buf),buf)
    if count>size or message(h,14)!=size: raise Stop('文本正在变化，请重试')
    raw=ct.string_at(ct.addressof(buf),count*2)
    if kind=='rich':
        # RichEdit selection offsets count one UTF-16 unit per paragraph.
        raw=raw.decode('utf-16-le').replace('\r\n','\r').encode('utf-16-le')
    if b*2>len(raw): raise Stop('无法核对选区，请重试')
    return a,b,raw[a*2:b*2].decode('utf-16-le')

def editable(el,lib):
    if not el.CurrentIsEnabled or el.CurrentIsPassword: return False
    kind=el.CurrentControlType
    if kind not in (50004,50030,50026,50025,50033): return False
    try:
        value=el.GetCurrentPattern(10002)
        if value:
            return not value.QueryInterface(lib.IUIAutomationValuePattern).CurrentIsReadOnly
    except Exception:
        return False
    if kind==50004: return True
    if not el.CurrentIsKeyboardFocusable: return False
    try:
        pattern=el.GetCurrentPattern(10014)
        if pattern:
            doc=pattern.QueryInterface(lib.IUIAutomationTextPattern).DocumentRange
            readonly=doc.GetAttributeValue(40015)
            if isinstance(readonly,bool): return not readonly
    except Exception:
        pass
    return (el.CurrentAriaRole or '').lower() in ('textbox','searchbox')

def insert(text,valid,handle):
    # Native Edit controls accept literal multiline text via EM_REPLACESEL.
    if handle and edit_kind(gui.GetClassName(handle)):
        safe_edit(handle)
        style=gui.GetWindowLong(handle,-16)
        if style & (0x800|0x20) or (not style&4 and ('\n' in text or '\r' in text)):
            raise Stop('当前文本框无法接收这段内容')
        body=ct.c_wchar_p(crlf(text))
        if not valid() or held():
            raise Stop('输入目标已变化，已取消')
        message(handle,0xC2,1,body)
        return
    # Never synthesize Enter/Tab, never swap clipboard data. An accelerator
    # or newline might submit a chat or move to another input control.
    if any(ord(c)<32 or ord(c)==127 for c in text) or len(text)>2048:
        raise Stop('粘贴支持单行短文本。多行内容请在源应用使用脱敏复制。')
    for start in range(0,len(text),8):
        if start:
            time.sleep(.012)
        if not valid() or held():
            raise Stop('输入已停止，请检查已输入的部分')
        send_chunk(text[start:start+8])

def send_chunk(text):
    raw = text.encode('utf-16-le')
    events = (Event * len(raw))()
    for i in range(0,len(raw),2):
        code = raw[i] | (raw[i+1]<<8)
        for j in (0,1):
            events[i+j].kind=1
            events[i+j].keyboard=Keyboard(0,code,4|j*2,0,0)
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
            self.lib = lib
            self.automation = CreateObject(lib.CUIAutomation,interface=lib.IUIAutomation)
        uia = self.automation
        el = uia.GetFocusedElement()
        if not el or el.CurrentIsPassword or not el.CurrentHasKeyboardFocus:
            raise Stop('请在非密码文本框中操作')
        handle=focused()
        kind=edit_kind(gui.GetClassName(handle)) if handle else None
        def current():
            return (window==gui.GetForegroundWindow() and version==seq()
                    and handle==focused() and uia.CompareElements(el,uia.GetFocusedElement())
                    and not el.CurrentIsPassword and el.CurrentHasKeyboardFocus
                    and window==gui.GetForegroundWindow() and handle==focused() and version==seq())
        if copy:
            def selection():
                pattern=el.GetCurrentPattern(10014)
                if not pattern: raise Stop('应用未提供可读取的选区，可先普通复制再脱敏粘贴')
                ranges=pattern.QueryInterface(self.lib.IUIAutomationTextPattern).GetSelection()
                if not ranges or ranges.Length!=1: raise Stop('请先选中一段连续文本')
                return (ranges.GetElement(0).GetText(32769),)
            if kind: safe_edit(handle)
            try:
                snapshot=selection()
                if not snapshot[-1]: raise Stop('请先选中一段文本')
            except Exception:
                if not kind: raise
                def selection(): return native_selection(handle,kind)
                snapshot=selection()
            source=snapshot[-1]
        else:
            if not kind and not editable(el,self.lib):
                raise Stop('请点入可编辑框，或在原文处使用脱敏复制')
            with clipboard(owner):
                if not cb.IsClipboardFormatAvailable(13):
                    raise Stop('剪贴板里没有纯文本')
                source = cb.GetClipboardData(13)
        def write(result):
            if selection()!=snapshot or not current():
                raise Stop('选区已变化，已取消')
            with clipboard(owner):
                if seq()!=version or window!=gui.GetForegroundWindow():
                    raise Stop('目标已变化，已取消')
                cb.EmptyClipboard()
                cb.SetClipboardText(crlf(result),13)
        deadline = time.monotonic()+1.2
        while held() and time.monotonic()<deadline:
            time.sleep(.012)
        if held():
            raise Stop('请松开快捷键后重试')
        deliver(copy,source,current,write,lambda result:insert(result,current,handle if kind else None))

