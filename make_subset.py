import os
import random
import shutil
import yaml

random.seed(42)
SRC = "datasets/helmet"
DST = "datasets/helmet_small"
COUNTS = {"train": 900, "valid": 150}

for split, n in COUNTS.items():
    imgs = sorted(os.listdir(f"{SRC}/{split}/images"))
    pick = random.sample(imgs, min(n, len(imgs)))
    os.makedirs(f"{DST}/{split}/images", exist_ok=True)
    os.makedirs(f"{DST}/{split}/labels", exist_ok=True)
    for name in pick:
        shutil.copy(f"{SRC}/{split}/images/{name}", f"{DST}/{split}/images/{name}")
        label = os.path.splitext(name)[0] + ".txt"
        src_label = f"{SRC}/{split}/labels/{label}"
        if os.path.exists(src_label):
            shutil.copy(src_label, f"{DST}/{split}/labels/{label}")
    print(split, len(pick), "images copied")

d = yaml.safe_load(open(f"{SRC}/data.yaml"))
d["path"] = os.path.abspath(DST).replace("\\", "/")
d["train"] = "train/images"
d["val"] = "valid/images"
d.pop("test", None)
yaml.dump(d, open(f"{DST}/data.yaml", "w"))
print(d["names"])
