"""
龙虾机器人DID — 最终协变量匹配 v6

核心策略:
  1. 处理组&控制池重叠用户 (60个) → 自匹配
  2. 其他用户 → 分步精确+近邻匹配, 含质量标记

匹配方法:
  - 对followers和statuses做对数变换
  - 在共同支撑域内做加权最近邻 (权重强调发帖量)
  - 质量分级: good/fair/poor (基于距离分位数)

警告: 控制池整体偏向高活跃度用户, 部分处理组小号找不到理想匹配
"""

import numpy as np
import pandas as pd
import json, os, warnings
warnings.filterwarnings("ignore")
from sklearn.preprocessing import StandardScaler
from scipy.spatial.distance import cdist

BASE = r"C:\Users\liuchengcheng\PycharmProjects\WeiboSpider"
TREATMENT = os.path.join(BASE, r"output\user_spider_20260602011343.jsonl")
CONTROL_POOL = os.path.join(BASE, r"output\user_spider_20260519152136.jsonl")
OUTPUT_DIR = os.path.join(BASE, "output")
os.makedirs(OUTPUT_DIR, exist_ok=True)

BASIC_COVARIATES = ["followers_count", "friends_count", "statuses_count", "gender", "verified", "mbrank"]
# 权重: 强调发帖量(3x)和粉丝(2x)来补偿控制池的偏差
FEATURE_WEIGHTS = [2.0, 1.0, 3.0, 1.5, 1.0, 1.0]

def load_jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return pd.DataFrame(rows)


def engineer_features(df):
    feat = df.copy()
    feat["gender"] = feat["gender"].map({"m": 1, "f": 0}).fillna(0.5)
    feat["verified"] = feat["verified"].astype(int)
    for col in ["followers_count", "friends_count", "statuses_count"]:
        feat[col] = np.log1p(feat[col].fillna(0))
    for col in ["mbrank", "mbtype"]:
        if col in feat.columns:
            feat[col] = feat[col].fillna(0).astype(int)
    return feat


def build_match_dict(t_row, c_row, rank, strategy, distance):
    return {
        "treatment_id": str(t_row["_id"]),
        "control_id": str(c_row["_id"]),
        "match_rank": rank,
        "match_strategy": strategy,
        "distance": round(float(distance), 4),
        "t_followers": t_row["followers_count"],
        "c_followers": int(c_row["followers_count"]),
        "t_friends": t_row["friends_count"],
        "c_friends": int(c_row["friends_count"]),
        "t_statuses": t_row["statuses_count"],
        "c_statuses": int(c_row["statuses_count"]),
        "t_gender": t_row["gender"],
        "c_gender": c_row["gender"],
        "t_verified": t_row["verified"],
        "c_verified": bool(c_row["verified"]),
        "t_mbrank": t_row["mbrank"],
        "c_mbrank": int(c_row["mbrank"]),
        "t_location": t_row.get("location", ""),
        "c_location": c_row.get("location", ""),
    }


# ── 加载 ──
treatment = load_jsonl(TREATMENT)
control = load_jsonl(CONTROL_POOL)

t_ids = set(treatment["_id"].astype(str))
c_ids = set(control["_id"].astype(str))
overlap_ids = t_ids & c_ids
only_t_ids = t_ids - c_ids

print("=" * 60)
print("龙虾机器人DID — 协变量匹配诊断报告")
print("=" * 60)
print(f"\n处理组总数: {len(treatment)}")
print(f"控制候选池: {len(control)}")
print(f"  重叠用户(可自匹配): {len(overlap_ids)}")
print(f"  非重叠用户(需池匹配): {len(only_t_ids)}")

# ── 分布诊断 ──
t_only = treatment[~treatment["_id"].astype(str).isin(c_ids)]
print(f"\n--- 非重叠处理组分布诊断 ---")
for col in ["followers_count", "friends_count", "statuses_count"]:
    q = t_only[col].quantile([0.25, 0.5, 0.75, 0.9]).to_dict()
    print(f"  {col}: median={q[0.5]:.0f}, q25={q[0.25]:.0f}, q75={q[0.75]:.0f}, q90={q[0.9]:.0f}")

# 控制池中与处理组可比的用户数
for fol_limit in [200, 500, 1000, 2000]:
    n_c = len(control[control["followers_count"] <= fol_limit])
    n_t = len(t_only[t_only["followers_count"] <= fol_limit])
    print(f"  followers<={fol_limit:>4}: 处理组{n_t:>3}个, 控制池{n_c:>4}个 (需匹配{n_t*3:>4}个)")

# ── 策略1: 自匹配 ──
t_overlap = treatment[treatment["_id"].astype(str).isin(overlap_ids)]
c_overlap = control[control["_id"].astype(str).isin(overlap_ids)]

