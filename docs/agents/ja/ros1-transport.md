# RTCとROS 1ノードの接続

## 設計と配備

- Designer v2ではROS 1ノードに `data.moduleKind: ros1` を設定する。配備先、ROS MasterのURL、トピック名、メッセージ型、方向を設計に記録する。登録後の読み戻しでもノード種別と接続を照合する。
- Python RTCではOpenRTM-aist Pythonの既存 `ROSTransport` を確認する。RTCのDataPortからノードにつなぐ場合は、必要な方向の型変換を使い、不足分だけ追加する。この経路では独立したAdapterは不要。配備先のPythonから `rosgraph`、`rospy`、`roslib`、`genpy` と対象のROS 1メッセージをインポートできるか先に確認する。
- 複数ホストでは、配備先からROS Masterへ到達できることに加え、各参加ホストが相手の通知するXML-RPCとTCPROSのアドレス・ポートへ到達できることを確認する。WSL2のNATを使う場合も、戻りの経路まで検証する。

## myAGV 2023 Jetson Nanoの確認例

1. 本体の搭載済みROS 1 Noetic版 `myagv_odometry_node` をそのまま使う。使用する実行ファイルと起動設定を確認し、同じシリアルポートを開く別のドライバがあれば起動前に切り分ける。
2. 走行指令を送らずに起動し、`/cmd_vel` の購読、`/odom` のパブリッシャー検出、実メッセージの受信を個別に確認する。確認した搭載版は初回200件をジャイロ校正に使う。初回配信は実測で約15秒後だったため、同じ版ではまず30秒程度観測する。
3. アダプタなしの構成では `RTC::TimedVelocity2D` を `geometry_msgs/Twist` に変換して `/cmd_vel` に送り、`/odom` の `nav_msgs/Odometry` を `ConveyorDemo::AgvOdometry` に変換する。既存 [型変換](../../../examples/conveyor-demo/ConveyorRos1Serializers.py) と [接続設定](../../../examples/conveyor-demo/connect_transports.py) を参照する。工程管理RTCは `CONVEYOR_ROS_VERSION=1` で型変換を登録し、接続設定は `--ros-version 1` を選ぶ。RTC側で `ROSTransport` の読み込みも確認する。
4. ROS 1側だけの確認と、配備先のRTCを含む通しの確認を区別する。通しの確認ではRTCまで届いた `/odom` の実データと、ROS 1ノード側まで届いたゼロ指令を確かめる。実機の駆動は別途指示がある場合に行う。
5. 駆動を検証する場合は、指令値と速度報告を記録し、ゼロ指令後に停止を確認する。距離精度は停止後の `/odom` の変位と床上の実測を照合する。平均も必要な場合は速度サンプルか合計と件数を保存する。
