# RT ミドルウェア講習会のサンプルを使う

講習会の構成、RTC、資料を使うときにこのページを参照する。環境の事前確認と設計承認は通常のワークフローに従う。

## サンプルを選ぶ

[RTM_Tutorial](https://github.com/OpenRTM/RTM_Tutorial) の対象リリースを特定する。以下のパスは [ROBOMECH2026 の RTM_Tutorial.zip](https://github.com/OpenRTM/RTM_Tutorial/releases/tag/tutorial20260629) 内の `RTM_Tutorial/` からの相対パスである。実習の説明は `WEBpage/`、プロファイルとソースは `sample/` を確認する。既存 RTC として使う候補は `RTC.xml` と実装から言語・ポートの型と方向・起動方法を確認し、使用したリリースを設計に記録する。[既存 RTC の扱い](openrtm-samples.md)

## Raspberry Pi マウス

- **スタンドアロンシミュレータ**では `RaspberryPiMouseSimulator` を使う。Ubuntu／WSL2 でソースからビルドする場合、講習会資料は `premake4` と `freeglut3-dev` を案内している。`script/install_raspimouse_simulator.sh` の取得先、ビルド対象、インストール先を確認し、対象環境で使える手順を選ぶ。
- **Choreonoid** ではロボット Body の子に `sample/RaspberryPiMouseIo` の Python 入出力 RTC を PyRTC として配置する。例では `RobotController.out` を `RaspberryPiMouseIo.velocity`（`RTC::TimedVelocity2D`）に接続する。赤外線センサー値も使う設計では `ir_sensor` からコントローラの `in` へ `RTC::TimedShortSeq` を返す。対象モデルのリンク名と使用するサンプルの実装を照合する。[Choreonoid の設定](choreonoid.md)
- **実機**では、実機用 RTC と実行ホストを選び、設計に配備先を記載する。実機の起動・操作はユーザーの承認範囲で行う。[配備と名前サービス](runtime.md)

### RaspberryPiMouseSimulator の起動と停止

- **Windows** では `EXE/` にある `RaspberryPiMouseSimulatorComp.exe` と対応 DLL を揃え、同じフォルダを作業ディレクトリにする。`-f rtc.conf` を指定し、そこから参照される `RaspberryPiMouseSimulator.conf` と `test.csv` を同じ場所に置く。既定の名前サービスを使う例は `.\RaspberryPiMouseSimulatorComp.exe -f rtc.conf -o corba.nameservers:localhost:2809` である。
- **Ubuntu／WSL2** では講習会スクリプトが ODE 0.13 と drawstuff をビルドし、取得した RTC ソースを CMake の `ODE_DIRECTORIY` で構成する。同じ版と構成を使う場合はソースのリビジョンと設定ファイルの出所を記録する。`ldd` でリンク先を確認し、ビルド出力の作業ディレクトリに `drawstuff/`、設定ファイル、`test.csv` を置く。GUI は対象環境のディスプレイで確認する。
- `rtls` で登録を確認し、`rtcat -l` で実際のポートを照合する。制御 RTC を `target_velocity_in` に接続し、シミュレータを活性化して画面と `current_pose_out` で移動を確認する。停止時は `rtdeact` と `rtexit` の後、登録解除と drawstuff を含む実行プロセスの終了を個別に確認する。[配備と停止](runtime.md)

## myCobot 280 のサービス接続

`sample/ArmController/RTC.xml` にある Required の `JARA_ARM::ManipulatorCommonInterface_Middle` と `JARA_ARM::ManipulatorCommonInterface_Common` を確認する。接続先の Provided とインターフェース名・型・IDL を照合する。シミュレーションでは `choreonoid/myCobot280Sample/myCobot280Sample.cnoid` を使い、ロボット Body の子にある `myCobot280Io`（PyRTC）と ArmController を接続する。実機に配備する場合は myCobotRTC の実際の実行先とシリアルポートを確認する。[サービス付き RTC の生成](generation.md)

## Processing の可視化と OpenCV の画像処理

- **drawGraph** は `sample/drawGraph/RTC.xml` を使用し、`in` に `RTC::TimedPose2D` を入力する。講習会例で必要な OpenRTMUtil は配布元・対応版を確認して Processing スケッチブックの `libraries/` に配置し、`grafica` も追加する。対象環境でスケッチをビルドし、既知の姿勢を送ってプロットと照合する。[Processing 導入・生成](processing-rtc.md)
- **CircleTracking** は `sample/CircleTracking/RTC.xml` と CMake 設定を確認する。入力 `image_in` は `RTC::CameraImage`、出力 `image_out` は `Img::CameraImage` なので、接続先も個別に照合する。OpenCV をビルドに組み込み、円がある既知画像で検出と `velocity_out` を確認する。[実装](implementation.md) · [動作検証](verification.md)

## RTS プロファイルと Calc

- 講習会で使う保存済み RTS プロファイル XML から構成を復元する場合は、先に RTC を起動し、名前サービスと登録名を照合する。接続には `rtresurrect <RTS.xml>`、活性化には `rtstart <RTS.xml>` を使い、接続と状態を確認する。Designer v2 JSON を使う構成は、承認済みセッションと通常の配備手順を使う。[起動・停止手順](runtime.md)
- `OOoCalcControl` では、RTC の出力が設計で指定したセルに書き込まれることと、セルの編集値が別の RTC の入力に届くことを別々に確かめる。セルの自動移動を指定した場合は、入力を複数回送り、書き込み先の移動も確認する。[動的ポートと Calc](dynamic-rtc-ports.md)
