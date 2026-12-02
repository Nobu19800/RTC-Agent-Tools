# 確定設計とビルド作業領域

<a id="designer-first-mode"></a>
## Designer 先行モード

ユーザーが RTSystemDesigner でゼロから設計したい場合は、ユーザーが Designer のキャンバスで設計する。ユーザーがこのモードを明示的に選んだ場合、または Designer で作成した設計の読み込みを依頼した場合に使う。エージェントによる提案の作成と登録は行わない。

- 新しいキャンバスでは、ユーザーが Designer のモジュール・接続ツールで設計し、**JSON出力** で v2 JSON を書き出して、ファイルまたはそのパスを渡す。
- セッションに保存済みの設計は、ユーザーが Designer で保存し、URL かセッション ID を渡す。対応するセッションサーバーから取得する。ローカル連携は [ローカルセッションクライアント](../../local-designer.md)、公開サービスは [サービス手順](services.md) に従う。
- 設計の読み込み依頼で許可されるのは読み取りのみの確認である。v2 の構造、モジュール種別、ポート、接続、該当するトランスポートの対応を確認する。読み込んだ構成を要約し、不足する設定を挙げる。渡された設計は保持し、重要な変更はユーザーの確認を得てから適用する。
- ユーザーが設計完了を確認したら、確認済みの出力を使うか、保存済みの最新セッションを取得し、下のフェーズ8から続ける。

<a id="phase-8-on-design-complete-load-the-final-design"></a>
## フェーズ8　確定設計を取得する

ビルドや起動に使うツールを選ぶ前に、確定設計の配備先ホストと実行プラットフォームを依頼内容と照合する。設計と依頼が食い違う場合や実行先が不明な場合は、構築・起動前にユーザーに確認する。`localhost` のようなホスト名だけでは実行プラットフォームは判断できない。

AGENTS.md の設計承認条件を満たしたら、保存済みセッションの最新 JSON または確認済みの **JSON出力** を `work/final-session.json` に保存する。エージェントが作ったセッションは会話中の ID または `work/current_session_id.txt` を使う。必要な情報が得られなければ、確定版のファイルか URL を確認する。[サービス手順](services.md)

JSON を検証し、コンポーネントとエッジの ID を保持する。混在接続の `work/connection-contracts.json` と根拠資料を照合し、古い接続設定を取り除く。未解決のバインディングは実行に使わない。

## フェーズ9　作業領域を準備する

既存のソースを `build/existing/`、新規 RTC を `build/generated/`、確定設計と実行設定を `build/system/` に置く。確定 JSON のコピーを `build/system/final-session.json` に保存する。ソースのリビジョン、ネイティブ依存、実行先と配備設定を記録する。名前付き参照を配備設定で解決し、未定義の参照をシェル評価や推定で補わない。

## フェーズ10　既存 RTC を準備する

確定設計で実際に使用する RTC だけを対象にする。リポジトリは `build/existing/` に取得し、同一リポジトリは一度だけ取得する。URL と版を記録する。付属サンプルのインストール済み起動設定がある場合は [サンプルの手順](openrtm-samples.md) に従う。取得失敗や出所不明は報告し、独立に進める作業を続ける。

[生成](generation.md) → [実装・ビルド](implementation.md) → [実行バッチ](runtime.md) の順で進め、成果物と未検証事項を報告する。

## 元の手順にあるコマンド・形式の例

```text
https://rt-session-server.rtsystem-designer-web.workers.dev/api/sessions/<SESSION_ID>
```

```bash
python scripts/validate_session_v2.py --fetch <SESSION_ID> --api-base https://rt-session-server.rtsystem-designer-web.workers.dev/api/sessions --output work/final-session.json
```

ID を省略すると `work/current_session_id.txt` を使う。登録後に承認済みの編集がない場合は `--compare work/registered-proposal.json` で照合する。登録時と同じ API を使う。

```text
build/
```

```text
build/
  existing/
    <RTC-name-or-repository-name>/
  generated/
    <GeneratedRTCName>/
  system/
    final-session.json
```

```text
build/system/final-session.json
```

```text
build/existing/<repository-or-rtc-name>/
```

```bash
git clone "<repositoryUrl>" "build/existing/<name>"
```

[詳細な原文（英語）](../en/workspace.md)
