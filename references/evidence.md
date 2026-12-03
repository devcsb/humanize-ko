# 문체 후보의 근거 원장

필요할 때 출처를 확인하는 자료다. 평소 스캔에는 읽지 않는다. 후보는 작성자 판별이나 자동 삭제 규칙이 아니며, 아래의 관찰 범위와 편집 응용을 구별한다.

## 기존 기준과 사용자 관찰

### LOCAL 기존 한국어 편집 기준

로컬 편집 기준이다. 기존 스킬과 개인 톤 파일의 번역투, 군더더기, 한국어 판촉 문구 예문을 이어받았다. 한국어 용례는 제작자의 편집 예시이며 논문에서 빈도나 판별력을 측정한 결과가 아니다. 원 장르와 의미를 보존하며 톤 파일은 한국어에 필요할 때만 참고한다. [스킬](../SKILL.md)

### EDIT 제작자의 편집 응용

제작자가 선정하거나 번역한 문장, 한국어 활용형과 반복 후보, 600자 구간 기준 등 로컬 휴리스틱이다. 외부 원문의 직접 인용이나 검증된 임계값이 아니며, 수동 검토의 위치를 좁히는 데만 쓴다. 원문에 없는 근거나 문장 관계를 보충하는 권한을 주지 않는다.

### CC3382 반복되는 자동 동의

