from flask import Flask, request, jsonify
from ai_responder import handle_incoming_message

app = Flask(__name__)


@app.route("/webhook", methods=["GET", "POST"])
def webhook():
    """Incoming WhatsApp replies yahan aate hain"""
    if request.method == "GET":
        return "Webhook is running! ✅", 200

    data = request.json or {}

    try:
        phone   = data.get("phone", "")
        message = data.get("message", "")

        if not phone or not message:
            return jsonify({"status": "missing fields"}), 400

        reply = handle_incoming_message(phone, message)
        return jsonify({"status": "ok", "reply": reply}), 200

    except Exception as e:
        print(f"❌ Webhook error: {e}")
        return jsonify({"status": "error", "detail": str(e)}), 500


@app.route("/stats", methods=["GET"])
def stats():
    from lead_manager import get_stats
    return jsonify(get_stats())


@app.route("/leads", methods=["GET"])
def leads():
    from lead_manager import Session, Lead
    s = Session()
    try:
        all_leads = s.query(Lead).order_by(Lead.qualified_at.desc()).all()
        return jsonify([{
            "name":     l.name,
            "phone":    l.phone,
            "email":    l.email,
            "interest": l.interest,
            "time":     str(l.qualified_at)
        } for l in all_leads])
    finally:
        s.close()


if __name__ == "__main__":
    print("🌐 Webhook server: http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=False)