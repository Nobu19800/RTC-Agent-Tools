# WSL2 の RTC システムを設計・構築する最短手順

対象は、Windows の共有ネームサービスを使う非循環の RTC 構成で、接続は同型の CORBA データポートのみ、新規実装が必要な場合は Python とする。その他の構成は AGENTS.md の該当手順を使う。

1. Windows PowerShell で `python scripts/preflight_environment.py --wsl2-rtc-system --distro Ubuntu` を実行する。推奨された IP とパスを実環境で照合し、共有ネームサービスへの CORBA 到達性を Windows と WSL の両方から確認する。RTC カタログは `python scripts/refresh_rtc_catalog.py` で鮮度を確認し、一般・付属サンプルの両方を `python rtc_search.py <カタログ> <検索語> --brief` で検索する。
2. 既存・新規の区分、配備先、ポートと接続を v2 JSON に記録し、`python scripts/validate_session_v2.py <設計JSON>` で検証する。AGENTS.md のゲート1に従って登録し、`--api-base <セッションAPIのURL>` で読み戻して照合する。設計承認の前に、コンポーネント一覧と応答言語を指定した Designer リンクを提示する。JSON のみで渡す条件と表示確認もゲート1に従う。
3. 確定版を取得して再検証する。新規 RTC があればセマンティックプロファイルを作り、`python3 json_to_rtc_xml.py <プロファイルJSON> <RTC.xml>` と `bash cuirtcbuilder.sh -d <出力先> -f <RTC.xml>` で生成する。Builder が未準備の場合だけ [生成ガイド](generation.md) の準備節を読む。新規実装は `python3 -m py_compile <RTC.py>` と配備先の Python からの import で確認する。import で起動するモジュールは、起動せずに確認できる範囲を記録する。既存 RTC のソースはそのまま使う。
4. 確定 JSON は `work/final-session.json` に保存する。下の例で生成器に配備値を渡す。`rtcConf.corbaNameServers` の `${WSL_NAMESERVICE}` は生成時に解決され、定義済みの WSL 接続先と一致する場合にだけ採用される。解決結果は生成した `rtc.conf` に書かれ、確定 JSON の書き換えや配備用コピーは不要。ConsoleIn を使う場合だけ [停止モード](openrtm-samples.md#consolein-fifo-shutdown) を確認する。
5. 構築依頼では、承認済みの構成で起動前確認が通ったら生成先から `.\start_rtcs.bat`、`.\connect_ports.bat`、`.\activate_rtcs.bat` を順に実行する。登録・接続・受信値を確認し、稼働を維持する。ビルドのみ・起動不要の指定、および GUI 操作や実機の個別の承認条件は AGENTS.md に従う。停止・再起動の確認は依頼範囲に含まれる場合に行う。

### 登録・読み戻し・配備のコマンド例

公開可能な提案を Windows PowerShell から登録する例。登録レスポンスからはセッション情報だけを確認する。日本語の応答では読み戻しが通ってから `lang=ja` を付けた Designer リンクを提示する。ローカル版を指定された場合や機密を含む場合は AGENTS.md ゲート1に従う。

```powershell
$api = 'https://rt-session-server.rtsystem-designer-web.workers.dev/api/sessions'
python scripts/validate_session_v2.py work/session-proposal.json
if ($LASTEXITCODE -ne 0) { throw 'Proposal validation failed' }
$session = Invoke-RestMethod -Method Post -Uri $api -ContentType 'application/json' -InFile work/session-proposal.json
python scripts/validate_session_v2.py work/session-proposal.json --api-base $api
if ($LASTEXITCODE -ne 0) { throw 'Session readback failed' }
$url = [UriBuilder]::new($session.designerUrl)
$query = [System.Web.HttpUtility]::ParseQueryString($url.Query)
$query['lang'] = 'ja'
$url.Query = $query.ToString()
$url.Uri.AbsoluteUri
```

以下は共有ネームサービスと Python サンプルを使う配備例。アドレス、ホスト名、パスは事前確認の結果に置き換え、設計にない変数は省く。

```powershell
$ns = '172.22.0.1:2809'
python scripts/generate_runtime_batches.py --session work/final-session.json --output build/system/scripts --distro Ubuntu --host WSL2-Ubuntu --windows-ns 127.0.0.1:2809 --wsl-ns $ns --wsl-ip 172.22.7.26 --bind "WSL_NAMESERVICE=$ns" --bind 'PYTHON_EXECUTABLE=/usr/bin/python3' --bind 'OPENRTM_PYTHON_EXAMPLES_DIR=/usr/share/openrtm-2.1/components/python3' --bind 'WORKSPACE_ROOT=/mnt/c/rtc-work'
python scripts/templates/wsl-runtime/check_naming.py 127.0.0.1:2809
wsl -d Ubuntu -e python3 scripts/templates/wsl-runtime/check_naming.py $ns
```

通常は事前確認の成否、必要ツールのバージョンと配備値、生成時の終了コード・警告・主要設定、受信結果だけを取得する。事前確認の JSON は PowerShell で変数に取り込み、`passed` と `checks[0].detail.recommended` など必要な項目を表示する。生成バッチの全文や `--plan` は調査に必要な箇所だけ読む。同じ設計、対象マシン、依存バージョンなら、確認済みのカタログ鮮度・サンプルの場所・環境情報を後続ターンでも使う。起動直前はネームサービスの到達性と現在の公開 IP など変動する前提を再確認する。
