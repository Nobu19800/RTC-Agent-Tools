# システムを別の環境で実行するための配布フォルダを作る

[English](en/packaging.md)

## 1. 配布先を指定する

RTSystemDesigner で設計を確定した後、Codex または Claude Code に配布先の OS、バージョン、CPU、ホストごとの役割を伝えます。例えば、次のように依頼します。

> 確定した設計を Windows x64 と Ubuntu 24.04 x64 に配布できるようにして。Ubuntu の Docker イメージも作れる構成にして。配布フォルダだけを使って起動・通信・停止を確認して。

複数マシンで動かす場合は、コンポーネントをどのホストで起動するかも伝えます。エージェントは設計と照合し、再配布できる成果物と依存ファイルを集めます。別途導入する依存は README に記載します。

## 2. 配布フォルダを確認する

エージェントは、確定した設計 JSON、README、実行・停止スクリプト、`rtc.conf`、コンポーネント設定、必要なモデルやデータを揃えます。README には対象環境、依存の版と入手先、起動順、名前サービス、確認結果を記載します。スクリプトは配布先へフォルダ全体をコピーしても動くよう、スクリプトの位置を基準にパスを解決します。

| Windows の RTC | 同梱するファイル |
| --- | --- |
| C++ | 対象 CPU 向けの Release 実行ファイルと、読み込みに必要な依存 DLL・プラグイン |
| Java | クラスファイルまたはアプリ JAR、依存 JAR、クラスパスを設定する起動スクリプト。必要な JDK／JRE と CORBA 設定は README に記載します。 |
| Python | ソースと `requirements.txt`。対象 Python 向けの OpenRTM-aist と omniORBpy の導入方法も記載します。 |
| Lua | ソース、`.rockspec`、Lua 本体、RTM-Lua、必要な Lua モジュール・DLL・IDL。起動スクリプトは同梱の `bin\lua.exe` を呼びます。 |

Ubuntu／WSL2 向けのインストールスクリプトは、取得できる依存を APT で導入し、残りは Git で取得して指定したタグまたはコミットからビルドします。Docker 用には、同じ導入手順を実行する Dockerfile と起動設定を含めます。

複数マシンの配布物は、例えば `hosts/windows-pc/` と `hosts/ubuntu-pc/` に分けます。それぞれに導入・起動・停止用のファイルと設定を置き、README に各 RTC の起動先、名前サービス、ホスト間の接続順を記載します。

## 3. 配布先で実行する

配布後の操作もエージェントに依頼できます。

> 配布フォルダを別の作業場所にコピーし、README に従って起動して。名前サービスの登録と接続、入力に対する出力、停止と登録解除を確認して。

Windows では配布 README に記載された `run.cmd` などを使います。Ubuntu／WSL2 では導入スクリプト（例 `bash install-ubuntu.sh`）の後に実行スクリプト（例 `bash run.sh`）を使います。Docker では配布フォルダからイメージを構築し、元の作業フォルダをマウントせずに起動します。実際のコマンド、権限、起動順は配布 README で確認してください。

## 検証用の配布フォルダと実行コマンド

以下は検証時に作成した `build/distribution-check/` の例です。配布ごとに実際のファイル一覧と起動順を、配布フォルダ内の README に記載します。

| 場所 | 同梱したファイル |
| --- | --- |
| ルート | `verify.py`、`requirements.txt`、`rtc.conf`、`run.cmd`、`run.sh`、`install-ubuntu.sh`、`openrtm-keyring.gpg`、`Dockerfile` |
| `windows/cpp/` | `RaspberryPiMouseSimulatorComp.exe`、`RTC122_vc14_x64.dll`、`ode.dll`、`drawstuff.dll` などの依存 DLL、`rtc.conf`、`RaspberryPiMouseSimulator.conf`、`test.csv`、`run.cmd` |
| `windows/java/` | `classes/` の AddOffset クラス、`lib/` の OpenRTM と ORB の JAR、`rtc.conf`、`run.cmd` |
| `windows/lua/` | `TimedLongLimiter.lua`、`limit.lua`、`timed-long-limiter-1.0-1.rockspec`、`bin/` の Lua 本体、`lua/` と `clibs/` のモジュール・依存、`rtc.conf`、`run.cmd` |

配布フォルダを開き、Windows では対象のコマンドを一つ実行します。C++ は `localhost:2809`、Java と Lua は `127.0.0.1:28137` の名前サービスを起動してから実行します。Java は対応 JDK の `JAVA_HOME` を設定します。Python の検証例は名前サービスを使いません。

```powershell
.\windows\cpp\run.cmd
.\windows\java\run.cmd
.\windows\lua\run.cmd
.\run.cmd
```

C++・Java・Lua のランチャーは RTC の終了まで動作します。別の端末から登録を `rtls` で確認し、必要に応じて `rtact` で活性化します。終了時は `rtdeact` と `rtexit` を使い、登録とプロセスの終了を確認します。Python の検証例では `Received: 42` と `Received: -17` が表示され、自動で終了します。

Ubuntu／WSL2 と Docker の検証例は、同じ配布フォルダを作業ディレクトリにして実行します。

```bash
# Ubuntu または WSL2
sudo bash install-ubuntu.sh
bash run.sh

# Docker
docker build -t rtc-distribution-check:local .
docker run --rm --network bridge rtc-distribution-check:local
```

検証例では Windows で C++・Java・Lua の登録と活性化を確認し、Python RTC 間のデータ送受信を Windows・WSL2・Docker で確認しました。複数マシン間の通信は、配布する構成ごとに検証します。

[動作マニュアル](operation-manual.md) · [エージェント向け配布手順](agents/ja/distribution.md)
