"""Package MOTION-5 CRYSTAL in a dedicated Mac launch folder."""
from export_motion5_crystal_repair import MODEL, VERSION
from package_motion5_visual_repair import main

if __name__ == "__main__":
    main(model_name=MODEL, version=VERSION,
         output_zip="lunaris_iphone_motion_v5_crystal_mac.zip",
         folder="Lunaris_MOTION5_CRYSTAL", release="5.0.2",
         change="リボン先端のクリスタルと金具を切り直し、揺れたときの二重表示を解消しました。")
