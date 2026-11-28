# MOTION-5 CRYSTAL（5.0.2）

お面の下のリボンから垂れる一番下のクリスタルの縁と金具が、リボンと鎖に分かれていた。元絵からクリスタルと金具を鎖レイヤーにまとめた。金具の裏にあった布地と斜めの縁取りは近くの布地で補い、リボンからはみ出して残っていたクリスタルの輪郭を除いた。中段のクリスタルの裏も、揺れると露出していた布地の穴を補った。

緑背景で正面とリボンの左右の揺れを比較した。上が修正前、下が修正後。鎖の左右の揺れも別に確認した。各パーツの動きの設定と追跡設定はMOTION-5 VISUALを引き継ぐ。

![クリスタルの比較](motion5-crystal-comparison.png)

配布物は `dist/lunaris_iphone_motion_v5_crystal_mac.zip`。別フォルダに解凍し、同梱の `起動.command` を開く。検品は配布ZIPの中継とChromiumで実施した。

```sh
python tools/export_motion5_crystal_repair.py
python tools/package_motion5_crystal_repair.py
```
