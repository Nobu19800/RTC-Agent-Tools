# Choose and run OpenRTM sample RTCs

Search [the sample catalog](../../../catalog/openrtm_samples_catalog.json) alongside the general RTC catalog. For example, run `python rtc_search.py catalog/openrtm_samples_catalog.json "ConsoleIn Python" --json` and verify the exact name and language. Preserve the selected source revision and launch information in the design. Designer lists the language with the sample name and prefers the sample when both catalogs contain the same name and language.

After approval, inspect `launch.kind: installed` and honor explicit deployment settings. C++ uses `launch.platforms.windows` or `launch.platforms.linux` for the actual target. Python and Java use `launch.deployment`. Resolve the executable, working directory, arguments and classpath against the installed environment, and check the actual files and dependencies. For WSL2, select Linux even when viewing Designer from Windows. `launch: null` means no installed launch configuration is provided.

Apply the final design's naming service and execution-context settings. Verify registration, connections, activation, data and shutdown. [Launch reference meanings](../../../profiles/openrtm-samples/README.md) · [Runtime](runtime.md)

## Commands and formats from the original guide

```powershell
python rtc_search.py catalog/openrtm_samples_catalog.json "ConsoleIn Python" --json
```

[Detailed original guide (Japanese)](../ja/openrtm-samples.md)
<a id="consolein-fifo-shutdown"></a>

## ConsoleIn input and shutdown

ConsoleIn blocks in `onExecute` while reading stdin. An empty FIFO can stall deactivation and CORBA state queries. Generate with `--fifo-input <ID>`, then run `wsl -d Ubuntu -e bash ./console_input.sh <ID> <value>` from another PowerShell in the output directory. Follow logs with `wsl -d Ubuntu -e bash ./console_output.sh <ID>`. Use component IDs from the design JSON.

| Language and condition | Result for a line starting with nonnumeric text |
| --- | --- |
| C++ | Integer extraction fails and returns `RTC_ERROR` before writing. An input such as `12abc` can send its leading integer. |
| Python | `int(input())` raises `ValueError` before writing. OpenRTM turns the exception into `RTC_ERROR`. |
| Java, connected | Printed `Input number Error!` and resent `42`. Remained in `ACTIVE_STATE`. |
| Lua, unconnected | Observed `ACTIVE_STATE` and the next prompt. A later state query timed out while waiting for input. |
| Lua, CORBA CDR push connected | The missing `data` field caused `CORBA.MARSHAL`. A query after another execution cycle confirmed `ERROR_STATE`. ConsoleOut received only the first `42`. |

Java 2.1.0 and RTM-Lua 0.5-3 were tested on WSL2 with `42` followed by `not_a_number`. Connected cases used a same-language ConsoleOut.

### C++ and Python

Generate with `--fifo-input <ID> --fifo-error-stop <ID>` and run `.\stop_rtcs.bat` directly. Both samples were verified on WSL2. The batch sends a line beginning with nonnumeric text, confirms Error, and calls `rtexit`.

For ordinary deactivation, first ensure that one last sample is safe. Start `.\deactivate_rtcs.bat`. Once the batch starts `rtdeact`, send one valid, safe value from the second shell. Sending it during the ownership checks can leave the callback waiting for another line. Confirm deactivation before stopping. If a safe value cannot be established, report the incomplete shutdown.

### Java and Lua

For a dedicated process, set a Windows-reachable fixed `rtcConf.corbaEndpoints` and generate with `--fifo-input <ID> --fifo-term-stop <ID>`. Startup verifies socket ownership and the registered IOR endpoint and records the IOR in `logs/<ID>.ior`. For Lua, check the `rtact` result and the input prompt in the log.

`.\stop_rtcs.bat` sends TERM without writing to stdin, verifies process exit, and removes only a remaining registration with the recorded IOR. A mismatched IOR aborts the operation. For manual shutdown, verify the PID, start time and executable before TERM, then compare the registered IOR before using `NamingContext.unbind` on that single entry. If the receiver stays running, check for a connector to the stopped sender. This procedure targets dedicated processes.

Both generated stops were verified on WSL2 with no input. Java removed its registration on exit. The Lua batch removed the matching stale registration. In separate TERM tests with ConsoleOut connected, both receivers received zero samples. Deactivation callbacks were unverified.

#### Verify shutdown with ConsoleOut connected on WSL2

1. Test Java and Lua separately. Use the shared Windows NameService and generate the ConsoleIn batches with `--fifo-input <ID> --fifo-term-stop <ID>`. Start a same-language ConsoleOut in a separate process and connect `ConsoleIn0.out → ConsoleOut0.in` using CORBA CDR push.
2. Activate ConsoleOut first, then ConsoleIn. Send `42` once through the FIFO. Confirm that ConsoleOut logged one sample and ConsoleIn displayed its next input prompt.
3. Leave the FIFO open and run ConsoleIn's `.\stop_rtcs.bat` without writing another value. Keep ConsoleOut active and compare the receive log before and after shutdown. Confirm that the ConsoleIn registration is gone, then stop ConsoleOut.

| Setup | Before shutdown | After shutdown | Additional samples during shutdown |
| --- | --- | --- | --- |
| Java | One `42` sample | The same single `42` | 0 |
| Lua | One `42` sample | The same single `42` | 0 |

Both ConsoleIn processes stopped while waiting for input. Neither sent a new value or resent the previous `42`. The Lua stop batch removed the stale registration after confirming that its IOR matched the recorded IOR.

<a id="windows-consolein-file-input"></a>

### Verify Windows C++ ConsoleIn with file input

Write exactly one ASCII number per verification run and pass `--stdin-file "sender=work/input.txt"` to the Windows batch generator. Replace `sender` with the ConsoleIn component ID. For example, use PowerShell to write `'42' | Set-Content -Encoding ascii work/input.txt`. Use the generated activation order so ConsoleOut activates first.

From the generated scripts directory, extract received values only:

```powershell
Select-String -Path ../logs/receiver-stdout.log -Pattern '^\s*Received:'
```

Replace `receiver` with the ConsoleOut ID. The Windows C++ sample enters `Error` when the next read reaches EOF. The file-input activation batch reports this state. Check the received value and ConsoleIn state with `rtls -l`, then run `.\stop_rtcs.bat`. When a file contains multiple values, the receiver can miss the final one around EOF. Verify each value in a separate run. File input and shutdown while waiting for interactive input are separate checks.
