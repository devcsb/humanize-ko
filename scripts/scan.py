#!/usr/bin/env python3
"""Read-only wording candidates and reproducible character-change measurements.

Change units are exact Levenshtein edits (insertion/deletion/substitution cost 1),
divided by original Unicode code-point count, including whitespace except one
final line break on each side.
Empty to nonempty is 100%. This does not measure semantic fidelity.
"""
import argparse
from bisect import bisect_right
from itertools import islice
import json
from pathlib import Path
import re
import sys

DICTIONARY = Path(__file__).resolve().parents[1] / 'references' / 'patterns.json'
OPENER = r'(?:\A|(?<=[\r\n.!?。！？]))[ \t]*(?:(?:[-+*]|\d+[.)])[ \t]+)?(?:\*{1,2}|_{1,2})?'
SIGNATURE = r'^(?:best(?: regards| wishes)?|(?:kind|warm) regards|regards|sincerely|cheers|(?:many )?thanks(?: again)?),[ \t]*\r?\n[^\n]{1,48}'


def protected_mask(text):
    """Mask practical Markdown/code/quotation/URL spans without changing offsets."""
    mask = bytearray(len(text))

    def protect(start, end):
        mask[start:end] = b'\x01' * (end - start)

    fence = None
    offset = 0
    for line in text.splitlines(keepends=True):
        marker = re.match(r' {0,3}(`{3,}|~{3,})(.*)', line)
        if fence:
            protect(offset, offset + len(line))
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                fence = None
        elif marker:
            fence = marker[1]
            protect(offset, offset + len(line))
        elif re.match(r' {0,3}>', line):
            protect(offset, offset + len(line))
        offset += len(line)

    # Equal-length backtick spans may cross soft line breaks, but not blocks.
    block_break = r'\r?\n[ \t]*(?:\r?\n|#{1,6}[ \t]+|>|[-+*][ \t]+|\d+[.)][ \t]+|`{3,}|~{3,}|[-*_]{3,}(?=[ \t]*(?:\r?\n|$)))'
    inline = r'(?<!`)(`+)(?!`)(?:(?!' + block_break + r')[\s\S])*?(?<!`)\1(?!`)'
    for match in re.finditer(inline, text):
        protect(*match.span())
    for match in re.finditer(r'\b(?:https?://|www\.)[^\s<>"“”‘’\']+', text, re.IGNORECASE):
        protect(*match.span())

    # Hide protected delimiters before pairing quotes, so an unmatched quote
    # inside code cannot consume an opening quote in the surrounding prose.
    quote_text = ''.join(' ' if mask[index] else char
                         for index, char in enumerate(text))
    # A quote after a letter/number (e.g. 5") is not an opening quotation.
    # Paired direct quotations may cover multiple lines and paragraphs.
    # Word-internal apostrophes and possessive endings are not quote openings.
    quotes = (
        r'''(?<![\w\\])"(?=\S)(?:[^"\\]|\\.)*?"|“[^”]*”'''
        r"|(?<![\w\\])'(?![0-9]{2}s\b)(?=\S)(?:[^'\\]|\\.|(?<=[A-Za-z])'(?=[A-Za-z]))*?'(?![A-Za-z0-9])"
        r"|(?<![\w\\])‘(?=\S)(?:[^’\\]|\\.|(?<=[A-Za-z])’(?=[A-Za-z]))*?’(?![A-Za-z0-9])"
    )
    for match in re.finditer(quotes, quote_text):
        protect(*match.span())
    return mask


def sentence_boundaries(text, mask):
    # Protected spans also end a candidate's context. A quoted offer and an
    # editing verb on the other side of it cannot corroborate one another.
    stop = (r'[!?。！？;；\r\n]|\.(?!\w)(?<!\bvs\.)(?<!\betc\.)(?<!\be\.g\.)(?<!\bi\.e\.)'
            r'|,(?=\s*(?:but|since|(?:or|and)\s+(?:would|shall|could|do|want))\b)|(?<=고)[,，]'
            r'|\b(?:after|before|once|until|while) (?=(?:you|they|he|she|we|I)\b)')
    cuts = {0, len(text)}
    cuts.update(m.end() for m in re.finditer(stop, text, re.IGNORECASE))
    for span in re.finditer(b'\x01+', mask):
        cuts.update(span.span())
    return sorted(cuts)


def alternatives(item, key):
    if key not in item:
        return None
    values = item[key]
    if not isinstance(values, list) or not values or not all(isinstance(v, str) and v for v in values):
        raise ValueError(key + ' must be a nonempty list of patterns: ' + item['id'])
    return re.compile('|'.join(values), re.IGNORECASE)


def request_prose(request):
    """Look for the user's speech act in ordinary prose, never in a quoted example."""
    if not request:
        return None
    mask = protected_mask(request)
    plain = ''.join(' ' if mask[i] else c for i, c in enumerate(request))
    plain = re.sub(r"\b(?:do not|don['’]t|without|no need to)\s+[^,.!?;\n]{1,120}|"
                   r"[^.!?。！？,\n]{0,60}(?:하지 말고|하지 마세요|해 ?주지 마)", ' ', plain, flags=re.I)
    return plain


