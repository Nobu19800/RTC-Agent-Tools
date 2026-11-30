"""Make the generated CMake IDL rules usable from Unicode Windows paths."""

import argparse
from pathlib import Path
import shutil


COMPILER_COMMAND = 'COMMAND ${OPENRTM_IDLC} ${OPENRTM_IDLFLAGS} ${_idl_file}'
WINDOWS_HELPER = Path(__file__).with_name('omniidl_windows.py')


def configure_generated_idl(folder):
    for cmake in (folder / 'idl/CMakeLists.txt', folder / 'test/idl/CMakeLists.txt'):
        if not cmake.is_file():
            continue
        text = cmake.read_text(encoding='utf-8')
        if COMPILER_COMMAND not in text and WINDOWS_HELPER.name not in text:
            continue
        if WINDOWS_HELPER.name not in text:
            custom_command = '    add_custom_command(OUTPUT'
            if custom_command not in text:
                raise ValueError(f'Unsupported generated IDL rule: {cmake}')
            text = text.replace(custom_command, '''    set(_idl_command ${OPENRTM_IDLC} ${OPENRTM_IDLFLAGS} "${_idl_file}")
    if(WIN32)
        set(_idl_command ${_python_command} "${CMAKE_CURRENT_LIST_DIR}/omniidl_windows.py"
            "${_idl_file}" ${OPENRTM_IDLC} ${OPENRTM_IDLFLAGS})
    endif()

''' + custom_command, 1)
            text = text.replace(COMPILER_COMMAND, 'COMMAND ${_idl_command}')
            text = text.replace('WORKING_DIRECTORY ${CURRENT_BINARY_DIR}',
                                'WORKING_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}"')
            cmake.write_text(text, encoding='utf-8')
        shutil.copy2(WINDOWS_HELPER, cmake.parent / WINDOWS_HELPER.name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('generated_rtc', type=Path)
    args = parser.parse_args()
    if not (args.generated_rtc / 'CMakeLists.txt').is_file():
        parser.error('Pass the root of a generated CMake RTC project')
    configure_generated_idl(args.generated_rtc)
