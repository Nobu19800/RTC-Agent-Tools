# Use the RT Middleware workshop examples

Read this guide when a task uses workshop materials, components or systems. Follow the regular preflight and design approval workflow.

## Select an example

Identify the [RTM_Tutorial](https://github.com/OpenRTM/RTM_Tutorial) release. The paths below are relative to `RTM_Tutorial/` in the [ROBOMECH 2026 RTM_Tutorial.zip](https://github.com/OpenRTM/RTM_Tutorial/releases/tag/tutorial20260629). Read the exercise in `WEBpage/` and find profiles and sources in `sample/`. Check candidate components against their RTC.xml and implementation for the language, port types and directions, and launch method. Record the selected release in the design. [Existing RTCs](openrtm-samples.md)

## Raspberry Pi Mouse

- **Standalone simulator:** Use `RaspberryPiMouseSimulator`. For source builds on Ubuntu or WSL2, the workshop lists `premake4` and `freeglut3-dev`. Inspect the sources, build targets, and installation paths in `script/install_raspimouse_simulator.sh` and select the procedure for the target.
- **Choreonoid:** Place the Python I/O RTC from `sample/RaspberryPiMouseIo` under the robot Body as a PyRTC item. Connect `RobotController.out` to `RaspberryPiMouseIo.velocity` (`RTC::TimedVelocity2D`). If the design uses infrared readings, connect `ir_sensor` back to the controller's `in` port (`RTC::TimedShortSeq`). Check the model link names and selected sample implementation. [Choreonoid setup](choreonoid.md)
- **Physical robot:** Select its hardware RTC and record the deployment host in the design. Launch or operate the hardware within the user's approval. [Deployment and NameService](runtime.md)

### Start and stop RaspberryPiMouseSimulator

- On **Windows**, keep `RaspberryPiMouseSimulatorComp.exe` and its bundled DLLs together in `EXE/` and use that directory as the working directory. Pass `-f rtc.conf` and keep the referenced `RaspberryPiMouseSimulator.conf` and `test.csv` there. For the default NameService, use `.\RaspberryPiMouseSimulatorComp.exe -f rtc.conf -o corba.nameservers:localhost:2809`.
- On **Ubuntu or WSL2**, the workshop script builds ODE 0.13 and drawstuff and configures the RTC through CMake's `ODE_DIRECTORIY`. Record the source revision and configuration provenance when using this route. Check shared library resolution with `ldd`, and place `drawstuff/`, the configuration files, and `test.csv` in the build output working directory. Check GUI availability on the target display.
- Verify registration with `rtls` and the live ports with `rtcat -l`. Connect the controller to `target_velocity_in`, activate the simulator, and verify motion in the GUI and at `current_pose_out`. After `rtdeact` and `rtexit`, check unregistration and process exit, including drawstuff, separately. [Deployment and shutdown](runtime.md)

## myCobot 280 services

Check the Required `JARA_ARM::ManipulatorCommonInterface_Middle` and `JARA_ARM::ManipulatorCommonInterface_Common` interfaces in `sample/ArmController/RTC.xml`. Match the Provided interface name, type and IDL. For simulation, use `choreonoid/myCobot280Sample/myCobot280Sample.cnoid` and connect ArmController to the `myCobot280Io` PyRTC under the robot Body. For the physical robot, verify the actual myCobotRTC target and serial port. [Generate RTC service interfaces](generation.md)

## Processing visualization and OpenCV image processing

- **drawGraph:** Use `sample/drawGraph/RTC.xml` and send `RTC::TimedPose2D` to `in`. Check the source and compatible version of OpenRTMUtil, install it in the Processing sketchbook's `libraries/` directory, and add `grafica`. Compile on the target setup and compare a known input pose with the plot. [Processing setup and generation](processing-rtc.md)
- **CircleTracking:** Review `sample/CircleTracking/RTC.xml` and the CMake configuration. Match `image_in` (`RTC::CameraImage`) and `image_out` (`Img::CameraImage`) to their peers individually. Build with OpenCV and verify detection and `velocity_out` using a known image containing a circle. [Implementation](implementation.md) · [Verification](verification.md)

## RTS profiles and Calc

- For saved workshop RTS profile XML, launch the RTCs first and verify their NameService and registered names. Use `rtresurrect <RTS.xml>` for connections and `rtstart <RTS.xml>` for activation, then confirm the connections and states. For Designer v2 JSON, load the approved session and use the regular deployment workflow. [Runtime and shutdown](runtime.md)
- For `OOoCalcControl`, independently verify that an RTC output reaches the designated cell and that editing the cell sends the new value to the receiving RTC. If configured to advance the cell, send multiple inputs and confirm the destination advances as specified. [Dynamic ports and Calc](dynamic-rtc-ports.md)
