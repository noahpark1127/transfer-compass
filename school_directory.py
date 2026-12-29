"""전국 학교 기본정보를 한 달에 한 번 갱신한다."""

import csv
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile

from neis import School, search_schools, TIMETABLE_SERVICES

DIRECTORY = Path(__file__).with_name("schools.csv")


def is_due(path=DIRECTORY):
    if not path.exists():
        return True
    updated = date.fromtimestamp(path.stat().st_mtime)
    return updated < date.today().replace(day=1)


def read_schools(level, path=DIRECTORY):
    schools = []
    if not path.exists():
        return schools
    with path.open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            if row["level"] == level:
                schools.append(School(**row))
    return schools


def refresh(key, path=DIRECTORY):
    if not key:
        return False
    schools = {}
    for level in TIMETABLE_SERVICES:
        result = search_schools(key, level=level)
        if result.status != "조회 완료" or not result.rows:
            return False
        for school in result.rows:
            schools[(school.office, school.code)] = school

    # 세 학교급을 모두 받은 뒤에만 기존 파일을 교체한다.
    temporary = None
    try:
        with NamedTemporaryFile("w", dir=path.parent, encoding="utf-8-sig", newline="", delete=False) as output:
            temporary = Path(output.name)
            writer = csv.writer(output)
            writer.writerow(["name", "office", "code", "address", "level"])
            for school in schools.values():
                writer.writerow([school.name, school.office, school.code, school.address, school.level])
        temporary.replace(path)
        return True
    except OSError:
        return False
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)
