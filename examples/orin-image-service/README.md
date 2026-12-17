# N10-W02 ORiN2 画像取得サービス

`InspectionCapture.idl` を `omniidl -bpython InspectionCapture.idl` で生成し、生成物とこのディレクトリを Python の検索パスに置く。OpenRTM-aist Python は PR #353 のサービスポート相互運用機能を含む版を使う。

InspectionRTC の初期化時に次のように登録する。サービスの型は `ConveyorDemo::InspectionCapture` とする。

```python
from N10ImageServiceTransport import INTERFACE, N10ImageServiceTransportInit
import ConveyorDemo
import OpenRTM_aist as rtm

N10ImageServiceTransportInit(manager)
port = rtm.CorbaPort("capture")
consumer = rtm.CorbaConsumer(ConveyorDemo.InspectionCapture)
if not port.registerConsumer("capture", INTERFACE, consumer):
    raise RuntimeError("capture Consumer registration failed")
options = rtm.Properties()
options.setProperty("service.orin.backend", "cao")
if not port.setConsumerInterface("capture", INTERFACE, "orin2", options):
    raise RuntimeError("capture Consumer configuration failed")
# InspectionRTC に port を登録し、相手ポートを指定しないコネクタで接続する。
# 接続後に consumer._ptr().capture(work_id) で画像のバイト列を取得する。
```

CAO モードでは Windows、pywin32、登録済みの CAO Engine と Canon N10-W02 プロバイダを使う。カメラの接続オプションは起動環境の `N10_W02_CAO_OPTION` に設定する。取得アダプターは `IMAGE` を読み、バイト列を返す。画像形式の判定とデコードは呼び出し側で扱う。

模擬試験は同じ IDL 生成手順の後に `python check_mock.py` で実行する。

## InspectionRTC

`ConveyorInspection.idl` と `InspectionCapture.idl` の Python スタブを生成する。
`InspectionRTC.py` のデータポートは `inspect_job` と `inspection_result` で、サービス Consumer は `capture` を使う。
`CONVEYOR_CAMERA_BACKEND` に `cao` または `mock` を設定する。

`CONVEYOR_INSPECTION_DETECTOR` に画像検査を担当する Python 関数を `module:function` 形式で指定する。
関数には画像バイト列と作業 ID が渡り、合否、分類、信頼度、校正済みの仕分け座標 (x, y, z) を返す。
座標を確定できない場合、最後の要素は `None` とし、工程管理側は `position_valid=false` で仕分けを保留する。
画像デコード、検査基準、校正は現場の仕様に合わせて検査関数に実装する。