def request_purpose(request, *, already_masked=False):
    plain = request if already_masked else request_prose(request)
    if not plain:
        return None
    # A direct request for judgment or reassurance makes that judgment an answer.
    evaluation = (r"\b(?:is|would|does) (?:this|that|it|my question|this question)\b[^.!?\n]{0,60}"
                  r"(?:\b(?:good|fair|appropriate|suitable|effective|clear)\b[^.!?\n]{0,25}\bquestion|"
                  r"\bquestion\b[^.!?\n]{0,30}\b(?:work|good|clear|appropriate))|"
                  r"\b(?:evaluate|critique|assess|rate|review) (?:my|this|the) (?:interview |survey )?question|"
                  r"\b(?:whether|if) (?:my|this|that) (?:interview |survey )?question is (?:too |sufficiently )?"
                  r"(?:leading|open-ended|fair|clear|specific|(?:any )?good)\b|"
                  r"\bis it (?:normal|silly|wrong|okay|reasonable) to (?:ask|wonder|mix up|confuse|feel confused)\b|"
                  r"(?:묻는|질문하는|모르는|헷갈리는)\s*(?:게|건|게 그렇게|것이)\s*(?:이상한|잘못된|당연한)\s*(?:건가|일까|가요)|"
                  r"질문[^.!?。！？\n]{0,35}(?:괜찮은지|(?:공정|적절)한지|유도\s*질문인지|어떤가요|괜찮을까|평가해|검토해|피드백)|"
                  r"(?:좋은|적절한|괜찮은)\s*질문(?:일까|인가|인지)")
    support = (r"\b(?:reassure|comfort|console) me\b|\b(?:something comforting|need (?:some )?reassurance|"
               r"sit with me (?:in|through)|help me feel (?:a (?:bit|little) )?better|(?:help me|help) calm(?:ing)? down|(?:kind|comforting) words?)\b|"
               r"(?:따뜻한|다정한|위로하는)\s*말\s*(?:한마디|좀|부탁)|(?:위로|안심)[^.!?。！？\n]{0,16}(?:받고|해[ 줘주]|듣고|시켜)")
    evaluation += (r"|\bhow (?:good|fair|clear|appropriate|suitable|leading) is (?:my|this|that|the) (?:interview |survey )?question\b|"
                   r"\bis (?:mine|that|this|it) (?:an? )?(?:reasonable|silly|normal|stupid|dumb) (?:question|thing to ask)\b|"
                   r"질문(?:을|이)?\s*(?:자주\s*받는|흔한)지|(?:질문|물어보는 게)[^.!?\n]{0,20}(?:이상한가|괜찮나요)|"
                   r"\b(?:do you (?:often get|get (?:many|a lot of))|how (?:often|common))\b[^.!?\n]{0,50}questions?\b")
    support += (r"|(?:위로|격려|응원|공감|위안|안심)[^.!?。！？,\n]{0,20}(?:부탁|듣고\s*싶|받고\s*싶|필요(?:해|합니다)|해\s*(?:줘|주))|"
                r"(?:다독여|토닥여|달래|(?:제|내)\s*(?:편(?:을)?|얘기|이야기)(?:를)?\s*(?:좀\s*)?들어)\s*(?:줘|주|줄)|"
                r"(?:(?:괜찮|잘하고\s*있)(?:다고|다는)|힘(?:이|을)?\s*(?:될|나게|낼\s*수\s*있는)|기운\s*낼\s*수\s*있는|"
                r"(?:마음|기분)(?:이|을)?\s*(?:놓이게|편해질|나아지도록|풀리게))[^.!?。！？\n]{0,18}(?:말|한마디)[^.!?。！？\n]{0,14}(?:해|부탁|듣고)")
    if re.search(support, plain, re.I):
        return 'support'
    evaluation += (r"|(?:이|그|제)\s*질문(?:으?로|에서)[^.!?。！？\n]{1,45}(?:볼|평가할|파악할|알아낼|확인할)\s*수\s*있|"
                   r"(?:배우|시작하)[^.!?。！？\n]{0,20}늦(?:은|었|지)[^.!?。！？\n]{0,12}[?？]|"
                   r"(?:헷갈리|질문|문의)[^.!?。！？\n]{0,30}(?:얼마나|몇\s*(?:명|건)|어느\s*정도)(?:나|\s|예요)|"
                   r"(?:어려운|헷갈리는|혼동하는)\s*(?:이유|원인)\s*(?:가|은|이)")
    if re.search(evaluation, plain, re.I):
        return 'requested judgment'
    ending_en = (r"(?:^|[.!?;:,]\s*|\b(?:end|close|finish|include)\b[^.!?\n]{0,30}|"
                 r"\b(?:write|draft|rewrite|edit|revise|compose)\b[^.!?\n]{0,80}\band )"
                 r"(?:please )?(?:an? )?(?:offer(?:ing)? to|ask(?:ing)?(?: (?:me|them|him|her|the reader))?"
                 r"(?: (?:at the end|in the (?:last|final) (?:line|sentence)))? (?:if|whether))\b[^.!?\n]{0,65}"
                 r"\b(?:shorter|longer|shorten|revis\w*|rewrit\w*|reword\w*|more formal|tone)\b")
    ending_ko = (r"(?:(?:짧은|긴|간결한|격식 있는)\s*(?:버전|문구|표현|글)(?:[을를이가도])?\s*"
                 r"(?:원하는|원하시는|원할|원하실|필요한|필요하신)지|(?:짧게|간결하게|격식 있게)\s*(?:다듬을지|바꿀지|쓸지))"
                 r"[^.!?。！？\n]{0,24}물어(?:봐|보아)(?:\s*(?:주세요|줘|주실래)|(?=[.!?。！？]|$))")
    if re.search(ending_en, plain, re.I) or re.search(ending_ko, plain):
        return 'requested edit offer'
    # The genre is the object of a writing request. A document mentioned in a
    # request about its delivery or contents does not establish the author's role.
    genre = r'(?:note|message|e-?mail|sign|invitation|announcement|notice|reply|description|letter|post|blurb|caption|speech|handout|draft)'
    if re.search(r'\b(?:reply|respond) (?:on my behalf|to (?:the|my|our|their) (?:supplier|vendor|customer|e-?mail|message))\b', plain, re.I):
        return 'correspondence'
    if re.search(r'\b(?:write|draft|compose|rewrite|word|phrase|prepare|put that in|I need)\s+'
                 r'(?:[\w-]+\s+){0,4}' + genre + r'\b|'
                 r'(?:공지|안내|문구|문장|초안|글|쪽지|메일|회신|메시지|메모|댓글|답장)[^.!?。！？\n]{0,32}'
                 r'(?:써\s*(?:주|줘)|작성|부탁|남기고 싶|필요(?:해|합니다)|적어\s*(?:주|줘))', plain, re.I):
        # The reply may itself *be* the promised update. Only an explicit
        # handoff in the answer may then establish a separate editing aside.
        if re.search(r"\bI(?:['’]ll| (?:can|will|am going to))\s|"
                     r"\bask(?:ing)? (?:them|him|her) (?:for|to (?:share|send|provide|confirm))\b", plain, re.I):
            return None
        if re.search(r'\b(?:reply|e-?mail|letter)\b|메일|답장|회신', plain, re.I):
            return 'correspondence'
        return 'writing'
    # Both a knowledge gap and an actual information question are required to
    # lend context to an otherwise ambiguous apology. Worry alone is insufficient.
    novice = (r"\b(?:beginner|new to|silly|daft|stupid|embarrassed|basic question|should (?:already )?know|pretend(?:ed)?|sheepish|obvious question|"
              r"first time|(?:might|may) (?:seem|be) (?:obvious|basic)|I(?:['’]ve| have) never|"
              r"I(?:['’]m| am) (?:a (?:bit|little) )?(?:lost|confused))\b|초보|기초|민망|처음|쑥스럽|서툴|부끄|창피|몰라서|헷갈")
    inquiry = r"\b(?:how|what|which|where|when|why|does|do|is|are|am)\b[^!?\n]{0,240}\?|어떻|어떡|어떤|어느|왜|뭐|뭔|뭘|무슨|무엇|몇|어디|언제|인가요|건가요|(?:나요|해요|돼요|죠|까요)\?"
    inquiry += r'|(?:뜻|차이|방법|의미)[^.!?。！？\n]{0,16}(?:알려|설명|궁금)'
    if re.search(inquiry, plain, re.I):
        return 'learning' if re.search(novice, plain, re.I) else 'fact'
    return None


SELF_DOUBT = re.compile(
    r"\b(?:feel(?:ing)?|felt|seem|look) (?:like (?:an? )?|(?:a (?:bit|little) |pretty |so )?)"
    r"(?:fool\w*|idiot|silly|ridiculous|daft|sheepish|ashamed|awkward|embarrassed|dumb|stupid|slow)|"
    r"\b(?:except me|everyone (?:else|seem\w*)|(?:got|did) (?:it|this) wrong|the last (?:one|person)|"
    r"pretend(?:ed)?|embarrassed|sheepish|ashamed|should (?:already )?know)\b|"
    r"저만|나만|혼자만|당황|자책|바보|한심|버벅|헤매|둔한|뒤처|뒤쳐|머쓱|무안|어쩔 줄 모르|민망|부끄|창피|"
    r"아는\s*척|(?:묻|물어보|질문하)기(?:엔|에는|가)[^.!?\n]{0,16}(?:기본|기초)|"
    r"\b(?:laugh(?:ed)? at me|heard (?:a|some) (?:snort|laugh)|my face (?:got hot|burned)|"
    r"nodding along|bluffing my way|can['’]t tell .{2,35} apart|thinks? I can['’]t|told .{1,16} the wrong|"
    r"(?:copied what|pretended to|laughed when) (?:I|they))\b|(?:다들|가족이|사람들이)\s*웃|"
    r"(?:나보다|저보다)\s*(?:[가-힣]{1,6}\s+){0,2}잘|구분\s*못했|못\s*한다는\s*소리|머릿속에서.{0,18}자꾸", re.I)
