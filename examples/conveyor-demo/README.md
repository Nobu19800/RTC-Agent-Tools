# 搬送・検査・仕分けデモの実装

| ファイル | 役割 |
| --- | --- |
| ConveyorProcessManager.py | Calc の指示を読み、仮想搬送、AGV 到着確認、検査、仕分け、実績記録を順に進める |
| ConveyorPlant.py | 既存 MuJoCo セルのベルトと箱を使用し、箱庭 PDU で搬送指令と到着情報を交換する |
| ConveyorSerializers.py | 箱庭の固定長 PDU と ROS 2 の Twist・Odometry の型変換 |
| CobottaSortRTC.py | Windows で JARA_ARM Common・Middle を OrinArmServiceTransport に接続し、仕分け処理へ渡す |
| run_rtc.py / connect_transports.py | RTC の起動入口と単一ポートの接続・照合・切断 |

工程管理と仕分け RTC の実装言語は Python。検査 RTC と同じ IDL バインディングを利用する。OpenRTM-aist Python はサービス相互運用対応版を用意する。工程管理側は ROS2Transport と Python の箱庭通信プラグインを読み込む。工程管理から既存 OOoCalcControl へのサービスと、検査・仕分け RTC への DataPort は設計図どおりの通常の CORBA 接続を使用する。

IDL の生成にはこのディレクトリと隣の orin-image-service をインクルードパスに指定し、InspectionCapture.idl、ConveyorInspection.idl、ConveyorDemoTypes.idl を生成する。Calc は OOoRTCs の SpreadSheet.idl、COBOTTA は OpenRTM-aist の JARA_ARM IDL を生成する。各実行先の検索パスにバインディングを追加する。

箱庭のプラントと工程管理は同じ HAKO_CONFIG_PATH を参照する。ConveyorPlant.py は CONVEYOR_COOKBOOK_RECIPE の cell.py を読み込む。コンベア側のチャネル・固定長レイアウトは pdutypes.json と pdu_contract.py で定義する。外部プロセス側の hakopy 初期化と共有メモリの準備は配備環境に合わせる。

工程管理の Calc シートは「指示」A:D と「実績」A:E を使用し、2行目から読み書きする。この実装は1作業1個を処理する。AGV はメーカーの myagv_odometry_node の /cmd_vel と /odom を使う。固定直線の距離と速度は CONVEYOR_AGV_DISTANCE_M と CONVEYOR_AGV_SPEED_MPS で指定する。オドメトリで到着と停止を判定するため、初期姿勢・基準点と受け渡し位置の照合が必要となる。

検査側は CONVEYOR_INSPECTION_DETECTOR、仕分け側は CONVEYOR_SORT_ROUTINE で機器・工程固有の処理を指定する。仕分け関数は common、middle、SortJob を受け、成功の真偽値と診断文字列を返す。COBOTTA のハンド操作とティーチング点は、この関数に機器仕様を反映してから動作確認する。

実機との接続と動作は未検証。実機なしの統合試験は下記を参照。

## RTC 間の接続

| 送信側／Consumer | 受信側／Provider | インターフェース |
| --- | --- | --- |
| ConveyorProcessManager.SpreadSheet | OOoCalcControl.SpreadSheet | CORBA サービス |
| ConveyorProcessManager.inspect_job | InspectionRTC.inspect_job | CORBA DataPort |
| InspectionRTC.inspection_result | ConveyorProcessManager.inspection_result | CORBA DataPort |
| ConveyorProcessManager.sort_job | CobottaSortRTC.sort_job | CORBA DataPort |
| CobottaSortRTC.sort_result | ConveyorProcessManager.sort_result | CORBA DataPort |

箱庭アセット登録と共有 PDU 領域の準備後に工程管理 RTC を起動し、外部プロセスとして同じ領域に参加する。ROS 2 の接続設定は Fast RTPS のキーを使用する。対応する ROS 2 ドメインと RMW を配備先で揃える。単一ポート接続を作成し、通常の CORBA 接続を張ってから、各 RTC を活性化する。

## 40 × 20 × 15 mm ワークの把持

`CONVEYOR_SORT_ROUTINE=CobottaRectangularPick:run` を仕分け RTC に指定すると、校正済みの固定姿勢でワークの短辺（20 mm）を挟む。把持・解放に使うハンドの教示点は RC8 側に登録する。移動は既存の JARA_ARM Middle、ハンドは RC8 の Controller.Execute を使用する。把持と解放をそれぞれハンドの状態で確認する。

