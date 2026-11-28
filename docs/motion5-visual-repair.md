# MOTION-5 VISUAL

基準は `codex/motion5-character-handoff` の `57fe331`。MOTION-5 の基準タグは `owl-prince-motion5-baseline-2026-10-22`。修正版の識別は MOTION-5 VISUAL（5.0.1）。

- 首の脇に位置合わせ済みの肌素材を使い、揺れで首と襟の境目が開いたときに裏から補う。
- お面下の隙間は、隣の暗い毛筋と銀色の毛束を狭い範囲で延ばす。リボンの内側に開いていた穴は、近隣の布地から補う。
- 目尻の線を髪からまつげへ戻し、外端を目の変形と瞬きに同期させる。真顔の黒目は元絵の模様と色を使い、虹彩の輪郭と白目の境界を引き直した。
- MOTION-5 の追跡設定、回転範囲、虹彩の視線移動量を使う。

## 緑背景での比較

左から正面、下向き −10°、首かしげ +5°。上がMOTION-5、下がMOTION-5 VISUAL。配布ZIP内の中継から両モデルを実際に開き、Chromiumの同じ描画範囲で取得した。下向き・首かしげに加え、反対側のかしげ、瞬き、左右向き、リボンの揺れも確認した。

![正面・下向き・首かしげの比較](motion5-visual-comparison.png)

## 配布と再生成

`dist/lunaris_iphone_motion_v5_visual_mac.zip` を別のフォルダへ解凍し、同梱の `起動.command` を開く。接続画面に MOTION-5 VISUAL が表示される。以前の版を使うときは保存してあるMOTION-5のフォルダから起動する。

```sh
python tools/export_motion5_visual_repair.py
python tools/package_motion5_visual_repair.py
```

描画には検証用の姿勢を使用。実iPhone、macOSの許可画面、OBSの確認は未実施。

首の同一領域で緑色に近い画素を数えると、下向きで22→0、+5°のかしげで201→0、反対の−5°で123→3だった。元絵との正面比較では、目元のPSNRは32.07→30.61 dBだった。虹彩の切り直しと目尻の再配分により、正面でも一部の画素が変わる。
