"""노드 함수 모음"""
import base64
from pathlib import Path
from langgraph.types import interrupt
from langchain_core.exceptions import ModelError, ModelRateLimitError, ModelAPIError
from langchain_core.messages import HumanMessage, SystemMessage
from shared.core.logger import get_logger
from shared.infra.llm import get_llm
from voice_mail.domain.repository.contacts_repository import ContactsRepository
from voice_mail.domain.service.mail_sender import MailSender
from voice_mail.domain.state import VoiceMailState
from voice_mail.infrastructure.langgraph.schemas import AudioExtraction, CritiqueResult, RefinedDraft
from voice_mail.infrastructure.langgraph.prompts import TRANSCRIBE_PROMPT, PROCESS_AUDIO_PROMPT, CRITIQUE_PROMPT, REFINE_PROMPT   # S-① 새 프롬프트 이름

logger = get_logger(__file__)

# 주소록에 없을 때 넣는 가짜 주소 (sync_contacts가 넣고, send_email이 막음 → 한 곳에서 관리)
GUESSED_EMAIL = "unknown@company.example"

# 확장자 → Gemini에 알려 줄 오디오 형식
AUDIO_MIME_TYPES = {
    ".wav": "audio/wav",
    ".webm": "audio/webm",          # 브라우저(Chrome) 녹음 형식
    ".mp3": "audio/mpeg",
}

def _audio_mime_type(audio_path: str) -> str:
    """파일 확장자로 mime 타입을 정한다 (모르는 형식이면 ValueError)"""
    suffix = Path(audio_path).suffix.lower()      # "a/b/memo.WEBM" → ".webm"
    if suffix not in AUDIO_MIME_TYPES:
        raise ValueError(f"지원하지 않는 오디오 형식이에요: {suffix or '(확장자 없음)'}")
    return AUDIO_MIME_TYPES[suffix]


def _encode_audio(audio_path: str) -> str:
    """파일경로를 받아서 base64 문자열을 돌려준다. (내부 헬퍼)"""
    
    # rb = read + binary - 파일을 바이너리로 열어서 읽기.
    # with open: 블록이 끝나면 파일 자동으로 닫아줌
    #   파일 열린 동안 OS는 파일을 위한 자원을 붙잡고 있음
    #   f.read()가 끝나면 데이터는 audio_bytes에 이미 복사된 상태
    #   -> base64.b64encode(audio_bytes)는 파일 없이 메모리만 사용하므로 파일 계속 열어 둘 필요 x
    with open(audio_path, "rb") as f:
        audio_bytes = f.read()
    
    encoded = base64.b64encode(audio_bytes)

    return encoded.decode("utf-8")


def _format_sender(state: VoiceMailState) -> str:
    """[발신자] 블록 문자열을 만든다 (내부 헬퍼, 세 노드가 같이 씀)"""
    # 직함이 없으면(None) "없음" → 프롬프트 규칙대로 LLM이 [발신자 직함]과 [발신자 팀]을 빼고, 지어내지 않음
    return (
        "[발신자]\n"
        f"팀: {state['sender_team'] or '없음'}\n"
        f"이름: {state['sender_name']}\n"
        f"직함: {state.get('sender_title') or '없음'}"
    )


async def process_audio_node(state: VoiceMailState)-> dict:
    # 형식 확인은 LLM 호출 전에 따로 → 이 except는 "확장자 문제"만 잡음
    try:
        mime_type = _audio_mime_type(state["audio_path"])
    except ValueError as e:
        return {"fatal_error": str(e)}
    
    try:
        audio_b64 = _encode_audio(state["audio_path"])

        # ── ① 받아쓰기 전용: 오디오 + 짧은 지시만 (템플릿 X, structured output X)
        transcribe_msg = HumanMessage(content=[
            {"type": "text", "text": TRANSCRIBE_PROMPT},                       # S-② 받아쓰기 지시문 (prompts에서 import한 것)
            {"type": "audio", "base64": audio_b64, "mime_type": mime_type},
        ])
        heard = await get_llm().ainvoke([transcribe_msg])                   # S-③ 보낼 메시지 리스트
        transcript = heard.text.strip()                           # S-④ 응답에서 "글자만" 꺼내는 속성 (괄호 X)

        logger.info("[audio] 받아쓰기 꺼내기 완료: %s", transcript)
        # 무음 체크를 여기로 당김 → 받아쓰기가 비면 ② 호출을 아예 안 함 (API 비용 절약)
        if not transcript:                                              # S-⑤
            return {"fatal_error": "음성에서 내용을 알아들을 수 없어요. 마이크나 파일을 확인해 주세요."}

        # ── ② 메일 작성: 받아쓰기 "글자"만 보냄 (오디오 X) → critique/refine와 같은 [칸] 형식
        draft_msg = HumanMessage(content=f"""
{_format_sender(state)}

[받아쓰기]
{transcript}
""")                                                              # S-⑥ ①에서 얻은 글자
        structured_llm = get_llm().with_structured_output(AudioExtraction)
        result = await structured_llm.ainvoke([
            SystemMessage(content=PROCESS_AUDIO_PROMPT),
            draft_msg,                                                 # S-⑦ ②에서 만든 메시지
            ])
    except FileNotFoundError:
        return {"fatal_error": f"오디오 파일을 찾을 수 없어요: {state['audio_path']}"}
    # 429
    except ModelRateLimitError:
        return {"fatal_error": "사용량을 초과하였습니다. 잠시 후 다시 시도해 주세요."}
    # 5xx
    except ModelAPIError:
        return {"fatal_error": "AI 서버 응답이 지연되었거나 오류 해결 중입니다. 잠시 후 다시 시도해 주세요."}             
    # 부모 (LLM 오류 전체)
    except ModelError as e:
        return {"fatal_error": f"음성 분석 중 오류가 있어 원인 해결 중입니다.: {e}"}

    # (무음 체크는 ① 바로 뒤로 옮겼음)
    if result.recipient_name is None:
        return {"fatal_error": "받는 사람 이름이 음성에 없어요. 누구에게 보낼지 말해 주세요."}

    warnings = []
    if result.deadline is None:
        warnings.append("마감 기한을 말하지 않아서 기한 없이 작성했어요.")

    return {
        "transcript": transcript,                                    # S-⑧ result.transcript는 이제 없음
        "recipient_name": result.recipient_name,
        "spoken_email": result.spoken_email,
        "draft_subject": result.draft_subject,
        "draft_body": result.draft_body,
        "deadline": result.deadline,
        "warnings": warnings,
    }

