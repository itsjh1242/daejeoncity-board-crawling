from urllib.parse import urlparse, parse_qs, urlunparse, parse_qsl
from bs4 import BeautifulSoup
from typing import Set, Dict, Any, List

from route_types import RouteStat, PathMap


# 멀티미디어는 tv.daejeon.go.kr 도메인도 포함할 수 있음
ALLOWED_DOMAINS = ["www.daejeon.go.kr", "tv.daejeon.go.kr"]


def parse_board_media(
    html_content: str, analysis_data: PathMap, total_links_found: List[int]
) -> None:
    """
    멀티미디어 검색 결과 목록 (div.wrap-media)에서 링크를 추출하고 라우트 분석 데이터를 누적
    (index_link.do 링크를 실제 콘텐츠 링크인 video/listView.do로 변환 처리 포함)
    """

    soup = BeautifulSoup(html_content, "html.parser")
    # 목록 선택자: div.wrap-media
    list_items = soup.select("div.wrap-media")

    if not list_items:
        return

    for item in list_items:
        link_tag = item.find("a", href=True)
        link = link_tag["href"] if link_tag else None

        if link and any(domain in link for domain in ALLOWED_DOMAINS):
            try:
                # 1. 원본 링크 (index_link.do) 파싱
                url_obj = urlparse(link)

                if url_obj.netloc not in ALLOWED_DOMAINS:
                    continue

                # --------------------------------------------------------
                # 2. URL 강제 가공 로직 (링크 변환)
                # --------------------------------------------------------

                # 'index_link.do'에서 쿼리 파라미터(ocode) 추출
                query_params_original = dict(parse_qsl(url_obj.query))

                # 새로운 쿼리 파라미터 생성: ocode는 원본에서, ccode는 고정 값('001000000000') 추가
                new_query_params = {
                    "ocode": query_params_original.get("ocode", ""),
                    "ccode": "001000000000",
                }

                # Path를 원하는 형태('/video/listView.do')로 변경
                new_path = "/video/listView.do"

                # Query를 새로운 파라미터로 재구성
                new_query = "&".join([f"{k}={v}" for k, v in new_query_params.items()])

                # URL 재조립 (netloc, path, query만 변경)
                # processed_link가 이제 video/listView.do 형태를 가짐
                processed_link = urlunparse(
                    url_obj._replace(path=new_path, query=new_query)
                )

                # 재조립된 링크를 분석에 사용하기 위해 다시 파싱
                url_obj = urlparse(processed_link)
                # --------------------------------------------------------

                # 경로와 파일명 분리 (이제 /video/listView.do가 됨)
                path_parts = url_obj.path.split("/")
                endpoint = (
                    path_parts.pop()
                    if path_parts[-1]
                    else (path_parts.pop() if len(path_parts) > 1 else "index")
                )
                prefix = (
                    "/".join(path_parts) if path_parts else "/"
                )  # prefix는 '/video'가 됨

                # 파라미터 수집
                param_keys = list(new_query_params.keys())

                if prefix not in analysis_data:
                    analysis_data[prefix] = {}

                # 라우트가 처음 발견되었는지 확인
                is_new_route = endpoint not in analysis_data[prefix]

                if is_new_route:
                    # 1. RouteStat 객체 생성
                    analysis_data[prefix][endpoint] = RouteStat()

                    # 2. 예시 URL 저장 (가공된 processed_link 사용)
                    # processed_link는 이미 urlunparse로 전체 문자열이므로 바로 저장
                    # 도메인 정보(url_obj.netloc)가 필요하다면 이 부분을 수정할 수 있습니다.
                    # 여기서는 urlparse로 다시 파싱한 url_obj를 사용해 netloc를 붙여줍니다.
                    full_example_url = url_obj.netloc + url_obj.path
                    if url_obj.query:
                        full_example_url += "?" + url_obj.query

                    # 3. 예시 URL 저장 (처음 발견된 링크만 저장)
                    analysis_data[prefix][endpoint].example_url = full_example_url

                stat = analysis_data[prefix][endpoint]
                stat.count += 1
                for k in param_keys:
                    stat.params.add(k)

                total_links_found[0] += 1
            except Exception as e:
                # print(f"파싱 오류: {e}")
                pass