REPORTED_FREQUENCY = re.compile(
    r'\b(?:surveys?|polls?|respondents?|statistics|study (?:found|shows?))\b|'
    r'(?:집계|설문|통계|표본|조사\s*(?:결과|대상))', re.I)
MEASURED_CONFUSION = re.compile(
    r'\b(?:\d+ (?:out of |of )\d+|\d+(?:\.\d+)?(?:%| percent)(?: of)?)\s+'
    r'(?:[\w-]+ ){0,3}(?:visitors|participants|users|readers|people|testers|students|beginners)\b'
    r'[^.!?\n]{0,45}\b(?:confused|mixed up|mistook|misread|unsure|uncertain|weren[’\']t sure)\b', re.I)


def reassurance_purpose(plain, purpose, self_doubt):
    # A request may explicitly decline comfort before asking its real question.
    if plain and purpose == 'support':
        declined = re.sub(r"\b(?:not asking (?:you )?(?:to|for)|don['’]t (?:want|need)) "
                          r"(?:you to )?(?:reassure me|comfort me|(?:any )?(?:reassurance|comfort))\b|"
                          r"(?:위로|안심|격려)(?:해|시켜)?\s*(?:달라는|해\s*달라는|부탁하는|바라는)\s*"
                          r"(?:게|건|뜻이)\s*아(?:니[에야]|닙)", ' ', plain, flags=re.I)
        if declined != plain:
            plain, purpose = declined, request_purpose(declined, already_masked=True)
    if not plain or purpose in ('support', 'requested judgment', 'requested edit offer', 'writing', 'correspondence'):
        return purpose
    support = (r"\b(?:say (?:something|a few words) (?:kind|encouraging)|(?:need|could use) "
                r"(?:some |a little )?(?:encouragement|a pep talk)|tell me (?:I['’]?m|I am) (?:not alone|doing (?:okay|fine)))\b|"
                r"(?:좋은|기운\s*나는)\s*말\s*(?:좀|한마디)|(?:잘하고|잘해내고)\s*있다고\s*말해|"
                r"(?:어떻게|어떡해야)[^.!?\n]{0,18}(?:마음|기분|감정)(?:을|이)?\s*(?:추스|추슬|달래|가라앉)|"
                r"\b(?:how (?:(?:can|do|should) I|am I (?:supposed|meant) to) (?:cope|calm down)|"
                r"(?:how|what can I do)[^.!?\n]{0,32}(?:forgive myself|stop (?:feeling|blaming myself)))\b|"
                r"(?:어떻게|어떡해야)[^.!?\n]{0,24}(?:스스로|자신|나|저)(?:를)?\s*용서|"
                r"\bhow (?:do|can|should) I (?:get past|deal with|overcome|handle) (?:feeling|my (?:feelings|shame)|humiliation)\b|"
                r"(?:수치심|죄책감|창피함|부끄러움|자책|불안감)[^.!?\n]{0,24}(?:견디|견뎌|떨쳐|감당|이겨)")
    if re.search(support, plain, re.I):
        return 'support'
    # When prevalence or the reader's ability is itself the question, a
    # statement about other people or the reader can be the requested answer.
    evaluation = (r"\b(?:am I (?:really |just )?(?:the only|alone|stupid|slow|hopeless|behind)|"
                   r"(?:do|does|is|are) (?:the )?(?:other (?:[\w-]+ ){1,2}|everyone (?:else )?|this |it )"
                   r"(?:also |ever |often |usually |normal |common |typical ))|"
                   r"(?:나|저)(?:만|\s*혼자만)[^.!?\n]{0,28}(?:걸까|건가|나요|인가)(?:요)?\s*[?？]|"
                   r"(?:다른\s*\S+|팀원들|사람들)(?:도|은|이)\s*(?:다\s*)?(?:이러|그러|겪|헷갈)[^.!?\n]{0,12}[?？]|"
                   r"얼마나\s*(?:자주|흔하게)[^.!?\n]{0,50}(?:알고\s*싶|궁금|조사|통계)|"
                   r"왜\s*(?:다들|많은\s*사람|모두)[^.!?\n]{0,35}(?:막히|막힐|헷갈|혼동)|"
                   r"\b(?:would|should) (?:you|I|we) (?:keep|use|drop) (?:my|the|this) (?:interview |survey )?question\b|"
                   r"질문(?:을|은)?\s*(?:유지할|그대로\s*(?:쓸|둘)|빼는 게)\s*(?:까요|까|좋을까)|"
                   r"\bis\s+(?:an? )?(?:good|fair|clear|reasonable|suitable) (?:interview |survey )?question\b")
    if re.search(evaluation, plain, re.I):
        return 'requested judgment'
    if re.search(r"\b(?:how (?:should|do|can) I (?:reply|respond) to|what (?:should|can) I say to)\b|"
                 r"(?:에게|한테)\s*(?:뭐라(?:고)?|어떻게)\s*(?:답|응답|말|얘기)", plain, re.I):
        return 'recipient'
    inquiry = (r"\b(?:explain|show me|tell me) (?:how|what|why|where|when|the difference)\b|"
                r"(?:방법|원리|기준|순서|하는\s*법)[^.!?。！？\n]{0,15}(?:알려|가르쳐|설명)|"
                r"(?:인가|하나|할까|될까|일까|맞아|거야|이야|돼|해)[?？]|\bwho\b[^.!?\n]{1,120}\?")
    if purpose in ('learning', 'fact') or re.search(inquiry, plain, re.I):
        return 'learning' if purpose == 'learning' or self_doubt else 'fact'
    return purpose


def explains_judgment(following):
    """A reason about the question itself can substantiate praise without a prompt."""
    return re.search(r"^(?:(?:it|that|this|the question|the wording) (?:(?:checks|tests) whether|invites|elicits|"
                     r"asks (?:the |an? )?(?:participant|respondent|candidate)|avoids leading|"
                     r"gives (?:the |an? )?(?:interviewee|witness|candidate)|"
                     r"lets (?:the |an? )?(?:interviewee|witness|candidate))\b|"
                     r"(?:keep|use) (?:it|that|this) (?:in|for|as) (?:the |an? |your )?(?:interview|survey)\b|"
                     r"(?:면접|설문|인터뷰)\s*질문으로|(?:지원자|응답자|면접자|답변자)(?:가|는|에게)[^.!?\n]{0,55}수 있|"
                     r"(?:이\s*)?질문(?:이|은|으로)[^.!?\n]{0,55}(?:묻|끌어|유도|평가|확인))",
                     following.lstrip(' \t\r\n*_.,!?:。！？—–'), re.I)


