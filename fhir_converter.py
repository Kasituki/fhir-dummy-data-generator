"""
BET-A MVP: 特定健診CSV → FHIR R4 Bundle（JP Core準拠）変換スクリプト
手続き型シンプル実装 / エラーハンドリング最小限
入力: dummy_medical_data.csv
出力: fhir_bundles/ ディレクトリ配下に患者ごとのJSONファイル
"""

import csv
import json
import hashlib
import os
from datetime import date

_BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
INPUT_CSV   = os.path.join(_BASE_DIR, "dummy_medical_data.csv")
OUTPUT_DIR  = os.path.join(_BASE_DIR, "fhir_bundles")

# ── LOINC / JLAC10 マッピングテーブル ─────────────────────────────────────

OBSERVATION_MAP = [
    # (csvカラム, fhir_id_suffix, loinc_code, loinc_display, jlac10_code, jlac10_display, unit_code, unit_display, category)
    ("height",           "height",   "8302-2",  "Body height",                      "9N006000000000001", "身長",           "cm",     "cm",    "vital-signs"),
    ("weight",           "weight",   "29463-7", "Body weight",                      "9N010000000000001", "体重",           "kg",     "kg",    "vital-signs"),
    ("bmi",              "bmi",      "39156-5", "Body mass index (BMI)",             None,                "BMI",            "kg/m2",  "kg/m2", "vital-signs"),
    ("waist",            "waist",    "56086-2", "Waist Circumference at umbilicus",  "9N016000000000001", "腹囲",           "cm",     "cm",    "vital-signs"),
    ("systolic_bp",      "sbp",      "8480-6",  "Systolic blood pressure",           "2B200000001930101", "収縮期血圧",     "mm[Hg]", "mmHg",  "vital-signs"),
    ("diastolic_bp",     "dbp",      "8462-4",  "Diastolic blood pressure",          "2B220000001930101", "拡張期血圧",     "mm[Hg]", "mmHg",  "vital-signs"),
    ("hdl_cholesterol",  "hdl",      "2085-9",  "Cholesterol in HDL",                "3F076000001930101", "HDLコレステロール","mg/dL","mg/dL", "laboratory"),
    ("ldl_cholesterol",  "ldl",      "13457-7", "Cholesterol in LDL",                "3F070000001930101", "LDLコレステロール","mg/dL","mg/dL", "laboratory"),
    ("triglyceride",     "tg",       "2571-8",  "Triglyceride",                      "3F015000001930101", "中性脂肪",       "mg/dL",  "mg/dL", "laboratory"),
    ("ast",              "ast",      "1920-8",  "Aspartate aminotransferase",        "3B045000001930101", "AST(GOT)",       "U/L",    "U/L",   "laboratory"),
    ("alt",              "alt",      "1742-6",  "Alanine aminotransferase",          "3B090000001930101", "ALT(GPT)",       "U/L",    "U/L",   "laboratory"),
    ("gamma_gtp",        "ggt",      "2324-2",  "Gamma glutamyl transferase",        "3B070000001930101", "γ-GTP",         "U/L",    "U/L",   "laboratory"),
    ("fasting_blood_sugar","fbg",    "1558-6",  "Fasting glucose",                   "3D010000001930101", "空腹時血糖",     "mg/dL",  "mg/dL", "laboratory"),
    ("hba1c",            "hba1c",    "59261-8", "Hemoglobin A1c/Hemoglobin.total",   "3D010000001930101", "HbA1c(NGSP)",   "%",      "%",     "laboratory"),
]

# 定性検査（尿糖・尿蛋白）のコードマッピング
QUALITATIVE_CODE = {1: "260385009", 2: "441614007", 3: "260373001", 4: "260364009", 5: "260347006"}
QUALITATIVE_DISP = {1: "陰性(-)", 2: "疑陽性(±)", 3: "陽性(+)", 4: "陽性(++)", 5: "陽性(+++)"}

# 解釈コード（血圧・血糖の基準値判定）
def bp_interpretation(systolic):
    if systolic >= 140: return ("H", "High")
    if systolic >= 130: return ("HH", "Critical high")
    return ("N", "Normal")

def hba1c_interpretation(val):
    val = float(val)
    if val >= 6.5: return ("H", "High")
    if val >= 6.0: return ("HH", "Critical high")
    return ("N", "Normal")

# ── 変換関数群 ────────────────────────────────────────────────────────────

