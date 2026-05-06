"""
АвтоІІ — демо ІІ-агента для автосервісу.
Мінімальне FastAPI демо: класифікація заявки, збір даних авто,
розрахунок вартості, узгодження з менеджером, фінальна відповідь клієнту.
Все працює offline — без зовнішніх API.
"""
import re
import uuid
import random
from typing import Optional, Dict, Any

from fastapi import FastAPI, Form, Request, Cookie, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates


app = FastAPI(title="АвтоІІ — демо")
templates = Jinja2Templates(directory="templates")

# In-memory сесії (демо — без БД)
SESSIONS: Dict[str, Dict[str, Any]] = {}

# Бренди авто (для пошуку в тексті)
BRANDS = [
    "BMW", "Audi", "Mercedes", "Skoda", "Volkswagen",
    "Toyota", "Honda", "Ford", "Renault", "VW",
]

# Ключові слова класифікації
KW_DIAGNOSTIC = [
    "не заводиться", "дивний шум", "стукіт", "не їде", "перевірити",
    "не працює", "що з", "що робити", "діагност",
]
KW_SIMPLE = [
    "заміна", "поміняти", "встановити", "масло", "колодки",
    "фільтр", "свічки", "ремінь",
]
KW_COMPLEX = [
    "ремонт двигуна", "коробка", "капітальний", "ходова",
    "трансмісія", "зчеплення",
]

HOURLY_RATE = 35  # EUR / нормогодина

# Етапи workflow (для прогрес-бару)
STAGES = [
    ("intake", "Прийом заявки"),
    ("analyze", "AI аналіз"),
    ("classify", "Класифікація"),
    ("parts", "Джерело запчастин"),
    ("vin", "VIN"),
    ("estimate", "Розрахунок"),
    ("manager", "Менеджер"),
    ("reply", "Відповідь клієнту"),
    ("booked", "Запис"),
]


# ────────────────────────── helpers ──────────────────────────

def get_session(session_id: Optional[str]) -> tuple[str, Dict[str, Any]]:
    """Повертає (session_id, session_dict). Створює нову якщо треба."""
    if not session_id or session_id not in SESSIONS:
        session_id = str(uuid.uuid4())
        SESSIONS[session_id] = {"stage": "intake"}
    return session_id, SESSIONS[session_id]


def extract_brand(text: str) -> Optional[str]:
    low = text.lower()
    for b in BRANDS:
        if b.lower() in low:
            return "Volkswagen" if b == "VW" else b
    return None


def extract_model(text: str, brand: Optional[str]) -> Optional[str]:
    if not brand:
        return None
    # Слово після марки (літери/цифри)
    pat = re.compile(rf"{re.escape(brand)}\s+([A-Za-zА-Яа-я0-9\-]+)", re.IGNORECASE)
    m = pat.search(text)
    if m:
        cand = m.group(1).strip(".,!?")
        # Відкидаємо стоп-слова якщо випадково схопили
        if cand.lower() in {"року", "рік", "не", "має", "та"}:
            return None
        return cand
    return None


def extract_year(text: str) -> Optional[int]:
    m = re.search(r"\b(19|20)\d{2}\b", text)
    return int(m.group()) if m else None


def classify(text: str) -> str:
    low = text.lower()
    for kw in KW_COMPLEX:
        if kw in low:
            return "Складна робота"
    for kw in KW_SIMPLE:
        if kw in low:
            return "Проста робота"
    for kw in KW_DIAGNOSTIC:
        if kw in low:
            return "Діагностика"
    # fallback
    return "Діагностика"


def extract_problem(text: str) -> str:
    """Коротке резюме проблеми — перші 120 символів без зайвих пробілів."""
    cleaned = re.sub(r"\s+", " ", text.strip())
    return cleaned[:120] + ("…" if len(cleaned) > 120 else "")


def calc_estimate(category: str, parts_source: str) -> Dict[str, Any]:
    """Псевдо-розрахунок з логічними діапазонами."""
    if category == "Діагностика":
        labor_total = random.randint(50, 80)
        return {
            "parts_cost": 0,
            "hours": 1,
            "labor_cost": labor_total,
            "total": labor_total,
            "note": "Фіксована вартість діагностики",
        }
    if category == "Проста робота":
        hours = random.choice([1, 1.5, 2])
        parts_cost = 0 if parts_source == "client" else random.randint(80, 200)
        labor_cost = int(hours * HOURLY_RATE)
        return {
            "parts_cost": parts_cost,
            "hours": hours,
            "labor_cost": labor_cost,
            "total": parts_cost + labor_cost,
            "note": "Запчастини клієнта" if parts_source == "client" else "Запчастини сервісу",
        }
    # Складна робота
    hours = random.choice([4, 6, 8, 10, 12])
    parts_cost = 0 if parts_source == "client" else random.randint(300, 1500)
    labor_cost = int(hours * HOURLY_RATE)
    return {
        "parts_cost": parts_cost,
        "hours": hours,
        "labor_cost": labor_cost,
        "total": parts_cost + labor_cost,
        "note": "Запчастини клієнта" if parts_source == "client" else "Запчастини сервісу",
    }