`CONVEYOR_PICK_CALIBRATION` にはセルごとの JSON を指定する。検査 RTC の仕分け座標は、Work0 におけるワーク中心のメートル値とする。ワークの向きは治具で再現し、グリッパーの開閉軸を短辺方向に合わせる。

| キー | 設定 |
| --- | --- |
| `pick_center_min_m`, `pick_center_max_m` | ワーク中心を許容する直方体の対角点 |
| `center_to_tcp_m` | ワーク中心から Tool0 の把持時の TCP へのオフセット |
| `ready_tcp_m`, `accept_tcp_m`, `reject_tcp_m` | 待機・合格品・不合格品の教示位置 |
| `tcp_rotation`, `figure` | 全教示位置に共通する3×3姿勢行列とアーム形態の指定 |
| `clearance_m`, `position_tolerance_m`, `timeout_s`, `arm_speed_percent` | 退避高さ、到達判定、待ち時間、移動速度 |
| `finger_axis`, `release_opening_m` | `workpiece_short_side` と校正済みの解放時開口 |
| `grip_point`, `release_point` | 把持力などを教示したハンド点と解放点の番号 |

移動前に待機姿勢とハンド状態を照合する。移動は教示済み姿勢のまま鉛直に退避してから移載し、位置の読み戻しを待つ。写真からは教示位置、TCP オフセット、把持力、干渉のない経路を確定できないため、実機セル用の数値は配備設定で与える。

## 実機なしのピッキング確認

WSL2 の箱庭 Foundation と MuJoCo の環境で、CONVEYOR_COOKBOOK_RECIPE を既存 cookbook の recipes/conveyor-pick に設定して `python3 simulate_compact_pick.py` を実行する。`--view` を追加すると計算後に 3D 再生する。レシピの一時コピーでワークを 40 × 20 × 15 mm に変更し、既存モデルと同じ仮定の質量 12 g を使う。これは仮想コンベアと6軸アームの単体試験である。確認対象は把持、持ち上げ、配置、速度上限で、PDU は既存の Picker.tcp を使用する。

## 4 RTC の統合模擬試験

`check_simulated_workflow.sh` は工程管理、InspectionRTC、CobottaSortRTC を実際の OpenRTM ポートで接続し、MuJoCo のコンベアで到着を検出する。配送中の速度とオドメトリ、画像取得、アーム応答は試験用の模擬実装で処理する。PDU は同じ固定長仕様で符号化・復号する。

WSL2 で CONVEYOR_COOKBOOK_RECIPE、CONVEYOR_OPENRTM_DEPS、CONVEYOR_CALC_IDL を、それぞれ cookbook の recipes/conveyor-pick、相互運用対応 OpenRTM の配置先、OOoRTCs の SpreadSheet.idl の絶対パスに設定する。bash check_simulated_workflow.sh で試験できる。

既定はメモリ内の Calc サービスを使う。起動済みの OOoCalcControl と専用の試験ブックを使う場合は、--calc-uri で RTC の名前サービス URI を指定する。試験ブックは「指示」の2行目に一意の作業 ID、品種、数量1、未処理状態を入力し、「実績」シートを用意する。このモードは実績セルに書き込む。

### 実際の Calc と箱庭共有メモリを使う試験

WSL2 に LibreOffice Calc、Python UNO、omniORB の Python バインディングを用意する。OOoRTCs のリビジョン `f2777f176d093207d76770d64e79a7368f9925b4` の試験用チェックアウトに `ooocalc-spreadsheet.patch` を適用する。このパッチはセル検索の参照先と、セルへの書き込み後にサービスが返す例外を修正する。OOoRTCs の依存である `rtctree` も Python からインポートできるようにする。

共通の環境変数に加え、`CONVEYOR_OOORTCS` にパッチ適用済みチェックアウト、`CONVEYOR_RESULT_ODS` に保存する新規 ODS の絶対パスを設定する。

```bash
ORBnativeCharCodeSet=UTF-8 bash check_simulated_workflow.sh --real-calc --native-pdu
```

試験専用のヘッドレス Calc に OOoCalcControl を接続する。コンベアは別プロセスの箱庭アセットとして起動し、工程管理との入出力を試験専用の mmap 領域で交換する。試験ハーネスは PDU の符号化・復号に本番と同じレイアウトを使い、入出力には hakopy を直接使う。試験後の ODS では「指示」D2 が「完了」、「実績」A2:C2 が `work-1 / 合格 / 1` となる。

