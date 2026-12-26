"""Local HTML fallback for Windows Codex. Python 3.12+, standard library only."""
import ctypes as c
from ctypes import wintypes as w
from datetime import datetime, timezone
import json
import os, re, sys, time, subprocess
from pathlib import Path
from typing import NamedTuple
from urllib.parse import quote, unquote, urlsplit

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


CONFIG = Path(os.environ['LOCALAPPDATA'])/'CodexLocalHtml'/'folders.json'
drive_type = api('GetDriveTypeW', w.UINT, w.LPCWSTR)


def validate_folder(raw):
    folder = Path(raw)
    if (not re.match(r'^[a-zA-Z]:[\\/]', raw) or ':' in raw[2:]
            or '..' in folder.parts or folder == Path(folder.anchor)
            or drive_type(folder.anchor) != 3):
        raise ValueError('expected a folder on a fixed local drive')
    if any(x.is_symlink() or x.is_junction() for x in [*reversed(folder.parents), folder]):
        raise ValueError('redirected directory')
    if not folder.is_dir():
        raise ValueError('missing directory')
    return folder.resolve(strict=True)


def configured():
    try:
        data = json.loads(CONFIG.read_text(encoding='utf-8-sig'))
    except FileNotFoundError:
        return []
    if not isinstance(data, list) or not all(isinstance(x, str) for x in data):
        raise ValueError('invalid folder list')
    return data


def extra_roots():
    try:
        for raw in configured():
            try:
                yield validate_folder(raw)
            except (OSError, RuntimeError, ValueError):
                continue
    except (ValueError, OSError):
        return


def set_folder(raw, add):
    entries = configured()
    if add:
        folder = validate_folder(raw)
        if folder not in map(Path, entries):
            entries.append(str(folder))
    else:
        entries = [x for x in entries if Path(x) != Path(raw)]
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG.with_suffix('.tmp')
    tmp.write_text(json.dumps(entries, indent=2), encoding='utf-8')
    tmp.replace(CONFIG)
    print('Folder list updated')


class Target(NamedTuple):
    path: Path
    suffix: str = ''


def resolve(raw):
    if any(ord(x) < 32 or ord(x) == 127 for x in raw):
        raise ValueError('control character in address')
    suffix = ''
    roots = [*ROOTS, *extra_roots()]
    if raw.lower().startswith('file:'):
        if not re.match(r'^file:///[a-zA-Z]:/',raw,re.I):
            raise ValueError('local drive URLs only')
        u=urlsplit(raw)
        # Decode only the local path. Keep escaped delimiters, '+' and repeated keys.
        safe = "/?:@!$&'()*+,;=%-._~"
        if '?' in raw.partition('#')[0]:
            suffix = '?' + quote(u.query, safe=safe)
        if '#' in raw:
            suffix += '#' + quote(u.fragment, safe=safe + '#')
        raw=unquote(u.path[1:],errors='strict')
    if not re.match(r'^[a-zA-Z]:[\\/]',raw) or ':' in raw[2:] or any(ord(x)<32 for x in raw):
        raise ValueError('invalid path')
    p=Path(raw)
    if drive_type(p.anchor) != 3 or '..' in p.parts or p.suffix.lower() not in ('.htm','.html') or not any(p.is_relative_to(r) for r in roots):
        raise ValueError('outside allowed HTML folders')
    if any(x.is_symlink() or x.is_junction() for x in [*reversed(p.parents),p]):
        raise ValueError('redirected path')
    p=p.resolve(strict=True)
    if not p.is_file() or not any(p.is_relative_to(r) for r in roots):
        raise ValueError('invalid file')
    return Target(p, suffix)


def browser_exe(ext):
    # ASSOCSTR_EXECUTABLE returns the executable, never a command template.
    query = c.WinDLL('shlwapi').AssocQueryStringW
    query.argtypes = [w.DWORD, w.DWORD, w.LPCWSTR, w.LPCWSTR, w.LPWSTR, c.POINTER(w.DWORD)]
    query.restype = c.c_long
    buffer = c.create_unicode_buffer(32768)
    size = w.DWORD(len(buffer))
    if query(0, 2, ext, 'open', buffer, c.byref(size)) != 0:
        raise OSError('Cannot determine the HTML browser')
    exe = Path(buffer.value)
    supported = {'chrome.exe', 'msedge.exe', 'firefox.exe', 'brave.exe',
                 'vivaldi.exe', 'opera.exe', 'chromium.exe'}
    if (not exe.is_absolute() or exe.name.lower() not in supported
            or drive_type(exe.anchor) != 3 or not exe.is_file()):
        raise OSError('Unsupported default HTML handler for URL navigation')
    return exe


