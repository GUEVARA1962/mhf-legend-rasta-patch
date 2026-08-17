# mhf-legend-rasta-patch

モンスターハンター フロンティアZ のレジェンドラスタに持たせる武器を書き換えるツールです。

[English version](README.md)

レジェンドラスタはラスタ酒場で契約できる14名の named NPC で、それぞれ武器種が固定
されており、選択できる武器は12本に決まっています。HR帯5本、G級6本、烈種1本。この
一覧の中身を任意の武器へ差し替えます。

差し替えは完全です。攻撃力・リーチ・斬れ味・属性・状態異常のすべてが武器IDに追随
します。進化武器も最終段階の性能で反映されます。

## できること / できないこと

| | |
|---|---|
| 既存12枠の武器を差し替える | 可能 |
| 13枠目を追加する | 不可。枠数は `mhfdat.bin` の外にある |
| 別の武器種を持たせる | 非現実的。AIとモーションがキャラごとに結び付いている |

日本語版 MHF-Z クライアント（バージョン表記 `1.52.79_04d16dc4`、ZZ）で検証しました。
Ubuntu 24.04 上の Wine から、自前の [Erupe](https://github.com/Mezeporta/Erupe)
サーバーへ接続した環境です。装備テーブルは完全にクライアント側にあるため、サーバー
側の変更は要りません。

## 必要なもの

- Python 3.10 以上
- [FrontierTextHandler](https://github.com/Houmgaor/FrontierTextHandler) の
  チェックアウト（ECD復号とJKR圧縮に使います）
- ご自身の MHF-Z クライアントの `mhfdat.bin`

ゲームファイルはこのリポジトリに含まれていません。

## 使い方

現在のテーブルを確認します。

```bash
python3 rasta_patch.py --fth ../FrontierTextHandler -i mhfdat.bin --dump
```

FrontierTextHandler が出力する CSV を渡すと、武器名も表示されます。

```bash
cd ../FrontierTextHandler
python3 main.py data/mhfdat.bin --xpath dat/weapons/melee/name
python3 main.py data/mhfdat.bin --xpath dat/weapons/ranged/name
```

差し替えを適用します。

```bash
python3 rasta_patch.py --fth ../FrontierTextHandler \
    -i mhfdat.bin -o mhfdat.patched.bin \
    --names-melee  ../FrontierTextHandler/output/dat-weapons-melee-name.csv \
    --names-ranged ../FrontierTextHandler/output/dat-weapons-ranged-name.csv \
    examples/loadout.json
```

生成された `mhfdat.patched.bin` をクライアントの `dat/mhfdat.bin` へ上書きし、
ゲームを起動し直します。原本は必ず控えてください。本ツールは入力ファイルを直接
書き換えませんが、`mhfdat.bin` を壊すとクライアントが起動しなくなります。

## 定義ファイル

キャラクター名・枠・武器IDの対応を JSON で書きます。

```json
{
  "keith": { "retsu": 16365 },
  "flora": { "hr1": 7948, "g": 8048 },
  "ria":   { "all":  16362 }
}
```

キャラクター名は `flora` `ginel` `natasha` `tiara` `yuwell` `flau` `taizou`
`ria` `keith` `chiruka` `edward` `leila` `chloe` `graham` です。

枠の指定は以下のとおりです。

| 指定 | 対象 |
|---|---|
| `hr1` 〜 `hr5` | HR帯の1枠 |
| `g1` 〜 `g6` | G級の1枠 |
| `retsu` | 烈種枠 |
| `hr` / `g` | その帯のすべて |
| `all` | 12枠すべて |

グラハムには HR帯がありません。`retsu` 枠には烈種武器ではなく専用のG級武器が入って
います。

武器IDは FrontierTextHandler が出力する武器名 CSV の `index` 列です。
**近接と遠隔はIDの空間が別です。** ナターシャ・ティアラ・ユウェルの3名は遠隔側の
CSV から、それ以外は近接側から取ってください。本ツールは取り違えを検出できません。
別の武器が入るだけです。

## 安全策

書き込み前に往復検証を行います。復号 → 改変 → 再パック → 再度復号し、改変後の平文と
一致しない場合は何も書きません。

テーブルの位置はバイト列の照合で特定し、全レコードのキャラクターIDが期待値と一致
することを確認してから改変します。レイアウトの異なるクライアントでは、誤った位置へ
書き込まずに中断します。

## 解析の経緯

レコード構造・キャラクターID対応・レコード番号・制約の根拠は
[docs/table-format.md](docs/table-format.md) にまとめてあります。

要点だけ記すと、このテーブルはキャラクター単位で並んでいません。1名分の12枠が配列
全体に散らばっています。そのため「あるキャラのHR武器5本が近くに固まっている場所」
を探しても見つからず、序盤の探索を空振りさせました。

決め手になったのは、後期に追加されたレイラ・クロエ・グラハムの**防具**IDでした。
初期11名の防具IDは名簿順の等差数列で表現できてしまうため針になりませんが、この3名
は数列から外れた任意の値を持ちます。防具4部位が128バイト以内に同居する箇所は偶然
では生じません。これが当たった瞬間にレコード長が確定しました。

## ライセンス

MIT です。[LICENSE](LICENSE) を参照してください。

本ツールは暗号と圧縮の処理を FrontierTextHandler から実行時に読み込みます。同
プロジェクトは GPL-3.0 です。スクリプト単体ではなく結合物として再配布される場合は、
両ライセンスの関係を確認したうえで進めてください。

モンスターハンター フロンティア は株式会社カプコンの著作物であり、2019年12月に
サービスを終了しています。本リポジトリはゲームアセット・復号済みデータ・カプコンが
提供する処理の再実装を一切含みません。含まれるのはオフセットとフィールドの対応表、
および手元のファイルを編集するスクリプトのみです。
