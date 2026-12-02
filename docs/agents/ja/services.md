# リポジトリのツールとサービス

検索と鮮度確認の対象は [設計ガイドのフェーズ2](design.md#catalog-search-scope) で判断する。

- RTC が対象の場合は、設計タスクごとに一度だけ下記のコマンドで一般 RTC カタログの鮮度を確認する。検索は `python rtc_search.py catalog/rtc_catalog.json <語> --brief` で行う。既定ではローカルのみ（`--offline`）。絞り込んだ候補に不足する情報がある場合に限り、同じ検索語で `--fetch-xml` を指定して候補の XML 詳細を取得する。付属サンプルも検索し、コンポーネント名・言語・型・出所を照合する。
- 箱庭が対象の場合は `hakoniwa_search.py` と XML 由来カタログの確認を併用する。ROS 2 が対象の場合は `python scripts/ros2_system.py search` を使う。

[一般 RTC カタログ](https://raw.githubusercontent.com/Nobu19800/RTC-Agent-Tools/refs/heads/main/catalog/rtc_catalog.json) · [カタログ形式](../../../catalog/README.md)

## セッション

公開サーバーの `POST /api/sessions` で登録、`GET /api/sessions/<ID>` で取得する。Designer は保存時に `PUT /api/sessions/<ID>` を使う。返された `designerUrl` を優先し、省略時は Designer の URL に `?session=<ID>` を付ける。日本語で案内するときは、公開・ローカルともに既存のクエリを保持し、`lang=ja` を設定する。公開 API に送信する設計は公開サービスで取り扱われる。機密情報を含めない。

- [公開セッション API](https://rt-session-server.rtsystem-designer-web.workers.dev/api/sessions)
- [公開版 Designer](https://nobu19800.github.io/RTSystemDesigner/?lang=ja)
- [ローカル連携手順](../../local-designer.md)

公開サーバーへ登録する例。登録前に設計 JSON を検証する。

```bash
curl -X POST -H "Content-Type: application/json" --data-binary "@work/session-proposal.json" "https://rt-session-server.rtsystem-designer-web.workers.dev/api/sessions"
```

ローカル連携の依頼時は、登録・編集・取得を同じ稼働中のサーバーで行う。

## 検索と鮮度確認のコマンド

```bash
python scripts/refresh_rtc_catalog.py
python rtc_search.py catalog/rtc_catalog.json camera --brief
python rtc_search.py catalog/openrtm_samples_catalog.json "ConsoleIn Python" --brief
python hakoniwa_search.py catalog/hakoniwa_catalog.json HakoDroneCmdMove --json
```

保存済み ETag が手元のカタログに対応する場合は条件付きで取得する。HTTP 304 の場合は手元のファイルを使う。通信や検証に失敗した場合は鮮度未確認と記録し、既存ファイルがあれば使う。

公開セッション ID は短い識別名に UUID の先頭12桁以上を付ける。新規登録が HTTP 409 で拒否されたら、新しい接尾辞で JSON の ID を付け直し、再検証してから新規登録する。元のセッションは保持する。

実行先の訂正などで設計を作り直す場合は、新しいセッションを登録して読み戻し、正しい Designer リンクと旧セッション ID を伝える。旧セッションの削除は削除権限とユーザーの指示がある場合に行う。
