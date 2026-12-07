"""Publish the new artwork in a separate USB webcam ZIP."""
from export_motion5_webcam import webcam_html, write_zip
from retexture_nari import retexture


def main():
    html = retexture(webcam_html()).replace("MOTION-5 USB WEBCAM", "MOTION-5 NARI")
    write_zip(html.encode("utf-8"), "lunaris_motion5_nari_webcam.zip")


if __name__ == "__main__":
    main()