def render_panel(request: Request, session: Dict[str, Any]) -> HTMLResponse:
    """Рендерить workspace + OOB workflow як HTML фрагмент для htmx."""
    return templates.TemplateResponse(
        request,
        "_workspace.html",
        {"session": session, "stages": STAGES},
    )


# ────────────────────────── routes ──────────────────────────

@app.get("/", response_class=HTMLResponse)
def index(request: Request, session_id: Optional[str] = Cookie(None)):
    sid, sess = get_session(session_id)
    response = templates.TemplateResponse(
        request,
        "index.html",
        {"session": sess, "stages": STAGES},
    )
    response.set_cookie("session_id", sid)
    return response


@app.post("/analyze", response_class=HTMLResponse)
def analyze(
    request: Request,
    message: str = Form(...),
    session_id: Optional[str] = Cookie(None),
):
    sid, sess = get_session(session_id)
    sess.clear()
    sess["client_message"] = message
    sess["brand"] = extract_brand(message)
    sess["model"] = extract_model(message, sess["brand"])
    sess["year"] = extract_year(message)
    sess["problem"] = extract_problem(message)
    sess["category"] = classify(message)
    sess["stage"] = "parts"
    response = render_panel(request, sess)
    response.set_cookie("session_id", sid)
    return response


@app.post("/parts-source", response_class=HTMLResponse)
def parts_source(
    request: Request,
    source: str = Form(...),  # "service" | "client"
    session_id: Optional[str] = Cookie(None),
):
    sid, sess = get_session(session_id)
    sess["parts_source"] = source
    if source == "service":
        sess["stage"] = "vin"
    else:
        sess["estimate"] = calc_estimate(sess.get("category", "Діагностика"), "client")
        sess["stage"] = "manager"
    response = render_panel(request, sess)
    response.set_cookie("session_id", sid)
    return response


@app.post("/vin", response_class=HTMLResponse)
def submit_vin(
    request: Request,
    vin: str = Form(...),
    session_id: Optional[str] = Cookie(None),
):
    sid, sess = get_session(session_id)
    sess["vin"] = vin.strip().upper()
    sess["estimate"] = calc_estimate(sess.get("category", "Діагностика"), "service")
    sess["stage"] = "manager"
    response = render_panel(request, sess)
    response.set_cookie("session_id", sid)
    return response


@app.post("/manager-decision", response_class=HTMLResponse)
def manager_decision(
    request: Request,
    decision: str = Form(...),  # approve | modify | reject
    session_id: Optional[str] = Cookie(None),
):
    sid, sess = get_session(session_id)
    sess["manager_decision"] = decision
    if decision == "approve":
        sess["stage"] = "booked"
        sess["client_reply"] = build_client_reply(sess, approved=True)
    elif decision == "modify":
        # Менеджер коригує вартість — для демо просто округлюємо вгору на 10%
        est = sess.get("estimate", {})
        if est:
            est["total"] = int(est["total"] * 1.1)
            est["note"] = (est.get("note") or "") + " (скориговано менеджером)"
        sess["stage"] = "reply"
        sess["client_reply"] = build_client_reply(sess, approved=True, modified=True)
    else:  # reject
        sess["stage"] = "reply"
        sess["client_reply"] = build_client_reply(sess, approved=False)
    response = render_panel(request, sess)
    response.set_cookie("session_id", sid)
    return response


@app.get("/reset")
def reset(session_id: Optional[str] = Cookie(None)):
    if session_id and session_id in SESSIONS:
        del SESSIONS[session_id]
    response = RedirectResponse(url="/", status_code=303)
    response.delete_cookie("session_id")
    return response


def build_client_reply(sess: Dict[str, Any], approved: bool, modified: bool = False) -> str:
    brand = sess.get("brand") or "ваше авто"
    model = sess.get("model") or ""
    car = f"{brand} {model}".strip()
    est = sess.get("estimate") or {}
    if not approved:
        return (
            f"Доброго дня! На жаль, на даний момент ми не можемо взяти ваше "
            f"{car} в роботу за описаних умов. Наш менеджер зв'яжеться з вами "
            f"щоб запропонувати альтернативу."
        )
    extra = " (вартість уточнено менеджером)" if modified else ""
    return (
        f"Доброго дня! Дякуємо за звернення. По вашому {car} ми готові виконати "
        f"роботу: {sess.get('category','').lower()}. Попередня вартість — "
        f"{est.get('total', '?')} EUR{extra}. Запрошуємо вас на запис — "
        f"оберіть зручний час у відповіді на це повідомлення."
    )
