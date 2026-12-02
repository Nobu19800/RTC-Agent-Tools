# OpenRTM 付属サンプルの選択と起動

[AGENTS.md](../../../AGENTS.md) から参照する手順である。

## 設計時

定期更新される `catalog/rtc_catalog.json` と、個別に管理する [openrtm_samples_catalog.json](../../../catalog/openrtm_samples_catalog.json) の双方を検索する。たとえば Python 版の ConsoleIn を探すには、RTC-Agent-Tools のルートで次を実行する。

```powershell
python rtc_search.py catalog/openrtm_samples_catalog.json "ConsoleIn Python" --json
```

検索は部分一致である。結果の `componentName` と `language` を照合する。Designer では **モジュール追加 → カタログ読込（RTC・OpenRTM サンプル・箱庭・ROS 2）** を押し、候補に表示される言語と **OpenRTM サンプル** の表記を確認する。同名・同言語の候補が両方にあればサンプル側を優先する。設計には選択した言語、起動情報、上流ソースのリビジョンを保持する。公開版の Designer がカタログと XML を読むには、これらのファイルが GitHub の `main` にある必要がある。

## 確定後の起動

1. 確定設計に保存された `launch` を確認する。設定がなければ、選択した言語と上流の出所を照合してサンプルカタログから取得する。ユーザーが指定した配備設定は保持する。
2. `launch.kind: installed` の場合は次の配布物を使う。Windows 上の Designer から WSL2 に配備する場合、C++ の選択には Linux 側の起動定義を使う。

   | 言語 | 起動設定と確認事項 |
   | --- | --- |
   | C++ | `launch.platforms.windows` または `launch.platforms.linux` を選び、インストールされた例題実行ファイルと共有ライブラリを確認する。 |
   | Python | `launch.deployment` を使う。対象の Python で `OpenRTM_aist` をインポートし、インストール先の例題スクリプトと生成済み IDL が揃っていることを確認する。 |
   | Java | `launch.deployment` を使う。対応する Java、インストール済み例題クラス、OpenRTM-aist Java 本体と依存 JAR を含むクラスパスを確認する。 |

