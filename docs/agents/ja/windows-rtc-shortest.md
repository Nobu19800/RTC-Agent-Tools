# Windows ネイティブの RTC 構築最短手順

対象は、単一の Windows ホストで動く非循環の RTC システム。同型の標準 CORBA DataPort、インストール済みサンプル、新規 C++ RTC を扱う。

1. Visual Studio の開発者用 PowerShell で `python scripts/preflight_environment.py --windows-rtc-system --sample-exe "$exe" --output work/windows-preflight.json` を実行する。`$exe` は実際のサンプルに置き換え、必要な数だけ指定する。名前サービスが既定の `localhost:2809` と異なる場合は `--windows-nameserver <host:port>` を渡す。Builder 依存の場所を渡すには `--builder-lib <依存フォルダ>` を使う。共有の名前サービスが未起動なら [フェーズ13](runtime.md#windows-native-rtc-deployment) に従って準備する。キャッシュの版・ハッシュの照合と準備は [生成手順](generation.md) に従う。
2. [構成 JSON の例](../../../examples/local-designer/python-offset-composition.json) を基に、ホスト、ポート、接続、新規 RTC の Windows パスを記入する。 `python scripts/make_session.py <構成JSON> work/session-proposal.json --platform windows --language "C++"` で v2 を作る。登録・読み戻し・リンク提示・承認は AGENTS.md のゲートに従う。公開 API のネットワーク制限が既知なら、許可された経路を初回から選ぶ。
3. 確定設計を取得し、`python scripts/generate_session_rtcs.py work/final-session.json` で C++ プロファイル、RTC.xml、ひな形を生成してビルドする。デプロイメントには `${WORKSPACE_ROOT}/build/generated/<RTC名>/build/src/Release/<RTC名>Comp.exe` を指定する。CMake から OpenRTM SDK が見つからない場合は `--cmake-prefix-path <SDKのパス>` を指定する。生成後は実装して再ビルドする。
4. `python scripts/generate_runtime_batches.py --platform windows --session work/final-session.json --output build/windows-system --host localhost --bind "OPENRTM_CPP_EXAMPLES_DIR=$sampleDir" --dll-dir "$rtmBin"` で配備を生成する。ホストは確定設計のラベルを使い、変数は実際の Windows パスに設定する。対話入力のウィンドウを明示的に開く場合は `--interactive <ID>` を付ける。
5. `build/windows-system/scripts` で `.\start_rtcs.bat`、`.\connect_ports.bat`、`.\activate_rtcs.bat` を順に実行する。停止は `.\stop_rtcs.bat` を直接実行する。ConsoleIn に入力する必要はない。

停止処理は起動時に記録した PID・開始時刻・実行ファイル・IOR を使う。通常停止を短時間で打ち切り、ConsoleIn の登録が残る場合は所有一致を確認してから専用プロセスを終了し、同じ IOR の登録だけを解除する。別 RTC の停止も継続し、成否と所要時間を `logs/` に記録する。手順外の構成は [フェーズ13](runtime.md#windows-native-rtc-deployment) を参照する。

## 調査時に参照する情報

- 事前確認の `recommendedJavaHome` と `builderLibrary` で JDK 11 以上の候補、JAR の不足、キャッシュの場所・照合結果を確認する。選んだ JDK は開発者用 PowerShell の `JAVA_HOME` に設定する。
- `timings.json` の `builder_input_check` は JDK・JAR・プロファイル等の入力照合時間で、Builder 本体の生成時間とは別に記録される。Windows ではローカルのチェックサムキャッシュを使い、初回または変更時に JAR の実データを読む。強制的に読み直すには生成時に `--rehash-builder-inputs` を付ける。
- バッチを個別に作成する場合は `rtcat -ll` の `Connected to  <相手ポート>` で接続を照合する。C++ RTC の `rtc.conf` とコンポーネント設定は Windows の ANSI コードページ（`mbcs`）で保存する。入力を引き継がないバッチの再試行待ちには `ping -n 2 127.0.0.1 >nul` を使う。
- 入力待ちの ConsoleIn には生成した停止バッチを使う。残存登録は保存した IOR と一致するものだけを解除する。値の確認と受信ログの抽出は [Windows のファイル入力検証](openrtm-samples.md#windows-consolein-file-input) に従う。
