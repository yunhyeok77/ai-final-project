import csv
import html
import pytest

import main


class _입출력칸:
	"""pytest-html 표의 각 행에 '입력 / 결과' 칸을 추가한다."""

	def pytest_html_results_table_row(self, report, cells):
		줄들 = [값 for 이름, 값 in getattr(report, "user_properties", []) if 이름 == "기록"]
		내용 = "<br>".join(html.escape(str(줄)) for 줄 in 줄들) or "(기록 없음)"
		cells.insert(2, f"<td>{내용}</td>")


@pytest.fixture(scope="session", autouse=True)
def _입출력칸_등록(request):
	"""표 머리글은 테스트 수집보다 먼저 만들어지므로, 첫 테스트 시작 때 직접 끼워 넣는다."""
	관리자 = request.config.pluginmanager
	for 플러그인 in list(관리자.get_plugins()):
		보고서 = getattr(플러그인, "_report", None)
		머리글 = getattr(보고서, "table_header", None)
		if 머리글 is not None and not any("입력 / 결과" in 칸 for 칸 in 머리글):
			머리글.insert(2, "<th>입력 / 결과</th>")
			관리자.register(_입출력칸(), "입출력칸")
			break
	yield


@pytest.fixture
def 기록(request):
	def _기록(내용):
		request.node.user_properties.append(("기록", 내용))
	return _기록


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

	def test_0과_최댓값은_남는다(self, 설정, 기록):
		입력 = [행(점수="0"), 행(점수="100")]
		남김, 버림 = main.정제(입력, 설정)
		기록(f"입력 점수: {[항목['점수'] for 항목 in 입력]!r}; 남은 점수: {[항목[2] for 항목 in 남김]!r}; 범위 밖: {버림['범위 밖']}")
		assert [항목[2] for 항목 in 남김] == [0, 100]
		assert 버림["범위 밖"] == 0

	def test_음수와_최댓값초과는_버리고_정확히_센다(self, 설정, 기록):
		입력 = [행(점수="-1"), 행(점수="101")]
		남김, 버림 = main.정제(입력, 설정)
		기록(f"입력 점수: {[항목['점수'] for 항목 in 입력]!r}; 남은 점수: {[항목[2] for 항목 in 남김]!r}; 범위 밖: {버림['범위 밖']}")
		assert 남김 == []
		assert 버림["범위 밖"] == 2

	def test_최댓값_바로_아래는_남는다(self, 설정, 기록):
		입력 = [행(점수="99")]
		남김, _ = main.정제(입력, 설정)
		기록(f"입력 점수: {[항목['점수'] for 항목 in 입력]!r}; 남은 점수: {[항목[2] for 항목 in 남김]!r}")
		assert 남김[0][2] == 99


class Test파일없음:
	"""없는 파일은 즉시 종료하고 정상 파일은 읽는지 검증한다."""

	def test_없는_파일은_경로를_출력하고_코드_1로_종료한다(self, tmp_path, capsys, 기록):
		경로 = tmp_path / "없는.csv"
		with pytest.raises(SystemExit) as 종료:
			main.읽기(str(경로))
		메시지 = capsys.readouterr().out
		기록(f"입력 경로: {str(경로)!r}; 종료 코드: {종료.value.code}; 출력: {메시지!r}")
		assert 종료.value.code == 1
		assert str(경로) in 메시지

	def test_정상_파일은_정상적으로_읽힌다(self, tmp_path, 기록):
		경로 = tmp_path / "자료.csv"
		with 경로.open("w", encoding="utf-8", newline="") as 파일:
			writer = csv.DictWriter(파일, fieldnames=["과목", "점수", "날짜"])
			writer.writeheader()
			writer.writerow(행())
		결과 = main.읽기(str(경로))
		기록(f"입력 경로: {str(경로)!r}; 결과: {결과!r}")
		assert 결과 == [행()]


class Test공백제거:
	"""분류명에 섞인 공백이 제거되는지 검증한다."""

	@pytest.mark.parametrize("표기", ["수학 ", " 수학", "수 학", " 수 학 ", "수\t학", "수\u3000학", "수\xa0학"])
	def test_공백을_제거한다(self, 설정, 표기, 기록):
		남김, _ = main.정제([행(과목=표기)], 설정)
		기록(f"입력: {표기!r} -> 결과: {남김[0][1]!r}")
		assert 남김[0][1] == "수학"

	def test_공백만_다른_행은_같은_분류가_된다(self, 설정, 기록):
		입력 = [행("수학", "10"), 행(" 수학 ", "20"), 행("수\t학", "30")]
		남김, _ = main.정제(입력, 설정)
		main.분석하고_출력하기(남김, 설정)
		기록(f"입력: {[항목['과목'] for 항목 in 입력]!r}; 결과: {남김!r}")
		assert {항목[1] for 항목 in 남김} == {"수학"}
		assert sum(항목[2] for 항목 in 남김) == 60


class Test영어한국어통일:
	"""영어 별칭을 한국어 과목명으로 통일하는지 검증한다."""

	@pytest.mark.parametrize("입력,기대", [
		("English", "영어"), ("Math", "수학"), ("Programming", "프로그래밍"),
		("영어", "영어"), ("수학", "수학"), ("프로그래밍", "프로그래밍"), ("물리", "물리"),
	])
	def test_표기를_한국어로_정규화한다(self, 설정, 입력, 기대, 기록):
		남김, _ = main.정제([행(과목=입력)], 설정)
		기록(f"입력: {입력!r} -> 결과: {남김[0][1]!r}")
		assert 남김[0][1] == 기대

	def test_영어와_한국어_표기를_한_분류로_합산한다(self, 설정, capsys, 기록):
		입력 = [행("Math", "10"), 행(" 수 학 ", "20")]
		남김, _ = main.정제(입력, 설정)
		main.분석하고_출력하기(남김, 설정)
		출력 = capsys.readouterr().out
		기록(f"입력: {[항목['과목'] for 항목 in 입력]!r}; 결과: {남김!r}; 출력: {출력!r}")
		assert {항목[1] for 항목 in 남김} == {"수학"}
		assert sum(항목[2] for 항목 in 남김) == 30
		assert "수학" in 출력

	def test_여러_표기가_정확히_네_과목으로_모인다(self, 설정, 기록):
		표기들 = ["Math", "수학", "English", "영어", "Programming", "프로그래밍", "물리"]
		남김, _ = main.정제([행(과목=과목) for 과목 in 표기들], 설정)
		기록(f"입력: {표기들!r}; 결과: {[항목[1] for 항목 in 남김]!r}")
		assert {항목[1] for 항목 in 남김} == {"수학", "영어", "프로그래밍", "물리"}


def test_전체_흐름_출력(tmp_path, monkeypatch, capsys, 설정, 기록):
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
	기록(f"입력 CSV 행 5개: {['Math:100', ' 수 학 :50', 'English:80', '수학:101', '수학:오류']!r}; 결과 출력: {출력!r}")

	assert "읽은 행 수: 5" in 출력
	assert "분석할 행 수: 3" in 출력
	assert "버린 행 수: 2" in 출력
	assert "Math" not in 출력
	assert "English" not in 출력
	수학_행 = [줄 for 줄 in 출력.splitlines() if "수학" in 줄 and "150 점" in 줄]
	assert len(수학_행) == 1
	assert "150" in 수학_행[0]
