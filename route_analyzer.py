import os
from urllib.parse import parse_qs, urlparse
from bs4 import BeautifulSoup
import requests
from typing import Callable, Dict, List, Set, Any

from result_list_parser import parse_result_list
from board_media_parser import parse_board_media
from route_types import RouteStat


# 경로 접두사 -> 엔드포인트 -> 통계
PathMap = Dict[str, Dict[str, RouteStat]]

# ---------- 설정 상수 ---------
ROOT_URL = "https://search.daejeon.go.kr"
API_URL = f"{ROOT_URL}/RSA/front/Search.jsp"
TARGET_DOMAIN = "www.daejeon.go.kr"
OUTPUT_FILENAME = "route_analysis_report.txt"
DEFAULT_KEYWORD = "청년"
DEFAULT_MENU = "웹페이지"
DEFAULT_START_PAGE = 1
DEFAULT_END_PAGE = 5
NH = "100"  # 한 페이지당 100개씩 스캔
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"

# 메뉴별 파서 함수를 매핑하는 테이블
PARSER_MAP: Dict[str, Callable[[str, PathMap, List[int]], None]] = {
    # 표준 파싱을 사용하는 메뉴들
    "시정뉴스": parse_result_list,
    "웹페이지": parse_result_list,
    "문화관광": parse_result_list,
    "게시판": parse_result_list,
    "멀티미디어": parse_board_media,
}


def route_process(
    start_page: int = DEFAULT_START_PAGE,
    end_page: int = DEFAULT_END_PAGE,
    keyword: str = DEFAULT_KEYWORD,
    menu: str = DEFAULT_MENU,
    sDate: str = "",
    eDate: str = "",
) -> str:
    """
    대전광역시 검색 결과를 분석하여 URL 라우트 구조와 파라미터 파악
    :param start_page: 분석 시작 페이지
    :param end_page: 분석 종료 페이지
    :param keyword: 검색 키워드
    :param menu: 검색 메뉴
    :param sDate: 시작 날짜 (YYYYMMDD)
    :param eDate: 종료 날짜 (YYYYMMDD)
    :return: 분석 결과 텍스트 파일
    """

    # 유효성 검사: 끝 페이지가 시작 페이지보다 작으면 시작 페이지와 같게 설정
    if end_page < start_page:
        end_page = start_page

    analysis_data: PathMap = {}
    total_links_found = 0

    headers = {
        "Referer": f"{ROOT_URL}/RSA/front/Search.jsp",
        "User-Agent": USER_AGENT,
        "Content-Type": "application/x-www-form-urlencoded",
    }

    # 사용할 파서 결정
    parser_func = PARSER_MAP.get(menu)
    if not parser_func:
        return f"## URL 구조 분석 실패\n--- \n오류: 정의되지 않은 메뉴 '{menu}'입니다. PARSER_MAP을 확인하세요."

    # total_links_found를 리스트로 래핑하여 파서에 전달
    total_links_wrapper = [0]

    print(f"--- URL 구조 분석 시작 (페이지 {start_page} ~ {end_page}) ---")

    # 1. 페이지 순회 및 데이터 수집
    for page in range(start_page, end_page + 1):
        print(f"[{page}/{end_page}] 페이지 스캔 중...", end="\r")

        form_data = {
            "section": None,
            "nh": NH,
            "st": str(page),  # 페이지 번호
            "adv": "0",
            "sw": "0",
            "searchType": "1",
            "sDate": sDate,
            "eDate": eDate,
            "sPeriod": "all",
            "menu": menu,
            "rf": "@date",
            "field": "@all",
            "delmyquery": None,
            "qt": keyword,
        }

        try:
            # POST 요청 전송
            response = requests.post(
                API_URL, data=form_data, headers=headers, timeout=10
            )
            response.raise_for_status()  # HTTP 오류 시 예외 발생

            # -----------------------------------------------------------------
            # 2. 파싱 로직을 외부 모듈 함수로 대체
            # -----------------------------------------------------------------
            parser_func(response.text, analysis_data, total_links_wrapper)

            # 파싱이 완료된 후, total_links_found 값을 업데이트
            current_page_links = total_links_wrapper[0] - total_links_found
            total_links_found = total_links_wrapper[0]

            # 링크가 하나도 발견되지 않으면 목록이 끝난 것으로 간주
            if current_page_links == 0 and page > start_page:
                print(f"페이지 {page}에서 더 이상 목록을 찾을 수 없습니다. >> 종료")
                break

            # -----------------------------------------------------------------

        except requests.exceptions.RequestException as err:
            print(f"\n[오류] 페이지 {page} 요청 실패: {err}")
            continue

    actual_end_page = page if "page" in locals() and page < end_page else end_page
    total_pages_scanned = actual_end_page - start_page + 1

    report_text = f"## URL 구조 분석\n"
    report_text += f"---"
    report_text += f"\n### 요약"
    report_text += f"\n- **검색 조건:** 키워드='{keyword}', 메뉴='{menu}'"
    report_text += f"\n- **분석 범위:** 페이지 {start_page} ~ {actual_end_page} (총 {total_pages_scanned} 페이지 스캔)"
    report_text += (
        f"\n- **분석된 링크:** 총 {total_links_found} 개 (도메인: {TARGET_DOMAIN})"
    )
    report_text += f"\n---\n"

    if total_links_found == 0:
        report_text += (
            "\n분석된 링크가 없습니다. 검색 조건이나 페이지 범위를 확인해 주세요.\n"
        )
        return report_text

    report_text += f"## 라우트 유형별 상세\n"

    # 경로 접두사 기준으로 정렬
    sorted_prefixes = sorted(analysis_data.keys())

    for prefix in sorted_prefixes:
        report_text += f"\n---[경로 접두사] {prefix}/ ---\n"

        endpoints = analysis_data[prefix]

        sorted_endpoints = sorted(endpoints.keys())

        for endpoint in sorted_endpoints:
            stat = endpoints[endpoint]

            params_list = sorted(list(stat.params))

            # 예시 주소와 함께 출력 포맷 수정
            report_text += (
                f"  - **엔드포인트:** {endpoint}\n"
                f"    - **발견 횟수:** {stat.count}회\n"
                f"    - **사용된 파라미터:** [{', '.join(params_list)}]\n"
                f"    - **예시 URL:** `{stat.example_url}`\n"  # 💡 예시 URL 추가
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
        print(f"✅ 분석 결과가 '{file_path}' 파일에 저장되었습니다.")
    except IOError as e:
        print(f"❌ 파일 저장 중 오류 발생: {e}")


if __name__ == "__main__":
    start_page = DEFAULT_START_PAGE
    end_page = DEFAULT_END_PAGE
    keyword = "청년"
    menu = DEFAULT_MENU

    # 1. 저장할 폴더명
    output_directory = menu

    # 2. 파일명 설정
    output_filename = f"{menu}_{start_page}p_{end_page}p.md"

    print(f"{output_directory} 폴더에 {output_filename}으로 저장")

    report = route_process(start_page, end_page, keyword, menu)

    # 3. 폴더 및 파일에 저장
    save_and_print_report(report, output_directory, output_filename)
