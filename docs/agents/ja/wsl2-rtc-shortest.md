# WSL2 の RTC システムを設計・構築する最短手順

ユーザーが WSL2 を指定した場合、または WSL2 での実行に同意した場合に使う。**RTC プロセスは WSL2 内で動かし、Windows 上で稼働する名前サービスを共有する。** 対象は同型の CORBA データポートだけを接続する非循環の RTC 構成で、新規 RTC は Python または C++ とする。Windows ネイティブを指定された場合は [フェーズ13の Windows ネイティブ手順](runtime.md#windows-native-rtc-deployment)を使う。

Lua RTC を含む場合は [WSL2 の Lua 配備手順](runtime.md#wsl2-lua-rtc-deployment) を使う。

Java RTC を含む場合は [WSL2 の Java 手順](runtime.md#wsl2-java-rtc-deployment) を使う。

1. Windows PowerShell で `python scripts/preflight_environment.py --wsl2-rtc-system --distro Ubuntu --output work/preflight-inventory.json` を実行する。推奨された IP とパスを実環境で照合し、共有ネームサービスへの CORBA 到達性を Windows と WSL の両方から確認する。RTC カタログは `python scripts/refresh_rtc_catalog.py` で鮮度を確認し、一般・付属サンプルの両方を `python rtc_search.py <カタログ> <検索語> --brief` で検索する。
2. 既存・新規の区分、配備先、ポートと接続を v2 JSON に記録し、下記のコマンドで登録前の検証と登録後の読み戻し照合を行う。設計承認の前に、配備先ホストと実行プラットフォームを含むコンポーネント一覧、および応答言語を指定した Designer リンクを提示する。JSON のみで渡す条件と表示確認もゲート1に従う。
3. 確定設計を取得して再検証する。新規 RTC は WSL2 で `python3 scripts/generate_session_rtcs.py work/final-session.json` を実行して生成する。生成後に設計に沿って実装し、Python は配備先のインタープリターで `py_compile` と起動を伴わない import を確認する。C++ は実装後に生成済み CMake プロジェクトを再ビルドする。Builder が未準備の場合だけ [生成ガイド](generation.md) の準備節を参照する。既存 RTC は変更せず使う。
4. 確定 JSON は `work/final-session.json` に保存する。下の例で生成器に配備値を渡す。`rtcConf.corbaNameServers` の `${WSL_NAMESERVICE}` は生成時に解決され、定義済みの WSL 接続先と一致する場合にだけ採用される。解決結果は生成した `rtc.conf` に書かれ、確定 JSON の書き換えや配備用コピーは不要。ConsoleIn を使う場合だけ [停止モード](openrtm-samples.md#consolein-fifo-shutdown) を確認する。
5. 構築依頼では、承認済みの構成で起動前確認が通ったら生成先から `.\run_rtcs.bat` を実行する。登録・接続・受信値を確認し、稼働を維持する。ビルドのみ・起動不要の指定、および GUI 操作や実機の個別の承認条件は AGENTS.md に従う。停止・再起動の確認は依頼範囲に含まれる場合に行う。

### 登録・読み戻し・配備のコマンド例

公開可能な提案を Windows PowerShell から登録する例。登録レスポンスからはセッション情報だけを確認する。日本語の応答では読み戻しが通ってから `lang=ja` を付けた Designer リンクを提示する。ローカル版を指定された場合や機密を含む場合は AGENTS.md ゲート1に従う。

```powershell
$api = 'https://rt-session-server.rtsystem-designer-web.workers.dev/api/sessions'
python scripts/validate_session_v2.py work/session-proposal.json --register $api --lang ja --unique-id work/registered-proposal.json
```

登録時に `work/current_session_id.txt` に保存した ID を使い、承認後に同じ API から確定設計を取得する。登録時の設計から編集されていない場合は `--compare work/registered-proposal.json` を付ける。編集後の設計が承認された場合は比較を省き、取得した設計を使う。既存の出力ファイルは上書きしない。

```powershell
python scripts/validate_session_v2.py --fetch --api-base $api --output work/final-session.json --compare work/registered-proposal.json
```

以下は共有ネームサービスと Python サンプルを使う配備例。アドレス、ホスト名、パスは事前確認の結果に置き換え、設計にない変数は省く。

```powershell
$ns = '172.22.0.1:2809'
python scripts/generate_runtime_batches.py --session work/final-session.json --output build/system/scripts --distro Ubuntu --host WSL2-Ubuntu --windows-ns $ns --wsl-ns $ns --wsl-ip 172.22.7.26 --bind "WSL_NAMESERVICE=$ns" --bind 'PYTHON_EXECUTABLE=/usr/bin/python3' --bind 'OPENRTM_PYTHON_EXAMPLES_DIR=/usr/share/openrtm-2.1/components/python3' --bind 'WORKSPACE_ROOT=/mnt/c/rtc-work'
```

通常は事前確認の成否、必要ツールのバージョンと配備値、生成時の終了コード・警告・主要設定、受信結果だけを取得する。事前確認の JSON は PowerShell で変数に取り込み、`passed` と `checks[0].detail.recommended` など必要な項目を表示する。生成バッチの全文や `--plan` は調査に必要な箇所だけ読む。同じ設計、対象マシン、依存バージョンなら、確認済みのカタログ鮮度・サンプルの場所・環境情報を後続ターンでも使う。起動直前はネームサービスの到達性と現在の公開 IP など変動する前提を再確認する。

登録と読み戻しには Windows で同じ PowerShell HTTP クライアントを使用する。照合では Designer のノード・エッジ直下の `measured` と `selected` を省き、位置・ポート・接続・設定は比較する。
停止時は生成先の `logs/stop-timing.tsv` に RTC 別の登録解除待ちとプロセス終了待ちを記録する。WSL2 の Builder は `CUIRTCBUILDER_LIB_DIR` が未設定なら、ホーム配下の既定キャッシュをマニフェスト検証後に再利用する。


### RTC 構成を組み立てて生成する

[ConsoleIn → AddOffset → ConsoleOut の入力ひな形](../../../examples/local-designer/python-offset-composition.json) に、既存サンプルの指定、新規 Python RTC のポート・設定・実装要件、接続の例がある。既存サンプルの起動定義は、Python では `launch.deployment`、C++ では `launch.platforms.linux` を使う。新規 Python RTC の実行ファイルは `${PYTHON_EXECUTABLE}`、作業ディレクトリは `${WORKSPACE_ROOT}/build/generated/<RTC名>` とし、生成された Python ファイルを引数に指定する。

```powershell
python rtc_search.py catalog/openrtm_samples_catalog.json ConsoleIn --language Python --exact --fields launch
python scripts/make_session.py examples/local-designer/python-offset-composition.json work/session-proposal.json
```

設計承認後、WSL2 で `python3 scripts/generate_session_rtcs.py work/final-session.json` を実行する。新規 RTC のセマンティックプロファイル（`basicInfo`、`actions`、`configuration`、`dataPorts`、`language.kind`）、RTC.xml、CuiRtcBuilder の生成物を順に作る。プロファイルと XML だけを確認する場合は `--profiles-only` を指定する。既存の C++ 出力先を再利用する条件は下記を参照する。

事前確認は既定で要約を返す。詳細は `--detail` で表示する。バッチ生成時に IPv4 の `--wsl-ns` を指定していれば、`--wsl-ip auto` でその宛先への WSL の送信元 IPv4 を使える。Windows 側からの到達性は確認する。WSL の `--cd` にパスを渡す場合は、Windows の相対パスをそのまま使わず、例として PowerShell で `wsl -d Ubuntu -e wslpath -a "$((Resolve-Path .).Path)"` を実行して絶対 WSL パスへ変換する。

登録が成功して読み戻しだけ失敗した場合は、表示された ID と `work/registered-proposal.json` を使って `--api-base` だけを再実行する。起動バッチは登録確認が終わると戻り、RTC は稼働を維持する。起動・接続・活性化の成否と確認数は各バッチの最終行で確認する。

C++ を既定にするには `make_session.py` に `--language "C++"` を渡す。混在構成では入力 JSON のモジュールごとに `"language": "C++"` を設定できる。新規 C++ RTC のデプロイメント実行ファイルには `${WORKSPACE_ROOT}/build/generated/<RTC名>/build/src/<RTC名>Comp` を指定する。OpenRTM-aist が標準検索先にない場合は、生成時に `--cmake-prefix-path <OpenRTMのインストール先>` を付ける。生成コマンドは C++ のひな形をビルドし、実行ファイルをデプロイメントと照合する。C++ サンプルを使う場合は配備時に `--bind "OPENRTM_CPP_EXAMPLES_DIR=<WSL上のサンプル実行ファイルのディレクトリ>"` を渡す。

ソースからビルドした OpenRTM-aist とシステムパッケージが共存する場合は、対象の RTC ごとに `--env "offset:LD_LIBRARY_PATH=/home/<ユーザー>/rtc-agent-deps/openrtm/lib"` のようにライブラリの場所を指定する。ビルドと起動には同じ OpenRTM-aist を使う。

- `.\status_rtcs.bat` で RTC ごとの実行状態と実際の接続数を表示する。
- `.\set_config.bat offset offset 5` でコンポーネント ID が `offset` の RTC の、アクティブなコンフィギュレーションの `offset` を設定し、読み戻す。

### まとめ起動と計測ログ

- `.\run_rtcs.bat` は設計ハッシュと名前サービスを最初に1回確認し、起動・接続・活性化を順に行う。各段階の照合は個別バッチと同じで、失敗した段階で停止する。個別のライフサイクルバッチも使える。 `.\run_rtcs.bat --plan` は実行計画を `logs/run_rtcs.plan.txt` に保存する。
- C++ の生成・ビルドでは `<出力先>/logs/<RTC名>/timings.json` に Builder、CMake 構成、ビルド全体の秒数を記録する。Makefiles と Ninja ではコンパイル・リンクの各コマンドを `compiler-timings.tsv` に記録し、合計も JSON に表示する。並列時の合計は工程全体の経過時間と異なる。
- 同じ出力先で再実行すると、プロファイルと Builder 依存が一致する生成済みプロジェクトを使い、実装したソースを保持する。CMake はキャッシュと依存関係を使って増分ビルドする。Builder の入力が変わった場合は別の出力先を使う。比較計測では Linux 側と `/mnt/c` 側に別々の出力先を作り、各確定設計の実行ファイル参照を対応する出力先に合わせる。
- 事前確認のインベントリは `--output` で保存し、標準出力には既定の要約を返す。生成や実行の詳細は、問題が出たときに表示されたログの場所から確認する。
