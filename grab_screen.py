# -*- coding: utf-8 -*-
import os
import time
from datetime import datetime

from PIL import ImageGrab

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DIR = os.path.join(BASE_DIR, "templates")


def main():
    os.makedirs(TEMPLATE_DIR, exist_ok=True)
    input("准备好后按回车，5 秒后自动截图（请让宝箱完整显示在屏幕上）...")
    time.sleep(5)
    img = ImageGrab.grab(all_screens=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = os.path.join(TEMPLATE_DIR, f"screen_{stamp}.png")
    img.save(out)
    print(f"截图已保存：{out}")
    print("请用画图裁剪出宝箱本体，另存为 templates/chest.png")


if __name__ == "__main__":
    main()
