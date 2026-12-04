# Choreonoid と RTC を連携する

設計にはロボットモデル、制御 RTC、Choreonoid 内で起動する Python 入出力 RTC、配備先と名前サービスを記録する。制御 RTC の指令を Python RTC の InPort に接続し、計測が必要なら Python RTC の OutPort を制御 RTC または監視 RTC の InPort に接続する。入出力 RTC の起動と停止は Choreonoid に任せる。ライフサイクルバッチで同じ Python ファイルを別プロセスとして起動しない。

## Windows ネイティブでタンクを動かす

1. [ROBOMECH2026 の公式配布](https://github.com/OpenRTM/RTM_Tutorial/releases/tag/tutorial20260629)の `RTM_Tutorial.zip` から `choreonoid` を展開する。配布物には Choreonoid 2.4、両 OpenRTM プラグイン、組み込み Python 3.12.10 が含まれる。起動には同梱の `choreonoid.bat` と同じ Python 環境を使う。
2. 今回は日本語を含む展開先から直接起動すると異常終了し、同じフォルダを `subst` で ASCII のドライブに割り当てると起動できた。展開先を ASCII のパスにするか、空いているドライブ文字を使う。プロジェクトと PyRTC のパスも同じドライブ表記に揃える。
3. 同梱の `share/project/Tank.cnoid` をコピーし、Tank の子に `TankDrive` と `TankPyIo` を PyRTC として配置する。使用する制御経路に合わせて元のジョイスティックコントローラを置き換える。Windows 2.4 で WSL2 の最小プロジェクトを直接使用した際は読込直後に終了したため、配布版のタンクプロジェクトを土台にした。
4. AISTSimulator で開始し、`TankDrive0.tracks` → `TankPyIo0.tracks` の接続、指令に応じた移動、`rtls localhost:2809/` での両 RTC の登録を確認する。今回の速度指令は直進・旋回・停止の順に届き、停止指令の受信までに水平に約 1.62 m 移動した。
5. 停止時はシミュレーションとウィンドウを閉じた後、プロセス終了と名前サービスの状態を確認する。ウィンドウを閉じても残る場合は、この起動で所有を確認した Choreonoid と専用名前サービスだけを終了する。[配備ルール](runtime.md)

## Windows・Ubuntu・WSL2 の準備

- **Windows ネイティブ**では [OpenRTM の導入手順](install-runtime.md)に従い、OpenRTM-aist の C++ SDK・Python 版と対応する omniORB／omniORBpy を用意する。Choreonoid と両プラグインのアーキテクチャ、Visual Studio のツールセット、Qt、Python ABI を揃える。必要なら Choreonoid の構成時に `CHOREONOID_OMNIORB_DIR` に SDK の omniORB を指定する。
- **Ubuntu** では対象リリース向けの OpenRTM-aist C++ 開発パッケージ・Python 版、omniORB 開発ライブラリ、omniORBpy、Python 開発ヘッダー、NumPy を用意する。Qt・Boost 等は選定した Choreonoid リビジョンのビルド手順に従う。
- **WSL2** 内では Ubuntu と同じ手順で Linux バイナリをビルドし、WSLg 等で Choreonoid の画面が表示できることを確認する。Windows と名前サービスを共有する構成では、既存の [配備ルール](runtime.md)に従い、両側から CORBA で同じ登録を解決できることを確認する。

Choreonoid は `ENABLE_CORBA=ON`、`BUILD_CORBA_PLUGIN=ON`、`INSTALL_SDK=ON`、`ENABLE_PYTHON=ON` で構成・ビルドし、インストールする。選定版で PythonPlugin が別オプションなら有効にする。次に [OpenRTM プラグイン](https://github.com/OpenRTM/choreonoid-openrtm) と [OpenRTMPythonPlugin](https://github.com/Nobu19800/OpenRTMPythonPlugin) を別々に構成し、同じ Choreonoid にインストールする。各ソースに対して以下を実行する。パスは実際の CMake パッケージ設定ファイルがあるディレクトリを指定する。

```sh
cmake -S "<plugin-source>" -B "<plugin-build>" -DChoreonoid_DIR="<choreonoid-cmake-dir>" -DOpenRTM_DIR="<openrtm-cmake-dir>" -DCMAKE_BUILD_TYPE=Release
cmake --build "<plugin-build>" --config Release
cmake --install "<plugin-build>" --config Release
```

起動ログで両プラグインが読み込まれたことを確認する。Choreonoid の Python コンソールで `import cnoid.Body, OpenRTM_aist, RTC, omniORB` を確認し、成功した Choreonoid・両プラグイン・OpenRTM・Python の版またはコミットを記録する。[OpenRTM 公式ビルド手順](https://openrtm.org/ja/doc/developersguide/advanced_rt_system_programming/choreonoid_openrtm_plugin/)

### Ubuntu／WSL2 のパッケージ導入を確認する

講習会のパッケージ経路では、OpenRTM の対象 Ubuntu 向け APT リポジトリを設定し、Choreonoid 公式 PPA を追加する。インストール前に本体とプラグインの候補を確認し、同じ Choreonoid のメジャー・マイナー版を対象にした組み合わせを選ぶ。[講習会の事前準備](https://connpass.com/event/382874/)

```sh
sudo add-apt-repository ppa:choreonoid.org/stable
sudo apt update
apt-cache policy choreonoid choreonoid-corba choreonoid-openrtm choreonoid-openrtm-python
```

候補が揃えば `sudo apt install choreonoid choreonoid-openrtm choreonoid-openrtm-python` で導入する。WSL2 の Ubuntu 24.04 では、Choreonoid 2.5.0 と 2.4.0 向けプラグインの組み合わせは APT で導入できたが、起動時に両プラグインは読み込まれなかった。`dpkg -L <パッケージ名>` で配置先を調べ、`ldd <プラグインの.so>` で Choreonoid のライブラリ版を照合する。候補が揃わない場合は、本体と拡張を同じ SDK に揃えるソースビルドの手順を使う。

### WSL2 の起動確認

1. 本体と両プラグインの ABI を照合し、起動ログで OpenRTM と OpenRTMPython のロードを確認する。配布版 2.5 SDK に CORBA 拡張がなければ、同じ Choreonoid タグの CORBA 拡張をビルドしてから OpenRTM をリンクする。
2. OpenRTMPython のビルドで生成・コピーされる `OpenRTM_Python_plugin.py` と `EditRTC.py` を、実行する Choreonoid のプラグイン配下の `python/cnoid/` に導入する。ログに `KeyError: 'runManager'` が出た場合はスクリプトの配置と組み込み Python のインポートを確認する。
3. プロジェクトを開いて PyRTC の生成と名前サービス登録を確認し、シミュレーションを開始して入出力コールバックとデータを照合する。プラグインのロードだけではこの確認は完了しない。

WSLg で OpenGL コンテキスト生成に失敗した場合は、`QT_QPA_PLATFORM=xcb LIBGL_ALWAYS_SOFTWARE=1 GALLIUM_DRIVER=llvmpipe` を起動時に設定して再試行する。Choreonoid 2.5 のタンク GUI はこの設定で表示できた。

## Choreonoid 内で Python 入出力 RTC を起動する

1. Choreonoid に World を作り、その下に AISTSimulator、地面、ロボットの Body、RTSystem を置く。ロボット Body の子に **ファイル → 新規 → PyRTC** でアイテムを追加し、プロパティの **RTC module** に入出力 RTC の `.py` を指定する。
2. 例として Raspberry Pi マウスの `RaspberryPiMouseIo` に `velocity` InPort（`RTC::TimedVelocity2D`）を用意する。Python RTC で `setBody(self, body)` から対象リンクを取得し、`inputFromSimulator(self)` で最新指令を読み、モデルの車輪へ速度を設定する。計測を返す構成では `outputToSimulator(self)` でモデルの値を読み、設計で合意した型の OutPort へ送る。モデルのリンク名、駆動モード、単位は対象モデルと照合する。
3. 配備先の名前サービスを使用し、RTC List を更新して登録を確認する。RTC Diagram に RTC を追加し、制御 RTC の OutPort と `velocity` を接続する。計測ポートを定義した場合は戻り経路も接続する。外部制御 RTC は必要に応じて手動で活性化し、シミュレータ側の PyRTC の状態はシミュレーション開始後に確認する。
4. シミュレーションを開始し、指令でモデルが動くことと、計測を構成した場合は受信値がモデルの状態に追随することを確認する。プロジェクトを `.cnoid` として保存する。停止時はシミュレーションを停止し、Choreonoid の管理下で PyRTC を終了して登録解除を確認する。共有名前サービスは配備ルールに従って扱う。

[Choreonoid 入門の実習資料](https://www.openrtm.org/openrtm/sites/default/files/7113/Choreonoid%E5%85%A5%E9%96%80.pdf) · [Python 版マニュアル](https://openrtm.org/ja/content/choreonoid_openrtm_python_manual/) · [講習会案内](https://connpass.com/event/382874/)
