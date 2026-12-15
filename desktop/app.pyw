import os
import sys
import ctypes as ct
import json
from pathlib import Path
import win32api as api
import win32gui as gui
import win32con as con
from core import DEFAULT, ROOT, pair, chord
from windows import user, Session, Stop
import settings

CONFIG=Path(os.environ['LOCALAPPDATA'])/'PasteArk'/'keys.json'
ICON=ROOT/'ark.ico'
CLICK=con.WM_USER+21
REOPEN=gui.RegisterWindowMessage('TaskbarCreated')

class Tray:
    def __init__(self):
        self.session=Session()
        self.busy=False
        self.editing=False
        self.keys=DEFAULT
        try:
            self.keys=pair(json.loads(CONFIG.read_text(encoding='utf8')))
        except (OSError,ValueError,TypeError,KeyError,AttributeError):
            pass
        self.inst=api.GetModuleHandle(None)
        wc=gui.WNDCLASS()
        wc.hInstance=self.inst
        wc.lpszClassName='PasteArk.Tray'
        wc.lpfnWndProc={CLICK:self.click,0x0312:self.hotkey,
                        con.WM_DESTROY:self.destroy,REOPEN:self.add}
        gui.RegisterClass(wc)
        self.hwnd=gui.CreateWindow(wc.lpszClassName,'PasteArk',0,0,0,0,0,0,0,self.inst,None)
        self.icon=gui.LoadImage(0,str(ICON),con.IMAGE_ICON,0,0,con.LR_LOADFROMFILE|con.LR_DEFAULTSIZE)
        self.add()
        if not self.bind(self.keys):
            self.notify('快捷键被占用。请在托盘中修改后保存。')

    def add(self,*args):
        gui.Shell_NotifyIcon(gui.NIM_ADD,(self.hwnd,1,gui.NIF_ICON|gui.NIF_MESSAGE|gui.NIF_TIP,
                                         CLICK,self.icon,'PasteArk  ·  粘贴方舟'))
        return 0

    def notify(self,message):
        gui.Shell_NotifyIcon(gui.NIM_MODIFY,(self.hwnd,1,gui.NIF_INFO,CLICK,self.icon,
                                            'PasteArk',message,3500,'PasteArk',2))

    def unbind(self):
        for i in (1,2):
            user.UnregisterHotKey(self.hwnd,i)

    def bind(self,values):
        self.unbind()
        for i,key in enumerate(pair(values),1):
            mods,vk=chord(key)
            if not user.RegisterHotKey(self.hwnd,i,mods|0x4000,vk):
                self.unbind()
                return False
        return True

    def save(self,values):
        if not self.bind(values):
            return '快捷键已被占用，请换一个组合。'
        try:
            CONFIG.parent.mkdir(exist_ok=True,parents=True)
            tmp=CONFIG.with_suffix('.tmp')
            tmp.write_text(json.dumps(values),encoding='utf8')
            tmp.replace(CONFIG)
        except OSError:
            self.unbind()
            return '未能保存快捷键，请检查本地目录权限。'
        self.keys=values

    def edit(self):
        if self.busy or self.editing: return
        self.editing=True
        self.unbind()
        try:
            settings.show(self.keys,self.save,ICON)
        finally:
            self.editing=False
            if not self.bind(self.keys):
                self.notify('快捷键冲突，两个操作均已暂停。请重新设置。')

    def click(self,hwnd,msg,id,event):
        if self.busy or self.editing: return 0
        if event==con.WM_LBUTTONUP:
            self.edit()
        elif event==con.WM_RBUTTONUP:
            menu=gui.CreatePopupMenu()
            try:
                for i,label in enumerate(('快捷键设置…','退出 PasteArk'),1):
                    gui.AppendMenu(menu,con.MF_STRING,i,label)
                gui.SetForegroundWindow(hwnd)
                x,y=gui.GetCursorPos()
                choice=gui.TrackPopupMenu(menu,0x0100|con.TPM_RIGHTBUTTON,x,y,0,hwnd,None)
                gui.PostMessage(hwnd,con.WM_NULL,0,0)
                if choice==1: self.edit()
                if choice==2: gui.DestroyWindow(hwnd)
            finally:
                gui.DestroyMenu(menu)
        return 0

    def hotkey(self,hwnd,msg,id,flags):
        if self.busy or self.editing or id not in (1,2): return 0
        self.busy=True
        try:
            self.session.run(hwnd,id==1)
        except Stop as e:
            self.notify(str(e))
        except Exception:
            self.notify('未完成操作。请检查选区、输入框和剪贴板后重试。')
        finally:
            self.busy=False
        return 0

    def destroy(self,*args):
        self.unbind()
        gui.Shell_NotifyIcon(gui.NIM_DELETE,(self.hwnd,1))
        gui.DestroyIcon(self.icon)
        gui.PostQuitMessage(0)
        return 0

if __name__=='__main__':
    try: user.SetProcessDpiAwarenessContext(ct.c_void_p(-4))
    except AttributeError: user.SetProcessDPIAware()
    import win32event
    lock=win32event.CreateMutex(None,False,r'Local\PasteArk.Tray')
    if api.GetLastError()!=183:
        tray=Tray()
        gui.PumpMessages()

