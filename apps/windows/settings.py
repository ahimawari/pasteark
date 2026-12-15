import tkinter as tk
import winreg
from actions import DEFAULT, pair

def dark():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as k:
            return not winreg.QueryValueEx(k,'AppsUseLightTheme')[0]
    except OSError:
        return False

def show(keys,save,icon):
    root=tk.Tk()
    root.title('PasteArk  ·  快捷键')
    root.iconbitmap(str(icon))
    root.resizable(False,False)
    night=dark()
    bg,card,fg,muted,line,accent,ink,warn=(
        ('#141b19','#202b27','#effbf4','#aec2b9','#394941','#85e4b5','#10291b','#ffad91')
        if night else
        ('#f4f7f5','#ffffff','#14241d','#52675d','#d7e2dc','#146941','#ffffff','#aa4025'))
    root.configure(bg=bg)
    font='Microsoft YaHei UI'
    def label(parent,text,size=10,color=None,bold=False):
        return tk.Label(parent,text=text,fg=color or fg,bg=parent['bg'],
                        font=(font,size,'bold' if bold else 'normal'),anchor='w')
    def button(parent,text,fn,primary=False):
        return tk.Button(parent,text=text,command=fn,relief='flat',bd=0,cursor='hand2',
                         font=(font,10,'bold'),padx=15,pady=7,highlightthickness=1,
                         bg=accent if primary else card,fg=ink if primary else fg,
                         activebackground=line,activeforeground=fg)
    main=tk.Frame(root,bg=bg,padx=26,pady=22)
    main.pack(fill='both')
    head=tk.Frame(main,bg=bg)
    head.pack(fill='x')
    label(head,'PasteArk   /   粘贴方舟',10,accent,True).pack(side='left')
    label(head,'●  本机处理',9,accent).pack(side='right')
    label(main,'快捷键',19,bold=True).pack(anchor='w',pady=(16,3))
    label(main,'点击右侧组合键重新录入。普通 Ctrl + C / V 始终保留。',10,muted).pack(anchor='w',pady=(0,16))
    pending=list(keys)
    buttons=[]
    msg=tk.StringVar(value='使用本地规则，分享前请检查结果。')
    capture=[None]
    def paint():
        for i,b in enumerate(buttons):
            b.configure(text='按下组合键…' if capture[0]==i else pending[i].replace('+','  +  '),
                        bg=accent if capture[0]==i else bg,fg=ink if capture[0]==i else fg)
    def record(i):
        notice.configure(fg=muted)
        capture[0]=i
        msg.set('按两个修饰键和一个字母或数字，Esc 取消录入。')
        paint()
    for i,(name,detail) in enumerate([('脱敏复制','选区脱敏后写入剪贴板'),('脱敏粘贴','插入脱敏文本，保留剪贴板')]):
        row=tk.Frame(main,bg=card,padx=15,pady=13,highlightbackground=line,highlightthickness=1)
        row.pack(fill='x',pady=3)
        info=tk.Frame(row,bg=card)
        info.pack(side='left',padx=(0,24))
        label(info,name,11,bold=True).pack(anchor='w')
        label(info,detail,9,muted).pack(anchor='w')
        b=button(row,'',lambda i=i:record(i))
        b.configure(width=19,font=('Segoe UI',10,'bold'))
        b.pack(side='right')
        buttons.append(b)
    notice=label(main,'',9,muted)
    notice.configure(textvariable=msg)
    notice.pack(fill='x',pady=12)
    def key(e):
        if e.keysym=='Escape':
            if capture[0] is None: root.destroy()
            else:
                capture[0]=None
                notice.configure(fg=muted)
                msg.set('已取消录入')
                paint()
            return 'break'
        if capture[0] is None: return
        if not (65<=e.keycode<=90 or 48<=e.keycode<=57): return 'break'
        import win32api
        mods=[s for k,s in [(17,'Ctrl'),(16,'Shift'),(18,'Alt')] if win32api.GetKeyState(k)<0]
        trial=pending.copy()
        trial[capture[0]]='+'.join(mods+[chr(e.keycode)])
        try:
            pair(trial)
        except ValueError as ex:
            notice.configure(fg=warn)
            msg.set(str(ex))
            return 'break'
        pending[:]=trial
        capture[0]=None
        notice.configure(fg=muted)
        msg.set('保存后生效')
        paint()
        return 'break'
    def reset():
        notice.configure(fg=muted)
        pending[:]=DEFAULT
        capture[0]=None
        msg.set('保存后恢复默认快捷键')
        paint()
    def commit():
        if capture[0] is not None: return
        problem=save(tuple(pending))
        if problem:
            notice.configure(fg=warn)
            msg.set(problem)
        else: root.destroy()
    footer=tk.Frame(main,bg=bg)
    footer.pack(fill='x')
    button(footer,'恢复默认',reset).pack(side='left')
    button(footer,'保存更改',commit,True).pack(side='right')
    button(footer,'取消',root.destroy).pack(side='right',padx=8)
    root.bind('<KeyPress>',key)
    paint()
    root.update_idletasks()
    root.geometry('+%d+%d'%((root.winfo_screenwidth()-root.winfo_width())//2,
                            (root.winfo_screenheight()-root.winfo_height())//2))
    root.lift()
    root.mainloop()

