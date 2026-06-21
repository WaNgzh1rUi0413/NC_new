# 1) 原网络 k_center（如果以前没跑过/想重跑）— 给静态复用做底
python -u k_center\main.py --mode original --all-cities --skip-existing

# 2) 把原网络结果复制到所有 seed 的 capacity/speed_limit 槽位
python -u k_center\prepare_revised_static_centers.py

# 3) 跑 revised k_center：density / degree 真算，capacity / speed_limit 已经被第 2 步建好文件 + --skip-existing 直接跳过
python -u k_center\main.py --mode revised --all-cities --skip-existing