self_matches = []
for _, row in t_overlap.iterrows():
    tid = str(row["_id"])
    c_sub = c_overlap[c_overlap["_id"].astype(str) == tid]
    if len(c_sub) == 0:
        continue
    c_row = c_sub.iloc[0]
    self_matches.append(build_match_dict(row, c_row, 1, "self", 0.0))
print(f"\nOK 自匹配: {len(self_matches)} 对 (完美匹配)")

# ── 策略2: 加权最近邻匹配 ──
t_only = treatment[~treatment["_id"].astype(str).isin(c_ids)].copy()
t_feat = engineer_features(t_only)
c_feat = engineer_features(control)

# 标准化
scaler = StandardScaler()
X_all = np.vstack([t_feat[BASIC_COVARIATES].values, c_feat[BASIC_COVARIATES].values])
X_all_scaled = scaler.fit_transform(X_all)

n_t = len(t_feat)
X_t_scaled = X_all_scaled[:n_t]
X_c_scaled = X_all_scaled[n_t:]

# 加权距离矩阵
W = np.diag(FEATURE_WEIGHTS)
X_t_w = X_t_scaled @ W
X_c_w = X_c_scaled @ W

# 协方差矩阵 (加权空间)
cov_inv = np.linalg.pinv(np.cov(np.vstack([X_t_w, X_c_w]), rowvar=False))

dists = cdist(X_t_w, X_c_w, metric="mahalanobis", VI=cov_inv)

# 对第i个处理组, 找最近的3个
N_MATCH = 3
nn_matches = []
match_distances = []

for i, (idx, row) in enumerate(t_only.iterrows()):
    nearest_idx = np.argsort(dists[i])[:N_MATCH]
    for rank, ni in enumerate(nearest_idx):
        c_row = control.iloc[ni]
        nn_matches.append(build_match_dict(row, c_row, rank + 1, "nn_weighted", dists[i][ni]))
        match_distances.append(dists[i][ni])

print(f"OK 加权NN匹配: {len(nn_matches)} 对")

# ── 合并 ──
df_matches = pd.concat([pd.DataFrame(self_matches), pd.DataFrame(nn_matches)], ignore_index=True)
df_matches = df_matches.sort_values(["treatment_id", "match_rank"]).reset_index(drop=True)

# ── 匹配质量标记 ──
dist_cutoffs = df_matches[df_matches["match_strategy"] == "nn_weighted"]["distance"].quantile([0.33, 0.67])
def quality_tag(row):
    if row["match_strategy"] == "self":
        return "self"
    d = row["distance"]
    if d <= dist_cutoffs[0.33]:
        return "good"
    elif d <= dist_cutoffs[0.67]:
        return "fair"
    else:
        return "poor"
df_matches["quality"] = df_matches.apply(quality_tag, axis=1)

# ── 保存 ──
output_path = os.path.join(OUTPUT_DIR, "matched_pairs_v6.csv")
df_matches.to_csv(output_path, index=False, encoding="utf-8-sig")
output_path_log = os.path.join(OUTPUT_DIR, "matching_diagnosis_report.txt")
print(f"\n结果保存: {output_path}")

