# RTC ライフサイクルの実行手順

<a id="phase-13-generate-rtc-lifecycle-batch-files"></a>

## フェーズ13

RTC を実行する物理マシンごとに名前サービスを 1 つ起動または再利用し、各 RTC を自身のマシン側に登録する。マシンをまたぐ接続では、両端の RTC をそれぞれのマシンの名前サービスから解決する。

確定 v2 設計の `components[].data.moduleKind` で対象を識別する。RTC だけをバッチの対象とし、ROS 2、箱庭、混在トランスポートの起動・接続にはそれぞれの手順を使う。承認版を `build/system/final-session.json` に保存し、以下を `build/system/scripts/` に用意する。

| バッチ | 実行内容 |
| --- | --- |
| `start_rtcs.bat` | 配備設定で専用プロセスを起動し、所有情報と名前サービスへの登録を確認する |
| `connect_ports.bat` | 実ポートの型・方向やサービスの極性を照合し、`rtcon` で接続する |
| `activate_rtcs.bat` | 前提の接続と状態を確認し、依存順に `rtact` を実行する |
| `deactivate_rtcs.bat` | 動作停止に適した順で `rtdeact` を実行する |
| `stop_rtcs.bat` | 必要なら非活性化し、`rtexit` と登録解除、専用プロセスの終了を確認する |

各バッチに実際の rtshell コマンドを記載し、別言語の実行制御スクリプトを介さない。独立実行とプラン表示を可能にする。名前付き参照は外部配備設定で解決し、未定義の値、パス、引用符、作業ディレクトリと対象プロセスを確認する。承認済み設計へ環境固有の解決済みパスを書き戻さない。

- 名前サービスは既定で TCP 2809 を使う。TCP 2810 は OpenRTM のマスターマネージャー用に確保し、RTC が固定ポートを公開する場合は同一アドレス上で空いている別々のポートを使う。
- Windows と参加するすべての WSL2 ディストリビューションで名前サービスを 1 インスタンスだけ共有する。起動前に両環境のリスナーと所有者を調べ、両環境から公開 IOR でルートコンテキストに到達できる既存サービスを再利用する。サービスがなければ片側だけで起動する。複数ある場合や片側からしか到達できない場合は所有者と影響を確認し、登録を保全した上で承認された変更を実施する。到達性の失敗を理由に追加起動しない。
- 明示されたエンドポイントは維持し、到達できない場合は報告する。名前サービスのアドレスが未指定なら実行側の反対側から到達できる IP を公開し、リスナーと公開 IOR を別々に確認する。WSL2 の RTC も未指定なら Windows から到達できる IP を選ぶ。共有サービスのエンドポイント設定による再起動は、所有者を確認した上で設定の初回適用時に限る。適用済みの状態を非 JSON 形式で永続化し、RTC の停止時も維持する。エンドポイントやネットワークが変わった場合は再確認する。
- Docker のブリッジネットワークでは、RTC を実行するコンテナごとに専用の名前サービスを 1 つ起動する。ルートコンテキストを参照できることを確認してから、同じコンテナの RTC を起動する。外部から接続する場合は公開ポートと、名前サービスおよび RTC の公開 IOR の到達性を確認する。ホストネットワークではホスト側の共有ルールに従う。
- 起動と接続、活性化を別操作にする。等価な既存接続、既に到達した状態は明示的に扱い、不要な再作成を避ける。
- 箱庭のビューア付き構成では、共有メモリの領域と Conductor の所有者を確認し、WebSocket ブリッジをシミュレーション開始前に登録する。稼働中の追加登録が拒否された場合は、承認済み構成を順序どおりに再起動する。RTC の登録・活性化と接続、PDU 応答と位置変化、HTTP 応答と WebSocket の実データ受信を個別に確認する。
- GUI を再起動するときは、前回の専用プロセスが終了したことを確認してから新規起動する。停止後は専用プロセスと HTTP／WebSocket の待ち受けがなくなったことを確認し、共有名前サービスに残った対象 RTC の古い登録だけを解除する。
- Tk や drawstuff を使用する構成では、`rtexit` 後に専用 GUI プロセスが残り得る。登録解除とプロセス終了は別々に確認する。
- Windows から WSL の処理を実行するときは、シェルスクリプトに書き出して PowerShell から `wsl -d <distro> -e bash <WSL側のパス>` で渡す。これで Git Bash のパス変換や入れ子の引用符を避けられる。Windows と WSL のホスト名が同じ場合は、共有名前サービス上でセッション専用の名前コンテキストを使い、実際の登録名と接続先を照合する。
- 有界の待機で登録・接続・状態を確認する。停止時は安全に独立処理できる対象を継続し、失敗一覧を集計する。PID、実行パス、開始時刻で所有を確認する。
- 共有名前サービスや無関係な RTC に影響を与えない。箱庭の共有メモリを再準備する場合は、専用領域と所有、稼働中の参加者がいないことを確認する。
- WSL2 や別ホストの引数、名前サービス、設定例、プランと復旧の詳細を確認する。ログを `build/system/scripts/logs/` に保管し、`README-runtime.txt` に順序・使用法と前提を記録する。[検証](verification.md)

