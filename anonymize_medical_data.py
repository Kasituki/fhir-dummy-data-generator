import csv
import json
import os
from datetime import datetime

# ── 設定 ─────────────────────────────────────────────────────────────
INPUT_CSV = "dummy_medical_data.csv"
OUTPUT_CSV = "anonymized_medical_data.csv"
REPORT_JSON = "anonymization_report.json"

K_VALUE = 5  # k-匿名性の基準
L_VALUE = 2  # l-多様性の基準

# 準識別子（QI）: 組み合わせで個人特定に繋がりうる属性
QUASI_IDENTIFIERS = ["age_group", "gender", "postal_prefix"]

# 機密属性（SA）: 評価対象
SENSITIVE_ATTRIBUTES = ["mental_disorder_flg", "hiv_flg", "cancer_type"]

def get_age_group(birthday_str):
    """生年月日(YYYYMMDD)から年齢階級を計算"""
    birth_date = datetime.strptime(birthday_str, "%Y%m%d")
    ref_date = datetime(2025, 4, 15)
    age = (ref_date - birth_date).days // 365
    lower = (age // 5) * 5
    return f"{lower}-{lower+4}"

def main():
    if not os.path.exists(INPUT_CSV):
        print(f"❌ {INPUT_CSV} がない。生成スクリプトを先に動かせ。")
        return

    with open(INPUT_CSV, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    total_input = len(rows)
    processed_rows = []

    # 1. 粗粒化と不要カラムの削除
    for row in rows:
        new_row = {
            "age_group": get_age_group(row["birthday"]),
            "gender": row["gender"],
            "postal_prefix": row["postal_code"][:3],
            "disease_code": row["disease_code"],
            "hba1c": row["hba1c"],
            "systolic_bp": row["systolic_bp"],
            "medical_cost": row["medical_cost"]
        }
        # 機密属性の保持
        for sa in SENSITIVE_ATTRIBUTES:
            new_row[sa] = row[sa]
        processed_rows.append(new_row)

    # 2. グループ化（QIの組み合わせごとに分類）
    groups = {}
    for row in processed_rows:
        qi_key = tuple(row[qi] for qi in QUASI_IDENTIFIERS)
        if qi_key not in groups:
            groups[qi_key] = []
        groups[qi_key].append(row)

    # 3. 検証とサプレッション
    anonymized_rows = []
    suppressed_count = 0

    for qi_key, member_rows in groups.items():
        # k-匿名性チェック
        k_count = len(member_rows)
        
        # l-多様性チェック
        l_compliant = True
        for sa in SENSITIVE_ATTRIBUTES:
            distinct_values = set(r[sa] for r in member_rows)
            if len(distinct_values) < L_VALUE:
                l_compliant = False
                break
        
        # 判定
        if k_count >= K_VALUE and l_compliant:
            for r in member_rows:
                r["k_count"] = k_count
                anonymized_rows.append(r)
        else:
            suppressed_count += len(member_rows)

    # 4. 保存
    if anonymized_rows:
        with open(OUTPUT_CSV, mode="w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=anonymized_rows[0].keys())
            writer.writeheader()
            writer.writerows(anonymized_rows)

    # 5. レポート
    report = {
        "stats": {
            "input_records": total_input,
            "output_records": len(anonymized_rows),
            "suppressed_records": suppressed_count,
            "suppression_rate": f"{(suppressed_count/total_input)*100:.2f}%"
        }
    }
    with open(REPORT_JSON, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print(f"✅ 処理完了。採用率: {100 - (suppressed_count/total_input*100):.2f}%")

if __name__ == "__main__":
    main()