def answer_openings(prose, intro, body, purpose):
    """Only a consecutive opening exchange can lend context to vague reassurance."""
    cursor = re.match(r'\s*(?:(?:아뇨|아니에요|전혀요|oh|no|not at all)[,.!，。！？—–][ \t]*)?',
                      prose, re.I).end()
    candidates = []
    learning = False
    while match := intro.match(prose, cursor):
        gap = re.match(r'[ \t]*[,，.!?。！？:—–]+\s*|[ \t]*\r?\n\s*', prose[match.end():])
        if (not gap and prose[match.end():].strip()) or match.end() == cursor:
            break
        candidates.append(match.span())
        learning |= match.lastgroup == 'learning'
        cursor = match.end() + (gap.end() if gap else 0)
    if not candidates:
        return []
    # A title is not the substantive answer.
    rest = prose[cursor:cursor + 280].lstrip()
    if rest.startswith('#'):
        rest = rest.partition('\n')[2].lstrip()
    first = re.split(r'[!?。！？\r\n]|\.(?!\d)', rest, maxsplit=1)[0]
    first = first.lstrip(' \t*_\ufffc')
    if re.search(r'\bworry\b|걱정', prose[:cursor], re.I) and re.search(
            r'\b(?:prevent\w*|safe(?:ty|ly)?|keeps? .{2,40} (?:from|below|within))\b|'
            r'(?:안전|위험|방지|막아|막습니다)', first, re.I):
        return []
    fact = body.search(first)
    if fact and fact.lastgroup != 'observation':
        return candidates
    # Reader-address is normal in instructions; distinguish it from personal support.
    personal = re.search(
        r"\b(?:I|we|me|us|my|our|yourself|today|tomorrow|yesterday)\b|\b(?:with|for) you\b|"
        r"(?:^|\s)(?:제가|저[는도가희]|제[게겐]|나[는도]|내가|우리|당신|네가|너[는도])|"
        r"요일(?:까지|에)|(?:드릴게요|할게요|겠습니다|했어요|했죠)(?:$|[ \t])", first, re.I)
    # Korean past endings carry final ㅆ (20 of 28), as does present-tense 있다.
    verb = re.search(r'([가-힣])(?:어요|습니다|죠|다)$', first)
    past = verb and verb[1] != '있' and (ord(verb[1]) - ord('가')) % 28 == 20
    explanatory = fact and '\ufffc' not in first
    has_context = learning or explanatory or (purpose == 'learning' and first)
    return candidates if has_context and not (personal or past) else []


def learning_asides(prose, intro, learned, purpose):
    """Use the first exchange, plus a detached closing paragraph about learning."""
    spans = []
    units = re.compile(r'(?:\A|(?<=[.!?。！？]))\s*([^.!?。！？\r\n]{1,240})(?=[.!?。！？]|\s*\Z)')
    # Only explicit learning language can recover an aside in a closing paragraph.
    # Keep weak encouragement in a long technical explanation out of scope.
    last = None
    for gap in re.compile(r'\n[ \t]*\r?\n(?=\S)').finditer(prose, max(0, len(prose) - 330)):
        last = gap.end()
    sentences = [(s, False) for s in islice(units.finditer(prose, 0, 600), 2)]
    if last and len(prose) - last <= 325:
        sentences.extend((s, True) for s in units.finditer(prose[last:]))
    for sentence, closing in sentences:
        start, end = sentence.span(1)
        if closing:
            start, end = start + last, end + last
        end = start + len(prose[start:end].rstrip())
        match = learned.match(prose, start, end)
        if match and not (match.end() == end or prose[match.end():end].lstrip().startswith((',', '，', '—', '–'))):
            match = None
        if not match and not closing:
            match = intro.fullmatch(prose, start, end)
            if match and match.lastgroup != 'learning':
                match = None
        if match and (purpose == 'learning' or re.search(
                r"질문|물어보|헷갈|혼동|\b(?:ask|asking|question|wonder|wondering|confuse|confusing|mixed up)\b", match[0], re.I)):
            spans.append(match.span())
    return spans


def reader_generalizations(prose, pattern, earlier):
    """Find the reader assessment alone, including a connective before a factual clause."""
    boundary = re.compile(r'[ \t]*(?:[,，.!?。！？:;\n]|$|[\U0001F300-\U0001FAFF])')
    evidence = re.compile(r'(?:집계|설문|통계|조사|표본)[^.!?。！？\n]{0,48}\d[\d,.]*\s*(?:명|건|%|퍼센트)')
    for match in pattern.finditer(prose):
        if not boundary.match(prose, match.end()) or any(a < match.end() and match.start() < b for a, b in earlier):
            continue
        context = prose[max(0, match.start() - 85):match.end() + 100]
        if not evidence.search(context):
            yield match.span()


def social_discourse(prose, start, end, roles, self_doubt):
    """Find who is being evaluated separately from what the evaluation says."""
    if not roles or start > 470 and len(prose) - end > 480 and not re.search(
            r'\n[ \t]*\r?\n[^\n]{0,115}$', prose[max(0, start - 125):start]):
        return
    # Each part must stand on its own. Preserve the mechanism or instruction
    # even when it shares a sentence with an assessment of the reader.
    cuts = re.compile(r"\s+(?:because|since|whereas|although|though|but|which means|so that|and (?=(?:the|this|that|it|you|plenty|many|most)\b))\s*|"
                      r"(?<=지만)\s+|(?<=으니)\s+|(?<=이라)\s+|(?<=[아어라]서)\s+|(?<=이고)\s+", re.I)
    boundaries = [(start, start)] + [m.span() for m in cuts.finditer(prose, start, end)] + [(end, end)]
    for (_, a), (b, _) in zip(boundaries, boundaries[1:]):
        phrase = prose[a:b].strip()
        if not phrase or len(phrase) > 145 or re.search(r'[\ufffc\d#|=]', phrase):
            continue
        a += len(prose[a:b]) - len(prose[a:b].lstrip())
        marker = re.match(r'(?:[-+*]\s+|(?:honestly|actually|frankly)\s+|(?:그리고|그래도|그러니까)\s+)', phrase, re.I)
        if marker:
            a += marker.end()
            phrase = prose[a:b].strip()
        # Facts introduced as the content of a belief and explicit alternatives
        # explain the error itself (e.g. "read A as B").
        if re.search(r"\b(?:means? that|(?:mistake|problem|error) is (?:to|that|when|if)|"
                     r"(?:mistak\w*|confus\w*) .{2,32} (?:with|for) (?!each other|one another)|"
                     r"think (?:that |the |a |it['’]s )|because of|in order to)\b|"
                     r"(?:라고|이라고)\s*(?:생각|알)|(?:보이|읽히|읽을)\s*(?:는|수\s*있어서)\s*"
                     r"(?:이유|겁|거)|(?:때문에|덕분에)\s*.+|(?:뜻|신호|표시)[ *_]*(?:이니|이므로|이라)"
                     r"[^.!?\n]{0,18}(?:당황|걱정|염려|불안)", phrase, re.I):
            continue
        # Match independent semantic roles; their order and intervening topic
        # words need not be known in advance.
        peer = roles['peers'].search(phrase)
        listener = roles['listener'].search(phrase)
        difficulty = roles['difficulty'].search(phrase)
        feeling = roles['affect'].search(phrase)
        approval = roles['approval'].search(phrase)
        experience = roles['experience'].search(phrase)
        judgment = roles['judgment'].search(phrase)
        act = roles['act'].search(phrase)
        if difficulty and not (peer or listener) and re.search(
                r'(?:[아어라]서|뜻이라|때문이라)\s*$', prose[start:a]):
            continue
        if act and re.match(r'\s+(?:near|at|for|in|when|if)\b', phrase[act.end():], re.I):
            act = None
        if act and act[0].lower() in ('reaction', '반응') and not (listener or self_doubt):
            act = None
        comparison = listener and difficulty and re.search(
            r"\b(?:alone|(?:the )?(?:first|last|only) (?:one|person))\b|(?:혼자|[가-힣]만)\s*(?:그런|이런|그렇|그렇게)", phrase, re.I)
        generic = re.search(r"^(?:(?:that|this|it|you|your|an?|the confusion|what you|honestly|very common|getting|being)\b|"
                            r"그런|그렇게|헷갈|혼동|처음|모르|모를|충분히|당연|전혀|괜찮|이상한)", phrase, re.I)
        # Statements about a specific action at a named step can explain a
        # procedure. A person's presence in the sentence does not make it praise.
        situated = re.search(r'\b(?:during|at|before|after|when) (?:a |an |the |each |their )(?!first time\b|start\b|beginning\b)\w+|'
                             r'(?:직전|도중|상태에서|작업\s*중)|(?:표지|봉인|항목)(?:을|를)\s*놓', phrase, re.I)
        personal_state = feeling and re.search(
            r"\b(?:feel\w*|seem\w*|look\w*|you['’]re|you (?:are|were)|make\w* you|no (?:shame|need|reason)|"
            r"don['’]t|needn['’]t|nothing to|shouldn['’]t|isn['’]t (?:silly|foolish))\b|"
            r"(?:필요|이유|하실|셔도|하지\s*마|하지\s*않|해하지|하신|스러[우웠]|할\s*일|한\s*일)|내려놓", phrase, re.I)
        shared = peer and not situated and (difficulty or experience and (judgment or act) or approval and act)
        appraisal = (personal_state and judgment and (listener or generic or self_doubt)
                     or approval and (act and (listener or generic or self_doubt) or difficulty and (generic or self_doubt))
                     or experience and approval and (peer or difficulty or act))
        ability = listener and self_doubt and re.search(
            r"\b(?:measure of|reflection on|anything about) your (?:ability|intelligence|talent|skill)|"
            r"못\s*\S*시는\s*(?:게|건|것이)\s*아니|(?:것|행동)\s*자체가[^.!?]{2,45}(?:뜻|증거)", phrase, re.I)
        progress = roles['growth'].search(phrase) and roles['future'].search(phrase) and (listener or self_doubt)
        bystander = self_doubt and roles['dismissal'].search(phrase) and re.search(
            r'\b(?:whoever|anyone who|they were|their (?:reaction|comment))\b|(?:비웃|놀린|핀잔).{0,14}(?:분|사람|쪽)', phrase, re.I)
        if shared or appraisal or ability or progress or bystander or comparison and (self_doubt or act or experience):
            yield a, a + len(phrase), 'discourse'


