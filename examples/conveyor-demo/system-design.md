# COBOTTAコンベアシステム 改訂設計案

実機連動モードの配備構成。対象は、Calcの作業指示からmyAGVの送り、N10-W02による検査、COBOTTAによる集荷、実績記録まで。箱庭の3Dビューアは実機の工程に同期して独立した物理シミュレーションを行う。

## コンポーネントと接続

```mermaid
flowchart LR
  subgraph WSL["WSL2（NAT）"]
    Calc["Calc ＋ OOoCalcControl（RTC）"]
    PM["ConveyorProcessManager（RTC）"]
    Hako["ConveyorPlant（箱庭アセット）＋ MuJoCo 3D"]
  end
  subgraph Win["Windows"]
    Insp["InspectionRTC（RTC）"]
    Sort["CobottaSortRTC（RTC）"]
    Camera["Canon N10-W02（ORiN2 CAOプロバイダ）"]
    Arm["DENSO RC8（ORiN2 CAOプロバイダ）"]
  end
  subgraph AGV["myAGV本体・ROS 1 Noetic"]
    Driver["メーカー版 myagv_odometry_node（ROSノード）"]
  end
  PM <-->|SpreadSheet サービス| Calc
  PM <-->|検査指示・結果／CORBA DataPort| Insp
  PM <-->|仕分け指示・結果／CORBA DataPort| Sort
  Insp -->|InspectionCapture サービス| Camera
  Sort -->|JARA_ARM Common・Middle／ハンド操作| Arm
  PM -->|cmd_vel／WireGuard| Driver
  Driver -->|odom／WireGuard| PM
  PM <-->|共有メモリ PDU| Hako
  PM -.->|開始・走行量・停止の表示同期| Hako
  Sort -.->|物品番号ごとの把持開始イベント| Hako
```

## 当初設計から反映した変更

| 項目 | 改訂内容 |
| --- | --- |
| myAGV | ROS 1 Noeticのメーカー版ノードに直接接続する。工程管理RTCのDataPortをROSTransportと独自シリアライザで `/cmd_vel`（`geometry_msgs/Twist`）、`/odom`（`nav_msgs/Odometry`）に接続する。 |
| Calc | WSL2上の実LibreOffice CalcとOOoCalcControlを使用する。新規ブックの「指示」A2は空欄、C2は3。作業IDの入力で開始し、「実績」シートに完了数や中断時の結果を残す。 |
| 複数個の搬送 | 数量1〜3を扱う。1個目の送りは12 cm、2・3個目は各6 cm。設定速度は0.06 m/s。各送りで停止をオドメトリから確認してから検査する。 |
| 画像検査 | カメラ画像から40 × 20 × 15 mmのワークを検出し、校正によりWork0の座標へ変換する。把持対象が許可範囲外の場合は仕分け動作へ進まない。 |
| COBOTTA | 把持側のアプローチはZ＝205 mm、移載側の退避高さはZ＝215 mm。指示内の物品番号で3つの教示済み集荷位置を切り替える。把持点は1、解放点は0。実機設定速度は50%。 |
| 箱庭 | 3個をベルト上に概略配置し、myAGVの移動量で搬送を同期する。アームは教示済み待機姿勢から始め、実機の把持開始イベントで仮想ワークの把持・移載を開始する。把持後の仮想ワークの挙動はMuJoCoが計算し、Calcの実績は実機側の仕分け結果で確定する。 |

## VPNとその他の通信経路

| 経路 | 設定 |
| --- | --- |
| WireGuard | WSL2はNATを維持。トンネル内はWSL2が `10.203.77.1`、myAGVが `10.203.77.2`。WSL2からmyAGVのLAN側 `192.168.0.3:51829/UDP` へ接続する。各ピアの許可経路は相手のトンネルIPのみ（/32）。 |
| ROS 1 | ROSマスターはmyAGVの `http://10.203.77.2:11329`。両ホストの `ROS_IP` はそれぞれのWireGuardアドレスを使う。トピックのTCPROS接続は各ノードが通知するポートを使うため、マスターへの到達に加えて双方向のノード接続が必要。 |
| Windows ↔ WSL2 | CORBAはWSL2 NAT側の経路を使う。名前サービスはWSL2のTCP 2820、工程管理RTCはWSL2のTCP 36223、検査・仕分けRTCはWindowsのWSL向けIPのTCP 36222。起動ごとに現在のRTC参照を名前サービスから解決し、接続を張り直す。 |
| Windows ↔ ORiN機器 | N10-W02は `192.168.0.90`、RC8は `192.168.0.1`。Windows上の各RTCがORiN2経由で接続する。 |
| 箱庭 | PDUはWSL2内の共有メモリ。ビューア同期用のイベントはWindowsとWSL2で共有する実行ディレクトリを経由する。 |
| myAGVの起動管理 | Windowsから専用SSH公開鍵認証でmyAGVのLAN側へ接続する。鍵本体は配備先で管理する。 |

## 作業順序と起動・停止

1. セッションごとにIDLバインディング、名前サービス、箱庭の共有メモリと3Dビューアを準備し、WireGuardとROS 1の接続を確認する。
2. メーカー版ノードの静止時オドメトリを確認し、Calc、検査、仕分けを現在のRTC参照で接続する。CalcのA2を空欄にして入力を待つ。
3. ID入力後、各物品について送り・停止、検出、把持、指定集荷位置への配置、待機復帰の順に処理する。完了数をCalcへ記録する。
4. 通常停止は作業完了後に行い、実績を保存して、この実行で起動したCalc、RTC、ビューア、ROSノード・マスターを終了する。

一括起動・停止の入口は [ConveyorSystem.ps1](ConveyorSystem.ps1)。実機で報告された作業完了と、一括起動・停止スクリプトの確認状況は別で、後者は構文確認済み。今回の設計更新では追加の起動・実機試験を行っていない。