def make_patient_resource(row):
    gender_map = {"1": "male", "2": "female"}
    bday_raw = row["birthday"]  # YYYYMMDD
    bday_fmt = f"{bday_raw[:4]}-{bday_raw[4:6]}-{bday_raw[6:8]}"

    return {
        "fullUrl": f"urn:uuid:patient-{row['patient_id']}",
        "resource": {
            "resourceType": "Patient",
            "id": row["patient_id"],
            "meta": {
                "profile": [
                    "http://jpfhir.jp/fhir/core/StructureDefinition/JP_Patient"
                ]
            },
            "identifier": [
                {
                    "system": f"urn:oid:1.2.392.100495.20.3.51.1{row['insurer_number']}",
                    "value": row["patient_id"]
                }
            ],
            "gender": gender_map.get(str(row["gender"]), "unknown"),
            "birthDate": bday_fmt
        }
    }


def make_observation_entry(row, csv_col, id_suffix, loinc_code, loinc_display,
                            jlac10_code, jlac10_display, unit_code, unit_display, category):
    raw_val = row.get(csv_col, "")
    if raw_val == "" or raw_val is None:
        return None

    pid = row["patient_id"]
    exam_raw = row["exam_date"]
    exam_date = f"{exam_raw[:4]}-{exam_raw[4:6]}-{exam_raw[6:8]}"
    obs_id = f"obs-{id_suffix}-{pid}"

    # コーディング組み立て
    coding = [
        {
            "system": "http://loinc.org",
            "code": loinc_code,
            "display": loinc_display
        }
    ]
    if jlac10_code:
        coding.append({
            "system": "http://jpfhir.jp/fhir/Common/CodeSystem/JP_JLAC10_VS",
            "code": jlac10_code,
            "display": jlac10_display
        })

    entry = {
        "fullUrl": f"urn:uuid:{obs_id}",
        "resource": {
            "resourceType": "Observation",
            "id": obs_id,
            "status": "final",
            "category": [
                {
                    "coding": [
                        {
                            "system": "http://terminology.hl7.org/CodeSystem/observation-category",
                            "code": category
                        }
                    ]
                }
            ],
            "code": {"coding": coding},
            "subject": {"reference": f"urn:uuid:patient-{pid}"},
            "effectiveDateTime": exam_date,
            "valueQuantity": {
                "value": float(raw_val),
                "unit": unit_display,
                "system": "http://unitsofmeasure.org",
                "code": unit_code
            }
        }
    }

    # 収縮期血圧の解釈コード付与
    if csv_col == "systolic_bp":
        interp_code, interp_disp = bp_interpretation(float(raw_val))
        entry["resource"]["interpretation"] = [
            {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation",
                         "code": interp_code, "display": interp_disp}]}
        ]

    # HbA1cの基準値レンジ付与
    if csv_col == "hba1c":
        interp_code, interp_disp = hba1c_interpretation(raw_val)
        entry["resource"]["interpretation"] = [
            {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation",
                         "code": interp_code, "display": interp_disp}]}
        ]
        entry["resource"]["referenceRange"] = [
            {"low": {"value": 4.6, "unit": "%"},
             "high": {"value": 6.2, "unit": "%"},
             "text": "基準値 4.6-6.2%"}
        ]

    # BMIはheight/weightから派生
    if csv_col == "bmi":
        entry["resource"]["derivedFrom"] = [
            {"reference": f"urn:uuid:obs-height-{pid}"},
            {"reference": f"urn:uuid:obs-weight-{pid}"}
        ]

    return entry


def make_qualitative_observation(row, csv_col, loinc_code, loinc_display, obs_suffix):
    raw_val = row.get(csv_col, "")
    if raw_val == "":
        return None

    code_val = int(float(raw_val))
    pid = row["patient_id"]
    exam_raw = row["exam_date"]
    exam_date = f"{exam_raw[:4]}-{exam_raw[4:6]}-{exam_raw[6:8]}"

    return {
        "fullUrl": f"urn:uuid:obs-{obs_suffix}-{pid}",
        "resource": {
            "resourceType": "Observation",
            "id": f"obs-{obs_suffix}-{pid}",
            "status": "final",
            "category": [
                {"coding": [
                    {"system": "http://terminology.hl7.org/CodeSystem/observation-category",
                     "code": "laboratory"}
                ]}
            ],
            "code": {
                "coding": [
                    {"system": "http://loinc.org", "code": loinc_code, "display": loinc_display}
                ]
            },
            "subject": {"reference": f"urn:uuid:patient-{pid}"},
            "effectiveDateTime": exam_date,
            "valueCodeableConcept": {
                "coding": [
                    {"system": "http://snomed.info/sct",
                     "code": QUALITATIVE_CODE.get(code_val, ""),
                     "display": QUALITATIVE_DISP.get(code_val, "")}
                ]
            }
        }
    }


