# IFC-UP 사용자 가이드

## 개요

IFC-UP은 Navisworks의 WBS(Work Breakdown Structure) 기반 세트 구조를 IFC 파일의 물리적 트리 구조로 변환하는 파이썬 도구입니다.

## 설치

### 1. 가상환경 설정

```bash
# Conda 가상환경 생성
conda create -n ifc-up python=3.10 -y

# 가상환경 활성화
conda activate ifc-up

# 프로젝트 디렉토리로 이동
cd d:\DEV\IFC-UP
```

### 2. 패키지 설치

```bash
pip install -r requirements.txt
```

## 사용 방법

### 기본 사용법

```bash
python main.py --input 원본파일.ifc --output 변환된파일.ifc
```

### CSV 매핑 사용

Navisworks Pset에 WBS 정보가 없는 경우, CSV 파일을 사용하여 매핑할 수 있습니다:

```bash
python main.py --input 원본파일.ifc --output 변환된파일.ifc --csv 매핑파일.csv
```

### 전체 옵션

```bash
python main.py \
  --input 원본.ifc \
  --output 변환.ifc \
  --csv 매핑.csv \
  --delimiter ">" \
  --log-level INFO \
  --log-file 로그.txt \
  --validation-report 검증보고서.txt \
  --keep-old-storeys
```

**옵션 설명:**

- `--input, -i`: 입력 IFC 파일 경로 (필수)
- `--output, -o`: 출력 IFC 파일 경로 (필수)
- `--csv, -c`: CSV 매핑 파일 경로 (선택)
- `--delimiter, -d`: WBS 경로 구분자 (기본값: 자동 감지)
- `--log-level`: 로그 레벨 (DEBUG/INFO/WARNING/ERROR)
- `--log-file`: 로그 파일 경로
- `--validation-report`: 검증 보고서 출력 경로
- `--keep-old-storeys`: 기존 층 구조 유지

## 워크플로우

### 1단계: IFC 파일 분석

도구는 자동으로 IFC 파일을 로드하고 Pset_Navisworks에서 WBS 속성을 추출합니다.

### 2단계: CSV 매핑 (선택 사항)

IFC 파일에 WBS 정보가 없는 경우, Navisworks에서 CSV를 내보낸 후 다음 형식으로 준비합니다:

| GUID | Name | Set (WBS) |
|------|------|-----------|
| 2abc... | Curb-1 | (02) 토공시설 > (02A2) 배수시설 |
| 3def... | Gutter-1 | (02) 토공시설 > (02A2) 배수시설 |

### 3단계: 변환 실행

명령을 실행하면 다음 순서로 처리됩니다:

1. IFC 파일 분석
2. WBS 트리 구조 생성
3. IFC 공간 계층 재구성
4. 객체 재할당
5. 품질 검증

### 4단계: 결과 확인

변환된 IFC 파일을 BIMvision 등 IFC 뷰어에서 열어 확인합니다:

- 좌측 프로젝트 트리에서 WBS 구조 확인
- 개별 객체 선택 시 속성 확인

## 문제 해결

### Q1: "WBS 키를 찾을 수 없습니다" 경고가 나타납니다

**A:** Pset_Navisworks에 WBS 정보가 없을 수 있습니다. `--csv` 옵션을 사용하여 CSV 매핑 파일을 제공하세요.

### Q2: 대용량 파일 처리 시 메모리 부족 오류

**A:** 현재 버전은 중소형 파일에 최적화되어 있습니다. 대용량 파일의 경우 추후 버전에서 배치 처리 기능이 추가될 예정입니다.

### Q3: 변환 후 일부 객체가 "미분류"로 표시됩니다

**A:** 해당 객체에 WBS 정보가 없습니다. CSV 매핑을 사용하거나 원본 Navisworks 파일에서 세트를 다시 설정해주세요.

### Q4: 기존 층 구조를 유지하고 싶습니다

**A:** `--keep-old-storeys` 옵션을 사용하면 기존 층 구조가 제거되지 않습니다.

## 예제

### 예제 1: 기본 변환

```bash
python main.py -i sample.ifc -o sample_converted.ifc
```

### 예제 2: 상세 로그 및 검증 보고서 생성

```bash
python main.py \
  -i large_project.ifc \
  -o large_project_wbs.ifc \
  --log-level DEBUG \
  --log-file conversion.log \
  --validation-report validation.txt
```

### 예제 3: CSV 매핑 사용

```bash
python main.py \
  -i no_pset.ifc \
  -o with_wbs.ifc \
  --csv navisworks_sets.csv
```

## 지원 및 피드백

문제가 발생하거나 기능 요청이 있으시면 프로젝트 관리자에게 문의해주세요.

## 버전 이력

- **v0.1.0** (2026-01): 초기 버전 출시
  - IFC 파일 분석 및 WBS 추출
  - 트리 구조 생성 및 IFC 재구성
  - CSV 매핑 지원
  - 품질 검증 기능
