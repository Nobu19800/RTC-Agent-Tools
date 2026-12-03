# Create an RTC with Processing

Use the CuiRtcBuilder **Processing** generator. Set the RTC.xml language to `Processing`, or use `"language": {"kind": "Processing"}` when converting profile JSON. This example uses `RTC::TimedLong` for `in` and `out` and enables OnInitialize and OnExecute. [Example RTC.xml](../../../examples/processing-rtc/RTC.xml)

Open `ProcessingLimiterMain/ProcessingLimiterMain.pde` as the main sketch. The generated `setup()` initializes the Manager and `draw()` ticks the externally triggered execution context. Apply the [example callback](../../../examples/processing-rtc/onExecute.txt) to `onExecute` in `ProcessingLimiterImpl.pde` to clamp the input to −100 through 100 and preserve its timestamp.

## Set up the Processing development environment

1. Reuse a working Processing 4 installation. Otherwise choose the build for the OS and CPU from the [official download page](https://processing.org/download/) and record its version and location. [Official releases](https://github.com/processing/processing4/releases)
2. On **Windows**, use the installer or extract and launch the portable ZIP. On **Ubuntu**, install the official package with `sudo apt install ./<package>.deb` or extract the portable ZIP and use its launcher. For an IDE inside **WSL2**, use the Linux build and verify that WSLg or another display setup can show its window. Choose the editing host and RTC deployment target independently.
3. Open the IDE and run an example sketch in Java mode. Check the IDE's bundled Java, the Builder JDK, and the CLI build JDK separately. Skeleton generation and headless checks do not require the IDE. [Supported platforms](https://github.com/processing/processing4/wiki/Supported-Platforms)

## Verify the generated sketch and registration

- Open the main `<Name>Main.pde` in Java mode. To run it, put the OpenRTM Java dependency JARs in the sketch's `code/` folder and apply the [external ORB settings](generation.md#java-rtc-toolchain) to the JVM running the sketch.
- Select `Processing` for generation. The current CuiRtcBuilder template writes `Java` to the runtime profile, which RTSystemEditor displays.
- Register GUI demos with the deployment NameService and check registration with `rtls` or RTSystemEditor. On Windows, the [interactive demo](../../../examples/processing-rtc/ProcessingLimiterGui.java) registered three instances at `localhost:2809` and displayed `150 → 100`. This environment used `-Djava.net.preferIPv6Addresses=true`. Launching from the Processing IDE remains unverified.

## Generate, compile and check port data on Windows

[Prepare the Builder dependencies](generation.md) and set `JAVA_HOME` to JDK 17 or later. Run from the repository root. Set `$openRtmJarDirectoryWildcard` to the absolute OpenRTM-aist Java 2.1.0 `jar/*` wildcard. Use absolute paths for [Processing Core 4.3.1](https://central.sonatype.com/artifact/org.processing/core/4.3.1) and the [external ORB and Jakarta Transactions JARs](generation.md#java-rtc-toolchain). Keep the JARs outside the repository.

The check wraps the generated PDE tabs in a Java class and exercises `corba_cdr` connections, RTC activation, port I/O, and timestamp preservation in one JVM. Expected results are `150 → 100`, `−130 → −100`, and `42 → 42`. Processing IDE compilation, rendering, and external NameService deployment are separate checks.

On Windows with JDK 26, generation and compilation succeeded. All three values, timestamp preservation, and port disconnection were verified. Manager shutdown timed out.

```powershell
$src = 'examples/processing-rtc'
$out = 'build/processing-rtc'
$generated = "$out/generated"
python scripts/run_cuirtcbuilder.py -d $generated -f "$src/RTC.xml"
if ($LASTEXITCODE) { throw 'Builder failed' }
$sketch = "$generated/ProcessingLimiterMain"
$impl = "$sketch/ProcessingLimiterImpl.pde"
$body = (Get-Content -Raw "$src/onExecute.txt").TrimEnd()
(Get-Content -Raw $impl).Replace('        return super.onExecute(ec_id);', $body) |
    Set-Content -Encoding utf8 $impl
$wrapped = "$out/ProcessingLimiterMain.java"
python "$src/wrap_sketch_for_check.py" $sketch $wrapped
if ($LASTEXITCODE) { throw 'Sketch preparation failed' }
$classes = (New-Item -Force -ItemType Directory "$out/classes").FullName
$cp = @($openRtmJarDirectoryWildcard, $processingCoreJar, $orbJar, $transactionJar) -join ';'
& "$env:JAVA_HOME/bin/javac.exe" --release 17 -encoding UTF-8 -cp $cp -d $classes $wrapped "$src/ProcessingLimiterCheck.java"
if ($LASTEXITCODE) { throw 'Compilation failed' }
$orbOptions = @(
    '-Dorg.omg.CORBA.ORBClass=com.sun.corba.se.impl.orb.ORBImpl',
    '-Dorg.omg.CORBA.ORBSingletonClass=com.sun.corba.se.impl.orb.ORBSingleton'
)
& "$env:JAVA_HOME/bin/java.exe" @orbOptions -cp "$classes;$cp" ProcessingLimiterCheck
if ($LASTEXITCODE) { throw 'RTC check failed' }
```
