# -*- coding: utf-8 -*-
"""기록 CSV 를 읽어 분류별로 묶어 보는 프로그램.

실행
    python3 main.py

주의
    이 코드는 어딘가 고장나 있습니다. 어디가 왜 고장났는지 찾는 것이
    13주차의 첫 번째 일입니다. 고치기 전에 「명세」부터 복원하세요.
"""
import csv
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

import config


분류별칭 = {
    "English": "영어",
    "Math": "수학",
    "Programming": "프로그래밍",
}


def 읽기(경로):
    """CSV 파일을 읽어 사전 목록으로 돌려준다."""
    행들 = []
    try:
        with open(경로, encoding="utf-8") as f:
            for 행 in csv.DictReader(f):
                행들.append(행)
    except FileNotFoundError:
        _실패("파일을 찾을 수 없습니다: %s", 경로)
    except UnicodeDecodeError:
        _실패("파일을 UTF-8로 읽을 수 없습니다: %s", 경로)
    return 행들

def _실패(메시지, 경로):
    print(메시지 % 경로)
    sys.exit(1)

def _표_출력(제목, 딕셔너리, 단위문구):
    print()
    print(제목)
    for 분류 in sorted(딕셔너리, key=lambda k: -딕셔너리[k]):
        print("  %-12s %10s %s" % (분류, format(딕셔너리[분류], ","), 단위문구))

def 그래프_저장(합계, 단위, 경로):
    """분류별 합계를 막대그래프 PNG 이미지로 저장한다."""
    if not 합계:
        print("그래프: 그릴 데이터가 없습니다")
        return

    plt.rcParams["axes.unicode_minus"] = False
    사용할_폰트 = None
    for 폰트 in ("Malgun Gothic", "AppleGothic", "NanumGothic"):
        if any(항목.name == 폰트 for 항목 in font_manager.fontManager.ttflist):
            사용할_폰트 = 폰트
            break
    if 사용할_폰트:
        plt.rcParams["font.family"] = 사용할_폰트
    else:
        print("경고: 한글 폰트를 찾을 수 없습니다")

    분류들 = sorted(합계, key=lambda k: -합계[k])
    값들 = [합계[분류] for 분류 in 분류들]
    그림, 축 = plt.subplots()
    막대들 = 축.bar(분류들, 값들)
    축.set_title("분류별 합계")
    축.set_ylabel(단위)
    축.bar_label(막대들, labels=[format(값, ",") for 값 in 값들])
    try:
        그림.savefig(경로, dpi=150, bbox_inches="tight")
    except (PermissionError, OSError) as 오류:
        print("그래프 저장 오류: %s" % 오류)
    else:
        print("그래프 저장됨: %s" % 경로)
    finally:
        plt.close(그림)

def 정제(행들, 설정):
    """쓸 수 없는 행을 걸러 내고 (날짜, 분류, 수치) 목록으로 바꾼다."""
    남김 = []
    버림 = {"분류가 비어 있음": 0, "수치가 비어 있음": 0, "숫자가 아님": 0, "범위 밖": 0}

    for 행 in 행들:
        원분류 = 행[설정["분류열"]]
        정리된_분류 = "".join(원분류.split())
        분류 = 분류별칭.get(정리된_분류, 정리된_분류)
        원값 = 행[설정["수치열"]]
        

        if 원값 is None or 원값.strip() == "":
            버림["수치가 비어 있음"] += 1
            continue

        try:
            값 = int(원값)
        except ValueError:
            버림["숫자가 아님"] += 1
            continue

        if 값 < 0 or 값 > 설정["최댓값"]:
            버림["범위 밖"] += 1
            continue

        남김.append((행[설정["날짜열"]], 분류, 값))

    return 남김, 버림


def 분석하고_출력하기(남김, 설정):
    """분류별 합계 · 건수 · 최댓값과 전체 평균을 화면에 찍는다."""
    단위 = 설정["단위"]

    합계 = {}
    건수 = {}
    최대 = {}
    for 날짜, 분류, 값 in 남김:
        if 분류 not in 합계:
            합계[분류] = 0
            건수[분류] = 0
            최대[분류] = 값
        합계[분류] = 합계[분류] + 값
        건수[분류] = 건수[분류] + 1
        if 값 > 최대[분류]:
            최대[분류] = 값

    _표_출력("[분류별 합계]", 합계, 단위)
    _표_출력("[분류별 건수]", 건수, "건")
    _표_출력("[분류별 최댓값]", 최대, 단위)

    print()
    if len(남김) > 0:
        전체합 = sum(합계.values())
        print("전체 평균: %.1f %s" % (전체합 / len(남김), 단위))
    else:
        print("전체 평균: 분석할 행이 없습니다")

    그래프_저장(합계, 단위, 설정.get("그래프파일", "분류별_합계.png"))


def 분류_요약하기(남김, 검색어, 설정):
    """검색한 분류의 합계 · 건수 · 최댓값 · 평균을 화면에 찍는다."""
    정리된_검색어 = "".join(검색어.split())
    분류 = 분류별칭.get(정리된_검색어, 정리된_검색어)
    분류별_행 = [행 for 행 in 남김 if 행[1] == 분류]

    if not 분류별_행:
        존재하는_분류 = sorted({행[1] for 행 in 남김})
        print()
        print("'%s' 분류를 찾을 수 없습니다" % 분류)
        print("존재하는 분류: %s" % (", ".join(존재하는_분류) if 존재하는_분류 else "없음"))
        후보 = [이름 for 이름 in 존재하는_분류 if 분류 in 이름 or 이름 in 분류]
        if 후보:
            print("비슷한 분류: %s" % ", ".join(후보))
        return

    값들 = [행[2] for 행 in 분류별_행]
    합계 = sum(값들)
    건수 = len(값들)
    최대 = max(값들)
    단위 = 설정["단위"]

    print()
    print("[분류 요약: %s]" % 분류)
    print("  합계         %10s %s" % (format(합계, ","), 단위))
    print("  건수         %10s 건" % format(건수, ","))
    print("  최댓값       %10s %s" % (format(최대, ","), 단위))
    if 건수 != 0:
        print("  평균         %10.1f %s" % (합계 / 건수, 단위))


def main():
    설정 = config.설정()
    print("=== %s 분석 ===" % 설정["이름"])

    행들 = 읽기(설정["파일"])
    print("읽은 행 수: %d" % len(행들))

    남김, 버림 = 정제(행들, 설정)
    print("분석할 행 수: %d" % len(남김))
    print("버린 행 수: %d  (%s)" % (
        sum(버림.values()),
        " · ".join("%s %d" % (k, v) for k, v in 버림.items())))

    분석하고_출력하기(남김, 설정)
    if len(sys.argv) > 1:
        분류_요약하기(남김, sys.argv[1], 설정)


if __name__ == "__main__":
    main()
