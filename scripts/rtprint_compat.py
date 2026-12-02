"""Run installed rtshell rtprint on Python 3.12+, using importlib for IDL modules."""
import importlib
import inspect
import sys
from types import ModuleType


def main():
    if sys.version_info >= (3, 12):
        sys.modules["imp"] = ModuleType("imp")
        try:
            from rtshell import modmgr
        finally:
            del sys.modules["imp"]

        def load_module(module):
            module._mod = importlib.import_module(module.name)

        modmgr.Module._load_mod = load_module
    if not hasattr(inspect, "getargspec"):
        from rtshell import gen_comp

        def getargspec(function):
            spec = inspect.getfullargspec(function)
            return spec.args, spec.varargs, spec.varkw, spec.defaults

        gen_comp.inspect = ModuleType("rtshell_inspect")
        gen_comp.inspect.getargspec = getargspec
    from rtshell import rtprint
    return rtprint.main()


if __name__ == "__main__":
    raise SystemExit(main())
