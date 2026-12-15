import os
import sys
import ctypes as ct
import json
from pathlib import Path
import win32api as api
import win32gui as gui
import win32con as con
from actions import DEFAULT, ROOT, pair, chord
from windows import user, Session, Stop
import settings
import actions
import threading
import time
from actions import engine

CONFIG=Path(os.environ['LOCALAPPDATA'])/'PasteArk'/'keys.json'
ICON=ROOT/'ark.ico'
MODEL_CONFIG=CONFIG.with_name("model.txt")
LARGE="privacy-filter"
FINISHED=con.WM_USER+22
CLICK=con.WM_USER+21
REOPEN=gui.RegisterWindowMessage('TaskbarCreated')

class Tray:
    def __init__(self):
        self.session=Session()
        self.changing=False
        try:
            key=MODEL_CONFIG.read_text(encoding="utf8").strip()
            if key in engine.catalog(): actions.selected=key
        except OSError:
            pass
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
        wc.lpfnWndProc={CLICK:self.click,FINISHED:self.finish_model,0x0312:self.hotkey,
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

    last_notice=("",0)
    def notify(self,message):
        now=time.monotonic()
        if self.last_notice[0]==message and now-self.last_notice[1]<4: return
        self.last_notice=(message,now)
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

    def change_model(self,key,download=False,remove=False):
        if self.changing: return
        self.changing=True
        def load():
            ok=False
            try:
                if remove:
                    engine.remove(LARGE)
                else:
                    if download: engine.install(key)
                    engine.runtime.cache_clear()
                    engine.runtime(key)
                    CONFIG.parent.mkdir(parents=True,exist_ok=True)
                    temp=MODEL_CONFIG.with_suffix(".tmp")
                    temp.write_text(key,encoding="utf8")
                    temp.replace(MODEL_CONFIG)
                ok=True
            except Exception:
                pass
            gui.PostMessage(self.hwnd,FINISHED,0 if remove else (1 if key==engine.DEFAULT else 2),int(ok))
        threading.Thread(target=load,daemon=True).start()

    def finish_model(self,hwnd,msg,choice,ok):
        self.changing=False
        if ok and choice:
            actions.selected=engine.DEFAULT if choice==1 else LARGE
        if not ok:
            self.notify("模型操作失败。请检查网络、磁盘和内存后重试。")
        return 0

    def click(self,hwnd,msg,id,event):
        if self.busy or self.editing: return 0
        if event==con.WM_LBUTTONUP:
            self.edit()
        elif event==con.WM_RBUTTONUP:
            menu=gui.CreatePopupMenu()
            try:
                for i,label in enumerate(('快捷键设置…','退出 PasteArk'),1):
                    gui.AppendMenu(menu,con.MF_STRING,i,label)
                gui.AppendMenu(menu,con.MF_SEPARATOR,0,"")
                if self.changing:
                    gui.AppendMenu(menu,con.MF_GRAYED,3,"正在准备模型…")
                else:
                    installed=all((engine.directory(LARGE)/n).is_file() for n in engine.catalog()[LARGE]["files"])
                    for item,key,label in [(3,engine.DEFAULT,"AstrLink Guard · 默认"),
                        (4,LARGE,"OpenAI Privacy Filter" if installed else "下载并使用 Privacy Filter · 945 MB")]:
                        flags=con.MF_STRING | (con.MF_CHECKED if actions.selected==key else 0)
                        gui.AppendMenu(menu,flags,item,label)
                    if installed and actions.selected!=LARGE:
                        gui.AppendMenu(menu,con.MF_STRING,5,"删除 Privacy Filter 本地文件")
                gui.SetForegroundWindow(hwnd)
                x,y=gui.GetCursorPos()
                choice=gui.TrackPopupMenu(menu,0x0100|con.TPM_RIGHTBUTTON,x,y,0,hwnd,None)
                gui.PostMessage(hwnd,con.WM_NULL,0,0)
                if choice==1: self.edit()
                if choice==2: gui.DestroyWindow(hwnd)
                if choice==3: self.change_model(engine.DEFAULT)
                if choice==4: self.change_model(LARGE,download=not installed)
                if choice==5: self.change_model(LARGE,remove=True)
            finally:
                gui.DestroyMenu(menu)
        return 0

    completed=None
    def hotkey(self,hwnd,msg,id,flags):
        # WM_HOTKEY can queue while the synchronous model is busy.
        if self.completed is not None:
            elapsed=(user.GetMessageTime()-self.completed)&0xffffffff
            if elapsed>=0x80000000 or elapsed<250: return 0
        if self.busy or self.editing or id not in (1,2): return 0
        if self.changing:
            self.notify("正在准备模型，请稍后重试。")
            return 0
        self.busy=True
        try:
            self.session.run(hwnd,id==1)
        except (Stop,ValueError) as e:
            self.notify(str(e))
        except Exception:
            self.notify('未完成操作。请检查选区、输入框和剪贴板后重试。')
        finally:
            self.completed=ct.windll.kernel32.GetTickCount()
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
    if sys.argv[1:]==["--self-test"]:
        from comtypes.client import GetModule, CreateObject
        from tkinter import Tk
        lib=GetModule("UIAutomationCore.dll")
        automation=CreateObject(lib.CUIAutomation,interface=lib.IUIAutomation)
        root=Tk()
        root.withdraw()
        root.iconbitmap(str(ICON))
        root.destroy()
        sample="Please contact Jane Smith at 123 Main Street, Boston, MA. 电话 13812345678"
        result=engine.process(sample,lang="zh",mode="anon")
        if "13812345678" in result["clean"] or "Jane Smith" in result["clean"] or not any(h["src"]=="guard" for h in result["hits"]):
            sys.exit(2)
        if engine.invoke(op="restore",text=result["clean"],aliases=result["aliases"])["text"]!=sample:
            sys.exit(3)
        if actions.redact("电话 138\u00a01234\u00a05678") != "电话 [电话1]":
            sys.exit(4)
        tray=Tray()
        import windows as win
        menu=gui.CreatePopupMenu()
        gui.AppendMenu(menu,con.MF_SEPARATOR,0,"")
        gui.DestroyMenu(menu)
        h=gui.CreateWindow("Edit","",con.WS_CHILD|con.ES_MULTILINE,0,0,300,100,tray.hwnd,0,tray.inst,None)
        gui.SetWindowText(h,"😀电话 13812345678")
        gui.SendMessage(h,0xB1,2,16)
        if win.native_selection(h,"edit")[-1]!="电话 13812345678": sys.exit(5)
        win.insert("第一行\r第二行",lambda:True,h)
        if gui.GetWindowText(h)!="😀第一行\r\n第二行": sys.exit(6)
        if win.edit_kind("WindowsForms10.RichEdit20W.app.0")!="rich": sys.exit(7)
        password=gui.CreateWindow("Edit","",con.WS_CHILD|con.ES_PASSWORD,0,0,100,30,tray.hwnd,0,tray.inst,None)
        try: win.safe_edit(password)
        except Stop: pass
        else: sys.exit(8)
        gui.DestroyWindow(tray.hwnd)
        sys.exit(0)
    import win32event
    lock=win32event.CreateMutex(None,False,r'Local\PasteArk.Tray')
    if api.GetLastError()!=183:
        tray=Tray()
        gui.PumpMessages()