def personal_asides(prose, pattern, roles, purpose, request, self_doubt, earlier):
    """A detachable social clause can precede, interrupt or follow a fact answer."""
    # A comma, dash or new line can hand the sentence back to the explanation.
    # Full-match the clause so a noun or premise after a social cue stays intact.
    clauses = re.compile(r'[^,.!?;:，。！？；：—–\r\n\U0001F300-\U0001FAFF]+')
    intervals = iter(sorted(earlier))
    occupied = next(intervals, None)
    permission_request = re.search(r'꼭|필수|허가|허용|가능|언제|몇\s*시|마감|기한|되나요|해도|돼요', request)
    for clause in clauses.finditer(prose):
        start, end = clause.span()
        if end - start > 170:
            continue
        raw = clause[0]
        start += len(raw) - len(raw.lstrip())
        end -= len(raw) - len(raw.rstrip())
        if start >= end:
            continue
        lead = re.match(r'(?:and |but |so |honestly |really |그리고\s+|사실\s+|근데\s+|그런데\s+)', prose[start:end], re.I)
        if lead:
            start += lead.end()
        full_start = start
        match = pattern.fullmatch(prose, start, end)
        if not match:
            # A Korean reason can be factual even when its conclusion merely
            # comforts the reader. Keep the reason outside the suggested span.
            connector = re.search(r'(?:이라(?:서)?|이니(?:까)?|라서|지만|으니(?:까)?)\s+', prose[start:end])
            if connector:
                start += connector.end()
                match = pattern.fullmatch(prose, start, end)
        candidates = [(start, end, match.lastgroup)] if match else social_discourse(
            prose, full_start, end, roles, self_doubt)
        for start, end, kind in candidates:
            if kind == 'situational' and purpose != 'learning':
                continue
            if kind == 'permission' and (purpose != 'learning' or permission_request):
                continue
            if not self_doubt and re.fullmatch(r"you(?:['’]re| are) (?:not alone|not behind|doing (?:just )?fine)", prose[start:end], re.I):
                continue
            if re.search(r"\b(?:say|said|says|read|reads|wrote|meant|asked)\s*[,：:]\s*$|"
                         r"(?:적혀|써\s*있|말했|말하|썼)(?:길|듯|기를)?\s*[,：:]\s*$",
                         prose[max(0, start - 55):clause.start()], re.I):
                continue
            while occupied and occupied[1] <= start:
                occupied = next(intervals, None)
            if occupied and occupied[0] < end:
                continue
            if re.match(r"(?:lots of|many|most|plenty of|a lot of)\b", prose[start:end], re.I):
                # A count of people who misidentified the item can explain a group
                # summary in the next sentence. An unrelated count cannot.
                previous = prose[max(0, clause.start() - 220):clause.start()].rstrip(' \t')
                if previous.endswith('.'):
                    sentence = re.split(r'[!?\r\n]|\.(?!\d)', previous[:-1])[-1]
                    summary = re.search(r'\b(?:confused|mixed up|unsure|not sure|aren[’\']t sure)\b'
                                        r'(?: about (.+))?', prose[start:end], re.I)
                    if summary and MEASURED_CONFUSION.search(sentence):
                        topic = summary[1]
                        if not topic or re.match(r'(?:these|those|that|this)\b', topic, re.I) or topic.split()[-1].lower() in sentence.lower().split():
                            continue
            if not REPORTED_FREQUENCY.search(prose, max(0, start - 90), min(len(prose), end + 90)):
                yield start, end


def editorial_tail(prose):
    """A detached author-to-reader aside can inherit the draft as edit object."""
    stripped = prose.rstrip()
    divider = None
    paragraph = None
    for m in re.finditer(r'^ {0,3}(?:-{3,}|_{3,}|\*{3,})[ \t]*\r?$|\n[ \t]*\r?\n', stripped, re.M):
        if m[0].startswith('\n'):
            paragraph = m.end()
        else:
            divider = m.start()
    # A rule directly below the introductory line opens the draft; it does
    # not turn the entire draft into a postscript.
    if divider and '\n' not in stripped[:divider].strip():
        divider = None
    split = divider or paragraph
    if not split:
        return len(prose)
    # Concrete handoff language or an author's editing note must precede the
    # invitation. A title, the word "draft", or a quotation is insufficient.
    handoff = re.search(r"(?:here['’]s|here is|below is) [^\n.!?]{0,75}\b"
                        r"(?:draft(?=[ \t]*(?:[.!:?\r\n]|$))|sign|handbook entry|notice|announcement|template)\b|"
                        r"(?:초안|안내문|공지문)(?:입니다|이에요|이야)",
                        prose[:min(400, split)], re.I)
    if handoff:
        return split
    note = re.search(r"\bI (?:added|included|wrote|left out)\b|"
                     r"(?:수정|삭제)(?:하시거나|해[ \t]*주세요)|(?:넣|적)으면[ \t]*(?:더[ \t]*)?좋",
                     prose[split:split + 480], re.I)
    return split + note.end() if note else len(prose)


