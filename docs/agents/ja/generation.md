# 新規 RTC のプロファイルとスケルトン生成

Lua の新規 RTC は CuiRtcBuilder の生成対象外である。[Lua の実装例](../../../examples/lua-rtc-checks/TimedLongLimiter.lua) を参考に、確定設計に沿って Lua ソースを作成する。Windows の起動設定は [Lua 配備手順](runtime.md#windows-lua-rtc-deployment) に従う。

## フェーズ11

1. 確定設計に配置された新規 RTC を抽出する。型付きポート、サービス IDL、設定とコアの責務を整理し、設計と配備の値を照合する。
2. 各 RTC について、Designer のセッション JSON とは別に、`rtc_sample.json` 形式のモジュール定義 JSON を作る。使用しないポート、サービス、設定は空配列とする。項目名と具体例は同じ章の原文にある定義を参照する。
3. `json_to_rtc_xml.py` で `RTC.xml` を生成し、名前、言語、ポート、型、IDL、設定が定義と一致することを確認する。
4. Windows では `cuirtcbuilder.bat`、Linux／WSL2 では `bash cuirtcbuilder.sh` を使用する。`-d`（出力先）と `-f`（RTC.xml）を指定し、カスタム IDL が必要なら `-i` を指定する。Java、Builder と IDL の依存を確認し、生成コマンド・警告・成果物を記録する。

### 外部の CuiRtcBuilder を準備する

RTC-Agent-Tools は JAR を同梱しない。Windows では OpenRTM-aist の MSI で OpenRTP を、Ubuntu／WSL2 では Linux 版の `openrtp2` を導入する。ランチャーは `CuiRtcBuilderServiceBridge.java` から OpenRTP のジェネレーターを呼び出すため、JDK 11 以降を `JAVA_HOME` または `PATH` で選ぶ。準備スクリプトは OpenRTP-aist と Maven Central から依存 JAR を集める。準備済みなら、外部ディレクトリを `CUIRTCBUILDER_LIB_DIR` に設定して再利用する。[OpenRTP-aist ソース](https://github.com/OpenRTM/OpenRTP-aist)

Windows の PowerShell で、RTC-Agent-Tools のルートから実行する。

```powershell
$deps = Join-Path $env:USERPROFILE 'rtc-agent-deps'
if (!(Test-Path "$deps/OpenRTP-aist/.git")) {
    git clone --depth 1 https://github.com/OpenRTM/OpenRTP-aist.git "$deps/OpenRTP-aist"
}
python scripts/prepare_cuirtcbuilder.py "$deps/OpenRTP-aist" "$deps/cuirtcbuilder-lib"
$env:CUIRTCBUILDER_LIB_DIR = "$deps/cuirtcbuilder-lib"
.\cuirtcbuilder.bat -d build/generated/MyRTC -f path/to/RTC.xml
.\cuirtcbuilder.bat -d build/generated/MyServiceRTC -f path/to/ServiceRTC.xml -i path/to/Echo.idl
```

独自のプラグインディレクトリを使う場合は `OPENRTP_PLUGIN_DIR` に設定する。サービス付き RTC の生成では `RTM_ROOT` が OpenRTM-aist のインストール先を指していることを確認する。

#### 日本語を含む作業パスでの Windows ビルド

サービス付き C++ RTC の生成時に、Windows の `omniidl` が ASCII の一時パスで動く CMake ルールと Python スクリプトが生成先に入る。IDL のコンパイル結果は元のビルドディレクトリに戻る。Windows の一時ディレクトリ自体に非 ASCII 文字が含まれる場合は、`RTC_AGENT_TOOLS_IDL_TEMP_DIR` に既存の書き込み可能な ASCII パスを指定する。過去に生成したプロジェクトには、ソースを再生成せずに同じルールを追加できる。

```powershell
python scripts/configure_generated_idl.py "build/generated/MyServiceRTC"
cmake -S "build/generated/MyServiceRTC" -B "build/サービス付き RTC" -G "Visual Studio 17 2022" -A x64 "-DOpenRTM_DIR=$env:RTM_ROOT/cmake"
cmake --build "build/サービス付き RTC" --config Release
```

### Ubuntu／WSL2 での生成と C++ ビルド

Ubuntu／WSL2 では Linux 版の `openrtp2` パッケージを使用する。ランチャーは `/usr/lib/<multiarch>/openrtm-<version>/openrtp/plugins` を自動検出する。独自の場所にインストールした場合や複数のバージョンがある場合は、`OPENRTP_PLUGIN_DIR` に使用する Linux 側の `plugins` ディレクトリを指定する。サービス付きの生成では Java ソースを起動するため、JDK 11 以降を使用する。`JAVA_HOME` を指定して JDK を選択できる。[OpenRTM-aist の Linux インストール手順](https://openrtm.org/ja/doc/installation/install_2_1/install_linux_2_1/install_2_1/)

```bash
export JAVA_HOME=/path/to/jdk-21
export RTM_ROOT=/usr  # OpenRTM-aist の実際のインストール先に合わせる
deps="$HOME/rtc-agent-deps"
mkdir -p "$deps"
if [[ ! -d "$deps/OpenRTP-aist/.git" ]]; then
    git clone --depth 1 https://github.com/OpenRTM/OpenRTP-aist.git "$deps/OpenRTP-aist"
fi
python3 scripts/prepare_cuirtcbuilder.py "$deps/OpenRTP-aist" "$deps/cuirtcbuilder-lib"
export CUIRTCBUILDER_LIB_DIR="$deps/cuirtcbuilder-lib"
bash cuirtcbuilder.sh -d build/generated/MyRTC -f path/to/RTC.xml
bash cuirtcbuilder.sh -d build/generated/MyServiceRTC -f path/to/ServiceRTC.xml -i path/to/Echo.idl
cmake -S build/generated/MyServiceRTC -B build/generated/MyServiceRTC/build -DCMAKE_BUILD_TYPE=Release
cmake --build build/generated/MyServiceRTC/build
```

カスタム IDL は生成先と別のディレクトリに用意する。RTC.xml には Builder が必要とする作成日時と更新日時を含める。サービスポート位置を省略した JSON は XML 変換時に `LEFT` が補われる。生成先のソース、IDL と CMake ファイルを確認し、配備先の OpenRTM-aist 開発環境でビルドする。
5. 既存の実装済みファイルを再生成で上書きしない。既存の生成記録を確認し、必要であれば別ディレクトリで生成して差分を反映する。MSVC の UTF-8 と例外設定は既存のフラグを保ちながら確認する。
6. スケルトン生成・コンパイル、コア実装、実データを用いた動作確認を区別する。既存 RTC に新規生成手順を適用しない。

```powershell
python json_to_rtc_xml.py build/generated/MyRTC/MyRTC.json build/generated/MyRTC/RTC.xml
.\cuirtcbuilder.bat -d build/generated/MyRTC -f build/generated/MyRTC/RTC.xml
```

旧形式専用の生成補助スクリプトを v2 にそのまま適用しない。[実装・ビルド](implementation.md)

## セマンティックプロファイルの例

```text
build/generated/<RTCName>/
```

```text
build/generated/<RTCName>/<RTCName>.json
```

```json
{
  "profileVersion": "0.3",
  "basicInfo": {
    "name": "SampleRTC",
    "description": "Example RT component",
    "version": "1.0.0",
    "vendor": "AIST",
    "category": "example",
    "componentType": "STATIC",
    "activityType": "PERIODIC",
    "componentKind": "DataFlowComponent",
    "maxInstances": 1,
    "executionType": "PeriodicExecutionContext",
    "executionRate": 1000.0
  },
  "actions": {
    "OnInitialize": true,
    "OnActivated": true,
    "OnDeactivated": true,
    "OnExecute": true
  },
  "configuration": [
    {"name": "motor_id", "type": "int", "defaultValue": "0", "widget": "text"}
  ],
  "dataPorts": [
    {"name": "in", "portType": "DataInPort", "type": "RTC::TimedFloat", "position": "LEFT"},
    {"name": "out", "portType": "DataOutPort", "type": "RTC::TimedLong", "position": "RIGHT"}
  ],
  "servicePorts": [
    {"name": "control", "interfaces": [
      {"name": "Controller", "direction": "Provided", "type": "RTC::ControllerService", "instanceName": "controller", "idlFile": "Controller.idl"}
    ]}
  ],
  "language": {"kind": "C++"}
}
```

## Windows のシェルと WSL2 の JDK

Windows では生成コマンドを PowerShell から実行する。Git Bash を使う場合は、Linux パスを渡すコマンドの前に `MSYS_NO_PATHCONV=1` を付ける。

WSL2 の既定の Java が 8 の場合は、対象のディストリビューションで `ls /usr/lib/jvm` を実行し、インストール済みの JDK 11 以降を選ぶ。例えば `export JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64` を設定し、`"$JAVA_HOME/bin/java" -version` を確認してから、同じシェルで `bash cuirtcbuilder.sh` を実行する。

準備スクリプトは OpenRTP のコミット、Maven の固定版、JAR の SHA-256 を `MANIFEST.txt` に記録する。一致するライブラリは再取得しない。WSL2 の `cuirtcbuilder.sh` は `JAVA_HOME` が未指定で既定 Java が古いとき、`/usr/lib/jvm` の JDK 11 以降から選ぶ。

<a id="windows-java-rtc-generation"></a>

## Windows ネイティブの Java RTC を生成・ビルドする

構成 JSON を UTF-8 で保存し、`$env:PYTHONUTF8 = "1"` を必要に応じて PowerShell に設定する。`python scripts/make_session.py <構成JSON> work/session-proposal.json --platform windows --language Java` で設計を組み立て、`python scripts/validate_session_v2.py work/session-proposal.json` で検証する。承認済みの設計から Java 指定のプロファイル JSON と RTC.xml を作り、CuiRtcBuilder に渡す。

OpenRTM-aist 2.1.0 の同梱 JRE 8 は実行に使える。コンパイルには `javac.exe` を含む別途導入済みの JDK 8 を使う。事前確認の `--java` は Builder に適用される。実際の生成を行うシェルでも Builder 用の `JAVA_HOME` を設定する。

Builder と RTC で JDK を分ける。CuiRtcBuilder のブリッジは JDK 11 以上を使う。Java RTC のコンパイルと起動は、対象の OpenRTM Java が使う CORBA に対応する JDK を使う。検証時は Builder に JDK 26、RTC のビルド・実行に JDK 8 を使った。以下の `$builderJdk`、`$runtimeJdk`、`$rtcDir`、`$rtcXml` と `$openRtmClassPath` は実環境に合わせる。Builder 依存はこのガイドの導入手順で準備する。クラスパスには導入済み OpenRTM Java の JAR と必要な依存 JAR をセミコロンで連結する。ひな形は承認済みの要件に沿って実装してからコンパイルする。

```powershell
$env:JAVA_HOME = $builderJdk
python scripts/run_cuirtcbuilder.py -d $rtcDir -f $rtcXml
if ($LASTEXITCODE -ne 0) { throw 'CuiRtcBuilder failed.' }

$javac = Join-Path $runtimeJdk 'bin\javac.exe'
$java = Join-Path $runtimeJdk 'bin\java.exe'
& $javac -version
& $java -version
$classes = New-Item -ItemType Directory -Force (Join-Path $rtcDir 'classes')
$sources = @(Get-ChildItem -LiteralPath (Join-Path $rtcDir 'src') -Filter '*.java' -Recurse | ForEach-Object FullName)
& $javac -encoding UTF-8 -cp $openRtmClassPath -d $classes.FullName @sources
if ($LASTEXITCODE -ne 0) { throw 'Java RTC build failed.' }
```

実行用 JDK または互換 JRE の `java.exe` を絶対パスで指定し、コンパイル済みクラスと OpenRTM Java の依存をクラスパスに入れる。[Windows Java 配備手順](runtime.md#windows-java-rtc-deployment)