<a id="windows-native-rtc-deployment"></a>

### Windows ネイティブで RTC を実行する

[Java RTC を含む場合は Windows Java 配備手順を使う。](#windows-java-rtc-deployment)

[Lua RTC を含む構成は Windows Lua 配備手順を使う。](#windows-lua-rtc-deployment)

[対応する構成は Windows ネイティブの最短手順を使う。](windows-rtc-shortest.md)

Windows の指定では、RTC プロセスを Windows の実行ファイルまたはインストール済みの Windows インタープリターで起動する。構築・起動前に Windows PowerShell で対象環境を確認する。

- `$env:RTM_ROOT` または実際のインストール先とアーキテクチャを確認する。C++ サンプルのカタログでは `launch.platforms.windows` を選び、確認した実行ファイルのパスを `$exe` に設定して `Test-Path -LiteralPath $exe` を実行する。Python サンプルは対象の Windows Python でパスと import を確認する。
- C++ のビルドでは Visual Studio の開発者用 PowerShell で MSVC と Windows SDK を確認する。確認例は `Get-Command cl, cmake` と `cmake --version`。
- `Get-Command omniNames.exe` または OpenRTM のインストール先で名前サービスの実行ファイルを探す。既定ポートを使う場合は `Get-NetTCPConnection -LocalPort 2809 -State Listen` で既存リスナーの所有者を確認する。承認済みの接続先がローカルの場合は `rtls /localhost:2809/` で到達性を確認する。ほかの接続先はアドレスを置き換える。`Get-Command rtls, rtcat, rtcon, rtact, rtdeact, rtexit` と対象 Python の CORBA バインディングも確認する。
- このフェーズのライフサイクル手順に沿って、承認済みシステム向けのネイティブバッチを作成する。WSL2 用の生成スクリプトと事前確認は WSL2 配備で使う。`generate_runtime_batches.py --legacy` は過去の特定構成専用である。カタログの Windows 起動定義はネイティブバッチの実行ファイルや引数の確認に使う。

<a id="windows-java-rtc-deployment"></a>

### Windows ネイティブで Java RTC を配備する

[Java RTC の生成・ビルド](generation.md#windows-java-rtc-generation) で確認した実行用 JDK の `java.exe`、クラスパス、起動クラスを配備に使う。作業ディレクトリと `rtc.conf` を対応させ、承認済みのホストと名前サービスを使って登録する。生成バッチが使う rtshell で Java RTC を照会した際に `CORBA.MARSHAL` が出た場合は、次の方法で接続と活性化を確認する。

通常は `generate_runtime_batches.py --platform windows` の生成バッチと rtshell で起動・接続・活性化する。`arguments` に `-f` は入れず、`--bind "RUNTIME_JAVA_EXE=$java" --bind "OPENRTM_JAVA_CLASSPATH=$classPath"` を渡す。付属サンプルには `OPENRTM_JAVA_EXAMPLES_DIR` も指定する。事前確認は `python scripts/preflight_environment.py --windows-rtc-system --java "$builderJava" --runtime-java "$java"` を使う。

新規 Java RTC の `deployment` の例。

```json
{
  "host": "localhost",
  "executable": "${RUNTIME_JAVA_EXE}",
  "workingDirectory": "${WORKSPACE_ROOT}/build/generated/AddOffset",
  "arguments": "-cp \"classes;${OPENRTM_JAVA_CLASSPATH}\" AddOffsetComp",
  "environment": ""
}
```

1. 名前サービスから対象の RTC 名の IOR を取得する。起動記録の PID・UTC 開始時刻・実行ファイルと、IOR が通知する待受ポートを照合してから IOR を保存する。CORBA の照会エラーと登録の有無は別に判断する。
2. RTC と同じ JDK・OpenRTM Java の JAR を使う Java クライアントで、`ORB.string_to_object` と `RTC.RTObjectHelper.narrow` から保存済みの IOR を解決する。実ポートの方向・IDL 型・トランスポートを確認し、承認済みリンクを `PortService.connect` で接続する。同型の標準 CORBA データポートでは、設計に従い `corba_cdr`、`push`、`flush` を指定する。戻り値が `RTC_OK` であることと、両端に同じ接続が存在することを確認する。等価な接続は再利用する。
3. 受信側から順に `ExecutionContext.activate_component` を呼び、戻り値と `ACTIVE_STATE` を期限付きで確認する。接続の読み戻しに加えて、実際に受信した値を確認する。

日本語を含む `config_file` の絶対パスで `CORBA.DATA_CONVERSION` が出る場合は、`example.AddOffset0.config_file: ../../windows-java-offset/runtime-config/offset/component.conf` のように、**RTC プロセスの作業ディレクトリからの相対パス**を使う。相対パスの解決先が意図した設定に一致し、設定値が読み込まれたことを確認する。ローカルの配備設定に適用する。

再起動時は、前回の RTC 停止・登録解除と、今回の名前サービスの疎通を確認する。同じ設定なら同じバッチを再利用する。ファイル入力から手入力へ変更する場合は、停止後に `--interactive <ID>` を付けて新しい出力先へ生成する。Java の `config_file` は生成時に相対化される。

<a id="windows-dedicated-nameservice"></a>

#### Windows の専用名前サービスを使う場合

別ポートは、既存リスナーを再利用できないことを確認し、RTSystemEditor が既定の `localhost:2809` を参照したままでは RTC が表示されないことを説明して同意を得てから選ぶ。RTSystemEditor にも新しい接続先を登録する。生成先では `powershell.exe -NoProfile -File .\Manage-WindowsNameService.ps1 -Action Start` で起動し、RTC 停止確認後に `-Action Stop` で終了できる。

`localhost:2809` が使えない場合は、既存サービスの所有者と CORBA 疎通を確認する。検証用に分離する場合は、空いているループバックポートと専用のデータディレクトリを使い、`omniNames` の待受と公開 IOR を同じ接続先に設定する。例は `omniNames -start 28129 -always -datadir <専用ディレクトリ> -ORBendPoint giop:tcp:127.0.0.1:28129 -ORBendPointPublish giop:tcp:127.0.0.1:28129`。配備コピーの `corba.nameservers`、クライアントの接続先、バッチ生成時の `--nameserver` を `127.0.0.1:28129` に揃え、CORBA でルートを照会してから RTC を起動する。

停止時は RTC の終了と登録解除を先に確認する。本システムが起動した専用サーバーに限り、記録した PID・UTC 開始時刻・実行ファイルとループバックの待受ポートの所有を照合して終了する。終了後はその待受が消えたことを確認する。共有サービスや別プロセスの所有する待受は維持する。

<a id="windows-lua-rtc-deployment"></a>

### Windows ネイティブで Lua RTC を配備する

設計では `data.language` を `Lua` にし、実行ファイルと検索パスは名前付き参照にする。新規 RTC の Lua ソースは [TimedLongLimiter の例](../../../examples/lua-rtc-checks/TimedLongLimiter.lua) を参考に、承認後に実装する。CuiRtcBuilder の `generate_session_rtcs.py` は Python・C++ 向けである。Lua スクリプトを起動する作業ディレクトリとスクリプト名は設計で指定する。

`deployment` の例を示す。Lua のモジュール検索パスは Windows のバックスラッシュに統一する。スラッシュが混在すると、RTM-Lua が IDL のディレクトリを誤認して `CosNaming.idl: No such file` になることがある。

```json
{
  "host": "localhost",
  "executable": "${RTM_LUA_DIR}\\bin\\lua.exe",
  "workingDirectory": "${WORKSPACE_ROOT}\\build\\generated\\AddOffset",
  "arguments": "AddOffset.lua",
  "environment": "LUA_PATH=${RTM_LUA_DIR}\\lua\\?.lua;.\\?.lua;;\nLUA_CPATH=${RTM_LUA_DIR}\\clibs\\?.dll;;"
}
```

- 展開後、[RTM-Lua 導入手順](install-runtime.md#rtm-lua-installation) に従い `Manager.lua` を確認する。
- `python scripts/preflight_environment.py --windows-rtc-system --rtm-lua-dir "$luaDir"` で Lua・RTM-Lua・名前サービス・rtshell を確認する。インストール済み C++ サンプルは `--sample-exe`、新規 C++ RTC のビルドも必要な場合は `--build-cpp` を追加する。
- Windows バッチ生成に `--bind "RTM_LUA_DIR=$luaDir" --rtc-port offset=31042` を追加する。`offset` は設計のコンポーネント ID。空いているポートを Lua RTC ごとに指定する。生成時に `LUA_PATH` と `LUA_CPATH` の区切りを正規化し、ログ出力を逐次反映する `-e "io.stdout:setvbuf('no')"` を Lua の起動引数へ加える。個別起動ではこの引数をスクリプト名より前に置く。


**登録 IOR のポートを照合する。** RTM-Lua 0.5.0 で `corba.endpoints: 127.0.0.1:0` を指定した結果、実際には別ポートで待ち受けても IOR にポート 0 が載る場合がある。番号を動的に割り当てる設定で症状が出たら、空いている固定ポートを RTC ごとに選び、実際に読み込む `rtc.conf` に例として `corba.endpoints: 127.0.0.1:31042` を指定する。起動前に最初のコマンドが既存リスナーを返さないことを確認する。起動後は実際の名前コンテキスト・インスタンス名と、起動記録にある PID を使い、名前サービスの IOR とそのプロセスの待受を照合する。ポート 0 や不一致があれば接続・活性化に進む前に配備設定を修正する。

以下では Windows 配備生成物の `check_naming.py` を使う。個別配備では `scripts/templates/wsl-runtime/check_naming.py` を使用できる。実行には Windows 側の omniORBpy と OpenRTM の Python バインディングが必要である。

```powershell
$ns = 'localhost:2809'
$context = 'rtcagent_example.cxt'
$instance = 'AddOffset0.rtc'
$port = 31042
Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue

# After startup, use the recorded RTC process ID in $rtcPid.
$binding = python .\check_naming.py $ns --binding-ior $context $instance --ports
if ($LASTEXITCODE -ne 0) { throw 'Cannot read the registered IOR.' }
$advertised = @($binding | Select-Object -Skip 1)
$listeners = @(Get-NetTCPConnection -State Listen -LocalPort $port -OwningProcess $rtcPid -ErrorAction SilentlyContinue)
if ($advertised -notcontains [string]$port -or $advertised -contains '0' -or !$listeners) {
    throw 'Registered IOR and the RTC listener do not match.'
}
```

**C++ と Lua の混在接続で `rtcon` が失敗した場合。** 失敗したリンクに対応する両端の実ポートを `rtcat -l <RTCパス>:<ポート名>` で確認する。OutPort → InPort の方向、同じ IDL 型、両端で利用できる `corba_cdr`・`push`・`flush` を確認してから、承認済みの1本だけに `PortService.connect` を使う。互換性が確認できないときは原因を調べる。以下は Lua の `AddOffset0.out` から C++ の `ConsoleOut0.in` への例である。`$ns` と `$context` は上の確認と同じ値を使う。

生成した `connect_ports.bat` は C++／Lua 間で `rtcon` が失敗した場合に、この代替接続を実行し、結果を読み戻す。以下は個別配備や診断で同じ接続を明示する例である。

```powershell
$properties = Join-Path (Get-Location) 'offset-to-receiver.connector.tsv'
$tab = [char]9
@(
  "dataport.interface_type${tab}corba_cdr"
  "dataport.dataflow_type${tab}push"
  "dataport.subscription_type${tab}flush"
) | Set-Content -LiteralPath $properties -Encoding ascii
$edge = @($context, 'AddOffset0.rtc', 'out', 'ConsoleOut0.rtc', 'in',
          'RTC::TimedLong', 'RTC::TimedLong', $properties)
python .\check_naming.py $ns --connect-standard @edge
if ($LASTEXITCODE -ne 0) { throw 'PortService.connect failed.' }
python .\check_naming.py $ns --connected-standard @edge
if ($LASTEXITCODE -ne 0) { throw 'Connector readback failed.' }
```

既存の接続を照合して、同等の接続があれば再利用する。プロパティの違う接続はエラーとして調査する。読み戻しが通ったら受信側を先に活性化し、実際に届いた値を確認する。

<a id="stop-rtcs-with-a-monitoring-manager"></a>
## 監視用マネージャがある構成の停止

他プロセスの RTC を監視・制御するだけの Python OpenRTM マネージャは、ローカルに管理する RTC を持たない。自動終了が既定のまま有効だと、PDU の直接監視が動いている間に約20秒で ORB が閉じ、その後の CORBA 呼び出しが `BAD_INV_ORDER (ORBHasShutdown)` で失敗し得る。

監視用マネージャ専用の設定に `manager.shutdown_auto: NO` を置くか、起動時に `-o manager.shutdown_auto:NO` を渡す。停止の指示を受けたら、監視用 ORB と RTC プロセスを保ったまま次を行う。

1. 適切な順で対象 RTC を非活性化し、実行コンテキストから `INACTIVE_STATE` を確認する。
2. システムのコネクタを切断し、プロファイルが削除されたことを確認する。
3. `manager.shutdown()` で監視用マネージャを終了し、CORBA 操作の後に ORB を閉じる。続いて残りのシステム所有プロセスを停止し、終了と待ち受けの解除を確認する。

この構成を検証するときは、停止を指示する前に、設定した自動終了の間隔を超えて監視を動かし続ける。非活性化とコネクタ削除をそれぞれの結果で確認し、後片付けの失敗はプロセス終了とは別に報告する。

<a id="shortest-wsl2-rtc-procedure"></a>

### 最短手順　WSL2 で RTC のみのシステムを実行する

ユーザーが WSL2 実行を指定または承認し、RTC プロセスを WSL2 内で動かして Windows 上の名前サービスを共有する場合に使う。対象は確定済み v2 JSON の非循環の RTC 構成で、データポートは同型または承認済みの独自シリアライザで接続する。ユーザーが「詳細手順で確認して」などと指示した場合は、生成・設定・復旧の確認を含む [フェーズ13の詳細手順](#phase-13-generate-rtc-lifecycle-batch-files) と [検証ガイド](verification.md) に従う。最短手順で扱えない構成や不具合は、該当箇所の詳細手順を参照する。設計確定と実行・GUI 操作の許可条件はどちらの手順でも適用する。

次のコマンドで5本のバッチと設定・起動補助を生成する。

```powershell
python scripts/generate_runtime_batches.py --session build/system/final-session.json --output build/system/scripts --distro Ubuntu --host WSL2-Ubuntu --windows-ns 127.0.0.1:2809 --wsl-ns <WindowsIP>:2809 --wsl-ip <WSL_IP> --bind "OPENRTM_CPP_EXAMPLES_DIR=<WSL側の実行ファイルディレクトリ>"
```

`--host` は確定設計の Deployment Host に合わせる。各アドレスと参照の実値は配備前に確認し、名前付き参照は必要な数だけ `--bind` で渡す。Windows 側の PATH で rtshell と、その CORBA バインディングを使う Python を利用できるようにする。名前サービスは既存のものを使う。生成対象は非循環の RTC 構成の CORBA データポート接続である。異なる型を接続する場合は、承認済みの共通シリアライザ名をエッジの `data.properties` に `"dataport.marshaling_type": "my_codec"` のように記録する。プラグインは `--preload COMPONENT:MODULE`、追加環境変数は `--env COMPONENT:NAME=VALUE` で指定する。実行引数の `-f FILE` はベース設定として読み、名前・停止設定を生成値で上書きする。プラグイン追加時はベースの preload リストも引き継ぐ。サービスポートと混在システムには個別の手順を使う。起動・接続・活性化は `.\run_rtcs.bat` でまとめて実行できる。個別バッチも使用できる。WSL2 バッチに `--plan` を渡すと実行計画を `logs/` に保存する。ログは出力先の `logs/` に保存される。

1. `wsl -l -v` で対象を選び、対象内で `python3 scripts/preflight_environment.py --wsl-openrtm` を実行する。Windows 側の既存リスナーは `Get-NetTCPConnection -LocalPort 2809 -State Listen` で調べ、共有名前サービスと IOR の到達性を確認する。
2. 確定設計から実行ファイル・引数・名前コンテキスト・ポートを解決し、生成した `start_rtcs.bat`、`connect_ports.bat`、`activate_rtcs.bat` の順に実行する。
3. 実データを確認し、停止を指示されたら非活性化と停止を実行する。登録解除と専用プロセスの終了を確認する。再実行範囲は [検証](verification.md#変更範囲に応じた検証) に従う。

ソースからビルドした OpenRTM や ODE は、対象 WSL 環境の `~/rtc-agent-deps/<名前>/<リビジョン>` などの専用プレフィックスに置ける。ソース URL、コミット、対象 OS・アーキテクチャ、ビルド設定、依存ライブラリと検証結果をプレフィックス直下の `MANIFEST.txt` に記録する。再利用時はマニフェストと必要な実行ファイル・ライブラリの存在を確認する。既存ビルドに記録がなければ、出所を一度照合して記録する。

Windows の Python 3.12 で CORBA 出力ポートの値を見る場合は `python scripts/rtprint_compat.py <rtshellパス>:<ポート>` を使う。観測中は一時的な接続が追加される。停止バッチは正常終了を要求して登録解除を確認した後、PID・開始時刻・実行ファイルが記録と一致する WSL プロセスに限り、必要に応じて TERM を送る。

Python のシリアライザを単体で呼び出す場合は、omniORB の CDR 処理を使う経路では ORB を先に初期化し、接続と同じエンディアンを設定してからテストする。

```text
build/system/scripts/
  start_rtcs.bat
  connect_ports.bat
  activate_rtcs.bat
  deactivate_rtcs.bat
  stop_rtcs.bat
```

[詳細な原文（英語）](../en/runtime.md)

WSL2 の既定値は `ORBnativeCharCodeSet=UTF-8` とし、Python RTC には `PYTHONUNBUFFERED=1` も設定する。明示された配備環境の値を優先する。PowerShell からは生成先で `.\start_rtcs.bat` のように実行する。FIFO を使う場合は [ConsoleIn の入力と停止](openrtm-samples.md#consolein-fifo-shutdown) に従う。

<a id="wsl2-java-rtc-deployment"></a>

### WSL2 で Java RTC を生成・配備する

1. `make_session.py --platform wsl2 --language Java` で v2 を組み立て、`validate_session_v2.py` で検証する。承認済み設計から `language.kind: Java` のプロファイル JSON と RTC.xml を用意する。`generate_session_rtcs.py` は Python・C++ 向けである。
2. WSL2 内で Builder 用の `JAVA_HOME` を JDK 11 以上に設定し、`"$JAVA_HOME/bin/java" -version`、OpenRTP プラグイン、Builder の依存 JAR を確認する。`bash cuirtcbuilder.sh -d "$rtcDir" -f "$rtcXml"` でひな形を生成する。[Builder の準備](generation.md)
3. [Java RTC の環境選択](generation.md#java-rtc-toolchain) に従い、WSL2 内のビルド用 JDK・実行用 Java と OpenRTM Java の JAR を確認する。 対象 JDK の `javac -encoding UTF-8 -cp "$openRtmClassPath" -d classes` にソースファイルを渡す。クラスパスは `:` で区切る。
4. 配備には実行用 Java とクラスパスの参照を設定し、実値をバッチ生成の `--bind` で渡す。付属サンプルは `JAVA_EXECUTABLE`、`OPENRTM_JAVA_CLASSPATH`、`OPENRTM_JAVA_EXAMPLES_DIR` を解決する。Windows と WSL2 の [名前サービス疎通](#wsl2-corba-nameservice-check) を確認する。
5. Java のコンポーネント設定は、生成バッチが RTC の作業ディレクトリからの相対パスで渡す。日本語入りのパスで CORBA の文字コードエラーが出る場合は、相対パス自体と解決先を確認する。起動時は、登録 IOR が通知する WSL のアドレスとポートを取得し、記録された Java プロセスが同じポートを待ち受けていることを確認する。ポート 0 や曖昧な候補を所有確認に使わない。接続・活性化・停止には生成バッチを使う。Java ConsoleIn を FIFO で起動する場合は [専用プロセスの停止手順](openrtm-samples.md#consolein-fifo-shutdown) に従う。

<a id="wsl2-lua-rtc-deployment"></a>

### WSL2 で Lua RTC を配備する

1. `make_session.py --platform wsl2` で設計する。たとえば Python の既存 RTC と組み合わせる場合は、構成 JSON の新規 RTC に `"language": "Lua"` を設定する。承認後、[RTM-Lua 導入手順](install-runtime.md#rtm-lua-installation) に従って WSL2 の Lua と `require("openrtm")` を確認する。[Lua 実装例](../../../examples/lua-rtc-checks/TimedLongLimiter.lua) を参考に、確定設計に沿って Lua ソースを作成する。CuiRtcBuilder の生成手順の対象は Python・C++ である。
2. [両環境からの CORBA 疎通](#wsl2-corba-nameservice-check) を確認する。Lua RTC のシェルは対象インタープリターと `LUA_PATH`／`LUA_CPATH` を合わせ、明示エンドポイントを使う配布物は `Manager.lua` の `getPort` を導入手順どおり確認する。
3. Lua RTC に Windows から到達できる WSL の IP と未使用の固定ポートを割り当てる。TCP 2809、2810、名前サービスの実ポート、他の RTC のポートは避ける。生成用の配備コピーに `rtcConf.corbaEndpoints` を `172.22.7.26:31042` のように設定する。数値は環境に合わせる。起動後、生成フォルダで `python .\check_naming.py $windowsNs --binding-ior $context AddOffset0.rtc --ports` を実行する。実際のコンテキストとインスタンス名を使い、IOR のポートを WSL の `ss -ltnp 'sport = :31042'` と起動記録の PID に照合する。WSL 内で生成フォルダから `bash ./wsl_rtc_process.sh check offset 31042` を実行しても、記録したプロセスの待受を確認できる。ポート 0 や所有者の不一致があれば接続へ進む前に解消する。
4. Python／Lua の混在リンクを `rtcon` が拒否した場合は、実ポートの Out→In の方向、IDL 型の一致、`corba_cdr`・`push`・`flush` の対応を確認する。承認済みの接続について、配備コピーの対象エッジの `data.properties` に `{"dataport.interface_type":"corba_cdr","dataport.dataflow_type":"push","dataport.subscription_type":"flush"}` を指定して別フォルダへ再生成する。このプロパティがあると生成器は対象リンクの接続と読み戻しに `PortService.connect` 用の補助コマンドを使う。既に起動している場合は元の生成フォルダで停止し、停止確認後に新しいバッチへ切り替える。個別確認では [接続・読み戻し例](#windows-lua-rtc-deployment) の `--connect-standard` と `--connected-standard` を、実際の TCP 接続先とポート名に合わせて使う。接続後は受信側を先に活性化し、実際の受信値を確認する。

固定ポートを持つ Lua RTC は、生成バッチでも登録 IOR と記録済みプロセスの待受を照合する。停止バッチは、接続プロパティを明示した Lua 混在リンクを両端が稼働している間に切断し、その後で RTC を終了する。

<a id="wsl2-corba-nameservice-check"></a>

### Windows と WSL2 の両方から名前サービスを確認する

既定の `--wsl2-rtc-system` は Windows と WSL2 からルートコンテキストの CORBA 呼び出しを実行し、同じ IOR が返るか確認する。TCP 2809 に接続できても、IOR の公開先に到達できなければ登録できない。実際の配備先を確認するには、両環境で omniORBpy と OpenRTM の Python バインディングを含む Python を使い、以下の接続先とディストリビューションを置き換える。PowerShell はリポジトリ直下で実行し、WSL の作業ディレクトリも同じチェックアウトに合わせる。

```powershell
$windowsNs = '172.22.0.1:2809'
$wslNs = $windowsNs
$probe = 'scripts/templates/wsl-runtime/check_naming.py'
$windowsIor = python $probe $windowsNs --probe-root
if ($LASTEXITCODE -ne 0 -or $windowsIor -notmatch '^IOR:') { throw 'Windows CORBA probe failed.' }
$wslIor = wsl -d Ubuntu -e python3 $probe $wslNs --probe-root
if ($LASTEXITCODE -ne 0 -or $wslIor -notmatch '^IOR:') { throw 'WSL2 CORBA probe failed.' }
if ($windowsIor -cne $wslIor) { throw 'NameService root IORs differ.' }
```

登録に失敗したら、名前サービスの待受ポートと IOR の公開アドレスを分けて確認する。Windows の `Get-NetTCPConnection -State Listen -LocalPort 2809` で所有者を確認し、実際の公開先が両環境から到達可能か調べる。既存サービスを利用できない場合、承認された検証では別の空きポート（例 `12839`）と専用のデータディレクトリで Windows の `omniNames` を起動できる。両環境から到達できる Windows IP を選び、`omniNames -start 12839 -always -datadir <専用ディレクトリ> -ORBendPoint giop:tcp:<WindowsIP>:12839 -ORBendPointPublish giop:tcp:<WindowsIP>:12839` のように明示する。2つの CORBA 確認が一致してから専用バッチを生成する。`--windows-ns`、`--wsl-ns` と配備側 `WSL_NAMESERVICE` を新しい接続先に揃える。元の設計に固定の接続先がある場合は専用配備コピーで値を合わせる。検証終了後は検証用 RTC を停止して登録解除を確認し、自分で起動した専用サービスを終了する。

### WSL2 の接続先と Python の配備変数

`rtcConf.corbaNameServers` に `${WSL_NAMESERVICE}` がある場合は、`--wsl-ns` と同じ接続先を `--bind "WSL_NAMESERVICE=<WSLから見た接続先>"` で渡す。生成器が値を照合し、確定 JSON は保存したまま生成設定に反映する。

Windows の PowerShell で次を実行する。Ubuntu は実際に使うディストリビューション名に置き換える。

```powershell
Get-NetIPAddress -AddressFamily IPv4 | Where-Object InterfaceAlias -Like 'vEthernet (WSL*'
wsl -d Ubuntu -e ip -4 route show default
wsl -d Ubuntu -e ip -4 addr show scope global
```

NAT 構成では Windows の WSL 用仮想アダプターの IPv4 と、WSL 内から見える既定ゲートウェイを照合する。WSL から到達できる Windows 側ネームサービスのアドレスを `--wsl-ns` に指定する。Windows と WSL で同じネームサービスに接続できることを確認する。 `--wsl-ip` には Windows から到達できる WSL 側の RTC 公開アドレスを指定する。ミラーモードなどでは実際に使える経路を確認して選ぶ。

Python 構成の配備変数の例は `--bind "PYTHON_EXECUTABLE=/usr/bin/python3"`、`--bind "OPENRTM_PYTHON_EXAMPLES_DIR=/usr/share/openrtm-2.1/components/python3"`、`--bind "WORKSPACE_ROOT=/mnt/c/rtc-work"`。確定設計が参照する変数だけを、実際の WSL パスに置き換えて渡す。

Windows では生成コマンドを PowerShell から実行する。Git Bash を使う場合は `MSYS_NO_PATHCONV=1 python scripts/generate_runtime_batches.py …` のように、コマンド単位で MSYS のパス変換を無効にする。

v2 バッチの名前コンテキストは既定で `rtcagent_<セッションID>.cxt`。既存の `codex_` コンテキストで起動したシステムを扱うときは元のバッチを使うか、`--context-prefix codex` を指定して再生成する。稼働中に接頭辞を変更すると、既存の登録や PID 記録を参照できなくなる。
