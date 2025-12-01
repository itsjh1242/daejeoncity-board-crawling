import os
import re
from typing import Dict, Set, Any, List

# 최종 통합할 폴더명
TARGET_FOLDER = "웹페이지"


def parse_report_file(file_path: str) -> Dict[str, Dict[str, Dict[str, Any]]]:
    """
    파일을 읽고 라우트 분석 데이터를 파싱하여 딕셔너리 형태로 반환 (예시 URL 포함)
    """
    analysis_data = {}

    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    # 1. 경로 접두사 추출
    prefix_sections = re.split(r"---\[경로 접두사] (.*?)/ ---\n", content)

    # 첫 번째 요소는 요약 부분이므로 건너뛰고, 두 요소씩 (경로, 내용) 처리
    for i in range(1, len(prefix_sections), 2):
        prefix = "/" + prefix_sections[i].strip()
        section_content = prefix_sections[i + 1]

        analysis_data[prefix] = {}

        # 2. 엔드포인트와 데이터 추출 (예시 URL 필드 추가)
        # 💡 정규 표현식 수정: 예시 URL을 캡처 그룹(4)에 추가
        endpoint_pattern = re.compile(
            r"  - \*\*엔드포인트:\*\* (.*?)\n"
            r"    - \*\*발견 횟수:\*\* (\d+)회\n"
            r"    - \*\*사용된 파라미터:\*\* \[(.*?)\]\n"
            r"    - \*\*예시 URL:\*\* `(.*?)`",  # 💡 예시 URL 라인 추가
            re.DOTALL,
        )

        for match in endpoint_pattern.finditer(section_content):
            endpoint = match.group(1).strip()
            count = int(match.group(2))
            # 쉼표와 공백 제거 후 파라미터 목록을 set으로 변환
            params = set(p.strip() for p in match.group(3).split(",") if p.strip())
            example_url = match.group(4).strip()  # 💡 예시 URL 추출

            analysis_data[prefix][endpoint] = {
                "count": count,
                "params": params,
                "example_url": example_url,
            }

    return analysis_data


def merge_analysis_data(
    all_data: Dict[str, Dict[str, Dict[str, Any]]],
    new_data: Dict[str, Dict[str, Dict[str, Any]]],
) -> Dict[str, Dict[str, Dict[str, Any]]]:
    """새로운 분석 데이터를 기존 통합 데이터에 합침 (예시 URL 포함)"""
    for prefix, endpoints in new_data.items():
        if prefix not in all_data:
            all_data[prefix] = {}

        for endpoint, stats in endpoints.items():
            if endpoint not in all_data[prefix]:
                # 새로운 엔드포인트면 그대로 추가 (예시 URL 포함)
                all_data[prefix][endpoint] = stats
            else:
                # 기존 엔드포인트면 count 합산, params 합집합
                existing_stats = all_data[prefix][endpoint]
                existing_stats["count"] += stats["count"]
                existing_stats["params"].update(stats["params"])

    return all_data


def create_final_report_text(
    merged_data: Dict[str, Dict[str, Dict[str, Any]]], total_links: int
) -> str:
    """
    최종 통합된 데이터를 바탕으로 보고서 텍스트를 생성 (예시 URL 포함)
    """
    # 총 라우트 개수 계산 (Prefix + Endpoint의 고유 조합)
    total_unique_routes = 0
    for prefix in merged_data:
        total_unique_routes += len(merged_data[prefix])

    report_text = f"## URL 구조 통합 분석\n"
    report_text += f"---"
    report_text += f"\n### 통합 요약"
    report_text += f"\n- **분석된 총 링크:** {total_links} 개"
    report_text += f"\n- **발견된 고유 라우트:** {total_unique_routes} 개"
    report_text += f"\n---\n"

    report_text += f"## 라우트 유형별 상세 통합 분석\n"
    sorted_prefixes = sorted(merged_data.keys())

    for prefix in sorted_prefixes:
        report_text += f"\n---[경로 접두사] {prefix}/ ---\n"
        endpoints = merged_data[prefix]
        sorted_endpoints = sorted(endpoints.keys())

        for endpoint in sorted_endpoints:
            stat = endpoints[endpoint]
            params_list = sorted(list(stat["params"]))
            example_url = stat.get("example_url", "N/A")  # URL이 없는 경우 대비

            report_text += (
                f"  - **엔드포인트:** {endpoint}\n"
                f"    - **발견 횟수:** {stat['count']}회\n"
                f"    - **사용된 파라미터:** [{', '.join(params_list)}]\n"
                f"    - **예시 URL:** `{example_url}`\n"
            )
    return report_text


def save_and_print_report(report_text: str, directory: str, filename: str):
    """결과 보고서를 콘솔에 출력하고 지정된 폴더에 파일로 저장"""
    # 저장할 폴더가 없으면 생성
    if not os.path.exists(directory):
        os.makedirs(directory)

    file_path = os.path.join(directory, filename)

    print("\n" * 2)
    print("====================================")
    print(report_text)
    print("====================================")

    try:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(report_text)
        print(f"✅ 결과가 '{file_path}' 파일에 저장되었습니다.")
    except IOError as e:
        print(f"❌ 파일 저장 중 오류 발생: {e}")


if __name__ == "__main__":

    # 통합 파일명 패턴을 정의합니다.
    final_report_name_pattern = f"{TARGET_FOLDER}_최종_통합.md"

    if not os.path.isdir(TARGET_FOLDER):
        print(
            f"❌ 오류: 통합할 폴더 '{TARGET_FOLDER}'를 찾을 수 없습니다. 'route_analyzer.py'를 먼저 실행하여 이 폴더와 개별 분석 파일을 생성했는지 확인해주세요."
        )
        exit()

    # 🚨 파일 필터링 로직 수정: 최종 통합 파일명과 정확히 일치하는 파일만 제외합니다.
    all_files = [
        f
        for f in os.listdir(TARGET_FOLDER)
        if f.endswith(".md") and f != final_report_name_pattern
    ]

    if not all_files:
        print(
            f"❌ 오류: 폴더 '{TARGET_FOLDER}'에 분석할 파일(*.md)이 없습니다. 'route_analyzer.py'를 실행하여 개별 분석 파일을 생성해주세요."
        )
        exit()

    print(f"💡 총 {len(all_files)}개의 파일을 통합합니다.")

    # 통합 변수 초기화
    merged_analysis_data = {}
    total_scanned_links = 0

    for filename in all_files:
        filepath = os.path.join(TARGET_FOLDER, filename)

        print(f"[통합 중] {filename} 파싱...", end="\r")
        try:
            # 1. 파일에서 분석 데이터 추출
            data = parse_report_file(filepath)

            # 2. 통합 데이터에 누적
            merged_analysis_data = merge_analysis_data(merged_analysis_data, data)

            # 3. 총 링크 수 합산
            for prefix in data:
                for endpoint in data[prefix]:
                    total_scanned_links += data[prefix][endpoint]["count"]

        except Exception as e:
            print(f"\n❌ {filename} 파싱 중 오류 발생: {e}")
            continue

    # 최종 저장 단계
    print("\n✅ 모든 파일 통합 완료. 최종 생성 중...")

    final_report = create_final_report_text(
        merged_analysis_data,
        total_links=total_scanned_links,
    )

    # 최종 저장 파일명
    final_filepath_name = f"{TARGET_FOLDER}_최종_통합.md"

    # 별도 함수 호출하여 출력 및 저장
    save_and_print_report(final_report, TARGET_FOLDER, final_filepath_name)
