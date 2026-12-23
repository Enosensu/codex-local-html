"""Run on Windows with Python 3.12+ from the repository root."""
from datetime import datetime, timezone
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'plugins/local-html/skills/local-html/scripts'))
import bridge as b


def line(p):
    now = datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    return (now + ' error [link-opening] Failed to open link conversationId=undefined '
            'errorMessage="Failed to open URL" errorName=Error initiator=open_in_browser_bridge '
            'url=' + p.as_uri() + '\n').encode()


class TestBridge(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.folder = root / '项目 1'
        self.folder.mkdir()
        self.p = self.folder / '01-样例.html'
        self.p.touch()
        self.enterContext(patch.multiple(b, CONFIG=root/'folders.json', LOG=root/'log', ROOTS=[]))
        b.set_folder(str(self.folder), True)

    def test_paths(self):
        self.assertEqual(b.resolve(self.p.as_uri()), self.p)
        for value in ['file://server/share/a.html', self.p.as_uri() + '?a', str(self.p.with_suffix('.exe')),
                      self.p.as_uri().replace('01-', '%2E%2E/01-'), self.folder.anchor]:
            with self.assertRaises(ValueError):
                b.resolve(value)
        with self.assertRaises(ValueError):
            b.set_folder(self.folder.anchor, True)
        b.set_folder(str(self.folder), False)
        with self.assertRaises(ValueError):
            b.resolve(str(self.p))

    def test_auto_waits_for_log_then_ends_with_process(self):
        stop = b.event(None, True, False, None)
        child = b.event(None, True, False, None)
        self.addCleanup(b.close, stop)
        with patch.object(b, 'current', side_effect=[None, (child, 'test')]) as find:
            timer = threading.Timer(.8, b.signal, args=(child,))
            timer.start()
            try:
                b.watch(stop, auto=True)
            finally:
                timer.join()
            self.assertEqual(find.call_count, 2)

    def test_auto_timeout(self):
        stop = b.event(None, True, False, None)
        self.addCleanup(b.close, stop)
        with patch.object(b, 'current', return_value=None), patch.object(
                b.time, 'monotonic', side_effect=[0, 91]):
            with self.assertRaises(SystemExit):
                b.watch(stop, auto=True)

    def test_relaunch(self):
        directory = b.LOG/'2026/01/01'
        directory.mkdir(parents=True)
        first = directory/'codex-desktop-a-1-t0-test.log'
        second = directory/'codex-desktop-b-2-t0-test.log'
        first.write_bytes(line(self.p))
        time.sleep(.05)
        handles = [b.event(None, True, False, None) for _ in range(3)]
        old, new, stop = handles
        self.enterContext(patch.object(b, 'current', side_effect=[
            (old, 'codex-desktop-a-1'), None, (new, 'codex-desktop-b-2')]))
        opened = self.enterContext(patch.object(os, 'startfile'))
        t = threading.Thread(target=b.watch, args=(stop, True), daemon=True)
        t.start()
        try:
            time.sleep(1)
            opened.assert_not_called()
            b.signal(old)
            time.sleep(.2)
            record = line(self.p)
            second.write_bytes(record + record + record[:-1])
            for _ in range(65):
                if opened.called:
                    break
                time.sleep(.1)
            opened.assert_called_once_with(str(self.p))
            with second.open('ab') as stream:
                stream.write(b'\n')
            time.sleep(1)
            opened.assert_called_once_with(str(self.p))
        finally:
            b.signal(stop)
            t.join(4)
            b.close(stop)
        self.assertFalse(t.is_alive())


if __name__ == '__main__':
    unittest.main()
