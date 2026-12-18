import hashlib
import hmac
import html
import os
from datetime import datetime
from urllib.parse import quote

from aiogram import Bot
from aiogram.types import BufferedInputFile
from fastapi import Depends, FastAPI, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from app.config import settings
from app.database import (
    get_draft,
    get_setting,
    init_db,
    list_drafts,
    set_draft_status,
    set_setting,
    update_draft,
)

app = FastAPI(
    title="APTIS Content Master Admin",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
security = HTTPBasic(auto_error=False)


def require_admin(credentials: HTTPBasicCredentials | None = Depends(security)):
    username = settings.admin_panel_username
    password = settings.admin_panel_password
    if not username or not password:
        raise HTTPException(status_code=503, detail="Admin panel credentials are not configured.")
    valid = (
        credentials is not None
        and hmac.compare_digest(credentials.username.encode(), username.encode())
        and hmac.compare_digest(credentials.password.encode(), password.encode())
    )
    if not valid:
        raise HTTPException(
            status_code=401,
            detail="Admin login required.",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username


def csrf_token() -> str:
    secret = settings.admin_panel_password
    return hmac.new(secret.encode(), b"aptis-content-master-admin-panel", hashlib.sha256).hexdigest()


def verify_csrf(value: str) -> None:
    if not hmac.compare_digest(value, csrf_token()):
        raise HTTPException(status_code=403, detail="Invalid form token. Reload the page and try again.")


def e(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def page(content: str, notice: str = "") -> HTMLResponse:
    message = f'<div class="notice">{e(notice)}</div>' if notice else ""
    document = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>APTIS Content Master · Admin</title>
<style>
:root{{color-scheme:dark;--bg:#08111f;--panel:#111f32;--line:#263b55;--text:#eaf2ff;--muted:#9bb0c9;--green:#a3e635;--red:#fb7185;}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 Inter,system-ui,sans-serif}}
header{{padding:28px max(20px,calc((100vw - 1100px)/2));background:#0d1a2b;border-bottom:1px solid var(--line)}}
header h1{{margin:0;font-size:24px}}header p{{margin:6px 0 0;color:var(--muted)}}
main{{max-width:1100px;margin:28px auto;padding:0 18px 60px}}section,.draft{{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:20px;margin-bottom:18px}}
h2{{font-size:18px;margin:0 0 14px}}h3{{font-size:16px;margin:0}}.muted,.meta{{color:var(--muted);font-size:13px}}
label{{display:block;margin:10px 0 6px;color:var(--muted);font-size:13px}}
input,textarea{{width:100%;padding:11px 12px;background:#091525;border:1px solid var(--line);border-radius:8px;color:var(--text);font:inherit}}
textarea{{min-height:170px;resize:vertical}}button,.button{{display:inline-block;border:0;border-radius:8px;padding:10px 14px;font-weight:650;cursor:pointer;text-decoration:none;background:var(--green);color:#17220b}}
button.secondary,.button.secondary{{background:#253951;color:var(--text)}}button.danger{{background:#542536;color:#ffe3e8}}
.actions{{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}}.draft-head{{display:flex;gap:10px;align-items:center;justify-content:space-between;flex-wrap:wrap}}
.status{{font-size:12px;border:1px solid var(--line);border-radius:99px;padding:3px 9px;color:var(--green)}}
.notice{{background:#1d3a2d;border:1px solid #476c45;border-radius:9px;padding:12px;margin-bottom:16px}}
.grid{{display:grid;grid-template-columns:1fr 1fr;gap:14px}}.checkbox{{display:flex;align-items:center;gap:9px;margin:12px 0}}.checkbox input{{width:auto}}
details{{margin-top:14px}}summary{{cursor:pointer;color:var(--green)}}.empty{{color:var(--muted);padding:18px 0}}
@media(max-width:650px){{.grid{{grid-template-columns:1fr}}header{{padding:22px 18px}}}}
</style></head><body>
<header><h1>APTIS Content Master</h1><p>Admin control panel · Draft review · Publishing schedule</p></header>
<main>{message}{content}</main></body></html>"""
    return HTMLResponse(document)


@app.on_event("startup")
async def startup():
    await init_db()


@app.get("/", include_in_schema=False)
async def home():
    return RedirectResponse("/admin", status_code=307)


@app.get("/admin", response_class=HTMLResponse)
async def dashboard(
    user: str = Depends(require_admin),
    notice: str = Query(default=""),
):
    token = csrf_token()
    drafts = await list_drafts(limit=100)
    pending_count = sum(1 for item in drafts if item["status"] == "pending")
    saved_schedule = await get_setting("vocabulary_schedule") or ""
    times = saved_schedule.split(",") if saved_schedule else ["09:00", "18:00"]
    if len(times) != 2:
        times = ["09:00", "18:00"]

    schedule_html = f"""
<section><h2>Daily C1 vocabulary schedule</h2>
<p class="muted">Two daily batches. New content always enters admin review and is never auto-published.</p>
<form method="post" action="/admin/schedule">
<input type="hidden" name="csrf" value="{token}">
<label class="checkbox"><input type="checkbox" name="enabled" value="yes" {"checked" if saved_schedule else ""}> Enable scheduled draft generation</label>
<div class="grid"><div><label for="time1">First batch (Tashkent time)</label><input id="time1" type="time" name="time1" value="{e(times[0])}" required></div>
<div><label for="time2">Second batch (Tashkent time)</label><input id="time2" type="time" name="time2" value="{e(times[1])}" required></div></div>
<div class="actions"><button type="submit">Save schedule</button></div>
<p class="muted">Schedule changes are saved immediately and take effect after the Telegram bot process is restarted. Time zone: {e(settings.timezone)}.</p>
</form></section>"""

    cards = []
    for draft in drafts:
        draft_id = e(draft["id"])
        kind = e(draft["kind"])
        status = e(draft["status"])
        created = e(draft["created_at"])
        controls = ""
        if draft["status"] == "pending":
            download_action = (
                f'<a class="button secondary" href="/admin/drafts/{draft_id}/download">Download HTML</a>'
                if draft["kind"].startswith("mock_") else ""
            )
            controls = f"""
<div class="actions">
<form method="post" action="/admin/drafts/{draft_id}/approve"><input type="hidden" name="csrf" value="{token}"><button type="submit">Approve &amp; publish</button></form>
<form method="post" action="/admin/drafts/{draft_id}/reject"><input type="hidden" name="csrf" value="{token}"><button class="danger" type="submit">Reject</button></form>
{download_action}
</div>"""
            if not draft["kind"].startswith("mock_"):
                controls += f"""
<details><summary>Edit draft text</summary><form method="post" action="/admin/drafts/{draft_id}/edit">
<input type="hidden" name="csrf" value="{token}"><label>Full draft content</label>
<textarea name="content" required>{e(draft["content"])}</textarea><div class="actions"><button type="submit">Save changes</button></div></form></details>"""
        elif draft["kind"].startswith("mock_"):
            controls = f'<div class="actions"><a class="button secondary" href="/admin/drafts/{draft_id}/download">Download HTML</a></div>'
        cards.append(f"""
<article class="draft"><div class="draft-head"><h3>{kind} · {draft_id}</h3><span class="status">{status}</span></div>
<p class="meta">Created: {created} · Updated: {e(draft["updated_at"])}</p>{controls}</article>""")

    listing = "".join(cards) if cards else '<p class="empty">No drafts have been created yet.</p>'
    body = f"""
{schedule_html}
<section><h2>Content drafts <span class="muted">({pending_count} pending in latest 100)</span></h2>
<p class="muted">Only pending drafts can be edited, approved or rejected. Every publish action is performed explicitly by an administrator.</p>
{listing}</section>"""
    return page(body, notice)


@app.post("/admin/schedule")
async def save_schedule(
    enabled: str | None = Form(default=None),
    time1: str = Form(default="09:00"),
    time2: str = Form(default="18:00"),
    csrf: str = Form(...),
    user: str = Depends(require_admin),
):
    verify_csrf(csrf)
    if enabled != "yes":
        await set_setting("vocabulary_schedule", "")
        return RedirectResponse("/admin?notice=Schedule%20disabled", status_code=303)
    try:
        parsed = [datetime.strptime(value, "%H:%M") for value in (time1, time2)]
    except ValueError:
        raise HTTPException(status_code=400, detail="Use valid 24-hour times.")
    if time1 == time2:
        raise HTTPException(status_code=400, detail="Choose two different times.")
    values = [value.strftime("%H:%M") for value in parsed]
    await set_setting("vocabulary_schedule", ",".join(values))
    return RedirectResponse("/admin?notice=Schedule%20saved.%20Restart%20the%20bot%20to%20apply.", status_code=303)


@app.post("/admin/drafts/{draft_id}/edit")
async def edit_draft(
    draft_id: str,
    content: str = Form(...),
    csrf: str = Form(...),
    user: str = Depends(require_admin),
):
    verify_csrf(csrf)
    if not content.strip() or len(content) > 50000:
        raise HTTPException(status_code=400, detail="Draft content must contain 1–50,000 characters.")
    if not await update_draft(draft_id, content.strip()):
        raise HTTPException(status_code=409, detail="Draft is missing or no longer pending.")
    return RedirectResponse("/admin?notice=Draft%20updated", status_code=303)


@app.post("/admin/drafts/{draft_id}/reject")
async def reject_draft(
    draft_id: str,
    csrf: str = Form(...),
    user: str = Depends(require_admin),
):
    verify_csrf(csrf)
    if not await set_draft_status(draft_id, "pending", "rejected"):
        raise HTTPException(status_code=409, detail="Draft is missing or already processed.")
    return RedirectResponse("/admin?notice=Draft%20rejected", status_code=303)


@app.post("/admin/drafts/{draft_id}/approve")
async def approve_draft(
    draft_id: str,
    csrf: str = Form(...),
    user: str = Depends(require_admin),
):
    verify_csrf(csrf)
    draft = await get_draft(draft_id)
    if not draft or draft["status"] != "pending":
        raise HTTPException(status_code=409, detail="Draft is missing or already processed.")
    if not await set_draft_status(draft_id, "pending", "publishing"):
        raise HTTPException(status_code=409, detail="Draft is already being processed.")

    bot = Bot(token=settings.telegram_bot_token)
    try:
        if draft["kind"].startswith("mock_"):
            mock_type = draft["kind"].removeprefix("mock_")
            file = BufferedInputFile(
                draft["content"].encode("utf-8"),
                filename=f"aptis_{mock_type}_mock.html",
            )
            await bot.send_document(
                chat_id=settings.channel_id,
                document=file,
                caption=f"APTIS-STYLE {mock_type.upper()} PRACTICE MOCK\nOriginal learning material • Aptis Master × APTIS_FOR_TEACHERSS",
            )
        else:
            content = draft["content"]
            for start in range(0, max(len(content), 1), 3900):
                await bot.send_message(
                    chat_id=settings.channel_id,
                    text=content[start:start + 3900],
                )
        await set_draft_status(draft_id, "publishing", "published")
    except Exception:
        await set_draft_status(draft_id, "publishing", "pending")
        raise HTTPException(status_code=502, detail="Telegram publishing failed. Draft returned to pending.")
    finally:
        await bot.session.close()
    return RedirectResponse("/admin?notice=Draft%20published%20to%20Telegram", status_code=303)


@app.get("/admin/drafts/{draft_id}/download")
async def download_draft(
    draft_id: str,
    user: str = Depends(require_admin),
):
    draft = await get_draft(draft_id)
    if not draft or not draft["kind"].startswith("mock_"):
        raise HTTPException(status_code=404, detail="HTML mock not found.")
    mock_type = draft["kind"].removeprefix("mock_")
    return Response(
        content=draft["content"],
        media_type="text/html",
        headers={"Content-Disposition": f'attachment; filename="aptis_{mock_type}_mock.html"'},
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.admin_panel:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        reload=False,
    )
