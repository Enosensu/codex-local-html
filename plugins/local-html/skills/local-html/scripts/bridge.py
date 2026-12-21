"""Local HTML fallback for Windows Codex. Python 3.12+, standard library only."""
import ctypes as c
from ctypes import wintypes as w
import os, re, sys, time, subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOTS = [Path.home()/'.codex/visualizations', Path.home()/'Documents/Codex']
LOG = Path(os.environ['LOCALAPPDATA'])/'Packages/OpenAI.Codex_2p2nqsd0c76g0/LocalCache/Local/Codex/Logs'
FAIL = re.compile(rb'^\d{4}-\d\d-\d\dT\S+ error \[link-opening\] Failed to open link .*? errorMessage="Failed to open URL" .*? initiator=open_in_browser_bridge url=(file:///\S+)\s*$')
K = c.WinDLL('kernel32',use_last_error=True)
def api(name, result, *args):
    f=getattr(K,name)
    f.restype=result
    f.argtypes=args
    return f
event=api('CreateEventW',w.HANDLE,c.c_void_p,w.BOOL,w.BOOL,w.LPCWSTR)
signal=api('SetEvent',w.BOOL,w.HANDLE)
process=api('OpenProcess',w.HANDLE,w.DWORD,w.BOOL,w.DWORD)
wait=api('WaitForSingleObject',w.DWORD,w.HANDLE,w.DWORD)
close=api('CloseHandle',w.BOOL,w.HANDLE)

def resolve(raw):
    if raw.lower().startswith('file:'):
        if not re.match(r'^file:///[a-zA-Z]:/',raw,re.I):
            raise ValueError('local drive URLs only')
        u=urlsplit(raw)
        if u.query or u.fragment:
            raise ValueError('query or fragment unsupported')
        raw=unquote(u.path[1:],errors='strict')
    if not re.match(r'^[a-zA-Z]:[\\/]',raw) or ':' in raw[2:] or any(ord(x)<32 for x in raw):
        raise ValueError('invalid path')
    p=Path(raw)
    if '..' in p.parts or p.suffix.lower() not in ('.htm','.html') or not any(p.is_relative_to(r) for r in ROOTS):
        raise ValueError('outside allowed HTML folders')
    if any(x.is_symlink() or x.is_junction() for x in [*reversed(p.parents),p]):
        raise ValueError('redirected path')
    p=p.resolve(strict=True)
    if not p.is_file() or not any(p.is_relative_to(r) for r in ROOTS):
        raise ValueError('invalid file')
    return p

def failed(line):
    m=FAIL.fullmatch(line)
    if m:
        try:
            return resolve(m[1].decode())
        except (ValueError,OSError,RuntimeError):
            pass

def logs():
    return sorted(LOG.glob('*/*/*/codex-desktop-*-t0-*.log'),reverse=True,key=lambda p:p.stat().st_mtime)

def current():
    for f in logs()[:12]:
        with f.open('rb') as s:
            if b'Launching app ' not in s.read(524288): continue
        pid=int(re.search(r'-(\d+)-t0-',f.name)[1])
        h=process(0x100000,False,pid)
        if h and wait(h,0)==258:
            return h,f.name.split('-t0-')[0]
        if h: close(h)
    raise SystemExit('No active Codex desktop log')

def tail(f,offset,launch):
    with f.open('rb') as stream:
        stream.seek(offset if offset<=f.stat().st_size else 0)
        while True:
            start=stream.tell()
            line=stream.readline()
            if not line.endswith(b'\n'): return start
            page=failed(line)
            if page: launch(page)

def watch(stop):
    handle,prefix=current()
    seen={}
    def launch(p):
        now=time.monotonic()
        if now-seen.get(p,-10)>3:
            seen[p]=now
            try: os.startfile(str(p))
            except OSError: pass
    def files():
        return LOG.glob('*/*/*/'+prefix+'-t0-*.log')
    offsets={f:f.stat().st_size for f in files()}
    if not offsets: raise SystemExit('Missing log')
    while wait(stop,700)==258 and wait(handle,0)==258:
        for f in files():
            try:
                if f.stat().st_size!=offsets.get(f,0):
                    offsets[f]=tail(f,offsets.get(f,0),launch)
            except OSError: pass

def main(cmd):
    if cmd=='open':
        os.startfile(str(resolve(sys.argv[2])))
        return
    if cmd=='retry':
        for f in logs()[:10]:
            with f.open('rb') as s:
                s.seek(max(0,f.stat().st_size-4000000))
                for line in reversed(s.readlines()):
                    page=failed(line)
                    if page:
                        os.startfile(str(page))
                        print(page.name)
                        return
        raise SystemExit('No eligible failed page')
    if cmd=='start':
        child=subprocess.Popen([sys.executable,'-I',__file__,'watch'],creationflags=subprocess.CREATE_NO_WINDOW,
            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        time.sleep(1)
        if child.poll() not in (None,0): raise SystemExit('start failed')
        return main('status')
    if cmd not in ('watch','status','stop'): raise SystemExit('open PATH | retry | start | stop | status')
    h=event(None,True,False,r'Local\CodexLocalHtmlStopV1')
    exists=c.get_last_error()==183
    if not h: raise c.WinError(c.get_last_error())
    try:
        if cmd=='watch' and not exists: watch(h)
        elif cmd=='stop' and exists:
            if not signal(h): raise c.WinError()
            print('stop requested')
        else: print('running' if exists else 'stopped')
    finally: close(h)

if __name__=='__main__':
    main(sys.argv[1] if len(sys.argv)>1 else 'status')