`CONVEYOR_LIVE_VIEW=1` と `--interactive` を加えると、Calc とライブ MuJoCo ビューアが開く。「指示」A2 に作業 ID を入力すると搬送を開始する。検査後、仕分け RTC が共有メモリ PDU で模擬アームに指示する。3D モデルで指を閉じ、ワークを持ち上げ、トレイの判定別の位置へ置く。把持中はワークをグリッパーの軌道に追従させる。配置後の座標が許容範囲に収まると仕分け RTC に完了を返し、Calc に実績を記録する。


## 実機と箱庭を併用する1件試験の起動順

1. myAGVを初期位置に戻して荷台にワークを置く。COBOTTAの教示済み待機姿勢、空のハンド、RC8エラー0を読み戻す。指示欄が空の試験専用Calcブックを用意する。
2. WSL2をNATのまま、WireGuardの `10.203.77.1`（WSL2）と `10.203.77.2`（myAGV）が相互に到達できることを確認する。myAGVではNoeticのみを読み込み、`ROS_IP=10.203.77.2`、`ROS_MASTER_URI=http://10.203.77.2:11329` で `roscore -p 11329` を起動する。WSL2では同じマスターURLと `ROS_IP=10.203.77.1` を指定する。
3. WSL2で箱庭Foundationを有効にする。上の共有メモリ試験と同じ方式で試験専用のmmap領域を用意し、`HAKO_CONFIG_PATH` と `CONVEYOR_COOKBOOK_RECIPE` を指定して `python3 ConveyorPlant.py` を起動する。アセットの待機を確認してから、同じ環境で `hako-cmd start` を実行する。
4. WSL2で `python3 run_rtc.py manager` を起動する。上記IDL生成先、サービス相互運用版OpenRTM、HakoniwaTransport、ROSTransport、および導入済み `~/rtc-agent-deps/noetic-python` をPython検索パスに含める。起動時に以下を設定する。
   
   ```bash
   export CONVEYOR_ROS_VERSION=1 CONVEYOR_AGV_DISTANCE_M=0.12
   export CONVEYOR_AGV_STOP_DISTANCE_M=0.106 CONVEYOR_AGV_SPEED_MPS=0.06
   export CONVEYOR_SORT_TIMEOUT_S=900
   ```

5. Windowsで `python run_rtc.py inspection` と `python run_rtc.py sort` を起動する。同じネームサービスを参照し、生成済みIDLと各サービスプラグインをPython検索パスに含める。検査側は `CONVEYOR_CAMERA_BACKEND=cao`、`N10_W02_CAO_OPTION=Server=192.168.0.90`、`CONVEYOR_INSPECTION_DETECTOR=N10PinkWorkpiece:inspect`、`CONVEYOR_IMAGE_WORK0_CALIBRATION` に校正JSONのパスを指定する。仕分け側は `CONVEYOR_ARM_BACKEND=cao`、`RC8_HOST=192.168.0.1`、`CONVEYOR_SORT_ROUTINE=CobottaRectangularPick:run`、`CONVEYOR_PICK_CALIBRATION` に実機校正JSONのパスを指定する。前回実機で使用した速度引数修正済みのORiN2プラグインを使う。
6. 実OOoCalcControlの `SpreadSheet` と工程管理RTCを接続し、「RTC間の接続」の4本のDataPortも接続する。工程管理RTCには `python3 connect_transports.py connect <RTCの名前サービスURI> --ros-version 1` で箱庭とROSの端点を接続し、同じ引数で `check` を実行する。WindowsとWSL2の各DataPortは、接続結果と実際のリスナーを確認する。
7. 現地安全確認後、myAGVでメーカー版 `~/myagv_ros/devel/lib/myagv_odometry/myagv_odometry_node` をNoeticとVPNの設定で起動する。別マスターや別の速度配信元がないこと、工程管理RTCの速度ポートが唯一の配信元であること、オドメトリが更新され静止速度であることを確認する。空の指示欄を維持したままRTCを活性化する。仕分けプロセスは実動作を許可する場合に `CONVEYOR_ARM_ALLOW_MOTION=true` で起動する。
8. Calcの「指示」2行目に一意なID、品種、数量1、未処理を入力する。箱庭到着、myAGVの前進距離と速度ゼロ、Work0の検出座標、仕分け結果1個を順に照合する。「指示」D2の完了と「実績」A2:E2を読み戻す。異常時は追加指示を入れず、機器の停止を確認する。
9. 工程管理RTCを非活性化して速度ゼロを確認し、myAGVドライバを終了する。COBOTTAの待機姿勢、停止、サーボOFFを読み戻してから仕分け・検査RTCを終了する。Calcブックを保存し、この試験で起動した箱庭・Calc・ROSマスターを終了する。