def make_smoking_observation(row):
    raw_val = row.get("smoking_history", "")
    if raw_val == "":
        return None

    pid = row["patient_id"]
    exam_raw = row["exam_date"]
    exam_date = f"{exam_raw[:4]}-{exam_raw[4:6]}-{exam_raw[6:8]}"
    smoking_val = int(float(raw_val))

    snomed_code = "77176002" if smoking_val == 1 else "8392000"
    snomed_disp = "Smoker" if smoking_val == 1 else "Non-smoker"

    return {
        "fullUrl": f"urn:uuid:obs-smoking-{pid}",
        "resource": {
            "resourceType": "Observation",
            "id": f"obs-smoking-{pid}",
            "status": "final",
            "category": [
                {"coding": [
                    {"system": "http://terminology.hl7.org/CodeSystem/observation-category",
                     "code": "social-history"}
                ]}
            ],
            "code": {
                "coding": [
                    {"system": "http://loinc.org", "code": "72166-2", "display": "Tobacco smoking status"}
                ]
            },
            "subject": {"reference": f"urn:uuid:patient-{pid}"},
            "effectiveDateTime": exam_date,
            "valueCodeableConcept": {
                "coding": [
                    {"system": "http://snomed.info/sct", "code": snomed_code, "display": snomed_disp}
                ]
            }
        }
    }


def row_to_fhir_bundle(row):
    """1レコード → FHIR R4 Bundle"""
    pid = row["patient_id"]
    exam_raw = row["exam_date"]
    exam_ts  = f"{exam_raw[:4]}-{exam_raw[4:6]}-{exam_raw[6:8]}T00:00:00+09:00"

    entries = []

    # Patient
    entries.append(make_patient_resource(row))

    # 量的Observation（検査値）
    for mapping in OBSERVATION_MAP:
        entry = make_observation_entry(row, *mapping)
        if entry:
            entries.append(entry)

    # 定性Observation（尿糖・尿蛋白）
    urine_sugar_entry = make_qualitative_observation(
        row, "urine_sugar", "5792-7", "Glucose [Mass/volume] in Urine by Test strip", "urine-sugar"
    )
    if urine_sugar_entry:
        entries.append(urine_sugar_entry)

    urine_protein_entry = make_qualitative_observation(
        row, "urine_protein", "5804-0", "Protein [Mass/volume] in Urine by Test strip", "urine-protein"
    )
    if urine_protein_entry:
        entries.append(urine_protein_entry)

    # 喫煙歴
    smoking_entry = make_smoking_observation(row)
    if smoking_entry:
        entries.append(smoking_entry)

    bundle = {
        "resourceType": "Bundle",
        "id": f"checkup-bundle-{exam_raw}-{pid}",
        "meta": {
            "profile": ["http://jpfhir.jp/fhir/eClinicalSummary/StructureDefinition/JP_Bundle_eClinicalSummary"]
        },
        "type": "collection",
        "timestamp": exam_ts,
        "entry": entries
    }

    return bundle


# ── メイン ────────────────────────────────────────────────────────────────

def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    converted = 0
    skipped   = 0

    with open(INPUT_CSV, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    for row in rows:
        try:
            bundle = row_to_fhir_bundle(row)
            pid = row["patient_id"]
            out_path = os.path.join(OUTPUT_DIR, f"{pid}.json")
            with open(out_path, "w", encoding="utf-8") as fout:
                json.dump(bundle, fout, ensure_ascii=False, indent=2)
            converted += 1
        except Exception as e:
            print(f"⚠️  スキップ patient_id={row.get('patient_id','?')} 理由: {e}")
            skipped += 1

    # 最初の1件をサンプル表示
    sample_path = os.path.join(OUTPUT_DIR, "P00001.json")
    if os.path.exists(sample_path):
        with open(sample_path, encoding="utf-8") as sf:
            sample = json.load(sf)
        entry_types = [e["resource"]["resourceType"] for e in sample["entry"]]
        print(f"\n📋 P00001.json サンプル確認:")
        print(f"   Bundle.type       : {sample['type']}")
        print(f"   entry数           : {len(sample['entry'])}")
        print(f"   含まれるResource  : {set(entry_types)}")
        print(f"   timestamp         : {sample['timestamp']}")

    print(f"\n✅ FHIR変換完了")
    print(f"   変換成功 : {converted}件")
    print(f"   スキップ : {skipped}件")
    print(f"   出力先   : {OUTPUT_DIR}/")


if __name__ == "__main__":
    main()
