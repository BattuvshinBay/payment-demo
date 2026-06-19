"""
Mock Payment Processor — simulates a generic payment gateway for local testing.

Endpoints used by client apps:
  POST /checkout   { ref, amount, callbackUrl, returnUrl }  → { invoiceId, redirectUrl }
  POST /check      { ref }  → { status, is_paid, paid_at, gateway_invoice_id }

UI endpoints (browser):
  GET  /           → dashboard: all invoices, mark paid, fire callback
  POST /admin/pay  { ref }  → mark ref paid + fire callback if configured
  POST /admin/reset { ref } → reset ref to pending
"""

import hashlib
import hmac as hmac_lib
import json
import os
import threading
import time
import urllib.request
from datetime import datetime, timezone
from flask import Flask, request, jsonify, render_template, redirect

app = Flask(__name__)
SHARED_SECRET = os.environ.get("SHARED_SECRET", "mock-secret-123")
PUBLIC_URL = os.environ.get("PUBLIC_URL", "https://mock-payment.tuvshin.dev").rstrip("/")
CALLBACK_SIGNATURE_HEADERS = (
    "X-Tovloy-Signature",
    "X-Neelttei-Signature",
    "X-Delibox-Signature",
    "X-Shiree-Signature",
)

# In-memory store: { ref: { ref, amount, status, created_at, paid_at, callbackUrl, callbackFired } }
_lock = threading.Lock()
invoices: dict = {}


