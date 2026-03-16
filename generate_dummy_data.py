"""
医療データ統合ダミーデータ生成スクリプト
BET-A（FHIR変換）、BET-B（匿名化）、BET-C（分析基盤）共通テスト入力
次世代医療基盤法 BET-B 入力スキーマ準拠
"""

import csv
import hashlib
import json
import random
import os
from datetime import date, timedelta

# ── 定数定義 ─────────────────────────────────────────────────────────────

RANDOM_SEED = 42
NUM_RECORDS = 5000
OUTPUT_CSV  = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dummy_medical_data.csv")

random.seed(RANDOM_SEED)

# マスターデータ
PREFECTURES = [
    ("01", "北海道"), ("13", "東京都"), ("14", "神奈川県"),
    ("23", "愛知県"), ("27", "大阪府"), ("40", "福岡県"),
]

POSTAL_PREFIXES = {
    "01": ["060", "061", "062", "063", "064"],
    "13": ["100", "101", "102", "110", "130", "150", "160", "170"],
    "14": ["210", "220", "221", "222", "230", "240"],
    "23": ["450", "460", "461", "462", "463", "464", "470", "480", "490"],
    "27": ["530", "531", "532", "540", "550", "560", "570", "580", "590"],
    "40": ["810", "811", "812", "813", "820", "830"],
}

SURNAMES = [
    "佐藤", "鈴木", "高橋", "田中", "伊藤", "渡辺", "山本", "中村",
    "小林", "加藤", "吉田", "山田", "佐々木", "山口", "松本", "井上",
    "木村", "林", "清水", "山崎",
]
GIVEN_NAMES_M = [
    "太郎", "健一", "大輔", "誠", "浩二", "和彦", "雄一", "隆",
    "正男", "哲也", "慶太", "翔", "拓也", "直樹", "俊介",
]
GIVEN_NAMES_F = [
    "花子", "恵子", "美咲", "由美", "幸子", "真由美", "さくら",
    "あゆみ", "愛", "奈々", "理沙", "千春", "明日香", "菜々子", "優子",
]

DISEASE_CODES = [
    "E11",  # 2型糖尿病
    "I10",  # 本態性高血圧症
    "E78",  # 高コレステロール血症
    "J06",  # 急性上気道感染症
    "M54",  # 背部痛
    "K29",  # 胃炎
    "Z00",  # 一般的健康診断
    "F32",  # うつ病エピソード  ← センシティブ
    "C18",  # 結腸の悪性新生物 ← センシティブ
    "B20",  # HIV感染症        ← センシティブ
]

CANCER_TYPES = ["C18", "C34", "C50", "C61", "C16", "なし", "なし", "なし", "なし", "なし"]

INSURER_NUMBERS = [
    "01234567", "12345678", "23456789",
    "34567890", "45678901", "56789012",
]

INSTITUTION_CODES = [
    "4130001234", "4130002345", "2730003456",
    "1330004567", "4030005678", "2330006789",
]

# ── ユーティリティ関数 ────────────────────────────────────────────────────

def random_date(start_year: int, end_year: int) -> date:
    start = date(start_year, 1, 1)
    end   = date(end_year, 12, 31)
    return start + timedelta(days=random.randint(0, (end - start).days))

def pseudo_id(seed_val: str) -> str:
    """SHA-256 + salt による仮名化ID（16文字）"""
    salt = "mvp_demo_salt_2025"
    return hashlib.sha256(f"{salt}{seed_val}".encode()).hexdigest()[:16].upper()

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def gauss_int(mu, sigma, lo, hi):
    return clamp(int(random.gauss(mu, sigma)), lo, hi)

def gauss_float(mu, sigma, lo, hi, digits=1):
    return round(clamp(random.gauss(mu, sigma), lo, hi), digits)

# ── レコード生成 ──────────────────────────────────────────────────────────

