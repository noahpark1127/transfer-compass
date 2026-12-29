"""나이스에서 학교별 공개 자료 읽기."""

from dataclasses import dataclass
from datetime import date, timedelta
import re

import httpx


@dataclass(frozen=True)
class School:
    name: str
    office: str
    code: str
    address: str = ""
    level: str = "중학교"


TIMETABLE_SERVICES = {"초등학교": "elsTimetable", "중학교": "misTimetable", "고등학교": "hisTimetable"}


# 순서: 기존 학교, 새 학교. 나이스 코드로 동명이교를 구별한다.
SCHOOLS = {
    "seoul": (School("대청중학교", "B10", "7091426"), School("대명중학교", "B10", "7091424")),
    "daegu": (School("대구중학교", "D10", "7271009"), School("대명중학교", "D10", "7271026")),
    "boryeong": (School("보령중학교", "N10", "8171010"), School("대명중학교", "N10", "8171016")),
}
DEFAULT_DATE = date(2026, 12, 7)


@dataclass
class Feed:
    rows: list
    status: str


def neis(client, key, service, **query):
    """키가 있으면 페이지를 이어 읽고, 공개 요청은 나이스의 5건 샘플을 사용한다."""
    page_size = 5
    if key:
        page_size = 100
    rows = []
    for index in range(1, 101):
        params = {"Type": "json", "pSize": page_size, "pIndex": index}
        params.update(query)
        if key:
            params["KEY"] = key
        try:
            response = client.get(service, params=params)
            response.raise_for_status()
            body = response.json()
            code = body.get("RESULT", {}).get("CODE", "")
            if code == "INFO-200":
                if rows:
                    return Feed(rows, "조회 완료")
                return Feed([], "조회 결과 없음")
            if re.fullmatch(r"(?:INFO|ERROR)-[0-9]{3}", str(code)):
                return Feed([], f"조회 실패 ({code})")

            # 나이스는 조회 상태와 실제 행을 서로 다른 칸에 보낸다.
            header = []
            batch = None
            for section in body[service]:
                if "head" in section:
                    header = section["head"]
                if "row" in section:
                    batch = section["row"]

            status = ""
            count = None
            for item in header:
                if "RESULT" in item:
                    status = item["RESULT"]["CODE"]
                if "list_total_count" in item:
                    count = int(item["list_total_count"])
            if status != "INFO-000":
                return Feed([], "조회 실패 (나이스 응답 상태)")
            if count is None or not isinstance(batch, list):
                return Feed([], "조회 실패 (HTTP 또는 응답 형식)")
        except (AttributeError, KeyError, TypeError, ValueError, httpx.HTTPError):
            # HTTP 예외의 URL에 인증키가 있을 수 있어 원문을 출력하지 않는다.
            return Feed([], "조회 실패 (HTTP 또는 응답 형식)")
        rows.extend(batch)
        if not key:
            return Feed(rows, "공개 샘플")
        if len(rows) >= count:
            return Feed(rows, "조회 완료")
        if not batch:
            break
    return Feed([], "조회 실패 (페이지 조회 미완료)")


def search_schools(key, name=None, level="중학교"):
    if level not in TIMETABLE_SERVICES:
        return Feed([], "지원하지 않는 학교급입니다.")
    query = {"SCHUL_KND_SC_NM": level}
    if name is not None:
        name = name.strip()
        if not name:
            return Feed([], "학교 이름을 입력하세요.")
        query["SCHUL_NM"] = name
    elif key:
        query["pSize"] = 1000

    with httpx.Client(base_url="https://open.neis.go.kr/hub/", timeout=20) as client:
        result = neis(client, key, "schoolInfo", **query)

    schools = []
    for row in result.rows:
        if row.get("SCHUL_KND_SC_NM") != level:
            continue
        if not row.get("SCHUL_NM") or not row.get("ATPT_OFCDC_SC_CODE") or not row.get("SD_SCHUL_CODE"):
            continue
        school = School(row["SCHUL_NM"], row["ATPT_OFCDC_SC_CODE"], row["SD_SCHUL_CODE"],
                        row.get("ORG_RDNMA") or "주소 미확인", level)
        schools.append(school)
    if result.rows and not schools:
        return Feed([], "조회 결과 없음")
    return Feed(schools, result.status)


def school_classes(key, school, year, grade):
    with httpx.Client(base_url="https://open.neis.go.kr/hub/", timeout=20) as client:
        result = neis(client, key, "classInfo", ATPT_OFCDC_SC_CODE=school.office,
                      SD_SCHUL_CODE=school.code, AY=year, GRADE=grade)

    numbers = []
    for row in result.rows:
        name = str(row.get("CLASS_NM")).strip()
        if name.isdecimal():
            number = int(name)
            if number > 0 and number not in numbers:
                numbers.append(number)
    numbers.sort()
    return Feed(numbers, result.status)


def schedule_period(transfer):
    return transfer - timedelta(days=7), transfer + timedelta(days=11)


def school_schedule(client, key, school, start, end):
    return neis(client, key, "SchoolSchedule", ATPT_OFCDC_SC_CODE=school.office,
                SD_SCHUL_CODE=school.code, AA_FROM_YMD=start.strftime("%Y%m%d"),
                AA_TO_YMD=end.strftime("%Y%m%d"))


def month_schedule(key, school, start, end):
    with httpx.Client(base_url="https://open.neis.go.kr/hub/", timeout=20) as client:
        return school_schedule(client, key, school, start, end)


def month_meals(key, school, start, end):
    with httpx.Client(base_url="https://open.neis.go.kr/hub/", timeout=20) as client:
        return neis(client, key, "mealServiceDietInfo", ATPT_OFCDC_SC_CODE=school.office,
                    SD_SCHUL_CODE=school.code, MMEAL_SC_CODE="2",
                    MLSV_FROM_YMD=start.strftime("%Y%m%d"), MLSV_TO_YMD=end.strftime("%Y%m%d"))


def week_data(key, school, grade, classroom, days):
    with httpx.Client(base_url="https://open.neis.go.kr/hub/", timeout=20) as client:
        timetable = school_timetable(client, key, school, grade, classroom, days)
        schedule = school_schedule(client, key, school, days[0], days[-1])
    return timetable, schedule


def school_timetable(client, key, school, grade, classroom, days):
    query = {"ATPT_OFCDC_SC_CODE": school.office, "SD_SCHUL_CODE": school.code}
    timetable = Feed([], "배정 반 미정")
    if classroom:
        query["GRADE"] = grade
        query["CLASS_NM"] = classroom
        query["TI_FROM_YMD"] = days[0].strftime("%Y%m%d")
        query["TI_TO_YMD"] = days[-1].strftime("%Y%m%d")
        timetable = neis(client, key, TIMETABLE_SERVICES[school.level], **query)

    return timetable


def school_data(client, key, school, grade, classroom, transfer, days):
    query = {"ATPT_OFCDC_SC_CODE": school.office, "SD_SCHUL_CODE": school.code}
    address = school.address
    if not address:
        info = neis(client, key, "schoolInfo", **query)
        if len(info.rows) != 1 or info.rows[0].get("SCHUL_NM") != school.name:
            raise ValueError(f"{school.name} schoolInfo: {info.status}, 학교 코드 확인 실패")
        address = info.rows[0]["ORG_RDNMA"]
    start, end = schedule_period(transfer)
    timetable = school_timetable(client, key, school, grade, classroom, days)
    schedule = school_schedule(client, key, school, start, end)
    return {"school": school, "address": address, "classroom": classroom,
            "timetable": timetable, "schedule": schedule}
