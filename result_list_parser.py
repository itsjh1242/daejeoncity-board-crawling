from urllib.parse import urlparse, parse_qs
from bs4 import BeautifulSoup
from typing import Set, Dict, Any, List

from route_types import RouteStat


PathMap = Dict[str, Dict[str, RouteStat]]

# 처리할 도메인 설정
TARGET_DOMAIN = "www.daejeon.go.kr"


def parse_result_list(
    html_content: str, analysis_data: PathMap, total_links_found: List[int]
) -> None:
    """
    표준 검색 결과 목록 (ul.result-list > li)에서 링크를 추출하고 라우트 분석 데이터를 누적
    :param html_content: 요청해서 받은 HTML 텍스트
    :param analysis_data: 누적할 PathMap 딕셔너리
    :param total_links_found: 총 링크 수를 카운트하기 위한 리스트
    """

    soup = BeautifulSoup(html_content, "html.parser")
    # 표준 목록 선택자: ul.result-list > li
    list_items = soup.select("ul.result-list > li")

    if not list_items:
        # 이 섹션의 목록 항목이 없으면 바로 종료
        return

    for item in list_items:
        link_tag = item.find("a", href=True)
        link = link_tag["href"] if link_tag else None

        if link and TARGET_DOMAIN in link:
            try:
                url_obj = urlparse(link)

                # 타겟 도메인이 아닌 경우 무시
                if url_obj.netloc != TARGET_DOMAIN:
                    continue

                # 경로와 파일명 분리 (기존 로직)
                path_parts = url_obj.path.split("/")
                endpoint = (
                    path_parts.pop()
                    if path_parts[-1]
                    else (path_parts.pop() if len(path_parts) > 1 else "index")
                )
                prefix = "/".join(path_parts) if path_parts else "/"

                # 파라미터 수집
                query_params = parse_qs(url_obj.query)
                param_keys = list(query_params.keys())

                if prefix not in analysis_data:
                    analysis_data[prefix] = {}

                # 라우트가 처음 발견되었는지 확인
                is_new_route = endpoint not in analysis_data[prefix]

                if is_new_route:
                    # 1. RouteStat 객체 생성
                    analysis_data[prefix][endpoint] = RouteStat()

                    # 2. 전체 URL 구성 (도메인 + 경로 + 쿼리)
                    # scheme(http/https) 없이 도메인부터 저장
                    full_url = url_obj.netloc + url_obj.path
                    if url_obj.query:
                        full_url += "?" + url_obj.query

                    # 3. 예시 URL 저장 (처음 발견된 링크만 저장)
                    analysis_data[prefix][endpoint].example_url = full_url

                stat = analysis_data[prefix][endpoint]
                stat.count += 1
                for k in param_keys:
                    stat.params.add(k)

                total_links_found[0] += 1
            except Exception as e:
                # 개별 링크 파싱 오류는 무시하고 다음으로 진행
                pass