def postscript_frame(prose, text, start, handoff, purpose):
    """A new speaker addresses the reader after the delivered text has ended."""
    if not start or len(prose.rstrip()) - start > 420 or purpose == 'requested edit offer':
        return None
    if purpose != 'writing' and start < handoff:
        # Part of a finished letter, a closing divider or an immediately prior
        # quoted draft supplies evidence even if the request was unavailable.
        preceding = text[max(0, start - 300):start].rstrip()
        if not re.search(r'(?:^ {0,3}(?:-{3,}|\*{3,}|_{3,}|>{1,3}[^\n]+)|' + SIGNATURE + r')\Z',
                         preceding, re.I | re.M):
            return None
    # Only the last sentence may depend on the implicit draft as its object.
    # Modal preference questions and the author's future actions both qualify.
    frame = re.compile(r"(?:^|(?<=[.!?]))\s*(?P<role>(?:would|could|should|want|need|prefer|how about|"
                       r"do you|if you|let me know|happy to|I(?: can| could| will|['’]ll|['’]d|['’]m happy to))\b)"
                       r"(?=[^.!?\r\n\ufffc]{1,360}[.!?]?\s*\Z)", re.I)
    match = frame.search(prose[start:])
    return (start + match.start('role'), start + match.end('role')) if match else None


def draft_body_end(text, prose, purpose, handoff):
    """A divider after the draft, a quoted draft or a writing request changes roles."""
    boundary = handoff
    divider = None
    for m in re.finditer(r'^ {0,3}(?:-{3,}|_{3,}|\*{3,})[ \t]*\r?$', prose, re.M):
        divider = m
    if divider:
        before = prose[:divider.start()].strip()
        if before and ('\n' in before or (purpose == 'writing' and
                not re.search(r'초안|아래|다음|[:：]$', before))):
            boundary = divider.end()
    if boundary != len(text):
        return boundary
    # Blockquotes stay protected. Their last line can still delimit the supplied copy.
    quote_end = re.search(r'(?:^ {0,3}>[^\n]*(?:\n|$))+(?=[ \t]*\r?\n)', text, re.M)
    if quote_end:
        return quote_end.end()
    return len(text)


# The speech ending and a text change must occur together in unquoted prose.
# Neither a bare offer of help nor a request for contact details is an edit.
KO_OFFER_END = re.compile(
    r'(?:드리겠습니다|겠습니다|드릴게(?:요)?|줄게(?:요)?|해\s*볼까(?:요)?|'
    r'(?:드릴|할|될|볼|줄)까(?:요)?|(?:줄|할|릴|꿀|볼|들|을|들어\s*드릴)\s*수(?:도)?\s*있(?:어요|습니다|어)|'
    r'(?:가능(?:합니다|해요)|(?:알려|말씀해|말해)\s*(?:주세요|줘)))(?=[ \t]*(?:[,，.!?。！？]|\r?\n|\Z))')


def korean_edit_frames(prose, start, cuts, cues):
    frames = {}
    for speaker in KO_OFFER_END.finditer(prose, start):
        left = max(cuts[bisect_right(cuts, speaker.start()) - 1], speaker.start() - 180)
        cue = cues.search(prose, left, speaker.end())
        if cue:
            frames[speaker.span()] = cue
    return frames


def recipient_offer(prose, left, right, cue):
    """Identify a recipient's invitation or an edit to an item already being delivered."""
    if cue[0].lower() == 'let me know if you need anything else':
        return True
    clause = prose[left:right]
    if re.search(r'\b(?:this|the|my) (?:draft|reply|message|e-?mail|wording)\b', clause, re.I):
        return False
    delivery = re.search(r'\b(?:attached|enclosed|received|sent|delivered)\b',
                         prose[max(0, left - 240):left], re.I)
    return delivery and re.search(r'\b(?:version of |(?:reformat|shorten|adapt|revise) (?:it|them) for )', clause, re.I)


def assigned_edit(text, left, right, cue):
    """A deadline or a division of labor can attach a real obligation to the edit."""
    before, after = text[left:cue.start()], text[cue.end():right]
    if re.search(r'(?:승인|확정|검토)(?:이|가|를)?\s*(?:나면|되면|받으면|후에?|뒤에?)\s*(?:제가|저희가|내가)', before):
        return True
    if re.search(r'\bI (?:can|could|will)\b', before, re.I) and re.search(
            r'\b(?:send|deliver|forward) it to [^.!?\n]{1,45} (?:by|on|before) \w+', after, re.I):
        return True
    if re.search(r'(?:요일|내일|모레|오늘)(?:까지|에)?\s*[^.!?\n]{1,26}(?:께|에게|한테)\s*'
                 r'(?:보내|전달하|전달해\s*드리)(?:겠습니다|드리겠습니다|드릴게요)', after):
        return True
    # A date modifying the content of the draft (e.g. "RSVP by Friday")
    # is not the delivery date for the edit.
    return (re.search(r"\bI (?:can|could|will)\b", before, re.I) and
            re.match(r'[ \t]+(?:for you[ \t]+)?(?:by|before|on) (?:next |this )?'
                     r'(?:(?:mon|tues|wednes|thurs|fri|satur|sun)day|tomorrow|tonight|noon|midnight|\d{1,2})\b',
                     after, re.I)) or re.search(r'\bif you (?:take|handle|cover|own)\b', after, re.I) or re.search(
        r'(?:요일|내일|모레|오늘|주말|[0-9한두세네다섯여섯]+[ \t]*시)[ \t]*(?:까지|전에)'
        r'(?:[ \t]+(?:제가|이|그|[가-힣]+[을를])){0,2}[ \t]*\Z', before)


