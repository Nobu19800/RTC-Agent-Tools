# Connect Choreonoid and RTCs

Record the robot model, controller RTC, Choreonoid-hosted Python I/O RTC, target and NameService in the design. Connect controller commands to the Python InPort and, when feedback is required, connect a Python OutPort to the controller or monitor. Let Choreonoid own the I/O RTC lifecycle. Omit the same Python module from standalone lifecycle batches.

## Run the tank on native Windows

1. Extract `choreonoid` from the official [ROBOMECH 2026 workshop bundle](https://github.com/OpenRTM/RTM_Tutorial/releases/tag/tutorial20260629). It includes Choreonoid 2.4, both OpenRTM plugins, and embedded Python 3.12.10. Use the Python environment set by its `choreonoid.bat`.
2. Direct launch from the Japanese path crashed in this test. An ASCII drive alias created with `subst` worked. Extract to an ASCII path or use an available drive letter, and refer to the project and PyRTC modules through that same path.
3. Copy the bundled `share/project/Tank.cnoid`. Replace its joystick controller with the `TankDrive` and `TankPyIo` PyRTC items under the Tank Body. The minimal WSL2 project exited after item restoration on Windows 2.4, so this test used the bundled project as its base.
4. Start AISTSimulator and verify the `TankDrive0.tracks` → `TankPyIo0.tracks` connection, vehicle movement, and both names through `rtls localhost:2809/`. The test received straight, turn and stop commands in order and recorded about 1.62 m of horizontal movement before receiving the stop command.
5. Stop the simulation and close the window. Verify process exit and NameService state. If processes remain, stop only the Choreonoid process and dedicated NameService whose ownership this launch established. [Deployment rules](runtime.md)

## Prepare Windows, Ubuntu or WSL2

- **Native Windows:** Follow the [OpenRTM installation guide](install-runtime.md). Install the C++ SDK and Python bindings with matching omniORB and omniORBpy. Match the architecture, Visual Studio toolset, Qt and Python ABI across Choreonoid and its plugins. Set `CHOREONOID_OMNIORB_DIR` to the SDK's omniORB installation if required.
- **Ubuntu:** Install the target release's OpenRTM C++ development and Python packages, omniORB development libraries, omniORBpy, Python development headers and NumPy. Follow the selected Choreonoid revision's build instructions for Qt, Boost and other dependencies.
- **WSL2:** Follow the Ubuntu build procedure inside WSL2 and verify that WSLg or the configured display can open Choreonoid. For a shared Windows NameService, follow the [deployment rules](runtime.md) and resolve the same registrations through CORBA from both environments.

Configure, build and install Choreonoid with `ENABLE_CORBA=ON`, `BUILD_CORBA_PLUGIN=ON`, `INSTALL_SDK=ON` and `ENABLE_PYTHON=ON`. Enable PythonPlugin separately if the selected release exposes that option. Build [Choreonoid-OpenRTM](https://github.com/OpenRTM/choreonoid-openrtm) and [OpenRTMPythonPlugin](https://github.com/Nobu19800/OpenRTMPythonPlugin) separately against the same Choreonoid installation. Run the following for each plugin using the actual CMake package directories.

```sh
cmake -S "<plugin-source>" -B "<plugin-build>" -DChoreonoid_DIR="<choreonoid-cmake-dir>" -DOpenRTM_DIR="<openrtm-cmake-dir>" -DCMAKE_BUILD_TYPE=Release
cmake --build "<plugin-build>" --config Release
cmake --install "<plugin-build>" --config Release
```

Check the startup log for both plugins. In the Choreonoid Python console, verify `import cnoid.Body, OpenRTM_aist, RTC, omniORB`. Record the working revisions and versions. [Official OpenRTM build guide](https://openrtm.org/ja/doc/developersguide/advanced_rt_system_programming/choreonoid_openrtm_plugin/)

### Check packages on Ubuntu or WSL2

The workshop package route uses the OpenRTM APT repository for the selected Ubuntu release and the official Choreonoid PPA. Compare candidate versions before installing and select plugins built for the same Choreonoid major and minor version. [Workshop setup](https://connpass.com/event/382874/)

```sh
sudo add-apt-repository ppa:choreonoid.org/stable
sudo apt update
apt-cache policy choreonoid choreonoid-corba choreonoid-openrtm choreonoid-openrtm-python
```

With matching candidates, run `sudo apt install choreonoid choreonoid-openrtm choreonoid-openrtm-python`. On Ubuntu 24.04 in WSL2, APT installed Choreonoid 2.5.0 alongside plugins built for 2.4.0, but Choreonoid did not load either plugin. Check paths with `dpkg -L <package>` and library versions with `ldd <plugin.so>`. If the candidates differ, use the source-build procedure to align the host and extensions with the same SDK.

### Verify startup on WSL2

1. Match the host and plugin ABI. Check the startup log for both OpenRTM and OpenRTMPython. If the packaged 2.5 SDK lacks the CORBA extension, build it from the matching Choreonoid tag before linking OpenRTM.
2. Install the generated or copied `OpenRTM_Python_plugin.py` and `EditRTC.py` under the active Choreonoid plugin directory's `python/cnoid/`. If the log reports `KeyError: 'runManager'`, check script placement and embedded Python imports.
3. Open the project, verify the PyRTC is created and registered, then start simulation and verify callbacks and data. Plugin activation alone covers only the first stage.

If WSLg fails to create an OpenGL context, retry with `QT_QPA_PLATFORM=xcb LIBGL_ALWAYS_SOFTWARE=1 GALLIUM_DRIVER=llvmpipe`. This displayed the tank GUI with Choreonoid 2.5.

## Run the Python simulator I/O RTC inside Choreonoid

1. Create a World containing an AISTSimulator, floor, robot Body and RTSystem. Add a **PyRTC** item via **File → New**, place it under the robot Body and select the I/O RTC's `.py` file in **RTC module**.
2. For the Raspberry Pi Mouse example, give `RaspberryPiMouseIo` a `velocity` InPort of type `RTC::TimedVelocity2D`. Use `setBody(self, body)` to look up the model links and `inputFromSimulator(self)` to apply received wheel commands. If feedback is required, use `outputToSimulator(self)` to sample model data and write the agreed OutPort type. Check link names, actuation mode and units against the model.
3. Refresh RTC List on the deployment NameService, add the RTCs to RTC Diagram and connect the controller OutPort to `velocity`. Connect feedback when configured. Activate the external controller when needed and check the PyRTC state after starting simulation.
4. Verify motion in response to the command and compare any feedback with the simulated state. Save the project as `.cnoid`. On shutdown, stop simulation, let Choreonoid stop the PyRTC and verify unregistration. Apply the deployment rules for shared NameServices.

[Choreonoid workshop slides](https://www.openrtm.org/openrtm/sites/default/files/7113/Choreonoid%E5%85%A5%E9%96%80.pdf) · [Python plugin manual](https://openrtm.org/ja/content/choreonoid_openrtm_python_manual/) · [Workshop announcement](https://connpass.com/event/382874/)
