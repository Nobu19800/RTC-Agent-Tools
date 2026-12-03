# Processing で新規 RTC を作る

CuiRtcBuilder の **Processing** ジェネレーターを使う。RTC.xml の `Language` に `Processing` を指定する。プロファイル JSON から変換する場合は `"language": {"kind": "Processing"}` とする。この例は `in` と `out` が `RTC::TimedLong` で、`OnInitialize` と `OnExecute` を有効にしている。[RTC.xml の例](../../../examples/processing-rtc/RTC.xml)

生成される `ProcessingLimiterMain/ProcessingLimiterMain.pde` がスケッチの入口になる。`setup()` が Manager を初期化し、`draw()` が外部トリガ実行コンテキストを進める。`ProcessingLimiterImpl.pde` の `onExecute` に[実装例](../../../examples/processing-rtc/onExecute.txt)を反映すると、入力を −100〜100 に制限して元のタイムスタンプ付きで出力する。

## Processing 開発環境を用意する

1. 使用できる Processing 4 があれば再利用する。未導入なら [公式ダウンロード](https://processing.org/download/) から OS と CPU に合う配布物を選び、版と配置先を記録する。[公式リリース](https://github.com/processing/processing4/releases)
2. **Windows** ではインストーラーを使うか、ポータブル ZIP を展開して起動する。**Ubuntu** では公式パッケージを `sudo apt install ./<ファイル名>.deb` で導入するか、ポータブル ZIP を展開して同梱ランチャーを起動する。**WSL2** 内で IDE を使う場合は Linux 版を選び、WSLg などでウィンドウが表示できることを確認する。編集する OS と RTC の配備先は個別に決める。
3. IDE を起動し、Java モードでサンプルスケッチを実行する。公式 IDE の同梱 Java、Builder 用 JDK、CLI ビルド用 JDK は用途ごとに確認する。スケルトン生成とヘッドレス検証には IDE のインストールは不要である。[対応環境](https://github.com/processing/processing4/wiki/Supported-Platforms)

## 生成したスケッチと登録を確認する

- メインの `<名前>Main.pde` を IDE の Java モードで開く。実行する場合は OpenRTM Java の依存 JAR をスケッチの `code/` に置き、スケッチを実行する JVM に [外部 ORB の設定](generation.md#java-rtc-toolchain) を適用する。
- 生成用の言語指定は `Processing` とする。CuiRtcBuilder の現行テンプレートは実行時プロファイルに `Java` を出力するため、RTSystemEditor でも `Java` と表示される。
- GUI デモも配備先の名前サービスへ登録し、`rtls` または RTSystemEditor で確認する。Windows では [操作用デモ](../../../examples/processing-rtc/ProcessingLimiterGui.java) の 3 インスタンスを `localhost:2809` で確認し、`150 → 100` の表示も確認した。この環境では Java に `-Djava.net.preferIPv6Addresses=true` を指定した。Processing IDE からの起動は未確認である。

## Windows で生成・ビルド・データ疎通を確認する

[Builder の依存](generation.md)を準備し、`JAVA_HOME` を JDK 17 以上に設定する。リポジトリルートから実行する。`$openRtmJarDirectoryWildcard` は OpenRTM-aist Java 2.1.0 の `jar/*` の絶対パス、残りは [Processing Core 4.3.1](https://central.sonatype.com/artifact/org.processing/core/4.3.1) と [外部 ORB・Jakarta Transactions の設定](generation.md#java-rtc-toolchain) にある各 JAR の絶対パスを指定する。JAR はリポジトリ外に置く。

以下の検証では生成された PDE タブを Java クラスにまとめ、同一 JVM 内で `corba_cdr` 接続と RTC の活性化、入出力、タイムスタンプの保持を確認する。期待値は `150 → 100`、`−130 → −100`、`42 → 42`。Processing IDE でのビルド、描画、外部 NameService への配備は別途確認する。

Windows の JDK 26 で生成とコンパイルが成功し、3 件の出力値とタイムスタンプ、データポートの接続解除まで確認した。Manager の終了処理はタイムアウトした。

```powershell
$src = 'examples/processing-rtc'
$out = 'build/processing-rtc'
$generated = "$out/generated"
python scripts/run_cuirtcbuilder.py -d $generated -f "$src/RTC.xml"
if ($LASTEXITCODE) { throw 'Builder failed' }
$sketch = "$generated/ProcessingLimiterMain"
$impl = "$sketch/ProcessingLimiterImpl.pde"
$body = (Get-Content -Raw "$src/onExecute.txt").TrimEnd()
(Get-Content -Raw $impl).Replace('        return super.onExecute(ec_id);', $body) |
    Set-Content -Encoding utf8 $impl
$wrapped = "$out/ProcessingLimiterMain.java"
python "$src/wrap_sketch_for_check.py" $sketch $wrapped
if ($LASTEXITCODE) { throw 'Sketch preparation failed' }
$classes = (New-Item -Force -ItemType Directory "$out/classes").FullName
$cp = @($openRtmJarDirectoryWildcard, $processingCoreJar, $orbJar, $transactionJar) -join ';'
& "$env:JAVA_HOME/bin/javac.exe" --release 17 -encoding UTF-8 -cp $cp -d $classes $wrapped "$src/ProcessingLimiterCheck.java"
if ($LASTEXITCODE) { throw 'Compilation failed' }
$orbOptions = @(
    '-Dorg.omg.CORBA.ORBClass=com.sun.corba.se.impl.orb.ORBImpl',
    '-Dorg.omg.CORBA.ORBSingletonClass=com.sun.corba.se.impl.orb.ORBSingleton'
)
& "$env:JAVA_HOME/bin/java.exe" @orbOptions -cp "$classes;$cp" ProcessingLimiterCheck
if ($LASTEXITCODE) { throw 'RTC check failed' }
```