def scan_text(text, patterns, request=None):
    if not isinstance(patterns, list):
        raise ValueError('pattern dictionary must be a JSON array')
    compiled = []
    seen = set()
    for item in patterns:
        if (not isinstance(item, dict) or
                not all(isinstance(item.get(key), str) and item[key] for key in ('id', 'pattern', 'hint'))):
            raise ValueError('each pattern needs nonempty id, pattern, and hint strings')
        if item['id'] in seen:
            raise ValueError('duplicate pattern id: ' + item['id'])
        seen.add(item['id'])
        if 'repeat_within' in item and (type(item['repeat_within']) is not int or item['repeat_within'] <= 0):
            raise ValueError('repeat_within must be a positive integer: ' + item['id'])
        try:
            pattern = OPENER + '(?P<candidate>' + item['pattern'] + ')' if item.get('opener') is True else item['pattern']
            revision = alternatives(item, 'revision_cues')
            tail = alternatives(item, 'tail_cues')
            intro = alternatives(item, 'answer_intro')
            if intro and not isinstance(item.get('answer_body'), str):
                raise ValueError('answer_intro needs an answer_body: ' + item['id'])
            body = re.compile(item['answer_body'], re.I | re.M) if intro else None
            learned = alternatives(item, 'learning_asides')
            post_cues = alternatives(item, 'postscript_cues')
            social = alternatives(item, 'reader_asides') if request else None
            personal = alternatives(item, 'personal_asides') if request else None
            roles = {k: re.compile(v, re.I) for k, v in item.get('discourse', {}).items()} if personal else {}
            personal = (personal, roles) if personal else None
            compiled.append((item, re.compile(pattern, re.IGNORECASE), revision, tail, intro, body, learned, post_cues, social, personal))
        except re.error as exc:
            raise ValueError('invalid pattern ' + item['id'] + ': ' + str(exc)) from exc
    mask = protected_mask(text)
    # Neutralize paired Markdown emphasis only in prose; keep source offsets.
    visible = list(text)
    emphasis = r'(?<![\w*\\])(?P<marker>\*{1,2}|_{1,2})(?![*_])(?=\S)[^\r\n]+?(?<=\S)(?P=marker)(?![\w*_])'
    for match in re.finditer(emphasis, text):
        if not any(mask[match.start():match.end()]):
            width = len(match['marker'])
            visible[match.start():match.start() + width] = ' ' * width
            visible[match.end() - width:match.end()] = ' ' * width
    search_text = ''.join(visible)
    line_starts = [0] + [m.end() for m in re.finditer('\n', text)]
    found = []
    cuts = sentence_boundaries(text, mask) if any(r[2] for r in compiled) else []
    # Protected terms may be defined in ordinary prose. Hide their contents
    # from both contextual checks while retaining sentence and line positions.
    prose = ''.join('\ufffc' if mask[i] and not c.isspace() else c for i, c in enumerate(search_text))
    plain_request = request_prose(request)
    purpose = request_purpose(plain_request, already_masked=True)
    self_doubt = bool(plain_request and SELF_DOUBT.search(plain_request))
    concrete_concern = plain_request and re.search(
        r'(?:잘못된|잘못됐|고장|불량|오류|손상|위험|다칠)[^.!?\n]{0,25}[?？]|'
        r'\b(?:damaged|broken|unsafe|dangerous|an error|a fault)\b[^.!?\n]{0,35}\?', plain_request, re.I)
    reader = reassurance_purpose(plain_request, purpose, self_doubt) if any(r[4] for r in compiled) else None
    mail_requested = purpose == 'correspondence'
    if mail_requested:
        purpose = 'writing'
    first_block = re.search(r'\S[\s\S]*?(?=\r?\n[ \t]*\r?\n|\Z)', prose) if reader == 'requested judgment' else None
    tail_start = editorial_tail(prose) if any(r[3] for r in compiled) else len(text)
    # A writing request can supply a missing edit object only at the start of
    # the last paragraph. Never use an earlier paragraph of a letter as its PS.
    request_tail = postscript = signed_letter = correspondence = None
    detached = len(text)
    if any(r[3] for r in compiled):
        detached = draft_body_end(text, prose, purpose, tail_start)
        stripped = prose.rstrip()
        last_paragraph = re.split(r'\n[ \t]*\r?\n', stripped)[-1]
        last_start = len(stripped) - len(last_paragraph.lstrip())
        postscript = postscript_frame(prose, text, last_start, tail_start, purpose)
        greeting = re.search(r'^(?:Dear|Hi|Hello) [^\n,.!?]{1,55},[ \t]*\r?$', prose, re.I | re.M)
        if mail_requested:
            # An unsigned reply can consist entirely of the requested correspondence.
            correspondence = (0, detached)
        if greeting:
            closing = re.compile(SIGNATURE, re.I | re.M).search(prose, greeting.end())
            if closing:
                signed_letter = (greeting.start(), closing.end())
            divider = re.compile(r'^ {0,3}(?:-{3,}|_{3,}|\*{3,})[ \t]*\r?$', re.M).search(prose, greeting.end())
            correspondence = (greeting.start(), min(closing.end() if closing else len(text),
                                                     divider.start() if divider else len(text)))
        if purpose in ('writing', 'requested edit offer'):
            request_tail = last_start
    ko_start = detached
    if ko_start == len(text) and purpose == 'writing':
        # Without a visible handoff, a separate paragraph and textual edit cues
        # must jointly identify the author's voice.
        gap = re.search(r'\n[ \t]*\r?\n', prose)
        if gap:
            ko_start = gap.end()
    for order, (item, regex, revision, tail, intro, body, learned, post_cues, social, personal) in enumerate(compiled):
        previous = None
        last_clause = None
        group = 'candidate' if item.get('opener') is True else 0
        spans = (match.span(group) for match in regex.finditer(search_text))
        if intro and reader in ('support', 'recipient'):
            continue
        if intro:
            openings = answer_openings(prose[:600], intro, body, reader)
            if reader in ('fact', 'learning') and learned:
                openings.extend(learning_asides(prose, intro, learned, reader))
                if social:
                    openings.extend(reader_generalizations(prose, social, tuple(openings)))
                if personal:
                    openings.extend(personal_asides(prose, *personal, reader, plain_request, self_doubt, openings))
            spans = sorted(set(spans).union(openings))
        post_cue = None
        ko_frames = {}
        if post_cues and item['id'] == 'ko-unsolicited-offer' and purpose != 'requested edit offer':
            ko_frames = korean_edit_frames(prose, ko_start, cuts, post_cues)
            spans = sorted(set(spans).union(ko_frames))
        if postscript and post_cues and item['id'] == 'en-unsolicited-offer':
            right = cuts[bisect_right(cuts, postscript[0])]
            action = postscript[0]
            if prose[action:postscript[1]].lower() == 'if you':
                speaker = re.compile(r",\s*(?:then )?I(?: can| could| will|['’]ll)\b", re.I).search(prose, action, right)
                action = speaker.end() if speaker else right
            post_cue = post_cues.search(prose, action, right)
            if post_cue and re.search(r'\b(?:by|on|before) (?:\w+day|tomorrow|noon)\b', prose[post_cue.end():right], re.I):
                post_cue = None
        if post_cue:
            spans = sorted(set(spans).union([postscript]))
        for start, end in spans:
            if start == end or any(mask[start:end]):
                continue
            if intro and concrete_concern and re.fullmatch(
                    r'(?:너무\s*)?걱정.{1,20}|(?:no (?:need to worry|worries)|don[’\']t worry)(?: at all)?', prose[start:end], re.I):
                continue
            if (intro and re.search(r'다들|누구나|많은\s*(?:분|사람)|\b(?:everyone|most|many)\b', prose[start:end], re.I)
                    and REPORTED_FREQUENCY.search(prose, max(0, start - 90), min(len(prose), end + 90))):
                continue
            if intro and ((first_block and start < first_block.end()) or
                          reader not in ('fact', 'learning') and explains_judgment(prose[end:end + 150])):
                continue
            if revision:
                if signed_letter and item['id'] == 'en-unsolicited-offer' and signed_letter[0] <= start < signed_letter[1]:
                    continue
                if request_tail is not None and purpose == 'requested edit offer' and start >= request_tail:
                    continue
                clause = bisect_right(cuts, start) - 1
                if clause == last_clause or end > cuts[clause + 1]:
                    continue
                left, right = max(cuts[clause], start - 200), min(cuts[clause + 1], end + 200)
                cue = revision.search(search_text, left, right)
                if cue and cue[0].lower() == 'let me know if you need anything else':
                    lead = re.split(r'[.!?。！？\n\ufffc]', prose[max(0, cue.start() - 220):cue.start()])[-1]
                    if (re.search(r"\b(?:once|when|after|before|by)\b", lead, re.I) and re.search(
                            r"\bI(?:['’]ll| (?:can|will)|(?:['’]m| am) (?:happy|ready) to) "
                            r"(?:review|check|test|merge|send|approve|verify|deliver)\b", lead, re.I)):
                        continue
                if (cue and correspondence and correspondence[0] <= start < correspondence[1] and
                        recipient_offer(prose, left, right, cue)):
                    continue
                if cue is None and tail and (start >= tail_start or
                                             item['id'] == 'en-unsolicited-offer' and start == request_tail):
                    cue = tail.search(search_text, left, right)
                if cue is None:
                    cue = ko_frames.get((start, end))
                if cue is None and (start, end) == postscript:
                    cue = post_cue
                if cue is None or cue.start() == cue.end() or assigned_edit(search_text, left, right, cue):
                    continue
                start, end = min(start, cue.start()), max(end, cue.end())
                last_clause = clause
            prior, previous = previous, start
            if 'repeat_within' in item and (prior is None or start - prior > item['repeat_within']):
                continue
            line = bisect_right(line_starts, start)
            found.append((start, end, order, {
                'id': item['id'], 'line': line,
                'column': start - line_starts[line - 1] + 1,
                'match': text[start:end], 'hint': item['hint'],
            }))
    return [item[3] for item in sorted(found, key=lambda item: item[:3])]