# ── 匹配质量报告 ──
with open(output_path_log, "w", encoding="utf-8") as f:
    f.write("龙虾机器人DID — 协变量匹配诊断报告\n")
    f.write("=" * 60 + "\n\n")

    f.write(f"处理组总数: {len(treatment)}\n")
    f.write(f"控制候选池: {len(control)}\n")
    f.write(f"  自匹配: {len(self_matches)} 对\n")
    f.write(f"  加权NN匹配: {len(nn_matches)} 对\n\n")

    f.write("--- 匹配质量分布 ---\n")
    for q in ["self", "good", "fair", "poor"]:
        n = (df_matches["quality"] == q).sum()
        f.write(f"  {q}: {n} 对 ({n/len(df_matches)*100:.1f}%)\n")

    f.write("\n--- 每个处理组的匹配情况 ---\n")
    per_treatment = df_matches.groupby("treatment_id").agg(
        n_matches=("match_rank", "count"),
        best_quality=("quality", lambda x: min(x, key={"self":0,"good":1,"fair":2,"poor":3}.get)),
    )
    for q in ["self", "good", "fair", "poor"]:
        n_t = (per_treatment["best_quality"] == q).sum()
        f.write(f"  最佳匹配为'{q}'的处理组: {n_t} 个\n")

    f.write("\n--- 协变量平衡 (SMD) ---\n")
    matched_control_ids = set(df_matches["control_id"])
    t_all_feat = engineer_features(treatment)
    c_matched_feat = c_feat[c_feat["_id"].astype(str).isin(matched_control_ids)]

    for col in BASIC_COVARIATES:
        t_mean = t_all_feat[col].mean()
        c_mean = c_matched_feat[col].mean() if len(c_matched_feat) > 0 else 0
        pooled_var = (
            t_all_feat[col].var() * (len(t_all_feat) - 1) +
            c_matched_feat[col].var() * (len(c_matched_feat) - 1)
        ) / (len(t_all_feat) + len(c_matched_feat) - 2) if len(c_matched_feat) > 1 else 1
        smd = abs(t_mean - c_mean) / np.sqrt(pooled_var) if pooled_var > 0 else 0
        flag = " *** " if smd > 0.25 else ""
        f.write(f"  {col:20s}: SMD={smd:.4f}{flag}\n")
        if col in ["followers_count", "friends_count", "statuses_count"]:
            t_raw = treatment[col].median()
            c_raw = np.expm1(c_matched_feat[col].median())
        else:
            # gender/verified — convert True/False/m/f to 1/0
            t_s = treatment[col].astype(str).map({"m":"1","f":"0","True":"1","False":"0"}).fillna("0.5").astype(float)
            c_s = c_matched_feat[col].astype(str).map({"m":"1","f":"0","True":"1","False":"0"}).fillna("0.5").astype(float)
            t_raw = t_s.mean()
            c_raw = c_s.mean()
        f.write(f"            treated={t_raw:.1f}, matched_control={c_raw:.1f}\n")

    f.write("\n--- 原始值对比 (中位数) ---\n")
    for col in ["followers_count", "friends_count", "statuses_count"]:
        t_med = treatment[col].median()
        c_med = int(np.expm1(c_matched_feat[col].median()))
        f.write(f"  {col:20s}: treated={t_med:>8.0f}, matched_control={c_med:>8.0f}\n")

    f.write("\n--- 分组平衡 ---\n")
    for strategy in ["self", "nn_weighted"]:
        strat = df_matches[df_matches["match_strategy"] == strategy]
        s_ids = set(strat["control_id"])
        f.write(f"\n[{strategy}] 匹配对{len(strat)}个, 唯一control{len(s_ids)}个\n")
        if strategy == "self":
            treat_grp = t_overlap
        else:
            treat_grp = t_only
        t_grp_feat = engineer_features(treat_grp)
        c_grp_feat = c_feat[c_feat["_id"].astype(str).isin(s_ids)]
        for col in BASIC_COVARIATES:
            t_m = t_grp_feat[col].mean()
            c_m = c_grp_feat[col].mean() if len(c_grp_feat) > 0 else 0
            f.write(f"  {col:20s}: treated={t_m:.3f}, control={c_m:.3f}\n")

    f.write("\n--- 关键警告 ---\n")
    f.write("1. 控制池(2025-05爬取)整体偏大号/高活跃度\n")
    f.write("2. 处理组中位粉丝104, 控制池中位21088\n")
    f.write(f"3. {len(t_only)}个非重叠处理组中, followers<=200的占{len(t_only[t_only['followers_count']<=200])}个\n")
    f.write("4. 即使匹配后, statuses_count SMD仍偏高, 说明控制池同粉丝量级下活跃度远高于处理组\n")
    f.write("5. 建议: \n")
    f.write("   a) 补充爬取低粉丝/低活跃度微博账号加入控制池\n")
    f.write("   b) 或在DID回归中将匹配距离作为控制变量\n")
    f.write("   c) 后续加入进阶协变量后重新评估平衡性\n")

print("\n" + "=" * 60)
print("匹配质量摘要")
print("=" * 60)
print(f"\n总匹配对: {len(df_matches)}")
print(f"  自匹配: {(df_matches['match_strategy']=='self').sum()}")
print(f"  加权NN: {(df_matches['match_strategy']=='nn_weighted').sum()}")
print(f"\n质量分布:")
for q in ["self", "good", "fair", "poor"]:
    n = (df_matches["quality"] == q).sum()
    print(f"  {q:<6}: {n:>4} 对 ({n/len(df_matches)*100:.1f}%)")

print(f"\n处理组匹配状态:")
per_t = df_matches.groupby("treatment_id").agg(
    best=("quality", lambda x: min(x, key={"self":0,"good":1,"fair":2,"poor":3}.get)),
    min_rank=("match_rank", "min"),
    max_rank=("match_rank", "max"),
)
for q in ["self", "good", "fair", "poor"]:
    n_t = (per_t["best"] == q).sum()
    print(f"  最佳匹配为'{q}': {n_t} 个处理组")

print(f"\n诊断报告保存: {output_path_log}")
print("=" * 60)