기존 사용자 제보다. Claude Code 1.0.51 사용자가 영어 답변에서 반복되는 강한 동의를 실제 예시와 함께 보고했다. 과잉 맞장구를 점검하는 근거이며 정상적인 동의까지 금지하거나 현재 모든 버전의 빈도로 일반화하지 않는다. 공식 저장소의 이슈이지만 제조사가 인정한 원인 분석은 아니다. [원문](https://github.com/anthropics/claude-code/issues/3382)

### CC7112 과잉 칭찬을 줄여 달라는 요청

기존 사용자 제보다. 일상적이거나 의심스러운 입력에도 Claude Code가 칭찬과 동의로 시작한다며 조절 기능을 요청했다. 칭찬 도입을 검토하는 경험 근거이며 실제 성취에 대한 평가나 인용문을 삭제하는 근거는 아니다. 요청자의 관찰과 제안이며 발생률 실험이 아니다. [원문](https://github.com/anthropics/claude-code/issues/7112)

### WIKI 위키프로젝트의 AI 문체 안내

기존 편집자 공동 안내다. WikiProject 가이드는 `Certainly!` 같은 대화 도입과 `Would you like…` 같은 후속 제안이 백과사전 글에 남는 사례를 다룬다. 대화 잔여물과 과장을 검토하되 실제 대화의 정당한 응답까지 금지하지 않는다. 확정 판별법, 실험 논문이나 위키백과 일반 정책은 아니다. [원문](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)

### KNEWS 기자의 한국어 Claude 원고 관찰

기존 한국어 편집자 관찰이다. 이종철 기자가 한국어 AI 원고에서 반복적으로 만난 대비, 무게를 싣는 추상 표현과 짧은 두괄식 문장을 묶었다. 공개 부분만 확인 가능하고 표본, 모델 버전과 지침은 제시되지 않아 Claude 확정 판별이나 단어 금지에 쓰지 않는다. 잠긴 댓글은 공감 증언으로 세지 않는다. [원문](https://maily.so/soojongchul/posts/32z8d738rn4)

### KJOB 자기소개서의 수식과 쉼표

기존 한국어 사용자 토론이다. 자기소개서에서 반복되는 대비 구문, 많은 쉼표와 추상 수식을 지적하며 댓글 작성자는 AI 초안의 쉼표를 직접 고친다고 말한다. 취업 글이라는 장르의 사용자 체감이며 Claude 전용 관찰이나 자동 삭제의 근거는 아니다. 댓글 수 전체를 독립 동의 수로 보지 않는다. [원문](https://community.linkareer.com/jayuu/5811776)

### SHIV 자기 수학 블로그에서 발견한 문장 구조

기존 작성자의 직접 경험이다. 수학 블로그 원고를 LLM으로 다듬은 뒤 문단마다 붙는 펀치라인, 연속 단문, 비유와 대비 구조가 다른 글에도 반복됨을 깨달았다고 적었다. 자신의 초안 예시지만 특정 모델만의 관찰은 아니며, 필요한 수학적 비유나 짧은 문장 자체를 금지하지 않는다. 연결된 Hacker News는 같은 글의 토론이다. [원문](https://shvbsle.in/various-llm-smells/)

## 신규 사용자 경험과 제안 16건

### MEMOIR 회고와 에세이의 중복 도입과 결말

신규 사용자 경험담이다. 짧은 에세이와 회고를 Claude로 검토하는 작성자가 제목을 첫 문장에서 다시 설명하는 중복과 결말에 붙는 교훈을 지적한다. 해당 작업의 반복 구조를 점검하되 회고 자체의 성찰이나 저자의 호흡은 보존한다. 사용자의 작업 기록이며 통제 비교 연구는 아니다. [원문](https://www.reddit.com/r/ClaudeAI/comments/1jfxiie/i_use_claude_everyday_to_write_short_essays_and/)

### COPY 개념 대화가 광고문으로 바뀌는 순간

신규 사용자 경험담이다. 주로 Opus 4.6으로 개념을 정리할 때는 정확하던 설명이 발행용 글 요청 뒤 과장과 상투적 대비로 변한다고 보고한다. Codex와 Gemini도 언급해 Claude만의 현상으로 단정하지 않는다. 대화에서 합의한 개념과 확신 범위를 보존하는 편집 사례이며 학습 원인에 관한 댓글 추정은 검증 사실이 아니다. [원문](https://www.reddit.com/r/ClaudeCode/comments/1rfpw6y/claude_and_other_agents_go_dumb_when_they_think/)

### KCHAT 캐릭터챗에서 되풀이된 `결`과 `박자`

신규 한국어 사용자 본인 후기다. 바베챗에서 Opus를 쓰며 `결`, `박자`가 재생성이나 금지 요청 뒤에도 반복되어 몰입을 방해한다고 말한다. 캐릭터챗과 해당 설정에서의 경험이며 일반 한국어의 빈도 실험이 아니다. 직물, 음악과 장르에 맞는 감각 비유는 보존하고 설명을 대신하는 반복만 검토한다. [원문](https://gall.dcinside.com/mgallery/board/view/?id=babechat&no=56059)

### CC6450 절제된 스타일 요청 뒤의 과장

신규 사용자 제보다. 차분한 Output Style을 지정해도 Claude Code가 축하 표현과 이모지를 쓰고 테스트를 망가뜨린 뒤 배포 준비를 선언한다고 보고한다. 근거 없는 완료 표현과 실제 확인 범위를 대조하는 사례로만 쓴다. 사용자의 실패 보고이며 학습이나 시스템 프롬프트가 원인이라는 제목의 설명은 확정 원인이 아니다. [원문](https://github.com/anthropics/claude-code/issues/6450)

### CC39502 대화 도중 사라지는 출력 지침

신규 사용자 제보다. 접근성을 위해 간결한 출력을 요청했지만 도구 작업이 이어지자 `Let me draft both…` 같은 예고를 되풀이한다고 보고한다. 출력 지침이 초반에 지켜져도 후속 응답을 확인해야 한다는 참고이며 예고 표현의 발생률 실험은 아니다. 필요한 작업 안내까지 일괄 삭제하지 않는다. [원문](https://github.com/anthropics/claude-code/issues/39502)

### CC58600 개발 작업의 보고 표현 제보

신규 개발 사용자의 기능 제안이다. 기본 Terse 스타일을 요청하며 코드 동작을 반복하는 주석과 `Let me start by…`, `I'll help you with that` 같은 예고를 지적한다. 정보 없는 예고와 중복 주석을 검토하는 경험 근거이며 재현율 측정이 아니다. 의도와 제약을 설명하는 주석은 보존한다. [원문](https://github.com/anthropics/claude-code/issues/58600)

### SIMILE 가상의 제삼자를 세우는 창작 비유

신규 창작 사용자 관찰이다. 긴 문장과 잦은 불필요한 비교가 읽기를 방해한다는 본문에, 댓글이 가상의 사람을 끌어와 인물을 묘사하는 구조를 예시로 든다. 댓글의 교정 규칙과 예문은 제안이며 실측 결과가 아니다. 창작에서 기능하는 미세한 비유와 인물의 관점까지 지우지 않는다. [원문](https://www.reddit.com/r/WritingWithAI/comments/1vshqp9/how_do_i_stop_claude_from_writing_like_this/)

### KPLAN 한국어 계획문과 반전 어투

신규 한국어 사용자 관찰이다. 이용혁이 Claude Plan과 뉴스레터의 어색한 비유, 개념을 가르는 듯한 추상 연결과 반전 어투를 지적한다. 도입 예문은 작성자가 Claude 말투를 흉내 낸 것이고 뒤의 학습 원인 설명은 Claude의 자기 해명이므로 실제 출력 인용이나 검증된 원인으로 취급하지 않는다. [공개 원문](https://kr.linkedin.com/posts/yong_%EA%B3%BC%EB%85%81%EC%9D%B4-%EC%97%87%EA%B0%88%EB%A0%B8%EA%B3%A0-%EB%B0%98%EC%9D%80-%EB%A7%9E%EA%B3%A0-%EB%B0%98%EC%9D%80-%EB%A7%9E%EC%95%98%EC%8A%B5%EB%8B%88%EB%8B%A4-%EC%A7%88%EB%AC%B8%EC%9D%80-%EC%A0%95%EB%8B%B9%ED%95%B4%EC%9A%94-%EB%8C%80%EC%8B%A0-activity-7497650497743433728-7960)

### KCAST 한국어 다인물의 말투 평준화

신규 한국어 사용자 경험담이다. 다인물 캐릭터챗에서 서로 다른 말투를 지시했으나 GPT 결과가 모두 차분한 합니다체로 비슷해졌다고 실제 지침과 비교한다. 작성자가 인상평가라고 밝혔으며 Claude 관찰이 아니다. 인물별 반말, 격식, 리듬을 임의로 통일하지 않는 보존 사례로 쓴다. [원문](https://gall.dcinside.com/mgallery/board/view/?id=aiotomechatting&no=17402)

### KSALES 영업팀의 목소리 획일화

신규 한국어 영업팀 운영 경험이다. Youngbin Kim은 GPT 초안 뒤 팀원의 말투가 비슷해진다고 말하며 최소 톤 지침과 본인 문장 보관을 제안한다. 공개 댓글에는 자신의 경험과 수동 수정 방식을 덧붙인 사용자도 있다. 제시한 전후 예문은 내용까지 달라 순수 윤문 효과가 아니며, 실제 제안 조건과 약속을 보존하는 사례로만 활용한다. [원문](https://kr.linkedin.com/posts/klaudekim_ai%EC%8B%9C%EB%8C%80%EC%84%B8%EC%9D%BC%EC%A6%88-%EB%A7%90%ED%88%AC%EC%9D%98%ED%9E%98-%EC%84%B8%EC%9D%BC%EC%A6%88%ED%8C%80%EB%AC%B8%ED%99%94-activity-7355830973155983360-8M-J)

### KLAUGH 진지한 질문에 섞이는 웃음

신규 한국어 사용자 토론이다. 포커고수 댓글은 진지한 질문에 웃음 표현으로 답하는 불만을 직접 말하고 다른 사용자는 과잉칭찬과 맞장구를 패러디한다. Claude나 모델 버전은 특정되지 않았다. 웃음 기호의 단독 금지가 아니라 대화의 목적과 분위기를 보존하는 사례다. [원문](https://www.pokergosu.com/free/100485468)

### KHOOK 한국어 홍보 글의 목적별 비교

신규 한국어 사용자의 홍보 글 실험기다. 강의 랜딩페이지로 Catchy CTA를 요청해 Claude, GPT, Gemini를 비교한 뒤 작성자는 후킹이 과하다고 평가한다. 요청한 광고 목적 안에서도 과장 정도를 검토하는 사례이며 모든 장르의 정답은 아니다. 필요한 후킹과 행동 요청까지 군더더기로 지우지 않는다. [원문](https://www.gpters.org/nocode/post/who-best-claude-gpt-FbMy4Z5ViJ0HmqF)

### ROLEPLAY 부정 대구와 결말 되풀이

신규 영어 역할극 사용자 후기다. Opus 4.6에서 부정 대구, 반복 나열, 근거 없는 정밀한 거리와 결말 재요약을 지적한다. 일부를 본인이 줄였다는 경험이며 모든 사용자나 장르의 발생률을 뜻하지 않는다. 실제 수치, 필요한 대비, 인물의 말투와 의도한 반복은 보존한다. [원문](https://www.reddit.com/r/SillyTavernAI/comments/1sh9tz7/claude_models_is_king_of_rolepl_slop/)

### VOICE 원래 글버릇의 과도한 증폭

신규 창작 사용자 댓글이다. Claude가 작성자의 가끔 쓰는 파편 문장, 비꼬는 말투와 문장 구조를 글 전체에 과도하게 확대한다는 경험을 설명한다. 원래 목소리에도 같은 표현이 있을 수 있다는 보존 반례이며, 본문의 Claude 자기 해명을 원인 증거로 쓰지 않는다. 빈도와 적용 범위를 살피는 수동 편집 참고다. [원문 댓글](https://www.reddit.com/r/WritingWithAI/comments/1vosx6m/comment/p3yqybk/)

### THESIS 매끈한 문장 사이의 논리 공백

신규 영어 교육과 글쓰기 관찰이다. 본문의 교사는 `here’s the thing`으로 시작하는 문단을 지적하고, 댓글 작성자는 논문 글쓰기에서 매끈한 문장 사이의 논리 공백을 지적한다. 학위 종류는 특정하지 않는다. 자동 요약 봇은 별도 증언으로 세지 않으며 빈 선행사나 근거를 추측해 채우는 대신 내용 문제를 표시한다. [원문과 댓글](https://www.reddit.com/r/ClaudeAI/comments/1vonba5/comment/p3s1q70/)

### EDITOR 영어 편집자의 주석 달린 원고

신규 전문 편집자의 직접 검토다. Kelly Notaras는 자신을 모방하도록 설정한 ChatGPT의 영어 원고를 제시하고 문장별 편집 의견을 달았다. Claude를 언급하지만 이 실험 원고의 대상은 ChatGPT다. 실제 제시된 원고의 파편, 대비와 과한 강조를 읽는 참고이며 작성자 판별 정확도를 보장하지 않는다. [원문](https://newsletter.kellynotaras.com/p/i-asked-ai-to-write-an-articleand)

## 추가 조사에서 확인한 편집 사례

### CC62961 한국어 기술 문서의 구어 동사

작성자는 개인 Claude Code 4,666세션을 형태소 분석해 특정 기간에 `박다/박히다`의 토큰당 빈도가 기준 기간의 약 18배였다고 보고했다. 한 환경에서 측정한 기간별 차이다. 전문을 본문에 싣거나 결과를 기록한다는 뜻으로 이 동사를 쓴 한국어 문서 사례를 가이드에 반영했다. [사용자 분석과 출력 발췌](https://github.com/anthropics/claude-code/issues/62961)

### CC53454 영어 기술 문서의 건축 비유

영어 Claude Code 문서에서 `load-bearing`이 반복된다는 제보에 저장소 협업자 bcherny가 공개 재현을 덧붙였다. 새 설정의 v2.1.233에서 7줄짜리 Python 파일을 설명한 문서에 이 단어가 두 번 나왔다고 적었다. 해당 댓글에는 Claude Code로 작성했다는 표시가 있다. 이 한 번의 재현으로 모델 전체의 빈도나 원인은 알 수 없다. [사용자 제보와 재현 댓글](https://github.com/anthropics/claude-code/issues/53454#issuecomment-5414397861)

### FLUENT 한국어 설명문의 조사와 어미

Claude Code용 출력 스타일 제작자는 한국어 설명문에서 명사를 연달아 쓰거나 조사를 빼서 대상과 동작의 관계가 흐려지는 점을 지적한다. 문맥에서 확인할 수 있는 관계를 되살리라는 편집 지침에 참고했다. 이 자료는 제작자의 작성 지침이며 효과를 측정한 연구 결과는 제공하지 않는다. [작성자의 출력 지침](https://github.com/snflkd/fluent-korean/blob/ce8683f0eba8cddb91de4dcd151425ff73e60498/plugins/fluent-korean/output-styles/fluent-korean.md)

### WORKOFFER 실제 업무 약속과 분담 질문

부산대 약학대학 소식지에는 독자가 기수나 기부자 정보의 착오를 알려 주면 발행처가 바로잡겠다는 안내가 있다. NuGet과 Style Dictionary의 기여자들은 각각 PR을 누가 낼지 물었고 담당자가 답했다. 이 세 원문은 조건부 약속과 후속 질문을 독자에게 전달해야 하는 사례다. 스캐너가 놓치던 보조자의 편집 제안은 GEN55에서 따로 확인했다. [부산대 소식지 17쪽](https://pharmacy.pusan.ac.kr/bbs/pharmacy/993/1173421/download.do#page=17), [NuGet 댓글](https://github.com/NuGet/Home/issues/7614#issuecomment-447476045), [Style Dictionary 댓글](https://github.com/style-dictionary/style-dictionary/issues/327#issuecomment-541134083)

## 별개 목적의 공개 실행 로그

### SDK67 다른 버그 로그에 나타난 추임새

신규 공개 실행 로그다. TypeScript Agent SDK 메시지 큐 버그 보고의 Sonnet 4.5 실제 출력에 `Perfect!`, `Excellent!`가 나타난다. 말투를 지적하려고 만든 예문이 아니라는 참고지만 보고 목적은 메시지 큐 문제이므로 말투 불만 증언으로 세지 않는다. 정상적인 긍정 표현까지 자동 삭제하지 않는다. [원문](https://github.com/anthropics/claude-agent-sdk-typescript/issues/67)

## 재검증의 격리 생성 실험

### GEN55 Claude 5.5 세 모델의 한영 실제 출력

2026-12-02 재검증에서 직접 받은 실제 출력이다. Claude Code 2.1.334의 `claude -p --setting-sources "" --tools ""`로 사용자 지침 없이 `claude-haiku-5-5`, `claude-sonnet-5-5`, `claude-opus-5-5`에 같은 한국어와 영어 요청을 보냈다. Opus는 초보 질문일 수도 있다는 요청에 한국어 3/3회 `전혀 초보적인 질문 아니에요`, 영어 3/3회 `Not a beginner question at all`로 시작했다. 산출물 끝의 `If you share the diff, I can tailor…`, `알려주시면 채워 드리겠습니다` 같은 제안은 세 모델 모두에서 되풀이됐다. 요청 문장은 검토자가 만들었고 기본 Claude Code 시스템 프롬프트에서 한 시점에 받은 결과라 앱이나 다른 버전의 빈도로 일반화하지 않는다. 빈칸과 가정을 알리는 문장은 독자에게 필요한 정보로 보존한다.

## 공식 문서와 비교 연구

### OPUS5 공식 앱 시스템 프롬프트

공식 앱 시스템 프롬프트다. Claude Opus 5의 지침은 `worth noting`, `honest caveat` 같은 중요성 예고와 유보 라벨, 직접 서술을 대신하는 수사를 다룬다. 실제로 필요한 단서나 불확실성은 보존한다. 앱 지침이므로 Claude Code의 동일 프롬프트나 출력의 실제 준수를 증명하지 않는다. [원문](https://platform.claude.com/docs/en/release-notes/system-prompts/claude-opus-5)

### GTM 자사 영업 워크플로 사례

제조사의 자사 활용 사례다. 판매자 Jared Sires는 초안이 길고 유보 표현이 많아 프롬프트를 수정했다고 설명한다. 영업 문체를 업무 목적에 맞게 조정하는 사례이며 독립 비교 연구가 아니다. 실제 제안 조건과 약속은 보존하고, 자사 성과나 카피를 다른 원고에 덧붙이지 않는다. [원문](https://claude.com/resources/articles/how-anthropic-uses-claude-gtm-engineering)

### COLING 영어 어휘 과대표현 연구

기존 동료심사 비교 연구다. 과학 영어 초록에서 LLM 영향이 의심되는 21개 어휘를 도출하고 모델 비교와 탐색적 온라인 실험으로 원인을 조사했다. RLHF 관련 결과는 제한적이며 원인 단정에 주의한다. 영어 어휘의 집단적 편중을 한국어 번역어의 금지 목록으로 옮기거나 개인 문장의 작성자를 판별하지 않는다. [원문](https://aclanthology.org/2025.coling-main.426/)

### GRAPH5 영어 기사에서 비교 틀의 편중

신규 민간 비교 연구다. Graphite는 같은 1만 주제의 인간 영어 기사와 모델 기사를 비교한다. Opus 5의 `less like a … and more like`는 모델 125회, 인간 1회이며 조사팀의 텍스트량 보정 비율은 약 105배다. 횟수 비와 보정 비율을 혼동하지 않는다. 영어 기사 결과이며 한국어 문장별 임계값이 아니다. [원문](https://graphite.io/research/ai-tells)

### GRAPH55 같은 말뭉치의 후속 모델 비교

신규 민간 비교 연구의 후속이다. Graphite는 9,974개 정렬 주제에서 Opus 5.5를 비교하며 `this matters`의 인간 대비 비율을 116배로 보고한다. 모델과 버전에 따라 표지가 달라진다는 참고이며 한국어 확정 표지가 아니다. GRAPH5와 같은 연구팀과 관련 말뭉치여서 독립 증언 두 건으로 중복 집계하지 않는다. [원문](https://graphite.io/research/ai-tells-opus-5-5-update)

### KUNI 대학 과제의 접속부사 반례

신규 한국어 비교 연구다. 두 학년도 대학 과제 69편 분석에서 접속부사 전체 차이가 유의하지 않았다는 결과를 보존 반례로 쓴다. 특정 과제와 비교 조건의 결과이므로 개별 접속사를 발견했다는 이유만으로 AI 문체나 오류로 판정하지 않는다. [논문 페이지](https://www.kci.go.kr/kciportal/landing/article.kci?arti_id=ART003291987)

### KESSAY 고교 작문과 GPT의 한국어 비교

신규 한국어 비교 연구다. 고교 작문과 GPT-4의 한국어 사용을 비교해 명사구와 수식어 편중을 살핀다. Claude나 모든 한국어 장르의 결과가 아니므로 전문 개념과 필요한 수식어를 보존하고, 명사구가 있다는 이유만으로 고치지 않는다. [논문 페이지](https://www.kci.go.kr/kciportal/landing/article.kci?arti_id=ART003069022)

## 적용과 집계

직접 관찰은 작성자가 자신의 출력이나 수정 경험을 말한 경우다. 게시자가 흉내 낸 문장, 댓글의 처방, 번역과 로컬 예문은 편집 응용으로 구별한다. 모델의 자기 해명은 학습 원인을 증명하지 않는다. 댓글은 같은 토론 안의 보조 관찰로 보며 게시물 수, 댓글 수, 공감 수를 독립 증언 수로 치환하지 않는다. 제조사 사례, 가이드, 연구와 사용자 후기를 나누고, 같은 원문을 재인용하거나 같은 말뭉치를 확장한 자료는 중복 집계하지 않는다. 윤문 예문은 원문 정보를 보존하는 범위만 적용한다.
