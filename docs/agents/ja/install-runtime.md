# 実行環境のインストール

対象ホストと確定設計の依存関係を先に確認する。Ubuntu と WSL2 では、インストールするシェルで `cat /etc/os-release` と `dpkg --print-architecture` を確認する。WSL2 の場合は Windows 側で `wsl --list --verbose` を実行し、セットアップ先のディストリビューションを特定する。導入後は使用する実行ファイルとバージョンを記録する。[環境の確認手順](environment.md)

## OpenRTM-aist / Windows

1. 公式配布ディレクトリを開き、対象アーキテクチャと利用するツールチェーンに合う最新の OpenRTM-aist MSI を選ぶ。バージョン番号を比較し、ファイル名、取得 URL、バージョンを記録する。[OpenRTM-aist Windows 配布ディレクトリ](https://packages.openrtm.org/pub/Windows/OpenRTM-aist/)
2. Visual Studio の **C++ によるデスクトップ開発**、Python、CMake を確認する。インストール済みの互換バージョンは再利用し、不足するものを公式配布元から導入する。MSI が対応する MSVC ツールセットと Python のバージョン・アーキテクチャを確認する。[OpenRTM-aist Windows の導入案内](https://openrtm.org/en/download/)
3. 取得した MSI を実行し、確定設計に必要な SDK とサンプルを選んでインストールする。新しい端末で `python --version`、`cmake --version` を確認し、Visual Studio の開発者端末で `cl` を確認する。Python RTC を使う場合は、実行予定の Python で `python -c "import OpenRTM_aist, omniORB"` を実行する。

## OpenRTM-aist / Ubuntu・WSL2

Ubuntu と WSL2 内の Ubuntu では、OpenRTM-aist 2.1 の公式 Linux 手順を使う。公式ページが案内する Ubuntu と CPU アーキテクチャを確認し、対象外の Ubuntu では配布ページで対応する導入方法を確認する。[指定の Linux インストール手順](https://openrtm.org/ja/doc/installation/install_2_1/install_linux_2_1/install_2_1/) · [公式手順の英語版](https://www.openrtm.org/openrtm/en/doc/installation/install_2_1/install_linux_2_1/install_2_1?language=en)

公式スクリプトを取得して内容を確認し、対象 Ubuntu の Bash で実行する。次は公式の一括インストールを、ダウンロードと実行に分けた例である。

```bash
curl -fL https://raw.githubusercontent.com/OpenRTM/OpenRTM-aist/master/scripts/openrtm2_install_ubuntu.sh -o openrtm2_install_ubuntu.sh
less openrtm2_install_ubuntu.sh
bash openrtm2_install_ubuntu.sh
dpkg -l 'openrtm2*'
```

公式配布の ROS2Transport を使う場合は、先に対応する ROS 2 を用意し、公式手順に示される `-l all --ros2` を使う。必要な配布パッケージと、選んだ ROS 2 との互換性を確認する。

<a id="c-openrtm-aist-in-wsl2"></a>
WSL2 で **C++ 版を実行に使う場合**は、公式 APT ソースの設定後に `apt-cache policy openrtm2` を実行する。候補が `2.1.0-0` の場合は上流ソースをビルドし、その C++ 実行ファイルとライブラリを使う。これより新しい APT 版は、下記のサービスポート相互運用の要件を満たす場合に使う。ソースビルド時は使用したリビジョンとインストール先を記録する。[OpenRTM-aist ソース](https://github.com/OpenRTM/OpenRTM-aist)

<a id="service-port-interop"></a>
### サービスポート相互運用に対応する OpenRTM

このプロジェクトで使用する C++ 版と Python 版には、それぞれ [C++ PR #1256](https://github.com/OpenRTM/OpenRTM-aist/pull/1256) と [Python PR #353](https://github.com/OpenRTM/OpenRTM-aist-Python/pull/353) の変更を含める。パッケージ版を選ぶ場合は、バージョン番号に加えて該当変更の取り込みと、実際に使うランタイムでのファクトリの利用可否を確認する。この条件は上記の APT 版選定にも適用する。

対応パッケージを確認できないときは、C++ 版は `4388d03d3c4cf581d0ec21ee72cfc023adb09fe4`、Python 版は `3ee2b0a0bf59285478cf9e507d8593f4a23108d4` を取得して分離した場所に導入する。WSL2 では `~/rtc-agent-deps/service-port/cpp` を CMake のインストール先にし、Python 版は `python3 -m pip install --no-deps --target ~/rtc-agent-deps/service-port/python <Python ソースディレクトリ>` で導入する。C++ RTC のビルドと起動では同じプレフィックスの CMake 設定、ヘッダー、ライブラリを選ぶ。

WSL2 では RTC-Agent-Tools のルートで次を実行し、同じシェルでビルドや起動を行う。Windows 側から WSL を呼ぶ場合は、RTC を起動する WSL 側のシェルで読み込む。パッケージ版との取り違えを防ぐため、Python の実際の読み込み先と両ファクトリ、C++ 実行ファイルのリンク先を確認する。

```bash
source scripts/use_service_port_openrtm.sh
```

ROS 2 などの外部サービスとの接続では、ランタイムに加えて対象の通信方式とサービス型に対応するアダプターをビルドまたは導入し、ロードしてから単一ポート接続を行う。

## ROS 2 / Ubuntu・WSL2

WSL2 では、Windows のバージョンではなく配備先 Ubuntu のリリースで選ぶ。確定設計や箱庭 Recipe がディストリビューションを指定している場合は、その指定と Ubuntu の組み合わせを確認する。互換性がなければ、その Ubuntu に別のディストリビューション向け APT パッケージを入れず、対応する Ubuntu 環境を使う。

| Ubuntu | 既定の ROS 2 | APT パッケージ |
| --- | --- | --- |
| 22.04 Jammy | Humble | `ros-humble-ros-base` / `ros-humble-desktop` |
| 24.04 Noble | Jazzy | `ros-jazzy-ros-base` / `ros-jazzy-desktop` |
| 26.04 Resolute | Lyrical | `ros-lyrical-ros-base` / `ros-lyrical-desktop` |

対応は [Humble の公式手順](https://github.com/ros2/ros2_documentation/blob/humble/source/Installation/Ubuntu-Install-Debs.rst)、[Jazzy の公式手順](https://github.com/ros2/ros2_documentation/blob/jazzy/source/Installation/Ubuntu-Install-Debs.rst)、[Lyrical の公式リリース案内](https://discourse.openrobotics.org/t/ros-2-lyrical-luth-released/55021) に基づく。表にないリリースとアーキテクチャは対象ディストリビューションの公式サポート情報を確認する。このリポジトリの既存連携テストを再現する場合は、各テストで指定された Jazzy の環境を使う。

対応する ROS 2 が導入済みであれば再利用する。新規導入では UTF-8 ロケールと Ubuntu の `universe` を確認し、公式 `ros2-apt-source` を設定する。以下は端末実行を前提に `ros-base` を選ぶ例である。RViz や GUI ツールも必要な構成では `desktop` を選ぶ。WSL2 で GUI を使う場合は WSLg などの表示環境を確認する。[ROS の公式 APT 設定](https://github.com/ros2/ros2_documentation/blob/rolling/source/Get-Started/Installation/_Apt-Repositories.rst)

```bash
(
  set -e -o pipefail
  . /etc/os-release
  test "$ID" = ubuntu
  case "$VERSION_CODENAME" in
    jammy)    rtc_ros_distro=humble ;;
    noble)    rtc_ros_distro=jazzy ;;
    resolute) rtc_ros_distro=lyrical ;;
    *) printf 'Unsupported Ubuntu release: %s\n' "$VERSION_CODENAME" >&2; exit 1 ;;
  esac
  sudo apt update
  sudo apt install curl python3 software-properties-common
  sudo add-apt-repository universe
  if ! dpkg-query -W -f='${Status}\n' ros2-apt-source 2>/dev/null | grep -qx 'install ok installed'; then
    rtc_ros_source_version=$(curl -fsSL https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest |
      python3 -c 'import json, sys; print(json.load(sys.stdin)["tag_name"])')
    test -n "$rtc_ros_source_version"
    rtc_ros_deb=$(mktemp --suffix=.deb)
    trap 'rm -f -- "$rtc_ros_deb"' EXIT
    curl -fL "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${rtc_ros_source_version}/ros2-apt-source_${rtc_ros_source_version}.${VERSION_CODENAME}_all.deb" -o "$rtc_ros_deb"
    sudo dpkg -i "$rtc_ros_deb"
  fi
  sudo apt update
  apt-cache policy "ros-${rtc_ros_distro}-ros-base"
  sudo apt install "ros-${rtc_ros_distro}-ros-base"
)
```

利用する端末で対象ディストリビューションのセットアップを読み込む。以下は Jazzy の例である。Humble と Lyrical はパス中のディストリビューション名を置き換える。

```bash
source /opt/ros/jazzy/setup.bash
ros2 doctor --report
```

確定設計で使うパッケージは `ros2 pkg executables <package>` で確認する。実行や追加パッケージの扱いは [ROS 2 起動手順](ros2.md) に従う。

## 箱庭 / Ubuntu・WSL2

確定設計に箱庭アセットが含まれる場合は、配備先の Ubuntu または WSL2 内の Ubuntu で作業する。Business Pack の `AGENTS.md` を起点に対象 Recipe の手順を特定し、Workspace と Foundation を構築する。依存バージョン、セットアップコマンド、ビューアの要件、事前確認は選んだ Recipe とコンポーネントの手順に従う。導入後は確定設計が必要とする実行ファイル、Python バインディング、PDU 定義とビューアの構成を確認する。[Hakoniwa Business Pack の AGENTS.md](https://github.com/hakoniwalab/hakoniwa-business-pack/blob/main/AGENTS.md)

<a id="git-installation"></a>
## Git

RTC-Agent-Tools やコンポーネントのリポジトリを取得する前に、`git clone` を実行するシェルで `git --version` を実行する。成功すれば既存の Git を使う。失敗した場合はその環境に Git を導入する。

| 環境 | 導入方法 |
| --- | --- |
| Windows（PowerShell） | `winget install --id Git.Git --exact --source winget` を実行する。WinGet がなければ [Git for Windows](https://git-scm.com/install/win) からホストのアーキテクチャに合うインストーラーを使う。PATH の変更を反映するため新しい PowerShell を開く。 |
| Ubuntu | Ubuntu のパッケージリポジトリで `sudo apt update`、`sudo apt install git` を実行する。[Git for Linux](https://git-scm.com/install/linux.html) |
| WSL2（Ubuntu） | 取得を行う Ubuntu ディストリビューションを開き、そのシェルで `sudo apt update`、`sudo apt install git` を実行する。そのディストリビューションの Linux 版 `git` を確認して使う。 |

取得前に対象シェルで `git --version` を再確認する。RTC-Agent-Tools を初めて取得する場合、この確認はこのガイドの手元のコピーがない状態で行う。

<a id="openrtm-lua-rtm-lua"></a>
<a id="rtm-lua-installation"></a>

## OpenRTM Lua（RTM-Lua）

互換性のある Lua 5.1 と LuaRocks があれば再利用する。RTC を実行するインタープリターを選び、同じ Lua バージョンとアーキテクチャ向けに rock を導入する。

- **Windows の推奨構成**は展開するだけの RTM-Lua 0.5.0・x64・Lua 5.1・CORBA CDR 版。公式ページから `openrtm-lua-0.5.0-cc-x64-lua5.1.zip` を取得し、書き込み可能なフォルダへ展開する。管理者権限は不要で、展開先を `RTM_LUA_DIR` に割り当てる。`cc` は `corba_cdr` 対応版を表す。Lua for Windows と `luarocks install openrtm 0.4-12` は既存環境の互換性維持などで必要な場合の代替手順とする。[公式ダウンロード](https://nobu19800.github.io/RTM-Lua/docs/download.html) · [LuaRocks を使う Windows 手順](https://nobu19800.github.io/RTM-Lua/docs/Windows.html)
- **Ubuntu／WSL2：** 対象の Ubuntu 内で `sudo apt-get install lua5.1 luarocks`、続いて `sudo luarocks --lua-version=5.1 install openrtm` を実行する。OiL が省かれて RTM-Lua の読み込みに失敗する場合は、上流の代替手順 `sudo luarocks --lua-version=5.1 install oil` を実行して再確認する。[公式の Ubuntu 手順](https://nobu19800.github.io/RTM-Lua/docs/Ubuntu.html)
- **Windows 用バッチで RTM-Lua 0.5.0 を使う場合**は、展開先の `lua/openrtm/Manager.lua` を配備前に必ず確認し、未修正ならバックアップして `local uriport = uriobj.getPort()` を `local uriport = tonumber(uriobj:getPort())` に置き換える。生成バッチは固定 CORBA エンドポイントを指定するため、この修正を適用済みの配布物を使う。WSL2 でも明示エンドポイントを使う場合は同じ確認を行う。
- **WSL2 の RTM-Lua 0.5-3 の UUID：** `openrtm` と同じ Lua 5.1 の rock ツリーで `uuid` を `0.2-1` に固定する。ユーザーツリー `$HOME/.local/rtm-lua` の場合は `luarocks --lua-version=5.1 --tree="$HOME/.local/rtm-lua" install uuid 0.2-1` を実行し、`luarocks --lua-version=5.1 --tree="$HOME/.local/rtm-lua" list uuid` で選択された版を確認する。UUID 1.0.0-1 はこの RTM-Lua が行わない乱数生成器の設定を必要とする。OpenRTM のソース rock を展開できない場合は、公式のチェックアウトで `luarocks --lua-version=5.1 --tree="$HOME/.local/rtm-lua" make spec/openrtm-0.5-3.rockspec` を実行する。

対象シェルで、選んだ実行ファイル名を使って `lua -v`（または `lua5.1 -v`）と `lua5.1 -e 'assert(require("openrtm"))'` を確認する。他の OpenRTM 実装と接続する場合は、選んだ RTM-Lua の配布物が `corba_cdr` など必要な標準 DataPort トランスポートに対応していることを確認する。共有名前サービスと公開エンドポイントは [実行手順](runtime.md) の規則に従う。RTM-Lua が独自シリアライザの設定に対応しているとは仮定しない。Lua の例ではポート型が一致する RTC を優先し、変換が必要なら対応する実行環境で変換を記録する。[上流のトランスポート別配布物](https://nobu19800.github.io/RTM-Lua/docs/#ダウンロード)

RTM-Lua と相互接続する際、互換に見える接続を rtshell が拒否した場合は実ポートのプロファイルを確認する。型・方向・トランスポートの一致を確認できれば、範囲を限定した `PortService.connect` で承認済みの接続を確立できる。戻り値を確認し、受信側の実際の値を検証する。コンソールのサンプルでは受信側を送信側より先に活性化する。ログをリダイレクトする場合、最後の受信サンプルを確認するときはバッファリングしない出力にする。[Windows と WSL2 の例](../../lua-rtc-checks.md#windows-と-wsl2-での-rtc-間通信)