def make_sync_contacts_node(contacts_repo: ContactsRepository):
    """repo를 기억하는 sync_contacts 노드를 만들어 돌려준다"""

    # LLM을 부르지 않아서 await 할게 없음 (기다릴 일이 없다)
    async def sync_contacts_node(state: VoiceMailState) -> dict:
        name = state["recipient_name"]
        email = await contacts_repo.find_email(name)

        warnings = []

        if email:
            status = "matched"
        elif state["spoken_email"]:
            email, status = state["spoken_email"], "registered"
            await contacts_repo.register(name, email)
        else:
            email, status = GUESSED_EMAIL, "guessed"
            warnings.append(f"주소록에 없어 이메일을 추정했어요: {email} — 보내기 전에 꼭 확인하세요")
        
        return {
            "recipient_email": email,
            "contact_status": status,
            "contacts": await contacts_repo.list_all(),
            "warnings": warnings
        }
    
    return sync_contacts_node

async def critique_draft_node(state: VoiceMailState) -> dict:
    """초안 채점 -> 점수 + 피드백 + 이력 누적"""
    draft = f"""
{_format_sender(state)}

[받아쓰기]
{state["transcript"]}

[마감 기한]
{state["deadline"]}

[제목]
{state["draft_subject"]}

[본문]
{state["draft_body"]}
"""
    structured_llm = get_llm().with_structured_output(CritiqueResult)
    result = await structured_llm.ainvoke([
        SystemMessage(content=CRITIQUE_PROMPT),
        HumanMessage(content=draft)
    ])

    return {
        "quality_score": result.score,
        "feedback": result.feedback,
        "critique_history": [{"score": result.score, "feedback": result.feedback}],
    }
    

async def refine_draft_node(state: VoiceMailState) -> dict:
    """피드백 반영 -> 제목/본문 덮어쓰기 + 반복 횟수 + 1"""
    draft = f"""
{_format_sender(state)}

[받아쓰기]
{state["transcript"]}

[피드백]
{state["feedback"]}

[제목]
{state["draft_subject"]}

[본문]
{state["draft_body"]}
"""
    structured_llm = get_llm().with_structured_output(RefinedDraft)
    result = await structured_llm.ainvoke([
        SystemMessage(content=REFINE_PROMPT),
        HumanMessage(content=draft),
    ])

    return {
        "draft_subject": result.draft_subject,
        "draft_body": result.draft_body,
        "iteration_count": state.get("iteration_count", 0) + 1,
    }
    
def make_send_email_node(mail_sender: MailSender):
    """mail_sender를 기억하는 send_email 노드를 만들어 돌려준다 (make_sync_contacts_node와 같은 closure 공장)"""

    async def send_email_node(state: VoiceMailState) -> dict:
        to = state["recipient_email"]

        # 안전장치: 사람이 검토 페이지에서 주소를 안 고쳤으면 보내지 않음
        if to == GUESSED_EMAIL:
            logger.warning("[send_email] 추정 이메일이라 발송하지 않았어요 (thread 검토 필요)")
            return {"send_status": "발송 안 함: 받는 사람 이메일이 추정값이에요"}

        ok = await mail_sender.send(
            to=to,
            subject=state["draft_subject"],
            body=state["draft_body"],
        )
        if ok:
            return {"send_status": f"발송 완료: {to}"}
        return {"send_status": f"발송 실패: {to}"}

    return send_email_node

# HITL
async def human_review_node(state: VoiceMailState) -> dict:
    """발송 전 사람 검토: interrupt로 멈추고, 재개되면 결정을 state에 기록"""
    decision = interrupt({
        "recipient_email": state["recipient_email"],
        "contact_status": state["contact_status"], # "guessed"면 검토 페이지에서 경고
        "draft_subject": state["draft_subject"],
        "draft_body": state["draft_body"],
        "quality_score": state["quality_score"],
        "critique_history": state["critique_history"], # 자가수정 이력 표시용
    })

    if decision["action"] == "approve":
        new_subject = decision["draft_subject"]
        new_body = decision["draft_body"]
        new_email = decision["recipient_email"]
        return {
            "review_decision": "approve",
            "draft_subject": new_subject,
            "draft_body": new_body,
            "recipient_email": new_email,
            "is_edited_by_human": (new_subject != state["draft_subject"]) or (new_body != state["draft_body"]),
        }

    return {"review_decision": "reject"}

# callback - fatal_error / warnings
async def notify_node(state: VoiceMailState) -> dict:
    """콜백 노드: 진행 불가 문제를 사용자에게 알린다 (예외로 터뜨리지 않음)"""
    logger.error("[notify] 처리 중단: %s", state["fatal_error"])
    for w in state.get("warnings", []):
        logger.warning("[notify] 경고: %s", w)
    return {"send_status": f"발송 실패: {state['fatal_error']}"}

if __name__ == "__main__":
    import asyncio
    result = asyncio.run(process_audio_node({"audio_path": "../data/samples/ko_female_normal.wav"}))
    print(result)
