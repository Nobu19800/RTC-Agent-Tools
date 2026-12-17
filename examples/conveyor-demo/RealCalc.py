"""Load the upstream OOoCalcControl against a dedicated headless Calc document."""
from contextlib import contextmanager
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import uuid


@contextmanager
def real_calc(manager, *, interactive=False):
    import uno

    source = Path(os.environ['CONVEYOR_OOORTCS']).resolve(strict=True)
    sys.path[:0] = [str(source), str(source / 'OOoRTC')]
    import OOoCalcRTC

    with tempfile.TemporaryDirectory(prefix='conveyor-calc-') as directory:
        pipe = 'conveyor_' + uuid.uuid4().hex
        profile = Path(directory, 'profile').as_uri()
        office = subprocess.Popen([
            'soffice', *([] if interactive else ['--headless']), '--norestore', '-env:UserInstallation='+profile,
            '--accept=pipe,name='+pipe+';urp;StarOffice.ServiceManager',
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        if 'CONVEYOR_CALC_PID_FILE' in os.environ:
            Path(os.environ['CONVEYOR_CALC_PID_FILE']).write_text(str(office.pid), encoding='ascii')
        doc = None
        component = None
        try:
            local = uno.getComponentContext()
            resolver = local.ServiceManager.createInstanceWithContext(
                'com.sun.star.bridge.UnoUrlResolver', local)
            deadline = time.monotonic() + 12
            while True:
                try:
                    context = resolver.resolve(f'uno:pipe,name={pipe};urp;StarOffice.ComponentContext')
                    break
                except Exception:
                    if office.poll() is not None or time.monotonic() >= deadline:
                        raise RuntimeError('headless Calc connection failed') from None
                    time.sleep(0.1)
            desktop = context.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop', context)
            doc = desktop.loadComponentFromURL('private:factory/scalc', '_blank', 0, ())
            sheets = doc.Sheets
            sheets.getByIndex(0).Name = '指示'
            sheets.insertNewByName('実績', 1)
            work_id = '' if interactive else 'work-1'
            for cell, value in (('A2',work_id),('B2','pink-block'),('C2','1'),('D2','未処理')):
                sheets.getByName('指示').getCellRangeByName(cell).String = value

            # Provide the document context normally injected by the LibreOffice macro loader.
            OOoCalcRTC.XSCRIPTCONTEXT = SimpleNamespace(
                getDesktop=lambda: desktop, getDocument=lambda: doc)
            OOoCalcRTC.OOoCalcControlInit(manager)
            component = manager.createComponent('OOoCalcControl')
            if component is None or not hasattr(component, 'calc'):
                raise RuntimeError('OOoCalcControl creation failed')
            port = next(p for p in component.get_ports() if p.get_port_profile().name.endswith('.SpreadSheet'))
            component._SpreadSheetPort.activateInterfaces()
            yield port, doc, office
        finally:
            try:
                if component is not None:
                    component._SpreadSheetPort.deactivateInterfaces()
                    component.exit()
                if doc is not None and office.poll() is None:
                    doc.close(True)
            finally:
                # The soffice launcher and soffice.bin can exit independently.
                # Signal the private session's process group to close both.
                try:
                    os.killpg(office.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    office.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(office.pid, signal.SIGKILL)
                    office.wait()
