"""Frozen entry with persistent failure diagnostics instead of an unhandled popup."""
import sys,json,traceback,os
from pathlib import Path

def run():
    try:
        import native_gui
        native_gui.main()
    except Exception:
        detail=traceback.format_exc()
        if '--diagnose' in sys.argv:
            out=Path(sys.argv[sys.argv.index('--diagnose')+1]);out.write_text(json.dumps({'passed':False,'error':detail},indent=2),encoding='utf-8')
        else:
            directory=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'SPCConverter NEW Demo';directory.mkdir(parents=True,exist_ok=True)
            (directory/'startup-error.log').write_text(detail,encoding='utf-8')
            try:
                from tkinter import messagebox
                messagebox.showerror('SPCConverter NEW 启动未完成','诊断已保留在：\n'+str(directory/'startup-error.log'))
            except Exception:pass
        sys.exit(1)

if __name__=='__main__':run()
