from groq import Groq
import config
from lead_manager import save_message, get_conversation_history, save_lead, mark_opted_out, Session, Contact

client = Groq(api_key=config.GROQ_API_KEY)


def handle_incoming_message(phone: str, message: str) -> str:
    """Incoming reply handle karo, AI se jawab lo"""
    message = message.strip()

    if message.upper() in ["STOP", "UNSUBSCRIBE", "NO", "BAND KARO"]:
        mark_opted_out(phone)
        return "Theek hai, aapko aur message nahi bhejenge. Shukriya! 🙏"

    name = _get_name(phone)
    _update_status(phone, "replied")
    save_message(phone, "user", message)

    history = get_conversation_history(phone, limit=10)
    reply   = generate_ai_reply(message, history, name)

    save_message(phone, "assistant", reply)

    if "[LEAD_QUALIFIED]" in reply:
        save_lead(phone=phone, name=name, interest=message)
        reply = reply.replace("[LEAD_QUALIFIED]", "").strip()
        print(f"\n🔥 HOT LEAD: {name} | {phone}\n")

    return reply


def generate_ai_reply(user_message: str, history: list, name: str = "ji") -> str:
    system = config.AI_SYSTEM_PROMPT + f"\n\nCustomer ka naam: {name}"
    messages = history if history else [{"role": "user", "content": user_message}]

    try:
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",  # Free + Fast
            messages=[{"role": "system", "content": system}] + messages,
            max_tokens=300,
            temperature=0.4
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"Groq error: {e}")
        return f"Namaste {name} ji! Thodi der mein jawab denge. 🙏"


def _get_name(phone: str) -> str:
    s = Session()
    try:
        c = s.query(Contact).filter_by(phone=phone).first()
        return c.name if c else "Friend"
    finally:
        s.close()


def _update_status(phone: str, status: str):
    s = Session()
    try:
        c = s.query(Contact).filter_by(phone=phone).first()
        if c and c.status not in ["opted_out", "qualified"]:
            c.status = status
            s.commit()
    finally:
        s.close()