def open_target(target):
    if not target.suffix:
        os.startfile(str(target.path))
        return
    # Pass a single canonical file URL, never a shell command or a path with '?'.
    uri = target.path.as_uri() + target.suffix
    exe = browser_exe(target.path.suffix.lower())
    if len(subprocess.list2cmdline([str(exe), uri])) > 32000:
        raise OSError('File URL is too long')
    subprocess.Popen([str(exe), uri], shell=False, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def failed(line):
    m=FAIL.fullmatch(line)
    if m:
        try:
            return resolve(m[1].decode())
        except (ValueError,OSError,RuntimeError):
            pass

def logs():
    files = []
    for f in LOG.glob('*/*/*/codex-desktop-*-t0-*.log'):
        try:
            files.append((f.stat().st_mtime, f))
        except OSError:
            continue
    return [f for _, f in sorted(files, reverse=True)]


image_path = api('QueryFullProcessImageNameW', w.BOOL, w.HANDLE, w.DWORD, w.LPWSTR, c.POINTER(w.DWORD))


def desktop(handle):
    buf = c.create_unicode_buffer(32768)
    size = w.DWORD(len(buf))
    return (image_path(handle, 0, buf, c.byref(size))
            and re.search(r'\\OpenAI\.Codex_[^\\]+__2p2nqsd0c76g0\\app\\(?:ChatGPT|Codex)\.exe$',
                          buf.value, re.I))


def current():
    for f in logs():
        match = re.search(r'-(\d+)-t0-', f.name)
        if not match:
            continue
        pid = int(match[1])
        handle = process(0x101000, False, pid)
        if not handle:
            continue
        try:
            if wait(handle, 0) == 258 and desktop(handle):
                with f.open('rb') as s:
                    if b'Launching app ' in s.read(524288):
                        return handle, f.name.split('-t0-')[0]
        except OSError:
            pass
        close(handle)
    return None


def tail(f, offset, launch, since):
    with f.open('rb') as stream:
        size = stream.seek(0, 2)
        if size == offset:
            return offset
        stream.seek(offset if offset < size else 0)
        while True:
            start = stream.tell()
            line = stream.readline()
            if not line.endswith(b'\n'):
                return start
            if line[:24] < since:
                continue
            page = failed(line)
            if page:
                launch(page)


def watch(stop, follow=False, auto=False):
    deadline = time.monotonic() + 90
    # Filter by the original start time even when a new log appears after relaunch.
    since = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3].encode() + b'Z'
    seen = {}
    offsets = {}

    def launch(p):
        now = time.monotonic()
        if now - seen.get(p, -10) > 3:
            try:
                open_target(p)
                # Expire old entries on the next launch.
                for key in list(seen):
                    if now - seen[key] > 3:
                        del seen[key]
                seen[p] = now
            except OSError:
                pass

    while wait(stop, 0) == 258:
        active = current()
        if not active:
            if auto and time.monotonic() < deadline:
                wait(stop, 500)
                continue
            if not follow:
                raise SystemExit('No active Codex desktop log')
            wait(stop, 3000)
            continue
        handle, prefix = active
        try:
            while wait(stop, 700) == 258 and wait(handle, 0) == 258:
                for f in LOG.glob('*/*/*/' + prefix + '-t0-*.log'):
                    try:
                        offsets[f] = tail(f, offsets.get(f, 0), launch, since)
                    except OSError:
                        continue
        finally:
            close(handle)
        if not follow:
            return


def main(cmd):
    if cmd in ('auto-on', 'auto-off', 'auto-status'):
        action = {'auto-on':'enable', 'auto-off':'disable', 'auto-status':'status'}[cmd]
        shell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
        script = Path(__file__).with_name('autostart.ps1')
        subprocess.run([str(shell), '-NoProfile', '-NonInteractive', '-File', str(script),
                        '-Action', action, '-Python', sys.executable], check=True)
        return
    if cmd in ('allow-dir', 'remove-dir'):
        return set_folder(sys.argv[2], cmd == 'allow-dir')
    if cmd == 'folders':
        for folder in [*ROOTS, *extra_roots()]:
            print(folder)
        return
    if cmd=='open':
        open_target(resolve(sys.argv[2]))
        return
    if cmd=='retry':
        for f in logs()[:10]:
            with f.open('rb') as s:
                s.seek(max(0,f.stat().st_size-4000000))
                for line in reversed(s.readlines()):
                    page=failed(line)
                    if page:
                        open_target(page)
                        print(page.path.name)
                        return
        raise SystemExit('No eligible failed page')
    if cmd in ('start', 'follow'):
        mode = 'watch-follow' if cmd == 'follow' else 'watch'
        child=subprocess.Popen([sys.executable,'-I',__file__,mode],creationflags=subprocess.CREATE_NO_WINDOW,
            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        time.sleep(1)
        if child.poll() not in (None,0): raise SystemExit('start failed')
        return main('status')
    if cmd not in ('watch','watch-auto','watch-follow','status','stop'): raise SystemExit('auto-on | auto-off | auto-status | open PATH | retry | start | follow | stop | status | folders | allow-dir DIR | remove-dir DIR')
    h=event(None,True,False,r'Local\CodexLocalHtmlStopV1')
    exists=c.get_last_error()==183
    if not h: raise c.WinError(c.get_last_error())
    try:
        if cmd in ('watch','watch-auto','watch-follow') and not exists:
            watch(h, cmd == 'watch-follow', cmd == 'watch-auto')
        elif cmd=='stop' and exists:
            if not signal(h): raise c.WinError()
            print('stop requested')
        elif exists:
            active = current()
            if active:
                close(active[0])
                print('running; detected', active[1])
            else:
                print('running; waiting for Codex')
        else:
            print('stopped')
    finally: close(h)

if __name__=='__main__':
    main(sys.argv[1] if len(sys.argv)>1 else 'status')
