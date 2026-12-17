"""Export the Canon N10-W02 IMAGE variable as an OpenRTM service provider."""
import os
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

import ConveyorDemo
import ConveyorDemo__POA
import OpenRTM_aist as rtm

INTERFACE = 'ConveyorDemo::InspectionCapture'
TRANSPORT = 'orin2'
MAX_IMAGE_BYTES = 32 * 1024 * 1024


class CameraSession:
    """Keep CAO connection, reads and release on the same COM thread."""

    def __init__(self, option):
        self._option = option
        self._lock = Lock()
        self._worker = ThreadPoolExecutor(max_workers=1)
        self._workspace = self._controller = self._image = self._engine = None
        self._name = 'OpenRTM_' + uuid.uuid4().hex
        self._com = None
        self._connected = False
        self._registered = False

    def open(self):
        if sys.platform != 'win32':
            raise RuntimeError('CAO requires Windows')
        import pythoncom
        from win32com.client import DispatchEx

        self._worker.submit(self._open, pythoncom, DispatchEx).result()

    def _open(self, com, dispatch):
        com.CoInitializeEx(com.COINIT_MULTITHREADED)
        self._com = com
        self._engine = dispatch('CAO.CaoEngine', clsctx=com.CLSCTX_LOCAL_SERVER)
        self._workspace = self._engine.Workspaces.Item(0)
        self._controller = self._workspace.AddController(
            self._name, 'CaoProv.Canon.N10-W02', '', self._option)
        self._registered = True
        self._image = self._controller.AddVariable('IMAGE', '')
        self._connected = True

    def image(self):
        with self._lock:
            if not self._connected:
                raise RuntimeError('camera session is closed')
            return self._worker.submit(lambda: image_bytes(self._image.Value)).result()

    def close(self):
        with self._lock:
            worker, self._worker = self._worker, None
            self._connected = False
            if worker is not None:
                try:
                    worker.submit(self._close).result()
                finally:
                    worker.shutdown()

    def _close(self):
        self._image = self._controller = None
        try:
            if self._registered:
                self._workspace.Controllers.Remove(self._name)
        finally:
            self._registered = False
            self._workspace = self._engine = None
            if self._com is not None:
                self._com.CoUninitialize()
                self._com = None


def image_bytes(value):
    """Copy a byte buffer returned by IMAGE, without interpreting its encoding."""
    view = memoryview(value)
    if view.itemsize != 1 or not 0 < view.nbytes <= MAX_IMAGE_BYTES:
        raise ValueError('IMAGE has an invalid size or element type')
    return view.tobytes()


class CaptureServant(ConveyorDemo__POA.InspectionCapture):
    def __init__(self, read_image):
        self._read_image = read_image

    def capture(self, work_id):
        if not work_id.strip():
            raise ConveyorDemo.CaptureError('work_id is required')
        try:
            return self._read_image()
        except Exception:
            # COM exceptions may contain the connection option and credentials.
            raise ConveyorDemo.CaptureError('N10-W02 IMAGE read failed') from None


class N10ImageProvider(rtm.ServiceProviderBase):
    def __init__(self):
        super().__init__()
        self._session = None

    def init(self, properties):
        self.shutdown()
        backend = properties.getProperty('service.orin.backend')
        try:
            if backend == 'mock':
                image = bytes.fromhex(properties.getProperty('service.orin.mock_image_hex'))
                payload = image_bytes(image)
                self.activateServant(CaptureServant(lambda: payload))
            elif backend == 'cao':
                option = os.environ.get('N10_W02_CAO_OPTION', '')
                if not option.strip():
                    return False
                self._session = CameraSession(option)
                self._session.open()
                self.activateServant(CaptureServant(self._session.image))
            else:
                return False
        except Exception:
            self.shutdown()
            return False
        return True

    def shutdown(self):
        try:
            super().shutdown()
        finally:
            session, self._session = self._session, None
            if session is not None:
                try:
                    session.close()
                except Exception:
                    pass


def N10ImageServiceTransportInit(manager=None):
    rtm.ServiceProviderFactory.instance().addFactory(
        f'{TRANSPORT}:{INTERFACE}', N10ImageProvider)