この起動順での実機一連試験は未実施。既存の `check_simulated_workflow.sh` は箱庭・実Calcの確認に使用でき、実機起動の代用には使用しない。


### 数量3の作業指示

「指示」のC列を `3` に設定してからA列に作業IDを入力する。箱庭の搬送開始は1件につき1回。myAGVの最初の送りは12 cm、以降の送りは6 cmとし、6 cm送りの停止指令は既定で4.6 cmに達した時点で出す。必要に応じて `CONVEYOR_AGV_FEED_DISTANCE_M` と `CONVEYOR_AGV_FEED_STOP_DISTANCE_M` で指定する。各回、停止を確認してから検査し、仕分けRTCの待機復帰を含む完了応答を受けて次の送りに進む。「実績」のC列に配置済みの合計数を記録する。途中で中断した場合は「保留」にし、配置済み数と中断した物品番号を記録する。


### 箱庭ビューアを実機工程に追従させる

試験ごとにWindowsとWSL2から参照できる空のディレクトリを用意する。工程管理RTCと箱庭プラントに `CONVEYOR_LIVE_SYNC=1` を指定する。工程管理RTCには `CONVEYOR_LIVE_MOTION_DIR` としてそのWSL2パスを、Windowsの仕分けRTCには同じ場所のWindowsパスを指定する。

WSL2で `python3 ConveyorPlant.py --view --live-motion-dir <WSL2側パス> --arm-calibration <校正JSONのWSL2側パス>` を起動する。校正JSONの `ready_joints_deg` をモデルの初期姿勢に使う。以降の動作はシミュレータ内の軌跡で行うため、別途ORiN2の関節読み取りプロセスを起動する必要はない。

ベルト上の3個は、把持位置から逆算した概算の送り距離12、18、24 cmに対応する位置に並ぶ。把持開始前の箱はmyAGVの実測移動量でベルト上を進む。COBOTTAが各個の動作を始めると、MuJoCoのアームがシミュレータ内の待機姿勢から独自の目標軌跡で把持・搬送・解放する。把持開始後の箱は自由物体で、指との接触・摩擦と重力で動く。仮想物品の落下や取り逃しは、実機の制御やCalcの実績判定には影響しない。

### Windowsから実機連動構成を一括で起動・停止する

ワークスペースの `RTSD` で以下を実行する。起動側のPowerShellは開いたままにし、停止は別のPowerShellから同じ場所で実行する。

```powershell
.\RTC-Agent-Tools\examples\conveyor-demo\ConveyorSystem.ps1 -Action Start
.\RTC-Agent-Tools\examples\conveyor-demo\ConveyorSystem.ps1 -Action Stop
```

起動には前回と同じWSL2の箱庭・OpenRTM・ROS 1クライアント・LibreOffice環境、WindowsのORiN2と速度引数を修正済みのOpenRTM Python、myAGVのNoetic環境と登録済みSSH鍵を使う。既定のWSLディストリビューションやWindowsのランタイム配置が異なる場合は、起動時に `-Distro`、`-WindowsOpenRtm`、`-WindowsPython` で指定できる。WireGuardは既存の鍵と設定を使い、この起動で作成したインターフェースは停止時に削除する。

起動後の新規Calcブックは数量3、指示IDは空欄。PowerShellに `Ready` が表示された後、現地で初期配置を確認して「指示」のA2に作業IDを入力する。myAGVの送りは最初が12 cm、以降は6 cmずつ。COBOTTAは校正ファイルの50%設定と3つの教示位置を使う。箱庭の3Dビューアでは搬送とピッキングの開始が実機の工程に同期する。

通常は作業完了を確認してから `Stop` を実行する。停止処理は新規指示の受付を止め、処理に使ったRTCとドライバ、Calcおよびビューアを閉じる。作業IDを入力したブックは `work/conveyor-design/.live-conveyor/<実行ID>/results.ods` に保存される。同じ実行ディレクトリに起動・停止のログが残る。停止完了を確認できなかった場合は、ログに示された未終了プロセスと機器の状態を確認する。
