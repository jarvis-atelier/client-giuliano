"""Auto-captura screenshots para el manual de usuario.

Uso (PowerShell):
    cd D:\\repo\\00-omar\\GIULIANO
    .venv\\Scripts\\activate
    pip install playwright
    playwright install chromium
    python docs/screens/capture_screens.py

Pre-requisitos:
    1. El server de AutoBit debe estar corriendo en http://127.0.0.1:5009
    2. La DB debe estar seedeada con `flask seed --reset --demo`

Lo que hace:
    Lanza un Chromium headless, hace login con cada rol del seed,
    navega cada pantalla del manual y guarda los PNGs en docs/screens/.

Tarda aprox 90 segundos.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("Instalá Playwright primero: pip install playwright && playwright install chromium")
    sys.exit(1)


BASE_URL = "http://127.0.0.1:5009"
SCREENS_DIR = Path(__file__).resolve().parent
VIEWPORT_DESKTOP = {"width": 1366, "height": 900}
VIEWPORT_MOBILE = {"width": 390, "height": 844}  # iPhone 12 Pro

# Credenciales del seed (memorables)
ADMIN = ("admin@admin.com", "admin")
USUARIO = ("usuario@usuario.com", "usuario")
TALLER = ("taller@taller.com", "taller")
TIENDA = ("tienda@tienda.com", "tienda")


def login(page, email: str, password: str) -> None:
    """Logea con cookie limpia (clean context cookies first)."""
    page.context.clear_cookies()
    page.goto(f"{BASE_URL}/auth/login", wait_until="networkidle")
    page.fill('input[name="email"]', email)
    page.fill('input[name="password"]', password)
    page.click('input[type="submit"]')
    page.wait_for_load_state("networkidle")


def shoot(page, filename: str, *, delay: float = 0.5) -> None:
    """Toma screenshot full-page."""
    if delay:
        time.sleep(delay)
    out = SCREENS_DIR / filename
    page.screenshot(path=str(out), full_page=True)
    print(f"  ✓ {filename}")


def safe_shoot(page, filename: str, fn=None) -> None:
    """Shoot pero captura excepción y sigue. fn() se ejecuta antes (preparación)."""
    try:
        if fn:
            fn()
        shoot(page, filename)
    except Exception as e:
        print(f"  ! {filename} falló: {type(e).__name__}: {str(e)[:80]}")


def capture_auth(page) -> None:
    """01-09: pantallas de autenticación."""
    print("Auth pages...")
    page.context.clear_cookies()
    page.goto(f"{BASE_URL}/", wait_until="networkidle")
    shoot(page, "00-landing.png")
    page.goto(f"{BASE_URL}/auth/register", wait_until="networkidle")
    shoot(page, "03-register.png")
    page.goto(f"{BASE_URL}/auth/awaiting-approval?email=demo@taller.pe", wait_until="networkidle")
    shoot(page, "04-awaiting-approval.png")
    page.goto(f"{BASE_URL}/auth/login", wait_until="networkidle")
    shoot(page, "05-login.png")
    page.goto(f"{BASE_URL}/auth/forgot", wait_until="networkidle")
    shoot(page, "06-forgot.png")


def capture_usuario(page) -> None:
    """10-19: vistas del rol usuario."""
    print("Usuario pages...")
    login(page, *USUARIO)
    page.goto(f"{BASE_URL}/vehicles", wait_until="networkidle")
    shoot(page, "10-garage.png")
    page.goto(f"{BASE_URL}/workshops", wait_until="networkidle")
    shoot(page, "11-workshops-search.png")
    page.goto(f"{BASE_URL}/quotes/new", wait_until="networkidle")
    shoot(page, "12-quote-step1.png")
    page.goto(f"{BASE_URL}/parts", wait_until="networkidle")
    shoot(page, "18-parts-catalog.png")
    page.goto(f"{BASE_URL}/jobs", wait_until="networkidle")
    shoot(page, "17-tracking-list.png")

    # Step 2: form de selección de talleres (con carla que tiene vehículo seedeado)
    def _step2():
        login(page, "carla.mendoza@example.pe", "usuario")
        page.goto(f"{BASE_URL}/quotes/new", wait_until="networkidle")
        page.wait_for_selector('select[name="vehicle_id"] option:not([disabled])', timeout=5000)
        page.select_option('select[name="vehicle_id"]', index=1)
        page.fill('textarea[name="descripcion"]', "Necesito cambio de pastillas de freno delanteras y revisar el ruido al frenar.")
        page.click('input[type="submit"]')
        page.wait_for_load_state("networkidle")
        if "/talleres" not in page.url:
            raise RuntimeError(f"step 2 url unexpected: {page.url}")
    safe_shoot(page, "13-quote-step2.png", _step2)

    # Comparativa con respuestas reales — QR#2 (abierta) pertenece a carla.mendoza
    def _compare():
        login(page, "carla.mendoza@example.pe", "usuario")
        page.goto(f"{BASE_URL}/quotes/2/compare", wait_until="networkidle")
    safe_shoot(page, "14-quote-compare.png", _compare)

    # Tracking detail (Order 1 pagada+finalizada del usuario simple)
    def _track():
        login(page, *USUARIO)
        page.goto(f"{BASE_URL}/jobs/1", wait_until="networkidle")
    safe_shoot(page, "17-tracking-detail.png", _track)

    # Checkout review — Order 1 ya está pagada, el review redirect. Sacamos
    # screenshot del flow desde la pantalla de orden creada en /orders/<id>/created
    # (siempre accesible al dueño post-acceptance).
    def _review():
        login(page, *USUARIO)
        # /orders/<id>/created tiene el resumen + CTA "Continuar al pago"
        page.goto(f"{BASE_URL}/orders/1/created", wait_until="networkidle")
    safe_shoot(page, "15-checkout-review.png", _review)

    # Checkout success (Order 1 pagada — usuario@usuario.com es el dueño)
    def _success():
        login(page, *USUARIO)
        page.goto(f"{BASE_URL}/checkout/1/success", wait_until="networkidle")
    safe_shoot(page, "16-checkout-success.png", _success)


def capture_taller(page) -> None:
    """20-29: vistas del rol taller."""
    print("Taller pages...")
    login(page, *TALLER)
    page.goto(f"{BASE_URL}/dashboard/quotes", wait_until="networkidle")
    shoot(page, "20-taller-dashboard.png")

    # Form de respuesta del taller — buscamos cualquier QR que aparezca en la cola
    # del taller demo. Si no hay, usamos olivos@taller.pe que sí tiene cola seedeada.
    def _respond():
        login(page, "olivos@taller.pe", "taller")
        page.goto(f"{BASE_URL}/dashboard/quotes", wait_until="networkidle")
        link = page.locator('a[href*="/respond"]').first
        if link.count() > 0:
            link.click()
            page.wait_for_load_state("networkidle")
        else:
            raise RuntimeError("no pending quotes for olivos taller")
    safe_shoot(page, "21-taller-respond.png", _respond)

    login(page, *TALLER)
    page.goto(f"{BASE_URL}/workshops/me", wait_until="networkidle")
    shoot(page, "23-taller-profile.png")
    page.goto(f"{BASE_URL}/dashboard/jobs", wait_until="networkidle")
    shoot(page, "22-taller-jobs.png")

    # Vista de tracking del taller (job 1 — taller ganador es seedeado)
    def _job_tracking():
        # Login como el taller dueño del job 1 — buscamos su email via DB
        # En PMV simple usamos olivos@taller.pe que es el primer taller con
        # respuesta accepted en QR#1.
        login(page, "olivos@taller.pe", "taller")
        page.goto(f"{BASE_URL}/jobs/1", wait_until="networkidle")
        if "/login" in page.url or "no encontramos" in page.content().lower():
            # fallback: probar otros talleres del top
            for email in ["surco@servitec.pe", "miraflores@rys.pe", "sanisidro@centrolauto.pe"]:
                login(page, email, "taller")
                page.goto(f"{BASE_URL}/jobs/1", wait_until="networkidle")
                if "/login" not in page.url and "no encontramos" not in page.content().lower():
                    return
            raise RuntimeError("no taller found that owns job 1")
    safe_shoot(page, "22b-taller-job-tracking.png", _job_tracking)


def capture_tienda(page) -> None:
    """30-39: vistas del rol tienda."""
    print("Tienda pages...")
    login(page, *TIENDA)
    page.goto(f"{BASE_URL}/dashboard/parts/listings", wait_until="networkidle")
    shoot(page, "30-tienda-catalog.png")
    page.goto(f"{BASE_URL}/dashboard/parts/listings/new", wait_until="networkidle")
    shoot(page, "31-tienda-new-listing.png")


def capture_admin(page) -> None:
    """40-49: vistas del rol administrador."""
    print("Admin pages...")
    login(page, *ADMIN)
    page.goto(f"{BASE_URL}/admin/", wait_until="networkidle")
    shoot(page, "40-admin-dashboard.png")
    page.goto(f"{BASE_URL}/admin/businesses/pending", wait_until="networkidle")
    shoot(page, "41-admin-pending-businesses.png")
    page.goto(f"{BASE_URL}/admin/users", wait_until="networkidle")
    shoot(page, "42-admin-users.png")
    page.goto(f"{BASE_URL}/admin/transactions", wait_until="networkidle")
    shoot(page, "43-admin-transactions.png")
    page.goto(f"{BASE_URL}/admin/audit-log", wait_until="networkidle")
    shoot(page, "44-admin-audit-log.png")


def main() -> None:
    print(f"Capturando screenshots → {SCREENS_DIR}")
    print(f"Asumiendo server en {BASE_URL}")
    print("Si el server no responde, abortá y arrancá `flask run` primero.\n")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx_desktop = browser.new_context(viewport=VIEWPORT_DESKTOP)
        page = ctx_desktop.new_page()

        capture_auth(page)
        capture_usuario(page)
        capture_taller(page)
        capture_tienda(page)
        capture_admin(page)

        # Mobile screenshots (admin sidebar drawer)
        ctx_mobile = browser.new_context(viewport=VIEWPORT_MOBILE)
        mpage = ctx_mobile.new_page()
        login(mpage, *ADMIN)
        mpage.goto(f"{BASE_URL}/admin/", wait_until="networkidle")
        shoot(mpage, "45-admin-dashboard-mobile.png")
        # Open the drawer
        mpage.click('.admin-drawer-fab')
        time.sleep(0.4)  # animation
        shoot(mpage, "46-admin-drawer-open-mobile.png", delay=0)

        browser.close()

    print(f"\n✅ Listo. {len(list(SCREENS_DIR.glob('*.png')))} screenshots generados.")


if __name__ == "__main__":
    main()