3. `executable`、`workingDirectory`、`arguments` の記号参照を対象ホストの設定で解決する。記号の定義は [インストール済み起動設定](../../../profiles/openrtm-samples/README.md#インストール済みサンプルの起動) に従う。必要な `rtc.conf`、名前サービスや実行コンテキストの設定を確定設計から補う。必要な配布物がなければ、その環境での起動は保留して不足を報告する。
4. `launch: null` の項目は、インストール済み起動設定が未登録である。Lua や旧サンプルは対象の上流手順と配備環境を確認する。
5. [実行手順](runtime.md) に従い、登録、接続、活性化、実データ、停止を確認する。C++ 版を WSL2 で用意する場合の APT・ソースビルドの選択は [AGENTS.md](install-runtime.md#c-openrtm-aist-in-wsl2) に従う。
<a id="consolein-fifo-shutdown"></a>

## ConsoleIn の入力と停止

ConsoleIn は `onExecute` 内で標準入力を同期的に待つ。FIFO が空だとコールバックが戻らず、非活性化や CORBA 状態照会がタイムアウトする場合がある。生成時は `--fifo-input <ID>` を指定する。生成先のディレクトリで別の PowerShell から `wsl -d Ubuntu -e bash ./console_input.sh <ID> <値>` を実行し、`wsl -d Ubuntu -e bash ./console_output.sh <ID>` でログを追従表示する。ID は設計 JSON のコンポーネント ID。

| 言語・条件 | 数値で始まらない行の扱い |
| --- | --- |
| C++ | 整数読み取りに失敗し、送信前に `RTC_ERROR` を返す。 `12abc` のような行は先頭の整数を送信し得る。 |
| Python | `int(input())` の `ValueError` を OpenRTM が `RTC_ERROR` に変換する。値は送信されない。 |
| Java・接続あり | `Input number Error!` を表示し、直前の `42` を再送した。状態は `ACTIVE_STATE`。 |
| Lua・未接続 | `ACTIVE_STATE` と次の入力プロンプトを確認した。次の入力待ちに入った後の状態照会はタイムアウトした。 |
| Lua・CORBA CDR push 接続 | `data` 欄の `nil` が `CORBA.MARSHAL` になり、次の実行周期をまたいだ照会で `ERROR_STATE` を確認した。ConsoleOut の受信は最初の `42` だけだった。 |

Java 2.1.0 と RTM-Lua 0.5-3 は WSL2 で `42`、続けて `not_a_number` を入力して比較した。接続ありでは同じ言語の ConsoleOut を使用した。

### C++ 版・Python 版

WSL2 で Error 経由の停止を確認済み。 `--fifo-input <ID> --fifo-error-stop <ID>` を指定して生成し、活性状態から `.\stop_rtcs.bat` を直接実行する。バッチが数値で始まらない行を送り、Error を確認してから `rtexit` を実行する。

通常の非活性化が必要なら、追加のサンプルを送っても安全な状態を確保する。 `.\deactivate_rtcs.bat` 内の `rtdeact` が始まってから、別のシェルで安全と確認した有効な値をFIFOに1行送る。事前チェック中に送ると次の入力待ちに入る場合がある。非活性化を確認してから停止する。安全な値を決められない場合は入力せず、停止できなかった状態を報告する。

### Java 版・Lua 版

入力待ちから停止するには、専用プロセスと Windows から到達できる固定 `rtcConf.corbaEndpoints` を指定し、`--fifo-input <ID> --fifo-term-stop <ID>` で生成する。起動時にリスナーの所有と登録 IOR を照合し、`logs/<ID>.ior` に記録する。Lua 版の活性化は `rtact` の結果とログ上の入力プロンプトで確認する。

`.\stop_rtcs.bat` は入力を送らずに、記録した PID・開始時刻・実行ファイルに一致するプロセスへ TERM を送り、終了を待つ。残った登録は記録した IOR と一致するものだけを解除する。不一致なら中断する。共有マネージャーにはこの方法を使わない。手動の場合も、同じ所有確認と IOR 照合を行い、対象登録だけを `NamingContext.unbind` で解除する。受信側を残す場合は停止済み送信側へのコネクタを確認する。

WSL2 で入力を送らずに両方とも停止できた。Java 版は自身で登録を解除し、Lua 版はバッチが残存登録を解除した。ConsoleOut を接続した個別の TERM 試験でも受信は0件だった。非活性化コールバックの完了は未確認。

#### ConsoleOut 接続時の停止検証（WSL2）

1. Java 版と Lua 版を個別に試す。Windows の共有ネームサービスを使い、ConsoleIn 用のバッチを `--fifo-input <ID> --fifo-term-stop <ID>` で生成する。同じ言語の ConsoleOut を別プロセスで起動し、`ConsoleIn0.out → ConsoleOut0.in` を CORBA CDR の push 接続でつなぐ。
2. ConsoleOut を先に活性化し、ConsoleIn を活性化する。FIFO に `42` を1回送り、ConsoleOut のログに受信が1件あり、ConsoleIn に次の入力プロンプトが出たことを確認する。
3. FIFO に追加の入力を送らず、ConsoleIn の `.\stop_rtcs.bat` を実行する。ConsoleOut は活性状態のままにして、停止前後の受信ログを比較する。ConsoleIn の登録が消えたことを確認し、観測後に ConsoleOut も停止する。

| 構成 | 停止前 | 停止後 | 停止時の追加受信 |
| --- | --- | --- | --- |
| Java 版 | `42` を1回受信 | `42` の1件のみ | 0件 |
| Lua 版 | `42` を1回受信 | `42` の1件のみ | 0件 |

両方とも ConsoleIn は入力待ちのまま停止し、新しい値の送信も直前の `42` の再送もなかった。Lua 版の残存登録は、停止バッチが記録済み IOR と一致することを確認して解除した。

<a id="windows-consolein-file-input"></a>

### Windows で C++ 版 ConsoleIn にファイルから入力する

1回の検証につき値を1つだけ ASCII で書き、ネイティブバッチ生成時に `--stdin-file "sender=work/input.txt"` を渡す。`sender` は ConsoleIn のコンポーネント ID。たとえば PowerShell で `'42' | Set-Content -Encoding ascii work/input.txt` とする。ConsoleOut を先に活性化する順序は生成済みバッチに従う。

受信値だけを確認するには、生成先の scripts フォルダから次を実行する。

```powershell
Select-String -Path ../logs/receiver-stdout.log -Pattern '^\s*Received:'
```

`receiver` は ConsoleOut の ID。Windows の C++ サンプルでは、ファイル末尾で次の読み取りが失敗すると ConsoleIn が `Error` に遷移する。ファイル入力用の活性化バッチはこの状態を報告する。受信値と `rtls -l` の状態を確認し、`.\stop_rtcs.bat` で停止する。複数値を入れると EOF 前後のタイミングで最後の値を受信できない場合がある。値ごとにファイル入力の確認を分ける。ファイルを使う検証と、入力待ちのまま停止する検証はそれぞれ実施する。
