# fhir-dummy-data-generator

次世代医療基盤法の実証実験や、医療ヘルスケア領域のシステム開発に向けたテスト用ダミーデータ生成、およびHL7 FHIR（JP Core準拠）形式への変換スクリプトです。

## 概要
医療データ基盤の開発において、個人情報保護の観点から本番データの利用は困難です。本リポジトリは、外部ライブラリ（Faker等）に依存せず、Python標準ライブラリのみで以下の処理を実行します。

1. **特定健診ダミーCSV生成:** 直接識別子、準識別子、機密属性（精神疾患フラグ等）、分析用属性を網羅した統計的ダミーデータの生成。
2. **FHIR R4 Bundle変換:** 生成したCSVを読み込み、患者ごとの `JP Core` 準拠 FHIR R4 Bundle（JSON）へ変換。

## 動作環境
- Python 3.x (標準ライブラリのみで動作)

## 使用方法

### 1. ダミーデータの生成
以下のコマンドを実行し、`dummy_medical_data.csv` を出力します。
```bash
python generate_dummy_data.py
```

※デフォルト設定で100件のレコードが出力されます。件数はスクリプト内の NUM_RECORDS で調整可能です。

### 2. FHIR形式への変換
生成されたCSVを入力とし、fhir_bundles/ ディレクトリ配下に患者ごとのJSONファイルを出力します。

```Bash
python fhir_converter.py
```

### 出力仕様 (FHIR Bundle)
出力されるJSONは以下のResourceを含みます。
 ・Patient (基本情報)
 ・Observation (身長、体重、BMI、血圧、HbA1c、喫煙歴等の各種健診結果)
各Observationには、該当するLOINCコードおよびJLAC10コードがマッピングされています。

### 3. 次世代医療基盤法準拠の匿名化エンジン
生成したダミーデータに対し、k-匿名性（k=5）およびl-多様性（l=2）の検証・加工を行います。

```bash
python anonymize_medical_data.py
```

### 出力仕様 
処理内容: 年齢層・郵便番号等の準識別子によるグループ化、k-匿名性/l-多様性の判定、非準拠レコードのサプレッション（削除）。
出力: anonymized_medical_data.csv および処理結果のサマリーである anonymization_report.json が生成されます。