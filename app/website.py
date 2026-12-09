from dataclasses import dataclass
from html import escape
from pathlib import Path
from string import Template

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from .content import DEFAULT_SERVICE, SERVICES
from .reviews import review_page_values

TEMPLATES = Path(__file__).with_name("templates")


@dataclass(frozen=True)
class Page:
    name: str
    title: str
    description: str
    view: str = ""


PAGES = {
    "/": Page("home", "Клінінг у Києві", "Клінінг для квартир та офісів у Києві. Перелік послуг і онлайн-розрахунок."),
    "/services": Page("services", "Послуги", "Тарифи на прибирання, миття вікон та додаткові послуги."),
    "/order": Page("order", "Калькулятор і замовлення", "Розрахунок прибирання й оформлення заявки."),
    "/how-it-works": Page("process", "Як це працює", "Як команда приїжджає, прибирає й перевіряє результат разом із вами."),
    "/faq": Page("faq", "Питання й відповіді", "Розрахунок ціни, підготовка до візиту та підтвердження замовлення."),
    "/reviews": Page("reviews", "Відгуки", "Демонстраційна добірка відгуків про послуги CleanFlow."),
    "/login": Page("login", "Вхід до CRM", "Кабінет персоналу CleanFlow."),
    "/crm": Page("crm", "Огляд CRM", "Огляд замовлень CleanFlow.", "overview"),
    "/crm/orders": Page("crm", "Замовлення CRM", "Управління замовленнями CleanFlow.", "orders"),
    "/crm/clients": Page("crm", "Клієнти CRM", "Клієнтська база CleanFlow.", "clients"),
}


def render(page: Page, values: dict | None = None, status: int = 200, *, demo: bool = False) -> HTMLResponse:
    layout = Template((TEMPLATES / "layout.html").read_text(encoding="utf-8"))
    fragment = (TEMPLATES / f"{page.name}.html").read_text(encoding="utf-8")
    if values:
        fragment = Template(fragment).substitute(values)
    html = layout.substitute(
        title=escape(page.title),
        description=escape(page.description),
        page=page.name,
        view=page.view,
        job="",
        mode="demo" if demo else "local",
        demo_banner=(
            '<p class="demoBanner" data-en="Portfolio demo · All CRM records are fictional">'
            'Демо для портфоліо · Усі записи CRM вигадані</p>' if demo else ""
        ),
        portal_uk="Демо CRM" if demo else "Кабінет",
        portal_en="Demo CRM" if demo else "Staff portal",
        content=fragment,
    )
    return HTMLResponse(html, status_code=status, headers={"Cache-Control": "no-cache"})


def register_pages(app: FastAPI, find_service, list_services, demo_enabled) -> None:
    def page(request: Request) -> HTMLResponse:
        selected = PAGES[request.url.path]
        demo = demo_enabled()
        if demo and selected.name == "login":
            return RedirectResponse("/crm", status_code=303)
        values = review_page_values(request.query_params, list_services()) if selected.name == "reviews" else None
        if selected.name == "order":
            contact = "order_demo.html" if demo else "order_contact.html"
            values = {"contact_form": (TEMPLATES / contact).read_text(encoding="utf-8")}
        return render(selected, values, demo=demo)

    for path in PAGES:
        app.add_api_route(path, page, methods=["GET"], include_in_schema=False)

    @app.get("/services/{service_id:int}", include_in_schema=False)
    def service_page(request: Request, service_id: int) -> HTMLResponse:
        service = find_service(service_id)
        if service is None:
            return missing(request, f"services/{service_id}")
        guide = SERVICES.get(service_id, DEFAULT_SERVICE)
        per_window = service["unit"] == "unit"
        amount = f'{service["price_uah"]:,.2f}'.rstrip("0").rstrip(".")
        values = {
            "id": service_id,
            "name_uk": escape(service["name_uk"]),
            "name_en": escape(service["name_en"]),
            "intro_uk": escape(guide["intro"][0]),
            "intro_en": escape(guide["intro"][1]),
            "price_uk": amount.replace(",", " ").replace(".", ",") + (" грн / вікно" if per_window else " грн / м²"),
            "price_en": "UAH " + amount + (" / window" if per_window else " / m²"),
            "scope": "".join(f'<li data-en="{escape(en)}">{escape(uk)}</li>' for uk, en in guide["scope"]),
            "prepare_uk": escape(guide["prepare"][0]),
            "prepare_en": escape(guide["prepare"][1]),
        }
        return render(Page("service", service["name_uk"], guide["intro"][0]), values, demo=demo_enabled())

    @app.get("/{path:path}", include_in_schema=False)
    def missing(request: Request, path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "API endpoint not found")
        canonical = "/" + path.rstrip("/")
        if path.endswith("/") and canonical in PAGES:
            query = f"?{request.url.query}" if request.url.query else ""
            return RedirectResponse(canonical + query, status_code=308)
        return render(Page("missing", "Сторінку не знайдено", "Невідома адреса."), status=404, demo=demo_enabled())
