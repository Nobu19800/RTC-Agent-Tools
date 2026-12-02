# WSL2 の RTC システムを設計・構築する最短手順

対象は、Windows の共有ネームサービスを使う非循環の RTC 構成で、接続は同型の CORBA データポートのみ、新規実装が必要な場合は Python とする。その他の構成は AGENTS.md の該当手順を使う。

1. Windows PowerShell で `python scripts/preflight_environment.py --wsl2-rtc-system --distro Ubuntu` を実行する。推奨された IP とパスを実環境で照合し、共有ネームサービスへの CORBA 到達性を Windows と WSL の両方から確認する。RTC カタログは `python scripts/refresh_rtc_catalog.py` で鮮度を確認し、一般・付属サンプルの両方を `python rtc_search.py <カタログ> <検索語> --brief` で検索する。
2. 既存・新規の区分、配備先、ポートと接続を v2 JSON に記録し、`python scripts/validate_session_v2.py <設計JSON>` で検証する。登録したら `--api-base <セッションAPIのURL>` で読み戻して照合する。コンポーネント一覧とリンク、またはローカル JSON を提示する。表示確認と設計承認は AGENTS.md に従う。
3. 確定版を取得して再検証する。新規 RTC があればセマンティックプロファイルを作り、`python3 json_to_rtc_xml.py <プロファイルJSON> <RTC.xml>` と `bash cuirtcbuilder.sh -d <出力先> -f <RTC.xml>` で生成する。Builder が未準備の場合だけ [生成ガイド](generation.md) の準備節を読む。新規実装は `python3 -m py_compile <RTC.py>` と配備先の Python からの import で確認する。import で起動するモジュールは、起動せずに確認できる範囲を記録する。既存 RTC のソースはそのまま使う。
4. PowerShell で `python scripts/generate_runtime_batches.py --session <確定JSON> --output build/system/scripts --distro Ubuntu --host <設計のHost> --windows-ns <Windowsの接続先> --wsl-ns <WSLから見た接続先> --wsl-ip <WSLの公開IP>` を実行する。設計の変数は `--bind NAME=VALUE` で渡す。ConsoleIn を使う場合だけ [停止モード](openrtm-samples.md#consolein-fifo-shutdown) を確認する。生成先の `README-runtime.txt` に従って、依頼された範囲で起動・接続・活性化し、受信値を確認する。起動と動作確認だけの依頼なら確認後も起動状態を維持する。停止や再起動は依頼された範囲で行う。