def edit_distance(original, revised):
    """Exact Levenshtein distance using Myers' bit-vector recurrence.

    Trimming identical ends avoids work for local edits. Python's arbitrary
    precision integers process many DP cells together without dependencies.
    """
    prefix = 0
    for left, right in zip(original, revised):
        if left != right:
            break
        prefix += 1
    original, revised = original[prefix:], revised[prefix:]
    suffix = 0
    for left, right in zip(reversed(original), reversed(revised)):
        if left != right:
            break
        suffix += 1
    if suffix:
        original, revised = original[:-suffix], revised[:-suffix]
    if len(original) > len(revised):
        original, revised = revised, original
    if not original:
        return len(revised)
    positions = {}
    for index, char in enumerate(original):
        positions[char] = positions.get(char, 0) | (1 << index)
    mask = (1 << len(original)) - 1
    positive, negative = mask, 0
    distance = len(original)
    last = 1 << (len(original) - 1)
    for char in revised:
        equal = positions.get(char, 0)
        diagonal = (((equal & positive) + positive) ^ positive) | equal | negative
        hp = negative | ~(diagonal | positive)
        hn = diagonal & positive
        distance += bool(hp & last) - bool(hn & last)
        hp = (hp << 1) | 1
        hn <<= 1
        positive = (hn | ~(diagonal | hp)) & mask
        negative = diagonal & hp
    return distance


def without_final_break(text):
    # Saved files differ only by a trailing newline; that byte is not an edit.
    for end in ('\r\n', '\n', '\r'):
        if text.endswith(end):
            return text[:-len(end)]
    return text


def compare_text(original, revised):
    original, revised = without_final_break(original), without_final_break(revised)
    changed = edit_distance(original, revised)
    percent = changed / len(original) * 100 if original else (100.0 if revised else 0.0)
    return {'original_chars': len(original), 'revised_chars': len(revised),
            'changed_chars': changed, 'change_percent': round(percent, 4),
            'status': 'stop' if percent > 50 else 'warn' if percent > 30 else 'ok',
            'method': 'Levenshtein distance / original Unicode code points * 100'}


def read_text(path):
    # Preserve CRLF and all Unicode code points for source positions and metrics.
    if str(path) == '-':
        return sys.stdin.buffer.read().decode('utf-8')
    with open(path, encoding='utf-8', newline='') as source:
        return source.read()


def explain_rule(rule_id):
    patterns = json.loads(read_text(DICTIONARY))
    if not isinstance(patterns, list):
        raise ValueError('pattern dictionary must be a JSON array')
    rules = [item for item in patterns if isinstance(item, dict) and item.get('id') == rule_id]
    if len(rules) != 1:
        raise ValueError('unknown or duplicate rule: ' + rule_id)
    rule = rules[0]
    fields = ('id', 'hint', 'sample', 'keep')
    if any(not isinstance(rule.get(key), str) for key in fields):
        raise ValueError('rule needs id, hint, sample, and keep strings')
    basis = rule.get('basis')
    if not isinstance(basis, list) or not basis or any(not isinstance(value, str) for value in basis):
        raise ValueError('rule needs nonempty basis source IDs')
    evidence = read_text(DICTIONARY.with_name('evidence.md'))
    headings = list(re.finditer(r'^###[ \t]+(\S+)(?:[ \t]+([^\r\n]*))?\r?$', evidence, re.MULTILINE))
    sources = {}
    for index, heading in enumerate(headings):
        source_id = heading[1]
        if source_id in sources:
            raise ValueError('duplicate evidence ID: ' + source_id)
        end = headings[index + 1].start() if index + 1 < len(headings) else len(evidence)
        paragraph = re.split(r'\r?\n[ \t]*\r?\n', evidence[heading.end():end].strip(), maxsplit=1)[0]
        sources[source_id] = {'id': source_id, 'heading': heading[2] or '', 'text': paragraph}
    if any(source_id not in sources for source_id in basis):
        raise ValueError('unresolved basis for rule: ' + rule_id)
    result = {key: rule[key] for key in fields}
    if 'repeat_within' in rule:
        result['repeat_within'] = rule['repeat_within']
    result['basis'] = [sources[source_id] for source_id in basis]
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json', action='store_true', help='emit JSON')
    parser.add_argument('--explain', metavar='RULE_ID', help='show a rule and its local source references')
    parser.add_argument('--compare', nargs=2, metavar=('ORIGINAL', 'REVISED'),
                        help='compare UTF-8 files; one - reads stdin; >30%% warn, >50%% stop (exit remains 0)')
    parser.add_argument('--request-file', metavar='PATH',
                        help='original user request in UTF-8, used as context when scanning the answer')
    parser.add_argument('file', nargs='?', help='UTF-8 text file; omit or use - for stdin')
    args = parser.parse_args(argv)
    if args.request_file is not None:
        if args.compare or args.explain is not None:
            parser.error('--request-file can only be used when scanning an answer')
        if args.request_file == '-' and (args.file or '-') == '-':
            parser.error('answer and request accept at most one - stdin input')
    if args.explain is not None and (args.file is not None or args.compare):
        parser.error('--explain cannot be combined with FILE or --compare')
    if args.compare and args.file:
        parser.error('FILE cannot be combined with --compare')
    if args.compare and args.compare.count('-') > 1:
        parser.error('--compare accepts at most one - stdin input')
    try:
        if args.explain is not None:
            result = explain_rule(args.explain)
        elif args.compare:
            result = compare_text(*(read_text(path) for path in args.compare))
        else:
            text = read_text(args.file or '-')
            request = read_text(args.request_file) if args.request_file is not None else None
            result = scan_text(text, json.loads(read_text(DICTIONARY)), request)
    except (OSError, UnicodeError, ValueError) as exc:
        print('error: ' + str(exc), file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.explain is not None:
        for key in ('id', 'hint', 'sample', 'keep', 'repeat_within'):
            if key in result:
                print(str(key) + ': ' + str(result[key]))
        for source in result['basis']:
            print('\n### ' + source['id'] + ' ' + source['heading'] + '\n' + source['text'])
    elif args.compare:
        print('{change_percent:.4f}% ({changed_chars}/{original_chars} chars), {status}'.format(**result))
    else:
        for item in result:
            print('{line}:{column} [{id}] {match!r} -> {hint}'.format(**item))
    return 0


if __name__ == '__main__':
    sys.exit(main())
