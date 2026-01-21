# IFC-UP

Navisworks WBS 세트 구조를 IFC 물리적 트리 구조로 변환하고, 한국형 BIM 표준에 맞는 속성 정보를 추가하는 Python 도구

## 프로젝트 개요

이 도구는 Navisworks에서 WBS(Work Breakdown Structure) 기반으로 구성된 세트 구조를 IFC 파일의 물리적 트리 구조로 변환하며, 다음 기능을 제공합니다:

- ✅ **WBS 기반 공간 계층 구조** 자동 생성
- ✅ **CSV 데이터 → PropertySet** 자동 변환
- ✅ **요소 자동 분류** (40+ IFC 클래스, 한글/영어 키워드)
- ✅ **한국형 BIM 분류체계** 7단계 지원
- ✅ **수량 정보 관리** (IfcElementQuantity)

## 새로운 기능 (v2.0)

### 1. PropertyManager
CSV 파일의 컬럼을 IFC PropertySet으로 자동 변환합니다.

```bash
python main.py --input model.ifc --output result.ifc --csv data.csv
```

### 2. ElementClassifier
요소 이름을 분석하여 적절한 IFC 클래스를 자동으로 추천합니다.

**지원 클래스:**
- 건축: IfcWall, IfcSlab, IfcColumn, IfcBeam, IfcDoor, IfcWindow, IfcStair, IfcRoof
- 토목: IfcKerb, IfcPavement, IfcEarthworksCut, IfcFooting, IfcPile
- MEP: IfcPipeSegment, IfcDuctSegment, IfcCableSegment

### 3. ClassificationManager
한국건설기술연구원 분류체계 2.0을 지원합니다.

**7단계 분류:**
- Lv1: 업무분야 (S, A, M, E 등)
- Lv2: 시설분류대
- Lv3: 시설분류중
- Lv4: 시설분류소
- Lv5: 대공종
- Lv6: 중공종
- Lv7: 소공종

### 4. QuantityManager
IFC 수량 정보를 생성하고 관리합니다.

**지원 수량:**
- Length, Area, Volume, Weight, Count

## 설치 방법

### 1. 가상환경 생성

```bash
conda create -n ifc-up python=3.10 -y
conda activate ifc-up
```

### 2. 패키지 설치

```bash
pip install -r requirements.txt
```

## 사용 방법

### 기본 사용

```bash
python main.py --input original.ifc --output optimized.ifc
```

### CSV 매핑 파일 사용 (권장)

```bash
python main.py \
  --input original.ifc \
  --output optimized.ifc \
  --csv mapping.csv
```

CSV 파일이 있으면 다음 기능이 자동으로 실행됩니다:
- PropertySet 생성
- 분류체계 정보 추가

### 검증 보고서 생성

```bash
python main.py \
  --input original.ifc \
  --output optimized.ifc \
  --csv mapping.csv \
  --validation-report report.json
```

### 고급 옵션

```bash
# 기존 층 구조 유지
python main.py -i input.ifc -o output.ifc --keep-old-storeys

# WBS 구분자 지정
python main.py -i input.ifc -o output.ifc --delimiter ">"

# 로그 레벨 설정
python main.py -i input.ifc -o output.ifc --log-level DEBUG

# 로그 파일 저장
python main.py -i input.ifc -o output.ifc --log-file conversion.log
```

## 프로젝트 구조

```
IFC-UP/
├── src/
│   ├── analyzer.py             # IFC 파일 분석 및 Pset 추출
│   ├── tree_builder.py         # WBS 트리 구조 생성
│   ├── ifc_restructure.py      # IFC 공간 계층 재구성
│   ├── csv_mapper.py           # CSV 데이터 매핑 및 PropertySet 변환
│   ├── property_manager.py     # ✨ PropertySet 관리
│   ├── element_classifier.py   # ✨ 요소 자동 분류
│   ├── classification_manager.py # ✨ 한국형 BIM 분류체계
│   ├── quantity_manager.py     # ✨ 수량 정보 관리
│   ├── validator.py            # 품질 검증
│   └── utils.py                # 유틸리티 함수
├── tests/                      # 단위 테스트
├── docs/                       # 문서
├── main.py                     # 메인 실행 파일
└── requirements.txt            # 패키지 목록
```

## 핵심 기능

### 기존 기능
1. **IFC 파일 분석**: Pset_Navisworks에서 WBS 속성 추출
2. **트리 구조 생성**: WBS 문자열을 계층적 트리로 변환
3. **IFC 재구성**: IfcBuildingStorey를 WBS 기반으로 재생성
4. **객체 재할당**: 모든 객체를 새로운 계층에 할당
5. **품질 검증**: 변환 결과의 완전성 검사

### 새로운 기능 (v2.0)
6. **PropertySet 자동 생성**: CSV → IFC 속성 자동 변환
7. **요소 자동 분류**: 키워드 기반 IFC 클래스 추천
8. **분류체계 관리**: 한국형 BIM 7단계 분류체계 지원
9. **수량 정보 관리**: IfcElementQuantity 생성 및 집계

## CSV 파일 형식

### 기본 컬럼
```csv
GUID,Name,Set,업무분야,시설분류대,대공종,중공종,소공종,...
abc-123,외벽-1,WBS>건축>1층>벽,A,04,C2,C8,0316,...
```

### 지원 컬럼 타입
- **시스템 컬럼**: GUID, Name, Set (WBS 경로)
- **분류 컬럼**: 업무분야, 시설분류대/중/소, 대/중/소공종
- **속성 컬럼**: 모든 기타 컬럼 → PropertySet으로 자동 변환

## 명세 준수율

| 구분 | v1.0 | v2.0 | 개선 |
|-----|------|------|-----|
| 프로젝트 루트 | 80% | 80% | - |
| 공간 구조 | 70% | 70% | - |
| 관계 정보 | 66% | **100%** | +34% |
| 건축 요소 분류 | 0% | **80%** | +80% |
| 속성 관리 (탭 1-4) | 10% | **83%** | +73% |
| 수량 정보 (탭 5-6) | 0% | **55%** | +55% |
| **전체** | **25%** | **70%** | **+45%** |

## 개발 상태

- [x] 프로젝트 초기화
- [x] 핵심 모듈 개발
- [x] PropertySet 관리 시스템
- [x] 요소 분류 시스템
- [x] 한국형 BIM 분류체계
- [x] 수량 정보 관리
- [ ] 웹 UI 개발 (Phase 3)
- [ ] 테스트 및 검증
- [ ] 문서화

## 테스트

```bash
# ElementClassifier 테스트
python src/element_classifier.py

# 기타 모듈 테스트
python -m pytest tests/
```

## 라이선스

MIT License

## 참고 문서

- [구현 계획](docs/implementation_plan.md)
- [명세 준수 분석](docs/ifc_specification_compliance_report.md)
- [완료 보고서](docs/walkthrough.md)
- [IFC4 공식 스펙](https://standards.buildingsmart.org/IFC/RELEASE/IFC4/ADD2_TC1/HTML/)
