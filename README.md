# humanize-ko

한국어, 영어, 혼합 글의 번역투, 상투구, 균일한 리듬을 윤문하거나 검사하는 Claude Code 스킬이다. 윤문은 순서와 내용을 바꾸지 않고, 요점이나 구성 같은 내용 문제는 다루지 않는다.

## 설치

```bash
git clone https://github.com/devcsb/humanize-ko.git ~/.claude/skills/humanize-ko
```

Claude Code에서 `/humanize-ko`로 명시 호출한다. 자동으로 실행되지 않는다.

## 구성

| 경로 | 내용 |
| --- | --- |
| `SKILL.md` | 호출 때 읽는 지침 |
| `references/patterns.json` | 문체 후보 규칙 35개와 각 규칙의 근거 ID |
| `references/evidence.md` | 근거 ID별 출처와 관찰 범위 |
| `references/editing.md` | 필요할 때만 읽는 편집 예시 |
| `scripts/scan.py` | 표준 라이브러리만 쓰는 후보 스캐너 |
| `tests/test_scan.py` | 스캐너 단위 테스트 |

## 스캐너 단독 실행

```bash
python3 scripts/scan.py draft.md                  # 후보 위치 보고
python3 scripts/scan.py --compare before.md after.md   # 변경률 확인 (30% 초과 경고, 50% 초과 중단)
python3 scripts/scan.py --explain ko-beyond-merely     # 규칙의 근거 보기
python3 -m unittest discover -s tests
```

스캔 결과는 검토할 위치를 좁히는 후보일 뿐이며 작성자 판별이나 자동 삭제 규칙이 아니다.

`SKILL.md`는 `~/.claude/korean-tone-detail.md`가 있으면 한국어 톤 참고로 읽는다. 이 파일은 저장소에 없고 없어도 동작한다.
