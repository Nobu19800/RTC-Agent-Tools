# Windows ネイティブの RTC 構築最短手順

対象は、単一の Windows ホストで動く非循環の RTC システム。同型の標準 CORBA DataPort、インストール済みサンプル、新規 C++ RTC を扱う。

1. Visual Studio の開発者用 PowerShell で `python scripts/preflight_environment.py --windows-rtc-system --sample-exe "$exe" --output work/windows-preflight.json` を実行する。`$exe` は実際のサンプルに置き換え、必要な数だけ指定する。名前サービスが既定の `localhost:2809` と異なる場合は `--windows-nameserver <host:port>` を渡す。Builder 依存の場所を渡すには `--builder-lib <依存フォルダ>` を使う。共有の名前サービスが未起動なら [フェーズ13](runtime.md#windows-native-rtc-deployment) に従って準備する。キャッシュの版・ハッシュの照合と準備は [生成手順](generation.md) に従う。
2. [構成 JSON の例](../../../examples/local-designer/windows-cpp-offset-composition.json) を基に、ホスト、ポート、接続、新規 RTC の Windows パスを記入する。 `python scripts/make_session.py <構成JSON> work/session-proposal.json --platform windows --language "C++"` で v2 を作る。登録・読み戻し・リンク提示・承認は AGENTS.md のゲートに従う。公開 API のネットワーク制限が既知なら、許可された経路を初回から選ぶ。
3. 確定設計を取得し、`python scripts/generate_session_rtcs.py work/final-session.json` で C++ プロファイル、RTC.xml、ひな形を生成してビルドする。デプロイメントには `${WORKSPACE_ROOT}/build/generated/<RTC名>/build/src/Release/<RTC名>Comp.exe` を指定する。CMake から OpenRTM SDK が見つからない場合は `--cmake-prefix-path <SDKのパス>` を指定する。生成後は実装して再ビルドする。
4. `python scripts/generate_runtime_batches.py --platform windows --session work/final-session.json --output build/windows-system --host localhost --bind "OPENRTM_CPP_EXAMPLES_DIR=$sampleDir" --dll-dir "$rtmBin"` で配備を生成する。ホストは確定設計のラベルを使い、変数は実際の Windows パスに設定する。対話入力のウィンドウを明示的に開く場合は `--interactive <ID>` を付ける。
5. `build/windows-system/scripts` で `.\start_rtcs.bat`、`.\connect_ports.bat`、`.\activate_rtcs.bat` を順に実行する。停止は `.\stop_rtcs.bat` を直接実行する。ConsoleIn に入力する必要はない。

起動時に PID・UTC 開始時刻・実行ファイルと IOR を記録する。停止時は通常の CORBA 終了後に登録解除の待機枠を8秒とし、残った専用プロセスは所有記録を再照合したうえで終了する。登録の解除は保存済み IOR と一致する場合に限る。別の RTC の停止も継続する。

## 調査時に参照する情報

- 事前確認の `recommendedJavaHome` と `builderLibrary` で JDK 11 以上の候補、JAR の不足、キャッシュの場所・照合結果を確認する。選んだ JDK は開発者用 PowerShell の `JAVA_HOME` に設定する。
- `timings.json` の `builder_input_check` は JDK・JAR・プロファイル等の入力照合時間で、Builder 本体の生成時間とは別に記録される。Windows ではローカルのチェックサムキャッシュを使い、初回または変更時に JAR の実データを読む。強制的に読み直すには生成時に `--rehash-builder-inputs` を付ける。
- バッチを個別に作成する場合は `rtcat -ll` の `Connected to  <相手ポート>` で接続を照合する。C++ RTC の `rtc.conf` とコンポーネント設定は Windows の ANSI コードページ（`mbcs`）で保存する。入力を引き継がないバッチの再試行待ちには `ping -n 2 127.0.0.1 >nul` を使う。
- 入力待ちの ConsoleIn には生成した停止バッチを使う。残存登録は保存した IOR と一致するものだけを解除する。値の確認と受信ログの抽出は [Windows のファイル入力検証](openrtm-samples.md#windows-consolein-file-input) に従う。

## エージェントの PowerShell を準備する

事前確認で JDK の候補を調べ、**生成を実行する同じ PowerShell** で C++ ツールチェーンと `JAVA_HOME` を設定する。別のコマンド呼び出しでシェルが変わる場合は、設定と生成を同じスクリプトで実行する。

```powershell
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
$vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
Import-Module (Join-Path $vs 'Common7\Tools\Microsoft.VisualStudio.DevShell.dll')
Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments '-arch=x64 -host_arch=x64'
Get-Command cl, cmake

$report = Get-Content -Raw work/windows-preflight.json | ConvertFrom-Json
$jdk = ($report.checks | Where-Object name -eq 'Windows native RTC').detail.recommendedJavaHome
if (!$jdk) { throw 'No supported JDK found in the preflight report.' }
$env:JAVA_HOME = $jdk
& (Join-Path $env:JAVA_HOME 'bin\java.exe') -version
$builderLib = ($report.checks | Where-Object name -eq 'Windows native RTC').detail.builderLibrary.directory
if ($builderLib) { $env:CUIRTCBUILDER_LIB_DIR = $builderLib }
```

## バッチをエージェントから実行する

ツールの出力パイプを起動した RTC が保持する場合がある。バッチの絶対パスと `-WorkingDirectory` を指定し、標準出力と標準エラーを別々のファイルへ保存する。日本語を含むパスでも、ディレクトリの移動は `cmd /c` 内に組み立てない。以下は起動の例で、各バッチに同じ方式を使える。

```powershell
$scripts = (Resolve-Path build/windows-system/scripts).Path
$batch = Join-Path $scripts 'start_rtcs.bat'
$logs = [IO.Path]::GetFullPath((Join-Path $scripts '..\logs'))
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$arguments = '/d /s /c ""{0}""' -f $batch
$job = Start-Process -FilePath $env:ComSpec -ArgumentList $arguments -WorkingDirectory $scripts -NoNewWindow -PassThru `
    -RedirectStandardOutput (Join-Path $logs 'agent-start.stdout.log') `
    -RedirectStandardError (Join-Path $logs 'agent-start.stderr.log')
if (!$job.WaitForExit(180000)) { throw 'Start batch is still running. Inspect its logs before retrying.' }
if ($job.ExitCode -ne 0) { throw "Start failed ($($job.ExitCode)). See $logs." }
```

## 起動失敗から復旧する

所有確認の PowerShell や IOR の読み取りがタイムアウトした場合は、その確認を1回再試行する。起動に失敗した後は、同じ生成先で `.\stop_rtcs.bat` を実行する。IOR ファイルがなくても、PID・UTC 開始時刻・実行ファイルと登録 IOR の待受ポートの所有が一致すれば停止を続ける。所有が確認できない場合は `logs/` と `runtime-state/` を残し、対象プロセスと登録を調べる。記録を消す前に停止と登録解除を確認する。

`--output` は毎回新しいフォルダを指定する。停止後も既存フォルダは上書きされない。承認時に ConsoleIn の入力方法を確認し、手入力なら `--interactive <ID>`、自動確認なら `--stdin-file <ID=PATH>` を生成時に選ぶ。切り替える場合は停止してから別の出力先に生成する。