def generate_record(idx: int) -> dict:
    gender = random.choice([1, 2])  # 1=男性 2=女性
    birthday = random_date(1950, 1990)
    age = (date(2025, 4, 15) - birthday).days // 365

    surname    = random.choice(SURNAMES)
    given_name = random.choice(GIVEN_NAMES_M if gender == 1 else GIVEN_NAMES_F)
    full_name  = f"{surname} {given_name}"
    kana_name  = f"テスト カナ{idx:03d}"

    prefecture_code, prefecture_name = random.choice(PREFECTURES)
    postal_prefix = random.choice(POSTAL_PREFIXES[prefecture_code])
    postal_suffix  = f"{random.randint(0, 9999):04d}"
    postal_code    = f"{postal_prefix}-{postal_suffix}"
    address = f"{prefecture_name}{random.choice(['市', '区', '町'])}テスト{random.randint(1,9)}-{random.randint(1,20)}-{random.randint(1,10)}"

    insurer_number      = random.choice(INSURER_NUMBERS)
    insured_card_number = f"{random.randint(10000000, 99999999)}"

    exam_date        = random_date(2024, 2025)
    institution_code = random.choice(INSTITUTION_CODES)

    # ── 身体計測 ──
    height = gauss_float(165 if gender == 1 else 154, 8, 140, 195)
    weight = gauss_float(68  if gender == 1 else 55,  12, 35, 120)
    bmi    = round(weight / ((height / 100) ** 2), 1)
    waist  = gauss_float(82  if gender == 1 else 76,  10, 55, 120)

    # ── 血圧 ──
    systolic_bp  = gauss_int(122, 18, 80, 210)
    diastolic_bp = gauss_int(76,  12, 50, 130)

    # ── 血液検査 ──
    hdl_cholesterol      = gauss_int(58,  15, 20, 110)
    ldl_cholesterol      = gauss_int(120, 30, 50, 250)
    triglyceride         = gauss_int(120, 60, 30, 500)
    ast                  = gauss_int(25,  10, 8,  200)
    alt                  = gauss_int(25,  15, 4,  300)
    gamma_gtp            = gauss_int(35,  30, 8,  500)
    fasting_blood_sugar  = gauss_int(96,  18, 60, 350)
    hba1c                = gauss_float(5.6, 0.8, 4.0, 14.0)

    # ── 尿検査（1=陰性 ～ 5=強陽性）──
    urine_sugar   = random.choices([1, 2, 3, 4, 5], weights=[80, 8, 6, 4, 2])[0]
    urine_protein = random.choices([1, 2, 3, 4, 5], weights=[75, 12, 7, 4, 2])[0]

    # ── 問診 ──
    smoking_history = random.choices([1, 2], weights=[35, 65])[0]

    # ── 機密属性（低確率で陽性） ──
    disease_code       = random.choice(DISEASE_CODES)
    mental_disorder_flg = 1 if disease_code == "F32" else random.choices([0, 1], weights=[93, 7])[0]
    hiv_flg             = 1 if disease_code == "B20" else random.choices([0, 1], weights=[99, 1])[0]
    cancer_type_raw     = disease_code if disease_code in ["C18", "C34", "C50", "C61", "C16"] \
                          else random.choices(["C18","C34","C50","なし"], weights=[2,2,2,94])[0]
    cancer_type         = cancer_type_raw if cancer_type_raw != "なし" else ""

    # ── 分析用属性 ──
    employer_code    = f"EMP{random.randint(1000, 9999)}"
    specified_disease_code = random.choices(["", "110", "055", "003"], weights=[85, 7, 5, 3])[0]
    medical_cost     = gauss_int(45000, 80000, 0, 2000000)
    exam_year_month  = exam_date.strftime("%Y-%m")

    return {
        # === 直接識別子 ===
        "patient_name":         full_name,
        "patient_kana":         kana_name,
        "address":              address,
        "phone":                f"0{random.randint(90,99)}-{random.randint(1000,9999)}-{random.randint(1000,9999)}",
        "my_number":            f"{random.randint(100000000000, 999999999999)}",
        "insured_card_number":  insured_card_number,
        # === 管理用 ===
        "patient_id":           f"P{idx:05d}",
        "insurer_number":       insurer_number,
        "institution_code":     institution_code,
        # === 準識別子 ===
        "birthday":             birthday.strftime("%Y%m%d"),
        "gender":               gender,
        "postal_code":          postal_code,
        "prefecture_code":      prefecture_code,
        "employer_code":        employer_code,
        "disease_code":         disease_code,
        # === 健診データ ===
        "exam_date":            exam_date.strftime("%Y%m%d"),
        "height":               height,
        "weight":               weight,
        "bmi":                  bmi,
        "waist":                waist,
        "systolic_bp":          systolic_bp,
        "diastolic_bp":         diastolic_bp,
        "hdl_cholesterol":      hdl_cholesterol,
        "ldl_cholesterol":      ldl_cholesterol,
        "triglyceride":         triglyceride,
        "ast":                  ast,
        "alt":                  alt,
        "gamma_gtp":            gamma_gtp,
        "fasting_blood_sugar":  fasting_blood_sugar,
        "hba1c":                hba1c,
        "urine_sugar":          urine_sugar,
        "urine_protein":        urine_protein,
        "smoking_history":      smoking_history,
        # === 機密属性 ===
        "mental_disorder_flg":  mental_disorder_flg,
        "hiv_flg":              hiv_flg,
        "cancer_type":          cancer_type,
        "specified_disease_code": specified_disease_code,
        # === 分析用属性 ===
        "exam_year_month":      exam_year_month,
        "medical_cost":         medical_cost,
    }

# ── メイン ────────────────────────────────────────────────────────────────

def main():

    records = [generate_record(i + 1) for i in range(NUM_RECORDS)]

    fieldnames = list(records[0].keys())
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)

    print(f"✅ ダミーデータ生成完了: {OUTPUT_CSV}")
    print(f"   レコード数 : {NUM_RECORDS}")
    print(f"   カラム数   : {len(fieldnames)}")

    # 簡易サマリー
    genders = [r["gender"] for r in records]
    ages = [(date(2025,4,15) - date(int(r["birthday"][:4]), int(r["birthday"][4:6]), int(r["birthday"][6:8]))).days // 365 for r in records]
    mental = sum(r["mental_disorder_flg"] for r in records)
    hiv    = sum(r["hiv_flg"] for r in records)
    cancer = sum(1 for r in records if r["cancer_type"])
    print(f"\n📊 統計サマリー:")
    print(f"   男性: {genders.count(1)}名 / 女性: {genders.count(2)}名")
    print(f"   年齢: {min(ages)}-{max(ages)}歳 (平均 {sum(ages)/len(ages):.1f}歳)")
    print(f"   精神疾患フラグ陽性: {mental}名")
    print(f"   HIV陽性: {hiv}名")
    print(f"   悪性腫瘍あり: {cancer}名")

if __name__ == "__main__":
    main()
