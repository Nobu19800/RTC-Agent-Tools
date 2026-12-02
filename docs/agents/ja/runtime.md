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

確定済み v2 JSON が既存・新規 RTC のみの非循環構成で、同型ポートか承認済みの独自シリアライザでデータポートを接続し、Windows 側の稼働中のネームサービスを共有する場合は、この手順を既定とする。ユーザーが「詳細手順で確認して」などと指示した場合は、生成・設定・復旧の確認を含む [フェーズ13の詳細手順](#phase-13-generate-rtc-lifecycle-batch-files) と [検証ガイド](verification.md) に従う。最短手順で扱えない構成や不具合は、該当箇所の詳細手順を参照する。設計確定と実行・GUI 操作の許可条件はどちらの手順でも適用する。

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
