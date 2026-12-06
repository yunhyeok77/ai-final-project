import csv
from pathlib import Path
import sys

import pytest

import main


def pytest_sessionfinish(session, exitstatus):
	"""pytest 실행 결과를 사람이 읽을 수 있는 텍스트 파일로 저장한다."""
	reporter = session.config.pluginmanager.get_plugin("terminalreporter")
	if reporter is None:
		return

	결과 = [f"pytest 종료 코드: {exitstatus}"]
	for 이름 in ("passed", "failed", "error", "skipped", "xfailed", "xpassed"):
		개수 = reporter.stats.get(이름, [])
		if 개수:
			결과.append(f"{이름}: {len(개수)}")

	Path("pytest-result.txt").write_text("\n".join(결과) + "\n", encoding="utf-8")


@pytest.fixture
def 설정():
	return {
		"이름": "테스트",
		"파일": "",
		"분류열": "과목",
		"수치열": "점수",
		"날짜열": "날짜",
		"최댓값": 100,
		"단위": "점",
	}


def 행(과목="수학", 점수="50", 날짜="2024-01-01"):
	return {"과목": 과목, "점수": 점수, "날짜": 날짜}


class Test경계값:
	"""최댓값 경계의 포함 여부와 범위 밖 집계를 검증한다."""

	def test_0과_최댓값은_남는다(self, 설정):
		남김, 버림 = main.정제([행(점수="0"), 행(점수="100")], 설정)
		assert [항목[2] for 항목 in 남김] == [0, 100]
		assert 버림["범위 밖"] == 0

	def test_음수와_최댓값초과는_버리고_정확히_센다(self, 설정):
		남김, 버림 = main.정제([행(점수="-1"), 행(점수="101")], 설정)
		assert 남김 == []
		assert 버림["범위 밖"] == 2

	def test_최댓값_바로_아래는_남는다(self, 설정):
		남김, _ = main.정제([행(점수="99")], 설정)
		assert 남김[0][2] == 99


class Test파일없음:
	"""없는 파일은 즉시 종료하고 정상 파일은 읽는지 검증한다."""

	def test_없는_파일은_경로를_출력하고_코드_1로_종료한다(self, tmp_path, capsys):
		경로 = tmp_path / "없는.csv"
		with pytest.raises(SystemExit) as 종료:
			main.읽기(str(경로))
		assert 종료.value.code == 1
		assert str(경로) in capsys.readouterr().out

	def test_정상_파일은_정상적으로_읽힌다(self, tmp_path):
		경로 = tmp_path / "자료.csv"
		with 경로.open("w", encoding="utf-8", newline="") as 파일:
			writer = csv.DictWriter(파일, fieldnames=["과목", "점수", "날짜"])
			writer.writeheader()
			writer.writerow(행())
		assert main.읽기(str(경로)) == [행()]


class Test공백제거:
	"""분류명에 섞인 공백이 제거되는지 검증한다."""

	@pytest.mark.parametrize("표기", ["수학 ", " 수학", "수 학", " 수 학 ", "수\t학", "수\u3000학", "수\xa0학"])
	def test_공백을_제거한다(self, 설정, 표기):
		남김, _ = main.정제([행(과목=표기)], 설정)
		assert 남김[0][1] == "수학"

	def test_공백만_다른_행은_같은_분류가_된다(self, 설정):
		남김, _ = main.정제([행("수학", "10"), 행(" 수학 ", "20"), 행("수\t학", "30")], 설정)
		main.분석하고_출력하기(남김, 설정)
		assert {항목[1] for 항목 in 남김} == {"수학"}
		assert sum(항목[2] for 항목 in 남김) == 60


class Test영어한국어통일:
	"""영어 별칭을 한국어 과목명으로 통일하는지 검증한다."""

	@pytest.mark.parametrize("입력,기대", [
		("English", "영어"), ("Math", "수학"), ("Programming", "프로그래밍"),
		("영어", "영어"), ("수학", "수학"), ("프로그래밍", "프로그래밍"), ("물리", "물리"),
	])
	def test_표기를_한국어로_정규화한다(self, 설정, 입력, 기대):
		남김, _ = main.정제([행(과목=입력)], 설정)
		assert 남김[0][1] == 기대

	def test_영어와_한국어_표기를_한_분류로_합산한다(self, 설정, capsys):
		남김, _ = main.정제([행("Math", "10"), 행(" 수 학 ", "20")], 설정)
		main.분석하고_출력하기(남김, 설정)
		assert {항목[1] for 항목 in 남김} == {"수학"}
		assert sum(항목[2] for 항목 in 남김) == 30
		assert "수학" in capsys.readouterr().out

	def test_여러_표기가_정확히_네_과목으로_모인다(self, 설정):
		표기들 = ["Math", "수학", "English", "영어", "Programming", "프로그래밍", "물리"]
		남김, _ = main.정제([행(과목=과목) for 과목 in 표기들], 설정)
		assert {항목[1] for 항목 in 남김} == {"수학", "영어", "프로그래밍", "물리"}


def test_전체_흐름_출력(tmp_path, monkeypatch, capsys, 설정):
	"""main 실행의 행 수, 제거 결과, 별칭 집계를 회귀 검증한다."""
	경로 = tmp_path / "입력.csv"
	with 경로.open("w", encoding="utf-8", newline="") as 파일:
		writer = csv.DictWriter(파일, fieldnames=["과목", "점수", "날짜"])
		writer.writeheader()
		writer.writerows([
			행("Math", "100"), 행(" 수 학 ", "50"), 행("English", "80"),
			행("수학", "101"), 행("수학", "오류"),
		])
	설정["파일"] = str(경로)
	monkeypatch.setattr(main.config, "설정", lambda: 설정)
	main.main()
	출력 = capsys.readouterr().out

	assert "읽은 행 수: 5" in 출력
	assert "분석할 행 수: 3" in 출력
	assert "버린 행 수: 2" in 출력
	assert "Math" not in 출력
	assert "English" not in 출력
	수학_행 = [줄 for 줄 in 출력.splitlines() if "수학" in 줄 and "150 점" in 줄]
	assert len(수학_행) == 1
	assert "150" in 수학_행[0]