def _now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _fire_callback(ref: str):
    """POST callback to the registered callbackUrl in a background thread."""
    with _lock:
        inv = invoices.get(ref)
    if not inv or not inv.get("callbackUrl"):
        return

    body = json.dumps({
        "ref": ref,
        "status": inv["status"],
        "gateway_invoice_id": f"mock-{ref}",
        "paid_at": inv.get("paid_at"),
    }).encode()

    sig = hmac_lib.new(SHARED_SECRET.encode(), body, hashlib.sha256).hexdigest()
    callback_headers = {
        "Content-Type": "application/json",
        **{header: f"sha256={sig}" for header in CALLBACK_SIGNATURE_HEADERS},
    }
    req = urllib.request.Request(
        inv["callbackUrl"],
        data=body,
        headers=callback_headers,
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            status_code = resp.status
    except Exception as e:
        status_code = f"error: {e}"

    with _lock:
        if ref in invoices:
            invoices[ref]["lastCallbackStatus"] = str(status_code)
            invoices[ref]["callbackFired"] = True


# ── Checkout ──────────────────────────────────────────────────────────────────

@app.route("/checkout", methods=["POST"])
def checkout():
    data = request.get_json(force=True, silent=True) or {}
    ref = str(data.get("ref") or "").strip().upper()
    amount = int(data.get("amount") or 0)
    callback_url = str(data.get("callbackUrl") or "").strip()
    return_url = str(data.get("returnUrl") or "").strip()

    if not ref:
        return jsonify({"error": "ref required"}), 400

    with _lock:
        if ref not in invoices:
            invoices[ref] = {
                "ref": ref,
                "amount": amount,
                "status": "pending",
                "created_at": _now_iso(),
                "paid_at": None,
                "callbackUrl": callback_url or None,
                "returnUrl": return_url or None,
                "callbackFired": False,
                "lastCallbackStatus": None,
            }
        else:
            invoices[ref]["amount"] = amount
            if callback_url:
                invoices[ref]["callbackUrl"] = callback_url
            if return_url:
                invoices[ref]["returnUrl"] = return_url

    redirect_url = f"{PUBLIC_URL}/pay/{ref}"

    return jsonify({
        "invoiceId": f"mock-{ref}",
        "redirectUrl": redirect_url,
    })


# ── Check ─────────────────────────────────────────────────────────────────────

@app.route("/check", methods=["POST"])
def check():
    data = request.get_json(force=True, silent=True) or {}
    ref = str(data.get("ref") or "").strip().upper()
    if not ref:
        return jsonify({"error": "ref required"}), 400

    # Verify HMAC if signature header present (optional for mock — just log mismatches)
    sig_header = request.headers.get("X-Tovloy-Signature", "")
    if sig_header:
        body_bytes = request.get_data()
        expected = hmac_lib.new(SHARED_SECRET.encode(), body_bytes, hashlib.sha256).hexdigest()
        provided = sig_header.removeprefix("sha256=").lower()
        if not hmac_lib.compare_digest(expected, provided):
            app.logger.warning(f"[check] HMAC mismatch for ref={ref}")

    with _lock:
        inv = invoices.get(ref)

    if not inv:
        return jsonify({"status": "pending", "is_paid": False})

    return jsonify({
        "status": inv["status"],
        "is_paid": inv["status"] == "paid",
        "paid_at": inv.get("paid_at"),
        "gateway_invoice_id": f"mock-{ref}",
    })


# ── Pay (user clicks "pay" button in the embedded HTML) ───────────────────────

@app.route("/pay/<ref>", methods=["GET"])
def pay_page(ref):
    ref = ref.upper()
    with _lock:
        inv = invoices.get(ref)

    if not inv:
        # Create it so it can be paid even if /checkout wasn't called first
        with _lock:
            invoices[ref] = {
                "ref": ref, "amount": 0, "status": "pending",
                "created_at": _now_iso(), "paid_at": None,
                "callbackUrl": None, "callbackFired": False, "lastCallbackStatus": None,
            }

    paid = inv and inv["status"] == "paid"
    return_url = inv.get("returnUrl") if inv else None
    return render_template("pay.html", ref=ref, inv=inv or {}, paid=paid, return_url=return_url)


@app.route("/pay/<ref>", methods=["POST"])
def pay_action(ref):
    ref = ref.upper()
    return_url = None
    with _lock:
        if ref not in invoices:
            invoices[ref] = {
                "ref": ref, "amount": 0, "status": "pending",
                "created_at": _now_iso(), "paid_at": None,
                "callbackUrl": None, "returnUrl": None, "callbackFired": False, "lastCallbackStatus": None,
            }
        invoices[ref]["status"] = "paid"
        invoices[ref]["paid_at"] = _now_iso()
        return_url = invoices[ref].get("returnUrl")

    threading.Thread(target=_fire_callback, args=(ref,), daemon=True).start()
    if return_url:
        return redirect(return_url)
    return redirect(f"/pay/{ref}")


# ── Admin dashboard ────────────────────────────────────────────────────────────

@app.route("/", methods=["GET"])
def dashboard():
    with _lock:
        all_invoices = sorted(invoices.values(), key=lambda x: x["created_at"], reverse=True)
    return render_template("dashboard.html", invoices=all_invoices, secret=SHARED_SECRET)


@app.route("/admin/pay", methods=["POST"])
def admin_pay():
    ref = str(request.form.get("ref") or "").strip().upper()
    if ref:
        with _lock:
            if ref not in invoices:
                invoices[ref] = {
                    "ref": ref, "amount": 0, "status": "pending",
                    "created_at": _now_iso(), "paid_at": None,
                    "callbackUrl": None, "callbackFired": False, "lastCallbackStatus": None,
                }
            invoices[ref]["status"] = "paid"
            invoices[ref]["paid_at"] = _now_iso()
        threading.Thread(target=_fire_callback, args=(ref,), daemon=True).start()
    return redirect("/")


@app.route("/admin/reset", methods=["POST"])
def admin_reset():
    ref = str(request.form.get("ref") or "").strip().upper()
    if ref:
        with _lock:
            if ref in invoices:
                invoices[ref]["status"] = "pending"
                invoices[ref]["paid_at"] = None
                invoices[ref]["callbackFired"] = False
                invoices[ref]["lastCallbackStatus"] = None
    return redirect("/")


@app.route("/admin/fire-callback", methods=["POST"])
def admin_fire_callback():
    ref = str(request.form.get("ref") or "").strip().upper()
    if ref:
        threading.Thread(target=_fire_callback, args=(ref,), daemon=True).start()
        time.sleep(0.3)
    return redirect("/")


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
